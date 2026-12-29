import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.psmart.policenta_detector_data import CLASS_NAMES, DATASET_NAME, comparison_rows, smoke_rows


class PolicentaDetectorDataTest(TestCase):
    def test_unconfirmed_zero_class_image_is_not_background(self):
        from PIL import Image

        with TemporaryDirectory(dir=Path.cwd() / ".cache/tmp") as temporary:
            dataset = Path(temporary) / DATASET_NAME
            rows = []
            ignored = {}
            source_bounds = [0.25, 0.25, 0.5, 0.5]
            for image_id, label in (("unknown", ""), ("positive", "4 0.75 0.75 0.25 0.25\n")):
                image = dataset / "images/train" / f"{image_id}.jpg"
                annotation = dataset / "labels/train" / f"{image_id}.txt"
                image.parent.mkdir(parents=True, exist_ok=True)
                annotation.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (12, 8)).save(image)
                annotation.write_text(label, encoding="ascii")
                rows.append({"image_id": image_id, "split": "train", "classified_voids": int(bool(label)),
                             "ignored_voids": 1, "image_path": image.relative_to(dataset).as_posix(),
                             "label_path": annotation.relative_to(dataset).as_posix()})
                ignored[image_id] = [{"bounds_xyxy": source_bounds}]
            with (dataset / "manifest.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            (dataset / "ignore_regions.json").write_text(json.dumps(ignored), encoding="utf-8")

            unknown, positive = comparison_rows(dataset, "train")
            self.assertTrue(unknown["ignore_full_image"])
            self.assertEqual(unknown["ignore_boxes"], [[0.0, 0.0, 1.0, 1.0]])
            self.assertEqual((positive["width"], positive["height"]), (12, 8))
            self.assertFalse(positive["ignore_full_image"])
            self.assertEqual(positive["ignore_boxes"], [source_bounds])
            self.assertEqual(json.loads(positive["label_rows"]), ["4 0.75 0.75 0.25 0.25"])

    def test_smoke_sample_covers_every_class_and_ignore_only(self):
        rows = [{"image_id": str(i), "label_rows": json.dumps([f"{i} 0.5 0.5 0.25 0.25"]),
                 "ignore_boxes": [[0.0, 0.0, 0.2, 0.2]] if i == 4 else []}
                for i in range(len(CLASS_NAMES))]
        rows.append({"image_id": "unknown", "label_rows": "[]", "ignore_boxes": [[0.0, 0.0, 1.0, 1.0]]})
        rows.extend({**rows[0], "image_id": f"other{i}"} for i in range(20))
        selection = smoke_rows(rows, seed=42)
        self.assertEqual(len(selection), 12)
        self.assertIn(rows[5], selection)
        covered = {int(label.split()[0]) for row in selection for label in json.loads(row["label_rows"])}
        self.assertEqual(covered, set(range(len(CLASS_NAMES))))
        self.assertEqual(selection, smoke_rows(rows, seed=42))
