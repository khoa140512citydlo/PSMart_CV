"""Read-only views of locked validation labels and aggregate experimental evidence."""

from collections import defaultdict
from functools import lru_cache
import json
import logging
from math import isfinite
import random
import re

from .bootstrap import project_path
from .build_public_v0 import read_csv, read_json, sha256
from .detection_metrics import NARROW_REFERENCE_LONG_SIDE, NARROW_SHORT_SIDE, _multiclass_truth
from .policenta_detector_data import CLASSES as DATASETS, CLASS_NAMES_V3, DATASET_V3


LOGGER = logging.getLogger(__name__)
_UNAVAILABLE = (OSError, ValueError, KeyError, RuntimeError, TypeError)


def _locked_files(dataset, names):
    lock = read_json(project_path(dataset, "lock.json"))
    if (dataset.name not in DATASETS or lock["dataset_version"] != dataset.name or lock["source"] != "policenta_v15"
            or lock["status"] != "locked_partial_labels"
            or (dataset.name == DATASET_V3 and tuple(lock["class_names"]) != CLASS_NAMES_V3)):
        raise ValueError("Unexpected Policenta package")
    for name in names:
        if sha256(project_path(dataset, name)) != lock["metadata_sha256"][name]:
            raise ValueError(f"Changed package file: {name}")
    return lock


@lru_cache(maxsize=2)
def _validation_index(dataset, digests):
    """Index only the val rows; the cache key includes the verified file digests."""
    manifest = {r["code"]: r for r in read_csv(dataset / "manifest.csv") if r["split"] == "val"}
    labels = defaultdict(list)
    for row in read_csv(dataset / "nhan_theo_void.csv"):
        if row["split"] == "val" and row["yolo_row"]:
            if manifest[row["code"]]["image_id"] != row["image_id"]:
                raise ValueError("Void ledger and validation manifest disagree")
            labels[row["code"]].append((int(row["source_line"]), row["yolo_row"]))
    ignored = read_json(dataset / "ignore_regions.json")
    return {code: (row, labels[code], ignored.get(row["image_id"], [])) for code, row in manifest.items()}


def reference_labels(dataset, code, path):
    """Return source Void coordinates in the same pixel space as the demo's detections."""
    from PIL import Image

    names = ("manifest.csv", "nhan_theo_void.csv", "ignore_regions.json")
    lock = _locked_files(dataset, names)
    class_names = DATASETS[dataset.name]
    manifest, ledger, ignored = _validation_index(dataset, tuple(lock["metadata_sha256"][n] for n in names))[code]
    image_id = manifest["image_id"]
    if (path != dataset / "images/val" / f"{image_id}.jpg"
            or manifest["annotation_scope"] != "original_source_void_only"
            or manifest["label_path"] != f"labels/val/{image_id}.txt"
            or int(manifest["classified_voids"]) != len(ledger)
            or int(manifest["ignored_voids"]) != len(ignored)):
        raise ValueError("Validation reference does not match the source manifest")
    label_path = project_path(dataset, manifest["label_path"])
    rows = label_path.read_text(encoding="ascii").splitlines()
    if rows != [line for _, line in ledger]:
        raise ValueError("Validation labels differ from the locked source Void ledger")
    with Image.open(path) as image:
        # Policenta images are upright. Never project raw annotations onto a rotated preview.
        if image.getexif().get(274, 1) != 1:
            raise ValueError("The locked image needs an orientation transform")
        width, height = image.size
    if dataset.name == DATASET_V3:
        if (manifest["ignore_full_image"] not in ("0", "1") or manifest["confirmed_negative"] not in ("0", "1")
                or any(item["status"] != "ignore" for item in ignored)
                or sha256(label_path) != manifest["label_sha256"]):
            raise ValueError("Missing V3 image supervision status")
        full_image = manifest["ignore_full_image"] == "1"
        negative = manifest["confirmed_negative"] == "1"
        if (bool(rows) + full_image + negative != 1 or (negative and ignored)):
            raise ValueError("Inconsistent V3 image supervision")
    else:
        full_image = not rows
    record = {
        "image_id": image_id, "width": width, "height": height, "label_rows": json.dumps(rows),
        "ignore_boxes": [item["bounds_xyxy"] for item in ignored], "ignore_full_image": full_image,
    }
    boxes, classes, ignored_boxes, _, full = _multiclass_truth([record], len(class_names))[image_id]
    labels = []
    for index, (box, class_id) in enumerate(zip(boxes.tolist(), classes.tolist(), strict=True)):
        group, name = class_names[class_id].split(" ", 1)
        labels.append({"id": index + 1, "source_line": ledger[index][0], "class_id": class_id,
                       "class_code": group, "class_name": name, "box": box})
    return {"id": code, "dataset": dataset.name, "width": width, "height": height, "split": "val", "labels": labels,
            "ignore_full_image": full, "ignore_boxes": ignored_boxes.tolist()}


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid count")
    return value


