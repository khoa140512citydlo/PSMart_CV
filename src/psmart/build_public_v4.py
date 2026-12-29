"""Freeze the combined Policenta, FYP and Retail detector dataset."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_approved import write_csv
from .build_public_v0 import checked_file, label_bytes, read_csv, read_json, sha256, split_counts, write_json
from .build_public_v2 import DESTINATION as BASE
from .build_public_v2 import catalog_row, config, copy_asset, validate_catalog, verify
from .build_public_v3 import DESTINATION as SIGNOFF
from .build_public_v3 import SELECTION_LOG, core_retail_row, verify_v3
from .review_retail import source_regions, yolo_draft


DESTINATION = Path("data/processed/public_v4")
AUDIT = Path("outputs/audits/retail_shelf_v2_recheck_20261211")
SOURCE = "retail_shelf_v2"
SPLITS = ("train", "val", "test")
DISPLAY_NAMES = {"policenta_v15": "Policenta v15", "fyp_v4": "FYP v4", SOURCE: "Retail v2"}


def binary_label(source_label, items, size):
    source, _ = source_regions(source_label, *size)
    by_line = {str(region["source_line"]): region for region in source}
    referenced = [item["source_line"] for item in items if item["source_line"]]
    if len(referenced) != len(by_line) or set(referenced) != by_line.keys():
        raise ValueError(f"Region ledger disagrees with the source empty annotations: {source_label}")

    labels = {}
    for item in items:
        group, status, method = item["group"], item["status"], item["method"]
        if status == "visual" and group == "1":
            bounds = json.loads(item["bounds_xyxy_px"])
            origin = "visual_group_1"
            polygon = json.loads(item["polygon_xy_px"])
        elif status == "proposed" and method == "source_proposal" and group in {"1", "6"}:
            original = by_line[item["source_line"]]
            bounds, polygon = original["bounds_xyxy_px"], original["polygon_xy_px"]
            origin = "batch_source_group_1" if group == "1" else "batch_source_empty"
        else:
            continue
        a, b, c, d = bounds
        if not (0 <= a < c <= size[0] and 0 <= b < d <= size[1]):
            raise ValueError(f"Accepted label outside source image: {item['review_id']} {item['region_id']}")
        line = yolo_draft([{"group": 1, "proposal": False, "bounds_xyxy_px": bounds}], size).decode("ascii").strip()
        labels.setdefault(line, {"region": item["region_id"], "origin": origin, "polygon": bool(polygon)})
    return labels


def copy_retail(root, parent, stage, approved):
    from PIL import Image

    review = project_path(parent, "retail_review")
    audited = {
        row["image_id"]: row for row in read_csv(checked_file(root, SELECTION_LOG, "outputs/audits"))
        if row["selection"] == "selected_for_label_review"
    }
    source_rows = read_csv(review / "manifest.csv")
    if {row["image_id"] for row in source_rows} != audited.keys() or len(source_rows) != len(audited):
        raise ValueError("Retail membership changed after filtering duplicates")
    regions = defaultdict(list)
    for row in read_csv(review / "regions.csv"):
        regions[row["review_id"]].append(row)

    rows, decisions, box_ledger = [], [], []
    for row in source_rows:
        key, split, review_id = row["image_id"], row["source_split"], row["review_id"]
        audit = audited[key]
        if (row["group_id"], split, row["original_image_path"]) != (
            audit["group_id"], audit["source_split"], audit["source_image_path"],
        ) or split not in SPLITS or any(region["image_id"] != key for region in regions[review_id]):
            raise ValueError(f"Retail source, group or split changed: {review_id}")
        image = checked_file(review, row["image_path"], review / "images")
        original_label = checked_file(review, row["source_label_path"], review / "source_labels")
        with Image.open(image) as opened:
            size = opened.size
        labels = binary_label(original_label, regions[review_id], size)
        labeled_before = int(row["source_empty_boxes"]) + int(row["source_empty_polygons"])
        state = "included" if labels else "no_usable_empty_label" if labeled_before else "object_labels_only"
        decisions.append({
            "review_id": review_id, "image_id": key, "source_split": split, "group_id": row["group_id"],
            "dataset_split": split if labels else "", "decision": state, "box_count": len(labels),
            "visual_boxes": sum(item["origin"] == "visual_group_1" for item in labels.values()),
            "source_boxes": sum(item["origin"] != "visual_group_1" for item in labels.values()),
            "source_image_path": row["original_image_path"], "source_label_path": row["original_label_path"],
        })
        if not labels:
            continue

        image_path, label_path = f"images/{split}/{key}.jpg", f"labels/{split}/{key}.txt"
        copy_asset(stage, image, image_path, row["sha256"])
        label = project_path(stage, label_path)
        label.parent.mkdir(parents=True, exist_ok=True)
        lines = list(labels)
        label.write_bytes(label_bytes(lines))
        existing = approved.get(key)
        if existing and (row["sha256"], sha256(label), split) != (
            existing["sha256"], existing["label_sha256"], existing["split"],
        ):
            raise ValueError(f"Previously approved Retail labels or split changed: {review_id}")

        overlay = (BASE / "retail_review" / row["overlay_path"]).as_posix()
        row_core = core_retail_row(row, lines, label, label_path, image_path, overlay, size)
        rows.append({
            **row_core, "parent_dataset": BASE.as_posix(),
            "label_origin": "retail_visual_and_source" if decisions[-1]["visual_boxes"] else "retail_source_batch_approved",
            "review_reason": "User-approved merge of the three public sources",
            "review_id": review_id, "duplicate_of": "",
        })
        for yolo, item in labels.items():
            box_ledger.append({"image_id": key, "review_id": review_id, "split": split, **item, "label_row": yolo})
    if approved.keys() - {row["image_id"] for row in rows}:
        raise ValueError("A previously approved Retail image was lost")
    return rows, decisions, box_ledger


def verify_overlap(root, core):
    paths = {row["source_image_path"] for row in core}
    audit = project_path(root, AUDIT)
    whole = read_csv(audit / "whole_frame_pairs.csv")
    cleared = {
        frozenset((row["retail_path"], row["other_path"]))
        for row in whole if row["status"] == "different_scene"
    }
    for row in whole + read_csv(audit / "scene_candidates.csv"):
        pair = frozenset((row["retail_path"], row["other_path"]))
        if pair <= paths and pair not in cleared:
            raise ValueError(f"An audited Retail overlap was selected: {row['retail_path']}")


def by_source(rows):
    return {
        key: {split: sum(row["split"] == split and row["source"] == key for row in rows) for split in SPLITS}
        for key in DISPLAY_NAMES
    }


def write_card(path, summary):
    counts = summary["splits"]
    retail = summary["retail"]
    lines = [
        "# Bộ dữ liệu chung Policenta, FYP và Retail v2", "",
        "| Nguồn | Train | Validation | Test |", "|---|---:|---:|---:|",
    ]
    for source, title in DISPLAY_NAMES.items():
        values = summary["by_source"][source]
        lines.append(f"| {title} | {values['train']} | {values['val']} | {values['test']} |")
    lines.extend([
        f"| **Tổng** | **{counts['train']['images']}** | **{counts['val']['images']}** | **{counts['test']['images']}** |",
        "",
        "Ảnh và nhãn YOLO chia thành train, val và test theo thư mục tương ứng. "
        "Cả ba nguồn dùng lớp 0 empty_space.",
        "",
        "Policenta và FYP dùng các tập đã khóa. Các ảnh Retail đủ nhãn giữ split nguồn. "
        f"Tập test gồm {summary['test_inherited']} cặp ảnh–nhãn đã khóa và "
        f"{summary['by_source'][SOURCE]['test']} ảnh Retail test nguồn. "
        f"Test có {summary['test_unique_sha256']} ảnh phân biệt theo SHA-256.",
        "",
        f"Retail có {retail['included']} ảnh và {retail['boxes']} khung. "
        "Các vùng đã xem giữ kết quả rà. Các vùng chưa xem dùng nhãn empty của nguồn theo quyết định chốt theo lô. "
        "Chuyển đa giác đủ điều kiện thành khung bao chữ nhật. Sổ khung ghi nguồn của từng nhãn.",
        "",
        f"{retail.get('object_labels_only', 0)} ảnh chỉ có nhãn sản phẩm và "
        f"{retail.get('no_usable_empty_label', 0)} ảnh còn lại thiếu nhãn vùng trống phù hợp. "
        "Các ảnh này lưu trong bản tổng public_v3 để truy vết.",
        "",
        "[Cấu hình dữ liệu](data.yaml) · [Manifest](manifest.csv) · "
        "[Quyết định ảnh Retail](retail_decisions.csv) · [Nguồn từng khung Retail](retail_boxes.csv) · "
        "[Tệp khóa](lock.json)",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def verify_v4(package, destination):
    summary = verify(package, destination)
    core = read_csv(package / "manifest.csv")
    decisions = read_csv(package / "retail_decisions.csv")
    included = {row["image_id"]: row["dataset_split"] for row in decisions if row["decision"] == "included"}
    retail = [row for row in core if row["source"] == SOURCE]
    if (
        len({row["image_id"] for row in decisions}) != len(decisions)
        or {row["image_id"]: row["split"] for row in retail} != included
        or by_source(core) != summary["by_source"]
        or any(row["source_split"] != row["split"] for row in retail)
    ):
        raise ValueError("Combined Retail membership, provenance or split changed")
    for row in retail:
        lines = json.loads(row["label_rows"])
        label = checked_file(package, row["label_path"], package / "labels")
        if not lines or len(lines) != int(row["box_count"]) or label.read_bytes() != label_bytes(lines):
            raise ValueError(f"Missing or malformed Retail label: {row['image_id']}")
    return summary


def build(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    parent, signoff = project_path(root, BASE), project_path(root, SIGNOFF)
    verify(parent, parent)
    verify_v3(signoff, signoff)
    approved = {row["image_id"]: row for row in read_csv(signoff / "manifest.csv") if row["source"] == SOURCE}
    approval = read_json(signoff / "provenance" / "retail_v2.signoff.json")
    if (
        approval["approved_scope_manifest_sha256"] != sha256(parent / "retail_review" / "manifest.csv")
        or approval["approved_scope_regions_sha256"] != sha256(parent / "retail_review" / "regions.csv")
    ):
        raise ValueError("Retail batch approval references different inputs")
    inputs = [BASE / "lock.json", SIGNOFF / "lock.json", SELECTION_LOG, AUDIT / "whole_frame_pairs.csv",
              AUDIT / "scene_candidates.csv"]
    input_sha256 = {path.as_posix(): sha256(checked_file(root, path, root)) for path in inputs}

    with TemporaryDirectory(prefix="public-v4-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = project_path(root, Path(temporary) / DESTINATION.name)
        stage.mkdir()
        core = read_csv(parent / "manifest.csv")
        for row in core:
            for kind, hash_key in (("image", "sha256"), ("label", "label_sha256")):
                path = row[f"{kind}_path"]
                copy_asset(stage, checked_file(parent, path, parent), path, row[hash_key])
        inherited_test = sum(row["split"] == "test" for row in core)
        retail, decisions, boxes = copy_retail(root, parent, stage, approved)
        core.extend(retail)
        verify_overlap(root, core)
        catalog = [catalog_row(
            row, row["split"], BASE.as_posix(), label_status=row["label_status"],
            image_path=row["image_path"], label_path=row["label_path"],
        ) for row in core]
        counts = validate_catalog(stage, core, catalog)
        write_csv(stage / "manifest.csv", core, list(dict.fromkeys(key for row in core for key in row)))
        write_csv(stage / "collection.csv", catalog, list(catalog[0]))
        write_csv(stage / "retail_decisions.csv", decisions, list(decisions[0]))
        write_csv(stage / "retail_boxes.csv", boxes, list(boxes[0]))
        copy_asset(stage, signoff / "provenance" / "retail_v2.signoff.json", "provenance/retail_v2.signoff.json")
        write_json(stage / "provenance" / "merge_decision.json", {
            "request": "đưa cả 3 bộ vào thành 1 bộ hoàn chỉnh luôn, chia rõ train valid test ra",
            "sources": list(DISPLAY_NAMES),
            "retail_label_policy": "Prefer visual decisions, then retain the bulk-approved source empty annotations for proposed groups 1 and 6.",
            "retail_split_policy": "Use the eligible images in their original source splits after the duplicate audit.",
            "test_policy": "Preserve the prior labeled test pairs and append eligible Retail source test images.",
        })
        for path in (parent / "provenance").iterdir():
            if path.name.endswith(".source.json"):
                copy_asset(stage, path, Path("provenance") / path.name)
        (stage / "data.yaml").write_text(yaml.safe_dump(config(destination), sort_keys=False), encoding="utf-8")
        summary = {
            "image_files": len(core), "collections": counts, "splits": split_counts(core), "by_source": by_source(core),
            "test_inherited": inherited_test, "test_unique_sha256": len({row["sha256"] for row in core if row["split"] == "test"}),
            "retail": {
                **Counter(row["decision"] for row in decisions),
                "boxes": len(boxes), "polygons_to_boxes": sum(item["polygon"] for item in boxes),
                "box_origins": dict(Counter(item["origin"] for item in boxes)),
            },
        }
        write_card(stage / "dataset_card.md", summary)
        write_json(stage / "lock.json", {
            "schema_version": 1, "dataset_version": DESTINATION.name, "status": "locked", "summary": summary,
            "input_sha256": input_sha256,
            "files_sha256": {path.relative_to(stage).as_posix(): sha256(path)
                             for path in sorted(stage.rglob("*")) if path.is_file()},
        })
        verify_v4(stage, destination)
        if any(sha256(checked_file(root, path, root)) != digest for path, digest in input_sha256.items()):
            raise ValueError("A merge input changed during packaging")
        stage.rename(destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    summary = verify_v4(destination, destination) if args.verify else build(root, destination)
    print(destination)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
