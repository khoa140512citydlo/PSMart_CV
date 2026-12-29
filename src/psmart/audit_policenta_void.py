"""Trace every Policenta annotation back to a source Void before exporting a review draft."""

from collections import Counter, defaultdict
import json
from math import isfinite
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import box_corners, label_bytes, read_csv, read_json, sha256, validate_splits, write_json
from .gap_review import _encode_box, public_source, write_csv
from .recheck_policenta import DESTINATION as REVIEW, SOURCE, audit_source, held_images, inspect_pair
from .review_policenta import WORK


DESTINATION = REVIEW / "doi_chieu_void_toan_bo_v1"
MIN_IOU = 0.50
MIN_MARGIN = 0.05
SPLITS = ("train", "val", "test", "held")
GROUP_NAMES = {None: "Khung loại", 1: "Trống thật", 2: "Hở giữa", 3: "Hở trên",
               4: "Nghi vơi", 5: "Nghi vơi sâu", 6: "Chưa rõ"}


def source_regions(path):
    regions = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        fields = line.split()
        if not fields:
            continue
        values = [float(value) for value in fields[1:]]
        if fields[0] != "0" or not all(map(isfinite, values)):
            raise ValueError(f"Invalid source Void: {path}:{number}")
        if len(values) == 4:
            x, y, width, height = values
            bounds = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
            polygon = []
        elif len(values) >= 6 and len(values) % 2 == 0:
            xs, ys = values[::2], values[1::2]
            bounds = (min(xs), min(ys), max(xs), max(ys))
            polygon = list(zip(xs, ys, strict=True))
        else:
            raise ValueError(f"Unsupported source Void format: {path}:{number}")
        left, top, right, bottom = bounds
        if not (-1e-6 <= left < right <= 1 + 1e-6 and -1e-6 <= top < bottom <= 1 + 1e-6):
            raise ValueError(f"Invalid source Void bounds: {path}:{number}")
        regions.append({"line": number, "bounds": tuple(max(0.0, min(1.0, v)) for v in bounds),
                        "polygon": polygon, "raw_row": line.strip()})
    return regions


def prior_regions(record, width, height):
    region_bounds = []
    for region in record.get("regions", []):
        bounds = region.get("bounds_xyxy_px")
        if bounds is None:
            continue
        left, top, right, bottom = bounds
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError("Prior assessment has an invalid region")
        region_bounds.append({**region, "bounds": (left / width, top / height, right / width, bottom / height)})
    return region_bounds


def best_unambiguous(scores, indices):
    choices = sorted(((float(scores[i]), i) for i in indices if scores[i] >= MIN_IOU), reverse=True)
    if not choices:
        return None
    best, index = choices[0]
    if len(choices) > 1:
        runner_up = choices[1][0]
        if best - runner_up < MIN_MARGIN and not (best > 1 - 1e-9 and runner_up <= 1 - 1e-9):
            return None
    return index


def associate(sources, targets):
    """Match reciprocal best overlaps, leaving ties and competing regions for review."""
    import numpy as np

    from .detection_metrics import _pairwise_iou

    matrix = _pairwise_iou(np.asarray(sources, dtype=float).reshape(-1, 4), targets)
    left, right = set(range(len(sources))), set(range(len(targets)))
    matches = {}
    while left and right:
        candidate_left = {i: best_unambiguous(matrix[i], right) for i in left}
        candidate_right = {j: best_unambiguous(matrix[:, j], left) for j in right}
        pairs = [(i, j) for i, j in candidate_left.items() if j is not None and candidate_right[j] == i]
        if not pairs:
            break
        for i, j in pairs:
            matches[i] = j
            left.remove(i)
            right.remove(j)
    return matches, matrix


def best_overlap(values):
    return float(max(values, default=0.0))


def contained_label(source, current):
    sl, st, sr, sb = source
    left, top, right, bottom = current
    encoded = _encode_box([max(sl, left), max(st, top), min(sr, right), min(sb, bottom)])
    nl, nt, nr, nb = box_corners(encoded)
    if nl < sl - 2e-10 or nt < st - 2e-10 or nr > sr + 2e-10 or nb > sb + 2e-10:
        raise ValueError("Draft box extends beyond the corresponding source Void bounds")
    return encoded


def csv_coords(bounds):
    return {key: round(value, 10) for key, value in zip(("left", "top", "right", "bottom"), bounds, strict=True)}


