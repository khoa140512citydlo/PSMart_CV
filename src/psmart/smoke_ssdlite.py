"""Run the SSDLite training and reload checks for Prompt 4."""

from dataclasses import dataclass
from pathlib import Path
import random

from .bootstrap import configure, project_path
from .build_public_v0 import box_corners, read_csv, read_json, sha256, write_json


ARCHITECTURE = "ssdlite320_mobilenet_v3_large"
BATCH_SIZE = 2
LEARNING_RATE = 1e-4


@dataclass(frozen=True)
class Sample:
    image_id: str
    image_path: Path
    size: tuple[int, int]
    label_rows: tuple[str, ...]
    class_count: int = 1
    ignore_boxes: tuple[tuple[float, float, float, float], ...] = ()
    ignore_full_image: bool = False


def read_samples(dataset):
    lock = read_json(dataset / "lock.json")
    manifest_path = dataset / "manifest.csv"
    manifest_hash = sha256(manifest_path)
    if (lock["dataset_version"], lock["status"], lock["metadata_sha256"]["manifest.csv"]) != (
        "public_v0", "locked", manifest_hash
    ):
        raise ValueError("Expected the locked public_v0 manifest")

    splits = {"train": [], "val": []}
    for row in read_csv(manifest_path):
        split = row["split"]
        if split not in splits:
            continue
        image_id = row["image_id"]
        image_path = project_path(dataset, row["image_path"])
        label_path = project_path(dataset, row["label_path"])
        if image_path != dataset / "images" / split / f"{image_id}.jpg" or (
            label_path != dataset / "labels" / split / f"{image_id}.txt"
        ):
            raise ValueError(f"Unexpected training/validation path for {image_id}")
        if sha256(image_path) != row["sha256"] or sha256(label_path) != row["label_sha256"]:
            raise ValueError(f"Locked image or label changed: {image_id}")
        label_rows = tuple(label_path.read_text(encoding="ascii").splitlines())
        expected_status = "reviewed_positive" if label_rows else "reviewed_negative"
        if row["label_status"] != expected_status or len(label_rows) != int(row["box_count"]):
            raise ValueError(f"Missing reviewed label for {image_id}")
        size = int(row["width"]), int(row["height"])
        splits[split].append(Sample(image_id, image_path, size, label_rows))

    for split, samples in splits.items():
        expected = lock["splits"][split]
        negatives = sum(not sample.label_rows for sample in samples)
        boxes = sum(len(sample.label_rows) for sample in samples)
        if (len(samples), negatives, boxes) != (expected["images"], expected["negative"], expected["boxes"]):
            raise ValueError(f"Manifest counts differ from lock: {split}")
    return manifest_hash, splits


def load_sample(sample):
    from PIL import Image
    import torch
    from torchvision.ops import box_convert
    from torchvision.transforms.functional import to_tensor

    with Image.open(sample.image_path) as source:
        if source.size != sample.size or source.getexif().get(274, 1) != 1:
            raise ValueError(f"Unexpected dimensions or EXIF orientation: {sample.image_id}")
        image = to_tensor(source.convert("RGB"))
    rows = [row.split() for row in sample.label_rows]
    valid_classes = {str(index) for index in range(sample.class_count)}
    if any(class_id not in valid_classes for class_id, *_ in rows):
        raise ValueError(f"Unexpected YOLO class: {sample.image_id}")
    xywh = torch.tensor([list(map(float, row[1:])) for row in rows], dtype=torch.float32).reshape(-1, 4)
    width, height = sample.size
    scale = torch.tensor([width, height, width, height], dtype=torch.float32)
    boxes = box_convert(xywh, in_fmt="cxcywh", out_fmt="xyxy") * scale
    # Compare with the audited normalized edge coordinates before consuming the adapter output.
    expected = torch.tensor([box_corners(" ".join(("0", *row[1:]))) for row in rows],
                            dtype=torch.float32).reshape(-1, 4)
    torch.testing.assert_close(boxes, expected * scale, rtol=0, atol=1e-4)
    targets = {"boxes": boxes, "labels": torch.tensor([int(row[0]) + 1 for row in rows], dtype=torch.int64)}
    if sample.ignore_full_image:
        targets["ignore_full_image"] = torch.ones((), dtype=torch.bool)
    elif sample.ignore_boxes:
        # Keep sidecar boxes normalized through the image transform. The partial SSD loss maps them to native pixels.
        targets["normalized_ignore_boxes"] = torch.tensor(sample.ignore_boxes, dtype=torch.float32)
    return image, targets


