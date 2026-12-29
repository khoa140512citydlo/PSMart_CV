"""Freeze the numbered Retail decision batch and add eligible images to public development."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_approved import write_csv
from .build_public_v0 import checked_file, label_bytes, read_csv, sha256, split_counts, write_json
from .build_public_v2 import DESTINATION as PARENT
from .build_public_v2 import catalog_row, config, copy_asset, validate_catalog, verify
from .numbered_review_images import draw_numbered_photo
from .review_retail import GROUPS, yolo_draft


DESTINATION = Path("data/processed/public_v3")
RETAIL = Path("retail")
HELD = "retail_held"
APPROVED_ON = "2026-12-11"
SELECTION_LOG = Path("outputs/audits/retail_shelf_v2_recheck_20261211/dedup_selection/selection_log.csv")
ALLOWED = {"train", "val"}


def copy_parent(parent, stage):
    core = read_csv(parent / "manifest.csv")
    catalog = [row for row in read_csv(parent / "collection.csv") if row["source"] != "retail_shelf_v2"]
    for row in catalog:
        for key in ("image_path", "label_path"):
            relative = row[key]
            copy_asset(stage, checked_file(parent, relative, parent), relative)
    for path in sorted((parent / "provenance").iterdir()):
        if path.is_file():
            copy_asset(stage, path, Path("provenance") / path.name)
    return core, catalog


def decide_regions(items):
    regions, ledger, approved = [], [], []
    for item in items:
        group = item["group"]
        if group not in {"1", "2", "3", "4", "5", "6", "X"}:
            raise ValueError(f"Unknown Retail group: {group}")
        visible_review = item["status"] == "visual"
        layout_only = item["method"] == "layout_proposal"
        if item["status"] not in {"proposed", "visual"} or (
            not visible_review and not layout_only and not item["source_line"]
        ):
            raise ValueError(f"Invalid source of numbered region: {item}")
        region = {
            "id": item["region_id"], "group": None if group == "X" else int(group),
            "bounds_xyxy_px": json.loads(item["bounds_xyxy_px"]),
            "polygon_xy_px": json.loads(item["polygon_xy_px"]),
            "proposal": False,
        }
        ledger.append({
            **item,
            "decision_origin": "visual_review" if visible_review else "layout_candidate_only" if layout_only else "user_batch_signoff",
            "group1_supported": group == "1" and not layout_only,
        })
        if layout_only:
            continue
        regions.append(region)
        if group == "1":
            approved.append(region)
    return regions, ledger, approved


def disposition(source_split, regions, boxes):
    if source_split == "test":
        return "held_source_test"
    if source_split not in ALLOWED:
        raise ValueError(f"Unexpected Retail source split: {source_split}")
    if any(region["group"] in {4, 5, 6} for region in regions):
        return "held_uncertain_regions"
    return "approved_positive" if boxes else "held_no_group1_label"


def core_retail_row(row, lines, label, relative_label, image_path, overlay_path, size):
    return {
        "image_id": row["image_id"], "source": row["source"], "source_version": "2",
        "original_filename": row["original_filename"], "sha256": row["sha256"], "group_id": row["group_id"],
        "source_split": row["source_split"], "split": row["source_split"], "label_status": "reviewed_positive",
        "width": size[0], "height": size[1], "box_count": len(lines), "image_path": image_path, "label_path": relative_label,
        "source_image_path": row["original_image_path"], "source_label_path": row["original_label_path"],
        "source_label_sha256": row["source_label_sha256"], "label_sha256": sha256(label),
        "label_rows": json.dumps(lines), "decision": "user_batch_signoff", "reviewer": "user",
        "reviewed_at": APPROVED_ON, "review_reason": "Numbered Retail labels approved as a batch",
        "review_evidence_path": overlay_path, "parent_dataset": PARENT.as_posix(), "parent_split": row["source_split"],
        "label_origin": "retail_visual_and_batch_signoff" if row["reviewed_visually"] == "True" else "retail_batch_signoff",
    }


def copy_retail(parent, stage, audit_rows):
    from PIL import Image

    reviewed = parent / "retail_review"
    source_manifest = read_csv(reviewed / "manifest.csv")
    regions = defaultdict(list)
    for item in read_csv(reviewed / "regions.csv"):
        regions[item["review_id"]].append(item)
    if {row["image_id"] for row in source_manifest} != audit_rows.keys() or len(source_manifest) != len(audit_rows):
        raise ValueError("Retail membership differs from the verified duplicate audit")
    catalog, core, metadata, ledger = [], [], [], []
    for row in source_manifest:
        item_id = row["review_id"]
        key = row["image_id"]
        audit = audit_rows[key]
        if (row["group_id"], row["source_split"], row["original_image_path"]) != (
            audit["group_id"], audit["source_split"], audit["source_image_path"],
        ) or any(item["image_id"] != key for item in regions[item_id]):
            raise ValueError(f"Retail source, group or region changed: {item_id}")

        image = checked_file(reviewed, row["image_path"], reviewed / "images")
        with Image.open(image) as original:
            size = original.size
        decisions, numbered, approved = decide_regions(regions[item_id])
        lines = list(dict.fromkeys(yolo_draft(approved, size).decode("ascii").splitlines()))
        state = disposition(row["source_split"], decisions, lines)
        active = state == "approved_positive"
        split = row["source_split"]
        image_path = f"images/{split}/{key}.jpg" if active else f"{RETAIL}/images/{item_id}.jpg"
        label_path = f"labels/{split}/{key}.txt" if active else ""
        held_label = f"{RETAIL}/held_labels/{item_id}.txt" if lines and not active else ""
        source_label = f"{RETAIL}/source_labels/{item_id}.txt"
        overlay_path = f"{RETAIL}/overlays/{item_id}.jpg"

        copy_asset(stage, image, image_path, row["sha256"])
        copy_asset(stage, checked_file(reviewed, row["source_label_path"], reviewed / "source_labels"),
                   source_label, row["source_label_sha256"])

        overlay = project_path(stage, overlay_path)
        overlay.parent.mkdir(parents=True, exist_ok=True)
        name = row["original_filename"].split(".rf.")[0]
        overlay.write_bytes(draw_numbered_photo(image, f"{item_id}   {name}", decisions))
        if label_path or held_label:
            label = project_path(stage, label_path or held_label)
            label.parent.mkdir(parents=True, exist_ok=True)
            label.write_bytes(label_bytes(lines))
        if active:
            core.append(core_retail_row(row, lines, label, label_path, image_path, overlay_path, size))
        catalog.append(catalog_row(
            row, split if active else HELD, PARENT.as_posix(), label_status=state,
            image_path=image_path, label_path=label_path, source_label_copy=source_label,
            draft_label_path=held_label, overlay_path=overlay_path,
        ))
        metadata.append({
            "review_id": item_id, "image_id": key, "source": row["source"], "source_split": split,
            "group_id": row["group_id"], "split": split if active else "", "decision": state,
            "reviewed_visually": row["reviewed_visually"], "box_count": len(lines), "sha256": row["sha256"],
            "image_path": image_path, "source_label_path": source_label, "label_path": label_path,
            "held_label_path": held_label, "overlay_path": overlay_path,
            "original_image_path": row["original_image_path"], "original_label_path": row["original_label_path"],
        })
        ledger.extend(numbered)

    write_csv(stage / RETAIL / "manifest.csv", metadata, list(metadata[0]))
    write_csv(stage / RETAIL / "regions.csv", ledger, list(ledger[0]))
    return core, catalog, metadata, ledger


def write_cards(stage, summary):
    counts = summary["collections"]
    retail = summary["retail"]
    stage.joinpath("dataset_card.md").write_text(
        "# Bộ dữ liệu công khai public_v3\n\n"
        "Bản tổng chốt 898 ảnh Retail v2 theo xác nhận của người dùng ngày 11/12/2026. "
        "Mỗi ảnh có quyết định lưu trong danh mục Retail.\n\n"
        "| Tập | Số ảnh | Retail v2 bổ sung |\n|---|---:|---:|\n"
        f"| Train | {counts['train']} | {retail['added_by_split']['train']} |\n"
        f"| Validation | {counts['val']} | {retail['added_by_split']['val']} |\n"
        f"| Test | {counts['test']} | 0 |\n\n"
        f"Gói có {counts['held']} ảnh Policenta/FYP và {counts[HELD]} ảnh Retail được giữ riêng. "
        "Test gồm đúng ảnh và nhãn của public_test/v001.\n\n"
        "[Danh mục toàn bộ](collection.csv) · [Cấu hình dữ liệu](data.yaml) · "
        "[Quyết định Retail](retail/README.md) · [Tệp khóa](lock.json)\n",
        encoding="utf-8",
    )
    stage.joinpath(RETAIL, "README.md").write_text(
        "# Retail v2 đã chốt theo lô\n\n"
        "**1 Trống thật · 2 Hở giữa · 3 Hở trên · 4 Nghi vơi · 5 Nghi vơi sâu · 6 Chưa rõ**\n\n"
        f"Danh mục ghi {retail['images']} ảnh. Có {retail['visually_reviewed']} ảnh đã xem trực quan "
        "trong lượt tạo nhãn làm việc. Quyết định theo lô được ghi riêng với kết quả xem từng vùng.\n\n"
        "Nhãn mô hình lấy nhóm 1 từ vùng có khung nguồn hoặc vùng được gán khi xem ảnh. "
        "Đa giác nhóm 1 xuất thành khung chữ nhật bao quanh. Đề xuất tự tìm thêm từ bố trí sản phẩm "
        "có trạng thái riêng trong sổ vùng để tra lại.\n\n"
        f"Đã đưa {retail['added_by_split']['train']} ảnh vào train và "
        f"{retail['added_by_split']['val']} ảnh vào validation theo split nguồn. "
        f"{retail['states'].get('held_source_test', 0)} ảnh test nguồn, "
        f"{retail['states'].get('held_uncertain_regions', 0)} ảnh có vùng nhóm 4–6, và "
        f"{retail['states'].get('held_no_group1_label', 0)} ảnh chưa có nhãn nhóm 1 phù hợp được giữ riêng. "
        "Ảnh chưa có vùng nhóm 1 được ghi theo trạng thái thực tế trong danh mục.\n\n"
        "Các đường dẫn ảnh và nhãn trong manifest tính từ gốc public_v3.\n\n"
        "[Quyết định từng ảnh](manifest.csv) · [Sổ vùng và nhóm nhãn](regions.csv) · "
        "[Ảnh mang mã vùng và số nhóm](overlays) · [Xác nhận theo lô](../provenance/retail_v2.signoff.json)\n",
        encoding="utf-8",
    )


def verify_v3(package, destination):
    summary = verify(package, destination, retail_partition=HELD)
    core = read_csv(package / "manifest.csv")
    retail = read_csv(package / RETAIL / "manifest.csv")
    ids = {row["image_id"] for row in retail}
    active = {row["image_id"]: row for row in core if row["source"] == "retail_shelf_v2"}
    if (
        len(ids) != len(retail) or len(retail) != summary["retail"]["images"]
        or dict(Counter(row["decision"] for row in retail)) != summary["retail"]["states"]
        or set(active) != {row["image_id"] for row in retail if row["decision"] == "approved_positive"}
        or any(row["split"] not in ALLOWED or row["split"] != row["source_split"] for row in active.values())
    ):
        raise ValueError("Retail disposition does not match the training and validation manifest")
    for row in active.values():
        label = checked_file(package, row["label_path"], package / "labels")
        lines = json.loads(row["label_rows"])
        if not lines or len(lines) != int(row["box_count"]) or label.read_bytes() != label_bytes(lines):
            raise ValueError(f"Retail label is missing or has invalid boxes: {row['image_id']}")
    return summary


def build(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    parent = project_path(root, PARENT)
    parent_summary = verify(parent, parent)
    audit = checked_file(root, SELECTION_LOG, "outputs/audits")
    selected = {
        row["image_id"]: row for row in read_csv(audit) if row["selection"] == "selected_for_label_review"
    }
    inputs = {PARENT.as_posix() + "/lock.json": sha256(parent / "lock.json"), SELECTION_LOG.as_posix(): sha256(audit)}
    with TemporaryDirectory(prefix="public-v3-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = project_path(root, Path(temporary) / DESTINATION.name)
        stage.mkdir()
        core, catalog = copy_parent(parent, stage)
        additional, retail_catalog, retail, ledger = copy_retail(parent, stage, selected)
        core.extend(additional)
        catalog.extend(retail_catalog)
        write_json(stage / "provenance" / "retail_v2.signoff.json", {
            "reviewer": "user", "date": APPROVED_ON, "statement": "ko cần thiết nữa chốt luôn đi",
            "approved_scope": PARENT.as_posix() + "/retail_review",
            "approved_scope_manifest_sha256": sha256(parent / "retail_review" / "manifest.csv"),
            "approved_scope_regions_sha256": sha256(parent / "retail_review" / "regions.csv"),
            "images": len(retail),
            "label_policy": "numbered_groups_bulk_signoff",
        })
        write_csv(stage / "manifest.csv", core, list(dict.fromkeys(key for row in core for key in row)))
        write_csv(stage / "collection.csv", catalog, list(catalog[0]))
        (stage / "data.yaml").write_text(yaml.safe_dump(config(destination), sort_keys=False), encoding="utf-8")
        counts = validate_catalog(stage, core, catalog, retail_partition=HELD)
        splits = split_counts(core)
        if len(catalog) != parent_summary["image_files"] or splits["test"] != parent_summary["splits"]["test"]:
            raise ValueError("The collection size or locked test changed")
        summary = {
            "image_files": len(catalog), "collections": counts, "splits": splits,
            "retail": {
                "images": len(retail), "visually_reviewed": sum(row["reviewed_visually"] == "True" for row in retail),
                "states": dict(Counter(row["decision"] for row in retail)),
                "added_by_split": {split: sum(row["split"] == split for row in additional) for split in ("train", "val")},
                "added_boxes": sum(int(row["box_count"]) for row in additional),
                "layout_candidates": sum(row["decision_origin"] == "layout_candidate_only" for row in ledger),
            },
        }
        write_cards(stage, summary)
        write_json(stage / "lock.json", {
            "schema_version": 1, "dataset_version": DESTINATION.name, "status": "locked", "summary": summary,
            "input_sha256": inputs,
            "files_sha256": {
                path.relative_to(stage).as_posix(): sha256(path)
                for path in sorted(stage.rglob("*")) if path.is_file()
            },
        })
        verify_v3(stage, destination)
        if any(sha256(checked_file(root, relative, root)) != digest for relative, digest in inputs.items()):
            raise ValueError("An input changed during the Retail signoff")
        stage.rename(destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    summary = verify_v3(destination, destination) if args.verify else build(root, destination)
    print(destination)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
