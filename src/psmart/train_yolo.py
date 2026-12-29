"""Train and evaluate YOLO11n, YOLO11s and YOLO26n on the locked project split."""

import csv
import json
import math
import os
import shutil
from functools import partial
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from .bootstrap import configure, project_path
from .build_public_v0 import read_json, sha256
from .v3_policy import TrainPolicy, check_supervision


INFERENCE_CONFIDENCE = 0.001
INFERENCE_IOU = 0.7
MAX_DETECTIONS = 100


def augmentation_options(light):
    if light:
        return {"hsv_v": 0.15, "degrees": 3.0, "scale": 0.10}
    return {"hsv_v": 0.0, "degrees": 0.0, "scale": 0.0}


def _load_ultralytics(root):
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"

    import ultralytics
    from ultralytics.utils import AUTOINSTALL, ONLINE, SETTINGS, SETTINGS_FILE

    settings_path = project_path(root, SETTINGS_FILE)
    if ONLINE or AUTOINSTALL or not settings_path.is_relative_to(project_path(root, ".config/ultralytics")):
        raise RuntimeError("Ultralytics must run offline with project-local settings and autoinstall disabled")
    integrations = ("sync", "clearml", "comet", "dvc", "hub", "mlflow", "neptune", "raytune", "tensorboard", "wandb")
    SETTINGS.update({**dict.fromkeys(integrations, False),
                     "datasets_dir": str(project_path(root, "data/processed")),
                     "weights_dir": str(project_path(root, "models/pretrained")),
                     "runs_dir": str(project_path(root, "outputs/train"))})
    return ultralytics


def _class_names(dataset, requested):
    from .policenta_detector_data import CLASSES, read_class_names

    config = dataset / "data_spec.yaml"
    if not config.is_file():
        if requested is not None or dataset.name in CLASSES:
            raise ValueError("A class list requires the locked partial-supervision data specification")
        return None

    names = read_class_names(dataset)
    if requested is not None and names != tuple(requested):
        raise ValueError("Class list differs from the locked data specification")
    return names


def _stage_development(root, dataset, splits, staging, class_names=None):
    import yaml

    for split in ("train", "val"):
        image_dir = staging / "images" / split
        label_dir = staging / "labels" / split
        image_dir.mkdir(parents=True)
        label_dir.mkdir(parents=True)
        for row in splits[split]:
            image = Path("images") / split / f"{row['image_id']}.jpg"
            label = Path("labels") / split / f"{row['image_id']}.txt"
            if row["split"] != split or (Path(row["image_path"]), Path(row["label_path"])) != (image, label):
                raise ValueError(f"Unexpected development data pair for {row['image_id']} in {split}")
            for relative, expected_hash in ((image, row["sha256"]), (label, row["label_sha256"])):
                source = project_path(root, dataset / relative)
                destination = project_path(root, staging / relative)
                if source != dataset / relative or destination != staging / relative or destination.exists():
                    raise ValueError(f"Redirected or repeated development data file: {relative}")
                shutil.copyfile(source, destination)
                if sha256(destination) != expected_hash:
                    raise ValueError(f"Unexpected development data hash: {relative}")
            if class_names is not None and len(class_names) == 3:
                check_supervision(row)
                if (staging / label).read_text(encoding="ascii").splitlines() != json.loads(row["label_rows"]):
                    raise ValueError(f"YOLO policy targets disagree with locked labels: {row['image_id']}")

    data_yaml = staging / "train_val.yaml"
    names = dict(enumerate(class_names or ("empty_space",)))
    config = {"path": staging.as_posix(), "train": "images/train", "val": "images/val", "names": names, "nc": len(names)}
    data_yaml.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return data_yaml


def _verify_loaders(trainer, splits, staging):
    for split, loader in (("train", trainer.train_loader), ("val", trainer.test_loader)):
        expected = {staging / row["image_path"]: int(row["box_count"]) for row in splits[split]}
        dataset = loader.dataset
        loaded = {Path(path).resolve(): len(label["cls"])
                  for path, label in zip(dataset.im_files, dataset.labels, strict=True)}
        if len(dataset.im_files) != len(splits[split]) or loaded != expected:
            raise RuntimeError(f"Ultralytics {split} data loader differs from the locked manifest")
        print(f"Verified YOLO {split} loader: {len(loaded)} images, {sum(loaded.values())} boxes", flush=True)


