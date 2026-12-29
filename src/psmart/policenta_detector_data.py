"""Read the locked Policenta versioned package for the detector comparison."""

import hashlib
import json
import random

from .audit_policenta_void import GROUP_NAMES
from .bootstrap import project_path
from .build_public_v0 import read_csv, read_json


DATASET_NAME = "policenta_void_g1_g5_v2"
CLASS_NAMES = tuple(f"G{index} {GROUP_NAMES[index]}" for index in range(1, 6))
from .build_policenta_v3 import VERSION as DATASET_V3, NAMES as CLASS_NAMES_V3
SMOKE_IMAGES_PER_SPLIT = 12
CLASSES = {DATASET_NAME: CLASS_NAMES, DATASET_V3: CLASS_NAMES_V3}
LEGACY = {"public_v1","public_v4","public_v5","policenta_void_chot_v1","policenta_void_approved_v1"}


def read_class_names(dataset):
    import yaml

    expected = CLASSES.get(dataset.name)
    if not expected:
        raise ValueError("Unknown Policenta package")
    config = yaml.safe_load((dataset / "data_spec.yaml").read_text(encoding="utf-8"))
    if (config["names"] != dict(enumerate(expected)) or config["nc"] != len(expected)
        or config["annotation_scope"] != "original_source_void_only"
        or config["ignore_regions"] != "ignore_regions.json"):
        raise ValueError("Unexpected classes or supervision in the locked dataset")
    return expected


def comparison_rows(dataset, split):
    rows = [row for row in read_csv(dataset / "manifest.csv") if row["split"] == split]
    if dataset.name in LEGACY:
        return rows
    expected = read_class_names(dataset) if dataset.name != DATASET_NAME else CLASS_NAMES
    if split not in ("train", "val", "test"):
        raise ValueError("Supplementary Policenta images are for reference only")

    from PIL import Image

    ignored = read_json(dataset / "ignore_regions.json")
    for row in rows:
        image_id = row["image_id"]
        image = project_path(dataset, row["image_path"])
        label = project_path(dataset, row["label_path"])
        if image != dataset / "images" / split / f"{image_id}.jpg" or label != dataset / "labels" / split / f"{image_id}.txt":
            raise ValueError(f"Unexpected locked Policenta file path for {image_id}")
        with Image.open(image) as picture:
            width, height = picture.size
        label_data = label.read_bytes()
        label_rows = label_data.decode("ascii").splitlines()
        ignore_boxes = [item["bounds_xyxy"] for item in ignored.get(image_id, [])]
        if len(label_rows) != int(row["classified_voids"]) or len(ignore_boxes) != int(row["ignored_voids"]):
            raise ValueError(f"Labels disagree with the locked Policenta manifest for {image_id}")
        # Zero-class files carry no whole-image negative review for the five-class task.
        negative = False
        ignore_full_image = not label_rows
        if dataset.name == DATASET_V3:
            if row["confirmed_negative"] not in ("0","1") or row["ignore_full_image"] not in ("0","1"):
                raise ValueError("Missing explicit supervision state")
            negative = row["confirmed_negative"] == "1"
            ignore_full_image = row["ignore_full_image"] == "1"
            if (int(negative) + int(ignore_full_image) + bool(label_rows) != 1 or (negative and ignore_boxes)
                or row["annotation_scope"] != "original_source_void_only"
                or hashlib.sha256(label_data).hexdigest() != row["label_sha256"]
                or hashlib.sha256(image.read_bytes()).hexdigest() != row["sha256"]
                or any(int(x.split()[0]) not in range(len(expected)) for x in label_rows)
                or (width,height)!=(int(row["width"]),int(row["height"]))):
                raise ValueError("Invalid supervision, class or hash for " + image_id)
            row.update(confirmed_negative=negative, class_count=len(expected))
        row.update(width=width, height=height, label_sha256=hashlib.sha256(label_data).hexdigest(),
                   box_count=len(label_rows), label_rows=json.dumps(label_rows),
                   ignore_boxes=[[0.0, 0.0, 1.0, 1.0]] if ignore_full_image else ignore_boxes,
                   ignore_full_image=ignore_full_image)
    return rows


def smoke_rows(rows, seed):
    """Choose a repeatable short split covering every class and ignore-only images when available."""
    pool = list(rows)
    random.Random(seed).shuffle(pool)
    classes = {row["image_id"]: {int(label.split()[0]) for label in json.loads(row["label_rows"])} for row in pool}
    selected = {}

    def add_first(predicate, *, required=True):
        match = next((row for row in pool if predicate(row)), None)
        if match is not None:
            selected[match["image_id"]] = match
        elif required:
            raise ValueError("The locked split lacks a required class or ignored region for smoke testing")

    add_first(lambda row: row["ignore_boxes"] and not classes[row["image_id"]], required=False)
    add_first(lambda row: row["ignore_boxes"] and classes[row["image_id"]])
    covered = set().union(*(classes[key] for key in selected))
    for class_id in range(rows[0].get("class_count", len(CLASS_NAMES))):
        if class_id not in covered:
            add_first(lambda row: class_id in classes[row["image_id"]])
            covered.update(*(classes[key] for key in selected))
    for row in pool:
        if len(selected) == SMOKE_IMAGES_PER_SPLIT:
            break
        selected[row["image_id"]] = row
    return list(selected.values())