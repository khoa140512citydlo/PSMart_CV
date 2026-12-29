import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.psmart import gap_review as review
from src.psmart.build_public_v0 import label_bytes, read_csv, sha256, write_json


class GapReviewTest(TestCase):
    def test_reserved_rows_cannot_jump_a_pending_review(self):
        sample = [{"image_id": key, "code": key, "role": "val_tune", "stratum": "negative", "priority": str(index)}
                  for index, key in enumerate(("first", "reserve"), 1)]
        quotas = {"val_tune": {"negative": 1}}
        decisions = {"reserve": {"status": "reviewed_negative"}}
        with self.assertRaisesRegex(ValueError, "Review pending: first"):
            review.choose_reviewed(sample, decisions, quotas, ("val_tune",))
        decisions["first"] = {"status": "hold"}
        self.assertEqual(review.choose_reviewed(sample, decisions, quotas, ("val_tune",)), [sample[1]])

    def test_freeze_keeps_identical_images_and_excludes_unsigned_empty_label(self):
        workspace = Path.cwd().resolve()
        with TemporaryDirectory(dir=workspace / ".cache/tmp", prefix="test_gap_freeze_") as temporary:
            root = Path(temporary)
            dataset = root / "fixture"
            rows = []
            for key, role, positive in (
                ("train_positive", "train", True), ("train_negative", "train", False),
                ("train_unknown", "train", False), ("tune_positive", "val_tune", True),
                ("tune_negative", "val_tune", False), ("audit_positive", "val_audit", True),
                ("audit_negative", "val_audit", False),
            ):
                split = "train" if role == "train" else "val"
                boxes = ["0 0.5 0.5 0.2 0.3"] if positive else []
                image = dataset / "images" / split / f"{key}.jpg"
                label = dataset / "labels" / split / f"{key}.txt"
                image.parent.mkdir(parents=True, exist_ok=True)
                label.parent.mkdir(parents=True, exist_ok=True)
                # Pixel decoding is verified by the source audit. This fixture targets the frozen train pair.
                image.write_bytes(key.encode())
                label.write_bytes(label_bytes(boxes))
                rows.append({
                    "image_id": key, "code": key, "source": "policenta_v15", "audit_group": key,
                    "source_split": split, "split": split, "role": role, "stratum": "positive" if positive else "negative",
                    "priority": "1", "group_id": key, "sha256": sha256(image), "width": "640", "height": "640",
                    "image_path": image.relative_to(dataset).as_posix(), "label_path": label.relative_to(dataset).as_posix(),
                    "label_rows": json.dumps(boxes), "label_sha256": sha256(label), "box_count": str(len(boxes)),
                    "label_status": "reviewed_positive" if positive else "reviewed_negative",
                    "reviewer": "user" if not positive and key != "train_unknown" else "",
                    "decision": "accept_source_void" if key == "train_unknown" or positive else "confirm_negative",
                })
            sample = [row for row in rows if row["image_id"] != "train_unknown"]
            lock = {"review_id": "fixture", "manifest_sha256": "source_manifest", "lock_sha256": "source_lock",
                    "quotas": {role: {"positive": 1, "negative": 1} for role in review.ROLES}}
            decisions = [{"image_id": row["image_id"], "status": row["label_status"],
                          "boxes": [[0.0, 0.33, 0.2, 1.0]] if row["stratum"] == "positive" else [],
                          "reviewer": "test fixture", "reason": "Exercise boundary coordinates and changed labels"}
                         for row in sample]
            path = root / "decisions.json"
            write_json(path, {"review_id": "fixture", "decisions": decisions})
            with patch.object(review, "_load_review", return_value=(dataset, rows, sample, rows, lock)), \
                    patch.object(review, "PAIR", "paired"):
                pair = review.freeze(root, path)
            a = {row["image_id"]: row for row in read_csv(pair / "a/manifest.csv")}
            b = {row["image_id"]: row for row in read_csv(pair / "b/manifest.csv")}
            self.assertNotIn("train_unknown", a)
            self.assertEqual(a.keys(), b.keys())
            self.assertNotEqual(a["train_positive"]["label_sha256"], b["train_positive"]["label_sha256"])
            for key in a.keys() - {"train_positive"}:
                self.assertEqual(a[key]["label_sha256"], b[key]["label_sha256"])
            self.assertEqual(a["audit_positive"]["split"], "audit")
            (pair / "signed_decisions.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Review ledger"):
                review._verify_pair(pair)
