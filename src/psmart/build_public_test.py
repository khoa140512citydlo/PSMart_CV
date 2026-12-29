"""Package the 162 original public test files approved by the user."""

import argparse
from collections import Counter
from itertools import chain, combinations, product
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_approved import write_csv
from .build_public_v0 import PREVIEW, checked_file, label_bytes, read_csv, read_json, sha256, write_json
from .build_public_v1 import DESTINATION as DEVELOPMENT
from .build_public_v1 import POLICENTA, components, scene_inputs, verify as verify_development


VERSION = "public_test/v001"
DESTINATION = Path("data/processed") / VERSION
SOURCE_NAMES = {"policenta": "policenta_v15", "fyp": "fyp_v4"}
SOURCE_CLASSES = {"policenta_v15": "Void", "fyp_v4": "100- O-O-S"}
SOURCE_COUNTS = {"policenta_v15": 112, "fyp_v4": 50}
APPROVAL_DATE = "2026-12-11"
APPROVAL = "vậy chốt 162 ảnh để test đó luôn đi"
METADATA = ("manifest.csv", "group_links.csv", "dataset_card.md")
LINK_FIELDS = ("image_id_a", "image_id_b", "scope", "evidence")


def split_evidence(source, test, development, edges):
    hashes = {key: int(source[key]["perceptual_hash"], 16) for key in test | development}
    test_ids = sorted(test)
    for left, right in chain(combinations(test_ids, 2), product(test_ids, sorted(development))):
        distance = (hashes[left] ^ hashes[right]).bit_count()
        if distance <= 6:
            pair = tuple(sorted((left, right)))
            edges[(*pair, "full")].add(f"phash_distance_{distance}")
    full = components(source.keys(), [(a, b) for a, b, scope in edges if scope == "full"])
    test_full = {full[key] for key in test}
    related = test_full | {
        full[other] for left, right, scope in edges if scope == "fragment"
        for seed, other in ((left, right), (right, left)) if full[seed] in test_full
    }
    overlap = sorted(key for key in development if full[key] in related)
    if overlap:
        raise ValueError(f"Test scene candidates overlap active train or val: {', '.join(overlap)}")
    candidates = components(test_full, [
        (full[left], full[right]) for left, right, scope in edges
        if scope == "fragment" and full[left] in test_full and full[right] in test_full
    ])
    links = [
        {"image_id_a": left, "image_id_b": right, "scope": scope, "evidence": "|".join(sorted(reason))}
        for (left, right, scope), reason in sorted(edges.items()) if left in test or right in test
    ]
    return {key: "PT-" + candidates[full[key]] for key in test}, links


def label_selection(root, image_id, source_label, inherited, prior):
    if image_id in inherited:
        row = inherited[image_id]
        path = checked_file(root, DEVELOPMENT / row["label_path"], DEVELOPMENT)
        if sha256(path) != row["label_sha256"]:
            raise ValueError(f"Previously locked test label changed: {image_id}")
        return path, "public_v1_reviewed", row["reviewer"], row["reviewed_at"], row["review_evidence_path"]
    if image_id in prior:
        row = prior[image_id]
        path = checked_file(root, row["label_path_for_packaging"], PREVIEW.parent / "corrected_labels")
        if sha256(path) != row["label_sha256_for_packaging"]:
            raise ValueError(f"Previously corrected test label changed: {image_id}")
        return path, "prior_corrected", "user", "", row.get("review_evidence_path", "")
    return source_label, "source_bulk_approved", "user", APPROVAL_DATE, ""


def summarize(rows):
    return {
        "files": len(rows),
        "unique_sha256": len({row["sha256"] for row in rows}),
        "known_scene_groups": len({row["group_id"] for row in rows}),
        "by_source": dict(Counter(row["source"] for row in rows)),
        "by_label_origin": dict(Counter(row["label_origin"] for row in rows)),
        "boxes": sum(int(row["box_count"]) for row in rows),
        "confirmed_negative": sum(row["label_status"] == "reviewed_negative" for row in rows),
    }


