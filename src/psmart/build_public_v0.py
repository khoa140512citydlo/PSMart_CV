"""Freeze or verify the reviewed Policenta v15 subset for Prompt 3B."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile

from .bootstrap import configure, project_path


REVIEW = Path("data/working/label_review/public_review_001")
PREVIEW = REVIEW / "public_v0_preview.json"
SELECTION = Path("data/manifests/public_v0.selection.json")
SOURCE = Path("data/provenance/policenta_v15.source.json")
DESTINATION = Path("data/processed/public_v0")
SPLITS = ("train", "val", "test")
ACCEPTED = {"keep_positive", "relabel", "confirm_negative"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def checked_file(root, relative, directory):
    path = project_path(root, relative)
    if not path.is_relative_to(project_path(root, directory)) or not path.is_file():
        raise ValueError(f"Unexpected or missing file: {relative}")
    return path


def box_corners(row):
    class_id, cx, cy, width, height = row.split()
    cx, cy, width, height = map(float, (cx, cy, width, height))
    if class_id != "0" or not all(map(math.isfinite, (cx, cy, width, height))):
        raise ValueError(f"Invalid class or box: {row}")
    left, right = cx - width / 2, cx + width / 2
    top, bottom = cy - height / 2, cy + height / 2
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError(f"Box outside the image: {row}")
    return left, top, right, bottom


def label_bytes(rows):
    if len(rows) != len(set(rows)):
        raise ValueError("Repeated box in reviewed label")
    for row in rows:
        box_corners(row)
    return ("\n".join(rows) + "\n").encode("ascii") if rows else b""


def split_counts(records):
    counts = {split: Counter(images=0, positive=0, negative=0, boxes=0) for split in SPLITS}
    for row in records:
        boxes = int(row["box_count"])
        counts[row["split"]].update(images=1, boxes=boxes)
        counts[row["split"]]["positive" if boxes else "negative"] += 1
    return {split: dict(values) for split, values in counts.items()}


def validate_splits(records, *, grouped=False):
    counts = split_counts(records)
    if any(not values["positive"] or not values["negative"] for values in counts.values()):
        raise ValueError("Each split must contain the reviewed positive and negative examples")
    groups = defaultdict(set)
    for row in records:
        if row["source_split"] != row["split"] and not (
            grouped and row["source_split"] in {"train", "val"} and row["split"] in {"train", "val"}
        ):
            raise ValueError(f"Changed source split: {row['image_id']}")
        if row["group_id"]:
            groups[row["group_id"]].add(row["split"])
    if any(len(splits) > 1 for splits in groups.values()):
        raise ValueError("A scene group spans multiple splits")
    if len({row["sha256"] for row in records}) != len(records):
        raise ValueError("Retained images are not unique by SHA-256")
    return counts


def load_review(root):
    import yaml

    preview = read_json(root / PREVIEW)
    selection = read_json(root / SELECTION)
    if (preview["status"], preview["intended_version"], preview["split_policy"]) != (
        "working_preview", "public_v0", "source_split"
    ) or selection["dataset_version"] != "public_v0":
        raise ValueError("Unexpected dataset selection")
    if sha256(root / PREVIEW) != selection["preview_sha256"]:
        raise ValueError("The preview no longer matches the reviewed selection")
    for relative, expected in preview["input_sha256"].items():
        if sha256(checked_file(root, relative, root)) != expected:
            raise ValueError(f"Review input changed: {relative}")

    source = read_json(root / SOURCE)
    export = source["observed_export"]
    download = source["download_record"]
    export_dir = project_path(root, download["relative_export_directory"])
    if not export_dir.is_relative_to(root / "data/raw/public/policenta_v15") or not export["verified"]:
        raise ValueError("Unverified Policenta export")
    archive = checked_file(root, download["relative_zip_path"], "data/raw/public/policenta_v15")
    if sha256(archive) != download["zip_sha256"]:
        raise ValueError("Policenta archive hash changed")
    source_yaml = checked_file(root, export["source_yaml_path"], export_dir)
    raw_config = yaml.safe_load(source_yaml.read_text(encoding="utf-8-sig"))
    mapping = selection["class_mapping"]
    if (raw_config["names"], raw_config["roboflow"]["version"], raw_config["roboflow"]["license"]) != (
        ["Void"], 15, "CC BY 4.0"
    ) or (mapping["source_id"], mapping["source_name"], mapping["target_id"], mapping["target_name"]) != (
        0, "Void", 0, "empty_space"
    ):
        raise ValueError("Source class, version, license or mapping changed")

    queue = {row["item_id"]: row for row in read_csv(root / REVIEW / "review_queue.csv")}
    log = {row["item_id"]: row for row in read_csv(root / REVIEW / "review_log.csv")}
    preview_rows = {row["image_id"]: row for row in preview["images"]}
    if len(preview_rows) != len(preview["images"]):
        raise ValueError("Repeated image in the review preview")
    protected = queue["DG001"]["member_image_ids"].split(" | ")
    dg001_retained = set(protected) & preview_rows.keys()
    if log["DG001"]["decision"] != "group_together" or len(dg001_retained) != 1:
        raise ValueError("DG001 protection is missing")
    if preview_rows[next(iter(dg001_retained))]["split"] != "test":
        raise ValueError("The DG001 representative must remain in test")

    seen = set()
    excluded = set()
    groups = {}
    for group in selection["groups"]:
        retained = group["retain"]
        members = [retained, *group["exclude"]]
        if (retained not in preview_rows or len(members) != len(set(members)) or seen.intersection(members)
            or any(member not in queue for member in members)):
            raise ValueError(f"Invalid group membership: {group['group_id']}")
        if any(queue[member]["source_split"] == "test" for member in members) and queue[retained]["source_split"] != "test":
            raise ValueError(f"Group with test evidence must retain test: {group['group_id']}")
        seen.update(members)
        excluded.update(group["exclude"])
        groups[retained] = group["group_id"]

    records = []
    for item_id, candidate in preview_rows.items():
        if item_id in excluded:
            continue
        entry, decision = queue[item_id], log[item_id]
        split = entry["source_split"]
        if ((entry["source"], split, entry["image_path"], entry["label_path"]) != (
                "policenta_v15", candidate["split"], candidate["image_path"], candidate["raw_label_path"]
            ) or decision["decision"] not in ACCEPTED or decision["decision"] != candidate["decision"]
            or decision["reviewer"] != "user" or not decision["reviewed_at"] or not decision["reason"]):
            raise ValueError(f"Missing approval or source evidence for {item_id}")
        if entry["group_id"] and (entry["group_id"] != "DG001" or item_id not in dg001_retained):
            raise ValueError(f"Unresolved source group: {item_id}")
        checked_file(root, decision["evidence_path"], root)
        image = checked_file(root, entry["image_path"], export_dir)
        original_label = checked_file(root, entry["label_path"], export_dir)
        if (sha256(image), sha256(original_label)) != (candidate["image_sha256"], candidate["raw_label_sha256"]):
            raise ValueError(f"Raw data changed after review: {item_id}")

        label, rows = None, []
        if decision["decision"] == "keep_positive":
            label = original_label
        elif decision["decision"] == "relabel":
            label = checked_file(root, decision["corrected_label_path"], REVIEW / "corrected_labels")
        if label:
            if (label.relative_to(root).as_posix(), sha256(label)) != (
                candidate["label_path_for_packaging"], candidate["label_sha256_for_packaging"]
            ):
                raise ValueError(f"Reviewed label changed: {item_id}")
            rows = [" ".join(line.split()) for line in label.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
            if not rows:
                raise ValueError(f"Reviewed positive image has no box: {item_id}")
        annotations = label_bytes(rows)
        if len(rows) != candidate["box_count"]:
            raise ValueError(f"Box count changed: {item_id}")
        records.append({
            "image_id": item_id, "source": entry["source"], "source_version": 15,
            "original_filename": image.name, "sha256": candidate["image_sha256"],
            "group_id": entry["group_id"] or groups.get(item_id, ""), "source_split": split, "split": split,
            "label_status": "reviewed_positive" if rows else "reviewed_negative",
            "width": candidate["width"], "height": candidate["height"], "box_count": len(rows),
            "image_path": f"images/{split}/{item_id}.jpg", "label_path": f"labels/{split}/{item_id}.txt",
            "source_image_path": entry["image_path"], "source_label_path": entry["label_path"],
            "source_label_sha256": candidate["raw_label_sha256"],
            "reviewed_label_path": label.relative_to(root).as_posix() if label else "",
            "reviewed_label_sha256": sha256(label) if label else "",
            "label_sha256": hashlib.sha256(annotations).hexdigest(), "label_rows": json.dumps(rows),
            "decision": decision["decision"], "reviewer": decision["reviewer"],
            "reviewed_at": decision["reviewed_at"], "review_reason": decision["reason"],
            "review_evidence_path": decision["evidence_path"],
        })

    if len(records) != selection["expected_retained_images"]:
        raise ValueError("Retained image count differs from the reviewed selection")
    paths = {row["source_image_path"] for row in records}
    audit_path, = [path for path in preview["input_sha256"] if path.endswith("/matches.csv")]
    pairs = read_csv(root / audit_path)
    if any(pair["path_a"] in paths and pair["path_b"] in paths for pair in pairs):
        raise ValueError("An audit duplicate pair remains in the subset")
    return preview, selection, source, queue, protected, records


def write_overlays(root, stage, records, groups, queue, *, splits=SPLITS):
    from PIL import Image, ImageDraw, ImageFont

    overlays = stage / "overlays"
    overlays.mkdir()
    font = ImageFont.load_default(size=15)
    tile, caption, columns = 192, 23, 6
    for split in splits:
        entries = [record for record in records if record["split"] == split]
        n_rows = (len(entries) + columns - 1) // columns
        with Image.new("RGB", (columns * tile, n_rows * (tile + caption)), "#20242b") as sheet:
            draw = ImageDraw.Draw(sheet)
            for index, record in enumerate(entries):
                row, col = divmod(index, columns)
                x, y = col * tile, row * (tile + caption)
                with Image.open(stage / record["image_path"]) as image:
                    sheet.paste(image.resize((tile, tile), Image.Resampling.LANCZOS), (x, y + caption))
                lines = (stage / record["label_path"]).read_text(encoding="ascii").splitlines()
                draw.text((x + 5, y + 3), f"{record['image_id'][:8]}   {len(lines)} box", font=font, fill="white")
                for line in lines:
                    x1, y1, x2, y2 = (min(tile - 1, round(tile * value)) for value in box_corners(line))
                    draw.rectangle((x + x1, y + caption + y1, x + x2, y + caption + y2),
                                   outline="#53f1a0", width=2)
            sheet.save(overlays / f"{split}.jpg", quality=93)

    tile, caption = 416, 34
    for group in groups:
        members = [group["retain"], *group["exclude"]]
        with Image.new("RGB", (len(members) * tile, tile + caption), "#20242b") as sheet:
            draw = ImageDraw.Draw(sheet)
            for index, member in enumerate(members):
                entry = queue[member]
                source = checked_file(root, entry["image_path"], "data/raw/public/policenta_v15")
                with Image.open(source) as image:
                    sheet.paste(image.resize((tile, tile), Image.Resampling.LANCZOS), (index * tile, caption))
                status = "Retained" if index == 0 else "Held out"
                text = f"{member[:8]}   {entry['source_split']}   {status}"
                draw.text((index * tile + 8, 8), text, font=font, fill="white")
            if group["evidence"] != f"overlays/group_{group['group_id']}.jpg":
                raise ValueError("Unexpected group evidence path")
            sheet.save(stage / group["evidence"], quality=93)


def write_card(stage, report):
    total = sum(split["images"] for split in report["splits"].values())
    lines = "\n".join(f"| {name} | {s['images']} | {s['positive']} | {s['negative']} | {s['boxes']} |"
                      for name, s in report["splits"].items())
    holdouts = "\n".join(f"- `{g['group_id']}`. {g['reason']} [Ảnh đối chiếu]({g['evidence']})."
                           for g in report["reviewed_scene_groups"])
    (stage / "dataset_card.md").write_text(f"""# Policenta public_v0

