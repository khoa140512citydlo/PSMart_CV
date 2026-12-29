"""Train and reload YOLO11n on the locked public train and validation splits."""

import csv
import json
import math
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from .bootstrap import configure, project_path
from .build_public_v0 import box_corners, read_csv, read_json, sha256, write_json


SPLITS = ("train", "val")
IMAGE_SIZE = 416
BATCH_SIZE = 4
EPOCHS = 1
INSPECTION_CONFIDENCE = 0.001


def stage_train_val(root, dataset, staging):
    import yaml

    manifest = project_path(root, dataset / "manifest.csv")
    lock = read_json(project_path(root, dataset / "lock.json"))
    if (lock["dataset_version"], lock["status"], lock["metadata_sha256"]["manifest.csv"]) != (
        "public_v0", "locked", sha256(manifest)
    ):
        raise ValueError("public_v0 manifest does not match the lock")

    splits = {split: [] for split in SPLITS}
    for split in SPLITS:
        (staging / "images" / split).mkdir(parents=True)
        (staging / "labels" / split).mkdir(parents=True)
    for row in read_csv(manifest):
        split = row["split"]
        if split not in splits:
            continue
        expected_image = Path("images") / split / f"{row['image_id']}.jpg"
        expected_label = Path("labels") / split / f"{row['image_id']}.txt"
        if (Path(row["image_path"]), Path(row["label_path"])) != (expected_image, expected_label):
            raise ValueError(f"Unexpected image/label pair: {row['image_id']}")
        for relative, expected_hash in ((expected_image, row["sha256"]), (expected_label, row["label_sha256"])):
            source = project_path(root, dataset / relative)
            if source != dataset / relative:
                raise ValueError(f"Redirected locked dataset file: {source}")
            copy = project_path(root, staging / relative)
            shutil.copyfile(source, copy)
            if sha256(copy) != expected_hash:
                raise ValueError(f"Unexpected file hash: {relative}")
        splits[split].append(row)

    counts = {}
    for split, rows in splits.items():
        boxes = [int(row["box_count"]) for row in rows]
        positives = sum(count > 0 for count in boxes)
        counts[split] = {"images": len(rows), "positive": positives, "negative": len(rows) - positives,
                         "boxes": sum(boxes)}
        if counts[split] != lock["splits"][split]:
            raise ValueError(f"Locked counts differ in {split}")

    data_yaml = staging / "train_val.yaml"
    config = {"path": staging.as_posix(), "train": "images/train", "val": "images/val",
              "names": {0: "empty_space"}, "nc": 1}
    data_yaml.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return splits, counts, data_yaml, sha256(manifest)


def verify_dataloaders(trainer, splits, counts, staging):
    for split, loader in (("train", trainer.train_loader), ("val", trainer.test_loader)):
        expected_images = {staging / row["image_path"] for row in splits[split]}
        loaded_images = [Path(path).resolve() for path in loader.dataset.im_files]
        box_counts = [len(label["cls"]) for label in loader.dataset.labels]
        if (len(loaded_images) != counts[split]["images"] or set(loaded_images) != expected_images
            or sum(box_counts) != counts[split]["boxes"] or box_counts.count(0) != counts[split]["negative"]):
            raise RuntimeError(f"Ultralytics loader differs from the locked {split} manifest")
        print(f"Verified YOLO11n {split} loader: {counts[split]}", flush=True)