def _rate(value):
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError("Invalid metric")
    return value


def _quality(record, support, *, partial_class=False):
    counts = {k: _count(record[k]) for k in ("tp", "fp", "fn", "support")}
    if counts["support"] != support or counts["tp"] + counts["fn"] != support:
        raise ValueError("Test support differs from locked labels")
    rates = {}
    for key in ("map50", "map50_95", "precision", "recall", "f1"):
        denominator = counts["tp"] + counts["fp"] if key == "precision" else support
        if partial_class and not denominator:
            if record[key] is not None:
                raise ValueError("A rate with no samples must be absent")
            rates[key] = None
        else:
            rates[key] = _rate(record[key])
    return {**counts, **rates}


def _metrics(record, split, class_names, ignored_images):
    """Whitelist aggregate values. Do not expose image IDs, predictions, file paths or training logs."""
    groups = {}
    if set(record["per_class"]) != set(class_names):
        raise ValueError("Incompatible per-class results")
    for index, name in enumerate(class_names):
        group = record["per_class"][name]
        if group["class_id"] != index:
            raise ValueError("Unexpected class order")
        groups[name] = {"class_id": index, **_quality(group, split[name.split()[0]],
                                                      partial_class=class_names == CLASS_NAMES_V3)}
    overall = _quality(record, sum(group["support"] for group in groups.values()))
    if any(overall[key] != sum(group[key] for group in groups.values()) for key in ("tp", "fp", "fn")):
        raise ValueError("Aggregate and per-class counts disagree")
    confusion = record["confusion_matrix"]
    matrix = [[_count(x) for x in row] for row in confusion["true_by_predicted"]]
    if (tuple(confusion["class_names"]) != class_names or len(matrix) != len(class_names)
            or any(len(row) != len(class_names) for row in matrix)
            or sum(map(sum, matrix)) != _count(record["localization"]["tp"])
            or _count(record["g1_false_alerts"]) != groups[class_names[0]]["fp"]
            or record["fully_ignored_images"] != ignored_images):
        raise ValueError("Incompatible test counts")
    narrow = record["g1_narrow"]
    if (not _count(narrow["tp"]) <= _count(narrow["support"]) <= split["G1"]
            or narrow["tp"] > groups[class_names[0]]["tp"]
            or (narrow["support"] and narrow["recall"] != narrow["tp"] / narrow["support"])):
        raise ValueError("Invalid narrow G1 count")
    summary = {
        **overall, "per_class": groups, "fully_ignored_images": ignored_images,
        "g1_false_alerts": record["g1_false_alerts"],
        "g1_narrow": {"tp": narrow["tp"], "support": narrow["support"],
                      "recall": _rate(narrow["recall"]) if narrow["support"] else None},
        "confusion_matrix": {"class_names": list(class_names), "true_by_predicted": matrix},
    }
    if class_names == CLASS_NAMES_V3:
        loc = record["localization"]
        counts = {k: _count(loc[k]) for k in ("tp", "fp", "fn")}
        if (counts["tp"] != _count(loc["matched_pairs"]) or counts["tp"] + counts["fn"] != overall["support"]
                or counts["tp"] + counts["fp"] != overall["tp"] + overall["fp"]
                or narrow["support"] != split["narrow_g1"]
                or record["evaluated_images"] != split["images"] - ignored_images
                or any(sum(row) > groups[name]["support"] for name, row in zip(class_names, matrix, strict=True))):
            raise ValueError("Invalid localization support")
        summary["localization"] = {**counts, "matched_pairs": counts["tp"],
                                   **{k: _rate(loc[k]) for k in ("precision", "recall", "f1")}}
        conditional = record["conditional_classification"]
        for index, name in enumerate((*class_names, None)):
            group = conditional if name is None else conditional["per_class"][name]
            num = sum(row[i] for i, row in enumerate(matrix)) if name is None else matrix[index][index]
            den = counts["tp"] if name is None else sum(matrix[index])
            if (_count(group["matched_pairs"]) != den or _count(group["correct"]) != num
                    or group["accuracy"] != (num / den if den else None)):
                raise ValueError("Conditional classification differs from matched locations")
        for key in ("ignored_regions", "ignored_predictions", "fully_ignored_predictions", "ignored_source_regions",
                    "confirmed_negative_images", "evaluated_images"):
            summary[key] = _count(record[key])
        if (summary["ignored_source_regions"] != split["ignore"]
                or summary["confirmed_negative_images"] != split["confirmed_negative"]):
            raise ValueError("Supervision counts differ from the V3 lock")
    return summary


