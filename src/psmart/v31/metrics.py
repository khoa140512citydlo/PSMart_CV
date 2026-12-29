"""Policenta V3.1 evaluation and validation-only calibration.

Reuse V3's score ordering, one-to-one matching, ignores, AP and narrow-box
definition. Thresholds never affect the candidate ranking used for AP.
"""

from math import isfinite
from random import Random

from .. import detection_metrics as v3
from ..build_public_v0 import read_json, sha256
from ..policenta_detector_data import CLASS_NAMES_V3, DATASET_V3, comparison_rows


def _validation_only(rows):
    if not rows or any(row.get("split") != "val" for row in rows):
        raise ValueError("Threshold selection requires validation rows only")


def _rank(rows, predictions, iou=0.5):
    if not isfinite(iou) or not 0 < iou <= 1:
        raise ValueError("Operating IoU must be in (0, 1]")
    return v3._multiclass_ranks(rows, predictions, v3.AP_IOUS + (iou,), 3)


def _summary(ranks, threshold, names):
    if not isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Confidence threshold must be in [0, 1]")
    v3._validate_class_names(names)
    if len(names) != 3:
        raise ValueError("Expected exactly three Policenta V3 classes")
    result = v3._multiclass_summary(ranks, threshold, names)
    reasons = result["unavailable_reasons"]

    def explain(mask):
        if not result["evaluated_images"]:
            return "Không có ảnh được chấm sau khi loại ảnh bị bỏ qua toàn bộ."
        if not mask.any():
            return "Không có dự đoán đầu vào."
        if not (mask & (ranks.scores >= threshold)).any():
            return "Tất cả dự đoán đều dưới ngưỡng độ tin cậy."
        return "Mọi dự đoán đạt ngưỡng đều bị bỏ qua theo vùng hoặc toàn ảnh."

    if not result["tp"] + result["fp"]:
        result["precision"] = result["localization"]["precision"] = None
        reasons["precision"] = reasons["localization.precision"] = explain(ranks.classes >= 0)
    for name, cls in result["per_class"].items():
        if cls["precision"] is None:
            reasons[f"per_class.{name}.precision"] = explain(ranks.classes == cls["class_id"])
    if not result["support"]:
        for field in ("map50", "map50_95", "recall", "f1"):
            result[field] = None
        result["localization"].update(recall=None, f1=None)
    return result


def evaluate(rows, predictions, *, threshold, iou_threshold=0.5, class_names=CLASS_NAMES_V3):
    """Report a frozen operating point and unfiltered AP."""
    return _summary(_rank(rows, predictions, iou_threshold), threshold, class_names)


def _best(ranks, cls=None):
    keep = ~ranks.ignored_at_operating_point
    if cls is not None:
        keep &= ranks.classes == cls
    support = ranks.support.sum() if cls is None else ranks.support[cls]
    return v3._best_threshold(ranks.scores[keep], ranks.class_matches[keep, -1], int(support))


def select_threshold(rows, predictions, *, class_names=CLASS_NAMES_V3):
    """Choose a common threshold on validation with V3's micro-F1 rule."""
    rows = list(rows)
    _validation_only(rows)
    ranks = _rank(rows, predictions)
    threshold = _best(ranks)
    return threshold, _summary(ranks, threshold, class_names)


def _budget_threshold(ranks, max_fp):
    """Only consider inclusive score cutoffs, never split a tied group."""
    import numpy as np

    if type(max_fp) is not int or max_fp < 0:
        raise ValueError("False positive budget must be a nonnegative integer")
    keep = (ranks.classes == 0) & ~ranks.ignored_at_operating_point
    scores = ranks.scores[keep]
    candidates = np.unique(np.append(scores, 1.0))[::-1]
    count = np.searchsorted(-scores, -candidates, side="right")
    tp = np.r_[0, ranks.class_matches[keep, -1].cumsum()][count]
    narrow = np.r_[0, ranks.narrow_g1_matches[keep].cumsum()][count]
    fp = count - tp
    valid = np.flatnonzero(fp <= max_fp)
    if not len(valid):
        raise ValueError("No confidence threshold in [0, 1] satisfies the G1 budget")
    # Both recall denominators are fixed for this validation set.
    best = max(valid, key=lambda i: (tp[i], narrow[i], -fp[i], candidates[i]))
    return float(candidates[best])


def budget(rows, predictions, *, max_fp=184):
    """Maximize G1 recall under a validation FP cap, independent of the main point."""
    rows = list(rows)
    _validation_only(rows)
    ranks = _rank(rows, predictions)
    threshold = _budget_threshold(ranks, max_fp)
    result = _summary(ranks, threshold, CLASS_NAMES_V3)
    name = CLASS_NAMES_V3[0]
    g1 = result["per_class"][name]
    count = result["evaluated_images"]
    return {
        "threshold": threshold, "max_fp": max_fp, "evaluated_images": count,
        "fp_per_image": g1["fp"] / count if count else None,
        "g1_narrow": result["g1_narrow"],
        "unavailable_reasons": {
            key: reason for key, reason in result["unavailable_reasons"].items()
            if key in (f"per_class.{name}.precision", f"per_class.{name}.support", "g1_narrow.recall")
        },
        **{k: g1[k] for k in ("tp", "fp", "fn", "support", "precision", "recall", "f1")},
    }


