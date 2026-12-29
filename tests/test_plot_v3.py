"""Synthetic reports stay in a temporary project-local tree. No real split is inferred or scored."""

import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from src.psmart.bootstrap import configure
from src.psmart.build_public_v0 import read_json, sha256, write_json
from src.psmart.detection_metrics import evaluate
from src.psmart.plot_v3 import HARDWARE, MODELS, NAMES, POLICIES, SOURCE, VERSION, _collect, publish


def _score(image_count, correct):
    labels = ["0 .125 .25 .04 .25", "1 .375 .25 .125 .25", "2 .625 .25 .125 .25"]
    row = {"image_id": "fixture", "width": 320, "height": 160, "label_rows": json.dumps(labels),
           "ignore_boxes": [], "ignore_full_image": False}
    boxes = [[33.6, 20, 46.4, 60], [100, 20, 140, 60], [180, 20, 220, 60]]
    pred = {"image_id": "fixture", "boxes": boxes[:correct], "class_ids": list(range(correct)),
            "scores": [.5] * correct}
    metrics = evaluate([row], [pred], threshold=.5, class_names=NAMES)
    metrics["fully_ignored_images"] = image_count - 1
    return metrics


def _run(root, base, ids, model, policy, correct, *, trial=False):
    from PIL import Image

    run = root / "outputs/train" / (policy if trial else model)
    directory = run / model
    directory.mkdir(parents=True)
    config = {
        **base, "policy": policy, "test_used": False, "purpose": "trial" if trial else "train",
        "input_sizes": {model: 320 if model == "ssdlite" else 640}, "patience": 0 if trial else 2,
    }
    write_json(run / "configuration.json", config)
    model_path = directory / "fixture.pt"
    model_path.write_bytes(run.name.encode("ascii"))
    identity = {"threshold": .5, "checkpoint_sha256": sha256(model_path)}
    training = {
        "history": [{"metrics/mAP50-95(B)": .4}, {"metrics/mAP50-95(B)": .6}],
        "epochs_completed": 2, "optimizer_updates": 5, "best_epoch": 2,
        "fully_ignored_batches_skipped": 0, "policy": policy, "seed": 42,
    }
    if model == "ssdlite":
        history = directory / "history.jsonl"
        history.write_text('{"validation_map50_95": 0.1}\n{"validation_map50_95": 0.3}\n', encoding="utf-8")
        training["history"] = history.relative_to(root).as_posix()
    write_json(directory / "validation_predictions.json", [])
    selected = {
        **identity, "checkpoint": f"{model}/fixture.pt", "training": training,
        "validation_predictions_sha256": sha256(directory / "validation_predictions.json"),
        "validation_images": 197, "metrics": _score(197, correct),
        "threshold_selection": "Maximum micro F1 on validation at IoU 0.50",
    }
    write_json(run / "validation_results.json", {model: selected})
    write_json(directory / "selection.json", selected)
    if trial:
        return run
    common = {k: base[k] for k in ("dataset", "manifest_sha256", "lock_sha256", "class_names")}
    (run / "test").mkdir()
    write_json(run / "test" / (model + "_predictions.json"), [])
    write_json(run / "test/results.json", {
        **common, "test_set": VERSION, "test_manifest_sha256": base["manifest_sha256"], "image_ids": ids["test"],
        "models": {model: {**identity, "metrics": _score(112, correct)}},
    })
    timing = run / "latency_fixture"
    timing.mkdir()
    sample = random.Random(42).sample(ids["val"], 40)
    write_json(timing / (model + ".json"), [{"image_id": key, "model_ms": 1, "end_to_end_ms": 2} for key in sample])
    write_json(timing / "results.json", {
        **common, "environment": base["environment"], "batch": 1, "precision": "fp32", "sampling_seed": 42,
        "image_ids": sample, "split": "val", "warmup": "First five images repeated twice per model",
        "model_ms_scope": "m", "end_to_end_ms_scope": "e",
        "models": {model: {**identity, "model_ms": {"median": 1, "p90": 1},
                           "end_to_end_ms": {"median": 2, "p90": 2}}},
    })
    write_json(directory / "train_predictions.json", [])
    write_json(directory / "train_evaluation.json", {
        **identity, "metrics": _score(1, correct), "parameters": 123456, "flops": None, "profile_method": "synthetic",
        "images": 1, "augmentation": False, "input_size": config["input_sizes"][model],
    })
    analysis = directory / "v3_analysis"
    analysis.mkdir()
    Image.new("RGB", (40, 20), "gray").save(analysis / "pr_f1.png")
    write_json(analysis / "analysis.json", {
        "dataset": VERSION, "class_names": NAMES, "threshold": .5, "metrics": selected["metrics"], "split": "val",
        "examples": {}, "notes": [], "error_names": {}, "sha256": {"pr_f1.png": sha256(analysis / "pr_f1.png")},
        "error_counts": {"fp": {"duplicate": 0}, "fn": {"wrong_class": 0, "low_score": 0,
                                                        "boundary": 0, "miss": 3 - correct}},
    })
    return run


