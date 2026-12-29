"""Record visual Policenta decisions and report progress without changing source data."""

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .bootstrap import configure, project_path
from .build_public_v0 import checked_file, label_bytes, read_csv, read_json, sha256
from .numbered_review_images import refresh_numbered_images

REVIEW = Path("data/working/label_review/relabel_001")
WORK = REVIEW / "policenta_review"
AUDIT = Path("outputs/audits/policenta_v15_20261204T135612Z_777c7ec0")
DUPLICATES = Path("outputs/audits/duplicate_check_20261204T165940Z_7709e8/matches.csv")
LOCKED = Path("data/processed/public_v0")
RAW = Path("data/raw/public/policenta_v15")
VERDICTS = {"approved_positive", "approved_negative", "pending_user", "quarantined"}


def publish(path, data):
    if path.exists() and path.read_bytes() == data:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stage = Path(stream.name)
        stream.write(data)
    try:
        stage.replace(path)
    finally:
        stage.unlink(missing_ok=True)


def inventory(root):
    records = read_csv(root / AUDIT / "image_manifest_draft.csv")
    by_id = {row["image_id"]: row for row in records}
    wanted = {"train": 727, "val": 206, "test": 112}
    if len(by_id) != len(records) or Counter(row["source_split"] for row in records) != wanted:
        raise ValueError("Policenta inventory has changed since the source audit")
    return by_id


def verify_raw(root, records):
    source = read_json(root / AUDIT / "source_record.json")["download_record"]
    archive = checked_file(root, source["relative_zip_path"], RAW)
    if sha256(archive) != source["zip_sha256"]:
        raise ValueError("The Policenta ZIP changed")
    for row in records.values():
        for path_key, hash_key in (("relative_image_path", "sha256"), ("relative_label_path", "label_sha256")):
            path = checked_file(root, row[path_key], RAW)
            if sha256(path) != row[hash_key]:
                raise ValueError(f"Raw checksum mismatch: {path}")


def protected_test_ids(root, records):
    prior = read_csv(root / LOCKED / "manifest.csv")
    lock = read_json(root / LOCKED / "lock.json")
    test_paths = {row["relative_image_path"] for row in records.values() if row["source_split"] == "test"}
    test_paths.update(row["source_image_path"] for row in prior if row["split"] == "test")
    protected = {image_id for image_id, row in records.items() if row["relative_image_path"] in test_paths}
    protected.update(lock["protected_test_group_DG001"])
    for group in lock["reviewed_scene_groups"]:
        group_ids = {group["retain"], *group["exclude"]}
        if protected & group_ids:
            protected.update(group_ids)
    for candidate in lock["existing_pending_scene_candidates"]:
        if protected.intersection(candidate["linked_approved_ids"]):
            protected.add(candidate["image_id"])
    test_paths.update(row["relative_image_path"] for image_id, row in records.items() if image_id in protected)
    groups = {}
    for match in read_csv(root / DUPLICATES):
        groups.setdefault(match["group_candidate"], set()).update((match["path_a"], match["path_b"]))
    for paths in groups.values():
        if paths & test_paths:
            test_paths.update(paths)
    protected.update(image_id for image_id, row in records.items() if row["relative_image_path"] in test_paths)
    return protected


