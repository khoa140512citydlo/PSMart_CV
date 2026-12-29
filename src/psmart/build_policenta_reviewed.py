"""Freeze the reviewed Policenta expansion using the locked public_v0 test."""

import argparse
import csv
import json
from pathlib import Path
import shutil
import tempfile

from .bootstrap import configure, project_path
from .build_public_v0 import (
    checked_file, label_bytes, read_csv, read_json, sha256, validate_splits, verify_package,
    write_json, write_overlays,
)
from .review_policenta import WORK, decision_label, inventory, protected_test_ids


VERSION = "policenta_reviewed_v1"
DESTINATION = Path("data/processed") / VERSION
REFERENCE = Path("data/processed/public_v0")
ANNOTATIONS = WORK / "train_val_annotations_002/manifest.csv"
REVIEW_LEDGER = WORK / "decisions.json"
SOURCE = Path("data/provenance/policenta_v15.source.json")
SELECTION = Path("data/manifests") / f"{VERSION}.selection.json"
APPROVED = {"approved_positive", "approved_negative"}


def reference_test(root):
    package = project_path(root, REFERENCE)
    lock = read_json(package / "lock.json")
    if (lock["dataset_version"], lock["status"]) != ("public_v0", "locked"):
        raise ValueError("The reference dataset must be locked public_v0")
    manifest = package / "manifest.csv"
    if sha256(manifest) != lock["metadata_sha256"]["manifest.csv"]:
        raise ValueError("The reference manifest does not match the lock")
    test = [row for row in read_csv(manifest) if row["split"] == "test"]
    if len(test) != 20 or any(row["source_split"] != "test" for row in test):
        raise ValueError("Unexpected reference test membership")
    for row in test:
        for key, digest in (("image_path", "sha256"), ("label_path", "label_sha256")):
            file = checked_file(root, REFERENCE / row[key], REFERENCE)
            if sha256(file) != row[digest]:
                raise ValueError(f"Reference test file changed: {file}")
    return test


def selected_rows(root, selected):
    entries = {row["image_id"]: row for row in read_csv(root / ANNOTATIONS) if row["state"] in APPROVED}
    if set(entries) != set(selected["retained"]) | set(selected["excluded"]) or (
        set(selected["retained"]) & set(selected["excluded"])
    ):
        raise ValueError("Selection does not account for every approved train/validation image")
    ledger = read_json(root / REVIEW_LEDGER)
    source_records = inventory(root)
    protected = protected_test_ids(root, source_records) | set(selected["test_related_ids"])
    rows = []
    for image_id, group in sorted(selected["retained"].items()):
        entry, decision, source = entries[image_id], ledger[image_id], source_records[image_id]
        split = source["source_split"]
        if (image_id in protected or split not in {"train", "val"} or split != entry["source_split"]
                or entry["state"] != decision["verdict"] or entry["draft_label_path"]):
            raise ValueError(f"Unapproved image or split: {image_id}")
        image = checked_file(root, entry["source_image_path"], "data/raw/public/policenta_v15")
        raw_label = checked_file(root, entry["source_label_path"], "data/raw/public/policenta_v15")
        label = checked_file(root, entry["approved_label_path"], WORK / "labels")
        if (entry["source_image_path"], entry["source_label_path"]) != (
            source["relative_image_path"], source["relative_label_path"]
        ) or (sha256(image), sha256(raw_label)) != (source["sha256"], source["label_sha256"]):
            raise ValueError(f"Raw image or label changed: {image_id}")
        if label.read_bytes() != decision_label(root, source, decision):
            raise ValueError(f"Working label does not match the review ledger: {image_id}")
        boxes = label.read_text(encoding="ascii").splitlines()
        if len(boxes) != int(entry["positive_region_count"]) or bool(boxes) != (entry["state"] == "approved_positive"):
            raise ValueError(f"Box count disagrees with approval: {image_id}")
        rows.append({
            "image_id": image_id, "source": "policenta_v15", "source_version": 15,
            "original_filename": image.name, "sha256": source["sha256"], "group_id": group,
            "source_split": split, "split": split, "label_status": "reviewed_positive" if boxes else "reviewed_negative",
            "width": source["width"], "height": source["height"], "box_count": len(boxes),
            "image_path": f"images/{split}/{image_id}.jpg", "label_path": f"labels/{split}/{image_id}.txt",
            "source_image_path": entry["source_image_path"], "source_label_path": entry["source_label_path"],
            "source_label_sha256": source["label_sha256"], "reviewed_label_path": entry["approved_label_path"],
            "reviewed_label_sha256": sha256(label), "label_sha256": sha256(label), "label_rows": json.dumps(boxes),
            "decision": "relabel" if boxes else "confirm_negative", "reviewer": decision["reviewer"],
            "reviewed_at": decision["reviewed_at"], "review_reason": decision["reason"],
            "review_evidence_path": decision["evidence_path"],
        })
    return rows


