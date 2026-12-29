"""One deterministic train-only sampling and augmentation policy for all V3 detectors."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from math import sqrt
import random


MAX_REPEAT = 3
GROUP_EXTRA = 2
MAX_CLIPPED_AREA = 0.10
LIGHT = {"brightness": 0.15, "contrast": 0.10, "degrees": 3.0, "scale": 0.10,
         "translate": 0.05, "horizontal_flip": 0.5}


def _classes(row):
    return [int(label.split()[0]) for label in json.loads(row["label_rows"])]


def _group(row):
    return row.get("sampling_group") or row["group_id"]


def check_supervision(row):
    """Do not let an unreviewed zero-label image become a training negative."""
    full, negative = row["ignore_full_image"], row["confirmed_negative"]
    ids = _classes(row)
    if (type(full) is not bool or type(negative) is not bool or len(ids) != int(row["box_count"])
            or any(i not in range(3) for i in ids) or sum((bool(ids), full, negative)) != 1
            or (negative and row["ignore_boxes"])):
        raise ValueError(f"Inconsistent V3 supervision for {row['image_id']}")


def epoch_order(rows, seed, epoch, policy):
    """Return N draws. Image prevalence counts a class only once per image."""
    if policy not in ("A", "B", "C", "D") or epoch < 1 or not rows or any(r["split"] != "train" for r in rows):
        raise ValueError("V3 sampling requires train rows, a positive epoch, and policy A, B, C or D")
    pool = {row["image_id"]: row for row in rows}
    if len(pool) != len(rows) or any(not _group(r) for r in rows):
        raise ValueError("Expected unique images and populated sampling groups")
    rng = random.Random(f"order:{seed}:{epoch}")
    order = sorted(pool)
    if policy in ("B", "D"):
        # Keep explicitly requested ignore-only smoke examples once, outside balancing.
        active = [key for key in order if not pool[key]["ignore_full_image"]]
        order = [key for key in order if pool[key]["ignore_full_image"]]
        observed = {key: set(_classes(pool[key])) for key in active}
        frequency = Counter(c for ids in observed.values() for c in ids)
        largest = max(frequency.values(), default=1)
        weights = {key: min(MAX_REPEAT, max((sqrt(largest / frequency[c]) for c in ids), default=1.0))
                   for key, ids in observed.items()}
        limits = Counter(_group(pool[key]) for key in active)
        images, groups = Counter(), Counter()
        while len(order) < len(rows):
            key = rng.choices(active, weights=[weights[k] for k in active], k=1)[0]
            group = _group(pool[key])
            order.append(key)
            groups[group] += 1
            images[key] += 1
            if groups[group] == limits[group] + GROUP_EXTRA:
                active = [k for k in active if _group(pool[k]) != group]
            elif images[key] == MAX_REPEAT:
                active.remove(key)
    rng.shuffle(order)
    return order


def _draw_transform(rng):
    def symmetric(name):
        return rng.uniform(-LIGHT[name], LIGHT[name])

    return dict(brightness=1 + symmetric("brightness"), contrast=1 + symmetric("contrast"),
                degrees=symmetric("degrees"), scale=1 + symmetric("scale"),
                dx=symmetric("translate"), dy=symmetric("translate"), flip=rng.random() < LIGHT["horizontal_flip"])


def transform(image, boxes, params):
    """Map every corner in pixel-edge coordinates, then warp pixel centers consistently.

    Input is RGB uint8. Normalized xyxy targets and ignore rectangles are concatenated
    before this call. Reject the whole draw if any region would be lost or cut heavily.
    """
    import cv2
    import numpy as np

    h, w = image.shape[:2]
    affine = cv2.getRotationMatrix2D((w / 2, h / 2), params["degrees"], params["scale"])
    affine[:, 2] += (w * params["dx"], h * params["dy"])
    if params["flip"]:
        affine[0] *= -1
        affine[0, 2] += w
    scale = np.array([w, h, w, h])
    xyxy = boxes * scale
    corners = xyxy[:, [0, 1, 2, 1, 2, 3, 0, 3]].reshape(-1, 4, 2)
    mapped = corners @ affine[:, :2].T + affine[:, 2]
    raw = np.concatenate((mapped.min(axis=1), mapped.max(axis=1)), axis=1) / scale
    clipped = np.clip(raw, 0, 1)
    ratios = ((clipped[:, 2:] - clipped[:, :2]) / (raw[:, 2:] - raw[:, :2])).prod(axis=1)
    info = {"params": params, "clipped_boxes": int((ratios < 1 - 1e-8).sum()), "rejected": False}
    if not np.isfinite(ratios).all() or (ratios < 1 - MAX_CLIPPED_AREA).any():
        info.update(rejected=True, reason="target_or_ignore_clipping", pixels_changed=False)
        return image, boxes, info
    # OpenCV indexes a pixel by its center at integer coordinates. Convert from edge space.
    warp = affine.copy()
    warp[:, 2] += affine[:, :2] @ np.array([0.5, 0.5]) - 0.5
    table = ((np.arange(256) - 127.5) * params["contrast"] + 127.5) * params["brightness"]
    colored = cv2.LUT(image, np.clip(np.rint(table), 0, 255).astype(np.uint8))
    result = cv2.warpAffine(colored, warp, (w, h), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(114, 114, 114))
    info.update(pixels_changed=not np.array_equal(image, result), edge_affine=affine.tolist())
    return result, clipped.astype(np.float32), info


@dataclass
class Draw:
    image: object
    boxes: object
    classes: object
    ignored: object
    full: bool


def _overlay(path, before, after, classes):
    """A paired, original-resolution view of the actual sample before native preprocessing."""
    from PIL import Image, ImageDraw

    h, w = before[0].shape[:2]
    panel = Image.new("RGB", (2 * w, h))
    for index, (image, regions) in enumerate((before, after)):
        frame = Image.fromarray(image)
        canvas = ImageDraw.Draw(frame)
        for i, (x1, y1, x2, y2) in enumerate(regions):
            kind = int(classes[i]) if i < len(classes) else 3
            color = ("#ff5433", "#00d6ff", "#6eff61", "#ffbb11")[kind]
            canvas.rectangle((x1 * w, y1 * h, x2 * w, y2 * h), outline=color, width=2)
            canvas.text((x1 * w, y1 * h), ("G1", "G2", "G3", "ignore")[kind], fill=color,
                        stroke_width=1, stroke_fill="black")
        panel.paste(frame, (index * w, 0))
    panel.save(path)


class TrainPolicy:
    """Materialize the same ordered RGB draws in the SSD loop and the YOLO dataset."""

    def __init__(self, rows, seed, policy, output):
        self.rows = {r["image_id"]: r for r in rows}
        if policy not in ("A", "B", "C", "D") or len(rows) != len(self.rows) or not rows:
            raise ValueError("Expected policy A-D and unique training images")
        for row in rows:
            if row["split"] != "train":
                raise ValueError("Only training images may enter the V3 training policy")
            check_supervision(row)
        self.seed = seed
        self.policy = policy
        self.directory = output / "policy"
        self.directory.mkdir()
        self.history = []
        self.previews = set()

    def begin(self, epoch):
        self.epoch = epoch
        self.order = epoch_order(list(self.rows.values()), self.seed, epoch, self.policy)
        self.draws = []
        self.seen = Counter()
        return self.order

    def load(self, key, path):
        import numpy as np
        from PIL import Image

        if path.stem != key or self.order[len(self.draws)] != key:
            raise RuntimeError("Training loader reordered the agreed draws")
        row = self.rows[key]
        with Image.open(path) as picture:
            if picture.size != (int(row["width"]), int(row["height"])) or picture.getexif().get(274, 1) != 1:
                raise ValueError(f"Unexpected source dimensions or orientation: {key}")
            image = np.array(picture.convert("RGB"))
        labels = np.asarray([line.split() for line in json.loads(row["label_rows"])], dtype=np.float64).reshape(-1, 5)
        classes, center, half = labels[:, 0].astype(np.int64), labels[:, 1:3], labels[:, 3:5] / 2
        targets = np.concatenate((center - half, center + half), axis=1)
        ignore = np.asarray(row["ignore_boxes"], dtype=np.float64).reshape(-1, 4)
        regions = np.concatenate((targets, ignore))
        if (not np.isfinite(regions).all() or (regions < -1e-6).any() or (regions > 1 + 1e-6).any()
                or (regions[:, 2:] <= regions[:, :2]).any()):
            raise ValueError(f"Invalid supervision geometry for {key}")
        regions = np.clip(regions, 0, 1).astype(np.float32)
        self.seen[key] += 1
        evidence = {"image_id": key, "group": _group(row), "occurrence": self.seen[key]}
        if self.policy in ("C", "D") and not row["ignore_full_image"]:
            rng = random.Random(f"augmentation:{self.seed}:{self.epoch}:{key}:{self.seen[key]}")
            before = image, regions
            image, regions, stats = transform(image, regions, _draw_transform(rng))
            evidence.update(stats)
            if stats["pixels_changed"] and len(classes):
                for kind in ("positive", "mixed" if len(ignore) else "", "G2" if 1 in classes else ""):
                    if kind and kind not in self.previews:
                        filename = f"{kind}.png"
                        _overlay(self.directory / filename, before, (image, regions), classes)
                        self.previews.add(kind)
                        evidence.setdefault("overlays", []).append(filename)
        self.draws.append(evidence)
        return Draw(image, regions[:len(classes)], classes, regions[len(classes):], row["ignore_full_image"])

    def finish(self, updates, skipped):
        if len(self.draws) != len(self.order):
            raise RuntimeError("Incomplete training epoch")
        groups = Counter(_group(self.rows[k]) for k in self.order)
        counts = Counter(c for k in self.order for c in _classes(self.rows[k]))
        summary = {
            "epoch": self.epoch, "samples": len(self.order), "unique_images": len(self.seen),
            "unique_groups": len(groups), "max_image_draws": max(self.seen.values()),
            "max_group_draws": max(groups.values()), "boxes_per_class": [counts[i] for i in range(3)],
            "order_sha256": sha256(json.dumps(self.order).encode()).hexdigest(),
            "optimizer_steps": updates, "fully_ignored_batches_skipped": skipped,
            "augmentation_attempts": sum("params" in d for d in self.draws),
            "pixels_changed": sum(d.get("pixels_changed", False) for d in self.draws),
            "rejected_transforms": sum(d.get("rejected", False) for d in self.draws),
            "clipped_boxes_accepted": sum(d.get("clipped_boxes", 0) for d in self.draws if not d.get("rejected")),
        }
        with (self.directory / f"epoch-{self.epoch:03d}.json").open("x", encoding="utf-8") as log:
            json.dump({**summary, "policy": self.policy, "seed": self.seed, "draws": self.draws},
                      log, ensure_ascii=False, allow_nan=False)
        self.history.append(summary)

    def metadata(self):
        if self.policy in ("C", "D") and not any(epoch["pixels_changed"] for epoch in self.history):
            raise RuntimeError("No observed augmentation effect in this run")
        balanced = self.policy in ("B", "D")
        source_boxes = Counter(c for r in self.rows.values() for c in _classes(r))
        source_images = Counter(c for r in self.rows.values() for c in set(_classes(r)))
        return {"policy": self.policy, "seed": self.seed,
                "sampling": {"balanced": balanced, "image_cap": MAX_REPEAT if balanced else 1,
                             "group_extra_cap": GROUP_EXTRA if balanced else 0,
                             "source_boxes_per_class": [source_boxes[i] for i in range(3)],
                             "source_images_per_class": [source_images[i] for i in range(3)],
                             "weight": "max_inverse_sqrt_class_prevalence" if balanced else "uniform"},
                "augmentation": {**LIGHT, "max_clipped_area": MAX_CLIPPED_AREA}
                if self.policy in ("C", "D") else {},
                "policy_history": self.history, "policy_directory": str(self.directory)}