def _source(registry, run, relative):
    path = project_path(run, relative)
    if path != run / relative:
        raise ValueError("Redirected evidence")
    if registry.report_sources is not None:
        key = path.relative_to(registry.root).as_posix()
        if sha256(path) != registry.report_sources[key]:
            raise ValueError("Report evidence digest mismatch")
    return read_json(path)


def _timing(registry, run, default_run, val_ids, config):
    if registry.report_sources is not None:
        prefix = run.relative_to(registry.root).as_posix() + "/"
        # Only a latency folder explicitly bound to the current report may supply timing data.
        relative, = [key[len(prefix):] for key in registry.report_sources if key.startswith(prefix)
                     and re.fullmatch(r"latency_[a-zA-Z0-9_-]+/results\.json", key[len(prefix):])]
    elif run == registry.root / default_run:
        # The legacy three-model PDF predates the report metadata file.
        relative = "latency_dm4kbadm/results.json"
    else:
        raise ValueError("No verified timing source")
    timing = _source(registry, run, relative)
    seed = _count(timing["sampling_seed"])
    ids = timing["image_ids"]
    if (timing["split"] != "val" or timing["dataset"] != config["dataset"]
            or timing["manifest_sha256"] != config["manifest_sha256"] or not ids
            or ids != random.Random(seed).sample(val_ids, len(ids))
            or timing["batch"] != 1 or timing["precision"] != "fp32"):
        raise ValueError("Latency sample or timing conditions disagree")
    if registry.dataset_name == DATASET_V3 and (seed != 42 or len(ids) != 40
            or timing["lock_sha256"] != config["lock_sha256"] or tuple(timing["class_names"]) != CLASS_NAMES_V3):
        raise ValueError("Unexpected V3 timing protocol")
    env = timing["environment"]
    if not isinstance(env["gpu"], str) or not env["gpu"]:
        raise ValueError("Missing measurement device")
    conditions = (ids, seed, timing["warmup"], timing["model_ms_scope"], timing["end_to_end_ms_scope"],
                  *(env[k] for k in ("gpu", "driver", "torch", "torchvision", "ultralytics", "cuda_build", "cudnn_version")))
    return conditions, timing


def _timing_values(record, checkpoint, legacy):
    if record["threshold"] != checkpoint.threshold or (
        (not legacy or "checkpoint_sha256" in record) and record["checkpoint_sha256"] != checkpoint.digest
    ):
        raise ValueError("Timing and validation checkpoint differ")
    result = {}
    for key in ("model_ms", "end_to_end_ms"):
        median, p90 = record[key]["median"], record[key]["p90"]
        if not (type(median) in (float, int) and type(p90) in (float, int) and 0 <= median <= p90 and isfinite(p90)):
            raise ValueError("Invalid timing measurement")
        result[key] = {"median": median, "p90": p90}
    return result


