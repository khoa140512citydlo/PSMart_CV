"""Serve the local shelf inspection demo with the locked Policenta checkpoint."""

import argparse
from base64 import b64encode
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from io import BytesIO
import logging
from math import ceil, isfinite
from pathlib import Path
import re
from sys import modules
from threading import Lock
from time import perf_counter
from typing import Any

from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256
from .build_policenta_v3 import verify as verify_v3
from .policenta_detector_data import CLASSES as DATASETS, CLASS_NAMES, DATASET_NAME, DATASET_V3
from .train_ssdlite import IMAGE_SIZE as SSD_IMAGE_SIZE
from .train_ssdlite import MIN_SCORE as SSD_MIN_SCORE
from .train_yolo import INFERENCE_CONFIDENCE, INFERENCE_IOU, MAX_DETECTIONS, _load_detector
from .web_evidence import experiment_summary, reference_labels


RUN_PATH = Path("outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm")
YOLO26_POINTER = Path("outputs/train/policenta_yolo26n_web.json")
BASE_MODELS = ("ssdlite", "yolo11n", "yolo11s")
MODEL_ID = "yolo11n"
IMAGE_SIZE = 640
MODELS = {
    "ssdlite": ("SSDLite320", SSD_IMAGE_SIZE, Path("best.pt"), SSD_MIN_SCORE),
    "yolo11n": ("YOLO11n", IMAGE_SIZE, Path("train/weights/best.pt"), INFERENCE_CONFIDENCE),
    "yolo11s": ("YOLO11s", IMAGE_SIZE, Path("train/weights/best.pt"), INFERENCE_CONFIDENCE),
    "yolo26n": ("YOLO26n", IMAGE_SIZE, Path("train/weights/best.pt"), INFERENCE_CONFIDENCE),
}
DEFAULT_SAMPLE = "P087"
SAMPLE_PAGE_SIZE = 12
FEATURED_SAMPLE_NAMES = {
    "P087": "Kệ chăm sóc cá nhân",
    "P180": "Kệ có khoảng trống lớn",
    "P035": "Tủ kính đồ uống",
    "P041": "Kệ nước ngọt nhìn nghiêng",
    "P116": "Kệ nhiều tem giá",
    "P183": "Kệ hàng đóng hộp",
}
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP")
UPLOAD_MEDIA_TYPES = {"application/octet-stream", "image/jpeg", "image/png", "image/webp"}
REPORT_CHARTS = {
    "baseline_quality.png": "image/png",
    "baseline_classes.png": "image/png",
    "baseline_g1_errors.png": "image/png",
    "baseline_confusion.png": "image/png",
    "baseline_latency.png": "image/png",
    "baseline_report.pdf": "application/pdf",
}
REPORT_FILES = {"baseline_comparison.png", "baseline_comparison.pdf", *REPORT_CHARTS}
INVALID_ARTIFACT = (OSError, ValueError, KeyError, RuntimeError, TypeError)
LOGGER = logging.getLogger(__name__)


class InvalidImage(ValueError):
    pass


def class_metadata(dataset_name=DATASET_NAME):
    classes = []
    for index, label in enumerate(DATASETS[dataset_name]):
        code, name = label.split(" ", 1)
        classes.append({"id": index, "code": code, "name": name, "alert": index == 0})
    return classes


def describe_model(registry, model_id):
    ready = registry.ready(model_id)
    models = []
    for identifier in registry.model_ids:
        available = registry.ready(identifier)
        models.append({
            "id": identifier, "name": MODELS[identifier][0], "ready": available,
            "image_size": MODELS[identifier][1],
            "threshold": registry.checkpoints[identifier].threshold if available else None,
        })
    return {
        "ready": ready,
        "model_id": model_id,
        "model": MODELS[model_id][0],
        "dataset": registry.dataset_name,
        "threshold": registry.checkpoints[model_id].threshold if ready else None,
        "classes": class_metadata(registry.dataset_name),
        "message": None if ready else registry.unavailable_message(model_id),
        "models": models,
        "report_models": registry.report_models,
    }


