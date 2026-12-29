"""Score gap detectors and choose operating points under false-alarm caps."""

from dataclasses import dataclass
from math import isfinite
from numbers import Integral

from .detection_metrics import (
    AP_IOUS,
    _average_precision,
    _match_image,
    _pairwise_iou,
    _predictions_by_image,
    _summarize,
    _truth_by_image,
)


REFERENCE_LONG_SIDE = 640
NARROW_SHORT_SIDE = 32


@dataclass
class _ImageRanks:
    scores: object
    matched: object
    narrow_matched: object
    targets: int
    narrow_targets: int


@dataclass
class _Ranks:
    scores: object
    matched: object
    narrow_matched: object
    targets: int
    narrow_targets: int
    negative_scores: object
    images: dict


def _narrow_matches(overlaps, narrow):
    """Identify the same targets as the common evaluator at IoU .50."""
    import numpy as np

    matched = np.zeros(len(overlaps), dtype=bool)
    if not len(narrow):
        return matched

    # The common evaluator uses the last target on a tie. Reverse the columns
    # so argmax's first-tie rule gives the same target selection.
    overlaps = overlaps[:, ::-1]
    narrow = narrow[::-1]
    available = np.ones(len(narrow), dtype=bool)
    for index, candidates in enumerate(overlaps):
        target = np.where(available, candidates, -1).argmax()
        if candidates[target] >= 0.50 and available[target]:
            available[target] = False
            matched[index] = narrow[target]
            if not available.any():
                break
    return matched


def _rank(rows, predictions):
    import numpy as np

    rows = list(rows)
    truth = _truth_by_image(rows)
    predictions = _predictions_by_image(predictions)
    if truth.keys() != predictions.keys():
        missing = sorted(truth.keys() - predictions.keys())
        extra = sorted(predictions.keys() - truth.keys())
        raise ValueError(f"Prediction image IDs disagree with manifest. Missing: {missing[:5]}. Unknown: {extra[:5]}.")

    rows_by_id = {row["image_id"]: row for row in rows}
    images, all_scores, all_matches, all_narrow_matches = {}, [], [], []
    negative_scores = []
    targets = narrow_targets = 0
    for image_id, target_boxes in sorted(truth.items()):
        row = rows_by_id[image_id]
        boxes, scores = predictions[image_id]
        resize = REFERENCE_LONG_SIDE / max(int(row["width"]), int(row["height"]))
        narrow = np.array(
            [min(x2 - x1, y2 - y1) * resize < NARROW_SHORT_SIDE for x1, y1, x2, y2 in target_boxes],
            dtype=bool,
        )
        overlaps = _pairwise_iou(boxes, target_boxes)
        matched = _match_image(overlaps, AP_IOUS + (0.50,))
        narrow_matched = _narrow_matches(overlaps, narrow)
        if (narrow_matched & ~matched[-1]).any():
            raise RuntimeError("Narrow-gap assignment disagrees with the shared IoU matching rule")

        narrow_count = int(narrow.sum())
        images[image_id] = _ImageRanks(scores, matched[-1], narrow_matched, len(target_boxes), narrow_count)
        targets += len(target_boxes)
        narrow_targets += narrow_count
        if len(scores):
            all_scores.append(scores)
            all_matches.append(matched)
            all_narrow_matches.append(narrow_matched)
            if not target_boxes:
                negative_scores.append(float(scores[0]))

    if all_scores:
        scores = np.concatenate(all_scores)
        order = np.argsort(-scores, kind="stable")
        scores = scores[order]
        matched = np.concatenate(all_matches, axis=1)[:, order]
        narrow_matched = np.concatenate(all_narrow_matches)[order]
    else:
        scores = np.empty(0)
        matched = np.zeros((len(AP_IOUS) + 1, 0), dtype=bool)
        narrow_matched = np.empty(0, dtype=bool)

    return _Ranks(scores, matched, narrow_matched, targets, narrow_targets,
                  np.asarray(sorted(negative_scores, reverse=True)), images)


