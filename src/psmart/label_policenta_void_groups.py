"""Assign a review group to each unmodified source Void in Policenta."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .audit_policenta_void import DESTINATION as AUDIT, GROUP_NAMES, SPLITS, source_regions
from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256, write_json
from .gap_review import write_csv
from .recheck_policenta import DESTINATION as REVIEW
from .review_policenta import inventory, verify_raw


EXAMPLES = REVIEW / "kiem_tra_truc_quan_001"
CONFIRMED = {"approved_positive", "approved_negative"}
GROUPS = {group: label for group, label in GROUP_NAMES.items() if group is not None}


def recent_source_groups(root, audited, current):
    result = {}
    by_code = defaultdict(list)
    for row in audited:
        by_code[row["code"]].append(row)
    for regions in by_code.values():
        regions.sort(key=lambda row: int(row["source_line"]))
    prior = read_json(root / EXAMPLES / "gan_nhan_009_v1/nhan_nhap.json")
    for item in prior["image_reviews"]:
        for region in item["regions"]:
            if region["origin"] != "source_void":
                continue
            row = by_code[item["code"]][int(region["region"][1:]) - 1]
            coordinates = [float(row[key]) for key in ("left", "top", "right", "bottom")]
            if any(abs(a - b) > 1e-8 for a, b in zip(coordinates, region["bounds_xyxy"], strict=True)):
                raise ValueError("A recent decision does not refer to the original Void")
            result[item["code"], int(row["source_line"])] = region["group"]
    lines = {(row["code"], row["current_box"]): int(row["source_line"]) for row in current if row["source_line"]}
    for row in read_csv(root / EXAMPLES / "de_xuat_theo_vung.csv"):
        if row["region"].startswith("C") and (row["code"], row["region"][1:]) in lines:
            result[row["code"], lines[row["code"], row["region"][1:]]] = int(row["group"])
    return result


def visual_groups(root, paths, source):
    known = {(row["code"], int(row["source_line"])) for row in source if not row["history_label"]}
    result = {}
    for path in paths:
        for code, regions in read_json(project_path(root, path)).items():
            for line, group in regions.items():
                key = (code, int(line))
                if key not in known or key in result or type(group) is not int or group not in GROUPS:
                    raise ValueError(f"Unexpected or repeated visual review of {key}")
                result[key] = group
    return result


def classification(row, recent, visual):
    prior_group = int(row["history_group"]) if row["history_group"] else None
    key = row["code"], int(row["source_line"])
    if prior_group is not None and row["prior_verdict"] in CONFIRMED:
        return prior_group, "prior_confirmed"
    if key in visual:
        return visual[key], "visual_recheck"
    if key in recent:
        return (recent[key], "recent_proposal") if recent[key] is not None else (6, "source_rejected")
    if prior_group is not None:
        evidence = "prior_quarantined" if row["prior_verdict"] == "quarantined" else "prior_proposal"
        return prior_group, evidence
    if row["history_label"] == "Khung loại":
        return 6, "source_rejected"
    return 6, "unreviewed"


def write_report(stage, groups, evidence, empty_codes):
    lines = ["# Phân nhóm theo khung Void gốc của Policenta", "",
             "Mỗi dòng `Void` gốc có đúng một nhóm G1–G6. Tọa độ hình chữ nhật và đa giác giữ nguyên theo nguồn.",
             "Ảnh có tệp nhãn nguồn rỗng giữ 0 khung. Mã vùng bổ sung từ các lượt rà trước nằm ngoài danh mục này.", "",
             "| Tập | G1 | G2 | G3 | G4 | G5 | G6 | Tổng Void | G6 chưa có đánh giá theo vùng |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    totals = Counter()
    no_review = 0
    for split in SPLITS:
        totals.update(groups[split])
        no_review += evidence[split]["unreviewed"]
        values = " | ".join(str(groups[split][g]) for g in GROUPS)
        lines.append(f"| {split} | {values} | {sum(groups[split].values())} | {evidence[split]['unreviewed']} |")
    values = " | ".join(str(totals[g]) for g in GROUPS)
    lines.append(f"| **Tổng** | {values} | {sum(totals.values())} | {no_review} |")
    lines.extend(["", "G6 bao gồm vùng chưa rõ khi nhìn ảnh, vùng có khung nguồn đã bị đánh dấu loại, "
                  "và vùng chưa có đánh giá theo vùng. Cột `evidence` phân biệt các trường hợp đó. "
                  "Nhóm từ bản nháp cũ được giữ kèm trạng thái đề xuất. Khung `Void` từng đưa vào train theo lô "
                  "không tự động được xem là G1 đã xác nhận.", "",
                  "Ảnh có nhãn nguồn rỗng gồm " + ", ".join(empty_codes) + ".", "",
                  "[Mở ảnh](tra_cuu.html) · [Phân nhóm từng Void](phan_nhom_void.csv) · [Tổng hợp theo ảnh](theo_anh.csv)", ""])
    (stage / "bao_cao.md").write_text("\n".join(lines), encoding="utf-8")


def prepare(root, visual_paths, version):
    destination = project_path(root, REVIEW / f"phan_nhom_void_toan_bo_{version}")
    if destination.exists():
        raise FileExistsError(destination)
    source = read_csv(root / AUDIT / "void_nguon.csv")
    current = read_csv(root / AUDIT / "g1_hien_tai.csv")
    images = read_csv(root / AUDIT / "theo_anh.csv")
    manifest = read_json(root / AUDIT / "audit.json")
    if sha256(root / manifest["dataset"] / "manifest.csv") != manifest["manifest_sha256"]:
        raise ValueError("The current dataset differs from the Void audit")
    raw = inventory(root)
    verify_raw(root, raw)
    if len(images) != len(raw) or set(raw) != {row["image_id"] for row in images}:
        raise ValueError("The source image catalog is incomplete")
    recent = recent_source_groups(root, source, current)
    visual = visual_groups(root, visual_paths, source)
    by_image = defaultdict(dict)
    for row in source:
        lines = by_image[row["image_id"]]
        number = int(row["source_line"])
        if number in lines:
            raise ValueError("A source Void appears more than once in the audit")
        lines[number] = row

    grouped = defaultdict(Counter)
    evidence = defaultdict(Counter)
    image_rows, regions, viewer, empty_codes = [], [], [], []
    for image in images:
        code, key, split = (image[field] for field in ("code", "image_id", "split"))
        original = raw[key]
        label = root / original["relative_label_path"]
        bounds = source_regions(label)
        known = by_image[key]
        if set(known) != {item["line"] for item in bounds}:
            raise ValueError(f"The source Void inventory is incomplete for {code}")
        image_groups = Counter()
        render = []
        for region in bounds:
            number = region["line"]
            row = known[number]
            if row["raw_row"] != region["raw_row"] or row["code"] != code:
                raise ValueError(f"The source Void changed for {code} line {number}")
            group, basis = classification(row, recent, visual)
            grouped[split][group] += 1
            evidence[split][basis] += 1
            image_groups[group] += 1
            regions.append({"code": code, "image_id": key, "split": split, "source_split": image["source_split"],
                            "source_line": number, "source_shape": row["source_shape"],
                            "group": f"G{group}", "label": GROUPS[group], "evidence": basis,
                            "prior_verdict": row["prior_verdict"], "current_g1_box": row["current_box"],
                            "source_label_path": original["relative_label_path"], "source_void_row": region["raw_row"]})
            render.append({"line": number, "group": group, "evidence": basis,
                           "box": region["bounds"], "poly": region["polygon"]})
        if not bounds:
            empty_codes.append(code)
        image_rows.append({"code": code, "image_id": key, "split": split, "source_void": len(bounds),
                           **{f"G{g}": image_groups[g] for g in GROUPS}})
        image_url = (os.path.relpath(root / original["relative_image_path"], destination).replace("\\", "/")
                     if split == "held" else f"../images/{code}.jpg")
        viewer.append({"code": code, "split": split, "image": image_url,
                       "width": int(original["width"]), "height": int(original["height"]),
                       "source_count": len(bounds), "regions": render})
    if len(regions) != len(source):
        raise ValueError("Output region count differs from the source Void inventory")
    if version == "v2" and any(evidence[split]["unreviewed"] for split in SPLITS):
        raise ValueError("The completed audit still contains source Void regions without a review")

    with TemporaryDirectory(prefix="poli_group_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "groups"
        stage.mkdir()
        write_csv(stage / "phan_nhom_void.csv", regions)
        write_csv(stage / "theo_anh.csv", image_rows)
        write_json(stage / "audit.json", {"source": "policenta_v15", "images": len(images), "void_regions": len(regions),
                   "empty_source_images": empty_codes, "groups_by_split": grouped, "evidence_by_split": evidence,
                   "source_void_inventory_sha256": sha256(root / AUDIT / "void_nguon.csv"),
                   "manifest_sha256": manifest["manifest_sha256"]})
        write_json(stage / "ra_truc_quan_bo_sung.json", {f"{code} N{line}": g for (code, line), g in sorted(visual.items())})
        write_report(stage, grouped, evidence, empty_codes)
        template = (root / "templates/policenta_void_groups.html").read_text(encoding="utf-8")
        marker = "/*__VOID_GROUP_ITEMS__*/"
        if template.count(marker) != 1:
            raise ValueError("Expected a single source Void catalog marker")
        payload = json.dumps(viewer, ensure_ascii=False).replace("<", "\\u003c")
        (stage / "tra_cuu.html").write_text(template.replace(marker, payload), encoding="utf-8")
        stage.rename(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--visual", action="append", default=[], help="Project-relative mapping of source lines to reviewed groups")
    parser.add_argument("--version", choices=("v1", "v2"), default="v2")
    args = parser.parse_args()
    print(prepare(configure(), args.visual, args.version))


if __name__ == "__main__":
    main()
