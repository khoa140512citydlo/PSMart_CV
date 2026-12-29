"""V3.1 evaluator and threshold checks with synthetic validation data only."""

import json
import math
import unittest

from src.psmart.bootstrap import configure
from src.psmart.v31 import metrics


G1 = metrics.CLASS_NAMES_V3[0]
LABEL = "0 .25 .25 .04 .25"
TP = ([23, 12.5, 27, 37.5], .7, 0)
FP = ([70, 70, 80, 80], .5, 0)


def row(key, *labels, **changes):
    return {
        "image_id": key, "width": 100, "height": 100, "label_rows": json.dumps(labels),
        "ignore_boxes": [], "ignore_full_image": False, "confirmed_negative": False,
        "group_id": key, "split": "val", **changes,
    }


def pred(key, *detections):
    return {
        "image_id": key, "boxes": [p[0] for p in detections],
        "scores": [p[1] for p in detections], "class_ids": [p[2] for p in detections],
    }


class Metrics31(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure()

    def test_unavailable_precision_distinguishes_empty_filtered_and_ignored(self):
        reasons = set()
        for target, detections in [
            (row("a", LABEL), pred("a")),
            (row("a", LABEL), pred("a", FP)),
            (row("a", LABEL, ignore_boxes=[[.75, .7, 1, 1]]), pred("a", (FP[0], .95, 0))),
        ]:
            result = metrics.evaluate([target], [detections], threshold=.6)
            self.assertEqual((result["recall"], result["f1"], result["fn"]), (0, 0, 1))
            for item in (result, result["localization"], result["per_class"][G1]):
                self.assertIsNone(item["precision"])
            why = result["unavailable_reasons"]
            for name in ("precision", "localization.precision", f"per_class.{G1}.precision"):
                self.assertIn(name, why)
            reasons.add(why["precision"])
            json.dumps(result, allow_nan=False)
        self.assertEqual(len(reasons), 3)
        cut, result = metrics.select_threshold([row("a", LABEL)], [pred("a")])
        self.assertEqual(cut, 1.0)
        self.assertIsNone(result["precision"])

    def test_fully_ignored_and_confirmed_negative_differ(self):
        predictions = [pred("a", TP)]
        ignored = metrics.evaluate([row("a", ignore_full_image=True)], predictions, threshold=.5)
        negative = metrics.evaluate([row("a", confirmed_negative=True)], predictions, threshold=.5)
        for result in (ignored, negative):
            for key in ("map50_95", "recall", "f1"):
                self.assertIsNone(result[key])
        self.assertEqual((ignored["precision"], ignored["fp"], ignored["evaluated_images"]), (None, 0, 0))
        self.assertEqual((negative["precision"], negative["fp"], negative["evaluated_images"]), (0, 1, 1))

    def test_duplicate_near_known_target_does_not_disappear_in_ignore(self):
        rows = [row("a", LABEL, ignore_boxes=[[0, 0, 1, 1]])]
        result = metrics.evaluate(rows, [pred("a", TP, TP, FP)], threshold=.5)
        self.assertEqual((result["tp"], result["fp"], result["ignored_predictions"]), (1, 1, 1))

    def test_narrow_count_excludes_exactly_32_pixels(self):
        rows = [row("a", LABEL, "0 .75 .25 .05 .25")]
        preds = [pred("a", TP, ([72.5, 12.5, 77.5, 37.5], .8, 0))]
        result = metrics.budget(rows, preds, max_fp=0)
        self.assertEqual(result["g1_narrow"], {"tp": 1, "support": 1, "recall": 1.0})
        self.assertEqual((result["tp"], result["threshold"]), (2, .7))

    def test_budget_cannot_split_tied_scores_or_count_ignored_images(self):
        rows = [row("a", LABEL), row("b", ignore_full_image=True)]
        preds = [pred("a", TP, (FP[0], .7, 0), FP), pred("b", TP)]
        zero = metrics.budget(rows, preds, max_fp=0)
        self.assertEqual((zero["tp"], zero["fp"], zero["threshold"]), (0, 0, 1.0))
        one = metrics.budget(rows, preds, max_fp=2)
        self.assertEqual((one["tp"], one["fp"], one["threshold"], one["fp_per_image"]), (1, 1, .7, 1))
        with self.assertRaises(ValueError):
            metrics.budget(rows, preds, max_fp=-1)
        with self.assertRaises(ValueError):
            metrics.budget(rows, [pred("a", (FP[0], 1, 0)), pred("b")], max_fp=0)

    def test_nonfinite_or_reversed_coordinates_rejected(self):
        for box in ([30, 20, 20, 60], [math.inf, 20, 30, 60]):
            with self.assertRaises(ValueError):
                metrics.evaluate([row("a", LABEL)], [pred("a", (box, .8, 0))], threshold=.5)

    def test_calibration_rejects_train_and_test(self):
        for split in ("test", "train"):
            for func in (metrics.budget, metrics.select_threshold, metrics.sensitivity):
                with self.assertRaisesRegex(ValueError, "validation"):
                    func([row("a", LABEL, split=split)], [pred("a", TP)])

    def test_common_threshold_breaks_tie_upward_without_truncating_ap(self):
        rows = [row("a", LABEL, "2 .75 .75 .10 .10")]
        predictions = [pred("a", TP, (FP[0], .5, 2), FP, (FP[0], .5, 1))]
        threshold, result = metrics.select_threshold(rows, predictions)
        self.assertEqual(threshold, .7)
        self.assertEqual(result["f1"], metrics.evaluate(rows, predictions, threshold=.5)["f1"])
        self.assertEqual(result["map50_95"], 1)
        self.assertEqual(result["fn"], 1)

    def test_group_holdout_is_fixed_and_never_selects_on_held_scores(self):
        keys = [str(i) for i in range(10)]
        rows = [row(k, LABEL, sampling_group=str(int(k) // 2)) for k in keys]
        preds = [pred(k, (TP[0], .2 + (int(k) // 2) / 10, 0)) for k in keys]
        result = metrics.sensitivity(rows, preds)
        self.assertEqual(result, metrics.sensitivity(rows[::-1], preds[::-1]))
        self.assertEqual(sorted(result["fold_by_group"].values()), list(range(5)))
        for group, fold in result["fold_by_group"].items():
            held = result["folds"][fold]
            self.assertEqual(held["held_images"], 2)
            self.assertNotEqual(held["common_threshold"], .2 + int(group) / 10)
        for policy in ("common", "separate"):
            self.assertEqual(result["pooled"][policy]["support"], 10)
            self.assertEqual(result["pooled"][policy]["tp"], 8)
        with self.assertRaisesRegex(ValueError, "five"):
            metrics.sensitivity(rows[:8], preds[:8])
