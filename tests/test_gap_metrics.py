import json
import unittest

from src.psmart.detection_metrics import evaluate
from src.psmart.gap_metrics import choose_threshold, passes_gate, score


def truth(image_id, *boxes, size=(640, 640)):
    labels = []
    for x1, y1, x2, y2 in boxes:
        width, height = size
        coordinates = ((x1 + x2) / (2 * width), (y1 + y2) / (2 * height), (x2 - x1) / width, (y2 - y1) / height)
        labels.append("0 " + " ".join(map(str, coordinates)))
    return {"image_id": image_id, "width": size[0], "height": size[1], "label_rows": json.dumps(labels)}


def prediction(image_id, *entries):
    return {"image_id": image_id, "boxes": [box for box, _ in entries], "scores": [value for _, value in entries]}


class GapMetricsTest(unittest.TestCase):
    def test_score_preserves_common_metrics_and_reports_narrow_and_negative_counts(self):
        narrow, wide = (70, 100, 90, 180), (420, 100, 480, 180)
        rows = [truth("shelf", narrow, wide), truth("negative"), truth("smaller", (32, 48, 56, 108), size=(320, 200))]
        predictions = [
            prediction("negative", ((60, 260, 105, 310), 0.82)),
            prediction("shelf", (narrow, 0.91), (narrow, 0.86), ((432, 100, 492, 180), 0.81)),
            prediction("smaller"),
        ]
        common = evaluate(rows, predictions, threshold=0.81)
        result = score(rows, predictions, 0.81, include_per_image=True)
        self.assertEqual({key: result[key] for key in common}, common)
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (2, 2, 1))
        self.assertEqual((result["narrow_tp"], result["narrow_targets"], result["narrow_recall"]), (1, 1, 1.0))
        self.assertEqual(result["wide_recall"], 0.5)
        self.assertLess(result["ap75"], result["map50"])
        self.assertEqual(result["flagged_negative_images"], 1)
        self.assertTrue(result["per_image"]["negative"]["flagged_negative"])

    def test_equal_iou_both_targets_preserve_the_shared_last_target_rule(self):
        narrow = (128, 128, 160, 256)
        wide = (112, 160, 176, 224)
        covering_box = (112, 128, 176, 256)
        predictions = [prediction("shelf", (covering_box, 0.90))]
        wide_last = score([truth("shelf", narrow, wide, size=(1024, 1024))], predictions, 0.90)
        narrow_last = score([truth("shelf", wide, narrow, size=(1024, 1024))], predictions, 0.90)
        self.assertEqual((wide_last["tp"], narrow_last["tp"]), (1, 1))
        self.assertEqual((wide_last["narrow_tp"], narrow_last["narrow_tp"]), (0, 1))

    def test_threshold_includes_narrow_matches_without_alarm_on_negative_image(self):
        first, second, wide = (70, 100, 90, 180), (190, 100, 210, 180), (420, 100, 480, 180)
        false_alarm = (30, 250, 90, 330)
        rows = [truth("shelf", first, second, wide), truth("negative")]
        predictions = [
            prediction("shelf", (first, 0.90), (false_alarm, 0.86), (second, 0.80), (wide, 0.70)),
            prediction("negative", (false_alarm, 0.65)),
        ]
        picked = choose_threshold(rows, predictions, fp_cap=2, negative_cap=0)
        self.assertEqual(picked["threshold"], 0.70)
        self.assertEqual((picked["narrow_tp"], picked["tp"], picked["fp"], picked["flagged_negative_images"]), (2, 3, 1, 0))
        stricter = choose_threshold(rows, predictions, fp_cap=0, negative_cap=0)
        self.assertEqual(stricter["threshold"], 0.90)
        self.assertEqual(stricter["narrow_tp"], 1)

    def test_tied_f1_prefers_higher_threshold_and_mandatory_alarm_has_no_solution(self):
        narrow, wide = (70, 100, 90, 180), (420, 100, 480, 180)
        false_a, false_b = (40, 250, 90, 330), (200, 230, 250, 330)
        rows = [truth("shelf", narrow, wide), truth("negative")]
        predictions = [
            prediction("shelf", (narrow, 0.90), (wide, 0.70), (false_a, 0.70), (false_b, 0.70)),
            prediction("negative"),
        ]
        self.assertEqual(choose_threshold(rows, predictions, 2, 1)["threshold"], 0.90)
        predictions[1] = prediction("negative", (false_a, 1.0))
        with self.assertRaisesRegex(ValueError, "No threshold"):
            choose_threshold(rows, predictions, 2, 0)

    def test_gate_checks_narrow_gain_as_well_as_all_operating_point_limits(self):
        reference = dict(narrow_recall=0.31, fp=50, flagged_negative_images=5, f1=0.50, map50_95=0.20)
        candidate = dict(reference, narrow_recall=0.36, f1=0.49, map50_95=0.19)
        self.assertTrue(passes_gate(reference, candidate))
        self.assertFalse(passes_gate(reference, dict(candidate, narrow_recall=0.359)))
        self.assertFalse(passes_gate(reference, dict(candidate, fp=51)))
        self.assertFalse(passes_gate(reference, dict(candidate, flagged_negative_images=6)))
        self.assertFalse(passes_gate(reference, dict(candidate, f1=0.489)))
        self.assertFalse(passes_gate(reference, dict(candidate, map50_95=0.189)))
        self.assertFalse(passes_gate(dict(reference, narrow_recall=None), candidate))


if __name__ == "__main__":
    unittest.main()
