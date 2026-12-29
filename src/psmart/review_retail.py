"""Prepare numbered Retail v2 annotations and record visual corrections."""

from collections import Counter
import csv
import io
import json
import math
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, sha256
from .contact_sheet import COLUMNS, ROWS_PER_PAGE, write_contact_sheets
from .numbered_review_images import draw_numbered_photo
from .review_policenta import publish


SELECTION = Path("data/manifests/retail_v2_dedup_001.csv")
INPUT = Path("data/working/label_review/retail_v2_dedup_001")
WORK = Path("data/working/label_review/retail_v2_review_001")
EXAMPLES = ("train_137_jpg", "train_834_jpg", "train_689_jpg", "val_42_jpg")
GROUPS = {
    1: "Trống thật", 2: "Hở giữa", 3: "Hở trên",
    4: "Nghi vơi", 5: "Nghi vơi sâu", 6: "Chưa rõ",
}


def width(box):
    return box[2] - box[0]


def height(box):
    return box[3] - box[1]


def overlap(a, b):
    return (
        max(0, min(a[2], b[2]) - max(a[0], b[0]))
        * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    )


def same_level(a, b):
    return abs(a[3] - b[3]) <= 0.24 * min(height(a), height(b))


def source_regions(path, image_width, image_height):
    regions, products = [], []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        class_id, *tokens = line.split()
        values = [float(value) for value in tokens]
        if class_id not in {"0", "1"} or not all(math.isfinite(value) for value in values):
            raise ValueError(f"Invalid source label at {path}:{number}")
        polygon = None
        if len(values) == 4:
            x, y, w, h = values
            bounds = (
                max(0, (x - w / 2) * image_width), max(0, (y - h / 2) * image_height),
                min(image_width, (x + w / 2) * image_width),
                min(image_height, (y + h / 2) * image_height),
            )
        elif len(values) >= 6 and len(values) % 2 == 0 and all(0 <= value <= 1 for value in values):
            polygon = [(x * image_width, y * image_height) for x, y in zip(values[::2], values[1::2], strict=True)]
            xs, ys = zip(*polygon)
            bounds = (min(xs), min(ys), max(xs), max(ys))
        else:
            raise ValueError(f"Unsupported source geometry at {path}:{number}")
        if width(bounds) <= 0 or height(bounds) <= 0:
            raise ValueError(f"Empty source geometry at {path}:{number}")
        if class_id == "0":
            regions.append({"bounds_xyxy_px": bounds, "polygon_xy_px": polygon, "source_line": number})
        else:
            products.append(bounds)

    regions.sort(key=lambda row: (row["bounds_xyxy_px"][1], row["bounds_xyxy_px"][0], row["source_line"]))
    return regions, sorted(products)


def region_code(number):
    code = ""
    while number:
        number, letter = divmod(number - 1, 26)
        code = chr(65 + letter) + code
    return code


def suggest_group(box, products):
    area = width(box) * height(box)
    if any(overlap(box, product) > area * 0.18 for product in products):
        return 6, "Khung giao với nhãn sản phẩm. Cần xem ranh giới vùng trống."

    left, right = [], []
    for product in products:
        if not same_level(box, product) or height(box) < 0.45 * height(product):
            continue
        if abs(product[2] - box[0]) <= width(product) * 0.50:
            left.append(product)
        if abs(product[0] - box[2]) <= width(product) * 0.50:
            right.append(product)
    neighbors = sorted(left, key=lambda p: abs(p[2] - box[0]))[:1]
    neighbors += sorted(right, key=lambda p: abs(p[0] - box[2]))[:1]
    if neighbors:
        relative_width = width(box) / median(map(width, neighbors))
        relative_height = height(box) / median(map(height, neighbors))
        if relative_width >= 0.8 and 0.65 <= relative_height <= 1.35:
            return 1, "Nhãn nguồn lộ vị trí ngang với đáy hàng kề, đủ bề rộng bày hàng."
        if len(neighbors) == 2 and relative_width <= 0.33:
            return 2, "Vùng hẹp so với mặt hàng hai bên cùng tầng."

    below = [
        product for product in products
        if box[0] <= (product[0] + product[2]) / 2 <= box[2]
        and 0 <= product[1] - box[3] <= height(box) * 0.55
        and height(box) <= height(product) * 0.24
    ]
    if len(below) >= 2:
        return 3, "Dải thấp phía trên nhiều sản phẩm cùng hàng."
    return 6, "Nhãn nguồn cần xem mặt đỡ, vật che và cách bày hàng."


