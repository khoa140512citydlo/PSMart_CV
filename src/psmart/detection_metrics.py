"""Common box evaluation in original image pixels for the project detectors."""

from dataclasses import dataclass
import json
from math import isfinite

from .build_public_v0 import box_corners


AP_IOUS = tuple(value / 100 for value in range(50, 100, 5))
MAX_DETECTIONS = 100
IGNORE_IOA = 0.5
NARROW_REFERENCE_LONG_SIDE = 640
NARROW_SHORT_SIDE = 32


def _manifest_labels(row):
    image_id = row["image_id"]
    width, height = int(row["width"]), int(row["height"])
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image dimensions: {image_id}")
    labels = json.loads(row["label_rows"])
    if not isinstance(labels, list) or any(not isinstance(label, str) for label in labels):
        raise ValueError(f"Invalid label rows: {image_id}")
    if "box_count" in row and int(row["box_count"]) != len(labels):
        raise ValueError(f"Manifest box count disagrees with label rows: {image_id}")
    return width, height, labels


def _truth_by_image(rows):
    truth = {}
    for row in rows:
        image_id = row["image_id"]
        if not image_id or image_id in truth:
            raise ValueError(f"Empty or duplicate truth image ID: {image_id!r}")
        width, height, labels = _manifest_labels(row)
        boxes = []
        for label in labels:
            x1, y1, x2, y2 = box_corners(label)
            boxes.append((x1 * width, y1 * height, x2 * width, y2 * height))
        truth[image_id] = boxes
    return truth


def _predictions_by_image(predictions, *, class_count=None):
    import numpy as np

    by_image = {}
    for prediction in predictions:
        image_id = prediction["image_id"]
        if not image_id or image_id in by_image:
            raise ValueError(f"Empty or duplicate prediction image ID: {image_id!r}")
        boxes = np.asarray(prediction["boxes"], dtype=float)
        scores = np.asarray(prediction["scores"], dtype=float)
        if boxes.shape == (0,):
            boxes = boxes.reshape(0, 4)
        if scores.ndim != 1 or boxes.shape != (len(scores), 4):
            raise ValueError(f"Invalid prediction shape: {image_id}")
        if not np.isfinite(boxes).all() or not np.isfinite(scores).all():
            raise ValueError(f"Non-finite coordinates or scores: {image_id}")
        if (boxes[:, 2:] < boxes[:, :2]).any() or ((scores < 0) | (scores > 1)).any():
            raise ValueError(f"Reversed box edges or scores outside [0, 1]: {image_id}")
        order = np.argsort(-scores, kind="stable")[:MAX_DETECTIONS]
        ranked = (boxes[order], scores[order])
        if class_count is not None:
            classes = np.asarray(prediction["class_ids"])
            if classes.shape != scores.shape or (
                classes.size and (classes.dtype.kind not in "iu" or ((classes < 0) | (classes >= class_count)).any())
            ):
                raise ValueError(f"Invalid prediction class IDs: {image_id}")
            ranked += (classes[order].astype(int, copy=False),)
        by_image[image_id] = ranked
    return by_image


def _box_intersections(boxes, truth_boxes):
    import numpy as np

    truth_boxes = np.asarray(truth_boxes, dtype=float).reshape(-1, 4)
    top_left = np.maximum(boxes[:, None, :2], truth_boxes[:, :2])
    bottom_right = np.minimum(boxes[:, None, 2:], truth_boxes[:, 2:])
    overlap = np.maximum(bottom_right - top_left, 0).prod(axis=2)
    box_area = (boxes[:, 2:] - boxes[:, :2]).prod(axis=1)
    truth_area = (truth_boxes[:, 2:] - truth_boxes[:, :2]).prod(axis=1)
    return overlap, box_area, truth_area


def _pairwise_iou(boxes, truth_boxes):
    import numpy as np

    overlap, box_area, truth_area = _box_intersections(boxes, truth_boxes)
    union = box_area[:, None] + truth_area - overlap
    return np.divide(overlap, union, out=np.zeros_like(overlap), where=union > 0)


def _matched_targets(overlaps, iou_thresholds):
    import numpy as np

    detection_count, truth_count = overlaps.shape
    matches = np.full((len(iou_thresholds), detection_count), -1, dtype=int)
    if truth_count == 0:
        return matches

    # COCO's score-ordered greedy matching prefers the last target on equal IoU.
    reversed_overlaps = overlaps[:, ::-1]
    levels = np.asarray(iou_thresholds)
    unmatched = np.ones((len(levels), truth_count), dtype=bool)
    threshold_ids = np.arange(len(levels))
    for detection_index, detection_overlaps in enumerate(reversed_overlaps):
        eligible = np.where(unmatched, detection_overlaps, -1)
        targets = eligible.argmax(axis=1)
        accepted = eligible[threshold_ids, targets] >= levels
        matches[accepted, detection_index] = truth_count - 1 - targets[accepted]
        unmatched[threshold_ids[accepted], targets[accepted]] = False
        if not unmatched.any():
            break
    return matches


