"""Publish the 356 reviewed FYP v4 images as one approved, unpartitioned collection."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import checked_file, label_bytes, read_csv, read_json, sha256, write_json
from .review_fyp import RAW, SOURCE, WORK, inventory, review_links, source_labels, verify as verify_review, write_csv


DESTINATION = Path("data/processed/fyp_approved/v001")
SIGNOFF = Path("data/manifests/fyp_approved.bulk_signoff_356.json")


def approved_scope(root):
    signoff = read_json(root / SIGNOFF)
    snapshot = project_path(root, signoff["snapshot"])
    reviewed_manifest = checked_file(root, snapshot / "manifest.csv", WORK)
    if (signoff["reviewer"] != "user" or signoff["label_policy"] != "reviewed_then_draft_then_source"
        or sha256(reviewed_manifest) != signoff["manifest_sha256"]):
        raise ValueError("Working manifest does not match the approved scope")
    verify_review(snapshot)
    images, canonical, _, protected = inventory(root)
    _, extra_held = review_links(root, images, canonical, snapshot, None, None)
    protected.update(extra_held)
    held = {key for key, row in images.items() if row["source_split"] == "test" or canonical[key] in protected}
    rows = sorted(read_csv(reviewed_manifest), key=lambda row: row["image_id"])
    if {row["image_id"] for row in rows if row["review_state"].startswith("held_")} != held:
        raise ValueError("Held image status disagrees with the protected source groups")
    eligible = [row for row in rows if row["image_id"] not in held]
    unique = [row for row in eligible if row["image_id"] == row["canonical_image_id"]]
    if (len(unique) != signoff["approved_images"] or Counter(row["review_state"] for row in unique) != signoff["prior_states"]
        or any(row["review_method"] != "visual" for row in unique)):
        raise ValueError("Expected every approved FYP development group to have a visual review")
    return signoff, snapshot, images, held, eligible, unique


def selected_label(root, snapshot, row, source_boxes):
    approved = row["review_state"] == "approved_positive"
    path = row["empty_space_label_path"]
    if path:
        folder = "labels" if approved else "draft_labels"
        original = checked_file(root, snapshot / path, snapshot / folder)
        boxes = original.read_text(encoding="ascii").splitlines()
        if len(boxes) != int(row["empty_space_box_count"]) or not boxes:
            raise ValueError(f"Inconsistent working label for {row['image_id']}")
        return original, label_bytes(boxes), len(boxes), "reviewed" if approved else "approved_draft"
    if approved:
        raise ValueError(f"Missing approved working label for {row['image_id']}")
    original = checked_file(root, row["source_label_path"], RAW)
    return original, label_bytes(source_boxes), len(source_boxes), "approved_source"


def verify(root, package):
    from PIL import Image

    _, _, images, held, eligible, unique = approved_scope(root)
    lock = read_json(package / "lock.json")
    if (lock["version"], lock["status"], lock["class_names"]) != ("fyp_approved/v001", "approved_unpartitioned", {"0": "empty_space"}):
        raise ValueError("Unexpected FYP release configuration")
    if sha256(root / SIGNOFF) != lock["signoff_sha256"]:
        raise ValueError("Bulk approval record changed")
    for name, digest in lock["metadata_sha256"].items():
        if sha256(checked_file(package, name, package)) != digest:
            raise ValueError(f"Release metadata changed: {name}")

    manifest = read_csv(package / "manifest.csv")
    aliases = read_csv(package / "source_files.csv")
    if [row["image_id"] for row in manifest] != [row["image_id"] for row in unique] or len(held) != lock["held_source_files"]:
        raise ValueError("Release membership differs from the approved scope")
    if ([row["image_id"] for row in aliases] != [row["image_id"] for row in eligible] or any(
        row["canonical_image_id"] != source["canonical_image_id"] for row, source in zip(aliases, eligible, strict=True)
    )):
        raise ValueError("Source alias membership differs from the approved scope")

    expected_images, expected_labels = set(), set()
    for row in manifest:
        key = row["image_id"]
        image = checked_file(package, row["image_path"], "images")
        label = checked_file(package, row["label_path"], "labels")
        if image.stem != key or label.stem != key or sha256(image) != images[key]["sha256"]:
            raise ValueError(f"Incorrect image identity or label pairing for {key}")
        lines = label.read_text(encoding="ascii").splitlines()
        if (sha256(label) != row["label_sha256"] or len(lines) != int(row["box_count"])
            or label.read_bytes() != label_bytes(lines)):
            raise ValueError(f"Incorrect label for {key}")
        with Image.open(image) as photo:
            photo.load()
            if photo.size != (int(row["width"]), int(row["height"])) or photo.format != "JPEG":
                raise ValueError(f"Unexpected image format for {key}")
        expected_images.add(image)
        expected_labels.add(label)
    if expected_images != set((package / "images").iterdir()) or expected_labels != set((package / "labels").iterdir()):
        raise ValueError("Unexpected files in the approved FYP collection")
    if (len(manifest) != lock["images"] or len(aliases) != lock["eligible_source_files"]
        or sum(int(row["box_count"]) for row in manifest) != lock["boxes"]
        or dict(Counter(row["label_origin"] for row in manifest)) != lock["label_origins"]):
        raise ValueError("Verified release counts disagree with the lock")
    return lock


def publish(root, destination):
    if destination.exists():
        raise FileExistsError(destination)
    signoff, snapshot, images, held, eligible, unique = approved_scope(root)
    raw_labels = source_labels(root, images)
    metadata = read_json(root / SOURCE)
    signoff_hash = sha256(root / SIGNOFF)
    manifest = []
    with TemporaryDirectory(prefix="fyp-approved-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = Path(temporary) / destination.name
        (stage / "images").mkdir(parents=True)
        (stage / "labels").mkdir()
        for row in unique:
            key = row["image_id"]
            raw = images[key]
            image = checked_file(root, row["source_image_path"], RAW)
            original, payload, count, origin = selected_label(root, snapshot, row, raw_labels[key])
            image_path, label_path = f"images/{key}.jpg", f"labels/{key}.txt"
            shutil.copyfile(image, stage / image_path)
            (stage / label_path).write_bytes(payload)
            manifest.append({
                "image_id": key, "source_split": row["source_split"], "image_path": image_path, "label_path": label_path,
                "width": raw["width"], "height": raw["height"], "image_sha256": raw["sha256"],
                "source_image_path": row["source_image_path"], "label_input": original.relative_to(root).as_posix(),
                "label_input_sha256": sha256(original), "label_sha256": hashlib.sha256(payload).hexdigest(),
                "box_count": count, "label_origin": origin, "prior_review_state": row["review_state"],
                "reviewer": signoff["reviewer"], "approved_on": signoff["reviewed_at"],
            })
        write_csv(stage / "manifest.csv", manifest)
        write_csv(stage / "source_files.csv", [
            {field: row[field] for field in ("image_id", "canonical_image_id", "source_split", "source_image_path", "image_sha256")}
            for row in eligible
        ])
        counts = Counter(row["label_origin"] for row in manifest)
        boxes = sum(row["box_count"] for row in manifest)
        lines = [
            "# FYP v4 đã chốt nhãn", "",
            f"Bộ chung có {len(manifest)} cặp ảnh và nhãn, với {boxes:,} khung thuộc lớp 0 `empty_space`. Người dùng đã xác nhận 339 ảnh chờ cùng 17 ảnh đã chốt trước.", "",
            f"Bản xuất tập hợp {len(eligible)} tệp ảnh nguồn. Mỗi nhóm trùng byte dùng một ảnh đại diện. Tập test FYP và các ảnh liên quan test Policenta gồm {len(held)} tệp, đang được giữ riêng trong gói làm việc.", "",
            f"Dùng {counts['reviewed']} nhãn đã chốt, {counts['approved_draft']} nhãn làm việc được người dùng chốt theo lô và {counts['approved_source']} nhãn `100- O-O-S` gốc cho các ảnh chưa có khung nháp. Cột `label_origin` ghi nguồn nhãn trên từng ảnh.", "",
            "Ảnh nằm trong `images/` và nhãn YOLO tương ứng nằm trong `labels/`. `source_split` ghi phân tập nguồn để truy vết. Gói này là một tập chung theo xác nhận của người dùng.", "",
            f"Nguồn FYP v4 có giấy phép CC BY 4.0 theo hồ sơ bản xuất. [FYP v4]({metadata['version_url']}) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)", "",
            "[Danh mục ảnh và nhãn](manifest.csv) · [Các tệp nguồn theo ảnh đại diện](source_files.csv) · [Tệp khóa](lock.json)", "",
        ]
        (stage / "dataset_card.md").write_text("\n".join(lines), encoding="utf-8")
        lock = {
            "version": "fyp_approved/v001", "status": "approved_unpartitioned", "class_names": {0: "empty_space"},
            "images": len(manifest), "boxes": boxes, "eligible_source_files": len(eligible), "held_source_files": len(held),
            "label_origins": dict(counts), "signoff_sha256": signoff_hash, "source_manifest_sha256": signoff["manifest_sha256"],
            "metadata_sha256": {path.name: sha256(path) for path in stage.iterdir() if path.is_file()},
        }
        write_json(stage / "lock.json", lock)
        verify(root, stage)
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    lock = verify(root, destination) if args.verify else publish(root, destination)
    print(f"{lock['version']}: {lock['images']} image-label pairs, {lock['boxes']} boxes; {lock['label_origins']}")


if __name__ == "__main__":
    main()