def inspect_image(source, current, prior):
    bounds = [entry["bounds"] for entry in source]
    g1_matches, ious = associate(bounds, current)
    history_matches, _ = associate(bounds, [entry["bounds"] for entry in prior])
    g1_by_index = {j: i for i, j in g1_matches.items()}
    source_rows = []
    current_rows = []
    draft = []
    for i, region in enumerate(source):
        history_index = history_matches.get(i)
        group = prior[history_index]["group"] if history_index is not None else ""
        j = g1_matches.get(i)
        if j is not None:
            status = "g1_voi_void" if history_index is None or group == 1 else "xung_dot_nhom_ra"
        elif best_overlap(ious[i]) >= MIN_IOU:
            status = "lien_ket_chua_ro"
        else:
            status = "co_nhom_ra_truoc" if history_index is not None else "chua_tim_thay_nhan_ra"
        source_rows.append({"status": status, "current_box": j + 1 if j is not None else "",
                            "history_group": group, "history_label": GROUP_NAMES[group] if history_index is not None else "",
                            "source_line": region["line"], "source_shape": "polygon" if region["polygon"] else "box",
                            "best_g1_iou": round(best_overlap(ious[i]), 6), "raw_row": region["raw_row"],
                            **csv_coords(region["bounds"])})
    for j, coords in enumerate(current):
        i = g1_by_index.get(j)
        if i is not None:
            status = source_rows[i]["status"]
        else:
            status = "lien_ket_chua_ro" if best_overlap(ious[:, j]) >= MIN_IOU else "chua_tim_thay_void"
        yolo = contained_label(source[i]["bounds"], coords) if status == "g1_voi_void" else ""
        if yolo:
            draft.append(yolo)
        current_rows.append({"current_box": j + 1, "status": status,
                             "source_line": source[i]["line"] if i is not None else "",
                             "best_void_iou": round(best_overlap(ious[:, j]), 6), "draft_label": yolo, **csv_coords(coords)})
    return source_rows, current_rows, draft