def suggest_missing(regions, products):
    """Look for likely unmarked spaces between two similarly sized product fronts."""
    existing = [region["bounds_xyxy_px"] for region in regions]
    candidates = []
    for index, left in enumerate(products):
        if width(left) < 9 or height(left) < 15:
            continue
        for right in products[index + 1:]:
            gap = right[0] - left[2]
            if gap > 2.5 * width(left):
                break
            if gap < 0.85 * max(width(left), width(right)) or not same_level(left, right):
                continue
            small, large = sorted((height(left), height(right)))
            if small < 0.8 * large or abs(left[1] - right[1]) > 0.24 * small:
                continue
            box = (left[2], max(left[1], right[1]), right[0], min(left[3], right[3]))
            area = width(box) * height(box)
            if any(overlap(box, product) > area * 0.12 for product in products):
                continue
            if any(overlap(box, empty) > 0.20 * min(area, width(empty) * height(empty)) for empty in existing):
                continue
            candidates.append(box)
    selected = []
    for box in sorted(candidates, key=lambda b: width(b) * height(b), reverse=True):
        if any(overlap(box, other) > 0 for other in selected):
            continue
        selected.append(box)
        if len(selected) == 2:
            break
    return selected


def verified_asset(root, row, path_field, hash_field, folder):
    path = project_path(root, row[path_field])
    if not path.is_relative_to(project_path(root, INPUT / folder)) or sha256(path) != row[hash_field]:
        raise ValueError(f"Unexpected Retail working asset: {path}")
    return path


def prepare_image(root, row, image_size, decision):
    label = verified_asset(root, row, "working_label_path", "label_sha256", "labels")
    regions, products = source_regions(label, *image_size)
    counts = Counter("polygon" if region["polygon_xy_px"] else "box" for region in regions)
    if (counts["box"], counts["polygon"], len(products)) != (
        int(row["empty_boxes"]), int(row["empty_polygons"]), int(row["object_labels"]),
    ):
        raise ValueError(f"Label counts differ from the selection: {label}")
    for number, region in enumerate(regions, 1):
        group, reason = suggest_group(region["bounds_xyxy_px"], products)
        region.update(id=region_code(number), group=group, reason=reason, method="source_proposal", proposal=True)

    for number, bounds in enumerate(suggest_missing(regions, products), 1):
        regions.append({
            "id": f"M{number}", "group": 1, "bounds_xyxy_px": bounds, "proposal": True,
            "reason": "Ứng viên nằm giữa hai mặt hàng cùng tầng. Cần xem ảnh để xác nhận.",
            "method": "layout_proposal", "source_line": None, "polygon_xy_px": None,
        })

    if decision:
        if decision["image_id"] != row["image_id"]:
            raise ValueError("Visual decision points to a different Retail image")
        indexed = {region["id"]: region for region in regions}
        for code, reviewed in decision["regions"].items():
            group = reviewed["group"]
            if group not in {*GROUPS, None} or not reviewed["reason"].strip():
                raise ValueError(f"Invalid visual decision: {code}")
            region = indexed.get(code)
            if region is None:
                if not code.startswith("V") or "bounds_xyxy_px" not in reviewed:
                    raise ValueError(f"Unknown region: {code}")
                region = {"id": code, "source_line": None, "polygon_xy_px": None}
                regions.append(region)
            if "bounds_xyxy_px" in reviewed:
                x1, y1, x2, y2 = reviewed["bounds_xyxy_px"]
                if not (0 <= x1 < x2 <= image_size[0] and 0 <= y1 < y2 <= image_size[1]):
                    raise ValueError(f"Visual coordinates outside the photo: {code}")
                region.pop("polygon_xy_px", None)
            region.update(reviewed, method="visual", proposal=False)
    return regions


def yolo_draft(regions, image_size):
    lines = []
    for region in regions:
        if region["group"] != 1 or region["proposal"]:
            continue
        x1, y1, x2, y2 = region["bounds_xyxy_px"]
        w, h = image_size
        corners = (max(x1 / w, 1e-10), max(y1 / h, 1e-10), min(x2 / w, 1 - 1e-10), min(y2 / h, 1 - 1e-10))
        a, b, c, d = corners
        lines.append("0 " + " ".join(f"{value:.12f}" for value in ((a + c) / 2, (b + d) / 2, c - a, d - b)))
    return ("\n".join(lines) + "\n").encode() if lines else b""