def decision_label(root, source, decision):
    verdict = decision["verdict"]
    if verdict not in VERDICTS or not decision["reason"].strip():
        raise ValueError(f"Missing verdict or rationale for {source['image_id']}")
    if decision["reviewer"] not in {"codex", "user"} or not decision["reviewed_at"]:
        raise ValueError("A visual decision needs a reviewer and date")
    checked_file(root, decision["evidence_path"], root)
    if verdict == "pending_user" and not decision.get("question", "").strip():
        raise ValueError("Pending decisions need a specific question")
    if verdict == "approved_negative" and decision["reviewer"] != "user":
        raise ValueError("Negative decisions require human confirmation")
    width, height = int(source["width"]), int(source["height"])
    items = decision["regions"]
    if len({item["id"] for item in items}) != len(items):
        raise ValueError("Repeated region ID")
    labels = []
    for item in items:
        category = item["group"]
        if category not in {None, 1, 2, 3, 4, 5, 6} or not item["reason"].strip():
            raise ValueError("Region needs a review group or a reason to reject the source box")
        bounds = item.get("bounds_xyxy_px")
        if bounds is not None:
            left, top, right, bottom = bounds
            if not (0 <= left < right <= width and 0 <= top < bottom <= height):
                raise ValueError("Pixel box outside the source image")
        if category == 1:
            if bounds is None:
                raise ValueError("Group 1 needs an explicit source-space box")
            # Keep exact-edge boxes inside the frame after rounding center/size independently.
            margin = 1e-10
            x1, y1 = max(margin, left / width), max(margin, top / height)
            x2, y2 = min(1 - margin, right / width), min(1 - margin, bottom / height)
            labels.append("0 " + " ".join(f"{value:.12f}" for value in (
                (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1,
            )))
    if verdict == "approved_positive" and not labels:
        raise ValueError("A positive image needs at least one box")
    if verdict.startswith("approved") and any(item["group"] in {4, 5, 6} for item in items):
        raise ValueError("An approved image cannot contain unresolved regions")
    if verdict == "approved_negative" and labels:
        raise ValueError("Negative image cannot contain positive boxes")
    return label_bytes(labels)


def save_review(root, records, decisions, work, *, number_overlays=False):
    labels = {image_id: decision_label(root, records[image_id], value) for image_id, value in decisions.items()}
    ledger = work / "decisions.json"
    previous = None if number_overlays else (read_json(ledger) if ledger.exists() else {})
    rendered, sheets = refresh_numbered_images(root, project_path(root, REVIEW), records, decisions, previous, publish)
    prior = {
        row["item_id"]: row["decision"] for row in read_csv(root / REVIEW.parent / "public_review_001/review_log.csv")
        if row["item_type"] == "image" and row["decision"] != "pending"
    }
    protected = protected_test_ids(root, records)
    report = []
    for image_id, source in records.items():
        verdict = decisions[image_id]["verdict"] if image_id in decisions else "unreviewed"
        label_path = work / "labels" / f"{image_id}.txt"
        if verdict.startswith("approved"):
            publish(label_path, labels[image_id])
        elif label_path.exists():
            label_path.unlink()
        report.append({
            "image_id": image_id, "source_split": source["source_split"],
            "source_image_path": source["relative_image_path"], "source_label_path": source["relative_label_path"],
            "source_sha256": source["sha256"], "source_label_sha256": source["label_sha256"],
            "protected_test_group": image_id in protected, "prior_decision": prior.get(image_id, ""),
            "review_status": verdict, "approved_label_path": (
                label_path.relative_to(root).as_posix() if verdict.startswith("approved") else ""
            ),
        })
    with io.StringIO(newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(report[0]))
        writer.writeheader()
        writer.writerows(report)
        publish(work / "progress.csv", stream.getvalue().encode("utf-8-sig"))
    summary = Counter(row["review_status"] for row in report)
    publish(work / "decisions.json", (json.dumps(decisions, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    write_summary(root, work, summary, decisions)
    print(json.dumps({
        "images": len(report), "protected_test_images": sum(row["protected_test_group"] for row in report),
        "numbered_review_images": rendered, "updated_contact_sheets": sheets, **summary,
    }))


def write_summary(root, work, counts, decisions):
    reused = sum(value.get("origin") == "public_v0" for value in decisions.values())
    pending_by_batch = Counter()
    possible_negatives = 0
    for value in decisions.values():
        if value["verdict"] != "pending_user":
            continue
        if all(region["group"] in {None, 2, 3} for region in value["regions"]):
            possible_negatives += 1
        case = root / value["evidence_path"]
        batch = case.parent / "review.md"
        if batch.is_file() and batch.is_relative_to(root / REVIEW):
            pending_by_batch[batch.relative_to(root / REVIEW).as_posix()] += 1
    lines = [
        "# Tiến độ rà nhãn Policenta v15", "",
        "| Trạng thái | Ảnh |", "|---|---:|",
        f"| Đã chốt dương | {counts['approved_positive']} |",
        f"| Đã xác nhận âm | {counts['approved_negative']} |",
        f"| Chờ người dùng | {counts['pending_user']} |",
        f"| Cách ly | {counts['quarantined']} |",
        f"| Chưa rà lại | {counts['unreviewed']} |",
        f"| **Tổng** | **{counts.total()}** |", "",
        f"Đã đối chiếu và dùng lại {reused} quyết định đã duyệt trong public_v0. "
        f"Đợt này đã rà riêng thêm {len(decisions) - reused} ảnh.", "",
        "[Danh mục 1.045 ảnh](progress.csv) · [Quyết định theo ảnh](decisions.json)", "",
        "## Lô cần xác nhận", "",
        f"{counts['pending_user'] - possible_negatives} ảnh có vùng cần xem lại và "
        f"{possible_negatives} ảnh đề xuất âm tính cần xác nhận.", "",
    ]
    if (work / "scene_candidates.md").is_file():
        section = lines.index("## Lô cần xác nhận")
        lines[section:section] = ["[Các cặp ảnh nghi cùng dãy kệ](scene_candidates.md)", ""]
    for batch, count in sorted(pending_by_batch.items()):
        name = (root / REVIEW / batch).read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
        lines.append(f"- {count} ảnh. [{name}](../{batch})")
    publish(work / "progress.md", ("\n".join(lines) + "\n").encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-raw", action="store_true")
    parser.add_argument("--record", type=Path, help="Merge a reviewed batch JSON keyed by source image ID")
    parser.add_argument("--next", type=int, metavar="COUNT", help="List the next unreviewed source images")
    parser.add_argument("--revise", action="store_true", help="Preserve a prior approved decision when replacing it")
    parser.add_argument("--number-overlays", action="store_true", help="Refresh all active review images with group numbers")
    args = parser.parse_args()
    if args.revise and not args.record:
        parser.error("--revise requires --record")
    if args.next is not None and (args.next < 1 or args.record or args.number_overlays):
        parser.error("--next requires a positive count and cannot be combined with a write action")
    root = configure()
    records = inventory(root)
    if args.check_raw:
        verify_raw(root, records)
    work = project_path(root, WORK)
    path = work / "decisions.json"
    decisions = read_json(path) if path.exists() else {}
    if args.next is not None:
        rows = [row for image_id, row in records.items() if image_id not in decisions]
        splits = {"train": 0, "val": 1, "test": 2}
        rows.sort(key=lambda row: (splits[row["source_split"]], row["image_id"]))
        fields = ("image_id", "source_split", "relative_image_path", "relative_label_path", "notes")
        print(json.dumps([{key: row[key] for key in fields} for row in rows[:args.next]], ensure_ascii=False))
        return
    if args.record:
        incoming = read_json(checked_file(root, args.record, REVIEW))
        for image_id, decision in incoming.items():
            existing = decisions.get(image_id)
            if existing is not None:
                current = {key: value for key, value in existing.items() if key != "revised_from"}
                if current == decision:
                    continue
                if existing["verdict"].startswith("approved") and not args.revise:
                    raise ValueError(f"Existing approved labels need a separately recorded revision: {image_id}")
                decision["revised_from"] = existing
            decisions[image_id] = decision
    (work / "labels").mkdir(parents=True, exist_ok=True)
    save_review(root, records, decisions, work, number_overlays=args.number_overlays)


if __name__ == "__main__":
    main()