def make_model(num_classes=2, *, partial_supervision=False):
    from torchvision.models.detection import ssdlite320_mobilenet_v3_large

    model = ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=num_classes)
    if partial_supervision:
        from types import MethodType

        from .ssdlite_ignored import compute_partial_loss

        model.compute_loss = MethodType(compute_partial_loss, model)
    return model


def initialize_from_coco(model, weights):
    import torch
    from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights

    source = torch.load(weights, map_location="cpu", weights_only=True)
    transfer = model.state_dict()
    if source.keys() != transfer.keys():
        raise ValueError("The checkpoint does not match the SSDLite architecture")
    categories = len(SSDLite320_MobileNet_V3_Large_Weights.COCO_V1.meta["categories"])
    target_columns = model.head.classification_head.num_columns
    background_channels = 0
    for key, destination in transfer.items():
        pretrained = source[key]
        if pretrained.shape == destination.shape:
            destination.copy_(pretrained)
            continue
        if not key.startswith("head.classification_head.module_list.") or not key.endswith((".1.weight", ".1.bias")):
            raise ValueError(f"Unexpected pretrained layer shape: {key}")
        anchors, columns = divmod(pretrained.shape[0], categories)
        if columns or destination.shape != (anchors * target_columns, *pretrained.shape[1:]):
            raise ValueError(f"Unexpected classification projection shape: {key}")
        # At every anchor, transfer COCO background and keep foreground categories freshly initialized.
        destination[::target_columns].copy_(pretrained[::categories])
        if key.endswith(".weight"):
            background_channels += anchors
    if background_channels != sum(model.anchor_generator.num_anchors_per_location()):
        raise ValueError("Did not transfer the background projection for every anchor")
    model.load_state_dict(transfer, strict=True)
    return background_channels


def make_batch(samples, device):
    images, targets = zip(*(load_sample(sample) for sample in samples))
    return [image.to(device) for image in images], [
        {key: value.to(device) for key, value in target.items()} for target in targets
    ]


def train_one_epoch(model, samples, device, seed, run_dir):
    import json

    import torch

    samples = list(samples)
    random.Random(seed).shuffle(samples)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)
    model.train()
    # Keep pretrained BN running moments, including when the last batch has one image.
    for layer in model.modules():
        if isinstance(layer, torch.nn.BatchNorm2d):
            layer.eval()

    steps = []
    with (run_dir / "train_loss.jsonl").open("x", encoding="utf-8", newline="\n") as log:
        for offset in range(0, len(samples), BATCH_SIZE):
            batch = samples[offset:offset + BATCH_SIZE]
            images, targets = make_batch(batch, device)
            optimizer.zero_grad(set_to_none=True)
            components = model(images, targets)
            loss = sum(components.values())
            if not torch.isfinite(loss):
                raise RuntimeError("SSDLite training loss is not finite")
            loss.backward()
            gradient_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 10, error_if_nonfinite=True)
            optimizer.step()
            step = {"step": len(steps) + 1, "image_ids": [sample.image_id for sample in batch],
                    "negative_images": sum(not sample.label_rows for sample in batch),
                    "loss": float(loss.detach()), "gradient_norm_before_clip": float(gradient_norm),
                    **{name: float(value.detach()) for name, value in components.items()}}
            steps.append(step)
            log.write(json.dumps(step, allow_nan=False) + "\n")
            log.flush()
    return steps


def draw_overlay(path, panels):
    from PIL import Image, ImageDraw

    width = sum(sample.size[0] for sample, _, _, _ in panels)
    height = max(sample.size[1] for sample, _, _, _ in panels) + 24
    with Image.new("RGB", (width, height), "#20242b") as canvas:
        draw = ImageDraw.Draw(canvas)
        offset = 0
        for sample, text, boxes, predicted in panels:
            with Image.open(sample.image_path) as photo:
                canvas.paste(photo.convert("RGB"), (offset, 24))
            draw.text((offset + 5, 5), text, fill="white")
            for coordinates, color in [(boxes, "#53f1a0"), (predicted, "#ff9955")]:
                for x1, y1, x2, y2 in coordinates:
                    draw.rectangle((offset + x1, 24 + y1, offset + x2, 24 + y2), outline=color, width=2)
            offset += sample.size[0]
        canvas.save(path, quality=94)