def _history(path):
    with path.open(encoding="utf-8", newline="") as handle:
        rows = [{key.strip(): float(value) for key, value in row.items()} for row in csv.DictReader(handle)]
    if not rows or any(not math.isfinite(value) for row in rows for value in row.values()):
        raise RuntimeError(f"Invalid Ultralytics training history at {path}")
    return rows


def train(root, dataset, splits, weights, output, *, epochs, batch, seed, device, patience, image_size,
          light_augmentation=False, class_names=None, policy="A"):
    """Fine-tune one YOLO variant and return its best validation checkpoint."""
    if root != configure():
        raise RuntimeError("Run YOLO with the project environment")
    if not weights.is_absolute():
        raise ValueError("Provide an absolute local YOLO checkpoint path")
    pretrained = project_path(root, "models/pretrained")
    weights = project_path(root, weights)
    if weights.parent != pretrained or weights.name not in ("yolo11n.pt", "yolo11s.pt", "yolo26n.pt") or not weights.is_file():
        raise FileNotFoundError(f"Expected an official local YOLO checkpoint: {weights}")
    records = read_json(project_path(root, pretrained / "checkpoints.json"))
    expected_hash = next((record["sha256"] for record in records.values() if record["file"] == weights.name), None)
    if sha256(weights) != expected_hash:
        raise ValueError(f"Pretrained checkpoint hash differs from the registry: {weights}")

    dataset = project_path(root, dataset)
    class_names = _class_names(dataset, class_names)
    end_to_end = weights.name == "yolo26n.pt"
    if end_to_end and not class_names:
        raise ValueError("YOLO26n requires locked class and ignore definitions")
    v3 = class_names is not None and len(class_names) == 3
    if class_names and light_augmentation:
        raise ValueError("Use V3 policy C or D for synchronized target and ignore augmentation")
    if not v3 and policy != "A":
        raise ValueError("Policies B-D require the locked three-class dataset")
    output = project_path(root, output)
    if not output.is_relative_to(project_path(root, "outputs/train")):
        raise ValueError(f"YOLO output must be under outputs/train: {output}")
    output.mkdir(parents=True, exist_ok=True)
    staging = project_path(root, output / "input")
    native_output = project_path(root, output / "train")
    if staging != output / "input" or native_output != output / "train" or native_output.exists():
        raise ValueError(f"YOLO run needs unused output paths under {output}")
    staging.mkdir()
    data_yaml = _stage_development(root, dataset, splits, staging, class_names)

    ultralytics = _load_ultralytics(root)
    from ultralytics.data import utils as data_utils

    trainer = None
    schedule = TrainPolicy(splits["train"], seed, policy, output) if v3 else None
    if class_names:
        from .train_yolo_partial import PartialDetectionTrainer

        trainer = partial(PartialDetectionTrainer, splits=splits, class_names=class_names, schedule=schedule)
    model = ultralytics.YOLO(str(weights), task="detect")
    if bool(model.model.end2end) != end_to_end:
        raise RuntimeError(f"Unexpected YOLO detection head for {weights.name}")
    model.add_callback("on_train_start", lambda trainer: _verify_loaders(trainer, splits, staging))
    observed_batches = 0
    best_epoch = {}

    def check_loss(trainer):
        nonlocal observed_batches
        observed_batches += 1
        if trainer.batch_size != batch:
            raise RuntimeError(f"Ultralytics changed the agreed batch size to {trainer.batch_size}")
        components = trainer.loss_items.detach().float().cpu().tolist()
        if not all(map(math.isfinite, [float(trainer.loss.detach()), *components])):
            raise RuntimeError(f"Non-finite training loss during epoch {trainer.epoch + 1}")

    def record_best(trainer):
        if trainer.fitness == trainer.best_fitness:
            best_epoch.update(epoch=trainer.epoch + 1, fitness=float(trainer.fitness))

    model.add_callback("on_train_batch_end", check_loss)
    model.add_callback("on_model_save", record_best)
    if schedule is not None:
        def start_epoch(trainer):
            schedule.begin(trainer.epoch + 1)
            trainer.start_updates = trainer.ema.updates
            trainer.start_skipped = trainer.skipped_ignored_batches

        def end_epoch(trainer):
            schedule.finish(trainer.ema.updates - trainer.start_updates,
                            trainer.skipped_ignored_batches - trainer.start_skipped)

        model.add_callback("on_train_epoch_start", start_epoch)
        model.add_callback("on_train_epoch_end", end_epoch)
    augmentation = augmentation_options(light_augmentation)
    with patch.object(data_utils, "check_font", return_value=None):
        model.train(trainer=trainer, data=str(data_yaml), project=str(output), name="train", exist_ok=False,
                    device=device, epochs=epochs, imgsz=image_size, batch=batch, nbs=batch,
                    seed=seed, workers=0, amp=False, deterministic=True, patience=patience,
                    optimizer="AdamW", lr0=0.001, warmup_epochs=0, cache=False, split="val",
                    val=True, plots=False, save=True, save_period=-1, pretrained=True,
                    mosaic=0, close_mosaic=0, mixup=0, cutmix=0, copy_paste=0,
                    translate=0, shear=0, perspective=0,
                    flipud=0, fliplr=0, bgr=0, hsv_h=0, hsv_s=0, multi_scale=0,
                    conf=INFERENCE_CONFIDENCE, iou=INFERENCE_IOU, max_det=MAX_DETECTIONS,
                    **augmentation)

    trainer = model.trainer
    checkpoint = project_path(root, trainer.best)
    if checkpoint != native_output / "weights" / "best.pt" or not checkpoint.is_file() or not best_epoch:
        raise RuntimeError(f"Ultralytics did not create a best validation checkpoint under {native_output}")
    history_path = project_path(root, trainer.csv)
    history = _history(history_path)
    completed_epochs = trainer.epoch + 1
    if len(history) != completed_epochs or not math.isfinite(best_epoch["fitness"]) or trainer.ema.updates < 1:
        raise RuntimeError(f"Incomplete Ultralytics training evidence under {native_output}")
    metadata = {
        "epochs_requested": epochs,
        "epochs_completed": completed_epochs,
        "batches_observed": observed_batches,
        "optimizer_updates": trainer.ema.updates,
        "stopping_reason": "validation_patience" if completed_epochs < epochs else "epoch_budget",
        "checkpoint_objective": "project_validation_map50_95" if class_names else "ultralytics_validation_box_map_50_95",
        "best_epoch": best_epoch["epoch"],
        "best_validation_map_50_95": best_epoch["fitness"],
        "history": history,
        "history_path": str(history_path),
        "native_config_path": str(native_output / "args.yaml"),
        "image_size": image_size,
        "augmentation": augmentation,
        "preprocessing": ("Fixed Ultralytics letterbox for input, targets, and ignore boxes, with predictions in original pixels"
                          if class_names else "Ultralytics letterbox with original-coordinate box scaling"),
        "precision": "float32",
        "ultralytics_version": ultralytics.__version__,
        "postprocessing": "native_one_to_one_no_nms" if end_to_end else "best_class_nms",
        "box_auxiliary_loss": "normalized_l1" if end_to_end else "dfl",
    }
    if class_names:
        metadata["fully_ignored_batches_skipped"] = trainer.skipped_ignored_batches
        if trainer.ema.updates + trainer.skipped_ignored_batches != observed_batches:
            raise RuntimeError("YOLO batches differ from observed optimizer updates and skipped batches")
    if schedule is not None:
        metadata.update(schedule.metadata(), optimizer="AdamW", learning_rate=0.001, batch_size=batch,
                        patience=patience, class_names=list(class_names), native_augmentation=augmentation)
    return checkpoint, metadata


