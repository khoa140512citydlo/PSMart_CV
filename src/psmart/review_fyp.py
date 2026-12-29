"""Record FYP v4 source hints and visually reviewed empty-space annotations."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import box_corners, checked_file, label_bytes, read_csv, read_json, sha256, write_json
from .numbered_review_images import draw_numbered_photo
from .review_policenta import DUPLICATES


AUDIT = Path("outputs/audits/fyp_v4_20261204T165933Z_edb8e16b")
RAW = Path("data/raw/public/fyp_v4")
SOURCE = Path("data/provenance/fyp_v4.source.json")
WORK = Path("data/working/label_review/relabel_001/fyp_review")
VERDICTS = {"approved_positive", "pending_user", "negative_candidate", "quarantined"}


def inventory(root):
    rows = read_csv(root / AUDIT / "image_manifest_draft.csv")
    images = {row["image_id"]: row for row in rows}
    if len(images) != len(rows) or Counter(row["source_split"] for row in rows) != {"train": 350, "val": 97, "test": 50}:
        raise ValueError("FYP inventory differs from the audited archive")
    by_hash = defaultdict(list)
    for row in rows:
        by_hash[row["sha256"]].append(row)
    canonical = {}
    for members in by_hash.values():
        if len({(row["source_split"], row["label_sha256"]) for row in members}) != 1:
            raise ValueError("An exact image group has conflicting source labels or splits")
        group_id = min(row["image_id"] for row in members)
        canonical.update((row["image_id"], group_id) for row in members)
    by_path = {row["relative_image_path"]: row["image_id"] for row in rows}
    cross_groups = defaultdict(set)
    protected = set()
    for pair in read_csv(root / DUPLICATES):
        for a, b in (("a", "b"), ("b", "a")):
            if pair[f"source_{a}"] != "fyp_v4" or pair[f"source_{b}"] != "policenta_v15":
                continue
            group_id = canonical[by_path[pair[f"path_{a}"]]]
            cross_groups[group_id].add(pair["group_candidate"])
            if pair[f"split_{b}"] == "test":
                protected.add(group_id)
    return images, canonical, cross_groups, protected


def source_labels(root, images):
    record = read_json(root / SOURCE)["download_record"]
    archive = checked_file(root, record["relative_zip_path"], RAW)
    if sha256(archive) != record["zip_sha256"]:
        raise ValueError("FYP archive has changed")
    boxes = {}
    for key, row in images.items():
        image_path = checked_file(root, row["relative_image_path"], RAW)
        label_path = checked_file(root, row["relative_label_path"], RAW)
        if (sha256(image_path), sha256(label_path)) != (row["sha256"], row["label_sha256"]):
            raise ValueError(f"Source image or label hash changed for {key}")
        labels = label_path.read_text(encoding="utf-8-sig").splitlines()
        label_bytes(labels)
        if not labels or len(labels) != int(row["box_count"]):
            raise ValueError(f"Unexpected source label count for {key}")
        boxes[key] = labels
    return boxes


def review_label(decision, source, source_boxes):
    if decision["verdict"] not in VERDICTS or not decision["reason"].strip():
        raise ValueError(f"Missing decision or observation for {source['image_id']}")
    if decision["verdict"] in {"pending_user", "negative_candidate"} and not decision["question"].strip():
        raise ValueError(f"Missing open question for {source['image_id']}")
    keep = set(decision["keep"])
    if len(keep) != len(decision["keep"]) or not keep <= set(range(1, len(source_boxes) + 1)):
        raise ValueError(f"Invalid source label number for {source['image_id']}")
    width, height = int(source["width"]), int(source["height"])
    labels, regions = [], []
    for index, line in enumerate(source_boxes, 1):
        left, top, right, bottom = box_corners(line)
        if index in keep:
            labels.append(line)
        regions.append({"region_id": f"{index}", "source_line": index,
                        "region_state": "confirmed" if index in keep else "excluded" if decision["verdict"] == "approved_positive" else "open_or_rejected",
                        "left": left * width, "top": top * height, "right": right * width, "bottom": bottom * height})
    for index, (left, top, right, bottom) in enumerate(decision["add"], 1):
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError(f"Invalid corrected coordinates for {source['image_id']}")
        x1, y1 = max(left / width, 1e-10), max(top / height, 1e-10)
        x2, y2 = min(right / width, 1 - 1e-10), min(bottom / height, 1 - 1e-10)
        labels.append("0 " + " ".join(f"{value:.12f}" for value in (
            (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1,
        )))
        regions.append({"region_id": f"N{index}", "source_line": "", "region_state": "confirmed",
                        "left": left, "top": top, "right": right, "bottom": bottom})
    if decision["verdict"] == "approved_positive" and not labels:
        raise ValueError(f"Positive decision has no boxes for {source['image_id']}")
    if decision["verdict"] == "negative_candidate" and labels:
        raise ValueError(f"Negative candidate has boxes for {source['image_id']}")
    return label_bytes(labels), regions


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def review_links(root, images, canonical, previous, held_path, tile_path):
    paths = {"test_links": held_path, "tile_links": tile_path}
    evidence = {}
    for name, path in paths.items():
        past = previous / f"{name}.json" if previous else None
        evidence[name] = read_json(past) if past and past.is_file() else []
        if path:
            evidence[name].extend(read_json(path))
    prior = {row["image_id"]: row for row in read_csv(root / "data/processed/policenta_approved/v002/collection.csv")}
    fyp_known_held = {}
    for link in evidence["test_links"]:
        key, other = link["image_id"], link["policenta_image_id"]
        if key not in images or other not in prior or prior[other]["hold_reason"] != "test_related" or not link["reason"].strip():
            raise ValueError(f"Invalid link to protected Policenta image: {key}")
        checked_file(root, link["fyp_evidence_path"], AUDIT)
        checked_file(root, link["policenta_evidence_path"], "data/processed/policenta_approved/v002/held")
        link.pop("side_by_side_review_path", None)
        fyp_known_held[canonical[key]] = other
    for link in evidence["tile_links"]:
        if (link["image_id_a"] == link["image_id_b"] or not link["reason"].strip()
            or not {link["image_id_a"], link["image_id_b"]} <= images.keys()):
            raise ValueError("Invalid duplicate tile evidence")
        for side in ("a", "b"):
            checked_file(root, link[f"evidence_{side}"], AUDIT)
    return evidence, fyp_known_held


def publish(root, destination, batch_paths, previous, held_path, tile_path):
    if destination.exists():
        raise FileExistsError(destination)
    images, canonical, cross_groups, protected = inventory(root)
    links, new_held = review_links(root, images, canonical, previous, held_path, tile_path)
    protected.update(new_held)
    boxes = source_labels(root, images)
    overlays = {row["image_id"]: (AUDIT / row["overlay"]).as_posix() for row in read_csv(root / AUDIT / "review_queue.csv")}
    if set(overlays) != set(images):
        raise ValueError("Source overlays do not match the inventory")
    decisions = read_json(previous / "decisions.json") if previous else {}
    incoming = set()
    for path in batch_paths:
        for decision in read_json(path):
            key = decision["image_id"]
            if (key in incoming or key not in images or canonical[key] != key
                or images[key]["source_split"] == "test" or key in protected):
                raise ValueError(f"Review needs a unique eligible canonical FYP image: {key}")
            incoming.add(key)
            decisions[key] = decision
    if not decisions:
        raise ValueError("A reviewed batch is required")
    rendered = {key: review_label(decision, images[key], boxes[key]) for key, decision in decisions.items()}
    manifest, region_rows = [], []
    with TemporaryDirectory(prefix="fyp-annotations-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = Path(temporary) / destination.name
        for part in ("source_labels", "labels", "draft_labels", "overlays"):
            (stage / part).mkdir(parents=True)
        for key, row in sorted(images.items()):
            group = canonical[key]
            original_test = row["source_split"] == "test"
            group_decision = None if original_test or group in protected else decisions.get(group)
            state = group_decision["verdict"] if group_decision else "held_source_test" if original_test else "held_with_policenta_test" if group in protected else "source_candidate"
            source_copy = f"source_labels/{key}.txt"
            label_path = evidence = ""
            box_count = 0
            shutil.copyfile(root / row["relative_label_path"], stage / source_copy)
            if group_decision:
                payload, regions = rendered[group]
                box_count = len(payload.splitlines())
                if payload and state != "quarantined":
                    part = "labels" if state == "approved_positive" else "draft_labels"
                    label_path = f"{part}/{key}.txt"
                    (stage / label_path).write_bytes(payload)
                if group == key:
                    active_boxes = [
                        {"id": region["region_id"], "group": 1,
                         "bounds_xyxy_px": [region[axis] for axis in ("left", "top", "right", "bottom")]}
                        for region in regions if region["region_state"] == "confirmed"
                    ]
                    for region in regions:
                        region_rows.append({"canonical_image_id": key, **region})
                    (stage / f"overlays/{key}.jpg").write_bytes(draw_numbered_photo(
                        root / row["relative_image_path"], f"FYP {key[:8]}", active_boxes,
                    ))
                evidence = f"overlays/{group}.jpg"
            manifest.append({
                "image_id": key, "canonical_image_id": group, "source_split": row["source_split"],
                "source_image_path": row["relative_image_path"], "image_sha256": row["sha256"],
                "source_label_path": row["relative_label_path"], "source_label_sha256": row["label_sha256"],
                "source_class": "100- O-O-S", "source_copy": source_copy, "source_box_count": len(boxes[key]),
                "source_overlay_path": overlays[key],
                "review_state": state, "review_method": "visual" if group_decision and group == key else "identical_image_and_label" if group_decision else "",
                "review_note": group_decision["reason"] if group_decision else "",
                "open_question": group_decision["question"] if group_decision else "",
                "review_overlay": evidence, "empty_space_label_path": label_path, "empty_space_box_count": box_count,
                "cross_source_groups": "|".join(sorted(cross_groups[group])),
                "policenta_test_related_image_id": new_held.get(group, ""),
            })
        write_csv(stage / "manifest.csv", manifest)
        if region_rows:
            write_csv(stage / "reviewed_regions.csv", region_rows)
        write_json(stage / "decisions.json", decisions)
        for name, entries in links.items():
            if entries:
                write_json(stage / f"{name}.json", entries)
        counts = Counter(row["review_state"] for row in manifest)
        unique_counts = Counter(row["review_state"] for row in manifest if row["image_id"] == row["canonical_image_id"])
        summary = {
            "files": len(images), "unique_sha256": len(set(canonical.values())), "source_boxes": sum(map(len, boxes.values())),
            "visually_reviewed": len(decisions),
            "approved_unique_boxes": sum(row["empty_space_box_count"] for row in manifest
                                         if row["image_id"] == row["canonical_image_id"] and row["review_state"] == "approved_positive"),
            "states": dict(counts), "unique_states": dict(unique_counts),
        }
        write_json(stage / "summary.json", summary)
        lines = [
            "# Nhãn làm việc FYP v4", "",
            f"Danh mục gồm {summary['files']} ảnh và {summary['source_boxes']} khung nguồn `100- O-O-S`. Có {summary['unique_sha256']} ảnh khác nhau theo SHA-256. Bản sao dùng chung quyết định khi ảnh và nhãn nguồn trùng byte.", "",
            "| Trạng thái | Tệp ảnh | Ảnh theo SHA-256 |", "|---|---:|---:|",
        ]
        descriptions = {
            "approved_positive": "Đã rà toàn ảnh và chốt vùng trống", "pending_user": "Đã rà, còn vùng chưa rõ",
            "negative_candidate": "Đề xuất ảnh âm tính, chờ xác nhận", "quarantined": "Cách ly do chất lượng",
            "source_candidate": "Có khung nguồn, chờ rà theo quy tắc dự án", "held_source_test": "Giữ theo tập test FYP",
            "held_with_policenta_test": "Giữ do có liên hệ với test Policenta",
        }
        for state, description in descriptions.items():
            lines.append(f"| {description} | {counts[state]} | {unique_counts[state]} |")
        lines.extend([
            "", f"Đã xem trực quan {len(decisions)} ảnh. `{summary['approved_unique_boxes']}` khung thuộc các ảnh độc nhất đã chốt.", "",
            "`source_labels/` lưu nhãn nguồn. `labels/` chứa nhãn `empty_space` của ảnh đã chốt hết vùng. `draft_labels/` chứa những khung đã thấy rõ trong ảnh còn phải rà. Ảnh có nhiều mảnh kệ ghép được xem từng mảnh theo phần kệ quan sát được.", "",
            "[Danh mục và đường dẫn ảnh](manifest.csv) · [Từng vùng đã rà](reviewed_regions.csv) · [Nhật ký quyết định](decisions.json) · [Ảnh xem nhãn](overlays) · [Tóm tắt số lượng](summary.json)", "",
        ])
        if links["test_links"]:
            lines.extend(["[Đối chiếu cảnh liên quan test Policenta](test_links.json)", ""])
        if links["tile_links"]:
            lines.extend(["[Các mảnh ghép dùng ảnh cùng cảnh](tile_links.json)", ""])
        (stage / "README.md").write_text("\n".join(lines), encoding="utf-8")
        verify(stage)
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage.rename(destination)
    return summary


def verify(package):
    rows = read_csv(package / "manifest.csv")
    summary = read_json(package / "summary.json")
    if len(rows) != 497 or len({row["image_id"] for row in rows}) != 497:
        raise ValueError("Missing FYP inventory rows")
    image_groups, canonical_rows = {}, {row["image_id"]: row for row in rows if row["image_id"] == row["canonical_image_id"]}
    expected = {"source_labels": set(), "labels": set(), "draft_labels": set()}
    for row in rows:
        canonical = canonical_rows[row["canonical_image_id"]]
        if ((row["image_sha256"], row["source_label_sha256"], row["review_state"]) !=
            (canonical["image_sha256"], canonical["source_label_sha256"], canonical["review_state"])):
            raise ValueError(f"Conflicting decision for duplicate FYP image: {row['image_id']}")
        group = image_groups.setdefault(row["image_sha256"], row["canonical_image_id"])
        if group != row["canonical_image_id"]:
            raise ValueError(f"Exact duplicates assigned to two groups: {row['image_id']}")
        source = checked_file(package, row["source_copy"], "source_labels")
        expected["source_labels"].add(source)
        if sha256(source) != row["source_label_sha256"]:
            raise ValueError(f"Source label bytes changed: {source.name}")
        if row["review_overlay"]:
            checked_file(package, row["review_overlay"], "overlays")
        path = row["empty_space_label_path"]
        approved = row["review_state"] == "approved_positive"
        if path and row["review_state"] not in {"approved_positive", "pending_user"}:
            raise ValueError(f"Unexpected label for review state {row['review_state']}")
        folder = "labels" if approved else "draft_labels"
        if path:
            label = checked_file(package, path, folder)
            expected[folder].add(label)
            lines = label.read_text(encoding="ascii").splitlines()
            if len(lines) != int(row["empty_space_box_count"]) or label_bytes(lines) != label.read_bytes():
                raise ValueError(f"Incorrect empty-space label: {label.name}")
        elif approved:
            raise ValueError(f"Missing approved label for {row['image_id']}")
    if any(set((package / folder).glob("*.txt")) != files for folder, files in expected.items()):
        raise ValueError("Unexpected label files in the FYP working snapshot")
    if (Counter(row["review_state"] for row in rows) != summary["states"]
        or Counter(row["review_state"] for row in canonical_rows.values()) != summary["unique_states"]
        or len(image_groups) != summary["unique_sha256"]):
        raise ValueError("Review counts differ from the manifest")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="001")
    parser.add_argument("--record", type=Path, nargs="+")
    parser.add_argument("--hold-evidence", type=Path)
    parser.add_argument("--tile-evidence", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{3}", args.version) or args.version == "000":
        parser.error("--version must be between 001 and 999")
    if args.verify == bool(args.record):
        parser.error("choose either --verify or --record")
    root = configure()
    package = project_path(root, WORK / f"annotations_{args.version}")
    if args.verify:
        summary = verify(package)
    else:
        previous = package.with_name(f"annotations_{int(args.version)-1:03d}") if args.version != "001" else None
        if previous:
            verify(previous)
        batch_paths = [checked_file(root, path, root) for path in args.record]
        held_path = checked_file(root, args.hold_evidence, root) if args.hold_evidence else None
        tile_path = checked_file(root, args.tile_evidence, root) if args.tile_evidence else None
        summary = publish(root, package, batch_paths, previous, held_path, tile_path)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
