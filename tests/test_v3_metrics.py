"""Synthetic regression cases. No test-split predictions are loaded."""

import csv
import json
from pathlib import Path
import tempfile
import unittest

from src.psmart.bootstrap import configure
from src.psmart.detection_metrics import evaluate, select_threshold
from src.psmart.v3_analysis import analyze


NAMES = ("G1 Trống thật", "G2 Hở giữa", "G3 Hở trên")


def row(key, *labels, **options):
    return {
        "image_id": key, "image_path": key + ".jpg", "split": "val", "width": 320, "height": 160,
        "label_rows": json.dumps(labels), "ignore_boxes": [], "ignore_full_image": False,
        "confirmed_negative": False, **options,
    }


def prediction(key, *detections):
    return {"image_id": key, "boxes": [box for box, _, _ in detections],
            "scores": [score for _, score, _ in detections], "class_ids": [cls for _, _, cls in detections]}


class V3MetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure()

    def test_location_condition_and_class_matching_are_independent(self):
        box = [20, 20, 60, 60]
        rows = [row("a", "0 .125 .25 .125 .25", ignore_boxes=[[0, 0, 1, 1]])]
        preds = [prediction("a", (box, .91, 1), (box, .90, 0), (box, .8, 0))]
        result = evaluate(rows, preds, class_names=NAMES, threshold=.80)
        self.assertEqual(result["localization"]["matched_pairs"], 1)
        self.assertEqual(result["confusion_matrix"]["true_by_predicted"], [[0, 1, 0], [0, 0, 0], [0, 0, 0]])
        conditional = result["conditional_classification"]
        self.assertEqual(conditional["correct"], 0)
        self.assertEqual(conditional["accuracy"], 0)
        self.assertEqual(conditional["pair_errors"][0]["first_as_second"], 1)
        self.assertIsNone(conditional["per_class"][NAMES[1]]["accuracy"])
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (1, 2, 0))
        self.assertEqual(result["g1_false_alerts"], 1)
        self.assertEqual(result["ignored_predictions"], 0)
        self.assertIsNone(result["per_class"][NAMES[2]]["map50"])
        self.assertIsNone(result["per_class"][NAMES[2]]["precision"])
        self.assertIn(f"per_class.{NAMES[2]}.support", result["unavailable_reasons"])

    def test_ignore_is_per_region_and_exact_half_is_ignored(self):
        rows = [row("a", "2 .125 .25 .125 .25", ignore_boxes=[
            [0.50, 0, .625, 1], [.875, 0, 1, 1],
        ])]
        # First box is half inside one region. The second spans both regions,
        # but neither alone covers half of it.
        preds = [prediction("a", ([120, 0, 200, 100], .9, 0), ([160, 0, 320, 100], .7, 0))]
        score = evaluate(rows, preds, threshold=.6, class_names=NAMES)
        self.assertEqual(score["ignored_predictions"], 1)
        self.assertEqual(score["fp"], 1)
        self.assertEqual(score["fn"], 1)

    def test_negative_fp_count_is_by_image_and_whole_ignore_is_excluded(self):
        rows = [row("a", confirmed_negative=True), row("b", confirmed_negative=True),
                row("c", ignore_full_image=True), row("d", "1 .125 .25 .125 .25")]
        box = [20, 20, 60, 60]
        preds = [prediction("a", (box, .8, 0), (box, .9, 0)), prediction("b", (box, .2, 0)),
                 prediction("c", (box, .9, 0)), prediction("d", (box, .7, 2))]
        metrics = evaluate(rows, preds, threshold=.5, class_names=NAMES)
        self.assertEqual((metrics["tp"], metrics["fp"], metrics["fn"]), (0, 3, 1))
        self.assertEqual(metrics["evaluated_images"], 3)
        self.assertEqual(metrics["confirmed_negative_images"], 2)
        self.assertEqual(metrics["negative_images_with_fp"], 1)
        self.assertEqual(metrics["negative_images_with_g1_fp"], 1)
        self.assertEqual(metrics["fully_ignored_predictions"], 1)
        self.assertEqual(metrics["conditional_classification"]["pair_errors"][2]["first_as_second"], 1)
        rows[0]["ignore_boxes"] = [[0, 0, .5, .5]]
        with self.assertRaisesRegex(ValueError, "Confirmed negative"):
            evaluate(rows, preds, threshold=.5, class_names=NAMES)

    def test_all_ignored_has_no_measurable_ap_or_recall(self):
        rows = [row("a", ignore_full_image=True, ignored_voids="4", ignore_boxes=[[0, 0, 1, 1]])]
        result = evaluate(rows, [prediction("a")], threshold=.5, class_names=NAMES)
        self.assertEqual(result["evaluated_images"], 0)
        self.assertEqual(result["ignored_regions"], 1)
        self.assertEqual(result["ignored_source_regions"], 4)
        for key in ("map50", "map50_95", "recall", "precision", "f1"):
            self.assertIsNone(result[key])
        self.assertIsNone(result["conditional_classification"]["accuracy"])
        self.assertIn("support", result["unavailable_reasons"])
        with self.assertRaisesRegex(ValueError, "supervision"):
            evaluate([row("a")], [prediction("a")], threshold=.5, class_names=NAMES)

    def test_tied_f1_takes_higher_threshold_and_ap_uses_lower_scores(self):
        rows = [row("a", "0 .125 .25 .125 .25", "2 .625 .25 .125 .25")]
        preds = [prediction("a", ([20, 20, 60, 60], .9, 0), ([180, 20, 220, 60], .7, 2),
                            ([260, 20, 300, 60], .7, 2), ([0, 0, 10, 10], .7, 1))]
        threshold, result = select_threshold(rows, preds, class_names=NAMES)
        self.assertEqual(threshold, .9)
        self.assertEqual(result["f1"], evaluate(rows, preds, threshold=.7, class_names=NAMES)["f1"])
        self.assertEqual(result["fn"], 1)
        self.assertEqual(result["map50_95"], 1)

    def test_narrow_cutoff_excludes_exactly_32_pixels_in_portrait(self):
        rows = [row("a", "0 .25 .5 .1 .25", "0 .75 .5 .099 .25", width=160, height=320)]
        preds = [prediction("a", ([32, 120, 48, 200], .8, 0), ([112, 120, 128, 200], .7, 0))]
        metrics = evaluate(rows, preds, threshold=.7, class_names=NAMES)
        self.assertEqual(metrics["g1_narrow"], {"tp": 1, "support": 1, "recall": 1.0})

    def test_validation_report_matches_common_metrics_and_cannot_overwrite_or_read_test(self):
        from PIL import Image

        rows = [row("fixture", "0 .125 .25 .04 .25", "1 .375 .25 .125 .25", "2 .625 .25 .125 .25",
                    "1 .875 .25 .125 .25", "0 .125 .75 .125 .25", ignore_boxes=[[0, 0, .03, .05]])]
        first = [33.6, 20, 46.4, 60]
        preds = [prediction("fixture", (first, .98, 1), (first, .97, 0), (first, .94, 0),
                            ([100, 20, 140, 60], .93, 0), ([200, 20, 240, 60], .81, 2),
                            ([260, 20, 300, 60], .3, 1), ([260, 100, 300, 140], .6, 0))]
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            orientation = Image.Exif()
            orientation[274] = 6
            Image.new("RGB", (160, 320), "gray").save(base / "fixture.jpg", exif=orientation)
            with self.assertRaisesRegex(ValueError, "validation-only"):
                analyze(base, [dict(rows[0], split="test")], preds, .5, base, class_names=NAMES)
            result = analyze(base, rows, preds, .5, base, class_names=NAMES)
            self.assertEqual(result["metrics"], evaluate(rows, preds, threshold=.5, class_names=NAMES))
            self.assertEqual(result["error_counts"]["fp"]["duplicate"], 1)
            self.assertEqual(result["error_counts"]["fp"]["wrong_class"], 2)
            for key in ("miss", "low_score", "boundary", "wrong_class"):
                self.assertEqual(result["error_counts"]["fn"][key], 1)
            directory = base / "v3_analysis"
            self.assertEqual(result, json.loads((directory / "analysis.json").read_text(encoding="utf-8")))
            self.assertEqual(len(result["examples"]), 6)
            for example in result["examples"].values():
                with Image.open(directory / example["path"]) as picture:
                    picture.verify()
            with (directory / result["thresholds"]).open(encoding="utf-8-sig") as stream:
                chosen = next(point for point in csv.DictReader(stream) if float(point["threshold"]) == .5)
            self.assertAlmostEqual(float(chosen["f1"]), result["metrics"]["f1"])
            with self.assertRaises(FileExistsError):
                analyze(base, rows, preds, .5, base, class_names=NAMES)
