"""Freeze the complete active Policenta split under the user's source-Void signoff."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .audit_policenta_void import source_regions
from .bootstrap import configure, project_path
from .build_policenta_void_full import DESTINATION as FULL, verify as verify_full
from .build_public_v0 import label_bytes, read_csv, read_json, sha256, validate_splits, verify_package, write_json
from .freeze_policenta_void import ARCHIVED_NEGATIVES, GROUPED, yolo_row
from .gap_review import public_source, write_csv
from .recheck_policenta import SOURCE
from .review_policenta import WORK, inventory


VERSION = "policenta_void_approved_v1"
DESTINATION = Path("data/processed") / VERSION
SPLITS = ("train", "val", "test")
SIGNOFF = {
    "statement": "ủa bạn gắn nhãn oke mà chốt hết các ảnh đấy đi",
    "date": "2026-12-12",
    "scope": "approve_existing_groups_for_active_policenta",
    "target_group": "G1",
    "coordinate_policy": "original_source_void",
    "zero_G1_scope": "existing_source_void_only",
}


def input_files():
    return (FULL / "lock.json", FULL / "manifest.csv", GROUPED / "phan_nhom_void.csv", GROUPED / "audit.json",
            Path("data/processed/public_v5/manifest.csv"), Path("data/processed/public_v5/lock.json"),
            ARCHIVED_NEGATIVES, WORK / "decisions.json")


def confirmed_negatives(root):
    previous = read_json(root / WORK / "decisions.json")
    result = {key for key, value in previous.items()
              if value["verdict"] == "approved_negative" and value["reviewer"] == "user"}
    result.update(row["image_id"] for row in read_csv(root / ARCHIVED_NEGATIVES)
                  if row["decision"] == "confirm_negative" and row["reviewer"] == "user")
    return result


def scoped_rows(root):
    _, reference, provenance = public_source(root)
    parent = {row["image_id"]: row for row in reference if row["source"] == SOURCE}
    return parent, provenance


def write_card(stage, counts, prior_negatives, polygons):
    lines = ["# Policenta v15 · Toàn bộ split đã chốt theo Void nguồn", "",
             "Phiên bản dùng toàn bộ 991 ảnh thuộc train, validation và test theo split đã khóa của Policenta. "
             "Nhóm 54 ảnh liên quan tới cảnh test nằm trong tập đối chiếu bổ sung của `policenta_void_full_v1`.", "",
             "| Tập | Ảnh | Ảnh có G1 | Ảnh 0 G1 theo nguồn | Khung G1 | Ảnh âm xác nhận toàn ảnh từ trước |",
             "|---|---:|---:|---:|---:|---:|"]
    for split, count in counts.items():
        lines.append(f"| {split} | {count['images']} | {count['positive']} | {count['negative']} | "
                     f"{count['boxes']} | {prior_negatives[split]} |")
    lines.extend(["", "## Phạm vi nhãn", "",
        "Người dùng chốt theo lô các nhóm đã gắn lên khung Void gốc. Chỉ G1 được xuất thành lớp YOLO `0: empty_space`. "
        "G2–G6 giữ nguyên trong sổ phân nhóm. Mỗi khung chữ nhật xuất giữ nguyên dòng tọa độ nguồn. "
        f"{polygons} đa giác G1 dùng khung bao của chính đa giác nguồn cho detector bbox.", "",
        "Tệp rỗng ghi rằng ảnh có 0 G1 trong những khung Void nguồn đã chốt. Số này gồm cả ảnh chưa có xác nhận "
        "âm toàn ảnh trong các lượt cũ. Vùng trống ngoài khung nguồn vẫn nằm ngoài phạm vi nhãn của thử nghiệm này. "
        "Khi huấn luyện một lớp, bộ chạy xem các vùng ngoài G1 là nền. Khi báo cáo cần diễn giải chỉ số theo phạm vi đó.", "",
        "[Cấu hình YOLO](data.yaml) · [Manifest theo ảnh](manifest.csv) · [Phân nhóm từng Void](nhan_theo_void.csv) · "
        "[Phạm vi chốt theo lô](signoff.json)", "",
        "Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. "
        "[Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)", ""])
    (stage / "dataset_card.md").write_text("\n".join(lines), encoding="utf-8")


def verify(root, package, destination):
    lock = read_json(package / "lock.json")
    verify_package(package, destination, lock, dataset_version=VERSION, grouped=True, native_sizes=True)
    if read_json(package / "signoff.json") != SIGNOFF:
        raise ValueError("The batch signoff differs from the recorded user instruction")
    if any(sha256(project_path(root, relative)) != digest for relative, digest in lock["input_sha256"].items()):
        raise ValueError("A grouping or source-split input changed after signoff")
    base, _ = scoped_rows(root)
    original_inventory = inventory(root)
    ledger = defaultdict(list)
    for row in read_csv(package / "nhan_theo_void.csv"):
        ledger[row["image_id"]].append(row)
    records = read_csv(package / "manifest.csv")
    if {row["image_id"] for row in records} != set(base) or len(records) != len(base):
        raise ValueError("An active Policenta image was missing or duplicated")
    source_count = 0
    for row in records:
        key = row["image_id"]
        prior = base[key]
        if any(row[field] != prior[field] for field in ("split", "source_split", "group_id", "sha256")):
            raise ValueError(f"Split, group or image changed for {key}")
        item = original_inventory[key]
        label_path = project_path(root, item["relative_label_path"])
        if sha256(label_path) != item["label_sha256"]:
            raise ValueError(f"Source Void label file changed for {key}")
        original = source_regions(label_path)
        groups = ledger[key]
        if len(original) != len(groups):
            raise ValueError(f"Source Void rows missing or duplicated for {key}")
        labels = []
        for region, group in zip(original, groups, strict=True):
            expected = yolo_row(region) if group["group"] == "G1" else ""
            if (str(region["line"]) != group["source_line"] or region["raw_row"] != group["source_void_row"]
                or group["yolo_row"] != expected):
                raise ValueError(f"An exported label lacks its exact source Void for {key}")
            if expected:
                labels.append(expected)
        if labels != json.loads(row["label_rows"]):
            raise ValueError(f"The G1 export differs from the region ledger for {key}")
        if not labels and row["decision"] != "user_batch_zero_g1_source":
            raise ValueError("Empty labels must retain their source-only confirmation scope")
        source_count += len(original)
    if ledger.keys() - base.keys() or source_count != lock["source_voids"]:
        raise ValueError("The source Void ledger contains out-of-split records")
    return lock


def freeze(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    hashes = {p.as_posix(): sha256(root / p) for p in input_files()}
    parent, provenance = scoped_rows(root)
    full = project_path(root, FULL)
    verify_full(root, full)
    catalog = read_json(root / GROUPED / "audit.json")
    if catalog["manifest_sha256"] != provenance["manifest_sha256"]:
        raise ValueError("The grouped Void catalog uses a different source split")
    raw = inventory(root)
    source_images = {row["image_id"]: row for row in read_csv(full / "manifest.csv")}
    assignments = defaultdict(list)
    for row in read_csv(root / GROUPED / "phan_nhom_void.csv"):
        assignments[row["image_id"]].append(row)
    negatives = confirmed_negatives(root)
    prior_neg = defaultdict(int)
    polygons = 0
    records, ledger = [], []

    with TemporaryDirectory(prefix="poli_approved_", dir=destination.parent) as directory:
        stage = Path(directory) / VERSION
        for split in SPLITS:
            (stage / "images" / split).mkdir(parents=True)
            (stage / "labels" / split).mkdir(parents=True)
        for key, row in parent.items():
            split = row["split"]
            item = raw[key]
            original = source_regions(root / item["relative_label_path"])
            assigned = assignments[key]
            if len(original) != len(assigned):
                raise ValueError(f"Grouping does not cover each original Void for {key}")
            labels = []
            for region, group in zip(original, assigned, strict=True):
                if (str(region["line"]) != group["source_line"] or region["raw_row"] != group["source_void_row"]
                    or group["group"] not in {"G1", "G2", "G3", "G4", "G5", "G6"}):
                    raise ValueError(f"Group is missing or not tied to a source Void for {key}")
                encoded = yolo_row(region) if group["group"] == "G1" else ""
                if encoded:
                    labels.append(encoded)
                    polygons += bool(region["polygon"])
                ledger.append({**group, "yolo_row": encoded})
            paths = (f"images/{split}/{key}.jpg", f"labels/{split}/{key}.txt")
            shutil.copyfile(project_path(full, source_images[key]["image_path"]), stage / paths[0])
            label = stage / paths[1]
            label.write_bytes(label_bytes(labels))
            prior_neg[split] += int(not labels and key in negatives)
            records.append({**row, "image_path": paths[0], "label_path": paths[1], "box_count": len(labels),
                            "label_rows": json.dumps(labels), "label_sha256": sha256(label), "reviewer": "user_batch",
                            "decision": "user_batch_g1_source" if labels else "user_batch_zero_g1_source",
                            "label_status": "reviewed_positive" if labels else "reviewed_negative",
                            "label_origin": VERSION, "review_evidence_path": "signoff.json",
                            "review_reason": "Chốt theo nhóm đã gắn trên Void nguồn.",
                            "whole_image_negative_previously_confirmed": bool(not labels and key in negatives)})
        counts = validate_splits(records, grouped=True)
        write_csv(stage / "manifest.csv", records)
        write_csv(stage / "nhan_theo_void.csv", ledger)
        write_json(stage / "signoff.json", SIGNOFF)
        config = {"path": destination.as_posix(), **{split: f"images/{split}" for split in SPLITS},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        write_card(stage, counts, prior_neg, polygons)
        lock = {"dataset_version": VERSION, "status": "locked", "source": SOURCE, "splits": counts,
                "source_voids": len(ledger), "input_sha256": hashes, "source_polygons_as_boxes": polygons,
                "metadata_sha256": {file.name: sha256(file) for file in stage.iterdir() if file.is_file()}}
        write_json(stage / "lock.json", lock)
        verify(root, stage, destination)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    lock = verify(root, destination, destination) if args.verify else freeze(root, destination)
    print(json.dumps({"dataset": VERSION, "splits": lock["splits"], "source_voids": lock["source_voids"],
                      "source_polygons_as_boxes": lock["source_polygons_as_boxes"]}))


if __name__ == "__main__":
    main()