def csv_bytes(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")


def review(root):
    work = project_path(root, WORK)
    for directory in ("overlays", "draft_labels", "sheets"):
        project_path(root, work / directory).mkdir(parents=True, exist_ok=True)
    decision_path = project_path(root, work / "visual_decisions.json")
    decisions = json.loads(decision_path.read_text(encoding="utf-8")) if decision_path.exists() else {}
    records = read_csv(project_path(root, SELECTION))
    if not records or len({row["image_id"] for row in records}) != len(records):
        raise ValueError("Expected a nonempty, unique Retail selection manifest")
    example_order = {name: number for number, name in enumerate(EXAMPLES)}
    records.sort(key=lambda row: (
        example_order.get(row["original_filename"].split(".rf.")[0], len(EXAMPLES)),
        row["source_split"] == "test", row["original_filename"],
    ))
    photos, manifest, ledger = [], [], []
    group_totals = {"proposed": Counter(), "visual": Counter()}
    for number, row in enumerate(records, 1):
        item_id = f"RT{number:03d}"
        decision = decisions.get(item_id)
        image_size = int(row["width"]), int(row["height"])
        photo = verified_asset(root, row, "working_image_path", "sha256", "images")
        regions = prepare_image(root, row, image_size, decision)
        overlay = project_path(root, work / "overlays" / f"{item_id}.jpg")
        caption = f"{item_id}   {row['original_filename'].split('.rf.')[0]}"
        if not (int(row["empty_boxes"]) or int(row["empty_polygons"])):
            caption += "   |   0 empty (source)"
        publish(overlay, draw_numbered_photo(photo, caption, regions))
        photos.append((item_id, overlay, row["original_filename"]))
        label = project_path(root, work / "draft_labels" / f"{item_id}.txt")
        contents = yolo_draft(regions, image_size)
        if contents:
            publish(label, contents)
        else:
            label.unlink(missing_ok=True)
        manifest.append({
            "review_id": item_id, "image_number": number, "image_id": row["image_id"],
            "source": row["source"], "source_split": row["source_split"], "group_id": row["group_id"],
            "image_path": row["working_image_path"], "source_label_path": row["relative_label_path"],
            "source_empty_boxes": row["empty_boxes"], "source_empty_polygons": row["empty_polygons"],
            "reviewed_visually": bool(decision), "visual_note": decision.get("note", "") if decision else "",
            "proposed_regions": sum(region["proposal"] for region in regions),
            "visual_regions": sum(not region["proposal"] for region in regions),
            "draft_box_count": contents.count(b"\n"),
            "draft_label_path": label.relative_to(root).as_posix() if contents else "",
            "overlay_path": overlay.relative_to(root).as_posix(),
        })
        for region in regions:
            group = region["group"]
            state = "proposed" if region["proposal"] else "visual"
            group_totals[state][str(group) if group is not None else "X"] += 1
            ledger.append({
                "review_id": item_id, "image_id": row["image_id"], "region_id": region["id"],
                "group": group if group is not None else "X", "status": state, "method": region["method"],
                "source_line": region["source_line"], "bounds_xyxy_px": json.dumps(region["bounds_xyxy_px"]),
                "polygon_xy_px": json.dumps(region.get("polygon_xy_px")), "reason": region["reason"],
            })

    if set(decisions) - {row["review_id"] for row in manifest}:
        raise ValueError("Visual decisions contain unknown Retail images")
    summary = {
        "images": len(manifest),
        "images_without_source_empty": sum(
            int(row["source_empty_boxes"]) + int(row["source_empty_polygons"]) == 0 for row in manifest
        ),
        "visually_reviewed_images": sum(row["reviewed_visually"] for row in manifest),
        "source_empty_regions": sum(
            int(row["source_empty_boxes"]) + int(row["source_empty_polygons"]) for row in manifest
        ),
        "suggested_extra_regions": sum(row["method"] == "layout_proposal" for row in ledger),
        "draft_images": sum(bool(row["draft_box_count"]) for row in manifest),
        "draft_boxes": sum(row["draft_box_count"] for row in manifest),
        "groups": group_totals,
    }
    publish(work / "manifest.csv", csv_bytes(manifest))
    publish(work / "regions.csv", csv_bytes(ledger))
    publish(work / "summary.json", (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return photos, summary


def main():
    root = configure()
    photos, summary = review(root)
    work = project_path(root, WORK)
    with TemporaryDirectory(dir=project_path(root, ".cache/tmp"), prefix="retail_review_") as scratch:
        sheets = write_contact_sheets(photos, Path(scratch), title="Retail v2 | PS MART")
        for page in sheets:
            publish(work / "sheets" / page.name, page.read_bytes())
    page_size = COLUMNS * ROWS_PER_PAGE
    legend = " · ".join(f"{group} {name}" for group, name in GROUPS.items())
    heading = [
        "# Nhãn làm việc Retail v2", "", f"**{legend}**", "",
        "Ảnh có mã từ RT001 theo danh mục đã lọc. Mỗi vùng có mã riêng, ví dụ A=1.",
        "Dấu ? đi cùng các đề xuất dựa vào nhãn nguồn hoặc cách xếp nhãn sản phẩm.",
        "M là vùng đề xuất thêm theo bố trí hàng. V là vùng bổ sung khi xem ảnh.",
        "X là khung đã xem và loại. Chỉ khung nhóm 1 đã xem trực quan vào draft_labels.", "",
        f"Đã đánh số {summary['images']} ảnh. Đã rà trực quan {summary['visually_reviewed_images']} ảnh.",
        f"Đã lưu {summary['draft_boxes']} khung Trống thật nháp trên {summary['draft_images']} ảnh.",
        f"Có {summary['images_without_source_empty']} ảnh nguồn chỉ đánh dấu sản phẩm, đang chờ kết luận toàn ảnh.", "",
        "[Danh mục ảnh](manifest.csv) · [Danh mục vùng](regions.csv) · [Ảnh đánh số](overlays) · [Số liệu](summary.json)", "",
        "## Các bảng ảnh", "",
    ]
    for index, page in enumerate(sheets):
        first = photos[index * page_size][0]
        last = photos[min((index + 1) * page_size, len(photos)) - 1][0]
        heading.append(f"- [{first}–{last}](sheets/{page.name})")
    publish(work / "README.md", ("\n".join(heading) + "\n").encode("utf-8"))
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
