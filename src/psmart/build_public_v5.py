"""Freeze the approved Retail negative images with the public_v4 splits."""

import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_approved import write_csv
from .build_public_v0 import checked_file, read_csv, read_json, sha256, split_counts, write_json
from .build_public_v2 import DESTINATION as RETAIL_PARENT
from .build_public_v2 import catalog_row, config, copy_asset, validate_catalog, verify
from .build_public_v4 import AUDIT, DESTINATION as BASE, DISPLAY_NAMES, SOURCE, SPLITS
from .build_public_v4 import by_source, verify_overlap, verify_v4
from .review_retail import source_regions


DESTINATION = Path("data/processed/public_v5")
APPROVAL = Path("data/manifests/retail_v2.negative_001.json")
RETAIL_MANIFEST = RETAIL_PARENT / "retail_review/manifest.csv"
EXCLUDED = Path("data/manifests/retail_v2.excluded_007.json")
FROZEN_APPROVAL = "provenance/retail_v2.negative_001.json"
FROZEN_LEDGER = "negative_additions.csv"
REPLACED = {"manifest.csv", "collection.csv", "dataset_card.md", "data.yaml"}


def approved_candidates(ledger, approval):
    rows = read_csv(ledger)
    if (
        approval["source"] != SOURCE or approval["decision"] != "confirm_negative"
        or approval["approved_by"] != "user" or not approval["statement"]
        or sha256(ledger) != approval["candidate_ledger_sha256"]
        or Counter(row["source_split"] for row in rows) != approval["source_splits"]
        or len({row["image_id"] for row in rows}) != len(rows)
        or any(row["review_state"] != "negative_candidate" for row in rows)
    ):
        raise ValueError("The Retail candidate ledger does not match the approved batch")
    return rows


def add_negatives(root, stage, candidates, approval, core):
    from PIL import Image

    retail = {row["image_id"]: row for row in read_csv(checked_file(root, RETAIL_MANIFEST, RETAIL_PARENT))}
    decisions = read_csv(checked_file(root, BASE / "retail_decisions.csv", BASE))
    eligible = {row["image_id"] for row in decisions if row["decision"] == "object_labels_only"}
    excluded = {row["image_id"] for row in read_json(checked_file(root, EXCLUDED, "data/manifests"))["excluded"]}
    used_ids = {row["image_id"] for row in core} | excluded
    used_groups = {row["group_id"] for row in core}
    raw = Path("data/raw/public") / SOURCE
    rows = []
    for candidate in candidates:
        key, split = candidate["image_id"], candidate["source_split"]
        original = retail[key]
        if (
            key in used_ids or key not in eligible or original["group_id"] in used_groups or not original["group_id"]
            or (candidate["source_image_path"], candidate["source_label_path"]) != (
                original["original_image_path"], original["original_label_path"],
            ) or any(candidate[field] != original[field] for field in ("sha256", "review_id", "source_split"))
        ):
            raise ValueError(f"Retail image is ineligible or has changed provenance: {key}")
        image = checked_file(root, original["original_image_path"], raw)
        annotation = checked_file(root, original["original_label_path"], raw)
        with Image.open(image) as opened:
            opened.load()
            width, height = opened.size
            if opened.format != "JPEG":
                raise ValueError(f"Expected a Retail JPEG: {image}")
        regions, products = source_regions(annotation, width, height)
        if regions or not products or sha256(annotation) != original["source_label_sha256"]:
            raise ValueError(f"Expected the original product-only annotation: {key}")

        image_path, label_path = f"images/{split}/{key}.jpg", f"labels/{split}/{key}.txt"
        copy_asset(stage, image, image_path, original["sha256"])
        label = project_path(stage, label_path)
        label.touch(exist_ok=False)
        rows.append({
            "image_id": key, "review_id": original["review_id"], "source": SOURCE, "source_version": "2",
            "group_id": original["group_id"], "original_filename": original["original_filename"],
            "sha256": original["sha256"], "width": width, "height": height, "source_split": split, "split": split,
            "image_path": image_path, "label_path": label_path, "label_sha256": sha256(label),
            "label_status": "reviewed_negative", "box_count": 0, "label_rows": "[]",
            "source_image_path": original["original_image_path"], "source_label_path": original["original_label_path"],
            "source_label_sha256": original["source_label_sha256"], "source_class": "object",
            "parent_dataset": RETAIL_PARENT.as_posix(), "parent_split": split, "duplicate_of": "",
            "decision": approval["decision"], "reviewer": approval["approved_by"], "reviewed_at": approval["approved_on"],
            "review_reason": candidate["review_note"], "review_evidence_path": approval["candidate_ledger"],
            "label_origin": "retail_negative_batch_approved",
        })
        used_groups.add(original["group_id"])
    return rows


def summarize(core, additions, counts):
    total_test = [row for row in core if row["split"] == "test"]
    return {
        "image_files": len(core), "collections": counts, "splits": split_counts(core), "by_source": by_source(core),
        "negative_additions": dict(Counter(row["source_split"] for row in additions)),
        "test_inherited_from_public_v4": len(total_test) - sum(row["source_split"] == "test" for row in additions),
        "test_unique_sha256": len({row["sha256"] for row in total_test}),
    }


