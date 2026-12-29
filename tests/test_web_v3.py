"""Synthetic, project-local fixtures for V3. Never use real held-out predictions here."""

import csv
from io import BytesIO
import json
from pathlib import Path
import random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.psmart import web_demo as web
from src.psmart.bootstrap import configure
from src.psmart.build_policenta_v3 import NAMES, VERSION
from src.psmart.detection_metrics import evaluate


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


class WebV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = configure()

    def setUp(self):
        from PIL import Image

        temp = TemporaryDirectory(dir=self.project / ".cache/tmp")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dataset = self.root / "data/processed" / VERSION
        self.report = self.root / "deliverables/v3"
        self.report.mkdir(parents=True)
        self.metadata = self.report / "metadata.json"
        # The real package verifier compares all 1045 source files. Here only the
        # requested references and synthetic aggregate evidence exist.
        self.enterContext(patch.object(web, "verify_v3", return_value={}))
        buf = BytesIO()
        Image.new("RGB", (100, 60)).save(buf, "JPEG")
        self.image = buf.getvalue()
        self.make_package()
        self.make_runs()

    def make_package(self):
        (self.dataset / "images/val").mkdir(parents=True)
        (self.dataset / "labels/val").mkdir(parents=True)
        self.val = [f"{i:04x}" for i in range(1, 198)]
        self.test = [f"{i:04x}" for i in range(198, 310)]
        self.labels = ["0 .5 .5 .04 .5", "1 .5 .5 .4 .5", "2 .5 .1 .4 .1"]
        rows, ledger, ignored = [], [], {}
        for i, uid in enumerate(self.val + self.test, 1):
            split = "val" if i <= 197 else "test"
            code = f"P{i:03}"
            full, negative = i in (41, 198), i == 42
            labels = [] if full or negative else self.labels
            record = dict(image_id=uid, code=code, split=split)
            for line, yolo in enumerate(labels, 1):
                ledger.append({**record, "source_line": line, "yolo_row": yolo})
            if i in (41, 87):
                ignored[uid] = [{"source_line": 4, "status": "ignore", "bounds_xyxy": [0, 0, .25, .5]}]
            image, label = f"images/{split}/{uid}.jpg", f"labels/{split}/{uid}.txt"
            if i in (41, 42, 87):
                (self.dataset / image).write_bytes(self.image)
                (self.dataset / label).write_text("\n".join(labels), encoding="ascii")
            rows.append({
                **record, "image_path": image, "label_path": label,
                "sha256": web.sha256(self.dataset / image) if i in (41, 42, 87) else "a" * 64,
                "label_sha256": web.sha256(self.dataset / label) if i in (41, 42, 87) else "b" * 64,
                "annotation_scope": "original_source_void_only", "ignore_full_image": int(full),
                "confirmed_negative": int(negative), "classified_voids": len(labels),
                "ignored_voids": int(uid in ignored),
            })
        write_rows(self.dataset / "manifest.csv", rows)
        write_rows(self.dataset / "nhan_theo_void.csv", ledger)
        write_json(self.dataset / "ignore_regions.json", ignored)
        self.splits = {"val": {"images": 197, "fully_ignored": 1},
                       "test": {"images": 112, "G1": 111, "G2": 111, "G3": 111,
                                                        "fully_ignored": 1, "narrow_g1": 111,
                                                        "ignore": 0, "confirmed_negative": 0}}
        write_json(self.dataset / "lock.json", {
            "dataset_version": VERSION, "class_names": NAMES, "status": "locked_partial_labels",
            "source": "policenta_v15", "splits": self.splits,
            "metadata_sha256": {f.name: web.sha256(f) for f in self.dataset.iterdir() if f.is_file()},
        })

    def make_runs(self, *, combined=False):
        truth = [dict(image_id=uid, width=100, height=60, label_rows=json.dumps(self.labels if i else []),
                      ignore_boxes=[], ignore_full_image=i == 0) for i, uid in enumerate(self.test)]
        predictions = [dict(image_id=uid, boxes=[[48, 15, 52, 45]], scores=[.8], class_ids=[0])
                       for uid in self.test]
        metrics = evaluate(truth, predictions, threshold=.2, class_names=NAMES)
        common = dict(dataset=self.dataset.relative_to(self.root).as_posix(), class_names=NAMES,
                      lock_sha256=web.sha256(self.dataset / "lock.json"),
                      manifest_sha256=web.sha256(self.dataset / "manifest.csv"))
        sources, files, self.runs = {}, {}, {}
        for model, (_, size, filename, _) in web.MODELS.items():
            run = self.root / "outputs/train" / ("combined" if combined else model)
            self.runs[model] = run.relative_to(self.root).as_posix()
            checkpoint = run / model / filename
            checkpoint.parent.mkdir(parents=True)
            checkpoint.write_bytes(model.encode())
            measured = dict(checkpoint_sha256=web.sha256(checkpoint), threshold=.2)
            val_file = run / model / "validation_predictions.json"
            write_json(val_file, [{"image_id": uid} for uid in self.val])
            validation_metrics = dict(map50_95=.6 if model == "yolo11s" else .4,
                                      g1_narrow={"recall": .5}, g1_false_alerts=2)
            selection = dict(**measured, checkpoint=checkpoint.relative_to(run).as_posix(), validation_images=197,
                             metrics=validation_metrics,
                             validation_predictions_sha256=web.sha256(val_file),
                             threshold_selection="Maximum micro F1 on validation at IoU 0.50")
            if combined and (run / "configuration.json").exists():
                old_config = web.read_json(run / "configuration.json")
                old_selected = web.read_json(run / "validation_results.json")
                old_test = web.read_json(run / "test/results.json")["models"]
                old_time = web.read_json(run / "latency_fixture/results.json")["models"]
            else:
                old_config, old_selected, old_test, old_time = {}, {}, {}, {}
            write_json(run / "configuration.json", dict(
                **common, purpose="train", annotation_scope="original_source_void_only", test_used=False,
                seed=42, batch=4, epochs_requested=80, patience=15, policy="A", splits=self.splits,
                precision="fp32", development_ids={"train": [], "val": self.val}, samples_per_epoch=0,
                ignore_regions_sha256=web.sha256(self.dataset / "ignore_regions.json"),
                input_sizes={**old_config.get("input_sizes", {}), model: size},
                pretrained={**old_config.get("pretrained", {}), model: {"file": model + ".pt"}},
            ))
            write_json(run / model / "selection.json", selection)
            write_json(run / "validation_results.json", {**old_selected, model: selection})
            write_json(run / "test/results.json", dict(
                **common, test_set=VERSION, test_manifest_sha256=common["manifest_sha256"],
                image_ids=self.test, models={**old_test, model: dict(**measured, metrics=metrics)},
            ))
            timing = {"median": 5.0, "p90": 6.0}
            write_json(run / "latency_fixture/results.json", dict(
                **common, sampling_seed=42, split="val", image_ids=random.Random(42).sample(self.val, 40),
                batch=1, precision="fp32", warmup="fixture", model_ms_scope="prepared", end_to_end_ms_scope="file",
                environment={k: "fixture" for k in ("gpu", "driver", "torch", "torchvision", "ultralytics",
                                                     "cuda_build", "cudnn_version")},
                models={**old_time, model: dict(**measured, model_ms=timing, end_to_end_ms=timing)},
            ))
            for name in ("configuration.json", "validation_results.json", "test/results.json",
                         "latency_fixture/results.json"):
                path = run / name
                sources[path.relative_to(self.root).as_posix()] = web.sha256(path)
        for name in web.REPORT_FILES:
            (self.report / name).write_bytes(("fixture " + name).encode())
            files[name] = web.sha256(self.report / name)
        write_json(self.metadata, dict(dataset=VERSION, class_names=NAMES, seed=42, default_model="yolo11s",
                                       runs=self.runs, sources=sources, files=files))

    def client(self):
        from fastapi.testclient import TestClient

        return TestClient(web.create_app(self.root, dataset_name=VERSION, device="cpu"))

    def test_selected_model_three_classes_and_verified_evidence(self):
        with self.client() as client:
            info = client.get("/api/model").json()
            self.assertEqual(info["dataset"], VERSION)
            self.assertEqual(info["model_id"], "yolo11s")
            self.assertEqual(info["report_models"], list(web.MODELS))
            self.assertEqual([r["alert"] for r in info["classes"]], [True, False, False])
            with patch.object(web.ShelfDetector, "_predict", return_value=[
                [1, 1, 22, 22, .75, 0], [2, 2, 23, 24, .6, 1], [2, 6, 12, 8, .8, 2],
            ]), patch.object(web, "_load_detector", return_value=(None, None, object(), None)) as load:
                data = client.post("/api/detect", content=self.image, headers={"content-type": "image/jpeg"}).json()
                self.assertEqual(load.call_args.args[2], NAMES)
                self.assertEqual(data["dataset"], VERSION)
                self.assertEqual(data["model_id"], "yolo11s")
                self.assertEqual([d["class_code"] for d in data["detections"]], ["G1", "G2", "G3"])
                self.assertEqual([d["alert"] for d in data["detections"]], [True, False, False])
            response = client.get("/api/experiments")
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("image_ids", response.text)
            report = response.json()
            self.assertEqual(report["scored_images"], 111)
            self.assertEqual(report["latency_images"], 40)
            self.assertEqual(len(report["models"]), 4)
            for model in report["models"]:
                key = model["id"]
                run = self.root / self.runs[key]
                source = web.read_json(run / "test/results.json")["models"][key]
                for k, v in model["metrics"].items():
                    self.assertEqual(v, source["metrics"][k])
                self.assertEqual(model["latency"]["model_ms"]["median"], 5)
                self.assertEqual(len(model["metrics"]["confusion_matrix"]["true_by_predicted"]), 3)
            for name in web.REPORT_FILES:
                endpoint = "/charts/" + name if name in web.REPORT_CHARTS else "/" + name.replace("_", "-")
                self.assertEqual(client.get(endpoint).content, (self.report / name).read_bytes())

    def test_reference_and_ignore_states_survive_unavailable_models(self):
        write_json(self.metadata, {"dataset": web.DATASET_NAME})
        with self.assertLogs("src.psmart", level="WARNING"), self.client() as client:
            self.assertFalse(client.get("/api/model").json()["ready"])
            self.assertEqual(client.post("/api/detect", content=self.image).status_code, 503)
            self.assertEqual(client.get("/api/experiments").status_code, 503)
            self.assertEqual(client.get("/baseline-comparison.png").status_code, 503)
            self.assertEqual(client.get("/api/samples").json()["total"], 197)
            ref = client.get("/api/samples/P087/reference").json()
            self.assertEqual([r["source_line"] for r in ref["labels"]], [1, 2, 3])
            self.assertEqual(ref["ignore_boxes"], [[0, 0, 25, 30]])
            self.assertFalse(ref["ignore_full_image"])
            self.assertTrue(client.get("/api/samples/P041/reference").json()["ignore_full_image"])
            self.assertFalse(client.get("/api/samples/P042/reference").json()["ignore_full_image"])
            self.assertEqual(client.get("/api/samples/P198/reference").status_code, 404)

    def test_single_run_with_all_models(self):
        self.make_runs(combined=True)
        with self.client() as client:
            result = client.get("/api/experiments").json()
            self.assertEqual([m["id"] for m in result["models"]], list(web.MODELS))

    def test_post_export_checker_uses_only_validation_photos(self):
        from src.psmart.web_v3_check import check_web

        def load(root, checkpoint, device):
            return web.ShelfDetector(object(), checkpoint.threshold, device, root, checkpoint.model_id, VERSION)

        with patch.object(web, "load_demo_model", side_effect=load), patch.object(
            web.ShelfDetector, "_predict", return_value=[[1, 1, 22, 22, .75, 0], [2, 2, 23, 24, .6, 1]]
        ):
            audit = check_web(self.root, self.report, "cpu")
        self.assertEqual(set(audit["checked_downloads"]), web.REPORT_FILES)
        self.assertTrue(audit["validation_checks"]["P041"]["ignore_full_image"])
        overlap = audit["validation_checks"]["P087"]["models"]["ssdlite"]["overlap"]
        self.assertEqual(overlap, {"ids": [1, 2], "pixel_xy": [12., 12.]})

    @unittest.skipUnless(shutil.which("node"), "Requires node for the JS rendering check")
    def test_six_topics_use_api_values_and_three_prediction_columns(self):
        # A small DOM stub checks generated markup. This is not a browser layout test.
        with self.client() as client:
            report = client.get("/api/experiments").json()
        script = """
import { initExperiments } from "./templates/web_demo/static/experiments.js";
import assert from "node:assert/strict";
const report = REPORT;
const nodes = {}, listeners = {};
const root = {
  querySelector: key => (nodes[key] ??= {}),
  querySelectorAll: () => [],
  addEventListener: (type, callback) => {listeners[type] = callback;}
};
globalThis.fetch = async () => ({ ok: true, json: async () => report });
globalThis.document = { getElementById: () => null };
await initExperiments(root);
const select = (id, value) => listeners.change({target: {id, value}});
for (const topic of ["overview", "quality", "classes", "errors", "confusion", "latency"]) {
  select("exp-topic", topic);
  if (topic === "classes") {
    select("exp-group", "1");
    select("exp-metric", "precision");
  }
  const body = nodes[".exp-content"].innerHTML;
  assert.equal((body.match(/data-model=/g) || []).length, 4);
  assert.ok(!body.includes("undefined"));
  assert.ok(!body.includes("NaN"));
  assert.ok(!body.includes("G4"));
  assert.ok(nodes["#chart-png"].href.endsWith(".png"));
  if (topic === "classes") assert.ok(body.includes("Thiếu Precision"));
  if (topic === "confusion") {
    assert.equal((body.match(/data-exp-cell=/g) || []).length, 9);
    assert.equal((body.match(/data-exp-sort="pred/g) || []).length, 3);
    assert.ok(body.includes("111/111"));
  }
}
""".replace("REPORT", json.dumps(report))
        proc = subprocess.run([shutil.which("node"), "--input-type=module"], cwd=self.project, input=script,
                              text=True, encoding="utf-8", capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_incompatible_report_content_even_after_rehash(self):
        model = "yolo26n"
        run = self.root / self.runs[model]
        for name, field, value in (
            ("configuration.json", "dataset", "data/processed/" + web.DATASET_NAME),
            ("configuration.json", "class_names", web.CLASS_NAMES),
            ("configuration.json", "seed", 43),
            ("configuration.json", "policy", "D"),
            ("configuration.json", "development_ids", {"train": [], "val": self.test}),
            ("test/results.json", "class_names", list(reversed(NAMES))),
            ("test/results.json", "lock_sha256", "old"),
            ("test/results.json", "image_ids", list(reversed(self.test))),
            ("test/results.json", "models.checkpoint_sha256", "v2"),
            ("latency_fixture/results.json", "models.checkpoint_sha256", "v2"),
            ("latency_fixture/results.json", "models.threshold", .5),
            ("latency_fixture/results.json", "lock_sha256", "old"),
            ("latency_fixture/results.json", "class_names", web.CLASS_NAMES),
            ("latency_fixture/results.json", "batch", 2),
            ("latency_fixture/results.json", "precision", "fp16"),
            ("latency_fixture/results.json", "warmup", "different"),
            ("latency_fixture/results.json", "sampling_seed", 43),
        ):
            with self.subTest(name=name, field=field):
                path = run / name
                original = path.read_bytes()
                data = web.read_json(path)
                if field.startswith("models."):
                    data["models"][model][field.split(".")[1]] = value
                else:
                    data[field] = value
                write_json(path, data)
                meta = web.read_json(self.metadata)
                meta["sources"][path.relative_to(self.root).as_posix()] = web.sha256(path)
                write_json(self.metadata, meta)
                with self.assertLogs("src.psmart", level="WARNING"), self.client() as client:
                    self.assertEqual(client.get("/api/experiments").status_code, 503)
                    self.assertEqual(client.get("/charts/baseline_confusion.png").status_code, 503)
                path.write_bytes(original)
                meta["sources"][path.relative_to(self.root).as_posix()] = web.sha256(path)
                write_json(self.metadata, meta)

    def test_checkpoint_or_chart_tampered_after_start(self):
        model = "ssdlite"
        for path in (self.report / "baseline_confusion.png", self.root / self.runs[model] / model / "best.pt"):
            with self.subTest(path=path), self.assertLogs("src.psmart", level="WARNING"), self.client() as client:
                original = path.read_bytes()
                path.write_bytes(b"tampered")
                self.assertEqual(client.get("/api/experiments").status_code, 503)
                self.assertEqual(client.get("/charts/baseline_report.pdf").status_code, 503)
                path.write_bytes(original)

    def test_missing_checkpoint_does_not_disable_other_models(self):
        model = "ssdlite"
        (self.root / self.runs[model] / model / "best.pt").write_bytes(b"changed")
        with self.assertLogs("src.psmart", level="WARNING"), self.client() as client:
            self.assertFalse(client.get("/api/model?model=ssdlite").json()["ready"])
            self.assertEqual(client.post("/api/detect?model=ssdlite", content=self.image).status_code, 503)
            self.assertTrue(client.get("/api/model?model=yolo11n").json()["ready"])
            self.assertEqual(client.get("/api/experiments").status_code, 503)

    def test_default_must_come_from_the_validation_ranking(self):
        meta = web.read_json(self.metadata)
        write_json(self.metadata, {**meta, "default_model": "yolo11n"})
        with self.assertLogs("src.psmart", level="WARNING"), self.client() as client:
            self.assertFalse(client.get("/api/model").json()["ready"])
            self.assertEqual(client.get("/api/experiments").status_code, 503)

    def test_lock_failure_hides_models_and_reference_images(self):
        with (self.assertLogs("src.psmart", level="WARNING"),
              patch.object(web, "verify_v3", side_effect=ValueError("changed lock")), self.client() as client):
            self.assertFalse(client.get("/api/model").json()["ready"])
            self.assertEqual(client.get("/api/samples").json()["total"], 0)
            self.assertEqual(client.get("/api/samples/P087/reference").status_code, 404)

    def test_unknown_dataset_and_cross_version_arguments_fail(self):
        for kwargs in ({"dataset_name": "unknown"}, {"dataset_name": VERSION, "yolo26_run": "outputs/train/v2"},
                       {"report_dir": "deliverables/v3"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                web.create_app(self.root, **kwargs)


class LockedV3GalleryTests(unittest.TestCase):
    def test_every_local_validation_image_against_evaluator(self):
        from fastapi.testclient import TestClient
        from src.psmart.detection_metrics import _multiclass_truth
        from src.psmart.policenta_detector_data import comparison_rows

        root = configure()
        dataset = root / "data/processed" / VERSION
        if not (dataset / "lock.json").is_file():
            self.skipTest("Requires the locally locked V3 package")
        rows = comparison_rows(dataset, "val")
        truth = _multiclass_truth(rows, len(NAMES))
        ignored = web.read_json(dataset / "ignore_regions.json")
        with TestClient(web.create_app(root, dataset_name=VERSION, device="cpu")) as client:
            self.assertEqual(client.get("/api/samples").json()["total"], 197)
            self.assertEqual(len(rows), 197)
            for row in rows:
                with self.subTest(code=row["code"]):
                    uid = row["image_id"]
                    response = client.get(f"/api/samples/{row['code']}/reference")
                    self.assertEqual(response.status_code, 200)
                    ref = response.json()
                    boxes, classes, regions, _, full = truth[uid]
                    self.assertEqual(ref["dataset"], VERSION)
                    self.assertEqual(ref["ignore_full_image"], full)
                    self.assertEqual([r["box"] for r in ref["labels"]], boxes.tolist())
                    self.assertEqual([r["class_id"] for r in ref["labels"]], classes.tolist())
                    self.assertEqual(len(ref["ignore_boxes"]), len(ignored.get(uid, [])))
                    if not full:
                        self.assertEqual(ref["ignore_boxes"], regions.tolist())