def verify_adapter(model, samples, device, run_dir):
    import torch

    positive = next(sample for sample in samples if sample.label_rows)
    negative = next(sample for sample in samples if not sample.label_rows)
    images, targets = make_batch([positive, negative], device)
    sizes = [tuple(reversed(sample.size)) for sample in [positive, negative]]
    with torch.inference_mode():
        resized, resized_targets = model.transform(images, targets)
        internal_boxes = resized_targets[0]["boxes"].cpu().tolist()
        restored = model.transform.postprocess(resized_targets, resized.image_sizes, sizes)
    for target, returned in zip(targets, restored, strict=True):
        torch.testing.assert_close(target["boxes"], returned["boxes"], rtol=0, atol=1e-4)
        torch.testing.assert_close(target["labels"], returned["labels"])

    width, height = positive.size
    before = [[x1 * width, y1 * height, x2 * width, y2 * height]
              for x1, y1, x2, y2 in map(box_corners, positive.label_rows)]
    after = restored[0]["boxes"].cpu().tolist()
    draw_overlay(run_dir / "adapter_overlay.jpg", [
        (positive, f"{positive.image_id[:8]} | source YOLO class 0", before, []),
        (positive, f"{positive.image_id[:8]} | SSDLite class 1 | source XYXY", after, []),
        (negative, f"{negative.image_id[:8]} | confirmed negative | 0 boxes", [], []),
    ])
    write_json(run_dir / "adapter_coordinates.json", {
        "source_image_id": positive.image_id, "source_image_size_wh": list(positive.size),
        "source_yolo_rows": list(positive.label_rows),
        "foreground_index": 1, "background_index": 0,
        "ssd_source_pixel_xyxy": targets[0]["boxes"].cpu().tolist(),
        "ssd_internal_size_hw": list(resized.image_sizes[0]),
        "ssd_internal_pixel_xyxy": internal_boxes,
        "ssd_restored_source_pixel_xyxy": after,
        "negative_image_id": negative.image_id,
        "negative_boxes_shape": list(restored[1]["boxes"].shape),
        "negative_labels_shape": list(restored[1]["labels"].shape),
    })


def evaluate_checkpoint(model, samples, device, run_dir):
    import torch

    predictions = []
    panels = []
    preview_samples = {next(sample.image_id for sample in samples if sample.label_rows),
                       next(sample.image_id for sample in samples if not sample.label_rows)}
    with torch.inference_mode():
        for offset in range(0, len(samples), BATCH_SIZE):
            batch = samples[offset:offset + BATCH_SIZE]
            images, targets = make_batch(batch, device)
            for sample, target, result in zip(batch, targets, model(images), strict=True):
                boxes, scores = [], []
                degenerate_after_clip = 0
                width, height = sample.size
                output = (result[key].cpu().tolist() for key in ("boxes", "scores", "labels"))
                for box, score, label in zip(*output, strict=True):
                    x1, y1, x2, y2 = box
                    if label != 1 or not (0 <= score <= 1 and 0 <= x1 <= x2 <= width and 0 <= y1 <= y2 <= height):
                        raise ValueError(f"Invalid SSDLite source-pixel predictions for {sample.image_id}")
                    # Torchvision clips anchors at image borders and can retain a collapsed prediction.
                    if x1 == x2 or y1 == y2:
                        degenerate_after_clip += 1
                        continue
                    boxes.append(box)
                    scores.append(score)
                ground_truth = target["boxes"].cpu().tolist()
                predictions.append({"image_id": sample.image_id, "width": width, "height": height,
                                    "boxes_xyxy": boxes, "scores": scores, "class_ids": [0] * len(boxes),
                                    "degenerate_after_clip": degenerate_after_clip,
                                    "ground_truth_boxes_xyxy": ground_truth})
                if sample.image_id in preview_samples:
                    indices = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:5]
                    panels.append((sample, f"{sample.image_id[:8]} | green GT | orange top {len(indices)} predictions",
                                   ground_truth, [boxes[index] for index in indices]))
    if not any(prediction["boxes_xyxy"] for prediction in predictions):
        raise RuntimeError("SSDLite produced no boxes for the validation coordinate check")
    write_json(run_dir / "validation_predictions.json", {
        "split": "val", "coordinate_space": "original_image_pixel_xyxy", "class_names": {0: "empty_space"},
        "predictions": predictions,
    })
    draw_overlay(run_dir / "validation_overlay.jpg", panels)
    return sum(len(row["boxes_xyxy"]) for row in predictions)