def inspect_predictions(model, staging, val_rows, output, device):
    from PIL import Image, ImageDraw

    examples = [next(row for row in val_rows if int(row["box_count"]) > 0),
                next(row for row in val_rows if int(row["box_count"]) == 0)]
    evidence = []
    for row in examples:
        source = staging / row["image_path"]
        result, = model.predict(source=str(source), device=device, imgsz=IMAGE_SIZE,
                                conf=INSPECTION_CONFIDENCE, max_det=12, half=False, save=False, verbose=False,
                                project=str(output), name="infer")
        with Image.open(source) as image:
            image.load()
            width, height = image.size
            rgb = image.convert("RGB")
        if Path(result.path).resolve() != source or tuple(result.orig_shape) != (height, width):
            raise RuntimeError(f"Prediction uses unexpected source coordinates: {source}")
        gt_boxes = [[x1 * width, y1 * height, x2 * width, y2 * height]
                    for x1, y1, x2, y2 in map(box_corners, json.loads(row["label_rows"]))]
        predictions = []
        boxes = result.boxes.data.cpu().tolist()
        for x1, y1, x2, y2, score, label in boxes:
            if not (label == 0 and 0 <= score <= 1 and 0 <= x1 <= x2 <= width and 0 <= y1 <= y2 <= height):
                raise RuntimeError(f"Invalid original-pixel prediction: {source}")
            if x1 == x2 or y1 == y2:
                continue
            predictions.append({"xyxy": [x1, y1, x2, y2], "score": score, "class_id": int(label)})

        heading = 25
        panel = Image.new("RGB", (2 * width, height + heading), "#20242b")
        panel.paste(rgb, (0, heading))
        panel.paste(rgb, (width, heading))
        draw = ImageDraw.Draw(panel)
        draw.text((8, 6), f"Reviewed label: {len(gt_boxes)}", fill="white")
        draw.text((width + 8, 6), f"YOLO11n smoke: {len(predictions)} above {INSPECTION_CONFIDENCE:g}", fill="white")
        for x1, y1, x2, y2 in gt_boxes:
            draw.rectangle((x1, y1 + heading, x2, y2 + heading), outline="#53f1a0", width=2)
        for prediction in predictions:
            x1, y1, x2, y2 = prediction["xyxy"]
            draw.rectangle((x1 + width, y1 + heading, x2 + width, y2 + heading), outline="#ffaa53", width=2)
        overlay = f"val_{row['image_id']}.jpg"
        panel.save(output / overlay, quality=94)
        evidence.append({"image_id": row["image_id"], "split": "val", "size": [width, height],
                         "ground_truth_xyxy": gt_boxes, "predictions": predictions,
                         "discarded_zero_area_after_clipping": len(boxes) - len(predictions), "overlay": overlay})
    write_json(output / "predictions.json", {"coordinate_space": "original_image_pixels_xyxy",
                                             "confidence_for_technical_inspection": INSPECTION_CONFIDENCE,
                                             "images": evidence})
    return evidence