Bản đã khóa dùng cho lượt chạy thử kỹ thuật PS MART Shelf AI. {total} ảnh được chọn từ 65 ảnh đã duyệt của bản xuất Policenta v15. Bản xuất thực nhận 1.045 ảnh. Trang nguồn công bố 1.050 ảnh. Ảnh dùng trong bản này giữ split nguồn, vì vậy đây là tập con do dự án chọn và cần nêu phạm vi đó khi báo cáo.

Nguồn ảnh và nhãn gốc do Policenta công bố với giấy phép CC BY 4.0 theo bản xuất. PS MART Shelf AI rà, sửa các nhãn được xác nhận và lọc nhóm ảnh trước khi đóng gói. [Policenta v15]({report['source_url']}) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Dữ liệu đã đóng gói

| Split | Ảnh | Có vùng trống | Không có vùng trống | Box |
|---|---:|---:|---:|---:|
{lines}

Ảnh JPEG giữ nguyên byte từ bản xuất, kích thước 416 × 416 do tiền xử lý Stretch của nguồn. Khung theo YOLO `class cx cy width height`, chuẩn hóa theo ảnh này. Mã `0` trong các khung đã duyệt dùng tên `empty_space` ở bản dẫn xuất. Nhãn nguồn tên `Void`. Bản làm việc có thể đã giữ nguyên, bỏ hoặc thêm khung theo quyết định rà. Mỗi ảnh âm tính có một tệp TXT rỗng sau khi người rà xác nhận toàn ảnh. Các trạng thái, đường dẫn gốc, nhãn làm việc và mã SHA-256 nằm trong [manifest](manifest.csv).

