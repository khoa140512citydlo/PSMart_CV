"""Show every original Void on the full Policenta training split."""

from collections import Counter
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_policenta_void_full import DESTINATION as FULL_DATASET
from .build_public_v0 import read_csv, read_json, sha256
from .gap_review import write_csv


DESTINATION = Path("outputs/audits/policenta_train_roles_001")
EXAMPLES = {"full": "P476", "regions_only": "P479", "none": "P211"}
NAMES = {"full": "Nhãn toàn ảnh", "regions_only": "Nhãn theo vùng", "none": "Chưa có vùng giám sát"}
COLORS = {"G1": "#56ebaa", "G2": "#54aaff", "G3": "#83d8f0",
          "G4": "#ffd46a", "G5": "#ff9f6d", "G6": "#dad0ff"}
LABELS = {"G1": "Trống thật", "G2": "Hở giữa", "G3": "Hở trên",
          "G4": "Nghi vơi", "G5": "Nghi vơi sâu", "G6": "Chưa rõ"}
BACKGROUND = "#152330"


def load(root, destination):
    dataset = project_path(root, FULL_DATASET)
    lock = read_json(dataset / "lock.json")
    for relative in ("manifest.csv", "annotations/train.json"):
        if sha256(dataset / relative) != lock["metadata_sha256"][relative]:
            raise ValueError(f"The full Policenta dataset changed: {relative}")
    rows = {row["image_id"]: row for row in read_csv(dataset / "manifest.csv") if row["split"] == "train"}
    items = []
    for record in read_json(dataset / "annotations/train.json"):
        row = rows[record["image_id"]]
        if row["background"] != record["background"] or len(record["voids"]) != int(row["source_voids"]):
            raise ValueError("Train status or source Void count differs from manifest")
        image = project_path(dataset, record["image"])
        if not image.is_file():
            raise FileNotFoundError(image)
        policy = record["background"]
        items.append({"code": row["code"], "status": policy,
                      "image": os.path.relpath(image, destination).replace("\\", "/"),
                      "width": record["width"], "height": record["height"], "example": row["code"] == EXAMPLES[policy],
                      "regions": [{"line": r["source_line"], "box": r["bounds"], "poly": r["polygon"],
                                   "group": r["group"], "role": r["role"]} for r in record["voids"]]})
    if len(items) != len(rows) or len({row["code"] for row in items}) != len(items):
        raise ValueError("The train preview catalog is incomplete")
    return items


def draw_examples(stage, destination, items):
    from PIL import Image, ImageDraw, ImageFont

    font_dir = Path(os.environ["WINDIR"]) / "Fonts"

    def font(size, bold=False):
        path = font_dir / ("segoeuib.ttf" if bold else "segoeui.ttf")
        return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size)

    def annotated(item, side):
        with Image.open((destination / item["image"]).resolve()) as source:
            photo = source.convert("RGB")
        if photo.size != (side, side):
            photo = photo.resize((side, side), Image.Resampling.BICUBIC)
        pen = ImageDraw.Draw(photo)
        scale = side // 416
        weight = 2 * scale
        height = 16 * scale
        label_font = font(12 * scale, True)
        taken = []
        for region in item["regions"]:
            x1, y1, x2, y2 = [round(min(side - 1, val * side)) for val in region["box"]]
            color = COLORS[region["group"]]
            if region["poly"]:
                pts = [(x * side, y * side) for x, y in region["poly"]]
                pen.line(pts + [pts[0]], fill=color, width=weight)
            else:
                pen.rectangle((x1, y1, x2, y2), outline=color, width=weight)
            caption = f"N{region['line']} {region['group']}"
            width = round(pen.textlength(caption, font=label_font)) + 8 * scale
            for px, py in ((x1, y1 - height), (x1, y2 + 2), (x2 + 2, y1), (x1, y1 - 2 * height), (x1 - width, y1)):
                tx, ty = max(0, min(side - width, px)), max(0, min(side - height, py))
                if all(b <= tx or a >= tx + width or d <= ty or c >= ty + height for a, c, b, d in taken):
                    break
            tag = (tx, ty, tx + width, ty + height)
            taken.append(tag)
            pen.rectangle(tag, fill=BACKGROUND)
            pen.text((tx + 4 * scale, ty), caption, fill=color, font=label_font)
        return photo

    only_examples = {item["status"]: item for item in items if item["example"]}
    if set(only_examples) != set(EXAMPLES):
        raise ValueError("Missing representative images")
    counts = Counter(item["status"] for item in items)
    sheet = Image.new("RGB", (1280, 550), BACKGROUND)
    title = ImageDraw.Draw(sheet)
    title.text((12, 8), "Policenta · Ba mức nhãn trong tập train", fill="white", font=font(25, True))
    x = 12
    for group, label in LABELS.items():
        text = f"{group} {label}"
        title.text((x, 49), text, fill=COLORS[group], font=font(15, True))
        x += round(title.textlength(text, font=font(15, True))) + 20
    for i, status in enumerate(EXAMPLES):
        item = only_examples[status]
        x = 8 + i * 424
        heading = f"{item['code']} · {NAMES[status]} ({counts[status]} ảnh)"
        title.text((x + 5, 79), heading, fill="white", font=font(17, True))
        sheet.paste(annotated(item, 416), (x, 111))
        single = Image.new("RGB", (832, 888), BACKGROUND)
        ImageDraw.Draw(single).text((12, 12), heading, fill="white", font=font(24, True))
        single.paste(annotated(item, 832), (0, 56))
        single.save(stage / f"{item['code']}.jpg", quality=96)
    sheet.save(stage / "anh_mau.jpg", quality=96)


def build(root, destination):
    if destination.exists():
        raise FileExistsError(destination)
    items = load(root, destination)
    template = (root / "templates/policenta_train_roles.html").read_text(encoding="utf-8")
    marker = "/*__TRAIN_IMAGES__*/"
    if template.count(marker) != 1:
        raise ValueError("Expected one train image marker in the viewer")
    payload = json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")
    with TemporaryDirectory(prefix="train_roles_", dir=destination.parent) as temporary:
        stage = Path(temporary) / "preview"
        stage.mkdir()
        (stage / "tra_cuu.html").write_text(template.replace(marker, payload), encoding="utf-8")
        write_csv(stage / "danh_muc.csv", [{"code": i["code"], "status": i["status"], "image": i["image"],
                                           "void_count": len(i["regions"]),
                                           **{g: sum(r["group"] == g for r in i["regions"]) for g in LABELS}}
                                          for i in items])
        draw_examples(stage, destination, items)
        stage.rename(destination)


if __name__ == "__main__":
    root = configure()
    destination = project_path(root, DESTINATION)
    build(root, destination)
    print(destination)