def fixture(root):
    folder = root / SOURCE
    folder.mkdir(parents=True)
    ids = {"val": [f"val_{i}" for i in range(197)], "test": [f"test_{i}" for i in range(112)], "train": ["fixture"]}
    splits = {name: {"images": len(keys), "G1": 1, "G2": 1, "G3": 1, "ignore": 0, "narrow_g1": 1,
                     "fully_ignored": len(keys) - 1, "confirmed_negative": 0} for name, keys in ids.items()}
    write_json(folder / "splits.json", ids)
    write_json(folder / "ignore_regions.json", {})
    (folder / "manifest.csv").write_text("Synthetic fixture", encoding="utf-8")
    digests = {p.name: sha256(p) for p in folder.iterdir()}
    write_json(folder / "lock.json", {"dataset_version": VERSION, "class_names": NAMES, "splits": splits,
                                     "metadata_sha256": digests})
    source = root / "src/psmart/detection_metrics.py"
    source.parent.mkdir(parents=True)
    source.write_text("# Synthetic evaluator identity", encoding="utf-8")
    base = {
        "dataset": SOURCE, "manifest_sha256": digests["manifest.csv"], "ignore_regions_sha256": digests["ignore_regions.json"],
        "lock_sha256": sha256(folder / "lock.json"), "splits": splits, "class_names": NAMES, "batch": 4,
        "seed": 42, "precision": "fp32", "epochs_requested": 2, "samples_per_epoch": 3,
        "environment": dict.fromkeys(HARDWARE, "Synthetic"), "pretrained": {"yolo11n": "fixture"},
        "annotation_scope": "original_source_void_only", "source_hashes": {"detection_metrics": sha256(source)},
        "development_ids": {"train": ["fixture"], "val": ids["val"]},
    }
    runs = {m: _run(root, base, ids, m, "D", n) for m, n in zip(MODELS, (1, 3, 2, 2), strict=True)}
    trials = {p: _run(root, base, ids, "yolo11n", p, n, trial=True)
              for p, n in zip(POLICIES, (1, 2, 2, 3), strict=True)}
    return runs, trials


class PlotV3Test(unittest.TestCase):
    def setUp(self):
        configure()
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.runs, self.trials = fixture(self.root)
        self.output = self.root / "deliverables/v3"

    def test_reject_mixed_evidence_before_render(self):
        run = self.runs["ssdlite"]
        for relative, field, substitute in (
            ("configuration.json", "seed", 43),
            ("configuration.json", "purpose", "pilot"),
            ("configuration.json", "class_names", [*NAMES, "G4", "G5"]),
            ("test/results.json", "image_ids", ["val_1"]),
            ("test/results.json", "models.ssdlite.threshold", .7),
            ("test/results.json", "models.ssdlite.checkpoint_sha256", "other"),
            ("latency_fixture/results.json", "lock_sha256", "other"),
            ("latency_fixture/results.json", "models.ssdlite.checkpoint_sha256", "other"),
            ("latency_fixture/results.json", "environment.gpu", "other"),
            ("latency_fixture/results.json", "models.ssdlite.model_ms.p90", 2.5),
            ("ssdlite/train_evaluation.json", "threshold", .7),
        ):
            with self.subTest(relative=relative, field=field):
                path = run / relative
                before = path.read_bytes()
                payload = edit = read_json(path)
                *keys, last = field.split(".")
                for key in keys:
                    edit = edit[key]
                edit[last] = substitute
                write_json(path, payload)
                with self.assertRaises(ValueError):
                    _collect(self.root, self.runs, "yolo11n", self.trials)
                path.write_bytes(before)
        with self.assertRaisesRegex(ValueError, "Default model"):
            _collect(self.root, self.runs, "ssdlite", self.trials)
        (self.trials["D"] / "yolo11n/fixture.pt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            _collect(self.root, self.runs, "yolo11n", self.trials)
        self.assertFalse(self.output.exists())

    def test_separate_report_source_hashes_and_pp(self):
        v2 = self.output.parent / "baseline_report.pdf"
        v2.parent.mkdir()
        v2.write_bytes(b"keep")
        result = publish(self.root, self.runs, "yolo11n", self.trials, self.output)
        self.assertEqual(result, self.output)
        self.assertEqual(v2.read_bytes(), b"keep")
        metadata = read_json(result / "metadata.json")
        self.assertEqual(metadata["policy"], "D")
        self.assertEqual(metadata["default_model"], "yolo11n")
        self.assertEqual(len(list(result.glob("*.png"))), 6)
        self.assertTrue((result / "baseline_report.pdf").read_bytes().startswith(b"%PDF"))
        self.assertIn("appendix/learning_curves.png", metadata["files"])
        for name, digest in metadata["files"].items():
            self.assertEqual(sha256(result / name), digest)
        for path, digest in metadata["sources"].items():
            self.assertEqual(sha256(self.root / path), digest)
        raw = read_json(result / "raw_data.json")
        self.assertAlmostEqual(raw["versus_ssdlite"]["yolo11n"]["percentage_points"]["map50_95"], 200 / 3)
        self.assertEqual(set(raw["ablation"]["D"]["versus"]), {"A", "B", "C"})
        with self.assertRaises(FileExistsError):
            publish(self.root, self.runs, "yolo11n", self.trials, self.output)
