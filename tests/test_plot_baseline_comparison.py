"""Synthetic report fixtures live only inside a temporary workspace."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.psmart.build_public_v0 import read_json, sha256, write_json
from src.psmart.plot_baseline_comparison import combined_evidence, render_expanded
from src.psmart.policenta_detector_data import CLASS_NAMES, DATASET_NAME


def fixture(run, sizes):
    run.mkdir(parents=True)
    source = {"dataset": f"data/processed/{DATASET_NAME}", "manifest_sha256": "fixture"}
    write_json(run / "configuration.json", {
        **source, "purpose": "train", "test_used": False, "input_sizes": sizes, "class_names": CLASS_NAMES,
        "annotation_scope": "original_source_void_only", "lock_sha256": "a", "ignore_regions_sha256": "b",
        "seed": 42, "batch": 4, "epochs_requested": 30, "patience": 12, "splits": {"test": {"images": 1}},
    })
    test = run / "test/results.json"
    latency = run / "latency_fake/results.json"
    test.parent.mkdir()
    latency.parent.mkdir()
    selections, quality, timings = {}, {}, {}
    for name in sizes:
        checkpoint = run / name / "fixture.pt"
        checkpoint.parent.mkdir()
        checkpoint.write_bytes(name.encode())
        identity = {"threshold": 0.25, "checkpoint_sha256": sha256(checkpoint)}
        selections[name] = {**identity, "checkpoint": f"{name}/fixture.pt"}
        write_json(run / name / "selection.json", selections[name])
        per_class = {"tp": 1, "fp": 0, "fn": 0, "support": 1, "map50_95": 1, "recall": 1}
        quality[name] = {**identity, "metrics": {
            "map50": 1, "map50_95": 1, "precision": 1, "recall": 1, "f1": 1, "fully_ignored_images": 0,
            "g1_narrow": per_class, "per_class": dict.fromkeys(CLASS_NAMES, per_class),
            "confusion_matrix": {"class_names": CLASS_NAMES,
                                 "true_by_predicted": [[int(i == j) for i in range(5)] for j in range(5)]},
        }}
        timings[name] = {"threshold": identity["threshold"], "model_ms": {"median": 1, "p90": 2},
                         "end_to_end_ms": {"median": 2, "p90": 3}}
        if name == "yolo26n":
            timings[name]["checkpoint_sha256"] = identity["checkpoint_sha256"]
    write_json(run / "validation_results.json", selections)
    write_json(test, {**source, "image_ids": ["t"], "test_set": DATASET_NAME, "test_manifest_sha256": "fixture",
                      "class_names": CLASS_NAMES, "models": quality})
    write_json(latency, {**source, "models": timings, "split": "val", "image_ids": ["v"], "sampling_seed": 42,
                         "batch": 1, "precision": "fp32", "warmup": "w", "model_ms_scope": "model",
                         "end_to_end_ms_scope": "file", "environment": dict.fromkeys(
                             ("gpu", "driver", "cuda_build", "cudnn_version", "torch", "torchvision", "ultralytics"),
                             "synthetic")})
    return test, latency


class ExpandedPlotsTest(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory(dir=Path.cwd() / ".cache/tmp")
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.base = fixture(self.root / "outputs/train/base", {"ssdlite": 320, "yolo11n": 640, "yolo11s": 640})
        self.new = fixture(self.root / "outputs/train/new", {"yolo26n": 640})

    def test_mismatched_evidence_is_rejected(self):
        test, timing = self.new
        for path, field, substitute in (
            (test, "image_ids", ["other"]), (test, "manifest_sha256", "changed"),
            (test, "models.yolo26n.checkpoint_sha256", "changed"), (timing, "models.yolo26n.threshold", 0.75),
            (timing, "models.yolo26n.checkpoint_sha256", "changed"), (timing, "precision", "fp16"),
            (timing, "environment.gpu", "other"), (timing, "image_ids", ["other"]),
        ):
            with self.subTest(field=field):
                original = path.read_bytes()
                data = target = read_json(path)
                *steps, last = field.split(".")
                for key in steps:
                    target = target[key]
                target[last] = substitute
                write_json(path, data)
                with self.assertRaises(ValueError):
                    combined_evidence(self.root, *self.base, *self.new)
                path.write_bytes(original)
        raw = timing.read_bytes()
        missing_hash = read_json(timing)
        del missing_hash["models"]["yolo26n"]["checkpoint_sha256"]
        write_json(timing, missing_hash)
        with self.assertRaisesRegex(ValueError, "checkpoint_sha256"):
            combined_evidence(self.root, *self.base, *self.new)
        timing.write_bytes(raw)
        (test.parent.parent / "yolo26n/fixture.pt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            combined_evidence(self.root, *self.base, *self.new)

    def test_complete_report_is_separate_and_hash_bound(self):
        original = self.root / "deliverables/baseline_report.pdf"
        original.parent.mkdir()
        original.write_bytes(b"preserve")
        output = render_expanded(self.root, *self.base, *self.new).parent
        self.assertEqual(output, original.parent / "yolo26n")
        self.assertEqual(original.read_bytes(), b"preserve")
        metadata = read_json(output / "metadata.json")
        self.assertEqual((metadata["baseline_run"], metadata["run"]), ("outputs/train/base", "outputs/train/new"))
        self.assertEqual(len(metadata["files"]), 8)
        self.assertEqual(len(list(output.glob("*.png"))), 6)
        for filename, digest in metadata["files"].items():
            self.assertEqual(digest, sha256(output / filename))
        with self.assertRaises(FileExistsError):
            render_expanded(self.root, *self.base, *self.new)
