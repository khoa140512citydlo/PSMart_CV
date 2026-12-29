"""Audit Policenta files and publish a separate visual relabeling workspace."""

from collections import Counter
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import box_corners, checked_file, label_bytes, read_csv, sha256, validate_splits, write_json
from .gap_review import public_source, write_csv
from .review_policenta import RAW, inventory, protected_test_ids, verify_raw


SOURCE = "policenta_v15"
DESTINATION = Path("data/working/label_review/policenta_v15_recheck_v1")
SPLIT_PLAN = Path("data/processed/public_v1/split_plan.csv")
APPROVED = Path("data/processed/policenta_approved/v002/collection.csv")
GROUPS = {"val": "Validation", "train": "Train", "test": "Test"}
SOURCE_ORIGINS = {"source_void", "source_bulk_approved"}


def audit_source(root):
    from PIL import Image

    from .audit import ImageEntry, inspect_label

    records = inventory(root)
    verify_raw(root, records)
    issues = Counter()
    duplicate_counts = Counter(row["sha256"] for row in records.values())
    for image_id, row in records.items():
        image = checked_file(root, row["relative_image_path"], RAW)
        with Image.open(image) as photo:
            photo.load()
            if photo.size != (int(row["width"]), int(row["height"])) or photo.getexif().get(274, 1) != 1:
                raise ValueError(f"Raw image geometry differs from the source inventory: {image_id}")
        label = checked_file(root, row["relative_label_path"], RAW)
        entry = ImageEntry(image_id, row["source_split"], image, label)
        inspect_label(entry, {0: "Void"})
        issues.update(issue["code"] for issue in entry.issues if issue["code"] != "class_needs_review")
    summary = {
        "splits": dict(Counter(row["source_split"] for row in records.values())),
        "unique_image_sha256": len(duplicate_counts),
        "exact_duplicate_groups": sum(count > 1 for count in duplicate_counts.values()),
        "raw_label_flags": dict(issues),
    }
    return records, summary


def held_images(root, raw, active_ids):
    reasons = {key: "protected_test_group" for key in protected_test_ids(root, raw)}
    reasons.update({row["image_id"]: row["hold_reason"] for row in read_csv(root / APPROVED) if row["split"] == "held"})
    reasons.update({row["image_id"]: row["reason"] for row in read_csv(root / SPLIT_PLAN)
                    if row["source"] == SOURCE and row["split"] == "held"})
    missing = raw.keys() - active_ids
    if missing - reasons.keys():
        raise ValueError("A Policenta file outside the active splits has no recorded reason")
    return [{"image_id": key, "source_split": raw[key]["source_split"], "reason": reasons[key],
             "image_path": raw[key]["relative_image_path"], "label_path": raw[key]["relative_label_path"]}
            for key in sorted(missing)]


def inspect_pair(dataset, row, source):
    expected_status = "reviewed_positive" if int(row["box_count"]) else "reviewed_negative"
    if (row["sha256"], row["source_split"], row["width"], row["height"]) != (
        source["sha256"], source["source_split"], source["width"], source["height"],
    ) or row["label_status"] != expected_status:
        raise ValueError(f"Policenta provenance or label status differs: {row['image_id']}")
    if (row["source_image_path"], row["source_label_path"], row["source_label_sha256"]) != (
        source["relative_image_path"], source["relative_label_path"], source["label_sha256"],
    ):
        raise ValueError(f"Policenta source references differ: {row['image_id']}")
    image = checked_file(dataset, row["image_path"], f"images/{row['split']}")
    label = checked_file(dataset, row["label_path"], f"labels/{row['split']}")
    labels = json.loads(row["label_rows"])
    if (sha256(image) != row["sha256"] or sha256(label) != row["label_sha256"]
        or len(labels) != int(row["box_count"]) or label.read_bytes() != label_bytes(labels)):
        raise ValueError(f"Policenta pair differs from its manifest: {row['image_id']}")
    corners = [box_corners(label) for label in labels]
    if len(set(corners)) != len(corners):
        raise ValueError(f"Repeated box coordinates: {row['image_id']}")
    return image, corners


def review_priority(row):
    if not row["box_count"]:
        return 0 if not row["signed_negative"] else 2
    return 1 if row["label_origin"] in SOURCE_ORIGINS else 3