def write_card(path, summary):
    splits = summary["splits"]
    counts = summary["negative_additions"]
    lines = [
        "# Bộ dữ liệu public_v5", "",
        "| Nguồn | Train | Validation | Test | Tổng |", "|---|---:|---:|---:|---:|",
    ]
    for source, title in DISPLAY_NAMES.items():
        values = summary["by_source"][source]
        lines.append(f"| {title} | {values['train']} | {values['val']} | {values['test']} | {sum(values.values())} |")
    totals = " | ".join(f"**{splits[split]['images']}**" for split in SPLITS)
    lines.extend([
        f"| **Tổng** | {totals} | **{summary['image_files']}** |", "",
        f"Thêm {sum(counts.values())} ảnh âm tính Retail đã chốt theo lô, gồm {counts['train']} train, "
        f"{counts['val']} validation và {counts['test']} test. Các ảnh giữ tập nguồn và dùng tệp nhãn YOLO rỗng "
        "để ghi nhận đã xác nhận không có vùng `empty_space`. Các tệp ảnh và nhãn của public_v4 được kế thừa nguyên vẹn.",
        "",
        f"Test có {summary['test_inherited_from_public_v4']} cặp đã khóa từ public_v4 và {counts['test']} ảnh mới. "
        f"Có {summary['test_unique_sha256']} ảnh test phân biệt theo SHA-256. "
        "Hai khung nháp RT033 và RT191 nằm ngoài lô âm tính đã duyệt.", "",
        "Các sổ `retail_decisions.csv` và `retail_boxes.csv` kế thừa lịch sử public_v4. "
        "Manifest ghi quyết định hiện tại cho từng ảnh. Ảnh và nhãn raw được lưu tại nguồn tương ứng.", "",
        f"[Cấu hình YOLO](data.yaml) · [Manifest](manifest.csv) · [51 ảnh bổ sung]({FROZEN_LEDGER}) · "
        f"[Xác nhận của người dùng]({FROZEN_APPROVAL}) · [Tệp khóa](lock.json)", "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def verify_v5(package, destination):
    summary = verify(package, destination)
    core = read_csv(package / "manifest.csv")
    by_id = {row["image_id"]: row for row in core if row["label_origin"] == "retail_negative_batch_approved"}
    approval = read_json(package / FROZEN_APPROVAL)
    candidates = approved_candidates(package / FROZEN_LEDGER, approval)
    if by_id.keys() != {row["image_id"] for row in candidates}:
        raise ValueError("The locked Retail negatives disagree with the approved image IDs")
    for candidate in candidates:
        row = by_id[candidate["image_id"]]
        if (
            row["source"] != SOURCE or row["split"] != row["source_split"]
            or any(row[field] != candidate[field] for field in ("review_id", "sha256", "source_split"))
            or row["label_status"] != "reviewed_negative" or row["label_rows"] != "[]" or row["box_count"] != "0"
            or row["reviewer"] != approval["approved_by"] or row["reviewed_at"] != approval["approved_on"]
            or checked_file(package, row["label_path"], package / "labels").stat().st_size != 0
        ):
            raise ValueError(f"Invalid locked Retail negative: {row['image_id']}")
    if summarize(core, candidates, summary["collections"]) != summary:
        raise ValueError("The public_v5 counts disagree with the locked manifest")
    return summary


def build(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    parent = project_path(root, BASE)
    verify_v4(parent, parent)
    parent_lock = read_json(parent / "lock.json")
    approval_path = checked_file(root, APPROVAL, "data/manifests")
    approval = read_json(approval_path)
    ledger = checked_file(root, approval["candidate_ledger"], "data/working/label_review")
    candidates = approved_candidates(ledger, approval)
    inputs = [BASE / "lock.json", APPROVAL, ledger.relative_to(root), RETAIL_MANIFEST, EXCLUDED,
              AUDIT / "whole_frame_pairs.csv", AUDIT / "scene_candidates.csv"]
    input_sha256 = {path.as_posix(): sha256(checked_file(root, path, root)) for path in inputs}

    with TemporaryDirectory(prefix="public-v5-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = project_path(root, Path(temporary) / DESTINATION.name)
        stage.mkdir()
        for path, digest in parent_lock["files_sha256"].items():
            if path not in REPLACED:
                copy_asset(stage, checked_file(parent, path, parent), path, digest)
        core = read_csv(parent / "manifest.csv")
        additions = add_negatives(root, stage, candidates, approval, core)
        catalog = read_csv(parent / "collection.csv")
        catalog.extend(catalog_row(
            row, row["split"], row["parent_dataset"], label_status=row["label_status"],
            image_path=row["image_path"], label_path=row["label_path"],
        ) for row in additions)
        core.extend(additions)
        verify_overlap(root, core)
        counts = validate_catalog(stage, core, catalog)
        write_csv(stage / "manifest.csv", core, list(core[0]))
        write_csv(stage / "collection.csv", catalog, list(catalog[0]))
        copy_asset(stage, approval_path, FROZEN_APPROVAL, input_sha256[APPROVAL.as_posix()])
        copy_asset(stage, ledger, FROZEN_LEDGER, approval["candidate_ledger_sha256"])
        (stage / "data.yaml").write_text(yaml.safe_dump(config(destination), sort_keys=False), encoding="utf-8")
        summary = summarize(core, candidates, counts)
        write_card(stage / "dataset_card.md", summary)
        write_json(stage / "lock.json", {
            "schema_version": 1, "dataset_version": DESTINATION.name, "status": "locked", "summary": summary,
            "input_sha256": input_sha256,
            "files_sha256": {path.relative_to(stage).as_posix(): sha256(path)
                             for path in sorted(stage.rglob("*")) if path.is_file()},
        })
        verify_v5(stage, destination)
        if any(sha256(checked_file(root, path, root)) != digest for path, digest in input_sha256.items()):
            raise ValueError("A public_v5 input changed during packaging")
        stage.rename(destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    summary = verify_v5(destination, destination) if args.verify else build(root, destination)
    print(destination)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