def run_ssdlite(root, dataset, weights, run_dir, device, seed):
    """Use project-owned files for one train epoch and reload-based validation."""
    if Path(root).resolve() != configure():
        raise ValueError("Unexpected project root")
    root = Path(root).resolve()
    dataset = project_path(root, dataset)
    weights = project_path(root, weights)
    run_dir = project_path(root, run_dir)
    if dataset != project_path(root, "data/processed/public_v0"):
        raise ValueError("Expected the project public_v0 dataset")
    if not weights.is_file() or not weights.is_relative_to(project_path(root, "models/pretrained")):
        raise ValueError("An existing official SSDLite checkpoint in models/pretrained is required")
    if not run_dir.is_relative_to(project_path(root, "outputs/train")):
        raise ValueError("Run directory must be under project outputs/train")
    manifest_hash, samples = read_samples(dataset)

    import torch
    import torchvision

    device = torch.device(device)
    if device.type != "cuda" or not torch.cuda.is_available():
        raise RuntimeError("This smoke run requires project CUDA")
    torch.manual_seed(seed)
    with torch.cuda.device(device):
        torch.cuda.manual_seed(seed)
    run_dir.mkdir(parents=True, exist_ok=False)
    write_json(run_dir / "data_read.json", {
        "manifest_sha256": manifest_hash,
        "splits": {split: {"image_ids": [sample.image_id for sample in items],
                            "negative_images": sum(not sample.label_rows for sample in items),
                            "boxes": sum(len(sample.label_rows) for sample in items)}
                   for split, items in samples.items()},
    })
    model = make_model()
    background_channels = initialize_from_coco(model, weights)
    model.to(device)
    model.eval()
    verify_adapter(model, samples["val"], device, run_dir)
    steps = train_one_epoch(model, samples["train"], device, seed, run_dir)

    checkpoint = run_dir / "checkpoint.pt"
    torch.save({"model": ARCHITECTURE, "num_classes": 2, "manifest_sha256": manifest_hash,
                "state_dict": {key: value.detach().cpu() for key, value in model.state_dict().items()}}, checkpoint)
    del model
    restored = make_model()
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    restored.load_state_dict(saved["state_dict"], strict=True)
    restored.to(device)
    restored.eval()
    predicted_boxes = evaluate_checkpoint(restored, samples["val"], device, run_dir)
    summary = {
        "status": "completed", "model": ARCHITECTURE, "dataset": "public_v0", "manifest_sha256": manifest_hash,
        "train_images": len(samples["train"]), "val_images": len(samples["val"]),
        "train_negative_images": sum(not sample.label_rows for sample in samples["train"]),
        "val_negative_images": sum(not sample.label_rows for sample in samples["val"]),
        "seed": seed, "epochs": 1, "steps": len(steps), "batch_size": BATCH_SIZE,
        "device": str(device), "gpu": torch.cuda.get_device_name(device),
        "torch": str(torch.__version__), "torchvision": torchvision.__version__, "cuda": torch.version.cuda,
        "precision": "fp32", "input_size": [320, 320], "augmentation": "none",
        "optimizer": "AdamW", "learning_rate": LEARNING_RATE, "gradient_clip": 10,
        "batch_norm_running_stats": "frozen", "initial_weights": weights.relative_to(root).as_posix(),
        "negative_image_loss": "native Torchvision SSD hard negative mining selects negatives from images with a matched foreground anchor",
        "initial_weights_sha256": sha256(weights), "initialization": {
            "copied": "COCO backbone, localization head, classifier features and per-anchor background logits",
            "new": "empty_space foreground projection per anchor", "transferred_background_channels": background_channels,
        },
        "loss_first": steps[0]["loss"], "loss_last": steps[-1]["loss"],
        "loss_min": min(step["loss"] for step in steps), "loss_max": max(step["loss"] for step in steps),
        "checkpoint": checkpoint.name, "checkpoint_sha256": sha256(checkpoint),
        "checkpoint_reloaded": True, "validation_predicted_boxes": predicted_boxes,
    }
    write_json(run_dir / "run.json", summary)
    return summary
