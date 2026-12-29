"""CPU-only corruption checks. All fixtures are built under the project temp directory."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.psmart import recheck_policenta
from src.psmart.audit_policenta_void import source_regions
from src.psmart.bootstrap import configure
from src.psmart.build_policenta_v3 import DEST, NAMES, SCOPE, V2, VERSION
from src.psmart.build_public_v0 import sha256, write_json
from src.psmart.freeze_policenta_void import yolo_row
from src.psmart.gap_review import write_csv
from src.psmart.policenta_detector_data import CLASS_NAMES, comparison_rows, read_class_names
from src.psmart.run_detector_comparison import preflight, trained_models


class V3IntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = configure()

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir=self.project / ".cache/tmp")))
        self.data = self.root / DEST
        self.data.mkdir(parents=True)

    def spec(self, classes=NAMES, scope=SCOPE):
        import yaml

        config = dict(names=dict(enumerate(classes)), nc=len(classes),
                      annotation_scope=scope, ignore_regions="ignore_regions.json")
        (self.data / "data_spec.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")

    def make_row(self, label="0 .5 .5 .2 .2", *, mask=False, **overrides):
        from PIL import Image

        self.spec()
        image, target = self.data / "images/val/p.jpg", self.data / "labels/val/p.txt"
        image.parent.mkdir(parents=True, exist_ok=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (80, 40)).save(image)
        target.write_text(label, encoding="ascii")
        ignored = {"p": [{"status": "ignore", "bounds_xyxy": [0, 0, .2, .2]}]} if mask else {}
        write_json(self.data / "ignore_regions.json", ignored)
        row = dict(image_id="p", split="val", image_path="images/val/p.jpg", label_path="labels/val/p.txt",
                   confirmed_negative=0, ignore_full_image=0, annotation_scope=SCOPE,
                   classified_voids=int(bool(label)), ignored_voids=int(mask), width=80, height=40,
                   sha256=sha256(image), label_sha256=sha256(target))
        manifest = self.data / "manifest.csv"
        manifest.unlink(missing_ok=True)
        write_csv(manifest, [{**row, **overrides}])

    def test_preflight_rejects_replaced_lock_before_environment_or_gpu(self):
        write_json(self.data / "lock.json", {"dataset_version": VERSION, "class_names": NAMES})
        with patch("src.psmart.smoke_train.environment_report") as check_environment:
            with self.assertRaisesRegex(ValueError, "Unexpected V3 lock"):
                preflight(self.root, VERSION)
            check_environment.assert_not_called()

    def test_wrong_class_order_v2_names_scope_and_unknown_dataset(self):
        self.spec()
        self.assertEqual(read_class_names(self.data), ("G1 Trống thật", "G2 Hở giữa", "G3 Hở trên"))
        for names, scope in ((NAMES[::-1], SCOPE), (CLASS_NAMES, SCOPE), (NAMES, "all_regions")):
            with self.subTest(names=names, scope=scope), self.assertRaises(ValueError):
                self.spec(names, scope)
                read_class_names(self.data)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            read_class_names(self.root / "unknown")

    def test_wrong_class_id_even_when_hash_matches(self):
        for cid in (-1, 3, 4):
            self.make_row(f"{cid} .5 .5 .2 .2")
            with self.subTest(cid=cid), self.assertRaisesRegex(ValueError, "class or hash"):
                comparison_rows(self.data, "val")

    def test_stale_bytes_split_and_reference_only_images(self):
        self.make_row(mask=True)
        row, = comparison_rows(self.data, "val")
        self.assertEqual(row["ignore_boxes"], [[0, 0, .2, .2]])
        for field in ("sha256", "label_sha256"):
            self.make_row(**{field: "0" * 64})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "hash"):
                comparison_rows(self.data, "val")
        self.make_row(split="train")
        with self.assertRaisesRegex(ValueError, "file path"):
            comparison_rows(self.data, "train")
        self.make_row(split="test_related")
        with self.assertRaisesRegex(ValueError, "reference only"):
            comparison_rows(self.data, "test_related")

    def test_stale_negative_and_ignore_flags(self):
        for flags in (dict(confirmed_negative=1), dict(ignore_full_image=1),
                      dict(confirmed_negative=""), dict(label=""),
                      dict(label="", confirmed_negative=1, mask=True),
                      dict(label="", confirmed_negative=1, ignore_full_image=1)):
            self.make_row(**flags)
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                comparison_rows(self.data, "val")
        self.make_row("", ignore_full_image=1)
        full, = comparison_rows(self.data, "val")
        self.assertEqual(full["ignore_boxes"], [[0, 0, 1, 1]])
        self.assertFalse(full["confirmed_negative"])
        self.make_row("", confirmed_negative=1)
        negative, = comparison_rows(self.data, "val")
        self.assertTrue(negative["confirmed_negative"])
        self.assertFalse(negative["ignore_full_image"])
        self.assertFalse(negative["ignore_boxes"])

    def test_source_polygon_preserves_row_and_exports_its_own_envelope(self):
        label = self.root / "raw.txt"
        raw = "0 0 .3 .25 0 .5 .5 0 .3"
        label.write_text("\n" + raw, encoding="ascii")
        region, = source_regions(label)
        self.assertEqual((region["line"], region["raw_row"]), (2, raw))
        self.assertEqual(region["polygon"], [(0, .3), (.25, 0), (.5, .5), (0, .3)])
        self.assertEqual(list(map(float, yolo_row(region).split())), [0, .25, .25, .5, .5])
        for invalid in ("0 .1 .1 .2 .2 .3", "0 0 .3 .2 nan .5 .5",
                        "0 0 .3 .25 0 1.1 .5", "0 .1 .3 .1 0 .1 .5"):
            label.write_text(invalid, encoding="ascii")
            with self.subTest(row=invalid), self.assertRaises(ValueError):
                source_regions(label)

    def test_raw_audit_refuses_rotated_exif_even_if_dimensions_match(self):
        from PIL import Image

        relative = recheck_policenta.RAW / "fixture.jpg"
        (self.root / relative).parent.mkdir(parents=True)
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (40, 80)).save(self.root / relative, exif=exif)
        row = dict(relative_image_path=relative, width=40, height=80, sha256=sha256(self.root / relative))
        # Only the full archive and its inventory are replaced. The geometry check reads our JPEG.
        with (patch.object(recheck_policenta, "inventory", return_value={"p": row}),
              patch.object(recheck_policenta, "verify_raw"),
              self.assertRaisesRegex(ValueError, "Raw image geometry")):
            recheck_policenta.audit_source(self.root)

    def test_v2_run_and_swapped_checkpoint_cannot_be_used_with_v3(self):
        run = self.root / "outputs/train/fixture"
        folder = run / "yolo11n"
        folder.mkdir(parents=True)
        checkpoint = folder / "best.pt"
        checkpoint.write_bytes(b"synthetic three-class fixture")
        report = dict(dataset=DEST.as_posix(), manifest_sha256="a" * 64, lock_sha256="b" * 64,
                      class_names=list(NAMES), annotation_scope=SCOPE, ignore_regions_sha256="c" * 64,
                      pretrained={"yolo11n": {}}, splits={"val": {"images": 1}})
        config = dict(report, purpose="train", input_sizes={"yolo11n": 640})
        selection = dict(checkpoint="yolo11n/best.pt", checkpoint_sha256=sha256(checkpoint),
                         threshold=.4, validation_images=1,
                         threshold_selection="Maximum micro F1 on validation at IoU 0.50")
        write_json(folder / "selection.json", selection)
        write_json(run / "validation_results.json", {"yolo11n": selection})
        for key, value in (("dataset", V2.as_posix()), ("class_names", CLASS_NAMES),
                           ("lock_sha256", "d" * 64), ("ignore_regions_sha256", "e" * 64)):
            write_json(run / "configuration.json", {**config, key: value})
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, key):
                trained_models(self.root, report, run)
        write_json(run / "configuration.json", config)
        self.assertEqual(trained_models(self.root, report, run)[0], run)
        checkpoint.write_bytes(b"synthetic five-class replacement")
        with self.assertRaisesRegex(ValueError, "Checkpoint changed"):
            trained_models(self.root, report, run)