def _match_image(overlaps, iou_thresholds):
    return _matched_targets(overlaps, iou_thresholds) >= 0


def _verify_image_ids(truth, predictions):
    if truth.keys() != predictions.keys():
        missing = sorted(truth.keys() - predictions.keys())
        unknown = sorted(predictions.keys() - truth.keys())
        raise ValueError(f"Prediction image IDs disagree with manifest. Missing: {missing[:5]}. Unknown: {unknown[:5]}.")


def _ranked_matches(rows, predictions, iou_thresholds):
    import numpy as np

    truth = _truth_by_image(rows)
    by_image = _predictions_by_image(predictions)
    _verify_image_ids(truth, by_image)

    all_scores, all_matches = [], []
    for image_id in sorted(truth):
        boxes, scores = by_image[image_id]
        if scores.size:
            all_scores.append(scores)
            all_matches.append(_match_image(_pairwise_iou(boxes, truth[image_id]), iou_thresholds))
    truth_count = sum(len(boxes) for boxes in truth.values())
    if not all_scores:
        return np.empty(0), np.zeros((len(iou_thresholds), 0), dtype=bool), truth_count

    scores = np.concatenate(all_scores)
    matches = np.concatenate(all_matches, axis=1)
    order = np.argsort(-scores, kind="stable")
    return scores[order], matches[:, order], truth_count


def _average_precision(matches, truth_count):
    import numpy as np

    if not truth_count or not len(matches):
        return 0.0
    true_positives = np.cumsum(matches)
    recall = true_positives / truth_count
    precision = true_positives / np.arange(1, len(matches) + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1]
    recall_samples = np.arange(101) / 100
    indices = np.searchsorted(recall, recall_samples, side="left")
    # Recall levels the detector never reaches contribute zero precision.
    supported = indices < len(precision)
    return float(precision[indices[supported]].sum() / len(recall_samples))


def _operating_counts(tp, detection_count, truth_count):
    return {
        "precision": tp / detection_count if detection_count else 0.0,
        "recall": tp / truth_count if truth_count else 0.0,
        "f1": 2 * tp / (detection_count + truth_count) if detection_count + truth_count else 0.0,
        "tp": tp,
        "fp": detection_count - tp,
        "fn": truth_count - tp,
    }


def _ap_metrics(matches, truth_count):
    average_precisions = [_average_precision(match, truth_count) for match in matches[:len(AP_IOUS)]]
    return {"map50": average_precisions[0], "map50_95": sum(average_precisions) / len(average_precisions)}


def _summarize(scores, matches, truth_count, threshold):
    detection_count = int((scores >= threshold).sum())
    tp = int(matches[-1, :detection_count].sum())
    return {**_ap_metrics(matches, truth_count), **_operating_counts(tp, detection_count, truth_count)}


def _multiclass_truth(rows, class_count):
    import numpy as np

    truth = {}
    class_indices = {str(index): index for index in range(class_count)}
    for row in rows:
        image_id = row["image_id"]
        if not image_id or image_id in truth:
            raise ValueError(f"Empty or duplicate truth image ID: {image_id!r}")
        width, height, labels = _manifest_labels(row)
        boxes, classes = [], []
        scale = np.array([width, height, width, height])
        for label in labels:
            label_parts = label.split(maxsplit=1)
            if len(label_parts) != 2 or label_parts[0] not in class_indices:
                raise ValueError(f"Invalid truth class or box: {image_id}: {label}")
            classes.append(class_indices[label_parts[0]])
            boxes.append(box_corners(f"0 {label_parts[1]}"))
        ignored = np.asarray(row["ignore_boxes"], dtype=float)
        if ignored.shape == (0,):
            ignored = ignored.reshape(0, 4)
        if (ignored.ndim != 2 or ignored.shape[1] != 4 or not np.isfinite(ignored).all()
            or ((ignored < 0) | (ignored > 1)).any() or (ignored[:, 2:] <= ignored[:, :2]).any()):
            raise ValueError(f"Invalid normalized ignore box: {image_id}")
        ignore_full_image = row.get("ignore_full_image", False)
        if type(ignore_full_image) is not bool or (ignore_full_image and classes):
            raise ValueError(f"Invalid fully ignored image with known targets: {image_id}")
        if class_count == 3 and "confirmed_negative" in row:
            negative = row["confirmed_negative"]
            if type(negative) is not bool or not (negative or classes or ignore_full_image):
                raise ValueError(f"Unresolved V3 supervision state: {image_id}")
            if negative and (classes or ignore_full_image or len(ignored)):
                raise ValueError(f"Confirmed negative has known or ignored targets: {image_id}")
        truth[image_id] = (
            np.array(boxes).reshape(-1, 4) * scale, np.asarray(classes, dtype=int), ignored * scale,
            NARROW_REFERENCE_LONG_SIDE / max(width, height), ignore_full_image,
        )
    return truth


