"""Prepare blind public shelf reviews and freeze a paired train-label experiment."""

from collections import Counter, defaultdict
import csv
from hashlib import sha256 as digest
import json
from math import isfinite
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import project_path
from .build_public_v0 import box_corners, checked_file, label_bytes, read_csv, read_json, sha256, write_json
from .build_public_v5 import verify_v5


DATASET = "data/processed/public_v5"
REVIEW = "data/working/label_review/public_v5_gap_review_v1"
PAIR = "data/processed/public_v5_gap_ab_v1"
ROLES = ("val_tune", "val_audit", "train")
ALLOWED_SOURCES = {"policenta_v15", "fyp_v4", "retail_shelf_v2"}
STATUS = {"reviewed_positive", "reviewed_negative", "hold"}


def write_csv(path, rows, fields=None):
    fields = fields or list(dict.fromkeys(field for row in rows for field in row))
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def public_source(root, *, verify=False):
    dataset = project_path(root, DATASET)
    if verify:
        verify_v5(dataset, dataset)
    manifest = dataset / "manifest.csv"
    lock = dataset / "lock.json"
    manifest_hash = sha256(manifest)
    metadata = read_json(lock)
    if metadata["status"] != "locked" or metadata["files_sha256"]["manifest.csv"] != manifest_hash:
        raise ValueError("public_v5 manifest differs from its lock")
    rows = read_csv(manifest)
    if any(row["source"] not in ALLOWED_SOURCES for row in rows):
        raise ValueError("Unexpected source in the public experiment")
    return dataset, rows, {"dataset": DATASET, "manifest_sha256": manifest_hash, "lock_sha256": sha256(lock)}


def _copy_checked(source, destination, expected):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if sha256(destination) != expected:
        raise ValueError(f"Copied file differs from the manifest: {source}")


