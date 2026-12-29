"""Build or verify the grouped Policenta v15 and FYP v4 detection dataset."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_fyp_approved import DESTINATION as FYP, verify as verify_fyp
from .build_policenta_approved import verify as verify_policenta, write_csv
from .build_policenta_reviewed import REFERENCE, reference_test
from .build_public_v0 import read_csv, read_json, sha256, validate_splits, verify_package, write_json
from .review_fyp import WORK as FYP_WORK, inventory as fyp_inventory, review_links
from .review_policenta import DUPLICATES, inventory as policenta_inventory, protected_test_ids


VERSION = "public_v1"
DESTINATION = Path("data/processed") / VERSION
POLICENTA = Path("data/processed/policenta_approved/v002")
FYP_REVIEW = FYP_WORK / "annotations_003"
SCENE_AUDIT = Path("data/manifests/public_v1.scene_audit.json")
PARTITION_POLICY = "grouped_balance_fyp_and_minimize_parent_moves"


def components(keys, pairs):
    adjacent = defaultdict(set)
    for left, right in pairs:
        if left in keys and right in keys:
            adjacent[left].add(right)
            adjacent[right].add(left)

    membership = {}
    for key in sorted(keys):
        if key in membership:
            continue
        pending = [key]
        membership[key] = key
        while pending:
            for neighbor in adjacent[pending.pop()]:
                if neighbor not in membership:
                    membership[neighbor] = key
                    pending.append(neighbor)
    return membership


def scene_inputs(root, approved_policenta):
    policenta = policenta_inventory(root)
    fyp, canonical, _, fyp_protected = fyp_inventory(root)
    links, extra_held = review_links(root, fyp, canonical, root / FYP_REVIEW, None, None)
    if policenta.keys() & fyp.keys():
        raise ValueError("An image ID is shared across two different source inventories")
    source = policenta | fyp
    by_path = {row["relative_image_path"]: key for key, row in source.items()}
    protected = (
        {key for key, row in source.items() if row["source_split"] == "test"}
        | protected_test_ids(root, policenta)
        | {key for key, row in approved_policenta.items() if row["split"] == "held"}
        | fyp_protected
        | extra_held.keys()
    )
    edges = defaultdict(set)
    derivatives = {}

    def link(left, right, scope, evidence):
        if left not in source or right not in source or scope not in {"full", "fragment"} or not evidence.strip():
            raise ValueError(f"Invalid image group link: {left}, {right}")
        if left != right:
            edges[(*sorted((left, right)), scope)].add(evidence)

    by_hash = {}
    for key, row in source.items():
        other = by_hash.setdefault(row["sha256"], key)
        link(key, other, "full", "identical_sha256")
    for row in read_csv(root / POLICENTA / "group_links.csv"):
        link(row["image_id_a"], row["image_id_b"], "full", row["evidence"])
    for row in read_csv(root / DUPLICATES):
        left, right = by_path.get(row["path_a"]), by_path.get(row["path_b"])
        if left is None or right is None or (left in policenta) == (right in policenta):
            continue
        link(left, right, "full", f"cross_source_audit:{row['group_candidate']}")
        if row["group_candidate"] in {"DG002", "DG004"}:
            preferred, duplicate = (left, right) if left in policenta else (right, left)
            derivatives[canonical[duplicate]] = preferred
    for row in links["test_links"]:
        link(row["image_id"], row["policenta_image_id"], "full", "reviewed_test_link")
    for row in links["tile_links"]:
        link(row["image_id_a"], row["image_id_b"], "fragment", row["state"])

    audit = read_json(root / SCENE_AUDIT)
    for row in audit["edges"]:
        link(row["image_id_a"], row["image_id_b"], row["scope"], row["evidence"])
    return source, protected, edges, derivatives


def approved_candidates(root, approved_policenta, fyp_source):
    candidates = {}
    for row in read_csv(root / POLICENTA / "manifest.csv"):
        if row["split"] not in {"train", "val"}:
            continue
        candidates[row["image_id"]] = {
            **row, "parent_dataset": POLICENTA.relative_to("data/processed").as_posix(),
            "parent_split": row["split"], "label_origin": approved_policenta[row["image_id"]]["label_origin"],
        }
    for row in read_csv(root / FYP / "manifest.csv"):
        key = row["image_id"]
        if key in candidates or key not in fyp_source:
            raise ValueError(f"Unexpected approved FYP image ID: {key}")
        raw = fyp_source[key]
        lines = (root / FYP / row["label_path"]).read_text(encoding="ascii").splitlines()
        candidates[key] = {
            "image_id": key, "source": "fyp_v4", "source_version": "4",
            "original_filename": raw["original_filename"], "sha256": row["image_sha256"], "source_split": row["source_split"],
            "image_path": row["image_path"], "label_path": row["label_path"],
            "label_status": "reviewed_positive" if lines else "reviewed_negative",
            "width": row["width"], "height": row["height"], "box_count": row["box_count"],
            "source_image_path": row["source_image_path"], "source_label_path": raw["relative_label_path"],
            "source_label_sha256": raw["label_sha256"], "reviewed_label_path": row["label_input"],
            "reviewed_label_sha256": row["label_input_sha256"], "label_sha256": row["label_sha256"],
            "label_rows": json.dumps(lines), "decision": "accepted_fyp_label", "reviewer": row["reviewer"],
            "reviewed_at": row["approved_on"], "review_reason": "FYP v4 approved collection", "review_evidence_path": "",
            "parent_dataset": FYP.relative_to("data/processed").as_posix(),
            "parent_split": "", "label_origin": row["label_origin"],
        }
    return candidates


def validation_groups(grouped, candidates):
    fyp_parent = Counter(row["source_split"] for row in candidates.values() if row["source"] == "fyp_v4")
    fixed_validation = set()
    fyp_plans = {0: (0, ())}
    retained_fyp = 0
    for group, keys in sorted(grouped.items()):
        fyp_count = sum(candidates[key]["source"] == "fyp_v4" for key in keys)
        votes = Counter()
        for key in keys:
            row = candidates[key]
            weight = 3 if row["source"] == "policenta_v15" else 1
            votes[row["parent_split"] or row["source_split"]] += weight
        if not fyp_count:
            if votes["val"] >= votes["train"]:
                fixed_validation.add(group)
            continue

        # Record the least parent-split churn for each feasible FYP validation count.
        retained_fyp += fyp_count
        next_plans = {}
        for count, (cost, choices) in fyp_plans.items():
            for selected, option in ((count, (cost + votes["val"], choices)),
                                     (count + fyp_count, (cost + votes["train"], (*choices, group)))):
                if selected not in next_plans or option < next_plans[selected]:
                    next_plans[selected] = option
        fyp_plans = next_plans

    target = round(retained_fyp * fyp_parent["val"] / (fyp_parent.total() or 1))
    feasible = [count for count in fyp_plans if 0 < count < retained_fyp] or list(fyp_plans)
    best = min(feasible, key=lambda count: (abs(count - target), fyp_plans[count], count))
    return fixed_validation | set(fyp_plans[best][1])


def partition(source, protected, edges, derivatives, candidates):
    full = components(source.keys(), [(a, b) for a, b, scope in edges if scope == "full"])
    fragments = [(a, b) for a, b, scope in edges if scope == "fragment"]
    protected_full = {full[key] for key in protected}
    # A held collage may contain other unrelated tiles. Seed from the original protected frames only.
    held_components = protected_full | {
        full[other] for left, right in fragments for seed, other in ((left, right), (right, left))
        if full[seed] in protected_full
    }
    isolated = {key for key in candidates if full[key] in held_components}
    assignment = {key: ("held", "test_scene_candidate", "") for key in isolated}
    remaining = set(candidates) - isolated

    # Drop already visually verified versions of the same photo and exact byte copies.
    seen = {}
    preferred_order = sorted(remaining, key=lambda key: (candidates[key]["source"] != "policenta_v15", key))
    for key in preferred_order:
        derivative = derivatives.get(key)
        if derivative in remaining:
            assignment[key] = ("excluded", "same_photo_variant", derivative)
            continue
        other = seen.setdefault(candidates[key]["sha256"], key)
        if other != key:
            assignment[key] = ("excluded", "identical_sha256", other)

    retained = remaining - assignment.keys()
    # Preserve links through exact aliases and full scenes, without bridging through held collages.
    retained_components = {full[key] for key in retained}
    merged = components(retained_components, [
        (full[left], full[right]) for left, right in fragments if full[left] in retained_components and full[right] in retained_components
    ])
    grouped = defaultdict(list)
    for key in sorted(retained):
        grouped[merged[full[key]]].append(key)
    validation = validation_groups(grouped, candidates)
    for group, keys in sorted(grouped.items()):
        split = "val" if group in validation else "train"
        for key in keys:
            assignment[key] = (split, "", "")

    active, plan = [], []
    for key, row in sorted(candidates.items()):
        split, reason, representative = assignment[key]
        group = "PUB-" + merged.get(full[key], full[key])
        plan.append({"image_id": key, "source": row["source"], "source_split": row["source_split"],
                     "parent_split": row["parent_split"], "split": split, "group_id": group,
                     "reason": reason, "representative_id": representative,
                     "held_image_path": f"held/images/{key}.jpg" if split == "held" else "",
                     "held_label_path": f"held/labels/{key}.txt" if split == "held" else "",
                     "image_sha256": row["sha256"], "label_sha256": row["label_sha256"]})
        if split in {"train", "val"}:
            active.append({**row, "split": split, "group_id": group,
                           "image_path": f"images/{split}/{key}.jpg", "label_path": f"labels/{split}/{key}.txt"})
    return active, plan


def verify(root, package, destination):
    lock = read_json(package / "lock.json")
    if lock["split_policy"] != PARTITION_POLICY:
        raise ValueError("Unexpected public_v1 split policy")
    verify_package(package, destination, lock, dataset_version=VERSION, decode_test=False, grouped=True, native_sizes=True)
    test = reference_test(root)
    rows = read_csv(package / "manifest.csv")
    if [{field: row[field] for field in test[0]} for row in rows if row["split"] == "test"] != test:
        raise ValueError("The new package must preserve the locked public_v0 test")
    if sha256(root / REFERENCE / "lock.json") != lock["input_sha256"][(REFERENCE / "lock.json").as_posix()]:
        raise ValueError("Reference test lock changed")
    plan = read_csv(package / "split_plan.csv")
    if len(plan) != lock["development_candidates"] or len({row["image_id"] for row in plan}) != len(plan):
        raise ValueError("Duplicate or missing development candidates in the split plan")
    if {row["image_id"]: row["split"] for row in plan if row["split"] in {"train", "val"}} != {
        row["image_id"]: row["split"] for row in rows if row["split"] in {"train", "val"}
    }:
        raise ValueError("Archive split differs from the reviewed plan")
    held_files = set()
    for row in plan:
        if row["split"] == "held":
            for kind in ("image", "label"):
                held = project_path(package, row[f"held_{kind}_path"])
                if not held.is_relative_to(package / "held") or sha256(held) != row[f"{kind}_sha256"]:
                    raise ValueError(f"Invalid held {kind} for {row['image_id']}")
                held_files.add(held)
    if held_files != set((package / "held").glob("*/*")):
        raise ValueError("Unexpected files in the held-image archive")
    by_id = {row["image_id"]: row["split"] for row in rows}
    for link in read_csv(package / "group_links.csv"):
        left, right = by_id.get(link["image_id_a"]), by_id.get(link["image_id_b"])
        if left and right and left != right:
            raise ValueError(f"Known related images span splits: {link}")
    return lock


def write_card(path, lock):
    lines = [
        "# Bộ gộp Policenta v15 và FYP v4", "",
        "Cùng dùng nhãn YOLO lớp 0 `empty_space`. Ảnh Policenta 416 × 416 và ảnh FYP 640 × 640 giữ kích thước của gói nguồn. Mỗi ảnh khớp một tệp nhãn cùng tên trong `labels/`.", "",
        "| Tập | Policenta | FYP | Tổng ảnh | Khung |", "|---|---:|---:|---:|---:|",
    ]
    for split, counts in lock["splits"].items():
        source = lock["split_sources"][split]
        lines.append(f"| {split} | {source.get('policenta_v15', 0)} | {source.get('fyp_v4', 0)} | {counts['images']} | {counts['boxes']} |")
    lines.extend([
        "",
        "## Chia tập", "",
        "Gộp ảnh liên quan theo các khớp ảnh toàn khung, ảnh bị lật và mảnh ghép. Các ảnh có liên hệ với tập test nguồn được giữ riêng. Chọn các nhóm trọn vẹn để đưa tỷ lệ validation của FYP gần nhất với bộ nguồn, đồng thời hạn chế đổi tập đang dùng của Policenta. Manifest ghi split gốc và bộ nhãn cha.", "",
        f"Đã xem xét {lock['development_candidates']} ảnh phát triển từ hai bản được duyệt. Các ảnh giữ riêng nằm trong `held/` cùng nhãn. Bảng chia tập ghi lý do giữ riêng và ảnh đại diện cho các bản trùng. Bộ này dùng đúng 20 ảnh test và nhãn từ `public_v0`.", "",
        "Nhãn kế thừa quyết định duyệt của hai bộ cha, gồm nhãn rà, nhãn làm việc được chốt và nhãn nguồn đã chấp thuận. Các ảnh ghép có thể còn phần cảnh giao nhau mà các phép đối chiếu chưa phát hiện. Kết quả test phản ánh 20 ảnh Policenta được giữ trước đó.", "",
        "Nguồn ảnh và nhãn có giấy phép CC BY 4.0 theo hai bộ xuất. [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [FYP v4](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4)", "",
        "[Cấu hình YOLO](data.yaml) · [Manifest](manifest.csv) · [Bảng chia tập và giữ riêng](split_plan.csv) · [Liên kết ảnh](group_links.csv) · [Tệp khóa](lock.json)", "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def freeze(root, destination):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    policenta, fyp = project_path(root, POLICENTA), project_path(root, FYP)
    verify_policenta(root, policenta, policenta)
    verify_fyp(root, fyp)
    approved_policenta = {row["image_id"]: row for row in read_csv(policenta / "collection.csv")}
    source, protected, edges, derivatives = scene_inputs(root, approved_policenta)
    candidates = approved_candidates(root, approved_policenta, source)
    active, plan = partition(source, protected, edges, derivatives, candidates)
    test = reference_test(root)
    records = active + test
    counts = validate_splits(records, grouped=True)
    fields = list(test[0]) + ["parent_dataset", "parent_split", "label_origin"]
    inputs = [POLICENTA / "lock.json", FYP / "lock.json", REFERENCE / "lock.json", DUPLICATES, SCENE_AUDIT,
              FYP_REVIEW / "test_links.json", FYP_REVIEW / "tile_links.json"]
    input_sha256 = {path.as_posix(): sha256(root / path) for path in inputs}
    with TemporaryDirectory(prefix="public-v1-", dir=project_path(root, ".cache/tmp")) as temporary:
        stage = Path(temporary) / VERSION
        for split in counts:
            for folder in ("images", "labels"):
                (stage / folder / split).mkdir(parents=True)
        packages = {"policenta_v15": policenta, "fyp_v4": fyp}
        for row in active:
            original = candidates[row["image_id"]]
            for key in ("image_path", "label_path"):
                shutil.copyfile(packages[row["source"]] / original[key], stage / row[key])
        for row in plan:
            if row["split"] != "held":
                continue
            original = candidates[row["image_id"]]
            for kind in ("image", "label"):
                destination_file = stage / row[f"held_{kind}_path"]
                destination_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(packages[row["source"]] / original[f"{kind}_path"], destination_file)
        for row in test:
            for key in ("image_path", "label_path"):
                shutil.copyfile(root / REFERENCE / row[key], stage / row[key])
        write_csv(stage / "manifest.csv", records, fields)
        write_csv(stage / "split_plan.csv", plan, list(plan[0]))
        links = [{"image_id_a": a, "image_id_b": b, "scope": scope, "evidence": "|".join(sorted(reasons))}
                 for (a, b, scope), reasons in sorted(edges.items())]
        write_csv(stage / "group_links.csv", links, list(links[0]))
        config = {"path": destination.as_posix(), **{split: f"images/{split}" for split in counts},
                  "names": {0: "empty_space"}, "nc": 1}
        (stage / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8", newline="\n")
        lock = {
            "schema_version": 1, "dataset_version": VERSION, "status": "locked", "split_policy": PARTITION_POLICY,
            "splits": counts, "development_candidates": len(candidates),
            "development_exclusions": dict(Counter(row["reason"] for row in plan if row["reason"])),
            "split_sources": {split: dict(Counter(row["source"] for row in records if row["split"] == split)) for split in counts},
            "policenta_parent_split_changes": sum(row["source"] == "policenta_v15" and row["split"] in {"train", "val"}
                                                  and row["split"] != row["parent_split"] for row in plan),
            "input_sha256": input_sha256,
        }
        write_card(stage / "dataset_card.md", lock)
        lock["metadata_sha256"] = {item.name: sha256(item) for item in sorted(stage.iterdir()) if item.is_file()}
        write_json(stage / "lock.json", lock)
        verify(root, stage, destination)
        if any(sha256(root / name) != digest for name, digest in input_sha256.items()):
            raise ValueError("A dataset input changed while the new package was being built")
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, DESTINATION)
    lock = verify(root, destination, destination) if args.verify else freeze(root, destination)
    print(json.dumps({key: lock[key] for key in ("dataset_version", "splits", "split_sources", "development_exclusions")}))


if __name__ == "__main__":
    main()