@dataclass
class _MulticlassRanks:
    scores: object
    classes: object
    class_matches: object
    located_classes: object
    ignored_for_ap: object
    ignored_at_operating_point: object
    fully_ignored_predictions: object
    narrow_g1_matches: object
    support: object
    ignored_regions: int
    fully_ignored_images: int
    narrow_g1_support: int
    image_count: int
    negative_top_scores: list
    negative_g1_top_scores: list
    ignored_source_regions: int


def _match_multiclass_image(boxes, classes, target_boxes, target_classes, ignored, levels):
    """Use identical associations and ignore eligibility for metrics and error evidence."""
    import numpy as np

    overlaps = _pairwise_iou(boxes, target_boxes)
    same_class = classes[:, None] == target_classes[None, :]
    matched = _matched_targets(np.where(same_class, overlaps, -1), levels)
    located = _matched_targets(overlaps, levels[-1:])[0]
    # Even a duplicate or wrong-class detection near a known target must be scored.
    known_overlap = overlaps.max(axis=1, initial=0)
    intersections, box_area, _ = _box_intersections(boxes, ignored)
    covers_ignore = (box_area > 0) & (intersections >= IGNORE_IOA * box_area[:, None]).any(axis=1)
    ignored_for_ap = covers_ignore & (known_overlap < AP_IOUS[0])
    ignored_at_point = covers_ignore & (known_overlap < min(AP_IOUS[0], levels[-1]))
    return overlaps, matched, located, ignored_for_ap, ignored_at_point


def _multiclass_ranks(rows, predictions, levels, class_count):
    import numpy as np

    rows = list(rows)
    truth = _multiclass_truth(rows, class_count)
    negatives = {row["image_id"] for row in rows if row.get("confirmed_negative") is True}
    source_ignores = sum(int(row.get("ignored_voids", len(row["ignore_boxes"]))) for row in rows)
    negative_top_scores, negative_g1_top_scores = [], []
    by_image = _predictions_by_image(predictions, class_count=class_count)
    _verify_image_ids(truth, by_image)
    support = np.zeros(class_count, dtype=int)
    ignored_regions = fully_ignored_images = narrow_g1_support = 0
    chunks = []
    for image_id in sorted(truth):
        target_boxes, target_classes, ignored, narrow_resize, ignore_full_image = truth[image_id]
        boxes, scores, classes = by_image[image_id]
        if image_id in negatives:
            negative_top_scores.append(float(scores.max(initial=-1)))
            negative_g1_top_scores.append(float(scores[classes == 0].max(initial=-1)))
        support += np.bincount(target_classes, minlength=class_count)
        ignored_regions += len(ignored)
        fully_ignored_images += int(ignore_full_image)
        short_side = (target_boxes[:, 2:] - target_boxes[:, :2]).min(axis=1) * narrow_resize
        # Subtracting decimal corners can move an exact 32 px side just below 32.
        narrow = short_side < NARROW_SHORT_SIDE - (1e-10 if class_count == 3 else 0)
        narrow_g1 = narrow & (target_classes == 0)
        narrow_g1_support += int(narrow_g1.sum())
        if not len(scores):
            continue

        if ignore_full_image:
            ignored_predictions = np.ones(len(scores), dtype=bool)
            chunks.append((scores, classes, np.zeros((len(scores), len(levels)), dtype=bool),
                           np.full(len(scores), -1, dtype=int), ignored_predictions, ignored_predictions,
                           ignored_predictions, np.zeros(len(scores), dtype=bool)))
            continue

        _, matched, located, ignored_for_ap, ignored_at_point = _match_multiclass_image(
            boxes, classes, target_boxes, target_classes, ignored, levels,
        )
        located_classes = np.append(target_classes, -1)[located]
        narrow_g1_matches = np.append(narrow_g1, False)[matched[-1]]

        chunks.append((scores, classes, matched.T >= 0, located_classes, ignored_for_ap,
                       ignored_at_point, np.zeros(len(scores), dtype=bool), narrow_g1_matches))

    if not chunks:
        empty_mask = np.empty(0, dtype=bool)
        chunks.append((np.empty(0), np.empty(0, dtype=int), np.empty((0, len(levels)), dtype=bool),
                       np.empty(0, dtype=int), empty_mask, empty_mask, empty_mask, empty_mask))
    all_columns = [np.concatenate(parts) for parts in zip(*chunks, strict=True)]
    order = np.argsort(-all_columns[0], kind="stable")
    ranked = [column[order] for column in all_columns]
    return _MulticlassRanks(*ranked, support, ignored_regions, fully_ignored_images, narrow_g1_support,
                            len(truth), negative_top_scores, negative_g1_top_scores, source_ignores)