def _viewer_html(root, sample, quotas, sample_id):
    items = []
    for row in sample:
        role, stratum = row["role"], row["stratum"]
        priority = "reserve" if int(row["priority"]) > quotas[role][stratum] else "primary"
        item = {key: row[key] for key in ("image_id", "code", "role", "source")}
        item.update(image=f"images/{row['code']}.jpg", width=int(row["width"]), height=int(row["height"]),
                    priority=priority, old_boxes=[box_corners(label) for label in json.loads(row["label_rows"])])
        items.append(item)
    items.sort(key=lambda item: (item["priority"] == "reserve", ROLES.index(item["role"]), item["code"]))
    template = project_path(root, "templates/gap_review.html").read_text(encoding="utf-8")
    marker = "/*__REVIEW_DATA__*/"
    if template.count(marker) != 1:
        raise ValueError("Review HTML requires one data marker")
    payload = json.dumps({"review_id": sample_id, "items": items}, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace(marker, payload)


def prepare(root):
    from .gap_sampling import sample_public

    dataset, rows, provenance = public_source(root, verify=True)
    destination = project_path(root, REVIEW)
    if destination.exists():
        raise ValueError(f"Review package already exists: {destination}")
    eligible, selections, holds, evidence = sample_public(root, rows)
    by_id = {row["image_id"]: row for row in eligible}
    sample = []
    for number, selection in enumerate(selections, 1):
        row = by_id[selection["image_id"]]
        sample.append({**row, **selection, "code": f"G{number:03d}"})
    sample_id = digest(json.dumps([provenance, selections], sort_keys=True).encode()).hexdigest()
    with TemporaryDirectory(prefix="gap_review_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "package"
        stage.mkdir()
        write_csv(stage / "eligible.csv", eligible)
        write_csv(stage / "sample.csv", sample)
        write_csv(stage / "held.csv", holds, ["image_id", "reason", "audit_group", "source_split", "split"])
        write_json(stage / "group_audit.json", evidence)
        for row in sample:
            relative = f"images/{row['code']}.jpg"
            _copy_checked(checked_file(dataset, row["image_path"], "images"), stage / relative, row["sha256"])
        (stage / "review.html").write_text(_viewer_html(root, sample, evidence["quotas"], sample_id), encoding="utf-8")
        keys = ("sample.csv", "eligible.csv", "held.csv", "group_audit.json")
        lock = {
            **provenance, "review_id": sample_id, "seed": 42, "quotas": evidence["quotas"],
            "files_sha256": {key: sha256(stage / key) for key in keys},
        }
        write_json(stage / "review_lock.json", lock)
        stage.rename(destination)
    return destination


def refresh_viewer(root):
    _, _, sample, _, lock = _load_review(root)
    directory = project_path(root, REVIEW)
    target = directory / "review.html"
    with TemporaryDirectory(prefix="viewer_", dir=directory) as temporary:
        staged = Path(temporary) / target.name
        staged.write_text(_viewer_html(root, sample, lock["quotas"], lock["review_id"]), encoding="utf-8")
        staged.replace(target)
    return target


def _load_review(root, *, verify=False):
    package = project_path(root, REVIEW)
    lock = read_json(package / "review_lock.json")
    dataset, source_rows, provenance = public_source(root, verify=verify)
    if any(lock[key] != value for key, value in provenance.items()):
        raise ValueError("The review does not belong to this locked public_v5 dataset")
    for key, expected in lock["files_sha256"].items():
        if sha256(checked_file(package, key, package)) != expected:
            raise ValueError(f"Review plan changed: {key}")
    return dataset, source_rows, read_csv(package / "sample.csv"), read_csv(package / "eligible.csv"), lock


def _encode_box(box):
    if not isinstance(box, list) or len(box) != 4 or any(
        type(value) not in (float, int) or not isfinite(value) for value in box
    ):
        raise ValueError("Expected four finite normalized box coordinates")
    left, top, right, bottom = box
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError("Box outside the image or has zero area")
    row = "0 " + " ".join(f"{value:.12f}" for value in (
        (left + right) / 2, (top + bottom) / 2, right - left, bottom - top,
    ))
    try:
        box_corners(row)
    except ValueError:
        # Keep a box touching an image edge valid after converting to rounded YOLO values.
        cx, cy = (left + right) / 2, (top + bottom) / 2
        row = f"0 {cx:.12f} {cy:.12f} {right - left - 1e-10:.12f} {bottom - top - 1e-10:.12f}"
        box_corners(row)
    return row


def review_decisions(root, path, sample, review_id):
    payload = read_json(project_path(root, path))
    if payload["review_id"] != review_id or not isinstance(payload["decisions"], list):
        raise ValueError("Decision file belongs to a different review package")
    known = {row["image_id"] for row in sample}
    by_id = {}
    for record in payload["decisions"]:
        key, status, boxes = record["image_id"], record["status"], record["boxes"]
        if key not in known or key in by_id or status not in STATUS or not isinstance(boxes, list):
            raise ValueError(f"Unknown, repeated or invalid review decision: {key}")
        if bool(boxes) != (status == "reviewed_positive"):
            raise ValueError(f"Boxes must agree with the reviewed image status: {key}")
        fields = {}
        for field in ("reviewer", "reason"):
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Review of {key} needs {field}")
            fields[field] = value.strip()
        rows = [_encode_box(box) for box in boxes]
        label_bytes(rows)
        by_id[key] = {**fields, "status": status, "rows": rows}
    return by_id


def choose_reviewed(sample, decisions, quotas, roles=ROLES):
    slots = defaultdict(list)
    for row in sample:
        slots[row["role"], row["stratum"]].append(row)
    chosen = []
    for role in roles:
        for stratum, target in quotas[role].items():
            members = slots[role, stratum]
            accepted = []
            for row in sorted(members, key=lambda item: int(item["priority"])):
                decision = decisions.get(row["image_id"])
                if decision is None:
                    raise ValueError(f"Review pending: {row['code']} ({role}/{stratum}); precedes its reserves")
                if decision["status"] == "hold":
                    continue
                # A change of polarity can be legitimate. Include it and report the observed stratum.
                accepted.append(row)
                if len(accepted) == target:
                    break
            if len(accepted) != target:
                raise ValueError(f"Not enough reviewed images for {role}/{stratum}: {len(accepted)}/{target}")
            chosen.extend(accepted)
    return chosen


def _label_change(row, decision):
    labels = decision["rows"]
    return {
        **row, "label_rows": json.dumps(labels), "box_count": str(len(labels)),
        "label_sha256": digest(label_bytes(labels)).hexdigest(),
        "label_status": decision["status"], "reviewer": decision["reviewer"],
        "review_reason": decision["reason"], "label_origin": "public_gap_review_v1",
    }


def _ensure_classes(rows, task):
    boxes = [int(row["box_count"]) for row in rows]
    if not boxes or not any(boxes) or all(boxes):
        raise ValueError(f"{task} needs both positive and confirmed negative photos")


def freeze(root, decisions_path):
    dataset, _, sample, eligible, lock = _load_review(root, verify=True)
    decisions = review_decisions(root, decisions_path, sample, lock["review_id"])
    chosen = choose_reviewed(sample, decisions, lock["quotas"])
    selected = {row["image_id"]: row for row in chosen}
    held = {key for key, item in decisions.items() if item["status"] == "hold"}
    evaluation = [row for row in chosen if row["role"] != "train"]
    # Batch-admitted empty labels do not count as human-confirmed negatives for a new run.
    unresolved_empty = {
        row["image_id"] for row in eligible if row["split"] == "train" and row["box_count"] == "0"
        and (row["decision"] != "confirm_negative" or row.get("reviewer") != "user")
        and decisions.get(row["image_id"], {}).get("status") != "reviewed_negative"
    }
    train = [row for row in eligible if row["split"] == "train" and row["image_id"] not in (held | unresolved_empty)]
    for role in ("val_tune", "val_audit"):
        _ensure_classes([_label_change(row, decisions[row["image_id"]])
                         for row in evaluation if row["role"] == role], role)
    pair = project_path(root, PAIR)
    if pair.exists():
        raise ValueError(f"Paired dataset already exists: {pair}")
    with TemporaryDirectory(prefix="gap_pair_", dir=pair.parent) as temporary:
        stage = Path(temporary) / "package"
        stage.mkdir()
        bundles = {}
        for arm in ("a", "b"):
            folder = stage / arm
            folder.mkdir()
            result = []
            for original in train + evaluation:
                key = original["image_id"]
                role = "train" if original["split"] == "train" else original["role"]
                reviewed = (arm == "b" and key in selected) or role != "train"
                row = _label_change(original, decisions[key]) if reviewed else dict(original)
                split = {"train": "train", "val_tune": "val", "val_audit": "audit"}[role]
                row.update(parent_split=original["split"], group_id=original["audit_group"], split=split,
                           review_role=role, image_path=f"images/{split}/{key}.jpg", label_path=f"labels/{split}/{key}.txt")
                _copy_checked(checked_file(dataset, original["image_path"], "images"), folder / row["image_path"], row["sha256"])
                target = folder / row["label_path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                if reviewed:
                    target.write_bytes(label_bytes(decisions[key]["rows"]))
                else:
                    _copy_checked(checked_file(dataset, original["label_path"], "labels"), target, row["label_sha256"])
                result.append(row)
            _ensure_classes([row for row in result if row["split"] == "train"], f"train/{arm}")
            write_csv(folder / "manifest.csv", result)
            bundles[arm] = {"manifest_sha256": sha256(folder / "manifest.csv"),
                            "counts": dict(Counter(row["split"] for row in result))}
        write_csv(stage / "reviewed_sample.csv", [{**row, **decisions[row["image_id"]]} for row in chosen])
        ledger = project_path(root, decisions_path)
        shutil.copyfile(ledger, stage / "signed_decisions.json")
        held_train = {row["image_id"] for row in eligible if row["split"] == "train"} & held
        write_json(stage / "lock.json", {
            "status": "locked", "purpose": "public_gap_train_labels_ab", "dataset": DATASET,
            "source_manifest_sha256": lock["manifest_sha256"], "source_lock_sha256": lock["lock_sha256"],
            "review_id": lock["review_id"], "review_sha256": sha256(stage / "signed_decisions.json"),
            "reviewed_sample_sha256": sha256(stage / "reviewed_sample.csv"),
            "held_train_review": sorted(held_train), "held_unconfirmed_empty": sorted(unresolved_empty),
            "bundles": bundles,
        })
        _verify_pair(stage)
        stage.rename(pair)
    return pair


def _verify_pair(pair, *, deep=True):
    lock = read_json(pair / "lock.json")
    if lock["status"] != "locked" or lock["purpose"] != "public_gap_train_labels_ab":
        raise ValueError("Expected a locked train-label pair")
    if (sha256(pair / "signed_decisions.json") != lock["review_sha256"]
            or sha256(pair / "reviewed_sample.csv") != lock["reviewed_sample_sha256"]):
        raise ValueError("Review ledger no longer agrees with the A/B lock")
    by_arm = {}
    for arm in ("a", "b"):
        folder = project_path(pair, arm)
        manifest = checked_file(folder, "manifest.csv", folder)
        if sha256(manifest) != lock["bundles"][arm]["manifest_sha256"]:
            raise ValueError(f"Manifest changed in arm {arm}")
        rows = read_csv(manifest)
        groups = defaultdict(set)
        for row in rows:
            if (row["source"] not in ALLOWED_SOURCES or row["split"] not in {"train", "val", "audit"}
                    or not row["group_id"]):
                raise ValueError("Unexpected source, split or missing group in paired manifest")
            groups[row["group_id"]].add(row["split"])
            if deep:
                image = checked_file(folder, row["image_path"], "images")
                label = checked_file(folder, row["label_path"], "labels")
                boxes = json.loads(row["label_rows"])
                expected_status = "reviewed_positive" if boxes else "reviewed_negative"
                if (sha256(image) != row["sha256"] or sha256(label) != row["label_sha256"]
                        or label.read_text(encoding="ascii").splitlines() != boxes
                        or len(boxes) != int(row["box_count"]) or row["label_status"] != expected_status):
                    raise ValueError(f"File or label changed: {row['image_id']}")
                label_bytes(boxes)
        if (any(len(splits) > 1 for splits in groups.values())
                or len({row["image_id"] for row in rows}) != len(rows)
                or len({row["sha256"] for row in rows}) != len(rows)):
            raise ValueError("Paired dataset has repeated images or groups across splits")
        if dict(Counter(row["split"] for row in rows)) != lock["bundles"][arm]["counts"]:
            raise ValueError(f"Split counts changed in arm {arm}")
        by_arm[arm] = rows
    keys = ("image_id", "group_id", "source", "split", "sha256", "width", "height", "image_path")
    for a, b in zip(by_arm["a"], by_arm["b"], strict=True):
        if any(a[key] != b[key] for key in keys) or (a["split"] != "train" and a["label_sha256"] != b["label_sha256"]):
            raise ValueError("Arms must have identical images, splits and validation labels")
    return lock, by_arm
