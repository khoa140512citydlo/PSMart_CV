"""Package the locked public splits and the filtered Retail v2 review collection."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_test import DESTINATION as TEST
from .build_public_test import verify as verify_test
from .build_public_v0 import checked_file, label_bytes, read_csv, read_json, sha256, split_counts, write_json
from .build_public_v1 import DESTINATION as DEVELOPMENT
from .build_public_v1 import verify as verify_development
from .build_policenta_approved import write_csv
from .review_retail import INPUT, SELECTION, WORK


DESTINATION = Path("data/processed/public_v2")
RETAIL = Path("retail_review")
SOURCE_RECORDS = (
    Path("data/provenance/policenta_v15.source.json"),
    Path("data/provenance/fyp_v4.source.json"),
    Path("data/provenance/retail_shelf_v2.source.json"),
)


def config(destination):
    return {
        "path": destination.as_posix(), "train": "images/train", "val": "images/val",
        "test": "images/test", "names": {0: "empty_space"}, "nc": 1,
    }


def copy_asset(stage, source, relative, expected=None):
    destination = project_path(stage, relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)
    shutil.copyfile(source, destination)
    if sha256(destination) != (expected or sha256(source)):
        raise ValueError(f"Changed copy of {source}")


def catalog_row(row, partition, parent, *, label_status, **paths):
    return {
        "image_id": row["image_id"], "review_id": row.get("review_id", ""),
        "source": row["source"], "source_split": row["source_split"], "group_id": row["group_id"],
        "partition": partition, "label_status": label_status, "parent": parent,
        "sha256": row["sha256"], "image_path": paths["image_path"],
        "label_path": paths.get("label_path", ""), "source_label_copy": paths.get("source_label_copy", ""),
        "draft_label_path": paths.get("draft_label_path", ""), "overlay_path": paths.get("overlay_path", ""),
    }


def copy_locked_splits(root, stage, test_rows):
    development = project_path(root, DEVELOPMENT)
    test = project_path(root, TEST)
    rows = read_csv(development / "manifest.csv")
    by_test_id = {row["image_id"]: row for row in test_rows}
    for row in rows:
        if row["split"] == "test":
            included = by_test_id[row["image_id"]]
            if (row["sha256"], row["label_sha256"]) != (included["sha256"], included["label_sha256"]):
                raise ValueError("The expanded test must include the original test image and label unchanged")

    core, catalog = [], []
    for parent, records in (
        (development, [row for row in rows if row["split"] in {"train", "val"}]), (test, test_rows),
    ):
        for row in records:
            for kind, hash_key in (("image", "sha256"), ("label", "label_sha256")):
                path = row[f"{kind}_path"]
                copy_asset(stage, checked_file(parent, path, parent), path, row[hash_key])
            core.append(row)
            catalog.append(catalog_row(
                row, row["split"], parent.relative_to(root).as_posix(), label_status=row["label_status"],
                image_path=row["image_path"], label_path=row["label_path"],
            ))

    split_plan = read_csv(development / "split_plan.csv")
    for row in split_plan:
        if row["split"] != "held":
            continue
        for kind in ("image", "label"):
            path = row[f"held_{kind}_path"]
            copy_asset(stage, checked_file(development, path, development / "held"), path, row[f"{kind}_sha256"])
        catalog.append(catalog_row(
            {**row, "sha256": row["image_sha256"]}, "held", DEVELOPMENT.as_posix(),
            label_status="held_related_to_test", image_path=row["held_image_path"], label_path=row["held_label_path"],
        ))
    for parent, name in ((development, "public_v1"), (test, "public_test_v001")):
        copy_asset(stage, parent / "group_links.csv", f"provenance/{name}.group_links.csv")
    copy_asset(stage, development / "split_plan.csv", "provenance/public_v1.split_plan.csv")
    return core, catalog


def copy_retail(root, stage):
    work = project_path(root, WORK)
    source_folder = project_path(root, INPUT)
    retained = read_csv(project_path(root, SELECTION))
    by_id = {row["image_id"]: row for row in retained}
    review_rows = read_csv(work / "manifest.csv")
    if len(review_rows) != len(retained) or len(by_id) != len(retained) or {
        row["image_id"] for row in review_rows
    } != by_id.keys():
        raise ValueError("The Retail review must cover the filtered selection")

    catalog, review_manifest = [], []
    staged_review = stage / RETAIL
    for original in review_rows:
        row = dict(original)
        selection = by_id[row["image_id"]]
        item_id = row["review_id"]
        if not re.fullmatch(r"RT[0-9]{3,}", item_id) or (
            row["image_path"], row["source_label_path"], row["source_split"], row["group_id"], row["source"]
        ) != (
            selection["working_image_path"], selection["relative_label_path"], selection["source_split"],
            selection["group_id"], selection["source"],
        ) or selection["split"]:
            raise ValueError(f"Inconsistent Retail source or split for {item_id}")

        image = checked_file(root, row["image_path"], source_folder / "images")
        source_label = checked_file(root, selection["working_label_path"], source_folder / "labels")
        overlay = checked_file(root, row["overlay_path"], work / "overlays")
        image_copy, source_copy, overlay_copy = (
            f"images/{item_id}.jpg", f"source_labels/{item_id}.txt", f"overlays/{item_id}.jpg",
        )
        copy_asset(staged_review, image, image_copy, selection["sha256"])
        copy_asset(staged_review, source_label, source_copy, selection["label_sha256"])
        copy_asset(staged_review, overlay, overlay_copy)

        draft_copy = ""
        if row["draft_label_path"]:
            draft = checked_file(root, row["draft_label_path"], work / "draft_labels")
            lines = draft.read_text(encoding="ascii").splitlines()
            if row["reviewed_visually"] != "True" or not lines or (
                len(lines) != int(row["draft_box_count"]) or label_bytes(lines) != draft.read_bytes()
            ):
                raise ValueError(f"Invalid Retail draft for {item_id}")
            draft_copy = f"draft_labels/{item_id}.txt"
            copy_asset(staged_review, draft, draft_copy)
        elif int(row["draft_box_count"]):
            raise ValueError(f"Missing Retail draft for {item_id}")

        status = "visual_review_draft" if row["reviewed_visually"] == "True" else "pending_visual_review"
        review_manifest.append({
            **row, "image_path": image_copy, "source_label_path": source_copy, "draft_label_path": draft_copy,
            "overlay_path": overlay_copy, "label_status": status, "original_filename": selection["original_filename"],
            "original_image_path": selection["relative_image_path"], "original_label_path": selection["relative_label_path"],
            "sha256": selection["sha256"], "source_label_sha256": selection["label_sha256"],
        })
        catalog.append(catalog_row(
            {**row, "sha256": selection["sha256"]}, RETAIL.as_posix(), WORK.as_posix(), label_status=status,
            image_path=(RETAIL / image_copy).as_posix(), source_label_copy=(RETAIL / source_copy).as_posix(),
            draft_label_path=(RETAIL / draft_copy).as_posix() if draft_copy else "",
            overlay_path=(RETAIL / overlay_copy).as_posix(),
        ))

    for name in ("README.md", "summary.json", "regions.csv", "visual_decisions.json", "mau_nhan_da_danh_so.jpg"):
        copy_asset(staged_review, checked_file(work, name, work), name)
    for page in sorted((work / "sheets").glob("contact_sheet_*.jpg")):
        copy_asset(staged_review, checked_file(work, page, work / "sheets"), Path("sheets") / page.name)
    write_csv(staged_review / "manifest.csv", review_manifest, list(review_manifest[0]))
    summary = read_json(staged_review / "summary.json")
    if (summary["images"], summary["visually_reviewed_images"], summary["draft_images"], summary["draft_boxes"]) != (
        len(review_manifest), sum(row["reviewed_visually"] == "True" for row in review_manifest),
        sum(bool(row["draft_label_path"]) for row in review_manifest),
        sum(int(row["draft_box_count"]) for row in review_manifest),
    ):
        raise ValueError("Retail review counts differ from the source manifest")
    return catalog, summary


def validate_catalog(stage, core, catalog, *, retail_partition=RETAIL.as_posix()):
    counts = Counter(row["partition"] for row in catalog)
    if len({row["image_id"] for row in catalog}) != len(catalog):
        raise ValueError("Repeated image ID in the combined collection")
    core_paths = {row["image_path"]: row["split"] for row in core}
    if core_paths != {
        row["image_path"]: row["partition"] for row in catalog if row["partition"] in {"train", "val", "test"}
    }:
        raise ValueError("The collection and the train/validation/test manifest disagree")
    if {row["image_path"] for row in core} != {
        path.relative_to(stage).as_posix() for path in (stage / "images").glob("*/*.jpg")
    }:
        raise ValueError("Unexpected image in the train/validation/test tree")
    if {row["label_path"] for row in core} != {
        path.relative_to(stage).as_posix() for path in (stage / "labels").glob("*/*.txt")
    }:
        raise ValueError("Unexpected label in the train/validation/test tree")
    hashes = {partition: {row["sha256"] for row in catalog if row["partition"] == partition} for partition in counts}
    if hashes["train"] & hashes["val"] or (hashes["train"] | hashes["val"]) & hashes["test"]:
        raise ValueError("Identical photos span train, validation or test")
    retail_rows = [row for row in catalog if row["source"] == "retail_shelf_v2"]
    retail_hashes = {row["sha256"] for row in retail_rows}
    previous_hashes = {row["sha256"] for row in catalog if row["source"] != "retail_shelf_v2"}
    if len(retail_hashes) != len(retail_rows) or retail_hashes & previous_hashes:
        raise ValueError("Identical Retail images appear in the collection")
    for row in catalog:
        for field in ("image_path", "label_path", "source_label_copy", "draft_label_path", "overlay_path"):
            if row[field]:
                checked_file(stage, row[field], stage)
        if row["partition"] == retail_partition and (
            row["label_path"] or not row["source_label_copy"] or not row["overlay_path"]
        ):
            raise ValueError(f"Wrong annotation role for {row['review_id']}")
    return dict(counts)


def write_card(path, summary):
    counts = summary["collections"]
    retail = summary["retail"]
    files = f"{summary['image_files']:,}".replace(",", ".")
    path.write_text(
        "# Bộ dữ liệu công khai tổng public_v2\n\n"
        f"Gói có **{files} tệp ảnh** từ Policenta v15, FYP v4 và Retail v2.\n\n"
        "| Phần | Số ảnh | Nguồn |\n|---|---:|---|\n"
        f"| Train | {counts['train']} | public_v1 |\n"
        f"| Validation | {counts['val']} | public_v1 |\n"
        f"| Test | {counts['test']} | public_test/v001 |\n"
        f"| Giữ theo nhóm có liên hệ với test | {counts['held']} | public_v1 |\n"
        f"| Rà nhãn Retail | {counts[RETAIL.as_posix()]} | Retail v2 đã lọc trùng |\n\n"
        f"Test gồm {summary['test_unique_sha256']} ảnh phân biệt theo SHA-256. "
        "Tập 162 tệp đã gồm 20 ảnh test kế thừa từ public_v1.\n\n"
        f"Retail có {retail['visually_reviewed_images']} ảnh đã xem trực quan và "
        f"{retail['images'] - retail['visually_reviewed_images']} ảnh chờ rà. "
        f"Có {retail['draft_boxes']} khung Trống thật nháp trên {retail['draft_images']} ảnh. "
        "Thư mục retail_review lưu ảnh theo mã RT, nhãn nguồn gồm khung và đa giác, các khung nháp và ảnh đánh số.\n\n"
        "Cấu hình mô hình dùng lớp 0 empty_space và trỏ tới các phần train, validation và test đã khóa. "
        "Cột source_split ghi tập do nguồn cung cấp.\n\n"
        "[Danh mục toàn bộ](collection.csv) · [Manifest train, validation và test](manifest.csv) · "
        "[Cấu hình dữ liệu](data.yaml) · [Nhãn và ảnh Retail](retail_review/README.md) · "
        "[Ảnh mẫu Retail](retail_review/mau_nhan_da_danh_so.jpg) · [Hồ sơ nguồn](provenance) · [Tệp khóa](lock.json)\n",
        encoding="utf-8",
    )


def verify(package, destination, *, retail_partition=RETAIL.as_posix()):
    import yaml

    lock = read_json(package / "lock.json")
    if lock["dataset_version"] != destination.name or lock["status"] != "locked":
        raise ValueError(f"Expected the locked {destination.name} collection")
    expected = lock["files_sha256"]
    actual = {
        path.relative_to(package).as_posix()
        for path in package.rglob("*") if path.is_file() and path != package / "lock.json"
    }
    if set(expected) != actual:
        raise ValueError("Missing or extra files in the collection")
    for relative, digest in expected.items():
        if sha256(checked_file(package, relative, package)) != digest:
            raise ValueError(f"Collection file changed: {relative}")
    if yaml.safe_load((package / "data.yaml").read_text(encoding="utf-8")) != config(destination):
        raise ValueError("The model config must use only the locked train, validation and test splits")
    core = read_csv(package / "manifest.csv")
    catalog = read_csv(package / "collection.csv")
    summary = lock["summary"]
    if (
        validate_catalog(package, core, catalog, retail_partition=retail_partition) != summary["collections"]
        or split_counts(core) != summary["splits"] or len(catalog) != summary["image_files"]
    ):
        raise ValueError("Collection statistics differ from the lock")
    return summary


def build(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    development = project_path(root, DEVELOPMENT)
    verify_development(root, development, development)
    test_rows, test_lock = verify_test(root, project_path(root, TEST))
    inputs = [
        DEVELOPMENT / "lock.json", TEST / "lock.json", SELECTION, *SOURCE_RECORDS,
        *(WORK / filename for filename in ("manifest.csv", "regions.csv", "summary.json", "visual_decisions.json")),
    ]
    input_sha256 = {path.as_posix(): sha256(checked_file(root, path, root)) for path in inputs}
    with TemporaryDirectory(prefix="public-v2-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = project_path(root, Path(temporary) / DESTINATION.name)
        stage.mkdir()
        core, catalog = copy_locked_splits(root, stage, test_rows)
        retail_catalog, retail = copy_retail(root, stage)
        catalog.extend(retail_catalog)
        for path in SOURCE_RECORDS:
            copy_asset(stage, checked_file(root, path, "data/provenance"), Path("provenance") / path.name)
        fields = list(dict.fromkeys(field for row in core for field in row))
        write_csv(stage / "manifest.csv", core, fields)
        write_csv(stage / "collection.csv", catalog, list(catalog[0]))
        (stage / "data.yaml").write_text(yaml.safe_dump(config(destination), sort_keys=False), encoding="utf-8")
        summary = {
            "image_files": len(catalog), "collections": validate_catalog(stage, core, catalog),
            "splits": split_counts(core), "test_unique_sha256": test_lock["summary"]["unique_sha256"],
            "retail": retail,
        }
        write_card(stage / "dataset_card.md", summary)
        lock = {
            "schema_version": 1, "dataset_version": DESTINATION.name, "status": "locked", "summary": summary,
            "input_sha256": input_sha256,
            "files_sha256": {
                path.relative_to(stage).as_posix(): sha256(path)
                for path in sorted(stage.rglob("*")) if path.is_file()
            },
        }
        write_json(stage / "lock.json", lock)
        verify(stage, destination)
        for relative, digest in input_sha256.items():
            if sha256(checked_file(root, relative, root)) != digest:
                raise ValueError(f"Collection input changed during packaging: {relative}")
        stage.rename(destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    summary = verify(destination, destination) if args.verify else build(root, destination)
    print(destination)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