def _load_detector(dataset, checkpoint, class_names=None):
    root = configure()
    dataset = project_path(root, dataset)
    checkpoint = project_path(root, checkpoint)
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Missing local YOLO checkpoint: {checkpoint}")
    class_names = _class_names(dataset, class_names)
    ultralytics = _load_ultralytics(root)
    model = ultralytics.YOLO(str(checkpoint), task="detect")
    if class_names is not None and model.names != dict(enumerate(class_names)):
        raise ValueError(f"YOLO checkpoint class names differ from the dataset: {checkpoint}")
    return dataset, checkpoint.parent.parent, model, class_names


def _predict_image(model, dataset, output, row, *, device, image_size, threshold, class_names):
    source = project_path(dataset, row["image_path"])
    if not source.is_file():
        raise FileNotFoundError(f"Missing locked prediction image: {source}")
    width, height = int(row["width"]), int(row["height"])
    shape_options = {"rect": False} if class_names is not None else {}
    result, = model.predict(source=str(source), device=device, imgsz=image_size, batch=1,
                            conf=INFERENCE_CONFIDENCE, iou=INFERENCE_IOU, max_det=MAX_DETECTIONS,
                            half=False, save=False, verbose=False, project=str(output), name="predict", **shape_options)
    if Path(result.path).resolve() != source or tuple(result.orig_shape) != (height, width):
        raise RuntimeError(f"Unexpected prediction source or coordinate space: {source}")
    boxes, scores, class_ids = [], [], []
    class_count = len(class_names) if class_names is not None else 1
    for x1, y1, x2, y2, score, class_id in result.boxes.data.cpu().tolist():
        if not (0 <= class_id < class_count and class_id.is_integer() and 0 <= score <= 1
                and 0 <= x1 <= x2 <= width and 0 <= y1 <= y2 <= height):
            raise RuntimeError(f"Invalid original-pixel YOLO prediction: {source}")
        if x1 < x2 and y1 < y2 and score >= threshold:
            boxes.append([x1, y1, x2, y2])
            scores.append(score)
            class_ids.append(int(class_id))
    model_ms = result.speed["inference"] + result.speed["postprocess"]
    prediction = {"image_id": row["image_id"], "boxes": boxes, "scores": scores}
    if class_names is not None:
        prediction["class_ids"] = class_ids
    return prediction, model_ms