def run_yolo(root, dataset, weights, run_dir, device="0", seed=42):
    if root != configure():
        raise ValueError("Run YOLO11n with the project environment")
    if not Path(weights).is_absolute():
        raise ValueError("Provide an absolute local YOLO11n checkpoint path")
    weights = project_path(root, weights)
    if not (weights.is_relative_to(project_path(root, "models/pretrained"))
            and weights.name == "yolo11n.pt" and weights.is_file()):
        raise FileNotFoundError(f"Expected the local official YOLO11n checkpoint: {weights}")
    dataset = project_path(root, dataset)
    if dataset != project_path(root, "data/processed/public_v0"):
        raise ValueError(f"Expected the locked public_v0 at {dataset}")
    run_dir = project_path(root, run_dir)
    if not run_dir.is_relative_to(project_path(root, "outputs/train")):
        raise ValueError(f"YOLO11n output must be under outputs/train: {run_dir}")
    output = project_path(root, run_dir / "yolo11n")
    if output != run_dir / "yolo11n":
        raise ValueError(f"Redirected YOLO11n output path: {output}")
    output.mkdir(exist_ok=False)
    staging = output / "input"
    splits, counts, data_yaml, manifest_sha256 = stage_train_val(root, dataset, staging)

    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    import torch
    import ultralytics
    from ultralytics import YOLO
    from ultralytics.data import utils as data_utils
    from ultralytics.utils import AUTOINSTALL, ONLINE, SETTINGS, SETTINGS_FILE

    config_root = project_path(root, ".config/ultralytics")
    settings_path = Path(SETTINGS_FILE).resolve()
    if ONLINE or AUTOINSTALL or not settings_path.is_relative_to(config_root):
        raise RuntimeError(f"Unexpected Ultralytics setup: {settings_path}, online={ONLINE}, autoinstall={AUTOINSTALL}")
    integrations = ("sync", "clearml", "comet", "dvc", "hub", "mlflow", "neptune", "raytune", "tensorboard", "wandb")
    SETTINGS.update({**dict.fromkeys(integrations, False),
                     "datasets_dir": str(project_path(root, ".cache/ultralytics/datasets")),
                     "weights_dir": str(project_path(root, "models/pretrained")),
                     "runs_dir": str(project_path(root, "outputs/train"))})

    model = YOLO(str(weights), task="detect")
    model.add_callback("on_train_start", lambda trainer: verify_dataloaders(trainer, splits, counts, staging))
    losses = []

    def record_batch(trainer):
        components = trainer.loss_items.detach().float().cpu().tolist()
        total = float(trainer.loss.detach().cpu())
        if not all(map(math.isfinite, (*components, total))):
            raise RuntimeError("Non-finite YOLO11n training loss")
        losses.append({"epoch": trainer.epoch + 1, "batch": len(losses) + 1, "total": total,
                       **dict(zip(trainer.loss_names, components, strict=True))})

    model.add_callback("on_train_batch_end", record_batch)
    # The data checker requests an Arial download even with plots disabled.
    # We render the evidence below with Pillow's bundled font instead.
    with patch.object(data_utils, "check_font", return_value=None):
        model.train(data=str(data_yaml), project=str(output), name="train", exist_ok=False,
                    device=device, epochs=EPOCHS, imgsz=IMAGE_SIZE, batch=BATCH_SIZE, nbs=BATCH_SIZE,
                    seed=seed, workers=0, amp=False, plots=False, val=True, pretrained=True,
                    optimizer="AdamW", lr0=0.001, warmup_epochs=0, cache=False, split="val",
                    mosaic=0, close_mosaic=0, mixup=0, cutmix=0, copy_paste=0, translate=0,
                    scale=0, fliplr=0, hsv_h=0, hsv_s=0, hsv_v=0)

    trainer = model.trainer
    checkpoint = project_path(root, trainer.last)
    if not checkpoint.is_relative_to(output) or not checkpoint.is_file() or not losses:
        raise RuntimeError("YOLO11n training did not produce loss or a checkpoint")
    actual_batch = trainer.batch_size
    actual_epochs = trainer.epoch + 1
    optimizer_steps = trainer.ema.updates
    if (actual_epochs != EPOCHS or len(losses) != math.ceil(counts["train"]["images"] / actual_batch) * actual_epochs
        or optimizer_steps <= 0):
        raise RuntimeError("YOLO11n did not complete an optimizer update over the full training split")
    # The trainer replaces its in-memory metrics during the final checkpoint evaluation.
    # Read the true epoch validation loss saved before that evaluation.
    epoch_metrics, = read_csv(trainer.csv)
    validation_losses = {name.strip(): float(value) for name, value in epoch_metrics.items()
                         if name.strip().startswith("val/")}
    if not validation_losses or not all(map(math.isfinite, validation_losses.values())):
        raise RuntimeError("Missing or non-finite YOLO11n validation losses")
    with (output / "batch_losses.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(losses[0]))
        writer.writeheader()
        writer.writerows(losses)

    reloaded = YOLO(str(checkpoint), task="detect")
    if reloaded.names != {0: "empty_space"}:
        raise RuntimeError("Reloaded YOLO11n checkpoint has unexpected classes")
    predictions = inspect_predictions(reloaded, staging, splits["val"], output, device)
    summary = {"model": "YOLO11n", "status": "completed", "purpose": "pipeline_smoke",
               "dataset_version": "public_v0", "manifest_sha256": manifest_sha256, "loader_counts": counts,
               "initial_checkpoint": weights.relative_to(root).as_posix(), "initial_sha256": sha256(weights),
               "initialization": "Official detection checkpoint with compatible tensors transferred by Ultralytics",
               "checkpoint": checkpoint.relative_to(root).as_posix(), "checkpoint_sha256": sha256(checkpoint),
               "checkpoint_reloaded": True, "input_size": [IMAGE_SIZE, IMAGE_SIZE], "seed": seed,
               "validation_batch_shapes_hw": trainer.test_loader.dataset.batch_shapes.tolist(),
               "preprocessing": "Ultralytics resize and letterbox, RGB scaled to [0, 1]",
               "augmentation": "disabled", "precision": "FP32 training and inference", "batch": actual_batch,
               "epochs": actual_epochs, "train_batches": len(losses), "optimizer_steps": optimizer_steps,
               "first_total_loss": losses[0]["total"], "last_total_loss": losses[-1]["total"],
               "validation_losses": validation_losses, "validation_inference_images": len(predictions),
               "device": str(trainer.device),
               "hardware": torch.cuda.get_device_name(trainer.device) if trainer.device.type == "cuda" else "CPU",
               "torch": torch.__version__, "ultralytics": ultralytics.__version__,
               "ultralytics_settings": settings_path.relative_to(root).as_posix()}
    write_json(output / "summary.json", summary)
    return summary