def _counts(tp, fp, fn):
    return {
        "tp": tp, "fp": fp, "fn": fn, "support": tp + fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp + fn else None,
    }


def _sum_counts(groups):
    return _counts(*(sum(g[k] for g in groups) for k in ("tp", "fp", "fn")))


def _by_class(ranks, thresholds):
    result = {}
    for index, name in enumerate(CLASS_NAMES_V3):
        keep = (ranks.classes == index) & ~ranks.ignored_at_operating_point
        keep &= ranks.scores >= thresholds[name]
        tp = int(ranks.class_matches[keep, -1].sum())
        result[name] = _counts(tp, int(keep.sum()) - tp, int(ranks.support[index]) - tp)
    return result


def sensitivity(rows, predictions):
    """Five grouped holdouts of stored validation predictions, no retraining.

    The fold recipe matches the V3 audit. Rank each holdout separately to keep
    order stable within images. Never use holdout labels to choose its cutoff.
    """
    rows, predictions = list(rows), list(predictions)
    _validation_only(rows)
    ranks = _rank(rows, predictions)
    groups = {row["image_id"]: row.get("sampling_group") or row.get("group_id") for row in rows}
    if not all(groups.values()) or len(set(groups.values())) < 5:
        raise ValueError("Five validation folds require at least five nonempty groups")
    keys = sorted(set(groups.values()))
    Random(42).shuffle(keys)
    assignment = {group: i % 5 for i, group in enumerate(keys)}
    by_id = {p["image_id"]: p for p in predictions}

    def subset(subrows):
        return _rank(subrows, [by_id[r["image_id"]] for r in subrows])

    def thresholds(ranking):
        return {name: _best(ranking, i) for i, name in enumerate(CLASS_NAMES_V3)}

    folds = []
    for fold in range(5):
        fit, held = [], []
        for row in rows:
            (held if assignment[groups[row["image_id"]]] == fold else fit).append(row)
        a, b = subset(fit), subset(held)
        common, per_class = _best(a), thresholds(a)
        folds.append({
            "fold": fold, "held_images": len(held), "evaluated_images": len(held) - b.fully_ignored_images,
            "common_threshold": common, "thresholds_by_class": per_class,
            "common": _by_class(b, dict.fromkeys(CLASS_NAMES_V3, common)),
            "separate": _by_class(b, per_class),
        })
    pooled = {}
    for policy in ("common", "separate"):
        by_class = {k: _sum_counts([f[policy][k] for f in folds]) for k in CLASS_NAMES_V3}
        pooled[policy] = {**_sum_counts(by_class.values()), "per_class": by_class}
    return {
        "fold_by_group": assignment, "folds": folds, "pooled": pooled,
        "thresholds_by_class": thresholds(ranks), "common_threshold": _best(ranks),
        "scope": "validation_threshold_sensitivity_only",
    }


def regression(root):
    """Compare the complete V3 validation records without touching test predictions."""
    dataset = root / "data" / "processed" / DATASET_V3
    registry = root / "outputs/experiments/policenta_v3_01"
    path = registry / "pretest_seal.json"
    seal_hash = "2094cdd290254417fc4667396c7ebb7ffc73f098b1a30a5cbf9eb04eb2d34704"
    if sha256(path) != seal_hash:
        raise ValueError("V3 seal hash mismatch")
    seal = read_json(path)
    if sha256(dataset / "lock.json") != seal["lock_sha256"]:
        raise ValueError("V3 dataset lock mismatch")
    rows = comparison_rows(dataset, "val")

    def checked(path, hashes):
        if sha256(path) != hashes[path.relative_to(root).as_posix()]:
            raise ValueError(f"V3 file hash mismatch: {path}")
        return read_json(path)

    models = {}
    for name in ("ssdlite", "yolo11n", "yolo11s", "yolo26n"):
        record = seal["models"][name]
        main = checked(registry / f"main_{name}.json", seal["hashes"])
        if main["run"] != record["run"]:
            raise ValueError(f"V3 validation run mismatch: {name}")
        run = root / main["run"]
        selection = checked(run / name / "selection.json", main["hashes"])
        saved = checked(run / "validation_results.json", main["hashes"])[name]
        pred_file = run / name / "validation_predictions.json"
        predictions = checked(pred_file, main["hashes"])
        threshold, metrics = select_threshold(rows, predictions)
        if not (len(rows) == 197 and metrics["evaluated_images"] == 179 and metrics["support"] == 817
                and metrics["g1_narrow"]["support"] == 216):
            raise ValueError(f"V3 validation support mismatch: {name}")
        for source in (selection, saved, record):
            if threshold != source["threshold"] or metrics != source["metrics"]:
                raise ValueError(f"V3 validation results not reproduced exactly: {name}")
        models[name] = {
            "threshold": threshold, "metrics": metrics,
            "run": main["run"], "validation_predictions_sha256": sha256(pred_file),
        }
    return {
        "seal_sha256": seal_hash, "float_tolerance": 0.0, "validation_images": len(rows),
        "models": models, "passed": True,
    }