## Ảnh liên quan và ảnh tạm gác

{holdouts}

DG001 có một ảnh Policenta được giữ ở test. Khi bổ sung FYP, giữ các thành viên liên quan ngoài train và validation. Năm ảnh từ danh sách đã duyệt được tạm gác trước khi khóa. Các ảnh còn chờ rà, ứng viên chưa giải quyết, FYP và PS MART nằm ngoài bản này. Mỗi nhóm đã xử lý đóng góp một ảnh vào bản thử. Số nhóm chụp độc lập của toàn bộ nguồn chưa được xác lập.

Tập test có hai ảnh âm tính. Kết quả báo nhầm trên tập con nhỏ này cần được diễn giải trong phạm vi tập. Các tập được giữ riêng khi chọn checkpoint và ngưỡng. Chưa áp dụng augmentation khi đóng gói.

## Tái lập và kiểm tra

Từ workspace PowerShell, chạy lệnh sau để kiểm tra bản đã khóa và mã SHA-256 của ảnh, nhãn, cấu hình và manifest.

```powershell
& '.\\scripts\\project-python.ps1' -m src.psmart.build_public_v0 --verify
```

Để tái tạo trong một workspace có đích `data/processed/public_v0` trống, dùng cùng bản xuất, nhật ký rà, nhãn làm việc và bản xem trước đã được ghi hash trong [lock.json](lock.json), rồi chạy lệnh dưới đây. Manifest lưu cả các dòng nhãn đã đóng gói để truy lại chính xác nội dung sau khi khóa. Công cụ kiểm tra rồi mới công bố và từ chối ghi đè bản đã có.