def write_report(stage, summary):
    heading = ["# Đối chiếu toàn bộ nhãn Policenta theo Void nguồn", "",
        "| Tập | Ảnh | Void gốc | Void ghép G1 hiện tại | Trong đó xung đột nhóm rà | Void chưa ghép G1 | G1 hiện tại chưa có Void khớp chắc | Khung xuất nháp |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for split, stats in summary["splits"].items():
        heading.append(f"| {split} | {stats['images']} | {stats['source_void']} | {stats['matched']} | "
                       f"{stats['conflicts']} | {stats['source_void'] - stats['matched']} | "
                       f"{stats['current_g1'] - stats['matched']} | {stats['draft']} |")
    active = Counter()
    for split in ("train", "val", "test"):
        active.update(summary["splits"][split])
    heading.append(f"| **Đang dùng** | {active['images']} | {active['source_void']} | {active['matched']} | "
                   f"{active['conflicts']} | {active['source_void'] - active['matched']} | "
                   f"{active['current_g1'] - active['matched']} | {active['draft']} |")
    heading.extend(["",
        "Đối chiếu từng ảnh, ghép một-một với IoU tối thiểu 0,50. Chỉ nhận cặp khớp hai chiều đủ rõ. "
        "Những liên kết gần hòa được giữ riêng để xác nhận. Nhãn đa giác dùng khung bao của chính đa giác nguồn để so.",
        "",
        "Bản nháp chỉ lấy G1 hiện hành có cặp Void gốc và không xung đột với nhóm đã ghi. "
        "Giữ phần giao của hai khung để biên nháp nằm trong giới hạn Void nguồn. "
        "Tệp nháp không xuất nhãn rỗng và không chứa ảnh giữ riêng. Các nhãn nguồn từng được chốt theo lô vẫn mang nguồn gốc đó.",
        "",
        "Số khung chưa ghép G1 gồm các vùng thuộc nhóm khác, vùng từng bị loại và vùng chưa xác định được. "
        "Số G1 chưa tìm được Void tương ứng cũng gồm các trường hợp biên hoặc liên kết chưa rõ. "
        "Đây là kiểm tra liên kết nhãn và hồ sơ, còn tính đúng về hình ảnh cần được duyệt riêng.",
        "",
        "[Tra ảnh](tra_cuu.html) · [Void từng vùng](void_nguon.csv) · [G1 hiện tại](g1_hien_tai.csv) · [Theo ảnh](theo_anh.csv) · [Số liệu](audit.json)", ""])
    (stage / "bao_cao.md").write_text("\n".join(heading), encoding="utf-8")


def prepare(root):
    destination = project_path(root, DESTINATION)
    if destination.exists():
        raise FileExistsError(destination)
    source_data, active, provenance = public_source(root)
    active = [row for row in active if row["source"] == SOURCE]
    validate_splits(active, grouped=True)
    active_by_id = {row["image_id"]: row for row in active}
    raw, raw_summary = audit_source(root)
    held = {row["image_id"]: row for row in held_images(root, raw, active_by_id.keys())}
    catalog_file = root / REVIEW / "nhan_theo_anh.csv"
    catalog_lock = read_json(root / REVIEW / "review_lock.json")
    if sha256(catalog_file) != catalog_lock["files_sha256"]["nhan_theo_anh.csv"]:
        raise ValueError("The Policenta review catalog has changed")
    catalog = {row["image_id"]: row for row in read_csv(catalog_file)}
    if (set(catalog) != set(active_by_id)
        or any(catalog_lock[key] != value for key, value in provenance.items())):
        raise ValueError("The Policenta review catalog is for a different locked dataset")
    history_path = root / WORK / "decisions.json"
    history = read_json(history_path)
    all_source, all_current, all_images, viewer = [], [], [], []
    raw_statuses, current_statuses = defaultdict(Counter), defaultdict(Counter)
    stats = {split: Counter(images=0, source_void=0, current_g1=0, matched=0, conflicts=0, draft=0) for split in SPLITS}

    with TemporaryDirectory(prefix="void_audit_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "audit"
        stage.mkdir()
        pending = sorted(raw, key=lambda key: catalog[key]["code"] if key in catalog else "Z" + key)
        held_count = 0
        for key in pending:
            original = raw[key]
            label = root / original["relative_label_path"]
            regions = source_regions(label)
            prior = history.get(key, {})
            earlier = prior_regions(prior, int(original["width"]), int(original["height"]))
            active_row = active_by_id.get(key)
            if active_row:
                _, current = inspect_pair(source_data, active_row, original)
                split = active_row["split"]
                code = catalog[key]["code"]
                image_url = "../" + catalog[key]["image"]
            else:
                split = "held"
                held_count += 1
                code = f"H{held_count:03d}"
                current = []
                image_url = os.path.relpath(root / original["relative_image_path"], destination).replace("\\", "/")
            sources, labels, draft = inspect_image(regions, current, earlier)
            stats[split].update(images=1, source_void=len(regions), current_g1=len(labels), draft=len(draft))
            matched = sum(bool(row["current_box"]) for row in sources)
            conflicts = sum(row["status"] == "xung_dot_nhom_ra" for row in sources)
            stats[split].update(matched=matched, conflicts=conflicts)
            raw_statuses[split].update(row["status"] for row in sources)
            current_statuses[split].update(row["status"] for row in labels)
            fields = {"code": code, "image_id": key, "split": split, "source_split": original["source_split"]}
            all_source.extend({**fields, **row, "prior_verdict": prior.get("verdict", "")} for row in sources)
            all_current.extend({**fields, **row, "label_origin": active_row["label_origin"]} for row in labels)
            relative = f"nhan_nhap/{split}/{code}.txt" if draft else ""
            if draft:
                target = stage / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(label_bytes(draft))
            all_images.append({**fields, "source_void": len(regions), "current_g1": len(labels), "matched": matched,
                               "conflicts": conflicts, "draft_boxes": len(draft), "draft_label_file": relative,
                               "hold_reason": held.get(key, {}).get("reason", "")})
            viewer.append({"code": code, "split": split, "image": image_url,
                           "unmapped": len(regions) - matched, "conflicts": conflicts,
                           "source": [{"box": r["bounds"], "poly": r["polygon"], "kept": s["status"] == "g1_voi_void"}
                                      for r, s in zip(regions, sources, strict=True)],
                           "draft": [box_corners(row) for row in draft]})

        if sum(stats[split]["source_void"] for split in SPLITS) != len(all_source):
            raise ValueError("Incomplete source Void inventory")
        summary = {**provenance, "source": SOURCE, "raw_audit": raw_summary, "splits": stats,
                   "source_status_counts": raw_statuses, "current_status_counts": current_statuses,
                   "prior_decisions_sha256": sha256(history_path), "min_iou": MIN_IOU, "min_margin": MIN_MARGIN}
        write_csv(stage / "void_nguon.csv", all_source)
        write_csv(stage / "g1_hien_tai.csv", all_current)
        write_csv(stage / "theo_anh.csv", all_images)
        write_json(stage / "audit.json", summary)
        write_report(stage, summary)
        template = (root / "templates/policenta_void_audit.html").read_text(encoding="utf-8")
        marker = "/*__AUDIT_ITEMS__*/"
        if template.count(marker) != 1:
            raise ValueError("Expected one image catalog marker in the Void audit template")
        payload = json.dumps(viewer, ensure_ascii=False).replace("<", "\\u003c")
        (stage / "tra_cuu.html").write_text(template.replace(marker, payload), encoding="utf-8")
        stage.rename(destination)
    return destination


if __name__ == "__main__":
    print(prepare(configure()))
