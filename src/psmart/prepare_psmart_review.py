"""Prepare the batch_001 human review on private working copies."""

from collections import defaultdict
import csv
from pathlib import Path
import shutil
import tempfile

from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256


MANIFEST = Path("data/manifests/psmart_batch_001.csv")
PLAN = Path("data/manifests/psmart_batch_001.review_plan.json")
RAW = Path("data/raw/psmart/batch_001")
WORK = Path("data/working/label_review/psmart_review_001")


def write_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def draw_groups(stage, groups):
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    cell_width, cell_height = 220, 182
    font = ImageFont.load_default(size=16)
    for start in range(0, len(groups), 6):
        rows = groups[start:start + 6]
        with Image.new("RGB", (cell_width * 6, cell_height * len(rows)), "#1e242d") as board:
            draw = ImageDraw.Draw(board)
            for index, group in enumerate(rows):
                row_y = index * cell_height
                for column, image_id in enumerate(group["images"]):
                    x = column * cell_width
                    with Image.open(stage / "images" / f"{image_id}.jpg") as image:
                        photo = ImageOps.contain(image, (cell_width - 8, cell_height - 27))
                    draw.text((x + 5, row_y + 2), f"{group['id']}  #{image_id}", fill="white", font=font)
                    board.paste(photo, (x + (cell_width - photo.width) // 2, row_y + 23))
            board.save(stage / "evidence" / f"groups_{start // 6 + 1:02d}.jpg", quality=92)


def draw_pilot(stage, cases):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=27)
    for case in cases:
        review_id = case["image"]
        with Image.open(stage / "images" / f"{review_id}.jpg") as source:
            image = source.convert("RGB")
        draw = ImageDraw.Draw(image)
        for name, (left, top, right, bottom) in case["regions_px"].items():
            if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
                raise ValueError(f"Candidate region outside #{review_id}")
            draw.rectangle((left, top, right, bottom), outline="#ffb942", width=4)
            tag_y = max(0, top - 36)
            draw.rectangle((left, tag_y, left + 33, tag_y + 36), fill="#26201a")
            draw.text((left + 6, tag_y + 1), name, fill="#ffca64", font=font)
        image.thumbnail((1280, 1200))
        image.save(stage / "evidence" / f"pilot_{review_id}.jpg", quality=94)


def prepare(root):
    from PIL import Image

    source_manifest = project_path(root, MANIFEST)
    initial_hash = sha256(source_manifest)
    manifest = read_csv(source_manifest)
    plan = read_json(project_path(root, PLAN))
    destination = project_path(root, WORK)
    if destination.exists():
        raise FileExistsError(f"Review already exists: {destination}")
    ids = {row["review_id"] for row in manifest}
    if len(manifest) != 49 or ids != {f"{number:03d}" for number in range(1, 50)}:
        raise ValueError("Expected all 49 existing review IDs in batch_001")
    group_ids = defaultdict(list)
    groups = plan["groups"]
    for group in groups:
        if set(group["images"]) - ids:
            raise ValueError(f"Unknown review ID in {group['id']}")
        for review_id in group["images"]:
            group_ids[review_id].append(group["id"])
    pilot = {case["image"]: case for case in plan["pilot"]}
    if (pilot.keys() | plan["image_notes"].keys()) - ids:
        raise ValueError("Unknown review ID in the review plan")

    raw = project_path(root, RAW)
    queue = []
    with tempfile.TemporaryDirectory(prefix="prepare_psmart_review_", dir=project_path(root, ".cache/tmp")) as temp:
        stage = Path(temp) / "review"
        (stage / "images").mkdir(parents=True)
        (stage / "evidence").mkdir()
        for row in manifest:
            review_id = row["review_id"]
            source = project_path(root, row["relative_image_path"])
            if (source.parent != raw or source.name != row["original_filename"] or row["source"] != "psmart"
                or row["import_batch"] != plan["batch"] or row["label_status"] != "unlabeled"):
                raise ValueError(f"Unexpected source or status for #{review_id}")
            if any(row[field] for field in ("relative_label_path", "label_sha256", "split", "box_count")):
                raise ValueError(f"Photo #{review_id} already has label or split information")
            working_name = f"images/{review_id}.jpg"
            shutil.copyfile(source, stage / working_name)
            if sha256(stage / working_name) != row["sha256"]:
                raise ValueError(f"Raw image hash changed for #{review_id}")
            with Image.open(stage / working_name) as image:
                image.load()
                if (image.format, image.size, image.getexif().get(274, 1)) != (
                    "JPEG", (int(row["width"]), int(row["height"])), 1
                ):
                    raise ValueError(f"Unexpected size or orientation for #{review_id}")
            note = plan["image_notes"].get(review_id, "")
            candidates = "/".join(group_ids[review_id])
            group_note = f"Ứng viên nhóm {candidates}. Xem {WORK.as_posix()}/group_candidates.csv." if candidates else ""
            row["notes"] = " ".join(item for item in (row["notes"], note, group_note) if item)
            evidence = f"evidence/pilot_{review_id}.jpg" if review_id in pilot else working_name
            queue.append({"review_id": review_id, "image_id": row["image_id"], "working_image": working_name,
                          "source_path": row["relative_image_path"], "sha256": row["sha256"],
                          "candidate_groups": candidates, "evaluation_intent": plan["review_intent"],
                          "label_status": row["label_status"], "priority": "pilot" if review_id in pilot else "pending",
                          "observation": note, "review_question": pilot.get(review_id, {}).get("question", ""),
                          "evidence_path": evidence})
        draw_groups(stage, groups)
        draw_pilot(stage, plan["pilot"])
        group_rows = [{"candidate_id": group["id"], "candidate_relation": group["relation"],
                       "member_review_ids": " ".join(group["images"]), "observation": group["note"],
                       "evidence_path": f"evidence/groups_{index // 6 + 1:02d}.jpg"}
                      for index, group in enumerate(groups)]
        review_items = [("group", group["candidate_id"], group["evidence_path"]) for group in group_rows]
        review_items.extend(("image", row["review_id"], row["evidence_path"]) for row in queue)
        write_csv(stage / "group_candidates.csv", group_rows)
        write_csv(stage / "review_queue.csv", queue)
        write_csv(stage / "review_log.csv", [{"item_type": kind, "item_id": item, "decision": "pending",
                  "reviewer": "", "reviewed_at": "", "reason": "", "evidence_path": evidence,
                  "reviewed_label_path": "", "shelf_id_confirmed": "", "session_id_confirmed": ""}
                  for kind, item, evidence in review_items])
        updated_manifest = Path(temp) / "manifest.csv"
        write_csv(updated_manifest, manifest)
        if sha256(source_manifest) != initial_hash:
            raise RuntimeError("The manifest changed while the review was being prepared")
        stage.rename(destination)
        updated_manifest.replace(source_manifest)
    print(f"Prepared {len(queue)} photos, {len(groups)} candidate groups and {len(pilot)} pilot images in {destination}")


if __name__ == "__main__":
    prepare(configure())
