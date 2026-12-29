"""Select public-only review cohorts without reassigning protected test groups."""

from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
from random import Random

from .bootstrap import project_path
from .build_public_v0 import box_corners, checked_file, read_csv, sha256


DATASET = Path("data/processed/public_v5")
SOURCES = ("policenta_v15", "fyp_v4", "retail_shelf_v2")
HISTORY = (
    "public_v0", "policenta_reviewed_v1", "policenta_approved/v001", "policenta_approved/v002",
    "public_v1", "public_v2", "public_v3", "public_v4", "public_test/v001",
)
QUOTAS = {
    "train": {"retail_group6": 100, "policenta_fyp_positive": 40, "negative": 20},
    "val_tune": {"narrow": 30, "wide": 18, "negative": 12},
    "val_audit": {"narrow": 30, "wide": 18, "negative": 12},
}
SEED = 42
FULL_LIMIT = 6
CROP_LIMIT = 4


class SceneGroups:
    def __init__(self):
        self.parents = {}

    def group(self, key):
        parent = self.parents.setdefault(key, key)
        while parent != self.parents[parent]:
            parent = self.parents[parent]
        while key != parent:
            next_key = self.parents[key]
            self.parents[key] = parent
            key = next_key
        return parent

    def link(self, left, right):
        a, b = sorted((self.group(left), self.group(right)))
        self.parents[b] = a


def _raw_alias(path):
    parts = path.replace("\\", "/").lower().split("/")
    if parts[:2] == ["data", "raw"]:
        return "/".join(parts) if parts[:3] == ["data", "raw", "public"] else ""
    return ""


def _historical_groups(root, rows):
    groups = SceneGroups()
    id_by_hash, id_by_path = {}, {}
    test_ids = set()
    history_counts = {}
    snapshots = [(name, read_csv(project_path(root, f"data/processed/{name}/manifest.csv"))) for name in HISTORY]
    for name, snapshot in [("public_v5", rows), *snapshots]:
        representatives = {}
        for row in snapshot:
            if row["source"] not in SOURCES:
                raise ValueError(f"Found a non-public source in {name}: {row['source']}")
            key = row["image_id"]
            digest = row["sha256"]
            path = _raw_alias(row.get("source_image_path", ""))
            group = row.get("group_id", "")
            groups.link(key, id_by_hash.setdefault(digest, key))
            if path:
                groups.link(key, id_by_path.setdefault(path, key))
            if group:
                groups.link(key, representatives.setdefault(group, key))
            if row["split"] == "test":
                test_ids.add(key)
        history_counts[name] = sum(row["split"] == "test" for row in snapshot)
    return groups, id_by_path, test_ids, history_counts


def _recorded_links(root):
    for version in ("public_v1", "public_test/v001"):
        path = f"data/processed/{version}/group_links.csv"
        for edge in read_csv(project_path(root, path)):
            yield "id", edge["image_id_a"], edge["image_id_b"], path

    path = "outputs/audits/duplicate_check_20261204T165940Z_7709e8/matches.csv"
    for edge in read_csv(project_path(root, path)):
        a, b = (_raw_alias(edge[key]) for key in ("path_a", "path_b"))
        if a and b and edge["review_decision"] not in {"different_scene", "different_photo", "distinct"}:
            yield "path", a, b, path

    prefix = "outputs/audits/retail_shelf_v2_recheck_20261211/"
    frame_path = prefix + "whole_frame_pairs.csv"
    different = set()
    for edge in read_csv(project_path(root, frame_path)):
        a, b = (_raw_alias(edge[key]) for key in ("retail_path", "other_path"))
        if a and b:
            if edge["status"] == "different_scene":
                different.add(frozenset((a, b)))
            else:
                yield "path", a, b, frame_path
    for table in ("scene_candidates.csv", "scene_visual_decisions.csv"):
        path = prefix + table
        for edge in read_csv(project_path(root, path)):
            a, b = (_raw_alias(edge[key]) for key in ("retail_path", "other_path"))
            if a and b and frozenset((a, b)) not in different:
                yield "path", a, b, path


