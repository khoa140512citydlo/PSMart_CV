"""Freeze a one-class Policenta dataset with the original Void geometry."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .audit_policenta_void import DESTINATION as VOID_AUDIT, source_regions
from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256, label_bytes, validate_splits, verify_package, write_json
from .gap_review import _encode_box, public_source, write_csv
from .recheck_policenta import DESTINATION as REVIEW, SOURCE, inspect_pair
from .review_policenta import WORK, inventory, verify_raw


VERSION = "policenta_void_chot_v1"
DESTINATION = Path("data/processed") / VERSION
GROUPED = REVIEW / "phan_nhom_void_toan_bo_v2"
SPLITS = ("train", "val", "test")
SCREENED = {"prior_confirmed", "visual_recheck"}
SOURCE_PROVENANCE = Path("data/provenance/policenta_v15.source.json")
ARCHIVED_NEGATIVES = Path("data/processed/public_v0/manifest.csv")


def review_decisions(root, paths):
    decisions = {}
    for path in paths:
        for code, item in read_json(project_path(root, path)).items():
            if (code in decisions or item["status"] not in {"approve", "hold"}
                or not isinstance(item["reason"], str) or not item["reason"].strip()):
                raise ValueError(f"Invalid or repeated whole-image decision for {code}")
            decisions[code] = item
    return decisions


def selection(assignment, unsupported, historical, negative, manual, split):
    positive = [row for row in assignment if row["group"] == "G1"]
    if split == "held":
        return "giu_nhom_test", "Ảnh đã giữ riêng theo nhóm cảnh của bản trước."
    if unsupported:
        return "g1_cu_chua_doi_chieu", "Có G1 ở bản trước chưa ghép chắc với Void nguồn."
    if any(row["evidence"] == "prior_quarantined" for row in assignment):
        return "vung_tung_cach_ly", "Có vùng từng được giữ riêng trong hồ sơ rà."
    uncertain = [row for row in assignment if row["group"] in {"G4", "G6"} and row["evidence"] != "source_rejected"]
    if uncertain:
        return "vung_chua_ro", "Còn G4 hoặc G6 có khả năng là vị trí bày đang trống."
    if not positive:
        if negative:
            return "am_da_chot", negative
        return "am_chua_xac_nhan", "Chưa có quyết định xác nhận toàn ảnh không có vùng trống mục tiêu."
    if negative:
        return "xung_dot_anh_am", "Hồ sơ âm trước đây khác với các G1 hiện tại."
    if manual:
        return ("duong_da_chot" if manual["status"] == "approve" else "anh_chua_chot"), manual["reason"]
    if any(row["evidence"] not in SCREENED for row in positive):
        return "thieu_duyet_toan_anh", "Có G1 đề xuất chưa được rà lại ở cấp toàn ảnh."
    if historical.get("verdict") == "approved_positive":
        return "duong_da_chot", "Kế thừa ảnh đã duyệt dương và các G1 đã được đối chiếu với Void nguồn."
    if split == "test" and any(row["evidence"] == "visual_recheck" for row in positive):
        return "duong_da_chot", "G1 nguồn đã rà trực quan trên ảnh test và đã lọc vùng chưa rõ theo quy tắc chốt."
    return "thieu_duyet_toan_anh", "Hồ sơ trước chưa chốt ảnh dương toàn ảnh."


def yolo_row(region):
    if region["polygon"]:
        return _encode_box(list(region["bounds"]))
    return region["raw_row"]


def input_files():
    return (GROUPED / "phan_nhom_void.csv", GROUPED / "theo_anh.csv", GROUPED / "audit.json",
            VOID_AUDIT / "g1_hien_tai.csv", WORK / "decisions.json", ARCHIVED_NEGATIVES, SOURCE_PROVENANCE,
            Path("data/processed/public_v5/manifest.csv"), Path("data/processed/public_v5/lock.json"))


def verify(root, package, destination):
    lock = read_json(package / "lock.json")
    verify_package(package, destination, lock, dataset_version=VERSION, grouped=True, native_sizes=True)
    if any(sha256(project_path(root, rel)) != digest for rel, digest in lock["input_sha256"].items()):
        raise ValueError("A decision input changed after the dataset was locked")
    raw = inventory(root)
    chosen = defaultdict(list)
    for row in read_csv(package / "nhan_theo_void.csv"):
        if row["exported"] == "1":
            if row["group"] != "G1":
                raise ValueError("A non-G1 label entered the training data")
            chosen[row["image_id"]].append((int(row["source_line"]), row["yolo_row"]))
    for row in read_csv(package / "manifest.csv"):
        item = raw[row["image_id"]]
        label = project_path(root, item["relative_label_path"])
        if sha256(label) != item["label_sha256"] or sha256(root / item["relative_image_path"]) != row["sha256"]:
            raise ValueError("A Policenta source file differs from the locked reference")
        originals = {r["line"]: r for r in source_regions(label)}
        trace = chosen.pop(row["image_id"], [])
        if len({number for number, _ in trace}) != len(trace):
            raise ValueError("A source Void was exported more than once")
        if [yolo_row(originals[number]) for number, _ in trace] != [label for _, label in trace] or (
            [label for _, label in trace] != json.loads(row["label_rows"])
        ):
            raise ValueError("An exported box differs from the corresponding original Void")
        if not trace and row["decision"] != "am_da_chot":
            raise ValueError("A label-empty image lacks an explicit negative decision")
    if chosen:
        raise ValueError("The region ledger contains labels without a packaged image")
    return lock


def write_card(stage, counts, reasons, polygons, manual):
    lines = ["# Policenta v15 đã chốt nhãn theo Void nguồn", "",
             "Tập con chỉ dùng Policenta v15. Tập train, validation và test kế thừa nhóm cảnh và split của public_v5. "
             "Bảng quyết định bao phủ đủ 1.045 ảnh và 7.057 dòng Void nguồn.", "",
             "| Tập | Ảnh | Có G1 | Âm đã xác nhận | Khung G1 |", "|---|---:|---:|---:|---:|"]
    for split, count in counts.items():
        lines.append(f"| {split} | {count['images']} | {count['positive']} | {count['negative']} | {count['boxes']} |")
    lines.extend(["", f"Đã rà lại {len(manual)} ảnh có G1 đề xuất để chốt ở cấp toàn ảnh. "
                  f"Có {sum(v['status'] == 'approve' for v in manual.values())} ảnh được duyệt trong lượt đó.", "",
                  "Chỉ xuất G1 thành lớp `0: empty_space`. Khung chữ nhật giữ đúng dòng Void nguồn. "
                  f"Có {polygons} vùng đa giác được xuất bằng khung bao của chính đa giác nguồn. "
                  "G5 nằm ngoài mục tiêu phát hiện ô trống nhìn rõ ở mặt bày. Ảnh còn G4, G6 chưa được loại, "
                  "hoặc G1 cũ chưa ghép chắc với nguồn được giữ riêng. Ảnh âm có hồ sơ người dùng xác nhận cả ảnh.",
                  "", "## Quyết định theo ảnh", "", "| Quyết định | Số ảnh |", "|---|---:|"])
    lines.extend(f"| `{reason}` | {count} |" for reason, count in sorted(reasons.items()))
    lines.extend(["", "Đây là tập con đã qua lọc, nên điểm đo áp dụng cho tập con này. "
                  "Tập test có ít ảnh âm, cần lưu ý khi diễn giải tỷ lệ báo nhầm trên kệ đầy.", "",
                  "Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. "
                  "[Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)", "",
                  "[Manifest](manifest.csv) · [Quyết định từng ảnh](quyet_dinh_anh.csv) · "
                  "[Nhãn theo Void](nhan_theo_void.csv) · [Cấu hình YOLO](data.yaml) · [Tệp khóa](lock.json)", ""])
    (stage / "dataset_card.md").write_text("\n".join(lines), encoding="utf-8")


def freeze(root, destination, paths):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    hashes = {p.as_posix(): sha256(root / p) for p in input_files()}
    base, source_manifest, provenance = public_source(root)
    raw = inventory(root)
    verify_raw(root, raw)
    active = {row["image_id"]: row for row in source_manifest if row["source"] == SOURCE}
    summary = read_json(root / GROUPED / "audit.json")
    if summary["manifest_sha256"] != provenance["manifest_sha256"]:
        raise ValueError("The grouped Void report does not belong to the current locked dataset")
    classified = defaultdict(list)
    for row in read_csv(root / GROUPED / "phan_nhom_void.csv"):
        classified[row["image_id"]].append(row)
    images = read_csv(root / GROUPED / "theo_anh.csv")
    if len(images) != len(raw) or {row["image_id"] for row in images} != raw.keys():
        raise ValueError("The grouped image inventory is incomplete")
    manual = review_decisions(root, paths)
    historical = read_json(root / WORK / "decisions.json")
    negatives = {key: record["reason"] for key, record in historical.items()
                 if record["verdict"] == "approved_negative" and record["reviewer"] == "user"}
    negatives.update({row["image_id"]: row["review_reason"] for row in read_csv(root / ARCHIVED_NEGATIVES)
                      if row["decision"] == "confirm_negative" and row["reviewer"] == "user"})
    unsupported = {row["image_id"] for row in read_csv(root / VOID_AUDIT / "g1_hien_tai.csv") if not row["source_line"]}
    reasons, ledger, region_ledger, records = Counter(), [], [], []
    polygons = 0
    manual_used = set()

    with TemporaryDirectory(prefix=f"{VERSION}_", dir=destination.parent) as temporary:
        stage = Path(temporary) / VERSION
        for split in SPLITS:
            (stage / "images" / split).mkdir(parents=True)
            (stage / "labels" / split).mkdir(parents=True)
        for image in images:
            key, split, code = (image[field] for field in ("image_id", "split", "code"))
            source = raw[key]
            row = active.get(key)
            if (row is None) != (split == "held") or (row and row["split"] != split):
                raise ValueError(f"Source split changed for {code}")
            original = source_regions(root / source["relative_label_path"])
            assigned = classified[key]
            if (len(assigned) != len(original) or any(int(a["source_line"]) != b["line"]
                or a["source_void_row"] != b["raw_row"] for a, b in zip(assigned, original, strict=True))):
                raise ValueError(f"Source Void inventory differs for {code}")
            status, reason = selection(assigned, key in unsupported, historical.get(key, {}), negatives.get(key),
                                       manual.get(code), split)
            if code in manual and status in {"duong_da_chot", "anh_chua_chot"}:
                manual_used.add(code)
            reasons[status] += 1
            approved = status in {"duong_da_chot", "am_da_chot"}
            yolo = []
            for annotation, original_region in zip(assigned, original, strict=True):
                exported = approved and annotation["group"] == "G1"
                text = yolo_row(original_region) if exported else ""
                if exported:
                    yolo.append(text)
                    polygons += bool(original_region["polygon"])
                region_ledger.append({**annotation, "image_decision": status, "exported": int(exported), "yolo_row": text})
            ledger.append({"code": code, "image_id": key, "split": split, "decision": status,
                           "reason": reason, "source_void": len(original), "exported_boxes": len(yolo)})
            if not approved:
                continue
            source_image, _ = inspect_pair(base, row, source)
            image_path = f"images/{split}/{key}.jpg"
            label_path = f"labels/{split}/{key}.txt"
            shutil.copyfile(source_image, stage / image_path)
            label = stage / label_path
            label.write_bytes(label_bytes(yolo))
            records.append({**row, "image_path": image_path, "label_path": label_path, "label_sha256": sha256(label),
                            "label_rows": json.dumps(yolo), "box_count": len(yolo), "decision": status,
                            "label_status": "reviewed_positive" if yolo else "reviewed_negative",
                            "reviewer": "codex" if yolo else "user", "review_reason": reason,
                            "label_origin": VERSION, "review_evidence_path": "quyet_dinh_anh.csv"})
        if manual_used != manual.keys():
            raise ValueError(f"Whole-image reviews were not applied: {sorted(manual.keys() - manual_used)}")
        counts = validate_splits(records, grouped=True)
        write_csv(stage / "manifest.csv", records)
        write_csv(stage / "quyet_dinh_anh.csv", ledger)
        write_csv(stage / "nhan_theo_void.csv", region_ledger)
        write_json(stage / "ra_toan_anh.json", manual)
        config = {"path": destination.as_posix(), **{split: f"images/{split}" for split in SPLITS},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        write_card(stage, counts, reasons, polygons, manual)
        lock = {"dataset_version": VERSION, "status": "locked", "source": SOURCE, "splits": counts,
                "input_sha256": hashes, "decisions": reasons, "polygon_boxes": polygons,
                "metadata_sha256": {file.name: sha256(file) for file in stage.iterdir() if file.is_file()}}
        write_json(stage / "lock.json", lock)
        verify(root, stage, destination)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="append", default=[], help="Project-relative whole-image decisions JSON")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    lock = verify(root, destination, destination) if args.verify else freeze(root, destination, args.review)
    print(json.dumps({"dataset": VERSION, "splits": lock["splits"], "decisions": lock["decisions"],
                      "polygon_boxes": lock["polygon_boxes"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
