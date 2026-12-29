"""CPU-only V3 development endpoint checks, using an isolated synthetic release."""

import csv
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.psmart import web_demo as web
from src.psmart.bootstrap import configure
from src.psmart.build_public_v0 import read_json, sha256, write_json
from src.psmart.plot_v3 import NAMES, SOURCE, VERSION, _collect
from test_plot_v3 import fixture


API = "/api/experiments/development"


def _release(root):
    """Extend the comparison fixture with validated training and micro-curve artifacts."""
    runs, trials = fixture(root)
    dataset = root / SOURCE
    report = root / "deliverables/v3"
    ids = read_json(dataset / "splits.json")
    manifest = dataset / "manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("split", "image_id", "code", "ignore_full_image", "width", "height"))
        for split, images in ids.items():
            for i, uid in enumerate(images):
                writer.writerow((split, uid, f"P{i + 1:03d}", int(i != 0), 320, 160))
    lock = read_json(dataset / "lock.json")
    lock.update(source="policenta_v15", status="locked_partial_labels")
    lock["metadata_sha256"]["manifest.csv"] = sha256(manifest)
    write_json(dataset / "lock.json", lock)
    for run in (*runs.values(), *trials.values()):
        config = read_json(run / "configuration.json")
        config.update(lock_sha256=sha256(dataset / "lock.json"), manifest_sha256=sha256(manifest),
                      samples_per_epoch=1, pretrained={"yolo26n": {"file": "yolo26n.pt"}})
        write_json(run / "configuration.json", config)
        if config["purpose"] == "trial":
            continue
        for file in ("test/results.json", "latency_fixture/results.json"):
            item = read_json(run / file)
            item.update(lock_sha256=config["lock_sha256"], manifest_sha256=sha256(manifest),
                        test_manifest_sha256=sha256(manifest))
            write_json(run / file, item)
        name, = config["input_sizes"]
        directory = run / name
        checkpoint = directory / web.MODELS[name][2]
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(directory / "fixture.pt", checkpoint)
        selected = read_json(directory / "selection.json")
        selected["checkpoint"] = checkpoint.relative_to(run).as_posix()
        write_json(directory / "selection.json", selected)
        write_json(run / "validation_results.json", {name: selected})
        analysis = directory / "v3_analysis"
        data = read_json(analysis / "analysis.json")
        data.update(images=197, iou=.5)
        data["error_counts"]["fp"].update(boundary=0, wrong_class=0, unmatched=0)
        metrics = selected["metrics"]
        if metrics["fn"]:
            data["examples"]["miss"] = dict(code="P001", side="fn", kind="miss", image_id="val_0",
                                              target=[32, 16, 160, 128], path="private.png")
        csv_file = analysis / "thresholds.csv"
        with csv_file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            keys = ("tp", "fp", "fn", "precision", "recall", "f1")
            writer.writerow(("group", "threshold", *keys))
            writer.writerow(("Micro · Ba lớp", 1, 0, 0, 3, "", 0, 0))
            for point in (.5, 0):
                writer.writerow(("Micro · Ba lớp", point, *(metrics[k] for k in keys)))
        data["sha256"]["thresholds.csv"] = sha256(csv_file)
        write_json(analysis / "analysis.json", data)
        shutil.copytree(analysis, report / "validation" / name)
    data, sources = _collect(root, runs, "yolo11n", trials)
    write_json(report / "raw_data.json", data)
    for filename in web.REPORT_FILES:
        (report / filename).write_bytes(b"fixture chart")
    files = {f.relative_to(report).as_posix(): sha256(f) for f in report.rglob("*") if f.is_file()}
    write_json(report / "metadata.json", dict(
        dataset=VERSION, class_names=NAMES, default_model="yolo11n", seed=42, files=files, sources=sources,
        policy="D", runs={k: v.relative_to(root).as_posix() for k, v in runs.items()},
        ablation={k: v.relative_to(root).as_posix() for k, v in trials.items()},
    ))
    return report, runs, trials