def write_card(stage, lock):
    splits = "\n".join(f"| {name} | {counts['images']} | {counts['positive']} | {counts['negative']} | {counts['boxes']} |"
                       for name, counts in lock["splits"].items())
    (stage / "dataset_card.md").write_text(f"""# Policenta v15 đã rà và khóa

Phiên bản {VERSION} mở rộng từ bản thử public_v0. Nguồn công khai là Policenta v15, giấy phép CC BY 4.0 theo hồ sơ bản xuất. Các quyết định rà nhãn của dự án được lưu trong manifest. [Nguồn Policenta v15]({lock['source_url']}) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

| Tập | Ảnh | Dương | Âm | Khung |
|---|---:|---:|---:|---:|
{splits}

Ảnh 416 × 416 giữ byte từ bản xuất, với tiền xử lý Stretch của nguồn. Nhãn được lưu theo định dạng YOLO chuẩn hóa. Chỉ nhóm 1 đã duyệt dùng lớp 0 empty_space. Ảnh âm đã xác nhận dùng tệp TXT rỗng.

## Cách chọn ảnh và bảo vệ test

- Train và validation giữ split nguồn. Đã lấy ảnh có nhãn toàn ảnh hoàn chỉnh từ bản làm việc train_val_annotations_002, rồi kiểm tra nhóm gần trùng. Bản chọn giữ một đại diện của nhóm trùng hoặc nghi cùng cảnh trong phần phát triển, ưu tiên giữ đại diện validation nếu một nhóm có cả hai split.
- Đã gác {lock['excluded_train_val']} ảnh train/validation đã duyệt do có khả năng liên quan tới test hoặc trùng nhóm với ảnh đại diện. Ảnh còn nhãn nháp, chưa xác định vùng hoặc cách ly nằm ngoài gói huấn luyện. [Bản chọn và lý do](selection.json)
- 20 ảnh test, nhãn và danh sách thành viên được sao nguyên byte từ public_v0. Quyết định giữ ảnh phát triển dựa trên kiểm kê nguồn, nhóm đã ghi và so khớp tự động. Chỉ dùng phần test để chấm sau khi đã chọn mô hình và ngưỡng bằng validation.
- Bản này là tập con do dự án chọn. Đối chiếu ảnh cùng cảnh có giới hạn khi góc nhìn và phần kệ thay đổi. Metadata nguồn chưa xác nhận đầy đủ buổi chụp. Test có hai ảnh âm tính, nên kết quả báo nhầm trên ảnh không có vùng trống có phạm vi hẹp.

## Kiểm tra và tái tạo

```powershell
& '.\\scripts\\project-python.ps1' -m src.psmart.build_policenta_reviewed --verify
```

Dùng cùng dữ liệu đầu vào và bản chọn đã lưu, chạy lệnh trên bỏ tùy chọn verify để tái tạo ở workspace có đích trống. Công cụ xác minh tệp trước khi công bố và từ chối ghi đè. [Manifest](manifest.csv) · [Tệp khóa](lock.json) · [Khung train](overlays/train.jpg) · [Khung validation](overlays/val.jpg)
""", encoding="utf-8", newline="\n")


def verify(root, package, destination):
    lock = read_json(package / "lock.json")
    verify_package(package, destination, lock, dataset_version=VERSION, decode_test=False)
    reference = reference_test(root)
    included = [row for row in read_csv(package / "manifest.csv") if row["split"] == "test"]
    if included != reference:
        raise ValueError("Test rows differ from locked public_v0")
    current_reference = sha256(root / REFERENCE / "lock.json")
    if current_reference != lock["reference_lock_sha256"]:
        raise ValueError("Reference test lock has changed")
    return lock


def freeze(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite {destination}")
    selected = read_json(root / SELECTION)
    if selected["dataset_version"] != VERSION or selected["reference_lock_sha256"] != sha256(root / REFERENCE / "lock.json"):
        raise ValueError("Unexpected dataset selection or reference lock")
    inputs = selected["input_sha256"]
    for path, digest in inputs.items():
        if sha256(checked_file(root, path, root)) != digest:
            raise ValueError(f"Selection input changed: {path}")
    source = read_json(root / SOURCE)
    records = selected_rows(root, selected) + reference_test(root)
    counts = validate_splits(records)
    with tempfile.TemporaryDirectory(prefix=f"{VERSION}-", dir=project_path(root, ".cache/tmp")) as staging:
        stage = Path(staging) / VERSION
        for split in counts:
            (stage / "images" / split).mkdir(parents=True)
            (stage / "labels" / split).mkdir(parents=True)
        for row in records:
            image = root / (REFERENCE / row["image_path"] if row["split"] == "test" else row["source_image_path"])
            shutil.copyfile(image, stage / row["image_path"])
            if row["split"] == "test":
                shutil.copyfile(root / REFERENCE / row["label_path"], stage / row["label_path"])
            else:
                (stage / row["label_path"]).write_bytes(label_bytes(json.loads(row["label_rows"])))
        with (stage / "manifest.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        config = {"path": destination.as_posix(), **{split: f"images/{split}" for split in counts},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8", newline="\n")
        shutil.copyfile(root / SELECTION, stage / "selection.json")
        write_overlays(root, stage, records, (), {}, splits=("train", "val"))
        lock = {
            "schema_version": 1, "dataset_version": VERSION, "status": "locked", "source_id": source["source_id"],
            "source_url": source["version_url"], "license_declared_in_export": source["license_as_listed"],
            "source_zip_sha256": source["download_record"]["zip_sha256"], "split_policy": "source_split",
            "splits": counts, "excluded_train_val": len(selected["excluded"]),
            "reference_lock_sha256": selected["reference_lock_sha256"], "input_sha256": inputs,
        }
        write_card(stage, lock)
        files = [stage / name for name in ("manifest.csv", "data.yaml", "selection.json", "dataset_card.md")]
        files.extend(sorted((stage / "overlays").glob("*.jpg")))
        lock["metadata_sha256"] = {file.relative_to(stage).as_posix(): sha256(file) for file in files}
        write_json(stage / "lock.json", lock)
        verify(root, stage, destination)
        if any(sha256(root / path) != digest for path, digest in inputs.items()):
            raise ValueError("Selection inputs changed during packaging")
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Verify the locked expansion")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    lock = verify(root, destination, destination) if args.verify else freeze(root, destination)
    print(json.dumps({"dataset": DESTINATION.as_posix(), "status": lock["status"], "splits": lock["splits"],
                      "excluded_train_val": lock["excluded_train_val"],
                      "manifest_sha256": lock["metadata_sha256"]["manifest.csv"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