def _perceptual_links(root, rows):
    from PIL import Image, ImageOps
    import imagehash

    package = project_path(root, DATASET)
    hashes = {}
    for row in rows:
        digest = row["sha256"]
        if digest in hashes:
            continue
        path = checked_file(package, row["image_path"], "images")
        with Image.open(path) as image, ImageOps.exif_transpose(image) as display:
            width, height = display.size
            dx, dy = int(width * 0.05), int(height * 0.05)
            with display.crop((dx, dy, width - dx, height - dy)) as center:
                full, crop = (int(str(imagehash.phash(part)), 16) for part in (display, center))
        hashes[digest] = (row["image_id"], full, crop)
    for (left, af, ac), (right, bf, bc) in combinations(hashes.values(), 2):
        if (af ^ bf).bit_count() <= FULL_LIMIT or min(
            (ac ^ bf).bit_count(), (af ^ bc).bit_count(), (ac ^ bc).bit_count()
        ) <= CROP_LIMIT:
            yield "id", left, right, "current_public_v5_phash"


def _screen(root, rows):
    groups, paths, tests, history_counts = _historical_groups(root, rows)
    active = [row for row in rows if row["split"] in {"train", "val"}]
    initial_groups = {key: groups.group(key) for key in groups.parents}
    test_groups = {initial_groups[key] for key in tests}
    active_groups = {initial_groups[row["image_id"]] for row in active}
    linked_to_test = {}
    candidate_groups = SceneGroups()
    for key in active_groups:
        candidate_groups.group(key)
    evidence_links = []
    for links in (_recorded_links(root), _perceptual_links(root, rows)):
        for kind, left, right, origin in links:
            if kind == "path":
                left, right = paths.get(left), paths.get(right)
            a, b = initial_groups.get(left), initial_groups.get(right)
            if not a or not b or a == b:
                continue
            if a in test_groups and b in active_groups:
                linked_to_test[b] = origin
            elif b in test_groups and a in active_groups:
                linked_to_test[a] = origin
            elif a in active_groups and b in active_groups:
                candidate_groups.link(a, b)
            else:
                continue
            evidence_links.append({"image_a": left, "image_b": right, "origin": origin})

    # Copy the current data split. Conservatively hold, rather than reassign,
    # clusters crossing train and validation or directly linked to protected tests.
    roles_by_group = defaultdict(set)
    hold_groups = {}
    for row in active:
        initial = initial_groups[row["image_id"]]
        group = candidate_groups.group(initial)
        roles_by_group[group].add(row["split"])
        if initial in test_groups or initial in linked_to_test:
            hold_groups[group] = "historical_test_or_known_candidate"
    eligible, holds = [], []
    for row in active:
        group = candidate_groups.group(initial_groups[row["image_id"]])
        reason = hold_groups.get(group)
        if reason is None and len(roles_by_group[group]) > 1:
            reason = "candidate_spans_train_validation"
        if reason:
            holds.append({
                "image_id": row["image_id"], "audit_group": group, "reason": reason,
                "source_split": row["source_split"], "split": row["split"],
            })
        else:
            eligible.append({**row, "audit_group": group})

    return eligible, holds, {
        "historical_test_counts": history_counts,
        "historical_test_distinct_ids": len(tests),
        "historical_manifest_sha256": {
            name: sha256(project_path(root, f"data/processed/{name}/manifest.csv"))
            for name in (*HISTORY, "public_v5")
        },
        "candidate_links": evidence_links,
        "held_counts": dict(Counter(row["reason"] for row in holds)),
        "eligible_counts": {
            split: dict(Counter(row["source"] for row in eligible if row["split"] == split))
            for split in ("train", "val")
        },
        "phash": {"image_size": "original oriented", "hash_size": 8, "centre_crop_margin": 0.05,
                  "max_full_hamming": FULL_LIMIT, "max_crop_hamming": CROP_LIMIT},
    }


def _val_stratum(row):
    boxes = json.loads(row["label_rows"])
    if not boxes:
        return "negative"
    width, height = int(row["width"]), int(row["height"])
    scale = 640 / max(width, height)
    for label in boxes:
        x1, y1, x2, y2 = box_corners(label)
        if min((x2 - x1) * width, (y2 - y1) * height) * scale < 32:
            return "narrow"
    return "wide"