def prepare_image(contents):
    """Return an EXIF-corrected RGB image and its metadata-free preview."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    # The pinned Ultralytics wraps Pillow failures with a lazy HEIF dependency lookup.
    # This endpoint accepts only the three explicit formats below and uses Pillow's decoder.
    patches = modules.get("ultralytics.utils.patches")
    open_image = Image.open
    if patches is not None and open_image is getattr(patches, "image_open", None):
        open_image = getattr(patches, "_image_open", open_image)
    try:
        with open_image(BytesIO(contents), formats=IMAGE_FORMATS) as decoded:
            width, height = decoded.size
            if min(width, height) < 32 or width * height > MAX_IMAGE_PIXELS:
                raise InvalidImage("Ảnh phải có cạnh tối thiểu 32 px và tối đa 24 triệu pixel.")
            if getattr(decoded, "n_frames", 1) != 1:
                raise InvalidImage("Hãy chọn một ảnh tĩnh.")
            oriented = ImageOps.exif_transpose(decoded)
            if "A" in oriented.getbands() or "transparency" in oriented.info:
                alpha = oriented.convert("RGBA")
                image = Image.new("RGB", alpha.size, "white")
                image.paste(alpha, mask=alpha.getchannel("A"))
            else:
                image = oriented.convert("RGB")
    except Image.DecompressionBombError as error:
        raise InvalidImage("Ảnh vượt quá giới hạn 24 triệu pixel.") from error
    except (UnidentifiedImageError, OSError, SyntaxError) as error:
        raise InvalidImage("Không đọc được ảnh. Hãy chọn tệp JPEG, PNG hoặc WebP hợp lệ.") from error

    preview = BytesIO()
    image.save(preview, format="JPEG", quality=90)
    data_url = "data:image/jpeg;base64," + b64encode(preview.getvalue()).decode("ascii")
    return image, data_url


@dataclass
class ShelfDetector:
    model: Any
    threshold: float
    device: str
    output: Path
    model_id: str = MODEL_ID
    dataset_name: str = DATASET_NAME
    predict_lock: Any = field(default_factory=Lock, repr=False)

    def _predict(self, image):
        if self.model_id == "ssdlite":
            import torch
            from torchvision.transforms.functional import to_tensor

            source = to_tensor(image).to(self.device)
            with torch.inference_mode():
                result, = self.model([source])
            boxes, scores, labels = (result[key].cpu().tolist() for key in ("boxes", "scores", "labels"))
            return [(*box, score, label - 1) for box, score, label in zip(boxes, scores, labels, strict=True)]

        import numpy as np

        # Ultralytics uses BGR for NumPy sources, the same channel order as its file reader.
        source = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
        result, = self.model.predict(
            source=source, device=self.device, imgsz=MODELS[self.model_id][1], rect=False, batch=1,
            conf=INFERENCE_CONFIDENCE, iou=INFERENCE_IOU, max_det=MAX_DETECTIONS,
            half=False, save=False, verbose=False, project=str(self.output), name="predict",
        )
        if tuple(result.orig_shape) != (image.height, image.width):
            raise RuntimeError("YOLO image coordinates disagree with the oriented preview")
        return result.boxes.data.cpu().tolist()

    def analyze(self, contents):
        image, data_url = prepare_image(contents)
        width, height = image.size
        with self.predict_lock:
            started = perf_counter()
            rows = self._predict(image)
            inference_ms = round((perf_counter() - started) * 1_000, 1)

        classes = class_metadata(self.dataset_name)
        detections = []
        for left, top, right, bottom, score, category in rows:
            if not (isfinite(category) and 0 <= category < len(classes) and float(category).is_integer()
                    and 0 <= score <= 1 and 0 <= left <= right <= width and 0 <= top <= bottom <= height):
                raise RuntimeError("The detector returned invalid original-image coordinates, confidence or class ID")
            if score < self.threshold or left == right or top == bottom:
                continue
            label = classes[int(category)]
            detections.append({
                "id": len(detections) + 1,
                "class_id": label["id"],
                "class_code": label["code"],
                "class_name": label["name"],
                "alert": label["alert"],
                "confidence": score,
                "box": [left, top, right, bottom],
            })

        return {
            "image": {"width": width, "height": height, "data_url": data_url},
            "model_id": self.model_id,
            "model": MODELS[self.model_id][0],
            "dataset": self.dataset_name,
            "threshold": self.threshold,
            "inference_ms": inference_ms,
            "detections": detections,
        }


@dataclass(frozen=True)
class DemoCheckpoint:
    model_id: str
    dataset: Path
    path: Path
    digest: str
    threshold: float


def read_demo_run(root, run_path, dataset_name=DATASET_NAME):
    dataset_rel = Path("data/processed") / dataset_name
    dataset = project_path(root, dataset_rel)
    run = project_path(project_path(root, "outputs/train"), project_path(root, run_path))
    config = read_json(run / "configuration.json")
    if (config["dataset"] != dataset_rel.as_posix() or config["purpose"] != "train" or config["test_used"] is not False
            or tuple(config["class_names"]) != DATASETS[dataset_name]
            or config["annotation_scope"] != "original_source_void_only"
            or sha256(dataset / "ignore_regions.json") != config["ignore_regions_sha256"]
            or sha256(dataset / "lock.json") != config["lock_sha256"]
            or sha256(dataset / "manifest.csv") != config["manifest_sha256"]):
        raise ValueError("Demo run metadata differs from the locked training configuration")
    if dataset_name == DATASET_V3:
        lock = read_json(dataset / "lock.json")
        manifest = read_csv(dataset / "manifest.csv")
        val = [r["image_id"] for r in manifest if r["split"] == "val"]
        train = [r["image_id"] for r in manifest if r["split"] == "train" and r["ignore_full_image"] == "0"]
        if (lock["dataset_version"] != dataset_name or config["splits"] != lock["splits"]
                or config["development_ids"] != {"val": val, "train": train}
                or config["samples_per_epoch"] != len(train) or config["precision"] != "fp32"
                or config["seed"] != 42 or config["policy"] not in ("A", "B", "C", "D")):
            raise ValueError("Invalid V3 demonstration protocol")
    selections = read_json(run / "validation_results.json")
    if "yolo26n" in selections and config["pretrained"]["yolo26n"]["file"] != "yolo26n.pt":
        raise ValueError("YOLO26n selection has no matching pretrained checkpoint provenance")
    return dataset, run, config["input_sizes"], selections


def validate_checkpoint(model_id, dataset, run, input_sizes, validation_results):
    name, size, filename, minimum = MODELS[model_id]
    if input_sizes[model_id] != size:
        raise ValueError(f"Unexpected {name} input size in the training configuration")

    selected = validation_results[model_id]
    if (selected["validation_images"] != read_json(dataset / "lock.json")["splits"]["val"]["images"]
            or selected["threshold_selection"] != "Maximum micro F1 on validation at IoU 0.50"):
        raise ValueError(f"{name} threshold was not selected on the locked validation split")
    if read_json(run / model_id / "selection.json") != selected:
        raise ValueError(f"{name} selection differs from the saved validation selection")
    if dataset.name == DATASET_V3:
        predictions = project_path(run / model_id, "validation_predictions.json")
        if sha256(predictions) != selected["validation_predictions_sha256"]:
            raise ValueError(f"{name} validation predictions differ from the selected model")
    checkpoint = project_path(run / model_id, run / selected["checkpoint"])
    digest = selected["checkpoint_sha256"]
    if checkpoint != run / model_id / filename or sha256(checkpoint) != digest:
        raise ValueError(f"{name} checkpoint differs from the saved validation checkpoint")
    threshold = selected["threshold"]
    if type(threshold) not in (int, float) or not minimum <= threshold <= 1:
        raise ValueError(f"Invalid {name} confidence threshold from validation")
    return DemoCheckpoint(model_id, dataset, checkpoint, digest, threshold)


def load_demo_model(root, checkpoint, device):
    import torch

    if sha256(checkpoint.path) != checkpoint.digest:
        raise ValueError(f"Checkpoint for {checkpoint.model_id} changed after validation")
    if device == "auto":
        device = "0" if torch.cuda.is_available() else "cpu"
    dataset_name = checkpoint.dataset.name
    classes = DATASETS[dataset_name]
    if checkpoint.model_id == "ssdlite":
        from .train_ssdlite import _inference_mode, _load_inference_model

        device = "cuda:0" if device == "0" else device
        _, model = _load_inference_model(checkpoint.dataset, checkpoint.path, device,
                                         SSD_IMAGE_SIZE, class_names=classes)
        _inference_mode(model)
    else:
        _, _, model, _ = _load_detector(checkpoint.dataset, checkpoint.path, classes)
        if checkpoint.model_id == "yolo26n" and not model.model.end2end:
            raise ValueError("Expected an end-to-end YOLO26n checkpoint")
    output = project_path(root, "runtime/web_demo")
    if dataset_name == DATASET_V3:
        output = project_path(output, "v3")
    return ShelfDetector(model, checkpoint.threshold, device, output, checkpoint.model_id, dataset_name)


class DemoModels:
    def __init__(self, root, run_path, device, yolo26_run=None, dataset_name=DATASET_NAME, report_dir=None):
        self.root = root
        self.dataset_name = dataset_name
        self.default_model = MODEL_ID
        self.device = device
        self.checkpoints = {}
        self.messages = {}
        self.detectors = {}
        self.load_lock = Lock()
        self.model_ids = BASE_MODELS
        self.report_models = BASE_MODELS
        self.report_dir = project_path(root, "deliverables")
        self.report_sources = None
        self.runs = {}
        self.dataset_verified = dataset_name == DATASET_NAME
        if dataset_name == DATASET_V3:
            self._v3_report(report_dir or "deliverables/v3")
            return
        if dataset_name != DATASET_NAME or report_dir is not None:
            raise ValueError("Unexpected dataset or V3 report directory in a legacy launch")
        self._register(run_path, BASE_MODELS)

        # A separate, explicitly selected run can extend the original comparison.
        # Never infer readiness from a directory name or from an in-progress run.
        try:
            if yolo26_run is None:
                pointer = project_path(root, YOLO26_POINTER)
                if not pointer.is_file():
                    return
                yolo26_run = read_json(pointer)["run"]
        except INVALID_ARTIFACT:
            LOGGER.warning("Could not read the optional YOLO26n run pointer", exc_info=True)
            return
        self.model_ids = (*BASE_MODELS, "yolo26n")
        self._register(yolo26_run, ("yolo26n",))
        if self.ready("yolo26n"):
            self._select_report(run_path, yolo26_run)

    def _v3_report(self, report_dir):
        """Use only explicitly exported V3 runs. Never fall back to V2 artifacts."""
        self.model_ids = tuple(MODELS)
        self.report_models = ()
        self.report_sources = {}
        self.report_files = {}
        self.report_hash = None
        self.report_dir = project_path(self.report_dir, project_path(self.root, report_dir))
        try:
            verify_v3(self.root, project_path(self.root, Path("data/processed") / DATASET_V3))
            self.dataset_verified = True
            metadata = project_path(self.report_dir, "metadata.json")
            if not metadata.is_file():
                return
            self.report_hash = sha256(metadata)
            report = read_json(metadata)
            if (report["dataset"] != DATASET_V3 or tuple(report["class_names"]) != DATASETS[DATASET_V3]
                    or report["seed"] != 42 or report["default_model"] not in MODELS
                    or not isinstance(report["runs"], dict) or set(report["runs"]) != set(MODELS)
                    or not isinstance(report["sources"], dict) or not isinstance(report["files"], dict)):
                raise ValueError("Unexpected V3 report metadata")
            self.default_model = report["default_model"]
            self.report_sources = report["sources"]
            self.report_files = report["files"]
            metrics = {}
            for model_id in self.model_ids:
                selections = self._register(report["runs"][model_id], (model_id,))
                if self.ready(model_id):
                    metrics[model_id] = selections[model_id]["metrics"]
            if all(self.ready(key) for key in self.model_ids):
                from .v3_protocol import choose_web

                if choose_web(metrics) != self.default_model:
                    raise ValueError("The V3 demo model must be selected on validation")
                self.report_models = self.model_ids
        except INVALID_ARTIFACT:
            self.checkpoints.clear()
            self.runs.clear()
            LOGGER.warning("Could not verify the V3 export", exc_info=True)

    def check_v3_artifacts(self):
        if (self.report_models != self.model_ids
                or sha256(project_path(self.report_dir, "metadata.json")) != self.report_hash):
            raise ValueError("Incomplete or changed V3 report")
        for name in REPORT_FILES:
            if sha256(project_path(self.report_dir, name)) != self.report_files[name]:
                raise ValueError(f"Changed V3 report file: {name}")
        for checkpoint in self.checkpoints.values():
            if sha256(checkpoint.path) != checkpoint.digest:
                raise ValueError("Changed V3 checkpoint")

    def _register(self, run_path, model_ids):
        try:
            run = read_demo_run(self.root, run_path, self.dataset_name)
            if self.dataset_name == DATASET_V3:
                for name in ("configuration.json", "validation_results.json"):
                    source = project_path(run[1], name)
                    if sha256(source) != self.report_sources[source.relative_to(self.root).as_posix()]:
                        raise ValueError(f"V3 model provenance mismatch for {name}")
        except INVALID_ARTIFACT:
            LOGGER.warning("Could not validate the locked demo run", exc_info=True)
            return
        for model_id in model_ids:
            try:
                self.checkpoints[model_id] = validate_checkpoint(model_id, *run)
                self.runs[model_id] = project_path(self.root, run_path)
            except INVALID_ARTIFACT:
                LOGGER.warning("Could not validate demo checkpoint for %s", model_id, exc_info=True)
                self.messages[model_id] = "Không tìm thấy hoặc không xác minh được checkpoint đã khóa."
        if self.dataset_name == DATASET_V3:
            return run[3]

    def _select_report(self, run_path, yolo26_run):
        # Keep all charts on the same generation, even if a new export is incomplete.
        try:
            directory = project_path(self.report_dir, "yolo26n")
            metadata = project_path(directory, "metadata.json")
            if not metadata.is_file():
                return
            report = read_json(metadata)
            for key, path in (("baseline_run", run_path), ("run", yolo26_run)):
                if project_path(self.root, report[key]) != project_path(self.root, path):
                    raise ValueError(f"Chart metadata refers to another {key}")
            for name in REPORT_FILES:
                if sha256(project_path(directory, name)) != report["files"][name]:
                    raise ValueError(f"Chart digest mismatch for {name}")
            sources = report.get("sources", {})
            if not isinstance(sources, dict):
                raise ValueError("Invalid comparison sources")
        except INVALID_ARTIFACT:
            LOGGER.warning("Keeping the original report because the YOLO26n export could not be verified", exc_info=True)
            return
        self.report_dir = directory
        self.report_models = self.model_ids
        self.report_sources = sources

    def ready(self, model_id):
        checkpoint = self.checkpoints.get(model_id)
        return checkpoint is not None and checkpoint.path.is_file()

    def unavailable_message(self, model_id):
        return self.messages.get(model_id, "Không tìm thấy checkpoint hoặc hồ sơ huấn luyện đã khóa.")

    def get(self, model_id):
        with self.load_lock:
            if model_id not in self.detectors:
                self.detectors[model_id] = load_demo_model(self.root, self.checkpoints[model_id], self.device)
            return self.detectors[model_id]


def load_sample_gallery(dataset):
    manifest = project_path(dataset, "manifest.csv")
    lock = read_json(project_path(dataset, "lock.json"))
    if (dataset.name not in DATASETS or lock["dataset_version"] != dataset.name or lock["source"] != "policenta_v15"
            or lock["metadata_sha256"]["manifest.csv"] != sha256(manifest)):
        raise ValueError("Sample gallery manifest does not match the Policenta dataset lock")

    entries = {}
    for row in read_csv(manifest):
        if row["split"] != "val":
            continue
        code, image_id, digest = row["code"], row["image_id"], row["sha256"]
        relative_image = Path("images/val") / f"{image_id}.jpg"
        if (not re.fullmatch(r"P\d{3}", code) or not re.fullmatch(r"[0-9a-f]+", image_id)
                or not re.fullmatch(r"[0-9a-f]{64}", digest) or code in entries
                or relative_image.as_posix() != row["image_path"]):
            raise ValueError(f"Invalid validation image entry for {code}")
        entries[code] = (FEATURED_SAMPLE_NAMES.get(code, "Ảnh kệ"), relative_image, digest)
    if len(entries) != lock["splits"]["val"]["images"] or (dataset.name == DATASET_V3 and len(entries) != 197):
        raise ValueError("Sample gallery size does not match the locked validation split")
    featured = {code: entries.pop(code) for code in FEATURED_SAMPLE_NAMES if code in entries}
    return featured | dict(sorted(entries.items()))


def create_app(root=None, *, run_path=RUN_PATH, device="auto", yolo26_run=None, dataset_name=DATASET_NAME, report_dir=None):
    if root is None:
        root = configure()
    if dataset_name not in DATASETS:
        raise ValueError("Unsupported Policenta demo dataset")
    if dataset_name == DATASET_V3 and (yolo26_run is not None or run_path != RUN_PATH):
        raise ValueError("Select the V3 runs using report metadata only")
    if dataset_name == DATASET_NAME and report_dir is not None:
        raise ValueError("A V3 report requires the V3 dataset")

    from fastapi import FastAPI, HTTPException, Query, Request
    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    class DemoStaticFiles(StaticFiles):
        def file_response(self, full_path, stat_result, scope, status_code=200):
            # UI files keep their URLs between releases. Same-size edits can also
            # retain timestamps, so never answer a stale validator with a 304.
            if Path(full_path).suffix.lower() in {".css", ".js", ".mjs"}:
                return FileResponse(full_path, status_code=status_code, stat_result=stat_result,
                                    headers={"Cache-Control": "no-store"})
            return super().file_response(full_path, stat_result, scope, status_code)

    @asynccontextmanager
    async def lifespan(app):
        app.state.models = await run_in_threadpool(DemoModels, root, run_path, device, yolo26_run, dataset_name, report_dir)
        try:
            if not app.state.models.dataset_verified:
                raise ValueError("V3 lock verification failed")
            app.state.sample_gallery = await run_in_threadpool(load_sample_gallery, dataset)
        except (OSError, ValueError, KeyError, RuntimeError, TypeError):
            LOGGER.warning("Could not verify the locked Policenta sample gallery", exc_info=True)
            app.state.sample_gallery = {}
        yield

    api = FastAPI(title="PS MART Shelf AI", lifespan=lifespan, docs_url=None, redoc_url=None)
    templates = project_path(root, "templates/web_demo")
    dataset = project_path(root, Path("data/processed") / dataset_name)
    api.mount("/static", DemoStaticFiles(directory=templates / "static", check_dir=False), name="static")

    def error(status, code, message):
        return HTTPException(status_code=status, detail={"code": code, "message": message})

    def select_models(request, model_id):
        if model_id not in MODELS:
            raise error(422, "unsupported_model", "Hãy chọn một mô hình trong danh sách nhận diện.")
        return request.app.state.models

    def file_response(path, media_type):
        if not path.is_file():
            raise error(404, "asset_missing", "Tệp minh họa chưa có trong workspace.")
        return FileResponse(path, media_type=media_type)

    def checked_summary():
        registry = api.state.models
        if dataset_name == DATASET_V3:
            registry.check_v3_artifacts()
        return experiment_summary(registry, dataset, MODELS, class_metadata(dataset_name), RUN_PATH)

    def report_file(name, media_type):
        if dataset_name == DATASET_V3:
            try:
                checked_summary()
            except INVALID_ARTIFACT:
                LOGGER.warning("Unverified V3 report download", exc_info=True)
                raise error(503, "results_unavailable", "Chưa xác minh được báo cáo V3.")
        return file_response(project_path(api.state.models.report_dir, name), media_type)

    def validated_sample_path(entry):
        _, relative_image, digest = entry
        try:
            path = project_path(dataset, relative_image)
            return path if sha256(path) == digest else None
        except (OSError, RuntimeError):
            return None

    @api.get("/", include_in_schema=False)
    def home():
        response = file_response(templates / "index.html", "text/html")
        response.headers["Cache-Control"] = "no-store"
        return response

    @api.get("/baseline-comparison.png", include_in_schema=False)
    def chart_png():
        return report_file("baseline_comparison.png", "image/png")

    @api.get("/baseline-comparison.pdf", include_in_schema=False)
    def chart_pdf():
        return report_file("baseline_comparison.pdf", "application/pdf")

    @api.get("/charts/{name}", include_in_schema=False)
    def report_chart(name: str):
        media_type = REPORT_CHARTS.get(name)
        if media_type is None:
            raise error(404, "asset_missing", "Không tìm thấy biểu đồ này.")
        return report_file(name, media_type)

    @api.get("/demo-sample.jpg", include_in_schema=False)
    def sample(request: Request):
        return gallery_sample(request, DEFAULT_SAMPLE)

    @api.get("/api/samples")
    def list_samples(request: Request, page: int = Query(1, ge=1), q: str = Query("", max_length=100)):
        query = q.strip().casefold()
        matches = [(code, entry) for code, entry in request.app.state.sample_gallery.items()
                   if not query or query in f"{code} {entry[0]}".casefold()]
        total = len(matches)
        total_pages = max(1, ceil(total / SAMPLE_PAGE_SIZE))
        page = min(page, total_pages)
        offset = (page - 1) * SAMPLE_PAGE_SIZE
        # Keep page membership stable even if a file is unavailable or its bytes changed.
        samples = [{"id": code, "name": entry[0], "url": f"/demo-samples/{code}.jpg"}
                   for code, entry in matches[offset:offset + SAMPLE_PAGE_SIZE]
                   if validated_sample_path(entry) is not None]
        return {"samples": samples, "page": page, "total_pages": total_pages, "total": total}

    if dataset_name == DATASET_V3:
        @api.get("/api/samples/index")
        def validation_gallery(request: Request):
            from .web_gallery import sample_index

            try:
                return sample_index(dataset, request.app.state.sample_gallery)
            except (*INVALID_ARTIFACT, IndexError, OverflowError):
                LOGGER.warning("Could not verify the V3 validation gallery", exc_info=True)
                raise error(503, "gallery_unavailable", "Chưa xác minh được nhãn của thư viện validation.")

    @api.get("/demo-samples/{sample_id}.jpg", include_in_schema=False)
    def gallery_sample(request: Request, sample_id: str):
        entry = request.app.state.sample_gallery.get(sample_id)
        path = validated_sample_path(entry) if entry is not None else None
        if path is None:
            raise error(404, "sample_missing", "Không tìm thấy ảnh minh họa Policenta đã khóa.")
        return file_response(path, "image/jpeg")

    @api.get("/api/samples/{code}/reference")
    def sample_reference(request: Request, code: str):
        entry = request.app.state.sample_gallery.get(code)
        path = validated_sample_path(entry) if entry is not None else None
        if path is None:
            raise error(404, "sample_missing", "Không tìm thấy ảnh validation đã khóa.")
        try:
            return reference_labels(dataset, code, path)
        except INVALID_ARTIFACT:
            LOGGER.warning("Could not verify validation labels for %s", code, exc_info=True)
            raise error(503, "reference_unavailable", "Chưa xác minh được nhãn tham chiếu của ảnh này.")

    @api.get("/api/experiments")
    def experiments(request: Request):
        try:
            return checked_summary()
        except INVALID_ARTIFACT:
            LOGGER.warning("Could not verify experiment results", exc_info=True)
            raise error(503, "results_unavailable", "Chưa xác minh được số liệu thực nghiệm.")

    if dataset_name == DATASET_V3:
        @api.get("/api/experiments/development")
        def development():
            from .web_development import development_summary

            try:
                checked_summary()
                return development_summary(api.state.models, MODELS)
            except (*INVALID_ARTIFACT, IndexError, OverflowError):
                LOGGER.warning("Could not verify V3 development evidence", exc_info=True)
                raise error(503, "development_unavailable", "Chưa xác minh được số liệu huấn luyện và validation.")

    @api.get("/api/model")
    def model_status(request: Request, model: str | None = None):
        if model is None:
            model = request.app.state.models.default_model
        return describe_model(select_models(request, model), model)

    @api.post("/api/detect")
    async def detect(request: Request, model: str | None = None):
        if model is None:
            model = request.app.state.models.default_model
        models = select_models(request, model)
        if not models.ready(model):
            raise error(503, "model_unavailable", models.unavailable_message(model))

        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type not in UPLOAD_MEDIA_TYPES:
            raise error(415, "unsupported_media_type", "Hãy gửi ảnh JPEG, PNG hoặc WebP trực tiếp.")
        too_large = "Ảnh vượt quá giới hạn 12 MB. Hãy chọn ảnh nhỏ hơn."
        length = request.headers.get("content-length")
        if length and length.isdecimal() and int(length) > MAX_UPLOAD_BYTES:
            raise error(413, "image_too_large", too_large)

        contents = bytearray()
        async for chunk in request.stream():
            if len(contents) + len(chunk) > MAX_UPLOAD_BYTES:
                raise error(413, "image_too_large", too_large)
            contents.extend(chunk)
        if not contents:
            raise error(422, "image_required", "Hãy chọn một ảnh kệ để nhận diện.")

        try:
            detector = await run_in_threadpool(models.get, model)
        except Exception as exc:
            LOGGER.exception("Could not load demo checkpoint for %s", model)
            raise error(503, "model_unavailable", "Không tải được mô hình đã chọn. Hãy kiểm tra checkpoint.") from exc
        try:
            return await run_in_threadpool(detector.analyze, contents)
        except InvalidImage as exc:
            raise error(422, "invalid_image", str(exc)) from exc
        except Exception as exc:
            LOGGER.exception("Shelf image inference failed")
            raise error(500, "inference_failed", "Không xử lý được ảnh. Hãy thử lại với ảnh khác.") from exc

    return api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "0"))
    parser.add_argument("--dataset", choices=tuple(DATASETS),
                        help="Default: Policenta V3. Use policenta_void_g1_g5_v2 for the legacy five-class demo.")
    parser.add_argument("--report-dir", type=Path, help="V3 export directory beneath deliverables (default: deliverables/v3)")
    parser.add_argument("--yolo26-run", type=Path, help="Use this completed YOLO26n run instead of the web pointer")
    args = parser.parse_args()
    if args.dataset is None:
        args.dataset = DATASET_NAME if args.yolo26_run is not None else DATASET_V3
    if (args.dataset == DATASET_V3 and args.yolo26_run is not None
            or args.dataset == DATASET_NAME and args.report_dir is not None):
        parser.error("--report-dir is for V3 only, --yolo26-run is for V2 only")
    root = configure()

    import uvicorn

    app = create_app(root, device=args.device, yolo26_run=args.yolo26_run,
                     dataset_name=args.dataset, report_dir=args.report_dir)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
