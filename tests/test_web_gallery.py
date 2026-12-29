"""V3 sample index tests with a temporary label package and no detector or server."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.psmart import web_demo
from src.psmart.bootstrap import configure
from src.psmart.build_policenta_v3 import DEST, NAMES, SCOPE, VERSION
from src.psmart.build_public_v0 import sha256, write_json
from src.psmart.gap_review import write_csv


class GalleryIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = configure()
        import yaml
        from PIL import Image

        cls.root = Path(cls.enterClassContext(TemporaryDirectory(dir=project / ".cache/tmp")))
        cls.data = cls.root / DEST
        (cls.data / "images/val").mkdir(parents=True)
        (cls.data / "labels/val").mkdir(parents=True)
        config = dict(nc=3, names=dict(enumerate(NAMES)), annotation_scope=SCOPE, ignore_regions="ignore_regions.json")
        (cls.data / "data_spec.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
        buf = BytesIO()
        Image.new("RGB", (100, 200)).save(buf, "JPEG")
        entries, ledger, masks = [], [], {}
        for i in range(1, 198):
            uid, code = f"{i:04x}", f"P{i:03}"
            # At a long side of 640 the first G1 is 28.8 px wide and the second exactly 32.
            labels = ["1 .5 .5 .04 .2"]
            if i == 87:
                labels += ["0 .2 .4 .09 .3", "0 .8 .4 .10 .3", "2 .6 .2 .12 .04"]
            if i in (2, 3, 4):
                labels = []
            if i in (2, 87):
                masks[uid] = [dict(status="ignore", bounds_xyxy=[x, 0, x + .05, .1]) for x in (.1, .3)]
            image, label = f"images/val/{uid}.jpg", f"labels/val/{uid}.txt"
            (cls.data / image).write_bytes(buf.getvalue())
            (cls.data / label).write_text("\n".join(labels), encoding="ascii")
            row = dict(code=code, image_id=uid, split="val")
            ledger.extend(dict(row, source_line=n, yolo_row=yolo) for n, yolo in enumerate(labels, 1))
            entries.append(dict(row, image_path=image, label_path=label, sha256=sha256(cls.data / image),
                                label_sha256=sha256(cls.data / label), width=100, height=200,
                                annotation_scope=SCOPE, classified_voids=len(labels), ignored_voids=len(masks.get(uid, [])),
                                ignore_full_image=int(i in (2, 3)), confirmed_negative=int(i == 4)))
        # Paths deliberately absent. The index must never open files outside validation.
        for split in ("train", "test", "test_related"):
            entries.append(dict(entries[0], code=split, split=split, image_id=split,
                                image_path=f"images/{split}/a.jpg", label_path=f"labels/{split}/a.txt"))
        write_csv(cls.data / "manifest.csv", entries)
        write_csv(cls.data / "nhan_theo_void.csv", ledger)
        write_json(cls.data / "ignore_regions.json", masks)
        write_json(cls.data / "lock.json", dict(
            dataset_version=VERSION, source="policenta_v15", status="locked_partial_labels", class_names=NAMES,
            splits={"val": {"images": 197}},
            metadata_sha256={p.name: sha256(p) for p in cls.data.iterdir() if p.is_file()},
        ))

    def client(self, dataset=VERSION, verified=True):
        from fastapi.testclient import TestClient

        self.enterContext(patch.object(web_demo, "DemoModels", return_value=SimpleNamespace(dataset_verified=verified)))
        return TestClient(web_demo.create_app(self.root, dataset_name=dataset, device="cpu"))

    def test_only_validation_in_existing_order_with_true_source_counts(self):
        with self.client() as client:
            response = client.get("/api/samples/index")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["dataset"], VERSION)
            samples = data["samples"]
            self.assertEqual(len(samples), 197)
            index = {r["id"]: r for r in samples}
            self.assertEqual(set(index), {f"P{i:03}" for i in range(1, 198)})
            page = client.get("/api/samples").json()
            self.assertEqual(page["samples"], [{k: r[k] for k in ("id", "name", "url")} for r in samples[:12]])
            self.assertEqual(samples[0], dict(
                id="P087", name=web_demo.FEATURED_SAMPLE_NAMES["P087"], url="/demo-samples/P087.jpg",
                counts={"G1": 2, "G2": 1, "G3": 1}, narrow_g1=1, ignored=2, ignore_full_image=False,
            ))
            self.assertEqual(index["P001"]["counts"], {"G1": 0, "G2": 1, "G3": 0})
            self.assertEqual(index["P001"]["narrow_g1"], 0)
            for key, ignored, full in (("P002", 2, True), ("P003", 0, True), ("P004", 0, False)):
                self.assertEqual(index[key]["counts"], {"G1": 0, "G2": 0, "G3": 0})
                self.assertEqual(index[key]["ignored"], ignored)
                self.assertIs(index[key]["ignore_full_image"], full)

    def test_recheck_bytes_on_every_request(self):
        with self.client() as client:
            self.assertEqual(client.get("/api/samples/index").status_code, 200)
            for name in ("manifest.csv", "nhan_theo_void.csv", "ignore_regions.json", "data_spec.yaml",
                         "labels/val/0057.txt", "images/val/0057.jpg"):
                path = self.data / name
                original = path.read_bytes()
                try:
                    path.write_bytes(original + b" ")
                    with self.subTest(file=name), self.assertLogs(web_demo.LOGGER, level="WARNING"):
                        result = client.get("/api/samples/index")
                        self.assertEqual(result.status_code, 503)
                        self.assertEqual(result.json()["detail"]["code"], "gallery_unavailable")
                finally:
                    path.write_bytes(original)

    def test_unverified_gallery_and_v2_fallback(self):
        with self.assertLogs(web_demo.LOGGER, level="WARNING"), self.client(verified=False) as client:
            self.assertEqual(client.get("/api/samples/index").status_code, 503)
        with self.assertLogs(web_demo.LOGGER, level="WARNING"), self.client(dataset=web_demo.DATASET_NAME) as client:
            self.assertEqual(client.get("/api/samples/index").status_code, 404)
            self.assertEqual(client.get("/api/samples").status_code, 200)
