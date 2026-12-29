from base64 import b64decode
import csv
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from src.psmart import web_demo
from src.psmart.bootstrap import configure


def image_bytes(size, *, orientation=None):
    from PIL import Image

    image = Image.new("RGB", size, "red")
    exif = Image.Exif()
    if orientation is not None:
        exif[274] = orientation
    contents = BytesIO()
    image.save(contents, format="JPEG", exif=exif)
    return contents.getvalue()


class WebDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = configure()

    def demo_checkpoint(self, model_id):
        thresholds = {"ssdlite": 0.21, "yolo11n": 0.16, "yolo11s": 0.20, "yolo26n": 0.24}
        return web_demo.DemoCheckpoint(model_id, self.root, Path(__file__), "fixture", thresholds[model_id])

    def make_web_fixture(self):
        directory = TemporaryDirectory(dir=self.root / ".cache/tmp")
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        dataset = root / "data/processed" / web_demo.DATASET_NAME
        dataset.mkdir(parents=True)
        (dataset / "manifest.csv").write_text("image_id,split\n", encoding="utf-8")
        (dataset / "ignore_regions.json").write_text("{}", encoding="utf-8")
        (dataset / "lock.json").write_text(json.dumps({"splits": {"val": {"images": 12}}}), encoding="utf-8")
        extra = "outputs/train/extra"
        for run, ids in ((root / web_demo.RUN_PATH, web_demo.BASE_MODELS), (root / extra, ("yolo26n",))):
            selected = {}
            for model_id in ids:
                checkpoint = run / model_id / web_demo.MODELS[model_id][2]
                checkpoint.parent.mkdir(parents=True)
                checkpoint.write_bytes(model_id.encode())
                selected[model_id] = {
                    "checkpoint": checkpoint.relative_to(run).as_posix(),
                    "checkpoint_sha256": web_demo.sha256(checkpoint),
                    "threshold": self.demo_checkpoint(model_id).threshold,
                    "threshold_selection": "Maximum micro F1 on validation at IoU 0.50",
                    "validation_images": 12,
                }
                (run / model_id / "selection.json").write_text(json.dumps(selected[model_id]), encoding="utf-8")
            (run / "validation_results.json").write_text(json.dumps(selected), encoding="utf-8")
            (run / "configuration.json").write_text(json.dumps({
                "dataset": dataset.relative_to(root).as_posix(), "purpose": "train", "test_used": False,
                "class_names": web_demo.CLASS_NAMES, "annotation_scope": "original_source_void_only",
                "ignore_regions_sha256": web_demo.sha256(dataset / "ignore_regions.json"),
                "lock_sha256": web_demo.sha256(dataset / "lock.json"),
                "manifest_sha256": web_demo.sha256(dataset / "manifest.csv"),
                "input_sizes": {key: web_demo.MODELS[key][1] for key in ids},
                "pretrained": {key: {"file": f"{key}.pt"} for key in ids},
            }), encoding="utf-8")
        return root, extra

    def test_yolo26_run_selection_keeps_original_models_and_uses_its_validation_threshold(self):
        from fastapi.testclient import TestClient

        root, extra = self.make_web_fixture()
        self.assertFalse(web_demo.DemoModels(root, web_demo.RUN_PATH, "cpu").ready("yolo26n"))
        pointer = root / web_demo.YOLO26_POINTER
        pointer.write_text(json.dumps({"run": extra}), encoding="utf-8")
        data = Mock()
        data.cpu.return_value.tolist.return_value = [[1, 1, 25, 30, 0.23, 0], [2, 6, 17, 22, 0.25, 2]]
        model = Mock()
        model.model.end2end = True
        model.predict.return_value = [SimpleNamespace(orig_shape=(48, 96), boxes=SimpleNamespace(data=data))]
        with (patch.object(web_demo, "load_sample_gallery", return_value={}),
              patch.object(web_demo, "_load_detector", return_value=(None, None, model, None)) as load,
              TestClient(web_demo.create_app(root, device="cpu")) as client):
            status = client.get("/api/model?model=yolo26n").json()
            self.assertTrue(all(item["ready"] for item in status["models"]))
            self.assertEqual([item["id"] for item in status["models"]], [*web_demo.BASE_MODELS, "yolo26n"])
            self.assertEqual(status["report_models"], list(web_demo.BASE_MODELS))
            self.assertEqual(status["threshold"], 0.24)
            result = client.post("/api/detect?model=yolo26n", content=image_bytes((96, 48)),
                                 headers={"content-type": "image/jpeg"}).json()
            self.assertEqual(load.call_args.args[1], root / extra / "yolo26n/train/weights/best.pt")
            self.assertEqual(model.predict.call_args.kwargs["imgsz"], 640)
            self.assertEqual(result["model"], "YOLO26n")
            self.assertEqual([item["class_code"] for item in result["detections"]], ["G3"])

        pointer.write_text(json.dumps({"run": "outputs/train/missing"}), encoding="utf-8")
        overridden = web_demo.DemoModels(root, web_demo.RUN_PATH, "cpu", yolo26_run=extra)
        self.assertTrue(overridden.ready("yolo26n"))

    def test_invalid_yolo26_run_cannot_replace_the_three_working_models(self):
        from fastapi.testclient import TestClient

        root, extra = self.make_web_fixture()
        config_file = root / extra / "configuration.json"
        config = web_demo.read_json(config_file)
        for key, value in (("purpose", "smoke"), ("test_used", True), ("ignore_regions_sha256", "mismatch"),
                           ("input_sizes", {"yolo26n": 320}), ("class_names", ["Void"])):
            with self.subTest(key=key), self.assertLogs(web_demo.LOGGER, level="WARNING"):
                config_file.write_text(json.dumps({**config, key: value}), encoding="utf-8")
                models = web_demo.DemoModels(root, web_demo.RUN_PATH, "cpu", yolo26_run=extra)
                self.assertTrue(all(models.ready(name) for name in web_demo.BASE_MODELS))
                self.assertFalse(models.ready("yolo26n"))
        config_file.write_text(json.dumps(config), encoding="utf-8")
        (root / extra / "yolo26n/train/weights/best.pt").write_bytes(b"changed")
        with (self.assertLogs(web_demo.LOGGER, level="WARNING"),
              patch.object(web_demo, "load_sample_gallery", return_value={}),
              TestClient(web_demo.create_app(root, yolo26_run=extra)) as client):
            self.assertTrue(client.get("/api/model").json()["ready"])
            self.assertFalse(client.get("/api/model?model=yolo26n").json()["ready"])
            self.assertEqual(client.post("/api/detect?model=yolo26n", content=b"image").status_code, 503)

    def test_yolo26_rejects_thresholds_without_full_validation_evidence(self):
        root, extra = self.make_web_fixture()
        dataset, run, sizes, selections = web_demo.read_demo_run(root, extra)
        for key, value in (("threshold", -0.1), ("threshold_selection", "test"), ("validation_images", 11)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "threshold"):
                selected = {**selections["yolo26n"], key: value}
                (run / "yolo26n/selection.json").write_text(json.dumps(selected), encoding="utf-8")
                web_demo.validate_checkpoint("yolo26n", dataset, run, sizes, {"yolo26n": selected})

    def test_optional_report_requires_both_run_ids_and_all_artifact_hashes(self):
        from fastapi.testclient import TestClient

        root, extra = self.make_web_fixture()
        reports = root / "deliverables/yolo26n"
        reports.mkdir(parents=True)
        files = {}
        for name in web_demo.REPORT_FILES:
            (reports / name).write_bytes(name.encode())
            files[name] = web_demo.sha256(reports / name)
        metadata = reports / "metadata.json"
        record = {"baseline_run": web_demo.RUN_PATH.as_posix(), "run": extra, "files": files}
        metadata.write_text(json.dumps(record), encoding="utf-8")
        with (patch.object(web_demo, "load_sample_gallery", return_value={}),
              TestClient(web_demo.create_app(root, yolo26_run=extra)) as client):
            self.assertEqual(client.get("/api/model").json()["report_models"], [*web_demo.BASE_MODELS, "yolo26n"])
            self.assertEqual(client.get("/baseline-comparison.png").content, b"baseline_comparison.png")
            self.assertEqual(client.get("/charts/baseline_report.pdf").content, b"baseline_report.pdf")
        for key in ("baseline_run", "run", "files"):
            with self.subTest(key=key), self.assertLogs(web_demo.LOGGER, level="WARNING"):
                metadata.write_text(json.dumps({**record, key: {} if key == "files" else "outputs/train/other"}),
                                    encoding="utf-8")
                models = web_demo.DemoModels(root, web_demo.RUN_PATH, "cpu", yolo26_run=extra)
                self.assertTrue(models.ready("yolo26n"))
                self.assertEqual(models.report_models, web_demo.BASE_MODELS)
                self.assertEqual(models.report_dir, root / "deliverables")

    def test_oriented_preview_matches_prediction_and_strips_metadata(self):
        from PIL import Image

        model = Mock()
        data = Mock()
        data.cpu.return_value.tolist.return_value = [
            [4.0, 5.0, 20.0, 25.0, 0.9, 0.0],
            [19.0, 25.0, 35.0, 43.0, 0.4, 4.0],
            [19.0, 25.0, 35.0, 43.0, 0.1, 0.0],
        ]
        model.predict.return_value = [SimpleNamespace(orig_shape=(96, 48), boxes=SimpleNamespace(data=data))]
        detector = web_demo.ShelfDetector(model, 0.2, "cpu", self.root)
        result = detector.analyze(image_bytes((96, 48), orientation=6))

        self.assertEqual((result["image"]["width"], result["image"]["height"]), (48, 96))
        model_input = model.predict.call_args.kwargs["source"]
        self.assertEqual(model_input.shape, (96, 48, 3))
        blue, green, red = model_input[0, 0].tolist()
        self.assertLess(max(blue, green), 5)
        self.assertGreater(red, 250)
        preview = result["image"]["data_url"].split(",", 1)[1]
        with Image.open(BytesIO(b64decode(preview))) as decoded:
            self.assertEqual(decoded.size, (48, 96))
            self.assertNotIn(274, decoded.getexif())
        self.assertEqual([(entry["class_code"], entry["alert"]) for entry in result["detections"]],
                         [("G1", True), ("G5", False)])
        self.assertEqual(result["detections"][0]["box"], [4.0, 5.0, 20.0, 25.0])

    def test_ssdlite_uses_rgb_and_offsets_foreground_labels(self):
        import torch

        model = Mock(return_value=[{
            "boxes": torch.tensor([[4.0, 5.0, 20.0, 25.0], [8.0, 9.0, 35.0, 43.0]]),
            "scores": torch.tensor([0.8, 0.3]),
            "labels": torch.tensor([1, 5]),
        }])
        detector = web_demo.ShelfDetector(model, 0.2, "cpu", self.root, "ssdlite")
        result = detector.analyze(image_bytes((96, 48), orientation=6))

        source, = model.call_args.args[0]
        self.assertEqual(tuple(source.shape), (3, 96, 48))
        self.assertGreater(float(source[0, 0, 0]), 0.98)
        self.assertLess(float(source[1:, 0, 0].max()), 0.02)
        self.assertEqual(result["model_id"], "ssdlite")
        self.assertEqual([(item["class_id"], item["alert"]) for item in result["detections"]],
                         [(0, True), (4, False)])

    def test_upload_limits_and_errors_have_distinct_statuses(self):
        from fastapi.testclient import TestClient

        detector = web_demo.ShelfDetector(Mock(), 0.2, "cpu", self.root)
        with (patch.object(web_demo, "read_demo_run", return_value=()),
              patch.object(web_demo, "validate_checkpoint", side_effect=self.demo_checkpoint),
              patch.object(web_demo, "load_demo_model", return_value=detector),
              TestClient(web_demo.create_app(self.root)) as client):
            status = client.get("/api/model").json()
            self.assertTrue(status["ready"])
            self.assertEqual([item["code"] for item in status["classes"]], ["G1", "G2", "G3", "G4", "G5"])
            result = client.post("/api/detect", content=b"text", headers={"content-type": "text/plain"})
            self.assertEqual(result.status_code, 415)
            self.assertEqual(result.json()["detail"]["code"], "unsupported_media_type")
            headers = {"content-type": "application/octet-stream"}
            for payload, code in ((b"", "image_required"), (b"junk", "invalid_image"),
                                  (image_bytes((16, 16)), "invalid_image")):
                result = client.post("/api/detect", content=payload, headers=headers)
                self.assertEqual(result.status_code, 422)
                self.assertEqual(result.json()["detail"]["code"], code)

            with patch.object(web_demo, "MAX_UPLOAD_BYTES", 5):
                chunked = (chunk for chunk in (b"abcd", b"xyz"))
                result = client.post("/api/detect", content=chunked, headers=headers)
            self.assertEqual(result.status_code, 413)
            self.assertEqual(result.json()["detail"]["code"], "image_too_large")

    def test_missing_checkpoint_reports_unavailable(self):
        from fastapi.testclient import TestClient

        with self.assertLogs(web_demo.LOGGER, level="WARNING"), patch.object(
            web_demo, "read_demo_run", side_effect=FileNotFoundError("missing fixture")
        ), TestClient(web_demo.create_app(self.root)) as client:
            self.assertFalse(client.get("/api/model").json()["ready"])
            response = client.post("/api/detect", content=b"image")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["code"], "model_unavailable")

    @patch.object(web_demo, "YOLO26_POINTER", Path("outputs/train/test_missing_pointer.json"))
    def test_selected_model_routes_to_its_checkpoint_and_loads_once(self):
        from fastapi.testclient import TestClient

        def detector_for_checkpoint(root, checkpoint, device):
            return Mock(**{"analyze.return_value": {
                "model_id": checkpoint.model_id, "threshold": checkpoint.threshold,
            }})

        headers = {"content-type": "application/octet-stream"}
        with (patch.object(web_demo, "read_demo_run", return_value=()),
              patch.object(web_demo, "validate_checkpoint", side_effect=self.demo_checkpoint),
              patch.object(web_demo, "load_demo_model", side_effect=detector_for_checkpoint) as load,
              TestClient(web_demo.create_app(self.root)) as client):
            status = client.get("/api/model").json()
            self.assertEqual(status["model_id"], "yolo11n")
            self.assertEqual([item["id"] for item in status["models"]], ["ssdlite", "yolo11n", "yolo11s"])
            self.assertTrue(all(item["ready"] for item in status["models"]))
            self.assertEqual(client.get("/api/model?model=yolo11s").json()["threshold"], 0.20)
            self.assertEqual(client.get("/api/model?model=unknown").status_code, 422)
            unusable = client.post("/api/detect?model=unknown", content=b"image", headers=headers)
            self.assertEqual(unusable.status_code, 422)
            self.assertEqual(unusable.json()["detail"]["code"], "unsupported_model")
            load.assert_not_called()

            for query, model_id in (("?model=ssdlite", "ssdlite"), ("?model=yolo11s", "yolo11s"),
                                    ("", "yolo11n"), ("?model=ssdlite", "ssdlite")):
                response = client.post(f"/api/detect{query}", content=b"image", headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"model_id": model_id, "threshold": self.demo_checkpoint(model_id).threshold})
            self.assertEqual([call.args[1].model_id for call in load.call_args_list], ["ssdlite", "yolo11s", "yolo11n"])

    def test_sample_gallery_paginates_searches_and_verifies_locked_validation_images(self):
        from fastapi.testclient import TestClient

        with TemporaryDirectory(dir=self.root / ".cache/tmp") as directory:
            root = Path(directory)
            dataset = root / "data/processed" / web_demo.DATASET_NAME
            (dataset / "images/val").mkdir(parents=True)
            (dataset / "images/test").mkdir()
            contents = image_bytes((96, 48))
            original = dataset / "images/val/aa.jpg"
            original.write_bytes(contents)
            digest = web_demo.sha256(original)
            records = [(web_demo.DEFAULT_SAMPLE, "val", "aa")]
            records.extend((f"P{index:03d}", "val", f"{index:02x}") for index in range(1, 14))
            records.append(("P198", "test", "bb"))
            manifest = dataset / "manifest.csv"
            with manifest.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("code", "split", "image_id", "image_path", "sha256"))
                for code, split, image_id in reversed(records):
                    path = f"images/{split}/{image_id}.jpg"
                    writer.writerow((code, split, image_id, path, digest))
                    if code != "P013":
                        (dataset / path).write_bytes(contents)
            (dataset / "lock.json").write_text(json.dumps({
                "dataset_version": web_demo.DATASET_NAME,
                "source": "policenta_v15",
                "splits": {"val": {"images": 14}},
                "metadata_sha256": {"manifest.csv": web_demo.sha256(manifest)},
            }), encoding="utf-8")

            with (patch.object(web_demo, "read_demo_run", return_value=()),
                  patch.object(web_demo, "validate_checkpoint", side_effect=self.demo_checkpoint),
                  TestClient(web_demo.create_app(root)) as client):
                first = client.get("/api/samples").json()
                self.assertEqual((first["page"], first["total_pages"], first["total"]), (1, 2, 14))
                listed = first["samples"]
                self.assertEqual([sample["id"] for sample in listed],
                                 [web_demo.DEFAULT_SAMPLE, *(f"P{index:03d}" for index in range(1, 12))])
                last = client.get("/api/samples?page=99").json()
                self.assertEqual(last["page"], 2)
                self.assertEqual([sample["id"] for sample in last["samples"]], ["P012"])
                self.assertEqual(client.get("/api/samples", params={"q": "p001"}).json()["samples"], listed[1:2])
                self.assertEqual(client.get("/api/samples", params={"q": "CÁ NHÂN"}).json()["samples"], listed[:1])
                self.assertEqual(client.get("/api/samples?q=absent&page=12").json(),
                                 {"samples": [], "page": 1, "total_pages": 1, "total": 0})
                self.assertEqual(client.get("/api/samples?page=0").status_code, 422)
                self.assertEqual(client.get("/demo-sample.jpg").content, contents)
                self.assertEqual(client.get(listed[1]["url"]).headers["content-type"], "image/jpeg")
                self.assertEqual(client.get(listed[1]["url"]).content, contents)
                self.assertEqual(client.get("/demo-samples/P013.jpg").status_code, 404)
                self.assertEqual(client.get("/demo-samples/P198.jpg").status_code, 404)

                (dataset / "images/val/01.jpg").write_bytes(b"changed after manifest verification")
                self.assertEqual(client.get(listed[1]["url"]).status_code, 404)
                self.assertEqual(client.get("/api/samples").json()["samples"], listed[:1] + listed[2:])

            with manifest.open("a", encoding="utf-8") as stream:
                stream.write("\n")
            with self.assertRaisesRegex(ValueError, "manifest does not match"):
                web_demo.load_sample_gallery(dataset)

    def test_baseline_downloads_serve_the_generated_artifact_names(self):
        from fastapi.testclient import TestClient

        with TemporaryDirectory(dir=self.root / ".cache/tmp") as directory:
            root = Path(directory)
            files = root / "deliverables"
            files.mkdir()
            expected = {"png": ("image/png", b"PNG fixture"), "pdf": ("application/pdf", b"PDF fixture")}
            for extension, (_, contents) in expected.items():
                (files / f"baseline_comparison.{extension}").write_bytes(contents)
            (files / "baseline_quality.png").write_bytes(b"Quality fixture")
            (files / "other.pdf").write_bytes(b"Not a report chart")
            with (patch.object(web_demo, "read_demo_run", return_value=()),
                  patch.object(web_demo, "validate_checkpoint", side_effect=self.demo_checkpoint),
                  patch.object(web_demo, "load_sample_gallery", return_value={}),
                  TestClient(web_demo.create_app(root)) as client):
                for extension, (media_type, contents) in expected.items():
                    response = client.get(f"/baseline-comparison.{extension}")
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["content-type"], media_type)
                    self.assertEqual(response.content, contents)
                quality = client.get("/charts/baseline_quality.png")
                self.assertEqual(quality.status_code, 200)
                self.assertEqual(quality.content, b"Quality fixture")
                self.assertEqual(client.get("/charts/other.pdf").status_code, 404)