```powershell
& '.\\scripts\\project-python.ps1' -m src.psmart.build_public_v0
```

Các khung trong contact sheet được đọc từ TXT **sau khi đóng gói**. [Train](overlays/train.jpg) · [Validation](overlays/val.jpg) · [Test](overlays/test.jpg).
""", encoding="utf-8", newline="\n")


def verify_package(
    stage, expected_path, lock, *, dataset_version="public_v0", decode_test=True, grouped=False, native_sizes=False,
):
    from PIL import Image
    import yaml

    if (lock["dataset_version"], lock["status"]) != (dataset_version, "locked"):
        raise ValueError("Unexpected lock file status")
    for relative, expected in lock["metadata_sha256"].items():
        if sha256(project_path(stage, relative)) != expected:
            raise ValueError(f"Locked file changed: {relative}")
    config = yaml.safe_load((stage / "data.yaml").read_text(encoding="utf-8"))
    expected_config = {"path": expected_path.as_posix(), **{split: f"images/{split}" for split in SPLITS},
                       "names": {0: "empty_space"}, "nc": 1}
    if config != expected_config:
        raise ValueError("Unexpected data.yaml configuration")
    records = read_csv(stage / "manifest.csv")
    if validate_splits(records, grouped=grouped) != lock["splits"]:
        raise ValueError("Manifest split counts differ from the lock")
    expected_images, expected_labels = set(), set()
    for record in records:
        image_path = project_path(stage, record["image_path"])
        label_path = project_path(stage, record["label_path"])
        if image_path.stem != label_path.stem or image_path.stem != record["image_id"]:
            raise ValueError(f"Image/label ID mismatch: {record['image_id']}")
        expected_images.add(image_path)
        expected_labels.add(label_path)
        if decode_test or record["split"] != "test":
            size = (int(record["width"]), int(record["height"])) if native_sizes else (416, 416)
            with Image.open(image_path) as image:
                image.load()
                if (image.size, image.format, image.getexif().get(274, 1)) != (size, "JPEG", 1):
                    raise ValueError(f"Unexpected format, size or orientation: {image_path}")
        rows = json.loads(record["label_rows"])
        if (sha256(image_path), sha256(label_path)) != (record["sha256"], record["label_sha256"]) or (
            label_path.read_bytes() != label_bytes(rows) or len(rows) != int(record["box_count"])
            or record["label_status"] != ("reviewed_positive" if rows else "reviewed_negative")
        ):
            raise ValueError(f"Packaged label or image verification failed: {record['image_id']}")
    if expected_images != set((stage / "images").glob("*/*")) or expected_labels != set((stage / "labels").glob("*/*")):
        raise ValueError("Unexpected or unpaired files in the dataset")
    return len(records)


def freeze(root, output):
    import yaml

    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError(f"Refusing to overwrite {output}")
    preview, selection, source, queue, dg001, records = load_review(root)
    counts = validate_splits(records)
    temp = project_path(root, ".cache/tmp")
    with tempfile.TemporaryDirectory(prefix="build_public_v0_", dir=temp) as staging:
        stage = Path(staging) / "public_v0"
        stage.mkdir()
        for split in SPLITS:
            (stage / "images" / split).mkdir(parents=True)
            (stage / "labels" / split).mkdir(parents=True)
        for record in records:
            shutil.copyfile(root / record["source_image_path"], stage / record["image_path"])
            (stage / record["label_path"]).write_bytes(label_bytes(json.loads(record["label_rows"])))
        with (stage / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        config = {"path": output.as_posix(), **{split: f"images/{split}" for split in SPLITS},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8", newline="\n")
        write_overlays(root, stage, records, selection["groups"], queue)
        lock = {
            "schema_version": 1, "dataset_version": "public_v0", "status": "locked",
            "source_id": source["source_id"], "source_url": source["version_url"],
            "license_declared_in_export": source["observed_export"]["license_declared"],
            "source_zip_sha256": source["download_record"]["zip_sha256"],
            "class_mapping": selection["class_mapping"], "split_policy": "source_split",
            "splits": counts, "preview_images": len(preview["images"]), "retained_images": len(records),
            "reviewed_scene_groups": selection["groups"], "protected_test_group_DG001": dg001,
            "existing_pending_scene_candidates": preview["pending_shelf_matches_excluded"],
            "input_sha256": {**preview["input_sha256"], PREVIEW.as_posix(): sha256(root / PREVIEW),
                             SELECTION.as_posix(): sha256(root / SELECTION)},
        }
        write_card(stage, lock)
        lock["metadata_sha256"] = {file.relative_to(stage).as_posix(): sha256(file) for file in (
            stage / "manifest.csv", stage / "data.yaml", stage / "dataset_card.md", *sorted((stage / "overlays").glob("*.jpg"))
        )}
        write_json(stage / "lock.json", lock)
        verify_package(stage, output, read_json(stage / "lock.json"))
        if any(sha256(root / path) != expected for path, expected in lock["input_sha256"].items()):
            raise ValueError("Review inputs changed while building the dataset")
        if output.exists():
            output.rmdir()
        stage.rename(output)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check the existing immutable package")
    args = parser.parse_args()
    root = configure()
    output = project_path(root, DESTINATION)
    if args.verify:
        lock = read_json(output / "lock.json")
        verify_package(output, output, lock)
    else:
        lock = freeze(root, output)
    print(json.dumps({"dataset": DESTINATION.as_posix(), "status": lock["status"],
                      "splits": lock["splits"], "manifest_sha256": lock["metadata_sha256"]["manifest.csv"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
