"""Read-only checks against the locked local evidence and the public API response."""

from pathlib import Path
import unittest
from unittest.mock import patch

from src.psmart import web_demo, web_evidence
from src.psmart.bootstrap import configure
from src.psmart.policenta_detector_data import comparison_rows


class WebEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = configure()
        cls.dataset = cls.root / "data/processed" / web_demo.DATASET_NAME

    def open_app(self, **overrides):
        from fastapi.testclient import TestClient

        return self.enterContext(TestClient(web_demo.create_app(self.root, device="cpu", **overrides)))

    def require_local_files(self, *paths):
        if not all((self.root / path).is_file() for path in paths):
            self.skipTest("Requires the local locked Policenta package and selected results")

    def test_missing_models_do_not_invent_measurements_or_thresholds(self):
        with (patch.object(web_demo, "read_demo_run", side_effect=FileNotFoundError),
              self.assertLogs(web_demo.LOGGER, level="WARNING")):
            client = self.open_app(yolo26_run="outputs/train/missing")
            info = client.get("/api/model").json()
            self.assertEqual([m["id"] for m in info["models"]], list(web_demo.MODELS))
            for model in info["models"]:
                self.assertFalse(model["ready"])
                self.assertIsNone(model["threshold"])
                self.assertEqual(model["image_size"], web_demo.MODELS[model["id"]][1])
            result = client.get("/api/experiments")
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json()["detail"]["code"], "results_unavailable")

    def test_gallery_matches_the_evaluator_and_never_serves_other_splits(self):
        self.require_local_files(self.dataset / "lock.json")
        client = self.open_app()
        rows = comparison_rows(self.dataset, "val")
        truth = web_evidence._multiclass_truth(rows, len(web_demo.CLASS_NAMES))
        self.assertEqual(len(rows), client.get("/api/samples").json()["total"])
        ignores = web_demo.read_json(self.dataset / "ignore_regions.json")
        for row in rows:
            with self.subTest(code=row["code"]):
                image_id = row["image_id"]
                boxes, classes, ignored, _, full = truth[image_id]
                result = client.get(f"/api/samples/{row['code']}/reference")
                self.assertEqual(result.status_code, 200)
                ref = result.json()
                self.assertEqual((ref["id"], ref["split"]), (row["code"], "val"))
                self.assertEqual((ref["width"], ref["height"]), (row["width"], row["height"]))
                self.assertEqual([x["box"] for x in ref["labels"]], boxes.tolist())
                self.assertEqual([x["class_id"] for x in ref["labels"]], classes.tolist())
                self.assertEqual([x["class_code"] + " " + x["class_name"] for x in ref["labels"]],
                                 [web_demo.CLASS_NAMES[c] for c in classes])
                self.assertEqual(ref["ignore_full_image"], full)
                if full:
                    # The evaluator replaces all regions with the whole frame. Display the real Voids.
                    self.assertEqual(len(ref["ignore_boxes"]), len(ignores.get(image_id, [])))
                else:
                    self.assertEqual(ref["ignore_boxes"], ignored.tolist())
        for row in web_demo.read_csv(self.dataset / "manifest.csv"):
            if row["split"] != "val":
                self.assertNotIn(row["code"], client.app.state.sample_gallery)
        self.assertEqual(client.get("/api/samples/P198/reference").status_code, 404)

    def test_mismatched_label_ledger_cannot_be_displayed(self):
        self.require_local_files(self.dataset / "lock.json")
        client = self.open_app()
        with (patch.object(Path, "read_text", return_value="0 0.5 0.5 0.5 0.5"),
              self.assertLogs(web_demo.LOGGER, level="WARNING")):
            result = client.get("/api/samples/P087/reference")
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json()["detail"]["code"], "reference_unavailable")

    def verify_measured_values(self, client, expected):
        response = client.get("/api/experiments")
        self.assertEqual(response.status_code, 200)
        actual = response.json()
        self.assertNotIn("image_ids", response.text)
        self.assertNotIn("outputs/train", response.text)
        self.assertNotIn("checkpoint_sha256", response.text)
        self.assertEqual([m["id"] for m in actual["models"]], list(expected))
        status = {m["id"]: m for m in client.get("/api/model").json()["models"]}
        registry = client.app.state.models
        for model in actual["models"]:
            key = model["id"]
            run = registry.runs[key]
            test = web_demo.read_json(run / "test/results.json")
            self.assertEqual(actual["test_images"], len(test["image_ids"]))
            measured = test["models"][key]
            for field, value in model["metrics"].items():
                self.assertEqual(value, measured["metrics"][field])
            self.assertEqual(model["threshold"], measured["threshold"])
            self.assertEqual(model["threshold"], status[key]["threshold"])
            self.assertEqual(model["image_size"], status[key]["image_size"])
            if len(expected) == 4:
                timing_path, = [self.root / k for k in registry.report_sources
                                if (self.root / k).parent.parent == run and "/latency_" in k]
            else:
                timing_path = run / "latency_dm4kbadm/results.json"
            timing = web_demo.read_json(timing_path)
            self.assertEqual(actual["latency_images"], len(timing["image_ids"]))
            self.assertEqual(actual["device"], timing["environment"]["gpu"])
            for scope in ("model_ms", "end_to_end_ms"):
                for stat in ("median", "p90"):
                    self.assertEqual(model["latency"][scope][stat], timing["models"][key][scope][stat])

    def test_original_report_without_yolo26_uses_its_own_timing(self):
        self.require_local_files(web_demo.RUN_PATH / "latency_dm4kbadm/results.json")
        with self.assertLogs(web_demo.LOGGER, level="WARNING"):
            client = self.open_app(yolo26_run="outputs/train/missing")
        self.verify_measured_values(client, web_demo.BASE_MODELS)
        extra = client.get("/api/model?model=yolo26n").json()["models"][-1]
        self.assertEqual(extra["id"], "yolo26n")
        self.assertFalse(extra["ready"])
        self.assertIsNone(extra["threshold"])

    def test_legacy_evidence_requires_the_right_ids_threshold_and_checkpoint(self):
        self.require_local_files(web_demo.RUN_PATH / "test/results.json")
        with patch.object(web_demo, "YOLO26_POINTER", Path("outputs/train/missing_pointer.json")):
            client = self.open_app()
        source = self.root / web_demo.RUN_PATH / "test/results.json"
        for field in ("image_ids", "threshold", "checkpoint_sha256"):
            changed = web_demo.read_json(source)
            if field == "image_ids":
                changed["image_ids"].reverse()
            else:
                changed["models"]["yolo11n"][field] = None

            def read_changed(path):
                return changed if path == source else web_demo.read_json(path)

            with (self.subTest(field=field), patch.object(web_evidence, "read_json", side_effect=read_changed),
                  self.assertLogs("src.psmart", level="WARNING")):
                response = client.get("/api/experiments")
                if field == "image_ids":
                    self.assertEqual(response.status_code, 503)
                else:
                    self.assertEqual([m["id"] for m in response.json()["models"]], ["ssdlite", "yolo11s"])

    def test_four_model_report_matches_sources_and_rejects_stale_results(self):
        self.require_local_files(web_demo.YOLO26_POINTER, "deliverables/yolo26n/metadata.json")
        client = self.open_app()
        self.verify_measured_values(client, web_demo.MODELS)
        registry = client.app.state.models
        prefix = registry.runs["yolo26n"].relative_to(self.root).as_posix() + "/"
        sources = registry.report_sources
        timing, = [k for k in sources if k.startswith(prefix + "latency_")]
        with patch.dict(sources, {timing: "changed"}), self.assertLogs(web_evidence.LOGGER, level="WARNING"):
            models = client.get("/api/experiments").json()["models"]
            self.assertEqual(len(models), 4)
            self.assertIsNone(models[-1]["latency"])
            self.assertTrue(all(m["latency"] for m in models[:-1]))
        with (patch.dict(sources, {prefix + "test/results.json": "changed"}),
              self.assertLogs(web_evidence.LOGGER, level="WARNING")):
            models = client.get("/api/experiments").json()["models"]
            self.assertEqual([m["id"] for m in models], list(web_demo.BASE_MODELS))