class DevelopmentTests(unittest.TestCase):
    def setUp(self):
        configure()
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report, self.runs, self.trials = _release(self.root)
        # The fixture includes an aggregate manifest but no original images or ledger.
        self.enterContext(patch.object(web, "verify_v3", return_value={}))
        self.enterContext(patch.object(web, "load_sample_gallery", return_value={}))
        self.enterContext(patch.object(web, "load_demo_model", side_effect=AssertionError("No inference")))

    def client(self):
        from fastapi.testclient import TestClient

        return TestClient(web.create_app(self.root, dataset_name=VERSION, device="cpu"))

    def test_validation_only_summary(self):
        with self.client() as client:
            response = client.get(API)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(client.post(API).status_code, 405)
        payload = response.json()
        self.assertEqual((payload["dataset"], payload["split"], payload["policy"]), (VERSION, "val", "D"))
        self.assertEqual([a["policy"] for a in payload["ablation"]], list("ABCD"))
        self.assertEqual([m["id"] for m in payload["models"]], list(web.MODELS))
        base = payload["models"][0]
        self.assertEqual(base["learning"], [.1, .3])
        self.assertEqual((base["best_epoch"], base["epochs_completed"]), (2, 2))
        self.assertEqual(base["train"]["map50_95"], base["validation"]["map50_95"])
        self.assertIsNone(base["curve"][0]["precision"])
        self.assertEqual(base["curve"][1]["threshold"], base["threshold"])
        self.assertEqual(base["curve"][1]["f1"], base["validation"]["f1"])
        self.assertEqual(base["errors"]["fn"]["miss"], 2)
        self.assertEqual(base["examples"], {"miss": {"code": "P001", "side": "fn", "box": [.1, .1, .5, .8]}})
        for token in ("outputs/", "image_id", "checkpoint", "private.png", "test_", "val_0", "sha256"):
            self.assertNotIn(token, response.text)
        self.assertNotIn(API, {route.path for route in web.create_app(self.root).routes})

    def test_changed_evidence_after_cache_warmup(self):
        ssd = self.runs["ssdlite"] / "ssdlite"
        with self.client() as client:
            self.assertEqual(client.get(API).status_code, 200)
            for path in (self.report / "raw_data.json", self.report / "validation/yolo11n/thresholds.csv",
                         self.report / "validation/yolo11s/analysis.json", ssd / "history.jsonl",
                         ssd / "train_evaluation.json", self.trials["A"] / "validation_results.json"):
                with self.subTest(name=path.name), self.assertLogs("src.psmart", level="WARNING"):
                    original = path.read_bytes()
                    try:
                        path.write_bytes(original + b"\n")
                        result = client.get(API)
                        self.assertEqual(result.status_code, 503)
                        self.assertEqual(result.json()["detail"]["code"], "development_unavailable")
                        self.assertNotIn(str(path), result.text)
                    finally:
                        path.write_bytes(original)

    def test_rehashed_raw_data_cannot_override_learning(self):
        path = self.report / "raw_data.json"
        raw = read_json(path)
        raw["learning"]["yolo11n"][0] = .97
        write_json(path, raw)
        metadata = read_json(self.report / "metadata.json")
        metadata["files"][path.name] = sha256(path)
        write_json(self.report / "metadata.json", metadata)
        with self.client() as client, self.assertLogs("src.psmart", level="WARNING"):
            self.assertEqual(client.get(API).status_code, 503)

    def test_rehashed_example_must_still_belong_to_scored_validation(self):
        source = self.runs["ssdlite"] / "ssdlite/v3_analysis/analysis.json"
        exported = self.report / "validation/ssdlite/analysis.json"
        raw = self.report / "raw_data.json"
        metadata = read_json(self.report / "metadata.json")
        for wrong_id in ("test_0", "val_1"):
            with self.subTest(wrong_id=wrong_id):
                analysis = read_json(source)
                analysis["examples"]["miss"]["image_id"] = wrong_id
                write_json(source, analysis)
                shutil.copyfile(source, exported)
                data = read_json(raw)
                data["errors"]["ssdlite"]["examples"] = analysis["examples"]
                write_json(raw, data)
                metadata["sources"][source.relative_to(self.root).as_posix()] = sha256(source)
                for file in (exported, raw):
                    metadata["files"][file.relative_to(self.report).as_posix()] = sha256(file)
                write_json(self.report / "metadata.json", metadata)
                with self.client() as client, self.assertLogs("src.psmart", level="WARNING"):
                    self.assertEqual(client.get(API).status_code, 503)