def predict(dataset, rows, checkpoint, *, device, image_size, class_names=None):
    """Predict and validate boxes in the original image pixel coordinates."""
    dataset, output, model, class_names = _load_detector(dataset, checkpoint, class_names)
    return [_predict_image(model, dataset, output, row, device=device, image_size=image_size,
                           threshold=INFERENCE_CONFIDENCE, class_names=class_names)[0] for row in rows]


def benchmark(dataset, rows, checkpoint, *, device, image_size, threshold, class_names=None):
    """Measure batch-one FP32 model time and JPEG-to-CPU-boxes time.

    Native profilers synchronize CUDA around forward and postprocessing. Their
    sum measures GPU input through native postprocessing (YOLO11 NMS or
    YOLO26 end-to-end filtering) and original-coordinate GPU boxes.
    End-to-end includes preprocessing, native postprocessing, coordinate scaling,
    CPU transfer, and the same inclusive threshold as the shared evaluator.
    """
    samples = list(rows)
    if not samples:
        return []
    dataset, output, model, class_names = _load_detector(dataset, checkpoint, class_names)
    import torch

    for row in samples[:5] * 2:
        _predict_image(model, dataset, output, row, device=device, image_size=image_size,
                       threshold=threshold, class_names=class_names)
    actual_device = model.predictor.device

    timings = []
    for row in samples:
        if actual_device.type == "cuda":
            torch.cuda.synchronize(actual_device)
        start = perf_counter()
        _, model_ms = _predict_image(model, dataset, output, row, device=device, image_size=image_size,
                                     threshold=threshold, class_names=class_names)
        if actual_device.type == "cuda":
            torch.cuda.synchronize(actual_device)
        end_to_end_ms = (perf_counter() - start) * 1000
        timings.append({"image_id": row["image_id"], "model_ms": model_ms, "end_to_end_ms": end_to_end_ms})
    return timings
