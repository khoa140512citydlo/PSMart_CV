"""Check isolation of the Policenta YOLO26n extension from the existing baseline."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.psmart.build_public_v0 import sha256, write_json
from src.psmart.policenta_detector_data import CLASS_NAMES
from src.psmart import run_detector_comparison as comparison


class DetectorRunGroupsTest(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory(dir=Path.cwd() / ".cache/tmp")
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.run = self.root / "outputs/train/experiment"
        self.run.mkdir(parents=True)
        self.report = {
            "dataset": f"data/processed/{comparison.POLICENTA_FIVE}",
            "class_names": list(CLASS_NAMES), "ignore_regions_sha256": "ignore",
            "annotation_scope": "original_source_void_only", "manifest_sha256": "manifest",
            "lock_sha256": "lock", "splits": {"val": {"images": 197}},
        }

    def create_run(self, names, purpose="train"):
        sizes = {name: comparison.MODELS[name][2] for name in names}
        self.report["pretrained"] = {name: {} for name in names}
        write_json(self.run / "configuration.json", {**self.report, "purpose": purpose, "input_sizes": sizes})
        selections = {}
        for name in names:
            checkpoint = self.run / name / "weights.pt"
            checkpoint.parent.mkdir(exist_ok=True)
            checkpoint.write_bytes(name.encode())
            selections[name] = {
                "checkpoint": checkpoint.relative_to(self.run).as_posix(), "checkpoint_sha256": sha256(checkpoint),
                "validation_images": 197, "threshold_selection": "Maximum micro F1 on validation at IoU 0.50",
                "threshold": 0.125,
            }
            write_json(checkpoint.parent / "selection.json", selections[name])
        write_json(self.run / "validation_results.json", selections)

    def test_only_expected_groups_are_available_for_scoring(self):
        for names in (comparison.BASELINE, comparison.EXTENSION):
            with self.subTest(names=names):
                self.create_run(names)
                self.assertEqual(comparison.run_models(self.root, self.run), names)
                run, validated = comparison.trained_models(self.root, self.report, self.run)
                self.assertEqual(run, self.run)
                self.assertEqual(tuple(validated), names)
        self.create_run(("yolo11s", "yolo26n"))
        with self.assertRaisesRegex(ValueError, "Unsupported model group"):
            comparison.run_models(self.root, self.run)

    def test_reject_smoke_pilot_and_mismatched_labels(self):
        for purpose in ("smoke", "pilot"):
            with self.subTest(purpose=purpose), self.assertRaises(ValueError):
                self.create_run(comparison.EXTENSION, purpose)
                comparison.trained_models(self.root, self.report, self.run)
        self.create_run(comparison.EXTENSION)
        with self.assertRaisesRegex(ValueError, "different labels"):
            comparison.trained_models(self.root, {**self.report, "ignore_regions_sha256": "other"}, self.run)
        write_json(self.run / "yolo26n/selection.json", {})
        with self.assertRaisesRegex(ValueError, "Selection changed"):
            comparison.trained_models(self.root, self.report, self.run)

    def test_extension_is_limited_to_the_five_class_version(self):
        with self.assertRaisesRegex(ValueError, comparison.POLICENTA_FIVE):
            comparison.preflight(self.root, "public_v5", comparison.EXTENSION)