def _classification_counts(correct, matched_pairs):
    return {
        "correct": correct, "matched_pairs": matched_pairs,
        "accuracy": correct / matched_pairs if matched_pairs else None,
    }


def _v3_summary(ranks, threshold, metrics, confusion):
    """Separate classification among localized pairs from class-aware detection."""
    reasons = {}
    names = list(metrics["per_class"])
    matched = metrics["localization"]["tp"]
    metrics["localization"]["matched_pairs"] = matched
    conditional = _classification_counts(int(confusion.trace()), matched)
    conditional["per_class"] = {}
    conditional["pair_errors"] = []
    for i, name in enumerate(names):
        group = metrics["per_class"][name]
        if not group["support"]:
            for key in ("map50", "map50_95", "recall", "f1"):
                group[key] = None
            reasons[f"per_class.{name}.support"] = "Không có khung chuẩn thuộc lớp này."
        if not group["tp"] + group["fp"]:
            group["precision"] = None
            reasons[f"per_class.{name}.precision"] = "Không có dự đoán được chấm ở ngưỡng này."
        counts = _classification_counts(int(confusion[i, i]), int(confusion[i].sum()))
        conditional["per_class"][name] = counts
        if not counts["matched_pairs"]:
            reasons[f"conditional_classification.{name}"] = "Không có cặp ghép vị trí của lớp này."
        for j in range(i + 1, len(names)):
            conditional["pair_errors"].append({
                "first": name, "second": names[j], "first_as_second": int(confusion[i, j]),
                "second_as_first": int(confusion[j, i]),
            })
    if not matched:
        reasons["conditional_classification.accuracy"] = "Không ghép được vị trí nào."
    if not ranks.narrow_g1_support:
        reasons["g1_narrow.recall"] = "Không có G1 hẹp trong tập đang chấm."
    if not ranks.negative_top_scores:
        reasons["confirmed_negative_images"] = "Không có ảnh âm ba lớp đã được người rà xác nhận."
    if not metrics["support"]:
        reasons["support"] = "Không có khung chuẩn để tính AP và Recall."
        # The locked V3 loader explicitly resolves every target-free image.
        # Older partial annotations do not have whole-image review status.
        if ranks.fully_ignored_images + len(ranks.negative_top_scores) == ranks.image_count:
            for key in ("map50", "map50_95", "recall", "f1"):
                metrics[key] = None
            metrics["localization"].update(recall=None, f1=None)
            if not metrics["fp"]:
                metrics["precision"] = metrics["localization"]["precision"] = None
    metrics.update(
        evaluated_images=ranks.image_count - ranks.fully_ignored_images,
        ignored_source_regions=ranks.ignored_source_regions,
        ignored_predictions_before_threshold=int(ranks.ignored_for_ap.sum()),
        confirmed_negative_images=len(ranks.negative_top_scores),
        negative_images_with_fp=sum(1 for score in ranks.negative_top_scores if score >= threshold),
        negative_images_with_g1_fp=sum(1 for score in ranks.negative_g1_top_scores if score >= threshold),
        conditional_classification=conditional,
        unavailable_reasons=reasons,
    )
    return metrics