def _val_selection(rows, rng):
    roles = ("val_tune", "val_audit")
    groups_used = set()
    pools = defaultdict(list)
    for row in sorted(rows, key=lambda item: item["image_id"]):
        pools[_val_stratum(row)].append(row)
    for pool in pools.values():
        rng.shuffle(pool)

    sources_wanted = {
        "negative": {"retail_shelf_v2": 4, "policenta_v15": 8},
        "wide": {"fyp_v4": 2, "retail_shelf_v2": 6, "policenta_v15": 10},
        "narrow": {"fyp_v4": 3, "retail_shelf_v2": 13, "policenta_v15": 14},
    }
    selected = defaultdict(list)

    def pick(stratum, role, source=None):
        for row in pools[stratum]:
            if row["audit_group"] not in groups_used and (source is None or row["source"] == source):
                groups_used.add(row["audit_group"])
                selected[(role, stratum)].append(row)
                return True
        return False

    # Prioritize genuinely scarce strata, and alternate seats across both roles.
    for stratum, distribution in sources_wanted.items():
        for source, count in distribution.items():
            for _ in range(count):
                for role in roles:
                    pick(stratum, role, source)

        quota = QUOTAS["val_tune"][stratum]
        for _ in range(quota):
            for role in roles:
                if len(selected[(role, stratum)]) < quota:
                    pick(stratum, role)

    for stratum, reserves in {"negative": 3, "wide": 4, "narrow": 5}.items():
        for _ in range(reserves):
            for role in roles:
                pick(stratum, role)
    return selected


def _train_selection(root, rows, rng):
    region_file = project_path(root, DATASET / "retail_boxes.csv")
    source_group6 = {row["image_id"] for row in read_csv(region_file)
                     if row["split"] == "train" and row["origin"] == "batch_source_empty"}
    pools = defaultdict(list)
    for row in sorted(rows, key=lambda item: item["image_id"]):
        if not int(row["box_count"]):
            stratum = "negative"
        elif row["image_id"] in source_group6:
            stratum = "retail_group6"
        elif row["source"] in SOURCES[:2]:
            stratum = "policenta_fyp_positive"
        else:
            continue
        pools[stratum].append(row)

    selected = {}
    for stratum, quota in QUOTAS["train"].items():
        pool = pools[stratum]
        rng.shuffle(pool)
        # Cover sources and groups first. Additional samples from a scene
        # stay in the same training role.
        picked, used_ids, used_groups = [], set(), set()
        if stratum == "negative":
            for row in pool:
                if row["decision"] != "confirm_negative" or row["reviewer"] != "user":
                    picked.append(row)
                    used_ids.add(row["image_id"])
                    used_groups.add(row["audit_group"])
        for source in SOURCES:
            for row in (item for item in pool if item["source"] == source):
                if row["audit_group"] not in used_groups:
                    picked.append(row)
                    used_ids.add(row["image_id"])
                    used_groups.add(row["audit_group"])
                    break
        for row in pool:
            if row["audit_group"] not in used_groups:
                picked.append(row)
                used_ids.add(row["image_id"])
                used_groups.add(row["audit_group"])
        picked.extend(row for row in pool if row["image_id"] not in used_ids)
        reserves = 20 if stratum == "retail_group6" else 5
        selected[("train", stratum)] = picked[:quota + reserves]
    return selected


def sample_public(root, rows):
    """Return eligible rows, ordered review candidates, holding ledger, and evidence."""
    eligible, holds, evidence = _screen(root, rows)
    rng = Random(SEED)
    selected = _val_selection([row for row in eligible if row["split"] == "val"], rng)
    selected.update(_train_selection(root, [row for row in eligible if row["split"] == "train"], rng))
    selections = [
        {"image_id": row["image_id"], "role": role, "stratum": stratum, "priority": priority}
        for (role, stratum), candidates in selected.items()
        for priority, row in enumerate(candidates, start=1)
    ]
    evidence["quotas"] = QUOTAS
    evidence["seed"] = SEED
    evidence["sample_counts"] = {
        role: {
            stratum: {"available": len(selected.get((role, stratum), [])),
                      "shortfall": max(0, quota - len(selected.get((role, stratum), []))),
                      "primary_by_source": dict(Counter(row["source"]
                                                        for row in selected.get((role, stratum), [])[:quota]))}
            for stratum, quota in strata.items()
        }
        for role, strata in QUOTAS.items()
    }
    return eligible, selections, holds, evidence