def _counts_for_image(image, threshold):
    detections = int((image.scores >= threshold).sum())
    tp = int(image.matched[:detections].sum())
    return {
        "tp": tp,
        "fp": detections - tp,
        "fn": image.targets - tp,
        "narrow_tp": int(image.narrow_matched[:detections].sum()),
        "narrow_targets": image.narrow_targets,
        "negative": image.targets == 0,
        "flagged_negative": image.targets == 0 and detections > 0,
    }


def _summary(ranks, threshold, include_per_image=False):
    common = _summarize(ranks.scores, ranks.matched, ranks.targets, threshold)
    detections = common["tp"] + common["fp"]
    narrow_tp = int(ranks.narrow_matched[:detections].sum())
    wide_targets = ranks.targets - ranks.narrow_targets
    wide_tp = common["tp"] - narrow_tp
    summary = {
        "threshold": threshold,
        **common,
        "ap75": _average_precision(ranks.matched[AP_IOUS.index(0.75)], ranks.targets),
        "narrow_tp": narrow_tp,
        "narrow_targets": ranks.narrow_targets,
        "narrow_recall": narrow_tp / ranks.narrow_targets if ranks.narrow_targets else None,
        "wide_tp": wide_tp,
        "wide_targets": wide_targets,
        "wide_recall": wide_tp / wide_targets if wide_targets else None,
        "flagged_negative_images": int((ranks.negative_scores >= threshold).sum()),
        "negative_images": sum(image.targets == 0 for image in ranks.images.values()),
        "image_count": len(ranks.images),
    }
    if include_per_image:
        summary["per_image"] = {
            key: _counts_for_image(image, threshold) for key, image in ranks.images.items()
        }
    return summary


def score(rows, predictions, threshold, *, include_per_image=False):
    """Score original-pixel boxes with the shared evaluator and size diagnostics."""
    if not isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Confidence threshold must be between 0 and 1")
    return _summary(_rank(rows, predictions), float(threshold), include_per_image)


def choose_threshold(rows, predictions, fp_cap, negative_cap):
    """Maximize narrow-gap TP, then F1, then confidence under both caps."""
    import numpy as np

    if not all(isinstance(cap, Integral) and cap >= 0 for cap in (fp_cap, negative_cap)):
        raise ValueError("False-alarm caps must be nonnegative integer counts")

    ranks = _rank(rows, predictions)
    cutoffs = np.unique(np.append(ranks.scores, 1.0))[::-1]
    detections = np.searchsorted(-ranks.scores, -cutoffs, side="right")
    tp = np.concatenate(([0], np.cumsum(ranks.matched[-1])))[detections]
    narrow_tp = np.concatenate(([0], np.cumsum(ranks.narrow_matched)))[detections]
    negative_images = np.searchsorted(-ranks.negative_scores, -cutoffs, side="right")
    feasible = np.flatnonzero((detections - tp <= fp_cap) & (negative_images <= negative_cap))
    if not len(feasible):
        raise ValueError("No threshold in [0, 1] satisfies both false-alarm caps")

    denominators = detections + ranks.targets
    f1 = np.divide(2 * tp, denominators, out=np.zeros(len(cutoffs)), where=denominators > 0)
    best = max(feasible, key=lambda index: (narrow_tp[index], f1[index], cutoffs[index]))
    return _summary(ranks, float(cutoffs[best]))


def passes_gate(reference, candidate):
    """Require +5pp narrow recall and the planned false-alarm and quality limits."""
    old_recall, new_recall = reference["narrow_recall"], candidate["narrow_recall"]
    if old_recall is None or new_recall is None:
        return False

    epsilon = 1e-12
    return (
        new_recall - old_recall + epsilon >= 0.05
        and candidate["fp"] <= reference["fp"]
        and candidate["flagged_negative_images"] <= reference["flagged_negative_images"]
        and all(candidate[key] + 0.01 + epsilon >= reference[key] for key in ("f1", "map50_95"))
    )