def experiment_summary(registry, dataset, specs, classes, default_run):
    lock = _locked_files(dataset, ("manifest.csv", "ignore_regions.json"))
    class_names = DATASETS[dataset.name]
    if registry.dataset_name != dataset.name or tuple(f"{g['code']} {g['name']}" for g in classes) != class_names:
        raise ValueError("Unexpected report dataset or class order")
    v3 = dataset.name == DATASET_V3
    manifest = read_csv(dataset / "manifest.csv")
    test_ids = [r["image_id"] for r in manifest if r["split"] == "test"]
    val_ids = [r["image_id"] for r in manifest if r["split"] == "val"]
    split = lock["splits"]["test"]
    if v3:
        test_rows = [r for r in manifest if r["split"] == "test"]
        if (len(test_ids) != 112 or len(val_ids) != 197 or set(registry.report_models) != set(specs)
                or any(r["ignore_full_image"] not in ("0", "1") for r in test_rows)):
            raise ValueError("Incomplete V3 comparison")
        ignored_images = sum(r["ignore_full_image"] == "1" for r in test_rows)
        if ignored_images != split["fully_ignored"]:
            raise ValueError("Inconsistent fully ignored image count")
    else:
        ignored_images = split["images_without_class"]
    if (len(test_ids) != split["images"] or len(val_ids) != lock["splits"]["val"]["images"]
            or len(set(test_ids + val_ids)) != len(test_ids) + len(val_ids)):
        raise ValueError("Invalid split sizes or overlap")
    models, protocol, conditions, timing_info, narrow_support = [], None, None, {}, None
    runs = dict.fromkeys(registry.runs[k] for k in registry.report_models if k in registry.runs)
    for run in runs:
        try:
            config = _source(registry, run, "configuration.json") if v3 else read_json(project_path(run, "configuration.json"))
            test = _source(registry, run, "test/results.json")
            settings = tuple(_count(config[k]) for k in ("seed", "batch", "epochs_requested", "patience"))
            if v3:
                if (config["seed"] != 42 or config["policy"] not in ("A", "B", "C", "D")
                        or config["precision"] != "fp32" or test["lock_sha256"] != config["lock_sha256"]
                        or tuple(config["class_names"]) != class_names):
                    raise ValueError("Incompatible V3 training protocol")
                settings += (config["policy"],)
                _source(registry, run, "validation_results.json")
            if (config["lock_sha256"] != sha256(dataset / "lock.json")
                    or config["manifest_sha256"] != lock["metadata_sha256"]["manifest.csv"]
                    or config["ignore_regions_sha256"] != lock["metadata_sha256"]["ignore_regions.json"]
                    or config["dataset"] != dataset.relative_to(registry.root).as_posix()
                    or config["splits"] != lock["splits"] or config["dataset"] != test["dataset"]
                    or test["test_set"] != dataset.name or tuple(test["class_names"]) != class_names
                    or test["image_ids"] != test_ids or test["manifest_sha256"] != test["test_manifest_sha256"]
                    or test["manifest_sha256"] != lock["metadata_sha256"]["manifest.csv"]
                    or (protocol is not None and settings != protocol)):
                raise ValueError("Test split or training conditions differ")
            protocol = settings
        except _UNAVAILABLE:
            LOGGER.warning("Test evidence unavailable for %s", run.name, exc_info=True)
            continue
        try:
            measured, timing = _timing(registry, run, default_run, val_ids, config)
            if conditions is not None and measured != conditions:
                raise ValueError("Timing environments differ")
            conditions = measured
        except _UNAVAILABLE:
            LOGGER.warning("Timing unavailable for %s", run.name, exc_info=True)
            timing = None
        for key in registry.report_models:
            if registry.runs.get(key) != run or not registry.ready(key):
                continue
            checkpoint = registry.checkpoints[key]
            try:
                tested = test["models"][key]
                if (tested["threshold"] != checkpoint.threshold or tested["checkpoint_sha256"] != checkpoint.digest
                        or config["input_sizes"][key] != specs[key][1]):
                    raise ValueError("Test results do not match the validation checkpoint")
                metrics = _metrics(tested["metrics"], split, class_names, ignored_images)
                if narrow_support is not None and metrics["g1_narrow"]["support"] != narrow_support:
                    raise ValueError("Incompatible narrow G1 support")
                narrow_support = metrics["g1_narrow"]["support"]
            except _UNAVAILABLE:
                LOGGER.warning("Invalid quality evidence for %s", key, exc_info=True)
                continue
            latency = None
            if timing is not None:
                try:
                    latency = _timing_values(timing["models"][key], checkpoint, registry.report_sources is None)
                    timing_info = {"latency_images": len(timing["image_ids"]), "device": timing["environment"]["gpu"],
                                   "precision": timing["precision"].upper(), "batch": timing["batch"]}
                except _UNAVAILABLE:
                    LOGGER.warning("Invalid timing evidence for %s", key, exc_info=True)
            models.append({"id": key, "name": specs[key][0], "image_size": specs[key][1],
                           "threshold": checkpoint.threshold, "metrics": metrics, "latency": latency})
    if v3 and (len(models) != len(specs) or any(model["latency"] is None for model in models)):
        raise ValueError("V3 requires matching quality and timing evidence for all four models")
    if not models:
        raise ValueError("No matching experiment data")
    return {
        "dataset": dataset.name, "source": "Policenta v15", "split": "test", "classes": classes,
        "default_model": registry.default_model,
        "models": models, "test_images": len(test_ids), "validation_images": len(val_ids),
        "validation_scored": len(val_ids) - lock["splits"]["val"]["fully_ignored"] if v3 else None,
        "ignored_images": ignored_images, "scored_images": len(test_ids) - ignored_images,
        "seed": protocol[0], "narrow_short_side": NARROW_SHORT_SIDE, "narrow_reference_long_side": NARROW_REFERENCE_LONG_SIDE,
        "latency_images": None, "device": None, "precision": None, "batch": None, **timing_info,
    }
