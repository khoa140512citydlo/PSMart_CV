"""Lock a five-class Policenta dataset with source-only, partial supervision."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .audit_policenta_void import GROUP_NAMES, source_regions
from .bootstrap import configure, project_path
from .build_policenta_void_full import DESTINATION as FULL, PARTS, verify as verify_full
from .build_public_v0 import read_csv, read_json, sha256, write_json
from .freeze_policenta_void import GROUPED, yolo_row
from .gap_review import write_csv


PACKAGE = "policenta_void_g1_g5"
GROUPS = {f"G{index}": index - 1 for index in range(1, 6)}
IGNORE = {"unresolved", "unreviewed"}
INPUTS = (FULL / "lock.json", GROUPED / "phan_nhom_void.csv")


def load_decisions(path):
    result = {}
    for row in read_csv(path):
        key = row["code"], row["source_line"]
        group, reason = row["group"].strip(), row["reason"].strip()
        status = (row.get("status") or "").strip() or ("mapped" if group else "unresolved")
        valid_status = status == "mapped" if group else status in IGNORE | {"excluded_wrong"}
        if key in result or not reason or (group and group not in GROUPS) or not valid_status:
            raise ValueError(f"Invalid or repeated decision for {key}")
        result[key] = (group, status, reason)
    return result


def source_records(root, full, decisions):
    grouped = defaultdict(list)
    for row in read_csv(root / INPUTS[1]):
        grouped[row["image_id"]].append(row)
    image_rows = read_csv(full / "manifest.csv")
    known_decisions = set()
    seen_images = set()
    group_splits = {}
    for image in image_rows:
        image_id = image["image_id"]
        split, group_id = image["split"], image["group_id"]
        if image_id in seen_images or split not in PARTS:
            raise ValueError(f"Repeated or invalid image partition: {image_id}")
        seen_images.add(image_id)
        if split != "test_related" and (not group_id or group_splits.setdefault(group_id, split) != split):
            raise ValueError(f"Missing or cross-split group for {image_id}")
        catalog = grouped[image_id]
        if len(catalog) != int(image["source_voids"]):
            raise ValueError(f"Incomplete source Void ledger for {image_id}")
        regions = []
        if catalog:
            source_path = catalog[0]["source_label_path"]
            originals = source_regions(project_path(root, source_path))
            for original, row in zip(originals, catalog, strict=True):
                key = image["code"], str(original["line"])
                if (key != (row["code"], row["source_line"]) or row["source_label_path"] != source_path
                    or original["raw_row"] != row["source_void_row"]):
                    raise ValueError(f"Original Void differs from the ledger for {key}")
                previous = row["group"]
                if previous in GROUPS:
                    group, status, reason = previous, "retained", ""
                elif previous == "G6":
                    known_decisions.add(key)
                    group, status, reason = decisions.get(key, ("", "unreviewed", ""))
                else:
                    raise ValueError(f"Unknown original group for {key}")
                encoded = ""
                if group:
                    _, coords = yolo_row(original).split(maxsplit=1)
                    encoded = f"{GROUPS[group]} {coords}"
                regions.append({"code": key[0], "image_id": image_id, "split": split,
                                "source_split": image["source_split"], "source_line": key[1],
                                "source_label_path": source_path, "source_void_row": original["raw_row"],
                                "source_shape": row["source_shape"], "bounds_xyxy": json.dumps(original["bounds"]),
                                "previous_group": previous, "previous_evidence": row["evidence"],
                                "previous_verdict": row["prior_verdict"], "group": group, "status": status,
                                "reason": reason, "yolo_row": encoded})
        yield image, regions
    if set(decisions) - known_decisions or set(grouped) - seen_images:
        raise ValueError("A decision or source row does not match the former G6 inventory")


def package_contents(root, full, decisions):
    manifest, ledger = [], []
    labels, ignore = {}, {}
    counts = {part: Counter({**dict.fromkeys(GROUPS, 0), "images": 0, "source_voids": 0, "retained": 0,
                             "mapped": 0, "excluded_wrong": 0, "unresolved": 0, "unreviewed": 0,
                             "images_without_class": 0, "polygon_boxes": 0, "duplicate_labels": 0}) for part in PARTS}
    for image, regions in source_records(root, full, decisions):
        split, image_id = image["split"], image["image_id"]
        count = counts[split]
        label_path = f"labels/{split}/{image_id}.txt" if split != "test_related" else ""
        rows = [row["yolo_row"] for row in regions if row["yolo_row"]]
        ignored = [row for row in regions if row["status"] in IGNORE]
        if label_path:
            labels[label_path] = ("\n".join(rows) + "\n").encode("ascii") if rows else b""
        if ignored:
            ignore[image_id] = [{"source_line": int(row["source_line"]), "status": row["status"],
                                 "bounds_xyxy": json.loads(row["bounds_xyxy"])} for row in ignored]
        ledger.extend(regions)
        manifest.append({field: image[field] for field in ("code", "image_id", "split", "image_path", "sha256",
                                                             "group_id", "source_split", "source_voids", "hold_reason")} |
                        {"label_path": label_path, "classified_voids": str(len(rows)), "ignored_voids": str(len(ignored)),
                         "annotation_scope": "original_source_void_only"})
        count.update(images=1, source_voids=len(regions), images_without_class=int(not rows),
                     duplicate_labels=len(rows) - len(set(rows)))
        for row in regions:
            count[row["status"]] += 1
            if row["group"]:
                count[row["group"]] += 1
                count["polygon_boxes"] += int(row["source_shape"] == "polygon")
    return manifest, ledger, labels, ignore, counts


def write_card(stage, counts):
    lines = ["# Policenta v15 · Phân loại Void G1–G5", "",
             "Mỗi nhãn dùng đúng một dòng Void gốc. Khung chữ nhật giữ tọa độ nguồn. Khi xuất nhãn bbox, "
             "đa giác được biểu diễn bằng khung bao của chính đa giác đó và sổ nhãn giữ dòng nguồn.", "",
             "| Tập | Ảnh | Void gốc | G1 | G2 | G3 | G4 | G5 | Chuyển từ G6 | Khung sai | Còn mơ hồ | Chưa rà lại |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    keys = ("images", "source_voids", *GROUPS, "mapped", "excluded_wrong", "unresolved", "unreviewed")
    for part in PARTS:
        values = " | ".join(str(counts[part][key]) for key in keys)
        lines.append(f"| {part} | {values} |")
    lines.extend(["", "Tập `test_related` chỉ dùng đối chiếu cùng cảnh. Ba tập chính giữ nguyên split và group_id.", "",
        "Nhãn chỉ bao phủ các Void nguồn. Vùng mơ hồ hoặc chưa rà lại có tọa độ trong `ignore_regions.json`. "
        "Ảnh có tệp nhãn rỗng chỉ có nghĩa là chưa có khung trong năm lớp theo phạm vi Void nguồn. "
        "Trình train và bộ chấm cần hỗ trợ dữ liệu có nhãn một phần để dùng gói này.", "",
        "[Xem nhãn trên ảnh](tra_cuu.html) · [Cấu hình dữ liệu](data_spec.yaml) · [Danh mục ảnh](manifest.csv) · [Sổ Void](nhan_theo_void.csv) · "
        "[Tọa độ bỏ qua](ignore_regions.json) · [Tệp khóa](lock.json)", "",
        "Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. "
        "[Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)", ""])
    (stage / "dataset_card.md").write_text("\n".join(lines), encoding="utf-8")


def write_viewer(root, stage, manifest, ledger):
    regions = defaultdict(list)
    for row in ledger:
        polygon = None
        if row["source_shape"] == "polygon":
            coords = [float(value) for value in row["source_void_row"].split()[1:]]
            polygon = list(zip(coords[::2], coords[1::2], strict=True))
        regions[row["image_id"]].append({
            "line": int(row["source_line"]), "group": row["group"], "box": json.loads(row["bounds_xyxy"]),
            "poly": polygon, "evidence": row["previous_evidence"] if row["status"] == "retained" else row["status"],
            "reason": row["reason"],
        })
    items = [{"code": row["code"], "split": "held" if row["split"] == "test_related" else row["split"],
              "image": row["image_path"], "source_count": int(row["source_voids"]), "regions": regions[row["image_id"]]}
             for row in manifest]
    template = (root / "templates/policenta_void_groups.html").read_text(encoding="utf-8")
    items_marker = "/*__VOID_GROUP_ITEMS__*/"
    options_marker = "/*__VOID_GROUP_OPTIONS__*/ {}"
    if template.count(items_marker) != 1 or template.count(options_marker) != 1:
        raise ValueError("Expected one viewer data marker and one options marker")
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = template.replace(items_marker, payload).replace(options_marker, '{"fiveClass":true}')
    (stage / "tra_cuu.html").write_text(page, encoding="utf-8")


def verify(root, package, full, contents=None):
    lock = read_json(package / "lock.json")
    if lock["dataset_version"] != package.name or lock["status"] != "locked_partial_labels":
        raise ValueError("Unexpected dataset version or supervision")
    for paths, prefix in ((lock["input_sha256"], root), (lock["metadata_sha256"], package)):
        if any(sha256(project_path(prefix, path)) != digest for path, digest in paths.items()):
            raise ValueError("A locked input or package file changed")
    if contents is None:
        verify_full(root, full)
        contents = package_contents(root, full, load_decisions(project_path(root, lock["decision_input"])))
    manifest, ledger, labels, ignore, counts = contents
    if (len(ledger) != lock["source_voids"] or manifest != read_csv(package / "manifest.csv") or ledger != read_csv(package / "nhan_theo_void.csv")
        or ignore != read_json(package / "ignore_regions.json") or counts != lock["splits"]):
        raise ValueError("Manifest or source Void assignments differ from the locked inputs")
    if set(labels) != {file.relative_to(package).as_posix() for file in (package / "labels").glob("*/*")}:
        raise ValueError("Unexpected YOLO label files")
    if any((package / path).read_bytes() != data for path, data in labels.items()):
        raise ValueError("YOLO label rows differ from the source Void assignments")
    images = {row["image_path"]: row["sha256"] for row in manifest}
    if set(images) != {file.relative_to(package).as_posix() for file in (package / "images").glob("*/*")}:
        raise ValueError("Unexpected image files")
    if any(sha256(package / path) != digest for path, digest in images.items()):
        raise ValueError("A package image differs from its original content")
    return lock


def build(root, destination, decision_path):
    import yaml

    if destination.exists():
        raise FileExistsError(destination)
    version = destination.name
    full = project_path(root, FULL)
    verify_full(root, full)
    inputs = (*INPUTS, decision_path.relative_to(root))
    hashes = {path.as_posix(): sha256(root / path) for path in inputs}
    contents = package_contents(root, full, load_decisions(decision_path))
    manifest, ledger, labels, ignore, counts = contents
    with TemporaryDirectory(prefix=f"{version}_", dir=destination.parent) as temporary:
        stage = Path(temporary) / version
        for split in PARTS:
            (stage / "images" / split).mkdir(parents=True)
        for split in PARTS[:-1]:
            (stage / "labels" / split).mkdir(parents=True)
        for row in manifest:
            path = row["image_path"]
            shutil.copyfile(full / path, stage / path)
        for path, data in labels.items():
            (stage / path).write_bytes(data)
        write_csv(stage / "manifest.csv", manifest)
        write_csv(stage / "nhan_theo_void.csv", ledger)
        write_json(stage / "ignore_regions.json", ignore)
        shutil.copyfile(decision_path, stage / "reclassification_decisions.csv")
        config = {"path": destination.as_posix(), **{part: f"images/{part}" for part in PARTS[:-1]},
                  "names": {i: f"{group} {GROUP_NAMES[i + 1]}" for group, i in GROUPS.items()}, "nc": len(GROUPS),
                  "annotation_scope": "original_source_void_only", "ignore_regions": "ignore_regions.json"}
        (stage / "data_spec.yaml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
        write_card(stage, counts)
        write_viewer(root, stage, manifest, ledger)
        lock = {"dataset_version": version, "status": "locked_partial_labels", "source": "policenta_v15",
                "source_voids": len(ledger), "decision_input": decision_path.relative_to(root).as_posix(),
                "splits": counts, "input_sha256": hashes,
                "metadata_sha256": {path.name: sha256(path) for path in stage.iterdir() if path.is_file()}}
        write_json(stage / "lock.json", lock)
        verify(root, stage, full, contents)
        stage.rename(destination)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--decisions")
    parser.add_argument("--version", choices=("v1", "v2"), default="v2")
    args = parser.parse_args()
    root = configure()
    destination = project_path(root, Path("data/processed") / f"{PACKAGE}_{args.version}")
    lock = (verify(root, destination, project_path(root, FULL)) if args.verify else
            build(root, destination, project_path(root, args.decisions)))
    print(json.dumps({"dataset": destination.relative_to(root).as_posix(), "status": lock["status"],
                      "source_voids": lock["source_voids"], "splits": lock["splits"]}))


if __name__ == "__main__":
    main()