def _multiclass_summary(ranks, threshold, class_names):
    import numpy as np

    above = ranks.scores >= threshold
    operating = above & ~ranks.ignored_at_operating_point
    per_class = {}
    for class_id, name in enumerate(class_names):
        support = int(ranks.support[class_id])
        in_class = ranks.classes == class_id
        operating_class = operating & in_class
        operating_tp = int(ranks.class_matches[operating_class, -1].sum())
        ap_matches = ranks.class_matches[in_class & ~ranks.ignored_for_ap].T
        per_class[name] = {
            "class_id": class_id, "support": support,
            **_ap_metrics(ap_matches, support),
            **_operating_counts(operating_tp, int(operating_class.sum()), support),
        }
    support = int(ranks.support.sum())
    detection_count = int(operating.sum())
    macro_classes = [item for item in per_class.values() if item["support"]]
    macro_ap = {key: sum(item[key] for item in macro_classes) / len(macro_classes) if macro_classes else 0.0
                for key in ("map50", "map50_95")}
    localized = operating & (ranks.located_classes >= 0)
    confusion = np.zeros((len(class_names), len(class_names)), dtype=int)
    np.add.at(confusion, (ranks.located_classes[localized], ranks.classes[localized]), 1)
    narrow_tp = int(ranks.narrow_g1_matches[operating].sum())
    metrics = {
        **macro_ap,
        **_operating_counts(int(ranks.class_matches[operating, -1].sum()), detection_count, support),
        "support": support,
        "per_class": per_class,
        "localization": _operating_counts(int(localized.sum()), detection_count, support),
        "confusion_matrix": {"class_names": list(class_names), "true_by_predicted": confusion.tolist()},
        "ignored_regions": ranks.ignored_regions,
        "ignored_predictions": int((above & ranks.ignored_at_operating_point).sum()),
        "fully_ignored_images": ranks.fully_ignored_images,
        "fully_ignored_predictions": int((above & ranks.fully_ignored_predictions).sum()),
        "g1_false_alerts": per_class[class_names[0]]["fp"],
        "g1_narrow": {"tp": narrow_tp, "support": ranks.narrow_g1_support,
                      "recall": narrow_tp / ranks.narrow_g1_support if ranks.narrow_g1_support else None},
    }
    return _v3_summary(ranks, threshold, metrics, confusion) if len(class_names) == 3 else metrics


def _validate_class_names(class_names):
    if (not class_names or isinstance(class_names, str)
        or any(not isinstance(name, str) or not name.strip() for name in class_names)
        or len(set(class_names)) != len(class_names)):
        raise ValueError("Expected nonempty and unique names for consecutive zero-based class IDs")


def evaluate(rows, predictions, *, threshold, iou_threshold=0.5, class_names=None):
    """Evaluate native-coordinate predictions against a YOLO manifest.

    AP uses 101 recall points, ten IoUs from .50 through .95, and the top 100
    detections per image, without a confidence cut. Operating counts use the
    separate inclusive confidence threshold. The one-class default retains the
    existing metrics. With class_names, classify by zero-based prediction IDs,
    ignore unmatched predictions with at least half their area inside an
    explicit ignored region, while retaining detections near known targets.
    omit all predictions on fully ignored images without known targets,
    report macro AP over classes with targets, and count operating errors jointly.
    Tied scores preserve input order within an image, then sort by image ID.
    """
    if not isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Confidence threshold must be between 0 and 1")
    if not isfinite(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("Operating IoU threshold must be greater than 0 and at most 1")
    levels = AP_IOUS + (iou_threshold,)
    if class_names is not None:
        _validate_class_names(class_names)
        ranks = _multiclass_ranks(rows, predictions, levels, len(class_names))
        return _multiclass_summary(ranks, threshold, class_names)
    scores, matches, truth_count = _ranked_matches(rows, predictions, levels)
    return _summarize(scores, matches, truth_count, threshold)


def _best_threshold(scores, matches, truth_count):
    import numpy as np

    candidates = np.unique(np.append(scores, 1.0))[::-1]
    detection_counts = np.searchsorted(-scores, -candidates, side="right")
    true_positives = np.concatenate(([0], np.cumsum(matches)))
    denominators = detection_counts + truth_count
    f1_values = np.divide(
        2 * true_positives[detection_counts],
        denominators,
        out=np.zeros(len(candidates)),
        where=denominators > 0,
    )
    return float(candidates[f1_values.argmax()])


def select_threshold(rows, predictions, *, class_names=None):
    """Maximize validation F1 at IoU .50, breaking ties toward higher cutoffs."""
    levels = AP_IOUS + (0.5,)
    if class_names is not None:
        _validate_class_names(class_names)
        ranks = _multiclass_ranks(rows, predictions, levels, len(class_names))
        active = ~ranks.ignored_at_operating_point
        threshold = _best_threshold(ranks.scores[active], ranks.class_matches[active, -1], int(ranks.support.sum()))
        return threshold, _multiclass_summary(ranks, threshold, class_names)
    scores, matches, truth_count = _ranked_matches(rows, predictions, levels)
    threshold = _best_threshold(scores, matches[-1], truth_count)
    return threshold, _summarize(scores, matches, truth_count, threshold)
