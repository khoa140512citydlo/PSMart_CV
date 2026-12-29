"""Draw explicit group numbers on working dataset review images."""

import io
from collections import defaultdict
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .bootstrap import project_path
from .contact_sheet import write_contact_sheets


GROUP_COLORS = {
    1: "#76f1b7", 2: "#9bdff5", 3: "#9bdff5",
    4: "#ffd078", 5: "#ffd078", 6: "#ffd078", None: "#c7ced9",
}
NUMBER_NOTE = "Mỗi khung ghi mã vùng và số nhóm, ví dụ D=1. Chữ X là khung nguồn đã loại."
SHEET_NAMES = ("contact_sheet.jpg", "contact_sheet_01.jpg")
JPG_LINK = re.compile(r"\]\(([^:/()\\\s]+\.jpg)\)")


def tag_position(box, width, height, limit_x, limit_y, occupied):
    left, top, right, bottom = box
    offsets = [
        (left, top - height - 4), (right - width, top - height - 4),
        (right + 4, top), (left - width - 4, top),
        (left, bottom + 4), (right - width, bottom + 4), (left + 3, top + 3),
    ]
    search = (
        (x, y) for y in range(0, limit_y - height + 1, height + 4)
        for x in range(0, limit_x - width + 1, width + 4)
    )
    offsets.extend(sorted(search, key=lambda point: abs(point[0] - left) + abs(point[1] - top)))
    for x, y in offsets:
        x, y = max(0, min(x, limit_x - width)), max(0, min(y, limit_y - height))
        if all(
            x + width + 2 <= a or b + 2 <= x or y + height + 2 <= c or d + 2 <= y
            for a, c, b, d in occupied
        ):
            return x, y, x + width, y + height
    raise ValueError("Unable to place all review tags")


def draw_numbered_photo(source_path, item_id, regions):
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(source_path) as original:
        width, height = original.size
        photo = original.convert("RGB")
    photo.thumbnail((624, 624), Image.Resampling.LANCZOS)
    if max(photo.size) < 624:
        scale = 624 / max(photo.size)
        photo = photo.resize((round(photo.width * scale), round(photo.height * scale)), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(photo)
    font = ImageFont.load_default(size=20)
    boxes = []
    for region in regions:
        if region.get("bounds_xyxy_px") is None:
            continue
        left, top, right, bottom = region["bounds_xyxy_px"]
        box = (
            min(photo.width - 1, round(left * photo.width / width)),
            min(photo.height - 1, round(top * photo.height / height)),
            min(photo.width - 1, round(right * photo.width / width)),
            min(photo.height - 1, round(bottom * photo.height / height)),
        )
        group = region["group"]
        color = GROUP_COLORS[group]
        suffix = "?" if region.get("proposal") else ""
        boxes.append((box, f"{region['id']}={group if group is not None else 'X'}{suffix}", color))
        polygon = region.get("polygon_xy_px")
        if polygon:
            outline = [(round(x * photo.width / width), round(y * photo.height / height)) for x, y in polygon]
            outline.append(outline[0])
            draw.line(outline, fill="#17222e", width=5, joint="curve")
            draw.line(outline, fill=color, width=2, joint="curve")
        else:
            draw.rectangle(box, outline="#17222e", width=5)
            draw.rectangle(box, outline=color, width=2)

    positions = []
    for box, tag, color in boxes:
        tag_width = round(draw.textlength(tag, font=font)) + 13
        x1, y1, x2, y2 = tag_position(box, tag_width, 25, photo.width, photo.height, positions)
        positions.append((x1, y1, x2, y2))
        center = ((x1 + x2) // 2, (y1 + y2) // 2)
        left, top, right, bottom = box
        edge = (max(left, min(center[0], right)), max(top, min(center[1], bottom)))
        draw.line((center, edge), fill="#162232", width=5)
        draw.line((center, edge), fill=color, width=2)
        draw.rounded_rectangle((x1, y1, x2, y2), radius=4, fill="#14202d", outline=color, width=1)
        draw.text(center, tag, font=font, anchor="mm", fill=color)

    caption = Image.new("RGB", (photo.width, photo.height + 35), "#14202d")
    header = ImageDraw.Draw(caption)
    header.text((10, 17), item_id, font=font, anchor="lm", fill="white")
    caption.paste(photo, (0, 35))
    with io.BytesIO() as output:
        caption.save(output, format="JPEG", quality=94, subsampling=0)
        return output.getvalue()


def refresh_pending_sheet(root, directory, active_images, publish):
    page = directory / "review.md"
    if not page.is_file():
        return 0
    content = page.read_text(encoding="utf-8")
    names = JPG_LINK.findall(content)
    sheet = next((directory / name for name in SHEET_NAMES if name in names), None)
    photos = [
        directory / name for name in dict.fromkeys(names)
        if (directory / name) in active_images
    ]
    if NUMBER_NOTE not in content:
        old = "Mỗi ảnh chỉ đánh chữ vào các vùng đang có câu hỏi."
        previous_note = "Mỗi khung ghi mã vùng và số nhóm, ví dụ D=1. Dấu × là khung nguồn đã loại."
        if previous_note in content:
            content = content.replace(previous_note, NUMBER_NOTE)
        elif old in content:
            content = content.replace(old, NUMBER_NOTE)
        else:
            legend = next((line for line in content.splitlines() if line.startswith("**1 Trống thật")), "")
            if legend:
                content = content.replace(legend, f"{legend}\n\n{NUMBER_NOTE}", 1)
        publish(page, content.encode("utf-8"))
    if sheet is None or not photos:
        return 0
    with TemporaryDirectory(dir=project_path(root, ".cache/tmp"), prefix="policenta-numbered-sheet-") as scratch:
        items = [(path.stem, path, "") for path in photos]
        pages = write_contact_sheets(items, Path(scratch))
        if len(pages) != 1:
            raise ValueError(f"Unexpected size of the question list in {page}")
        publish(sheet, pages[0].read_bytes())
    return 1


def refresh_numbered_images(root, review, records, decisions, previous, publish):
    rendered = 0
    changed_directories = set()
    pending_images = defaultdict(set)
    original_overlays = review / "policenta_01" / "overlays"
    for image_id, decision in decisions.items():
        if decision.get("origin") == "public_v0":
            continue
        evidence = project_path(root, decision["evidence_path"])
        if evidence.suffix.lower() != ".jpg" or not evidence.is_relative_to(review):
            continue
        if previous is None or previous.get(image_id) != decision:
            if evidence.parent == original_overlays:
                evidence = review / "policenta_01" / "ket_qua" / f"{decision['item_id']}.jpg"
                evidence.parent.mkdir(exist_ok=True)
            source = project_path(root, records[image_id]["relative_image_path"])
            item_id = decision.get("item_id", evidence.stem)
            publish(evidence, draw_numbered_photo(source, item_id, decision["regions"]))
            decision["evidence_path"] = evidence.relative_to(root).as_posix()
            rendered += 1
            changed_directories.add(evidence.parent)
        if decision["verdict"] == "pending_user":
            pending_images[evidence.parent].add(evidence)
    sheets = sum(
        refresh_pending_sheet(root, directory, pending_images[directory], publish)
        for directory in sorted(changed_directories)
    )
    return rendered, sheets