def verify(root, package, *, decode=False):
    lock = read_json(package / "lock.json")
    if (lock["dataset_version"], lock["status"]) != (VERSION, "locked"):
        raise ValueError("Expected a locked public test v001")
    if lock["metadata_sha256"].keys() != set(METADATA):
        raise ValueError("Test lock metadata is incomplete")
    for path, expected in lock["metadata_sha256"].items():
        if sha256(project_path(package, path)) != expected:
            raise ValueError(f"Test metadata changed: {path}")
    for path, expected in lock["development_sha256"].items():
        if sha256(project_path(root, DEVELOPMENT / path)) != expected:
            raise ValueError(f"Locked development metadata changed: {path}")
    rows = read_csv(package / "manifest.csv")
    summary = summarize(rows)
    if summary != lock["summary"] or summary["by_source"] != SOURCE_COUNTS:
        raise ValueError("Test manifest counts differ from the locked package")
    if len({row["image_id"] for row in rows}) != len(rows):
        raise ValueError("A test image ID appears more than once")

    actual = set()
    representatives = {row["sha256"]: row["image_id"] for row in rows if not row["duplicate_of"]}
    if len(representatives) != summary["unique_sha256"] or sum(not row["duplicate_of"] for row in rows) != len(representatives):
        raise ValueError("Each byte-identical group must have one representative")
    for row in rows:
        key = row["image_id"]
        paths = (f"images/test/{key}.jpg", f"labels/test/{key}.txt")
        if (row["split"], row["source_split"], row["image_path"], row["label_path"]) != ("test", "test", *paths):
            raise ValueError(f"Invalid test path or split: {key}")
        image, label = (checked_file(package, path, package) for path in paths)
        if (sha256(image), sha256(label)) != (row["sha256"], row["label_sha256"]):
            raise ValueError(f"Locked test image or label changed: {key}")
        lines = json.loads(row["label_rows"])
        if label.read_bytes() != label_bytes(lines) or len(lines) != int(row["box_count"]):
            raise ValueError(f"Test label differs from manifest: {key}")
        if row["label_status"] != ("reviewed_positive" if lines else "reviewed_negative"):
            raise ValueError(f"Wrong test label status: {key}")
        if row["duplicate_of"] and row["duplicate_of"] != representatives[row["sha256"]]:
            raise ValueError(f"Wrong exact duplicate representative: {key}")
        if decode:
            from PIL import Image

            expected_size = (int(row["width"]), int(row["height"]))
            with Image.open(image) as photo:
                photo.load()
                if (photo.format, photo.size, photo.getexif().get(274, 1)) != ("JPEG", expected_size, 1):
                    raise ValueError(f"Unexpected test image format, size, or orientation: {key}")
        actual.update((image, label))
    if actual != {p for folder in ("images", "labels") for p in (package / folder).rglob("*") if p.is_file()}:
        raise ValueError("Unpaired or extra files in the locked test package")
    return rows, lock


def write_card(path, lock):
    summary = lock["summary"]
    path.write_text(
        "# Tập test công khai mở rộng\n\n"
        "Bản `public_test/v001` chốt đủ 112 ảnh Policenta v15 và 50 ảnh FYP v4 "
        "theo quyết định người dùng ngày 11/12/2026. Ảnh giữ nguyên byte nguồn. "
        "Nhãn dùng 20 bản từ test đã khóa, 2 bản sửa đã duyệt và 140 nhãn nguồn được chốt theo lô. "
        "Cột `label_origin` trong manifest ghi nguồn nhãn từng ảnh. Nhãn đóng gói dùng lớp 0 `empty_space`.\n\n"
        f"Có {summary['files']} tệp ảnh, {summary['unique_sha256']} ảnh khác nhau theo SHA-256, "
        f"{summary['boxes']} khung và {summary['confirmed_negative']} ảnh âm tính đã xác nhận. "
        "Các bản trùng byte vẫn có trong tập đã chốt. Cột `duplicate_of` chỉ ảnh đại diện. "
        "Số nhóm từ audit là số nhóm theo liên kết đã biết và ứng viên, chưa phải số cảnh độc lập đã xác minh.\n\n"
        "Đã đối chiếu SHA-256, pHash với ngưỡng Hamming 6 và liên kết toàn ảnh, "
        "mảnh ảnh từ audit đã có với 749 train và 214 validation của `public_v1`. "
        "Các nhãn chốt theo lô kế thừa độ đầy đủ của nhãn nguồn. Khi chấm, báo điểm trên đủ 162 ảnh "
        "và điểm theo ảnh đại diện SHA-256 để thấy ảnh hưởng của bản trùng.\n\n"
        "Hai nguồn khai báo CC BY 4.0 trong bản xuất. "
        "[Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · "
        "[FYP v4](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4)\n\n"
        "[Manifest](manifest.csv) · [Liên kết ảnh](group_links.csv) · [Tệp khóa](lock.json)\n",
        encoding="utf-8", newline="\n",
    )


