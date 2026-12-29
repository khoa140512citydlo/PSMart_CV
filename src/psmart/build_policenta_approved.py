"""Publish and verify versioned releases of all fully reviewed Policenta images."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_reviewed import APPROVED, REFERENCE, SOURCE, reference_test
from .build_public_v0 import checked_file, label_bytes, read_csv, read_json, sha256, validate_splits, verify_package, write_json
from .review_policenta import DUPLICATES, RAW, WORK, decision_label, inventory, protected_test_ids, verify_raw


FAMILY = Path("data/processed/policenta_approved")
FIRST_ANNOTATIONS = WORK / "train_val_annotations_003"
PRIOR_SELECTION = Path("data/processed/policenta_reviewed_v1/selection.json")
SPLIT_POLICY = "grouped_source_validation_priority"


def write_csv(path, rows, fields):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def group_policy(root, records, audit_path, scene_path):
    audit = read_json(audit_path)
    prior = read_json(root / PRIOR_SELECTION)
    scenes = {tuple(sorted((row["a"], row["b"]))): row["visual_result"] for row in read_csv(scene_path)}
    protected = protected_test_ids(root, records) | set(prior["test_related_ids"])
    for group in audit["combined_candidate_graph"]["test_linked_components"]:
        protected.update(group)

    edges = defaultdict(set)

    def link(left, right, reason):
        if left not in records or right not in records:
            raise ValueError(f"Unknown image in grouping evidence: {left}, {right}")
        if left != right:
            edges[tuple(sorted((left, right)))].add(reason)

    for row in audit["development_phash"]["pairs"]:
        pair = tuple(sorted((row["a"], row["b"])))
        verdict = scenes.get(pair)
        if verdict == "different_scene" or (row["previously_distinct"] and verdict is None):
            continue
        link(*pair, verdict or "phash_candidate")
    for row in audit["protected_phash"]["links"]:
        link(row["a"], row["b"], "protected_test_phash_candidate")
    for group in prior["groups"]:
        for row in group["links"]:
            link(row["a"], row["b"], row["method"])
    for row in audit["prior_selection"]["supplemental_recorded_edges_outside_v1_selection"]:
        for origin in row["from"]:
            link(row["a"], row["b"], origin)
    # Group original audit matches involving two Policenta files, including same-split matches.
    by_path = {row["relative_image_path"]: key for key, row in records.items()}
    for row in read_csv(root / DUPLICATES):
        left, right = by_path.get(row["path_a"]), by_path.get(row["path_b"])
        if left and right and scenes.get(tuple(sorted((left, right)))) != "different_scene":
            link(left, right, f"source_audit:{row['group_candidate']}")
    by_hash = {}
    for key, row in records.items():
        digest = row["sha256"]
        link(key, by_hash.setdefault(digest, key), "exact_sha256")

    neighbors = defaultdict(set)
    for left, right in edges:
        neighbors[left].add(right)
        neighbors[right].add(left)
    membership = {}
    for key in sorted(records):
        if key in membership:
            continue
        members, frontier = set(), {key}
        while frontier:
            member = frontier.pop()
            members.add(member)
            frontier.update(neighbors[member] - members)
        group_id = f"PCA-{key}"
        test_link = bool(members & protected)
        has_val = any(records[member]["source_split"] == "val" for member in members)
        assignment = "held" if test_link else "val" if has_val else "train"
        membership.update(dict.fromkeys(members, (group_id, assignment)))
    return membership, [
        {"image_id_a": a, "image_id_b": b, "evidence": "|".join(sorted(reasons))}
        for (a, b), reasons in sorted(edges.items())
    ]


def load_signoff(root, path):
    record = read_json(checked_file(root, path, "data/manifests"))
    manifest = checked_file(root, record["manifest"], WORK)
    if sha256(manifest) != record["manifest_sha256"] or record["reviewer"] != "user" or (
        record["label_policy"] != "reviewed_then_working_then_source_void"
    ):
        raise ValueError("Invalid bulk approval record or scope")
    scoped = [row["image_id"] for row in read_csv(manifest) if row["state"] != "held_with_test"]
    if len(scoped) != len(set(scoped)) or len(scoped) != record["approved_images"]:
        raise ValueError("Bulk approval image count does not match its scope")
    return record, set(scoped), manifest


def selected_label(root, entry, source, decision, annotations, signoff):
    state = entry["state"]
    if state in APPROVED:
        label = checked_file(root, entry["approved_label_path"], annotations / "approved_labels")
        origin = "reviewed"
    elif not signoff:
        raise ValueError(f"Missing approval for {entry['image_id']}")
    elif entry["draft_label_path"]:
        label = checked_file(root, entry["draft_label_path"], annotations / "draft_labels")
        origin = "working_label"
    elif state == "negative_candidate":
        if (decision_label(root, source, decision) != b"" or any(region["group"] in {4, 5, 6} for region in decision["regions"])):
            raise ValueError(f"Negative candidate still has positive or unresolved regions: {entry['image_id']}")
        return [], None, "accepted_negative_candidate"
    else:
        label = checked_file(root, entry["source_label_path"], RAW)
        boxes = [row.strip() for row in label.read_text(encoding="utf-8-sig").splitlines() if row.strip()]
        label_bytes(boxes)
        return boxes, label, "source_void"

    label_data = label.read_bytes()
    boxes = label_data.decode("ascii").splitlines()
    if (label_data != decision_label(root, source, decision) or label_data != label_bytes(boxes)
        or len(boxes) != int(entry["positive_region_count"])):
        raise ValueError(f"Invalid working label for {entry['image_id']}")
    return boxes, label, origin


def packaged_row(root, entry, source, decision, annotations, group, split, hold_reason, signoff):
    image_id = entry["image_id"]
    reviewed = entry["state"] in APPROVED
    if reviewed and (decision["verdict"] != entry["state"] or entry["draft_label_path"]):
        raise ValueError(f"Manifest and review decision disagree for {image_id}")
    image = checked_file(root, entry["source_image_path"], RAW)
    if (entry["source_image_path"], entry["source_label_path"], entry["image_sha256"], entry["source_label_sha256"]) != (
        source["relative_image_path"], source["relative_label_path"], source["sha256"], source["label_sha256"]
    ):
        raise ValueError(f"Source provenance mismatch for {image_id}")
    boxes, label, origin = selected_label(root, entry, source, decision, annotations, signoff)
    locations = (f"held/images/{image_id}.jpg", f"held/labels/{image_id}.txt") if split == "held" else (
        f"images/{split}/{image_id}.jpg", f"labels/{split}/{image_id}.txt"
    )
    label_hash = hashlib.sha256(label_bytes(boxes)).hexdigest()
    approval = decision if reviewed else signoff
    reason = decision["reason"] if reviewed else f"{signoff['statement']} Trạng thái trước đó: {entry['state']}."
    return {
        "image_id": image_id, "source": "policenta_v15", "source_version": "15",
        "original_filename": image.name, "sha256": source["sha256"], "group_id": group,
        "source_split": entry["source_split"], "split": split,
        "label_status": "reviewed_positive" if boxes else "reviewed_negative",
        "width": source["width"], "height": source["height"], "box_count": str(len(boxes)),
        "image_path": locations[0], "label_path": locations[1],
        "source_image_path": entry["source_image_path"], "source_label_path": entry["source_label_path"],
        "source_label_sha256": source["label_sha256"], "reviewed_label_path": label.relative_to(root).as_posix() if label else "",
        "reviewed_label_sha256": sha256(label) if label else "", "label_sha256": label_hash, "label_rows": json.dumps(boxes),
        "decision": ("relabel" if boxes else "confirm_negative") if reviewed else f"accept_{origin}",
        "reviewer": approval["reviewer"], "reviewed_at": approval["reviewed_at"], "review_reason": reason,
        "review_evidence_path": decision["evidence_path"], "hold_reason": hold_reason,
        "label_origin": origin, "prior_review_state": entry["state"],
    }


def verify(root, package, destination):
    from PIL import Image

    version = f"{FAMILY.name}/{destination.name}"
    lock = read_json(package / "lock.json")
    if lock["split_policy"] != SPLIT_POLICY:
        raise ValueError("Unexpected split policy")
    verify_package(package, destination, lock, dataset_version=version, decode_test=False, grouped=True)
    records = read_csv(package / "manifest.csv")
    test = reference_test(root)
    if ([row for row in records if row["split"] == "test"] != test or
        sha256(root / REFERENCE / "lock.json") != lock["reference_lock_sha256"]):
        raise ValueError("Reference test membership or lock changed")

    collection = read_csv(package / "collection.csv")
    seen = {row["image_id"] for row in collection}
    if len(seen) != len(collection) or len(seen) != lock["approved_development_images"]:
        raise ValueError("Unexpected approval collection membership")
    if lock.get("user_signoff_path"):
        path = checked_file(root, lock["user_signoff_path"], "data/manifests")
        _, scoped, _ = load_signoff(root, path)
        if (sha256(path) != lock["input_sha256"][lock["user_signoff_path"]] or not scoped <= seen
            or dict(Counter(row["label_origin"] for row in collection)) != lock["label_origins"]):
            raise ValueError("The collection must include the entire signed-off scope with label provenance")
    columns = list(test[0])
    if [{column: row[column] for column in columns} for row in collection if row["split"] != "held"] != records[:-len(test)]:
        raise ValueError("Collection and training manifest disagree")
    holds = [row for row in collection if row["split"] == "held"]
    if dict(Counter(row["hold_reason"] for row in holds)) != lock["held_reasons"]:
        raise ValueError("Held image counts differ from the lock")
    expected = set()
    for row in holds:
        image = checked_file(package, row["image_path"], "held/images")
        label = checked_file(package, row["label_path"], "held/labels")
        if image.stem != row["image_id"] or label.stem != row["image_id"]:
            raise ValueError(f"Held image and label ID mismatch: {row['image_id']}")
        boxes = json.loads(row["label_rows"])
        if ((sha256(image), sha256(label)) != (row["sha256"], row["label_sha256"])
            or label.read_bytes() != label_bytes(boxes) or len(boxes) != int(row["box_count"])
            or row["label_status"] != ("reviewed_positive" if boxes else "reviewed_negative")):
            raise ValueError(f"Held file verification failed: {row['image_id']}")
        with Image.open(image) as photo:
            photo.load()
            if photo.size != (int(row["width"]), int(row["height"])) or photo.format != "JPEG":
                raise ValueError(f"Unexpected held image format: {image}")
        expected.update((image, label))
    if expected != set((package / "held").glob("*/*")):
        raise ValueError("Unexpected files in held directories")
    return lock


def write_card(path, lock, destination):
    lines = [
        "# Policenta v15 đã chốt nhãn", "",
        f"Phiên bản `{lock['dataset_version']}` thu thập đủ {lock['approved_development_images']} ảnh phát triển đã chốt nhãn theo danh mục và kế thừa 20 ảnh kiểm thử. Ảnh giữ riêng có đủ cặp ảnh và nhãn trong `held/`.", "",
        "| Tập | Ảnh | Dương | Âm | Khung | Nhóm |", "|---|---:|---:|---:|---:|---:|",
    ]
    for split, counts in lock["splits"].items():
        lines.append(f"| {split} | {counts['images']} | {counts['positive']} | {counts['negative']} | {counts['boxes']} | {lock['group_counts'][split]} |")
    if lock.get("user_signoff_path"):
        origins = lock["label_origins"]
        lines.extend([
            "", "## Nguồn nhãn trong bản này", "",
            f"Người dùng chốt toàn bộ danh mục 930 ảnh. Bản này dùng {origins.get('reviewed', 0)} nhãn đã duyệt từng ảnh, "
            f"{origins.get('working_label', 0)} nhãn làm việc đã có, {origins.get('accepted_negative_candidate', 0)} "
            f"đề xuất âm tính được chốt theo lô và {origins.get('source_void', 0)} nhãn `Void` lấy từ bản xuất khi chưa có nhãn làm việc. "
            "Cột `label_origin` ghi nguồn của từng nhãn. Lượt đóng gói xác minh định dạng và tính toàn vẹn của tệp.",
        ])
    lines.extend([
        "",
        f"Giữ riêng {sum(lock['held_reasons'].values())} ảnh. `test_related` ghi liên kết đã biết hoặc nghi cùng cảnh với test. `exact_duplicate` ghi bản sao trùng byte của một đại diện.", "",
        "Mỗi nhóm phát triển dùng chung một split. Nhóm có ảnh nguồn validation ưu tiên vào validation. Các ảnh còn lại giữ split nguồn nếu nhóm cho phép. Đây là cách chia theo nhóm của dự án. Cột `source_split` truy lại split của bản xuất. Số nhóm dựa trên bằng chứng đã rà và ứng viên gần trùng đang theo dõi.", "",
        "Nhãn định dạng YOLO, lớp 0 `empty_space`. Ảnh âm tính đã xác nhận dùng tệp TXT rỗng. Bộ 20 ảnh test và nhãn giữ nguyên byte từ `public_v0`.", "",
        f"Ảnh gốc do Policenta công bố theo CC BY 4.0. Dự án đã rà và sửa nhãn. [Policenta v15]({lock['source_url']}) · [Giấy phép CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)", "",
        "## Sử dụng và bổ sung", "",
        "Dùng `data.yaml` hoặc `manifest.csv` của cùng một phiên bản khóa cho cả ba mô hình. Khi có thêm ảnh Policenta được duyệt, xuất lại từ danh mục nhãn làm việc đầy đủ vào phiên bản kế tiếp trong thư mục `policenta_approved`.", "",
        "```powershell",
        f"& '.\\scripts\\project-python.ps1' -B -m src.psmart.build_policenta_approved --version {destination.name} --verify",
        "```", "",
        "[YAML cho huấn luyện](data.yaml) · [Manifest train, validation, test](manifest.csv) · [Danh mục toàn bộ ảnh đã chốt nhãn](collection.csv) · [Liên kết theo nhóm](group_links.csv) · [Tệp khóa](lock.json)", "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def freeze(root, destination, annotations, signoff_path=None):
    import yaml

    if destination.exists():
        raise FileExistsError(f"Dataset version already exists: {destination}")
    if not annotations.is_relative_to(root / WORK):
        raise ValueError("Annotations must be a versioned Policenta review under the project's review directory")
    records = inventory(root)
    manifest = checked_file(root, annotations / "manifest.csv", annotations)
    ledger = checked_file(root, annotations / "decisions.json", annotations)
    # The first audit covers the entire original Policenta source, including images reviewed later.
    audit_files = ("full_scope_group_audit.json", "scene_review_pairs.csv")
    audit_dir = annotations if all((annotations / name).is_file() for name in audit_files) else root / FIRST_ANNOTATIONS
    audit, scene = (checked_file(root, audit_dir / name, audit_dir) for name in audit_files)
    entries = read_csv(manifest)
    if (len(entries) != len({row["image_id"] for row in entries}) or
        {row["image_id"]: row["source_split"] for row in entries} != {
            key: row["source_split"] for key, row in records.items() if row["source_split"] in {"train", "val"}
        }):
        raise ValueError("The working manifest must cover the whole Policenta train and validation inventory")
    approved = [row for row in entries if row["state"] in APPROVED]
    decisions = read_json(ledger)
    if {row["image_id"] for row in approved} != {
        key for key, decision in decisions.items() if decision["verdict"] in APPROVED
    }:
        raise ValueError("The manifest must include every approved image from the review ledger")
    members, edges = group_policy(root, records, audit, scene)
    verify_raw(root, records)
    version_number = int(destination.name[1:])
    previous_path = destination.with_name(f"v{version_number - 1:03d}")
    if version_number > 1:
        previous_lock = verify(root, previous_path, previous_path)
        if signoff_path is None and previous_lock.get("user_signoff_path"):
            signoff_path = root / previous_lock["user_signoff_path"]
    test = reference_test(root)
    inputs = [manifest, ledger, audit, scene, root / PRIOR_SELECTION, root / DUPLICATES,
              root / SOURCE, root / REFERENCE / "lock.json"]
    if version_number > 1:
        inputs.append(previous_path / "lock.json")
    signoff, scoped = None, set()
    if signoff_path is not None:
        signoff, scoped, signed_manifest = load_signoff(root, signoff_path)
        inputs.extend((signoff_path, signed_manifest))
        if not scoped <= set(decisions):
            raise ValueError("The working snapshot is missing decisions for the bulk-approved scope")
    input_hashes = {path.relative_to(root).as_posix(): sha256(path) for path in inputs}

    selected = [entry for entry in entries if entry["state"] in APPROVED or entry["image_id"] in scoped]
    # Preserve each authorized image and label even when its group must stay outside train and validation.
    collection, seen = [], {row["sha256"] for row in test}
    for entry in sorted(selected, key=lambda row: row["image_id"]):
        key = entry["image_id"]
        source = records[key]
        group, split = members[key]
        reason = "test_related" if split == "held" else ""
        if not reason and source["sha256"] in seen:
            split, reason = "held", "exact_duplicate"
        if not reason:
            seen.add(source["sha256"])
        collection.append(packaged_row(root, entry, source, decisions[key], annotations, group, split, reason, signoff))

    fields = list(test[0])
    active = [{field: row[field] for field in fields} for row in collection if row["split"] != "held"] + test
    counts = validate_splits(active, grouped=True)
    source_info = read_json(root / SOURCE)
    version = f"{FAMILY.name}/{destination.name}"
    with TemporaryDirectory(prefix="policenta-approved-", dir=project_path(root, ".cache/tmp")) as staging:
        stage = Path(staging) / destination.name
        for row in collection + test:
            for kind in ("image", "label"):
                filepath = stage / row[f"{kind}_path"]
                filepath.parent.mkdir(parents=True, exist_ok=True)
                if row["split"] == "test":
                    shutil.copyfile(root / REFERENCE / row[f"{kind}_path"], filepath)
                elif kind == "image":
                    shutil.copyfile(root / row["source_image_path"], filepath)
                else:
                    filepath.write_bytes(label_bytes(json.loads(row["label_rows"])))
        write_csv(stage / "manifest.csv", active, fields)
        write_csv(stage / "collection.csv", collection, fields + ["hold_reason", "label_origin", "prior_review_state"])
        write_csv(stage / "group_links.csv", edges, ["image_id_a", "image_id_b", "evidence"])
        config = {"path": destination.as_posix(), **{split: f"images/{split}" for split in counts},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8", newline="\n")
        lock = {
            "schema_version": 1, "dataset_version": version, "status": "locked",
            "split_policy": SPLIT_POLICY, "source_id": source_info["source_id"],
            "source_url": source_info["version_url"], "license_declared_in_export": source_info["license_as_listed"],
            "approved_development_images": len(collection), "splits": counts,
            "group_counts": {split: len({row["group_id"] or row["image_id"] for row in active if row["split"] == split}) for split in counts},
            "source_split_changes": sum(row["split"] in {"train", "val"} and row["split"] != row["source_split"] for row in collection),
            "held_reasons": dict(Counter(row["hold_reason"] for row in collection if row["split"] == "held")),
            "reference_lock_sha256": input_hashes[(REFERENCE / "lock.json").as_posix()], "input_sha256": input_hashes,
        }
        if signoff_path is not None:
            lock["user_signoff_path"] = signoff_path.relative_to(root).as_posix()
            lock["label_origins"] = dict(Counter(row["label_origin"] for row in collection))
        write_card(stage / "dataset_card.md", lock, destination)
        lock["metadata_sha256"] = {file.name: sha256(file) for file in sorted(stage.iterdir()) if file.is_file()}
        write_json(stage / "lock.json", lock)
        verify(root, stage, destination)
        if any(sha256(root / path) != digest for path, digest in input_hashes.items()):
            raise ValueError("Dataset inputs changed during packaging")
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="v001")
    parser.add_argument("--annotations", type=Path, help="Directory of a complete reviewed working snapshot")
    parser.add_argument("--signoff", type=Path, help="Recorded user approval of an exact working manifest scope")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"v[0-9]{3}", args.version) or args.version == "v000":
        parser.error("--version must be between v001 and v999")
    if not args.verify and args.version != "v001" and args.annotations is None:
        parser.error("a later version requires --annotations pointing to the current working snapshot")
    root = configure()
    destination = project_path(root, FAMILY / args.version)
    annotations = project_path(root, args.annotations or FIRST_ANNOTATIONS)
    signoff = project_path(root, args.signoff) if args.signoff else None
    lock = verify(root, destination, destination) if args.verify else freeze(root, destination, annotations, signoff)
    print(json.dumps({key: lock[key] for key in ("dataset_version", "approved_development_images", "splits",
                                                 "group_counts", "source_split_changes", "held_reasons")}))


if __name__ == "__main__":
    main()
