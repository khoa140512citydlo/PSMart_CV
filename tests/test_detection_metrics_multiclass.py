import json
import unittest

from src.psmart.detection_metrics import evaluate, select_threshold


class MulticlassDetectionMetricsTests(unittest.TestCase):
    classes = ("G1", "G2", "G3")

    def test_known_targets_win_over_ignore_and_wrong_classes_still_count(self):
        rows = [{
            "image_id": "shelf", "width": 100, "height": 100,
            "label_rows": json.dumps(["0 0.1 0.2 0.04 0.2", "1 0.5 0.5 0.2 0.2"]),
            "box_count": 2,
            "ignore_boxes": [[0.08, 0.10, 0.12, 0.30], [0.7, 0.7, 0.9, 0.9]],
        }]
        narrow = [8, 10, 12, 30]
        known = [40, 40, 60, 60]
        predictions = [{
            "image_id": "shelf",
            "boxes": [narrow, [70, 70, 90, 90], narrow, known, known, [0, 50, 10, 60]],
            "scores": [0.95, 0.9, 0.8, 0.7, 0.65, 0.51],
            "class_ids": [1, 2, 0, 1, 1, 0],
        }]

        metrics = evaluate(rows, predictions, threshold=0.5, class_names=self.classes)

        self.assertEqual((metrics["tp"], metrics["fp"], metrics["fn"]), (2, 3, 0))
        self.assertAlmostEqual(metrics["map50"], 0.75)
        self.assertEqual(metrics["per_class"]["G2"]["fp"], 2)
        self.assertEqual(metrics["per_class"]["G3"]["support"], 0)
        self.assertEqual(metrics["ignored_regions"], 2)
        self.assertEqual(metrics["ignored_predictions"], 1)
        self.assertEqual(metrics["g1_false_alerts"], 1)
        self.assertEqual(metrics["g1_narrow"], {"tp": 1, "support": 1, "recall": 1.0})
        self.assertEqual(metrics["confusion_matrix"]["true_by_predicted"], [[0, 1, 0], [0, 1, 0], [0, 0, 0]])
        self.assertEqual(metrics["localization"]["tp"], 2)

        cutoff, selection = select_threshold(rows, predictions, class_names=self.classes)
        self.assertEqual(cutoff, 0.7)
        self.assertEqual(selection, evaluate(rows, predictions, threshold=cutoff, class_names=self.classes))

    def test_zero_support_and_only_ignored_predictions_are_reported(self):
        rows = [{"image_id": "shelf", "width": 90, "height": 60,
                 "label_rows": "[]", "ignore_boxes": [[0.1, 0.2, 0.3, 0.5]]}]
        predictions = [{"image_id": "shelf", "boxes": [[10, 13, 11, 14]], "scores": [0.9], "class_ids": [1]}]

        metrics = evaluate(rows, predictions, threshold=0.5, class_names=self.classes)

        self.assertEqual((metrics["tp"], metrics["fp"], metrics["fn"]), (0, 0, 0))
        self.assertEqual(metrics["map50_95"], 0.0)
        self.assertEqual(metrics["ignored_predictions"], 1)
        self.assertIsNone(metrics["g1_narrow"]["recall"])
        cutoff, selection = select_threshold(rows, predictions, class_names=self.classes)
        self.assertEqual(cutoff, 1.0)
        self.assertEqual(selection["ignored_predictions"], 0)

    def test_missing_predictions_keep_ground_truth_support(self):
        rows = [{"image_id": "shelf", "width": 320, "height": 200,
                 "label_rows": '["2 0.4 0.4 0.1 0.1"]', "ignore_boxes": []}]
        predictions = [{"image_id": "shelf", "boxes": [], "scores": [], "class_ids": []}]
        metrics = evaluate(rows, predictions, threshold=0.5, class_names=self.classes)
        self.assertEqual(metrics["per_class"]["G3"]["fn"], 1)
        self.assertEqual(metrics["localization"]["fn"], 1)

    def test_fully_ignored_image_omits_predictions_regardless_of_area(self):
        rows = [{"image_id": "partial", "width": 100, "height": 100, "label_rows": "[]",
                 "ignore_boxes": [[0, 0, 1, 1]], "ignore_full_image": True}]
        predictions = [{"image_id": "partial", "boxes": [[20, 20, 21, 21]],
                        "scores": [1.0], "class_ids": [0]}]
        metrics = evaluate(rows, predictions, threshold=0.5, class_names=self.classes)
        self.assertEqual(metrics["fully_ignored_images"], 1)
        self.assertEqual(metrics["fully_ignored_predictions"], 1)
        self.assertEqual(metrics["ignored_predictions"], 1)
        self.assertEqual(metrics["fp"], 0)
        rows[0]["label_rows"] = '["0 0.4 0.4 0.1 0.1"]'
        with self.assertRaisesRegex(ValueError, "fully ignored image"):
            evaluate(rows, predictions, threshold=0.5, class_names=self.classes)

    def test_out_of_bounds_ignore_and_noninteger_prediction_class_are_rejected(self):
        rows = [{"image_id": "shelf", "width": 90, "height": 60,
                 "label_rows": "[]", "ignore_boxes": [[0.1, 0.2, 1.3, 0.5]]}]
        predictions = [{"image_id": "shelf", "boxes": [[9, 12, 27, 30]], "scores": [0.9], "class_ids": [1]}]
        with self.assertRaisesRegex(ValueError, "ignore box"):
            evaluate(rows, predictions, threshold=0.5, class_names=self.classes)
        rows[0]["ignore_boxes"] = []
        predictions[0]["class_ids"] = [1.0]
        with self.assertRaisesRegex(ValueError, "prediction class"):
            evaluate(rows, predictions, threshold=0.5, class_names=self.classes)