def render_viewer(root, stage, items, review_id):
    template = (root / "templates/gap_review.html").read_text(encoding="utf-8")
    marker = "/*__REVIEW_DATA__*/"
    if template.count(marker) != 1:
        raise ValueError("Review template requires one data marker")
    payload = {
        "title": "Rà lại nhãn Policenta v15", "review_id": review_id, "items": items, "group_labels": GROUPS,
        "links": [["Danh sách ảnh và nhãn cũ", "nhan_theo_anh.csv"], ["Tọa độ từng khung", "nhan_theo_khung.csv"]],
    }
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    (stage / "review.html").write_text(template.replace(marker, encoded), encoding="utf-8")


def prepare(root):
    destination = project_path(root, DESTINATION)
    if destination.exists():
        raise FileExistsError(destination)
    dataset, source_rows, provenance = public_source(root)
    rows = [row for row in source_rows if row["source"] == SOURCE]
    stats = validate_splits(rows, grouped=True)
    raw, raw_summary = audit_source(root)
    held = held_images(root, raw, {row["image_id"] for row in rows})
    pairs = []
    for row in rows:
        image, boxes = inspect_pair(dataset, row, raw[row["image_id"]])
        count = len(boxes)
        signed_negative = not count and row["reviewer"] == "user" and row["decision"] == "confirm_negative"
        listing = {key: row[key] for key in ("image_id", "split", "source_split", "group_id", "original_filename",
                   "label_status", "decision", "label_origin", "reviewer", "review_reason", "sha256", "label_sha256")}
        listing.update(box_count=count, signed_negative=signed_negative, width=int(row["width"]), height=int(row["height"]))
        pairs.append((listing, image, boxes))
    order = tuple(GROUPS)
    pairs.sort(key=lambda pair: (order.index(pair[0]["split"]), review_priority(pair[0]), pair[0]["image_id"]))

    with TemporaryDirectory(prefix="policenta_recheck_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "package"
        (stage / "images").mkdir(parents=True)
        catalog, annotations, items = [], [], []
        for index, (row, image, boxes) in enumerate(pairs, 1):
            code = f"P{index:03d}"
            relative = f"images/{code}.jpg"
            shutil.copyfile(image, stage / relative)
            if sha256(stage / relative) != row["sha256"]:
                raise ValueError(f"Copied review image differs: {code}")
            stats[row["split"]].setdefault("negative_missing_explicit_user_confirmation", 0)
            stats[row["split"]]["negative_missing_explicit_user_confirmation"] += int(not boxes and not row["signed_negative"])
            catalog.append({"code": code, "image": relative, **row})
            items.append({"code": code, "image": relative, "image_id": row["image_id"], "role": row["split"],
                          "group": row["split"], "source": "Policenta v15", "old_boxes": boxes,
                          "width": row["width"], "height": row["height"]})
            for number, (left, top, right, bottom) in enumerate(boxes, 1):
                annotations.append({"code": code, "image_id": row["image_id"], "split": row["split"],
                                    "box": f"C{number}", "label": "empty_space", "label_origin": row["label_origin"],
                                    "left": left, "top": top, "right": right, "bottom": bottom})

        write_csv(stage / "nhan_theo_anh.csv", catalog)
        write_csv(stage / "nhan_theo_khung.csv", annotations)
        write_csv(stage / "anh_giu_rieng.csv", held)
        audit = {**provenance, "source": SOURCE, "raw": raw_summary, "locked_splits": stats,
                 "held_reasons": dict(Counter(row["reason"] for row in held)),
                 "raw_class": "0: Void", "normalized_class": "0: empty_space"}
        write_json(stage / "audit.json", audit)
        review_id = sha256(stage / "nhan_theo_anh.csv")
        render_viewer(root, stage, items, review_id)
        files = ("nhan_theo_anh.csv", "nhan_theo_khung.csv", "anh_giu_rieng.csv", "audit.json")
        write_json(stage / "review_lock.json", {"review_id": review_id, **provenance, "files_sha256": {
            name: sha256(stage / name) for name in files
        }})
        stage.rename(destination)
    return destination


if __name__ == "__main__":
    print(prepare(configure()))