def build(root, package):
    if package.exists():
        raise FileExistsError(f"Test package already exists: {package}")
    base = project_path(root, DEVELOPMENT)
    verify_development(root, base, base)
    old = {row["image_id"]: row for row in read_csv(base / "manifest.csv")}
    inherited = {key: row for key, row in old.items() if row["split"] == "test"}
    development = old.keys() - inherited.keys()

    approved = {row["image_id"]: row for row in read_csv(root / POLICENTA / "collection.csv")}
    source, _, edges, _ = scene_inputs(root, approved)
    test = {key: row for key, row in source.items() if row["source_split"] == "test"}
    if len(inherited) != 20 or not inherited.keys() <= test.keys() or test.keys() & development:
        raise ValueError("Source test IDs conflict with the locked development package")
    if Counter(SOURCE_NAMES[row["source"]] for row in test.values()) != SOURCE_COUNTS:
        raise ValueError("Source test counts differ from user approval")
    if any(old[key]["sha256"] != source[key]["sha256"] for key in old):
        raise ValueError("Published hashes differ from the source inventory")

    groups, links = split_evidence(source, set(test), development, edges)
    preview = read_json(root / PREVIEW)
    prior = {
        row["image_id"]: row for row in preview["images"]
        if row["image_id"] in test and row["image_id"] not in inherited and row["decision"] == "relabel"
    }
    if len(prior) != 2:
        raise ValueError("Expected the two previously corrected Policenta test labels")

    package.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="public_test_", dir=package.parent) as temporary:
        stage = Path(temporary) / "package"
        (stage / "images/test").mkdir(parents=True)
        (stage / "labels/test").mkdir(parents=True)
        rows, representatives = [], {}
        for key, raw in sorted(test.items()):
            name = SOURCE_NAMES[raw["source"]]
            scope = Path("data/raw/public") / name
            image = checked_file(root, raw["relative_image_path"], scope)
            label = checked_file(root, raw["relative_label_path"], scope)
            if (sha256(image), sha256(label)) != (raw["sha256"], raw["label_sha256"]):
                raise ValueError(f"Source test image or label changed: {key}")
            selected, origin, reviewer, date, evidence = label_selection(root, key, label, inherited, prior)
            lines = [" ".join(line.split()) for line in selected.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
            if origin == "source_bulk_approved" and (not lines or len(lines) != int(raw["box_count"])):
                raise ValueError(f"Missing or invalid source test label: {key}")
            image_path, label_path = f"images/test/{key}.jpg", f"labels/test/{key}.txt"
            shutil.copyfile(image, stage / image_path)
            (stage / label_path).write_bytes(label_bytes(lines))
            representative = representatives.setdefault(raw["sha256"], key)
            rows.append({
                "image_id": key, "source": name, "source_version": raw["source_version"],
                "original_filename": raw["original_filename"], "source_split": "test", "split": "test",
                "width": raw["width"], "height": raw["height"], "image_path": image_path, "label_path": label_path,
                "sha256": raw["sha256"], "label_sha256": sha256(stage / label_path),
                "source_image_path": raw["relative_image_path"], "source_label_path": raw["relative_label_path"],
                "source_label_sha256": raw["label_sha256"], "source_class": SOURCE_CLASSES[name],
                "label_rows": json.dumps(lines), "box_count": len(lines), "label_origin": origin,
                "label_status": "reviewed_positive" if lines else "reviewed_negative",
                "label_input_path": selected.relative_to(root).as_posix(), "label_input_sha256": sha256(selected),
                "reviewer": reviewer, "reviewed_at": date, "review_evidence_path": evidence,
                "group_id": groups[key], "duplicate_of": "" if representative == key else representative,
            })
        write_csv(stage / "manifest.csv", rows, list(rows[0]))
        write_csv(stage / "group_links.csv", links, LINK_FIELDS)
        lock = {
            "schema_version": 1, "dataset_version": VERSION, "status": "locked",
            "approval": {"reviewer": "user", "date": APPROVAL_DATE, "decision": APPROVAL},
            "development_dataset": DEVELOPMENT.as_posix(),
            "development_sha256": {path: sha256(base / path) for path in ("manifest.csv", "lock.json")},
            "development_overlap_candidates": 0, "summary": summarize(rows),
        }
        write_card(stage / "dataset_card.md", lock)
        lock["metadata_sha256"] = {path: sha256(stage / path) for path in METADATA}
        write_json(stage / "lock.json", lock)
        verify(root, stage, decode=True)
        stage.rename(package)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    package = project_path(root, DESTINATION)
    lock = verify(root, package, decode=True)[1] if args.verify else build(root, package)
    print(f"{package}\n{json.dumps(lock['summary'], indent=2)}")


if __name__ == "__main__":
    main()
