"""Package every Policenta image while retaining partial-label and test-group evidence."""

import argparse
from collections import Counter, defaultdict
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from .audit_policenta_void import DESTINATION as VOID_AUDIT, source_regions
from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256, write_json
from .freeze_policenta_void import DESTINATION as VERIFIED, GROUPED, verify as verify_clean
from .gap_review import public_source, write_csv
from .recheck_policenta import SOURCE, held_images
from .review_policenta import inventory, verify_raw


VERSION = "policenta_void_full_v1"
DESTINATION = Path("data/processed") / VERSION
PARTS = ("train", "val", "test", "test_related")


def overlaps(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def label_role(group, evidence, bounds, unsupported):
    if evidence == "prior_quarantined":
        return "ignore"
    if group == "G1":
        return "positive"
    if group in {"G2", "G3"} and not any(overlaps(bounds, box) for box in unsupported):
        return "local_background"
    return "ignore"


def source_inputs():
    return (GROUPED / "phan_nhom_void.csv", GROUPED / "theo_anh.csv", GROUPED / "audit.json",
            VOID_AUDIT / "g1_hien_tai.csv", VERIFIED / "lock.json", VERIFIED / "manifest.csv",
            VERIFIED / "quyet_dinh_anh.csv", Path("data/processed/public_v5/lock.json"),
            Path("data/processed/public_v5/manifest.csv"))


def write_card(stage, by_split):
    lines = ["# Policenta v15 đầy đủ theo khung Void nguồn", "",
             "Bộ đầy đủ giữ 1.045 ảnh và 7.057 khung Void gốc đã phân nhóm. Nhãn một lớp nhận diện vùng trống lấy từ G1.",
             "Các ảnh liên quan tới test dùng làm tập đối chiếu bổ sung cùng cảnh. Split của 991 ảnh chính được giữ nguyên.", "",
             "| Tập | Ảnh | Nhãn toàn ảnh đã chốt | Có nhãn theo vùng | Chưa có vùng giám sát | Đối chiếu bổ sung |",
             "|---|---:|---:|---:|---:|---:|"]
    for part in PARTS:
        counts = by_split[part]
        lines.append(f"| {part} | {counts['images']} | {counts['full']} | {counts['regions_only']} | "
                     f"{counts['none']} | {counts['reference_only']} |")
    lines.extend(["", "## Quy ước dữ liệu", "",
        "Trong `annotations/`, mỗi ảnh có danh sách khung `Void` gốc và vai trò giám sát. "
        "Với `full`, ảnh có hồ sơ nhãn một lớp đã khóa. Với `regions_only`, dùng bằng chứng trong từng vùng "
        "và giữ nền ngoài vùng đó ở trạng thái chưa xác nhận. Với `none`, ảnh nằm trong split nhưng chưa có vùng "
        "giám sát đủ căn cứ. `reference_only` giữ vị trí đã xác định trong nhóm kiểm tra bổ sung.", "",
        "Mỗi vùng có `positive` cho G1, `local_background` cho G2/G3 phù hợp, hoặc `ignore` khi chưa rõ. "
        "Nếu vùng chồng nhau, ưu tiên vùng dương và vùng bỏ qua trước khi dùng vùng làm nền. "
        "Các vùng giữ `raw_row`, `source_line` và đa giác nguồn nếu có. Bằng chứng đề xuất được ghi riêng.", "",
        "Để huấn luyện G1 trên split đầy đủ theo dữ liệu này, trình huấn luyện và bộ chấm cần xử lý nhãn một phần. "
        "Cấu hình một lớp hiện có tiếp tục dùng bản khóa `policenta_void_chot_v1` khi cần nhãn toàn ảnh.", "",
        "[Danh mục toàn bộ ảnh](manifest.csv) · [Phân nhóm Void](phan_nhom_void.csv) · [Tệp khóa](lock.json)", "",
        "Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. "
        "[Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)", ""])
    (stage / "dataset_card.md").write_text("\n".join(lines), encoding="utf-8")


def verify(root, package):
    lock = read_json(package / "lock.json")
    if lock["dataset_version"] != VERSION or lock["status"] != "locked":
        raise ValueError("This is not the complete Policenta package")
    for files, base in ((lock["input_sha256"], root), (lock["metadata_sha256"], package)):
        if any(sha256(project_path(base, rel)) != digest for rel, digest in files.items()):
            raise ValueError("A recorded input or package file changed")
    manifest = read_csv(package / "manifest.csv")
    all_images = {row["image_id"]: row for row in manifest}
    raw = inventory(root)
    _, active, _ = public_source(root)
    active = {row["image_id"]: row for row in active if row["source"] == SOURCE}
    if len(manifest) != len(all_images) or all_images.keys() != raw.keys():
        raise ValueError("The full image inventory is incomplete")
    expected_paths = set()
    seen_images = set()
    seen_voids = 0
    by_split = defaultdict(Counter)
    for split in PARTS:
        records = read_json(package / "annotations" / f"{split}.json")
        for record in records:
            key = record["image_id"]
            row = all_images[key]
            item = raw[key]
            if key in seen_images or split != row["split"] or record["image"] != row["image_path"]:
                raise ValueError("Image appears in an incorrect partition")
            seen_images.add(key)
            expected_split = active[key]["split"] if key in active else "test_related"
            if split != expected_split or (key in active and row["group_id"] != active[key]["group_id"]):
                raise ValueError("Image split or recorded group was changed")
            image = project_path(package, row["image_path"])
            expected_paths.add(image)
            if sha256(image) != item["sha256"] or row["sha256"] != item["sha256"]:
                raise ValueError("Packaged image does not match the source image")
            original = source_regions(root / item["relative_label_path"])
            if len(record["voids"]) != len(original):
                raise ValueError("Void regions were added or removed")
            for region, source in zip(record["voids"], original, strict=True):
                if region["source_line"] != source["line"] or region["raw_row"] != source["raw_row"]:
                    raise ValueError("Source Void geometry was changed")
            seen_voids += len(original)
            by_split[split].update(images=1, **{record["background"]: 1})
    if (seen_images != raw.keys() or seen_voids != lock["source_voids"] or by_split != lock["splits"]
        or expected_paths != set((package / "images").glob("*/*"))):
        raise ValueError("Full dataset image or label accounting failed")
    return lock


def build(root, destination):
    if destination.exists():
        raise FileExistsError(destination)
    input_sha256 = {path.as_posix(): sha256(root / path) for path in source_inputs()}
    _, all_parent, provenance = public_source(root)
    raw = inventory(root)
    verify_raw(root, raw)
    parent = {row["image_id"]: row for row in all_parent if row["source"] == SOURCE}
    held = {row["image_id"]: row for row in held_images(root, raw, parent.keys())}
    if parent.keys() & held.keys() or parent.keys() | held.keys() != raw.keys():
        raise ValueError("The full source partitions differ from the Policenta inventory")
    clean = project_path(root, VERIFIED)
    verify_clean(root, clean, clean)
    complete = {row["image_id"]: row for row in read_csv(clean / "manifest.csv")}
    grouping = read_json(root / GROUPED / "audit.json")
    if grouping["manifest_sha256"] != provenance["manifest_sha256"]:
        raise ValueError("The six-group labels describe a different source split")
    label_rows = read_csv(root / GROUPED / "phan_nhom_void.csv")
    groups = defaultdict(list)
    for row in label_rows:
        groups[row["image_id"]].append(row)
    if groups.keys() - raw.keys():
        raise ValueError("The six-group labels contain an unknown image")
    unmatched = defaultdict(list)
    for row in read_csv(root / VOID_AUDIT / "g1_hien_tai.csv"):
        if not row["source_line"]:
            unmatched[row["image_id"]].append(tuple(float(row[k]) for k in ("left", "top", "right", "bottom")))
    codes = {row["image_id"]: row["code"] for row in read_csv(root / GROUPED / "theo_anh.csv")}
    manifest = []
    annotations = defaultdict(list)
    by_split = defaultdict(Counter)
    with TemporaryDirectory(prefix=f"{VERSION}_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "package"
        (stage / "annotations").mkdir(parents=True)
        for split in PARTS:
            (stage / "images" / split).mkdir(parents=True)
        for key, item in sorted(raw.items(), key=lambda pair: codes[pair[0]]):
            row = parent.get(key)
            split = row["split"] if row else "test_related"
            original = source_regions(root / item["relative_label_path"])
            if len(original) != len(groups[key]):
                raise ValueError(f"Void count differs for {codes[key]}")
            voids = []
            for region, category in zip(original, groups[key], strict=True):
                if region["line"] != int(category["source_line"]) or region["raw_row"] != category["source_void_row"]:
                    raise ValueError(f"Original Void changed for {codes[key]}")
                role = label_role(category["group"], category["evidence"], region["bounds"], unmatched[key])
                voids.append({"source_line": region["line"], "raw_row": region["raw_row"], "bounds": region["bounds"],
                              "polygon": region["polygon"], "group": category["group"], "evidence": category["evidence"],
                              "role": role})
            roles = Counter(region["role"] for region in voids)
            if key in complete:
                background = "full"
            elif split == "test_related":
                background = "reference_only"
            else:
                background = "regions_only" if roles["positive"] or roles["local_background"] else "none"
            loc = f"images/{split}/{key}.jpg"
            shutil.copyfile(root / item["relative_image_path"], stage / loc)
            img = {"code": codes[key], "image_id": key, "split": split, "image_path": loc, "sha256": item["sha256"],
                   "group_id": row["group_id"] if row else "", "source_split": item["source_split"],
                   "source_voids": len(voids), "background": background,
                   "g1_positive_regions": roles["positive"], "g2_g3_background_regions": roles["local_background"],
                   "ignored_regions": roles["ignore"], "hold_reason": held.get(key, {}).get("reason", "")}
            manifest.append(img)
            annotations[split].append({"image_id": key, "image": loc, "width": int(item["width"]),
                                      "height": int(item["height"]), "background": background, "voids": voids})
            by_split[split].update(images=1, **{background: 1})
        write_csv(stage / "manifest.csv", manifest)
        write_csv(stage / "phan_nhom_void.csv", label_rows)
        for split in PARTS:
            write_json(stage / "annotations" / f"{split}.json", annotations[split])
        write_card(stage, by_split)
        files = [stage / name for name in ("manifest.csv", "phan_nhom_void.csv", "dataset_card.md")]
        files.extend((stage / "annotations").glob("*.json"))
        lock = {"dataset_version": VERSION, "status": "locked", "source": SOURCE, "source_voids": len(label_rows),
                "splits": by_split, "input_sha256": input_sha256,
                "metadata_sha256": {p.relative_to(stage).as_posix(): sha256(p) for p in files}}
        write_json(stage / "lock.json", lock)
        verify(root, stage)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    output = project_path(root, DESTINATION)
    lock = verify(root, output) if args.verify else build(root, output)
    print(DESTINATION.as_posix(), dict(lock["splits"]))


if __name__ == "__main__":
    main()
