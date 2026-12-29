"""Fine-tune the native 320×320 SSDLite baseline on locked development images."""

from contextlib import nullcontext
import json
import math
from pathlib import Path
import random
from time import perf_counter_ns

from .bootstrap import configure, project_path
from .build_public_v0 import sha256
from .smoke_ssdlite import ARCHITECTURE, Sample, initialize_from_coco, make_batch, make_model
from .v3_policy import TrainPolicy, check_supervision


IMAGE_SIZE = 320
LEARNING_RATE = 1e-4
WEIGHT_DECAY = 1e-2
GRADIENT_CLIP = 10
MIN_SCORE = 0.001
MAX_DETECTIONS = 100
INFERENCE_BATCH = 8


def _check_locked_classes(dataset, class_names):
    from .policenta_detector_data import CLASSES, read_class_names

    if dataset.name in CLASSES or class_names is not None or (dataset / "data_spec.yaml").is_file():
        if tuple(class_names or ()) != read_class_names(dataset):
            raise ValueError("SSDLite classes differ from the locked data specification")


def _samples(dataset, rows, *, include_labels, class_names=None):
    samples = []
    for row in rows:
        image_id, split = row["image_id"], row["split"]
        image_path = project_path(dataset, row["image_path"])
        if image_path != dataset / "images" / split / f"{image_id}.jpg":
            raise ValueError(f"Unexpected SSDLite image path: {image_id}")
        if sha256(image_path) != row["sha256"]:
            raise ValueError(f"Locked SSDLite image changed: {image_id}")
        label_rows = ()
        ignored = ()
        ignore_full_image = False
        if include_labels:
            label_path = project_path(dataset, row["label_path"])
            if label_path != dataset / "labels" / split / f"{image_id}.txt":
                raise ValueError(f"Unexpected SSDLite label path: {image_id}")
            if sha256(label_path) != row["label_sha256"]:
                raise ValueError(f"Locked SSDLite label changed: {image_id}")
            label_rows = tuple(label_path.read_text(encoding="ascii").splitlines())
            if len(label_rows) != int(row["box_count"]):
                raise ValueError(f"Incorrect SSDLite label count: {image_id}")
            if class_names is None:
                expected = "reviewed_positive" if label_rows else "reviewed_negative"
                if row["label_status"] != expected:
                    raise ValueError(f"Missing reviewed SSDLite label: {image_id}")
            else:
                if len(class_names) == 3:
                    check_supervision(row)
                    if label_rows != tuple(json.loads(row["label_rows"])):
                        raise ValueError(f"SSDLite policy targets disagree with locked labels: {image_id}")
                ignored = tuple(tuple(box) for box in row["ignore_boxes"])
                ignore_full_image = row.get("ignore_full_image", False)
                if ignore_full_image and label_rows:
                    raise ValueError(f"A fully ignored SSDLite image cannot carry class targets: {image_id}")
                for left, top, right, bottom in ignored:
                    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                        raise ValueError(f"Invalid SSDLite ignore box: {image_id}")
        samples.append(Sample(image_id, image_path, (int(row["width"]), int(row["height"])), label_rows,
                              len(class_names) if class_names is not None else 1, ignored, ignore_full_image))
    return samples


def _policy_batch(chunk, device, policy):
    """SSD expects RGB in [0,1], foreground IDs starting at 1 and unscaled ignore bounds."""
    import torch

    images, targets = [], []
    for sample in chunk:
        draw = policy.load(sample.image_id, sample.image_path)
        w, h = sample.size
        image = torch.from_numpy(draw.image).permute(2, 0, 1).float().div_(255)
        target = {"boxes": torch.from_numpy(draw.boxes) * torch.tensor([w, h, w, h]),
                  "labels": torch.from_numpy(draw.classes) + 1}
        if draw.full:
            target["ignore_full_image"] = torch.tensor(True)
        elif len(draw.ignored):
            target["normalized_ignore_boxes"] = torch.from_numpy(draw.ignored)
        images.append(image.to(device))
        targets.append({k: v.to(device) for k, v in target.items()})
    return images, targets


def _loss_epoch(model, samples, batch, device, optimizer=None, *, policy=None):
    import torch

    model.train()
    # Freeze running moments during fine-tuning and when calculating validation loss.
    for layer in model.modules():
        if isinstance(layer, torch.nn.BatchNorm2d):
            layer.eval()
    totals = {"bbox_regression": 0.0, "classification": 0.0}
    batches = 0
    optimizer_steps = 0
    with nullcontext() if optimizer is not None else torch.inference_mode():
        for offset in range(0, len(samples), batch):
            chunk = samples[offset:offset + batch]
            images, targets = make_batch(chunk, device) if policy is None else _policy_batch(chunk, device, policy)
            if optimizer is not None:
                optimizer.zero_grad(set_to_none=True)
            components = model(images, targets)
            loss = sum(components.values())
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite SSDLite loss at {chunk[0].image_id}")
            if optimizer is not None and not all(sample.ignore_full_image for sample in chunk):
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), GRADIENT_CLIP, error_if_nonfinite=True)
                optimizer.step()
                optimizer_steps += 1
            for name in totals:
                totals[name] += float(components[name].detach())
            batches += 1
    losses = {name: total / batches for name, total in totals.items()}
    return {"loss": sum(losses.values()), **losses, "batches": batches, "optimizer_steps": optimizer_steps}


def _inference_mode(model):
    model.eval()
    model.score_thresh = MIN_SCORE
    model.detections_per_img = MAX_DETECTIONS


def _prediction(sample, result, threshold=MIN_SCORE):
    width, height = sample.size
    boxes, scores, class_ids = [], [], []
    arrays = (result[key].cpu().tolist() for key in ("boxes", "scores", "labels"))
    for box, score, class_id in zip(*arrays, strict=True):
        x1, y1, x2, y2 = box
        if not 1 <= class_id <= sample.class_count or not (
            MIN_SCORE <= score <= 1 and 0 <= x1 <= x2 <= width and 0 <= y1 <= y2 <= height
        ):
            raise ValueError(f"Invalid SSDLite prediction in source pixels: {sample.image_id}")
        if score >= threshold and x1 < x2 and y1 < y2:
            boxes.append(box)
            scores.append(score)
            class_ids.append(class_id - 1)
    prediction = {"image_id": sample.image_id, "boxes": boxes, "scores": scores}
    if sample.class_count > 1:
        prediction["class_ids"] = class_ids
    return prediction


def _predict_samples(model, samples, device):
    import torch

    _inference_mode(model)
    predictions = []
    with torch.inference_mode():
        for offset in range(0, len(samples), INFERENCE_BATCH):
            chunk = samples[offset:offset + INFERENCE_BATCH]
            images, _ = make_batch(chunk, device)
            for sample, result in zip(chunk, model(images), strict=True):
                predictions.append(_prediction(sample, result))
    return predictions


def _save_checkpoint(model, destination, epoch, manifest_hash, validation_map, class_names):
    import torch

    temporary = destination.with_suffix(".tmp")
    try:
        state = {
            "model": ARCHITECTURE,
            "num_classes": model.head.classification_head.num_columns,
            "input_size": IMAGE_SIZE,
            "epoch": epoch,
            "manifest_sha256": manifest_hash,
            "validation_map50_95": validation_map,
            "state_dict": {name: tensor.detach().cpu() for name, tensor in model.state_dict().items()},
        }
        if class_names is not None:
            state["class_names"] = list(class_names)
        torch.save(state, temporary)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def train(root, dataset, splits, weights, output, *, epochs, batch, seed, device, patience, image_size,
          class_names=None, policy="A"):
    """Return the checkpoint with the best shared validation mAP and run details."""
    if Path(root).resolve() != configure():
        raise ValueError("Unexpected SSDLite project root")
    root = Path(root).resolve()
    dataset = project_path(root, dataset)
    weights = project_path(root, weights)
    output = project_path(root, output)
    if not weights.is_file() or not weights.is_relative_to(project_path(root, "models/pretrained")):
        raise ValueError("An existing official SSDLite checkpoint under models/pretrained is required")
    if image_size != IMAGE_SIZE or epochs < 1 or batch < 1 or patience < 0:
        raise ValueError("SSDLite requires image size 320, at least one epoch and batch item, and non-negative patience")
    if set(splits) != {"train", "val"}:
        raise ValueError("SSDLite training accepts train and validation rows only")
    _check_locked_classes(dataset, class_names)
    v3 = class_names is not None and len(class_names) == 3
    if not v3 and policy != "A":
        raise ValueError("Policies B-D require the locked three-class dataset")
    for split, rows in splits.items():
        if not rows or any(row["split"] != split for row in rows):
            raise ValueError(f"Invalid SSDLite development split: {split}")
    samples = {split: _samples(dataset, rows, include_labels=True, class_names=class_names) for split, rows in splits.items()}
    manifest_hash = sha256(dataset / "manifest.csv")

    import torch
    import torchvision

    from .detection_metrics import evaluate

    device = torch.device(device)
    torch.manual_seed(seed)
    random_order = random.Random(seed)
    model = make_model(len(class_names) + 1, partial_supervision=True) if class_names is not None else make_model()
    initialized_background_anchors = initialize_from_coco(model, weights)
    model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    output.mkdir(parents=True, exist_ok=True)
    checkpoint = output / "best.pt"
    history_path = output / "epoch_history.jsonl"
    if checkpoint.exists():
        raise FileExistsError(f"SSDLite run already has a checkpoint: {checkpoint}")
    schedule = TrainPolicy(splits["train"], seed, policy, output) if v3 else None
    by_id = {sample.image_id: sample for sample in samples["train"]}

    best_epoch = 0
    best_map = -1.0
    optimizer_steps = 0
    batches_observed = 0
    stop_reason = "epoch_budget"
    with history_path.open("x", encoding="utf-8", newline="\n") as log:
        for epoch in range(1, epochs + 1):
            if schedule is None:
                random_order.shuffle(samples["train"])
                ordered = samples["train"]
            else:
                ordered = [by_id[key] for key in schedule.begin(epoch)]
            train_loss = _loss_epoch(model, ordered, batch, device, optimizer, policy=schedule)
            batches_observed += train_loss["batches"]
            if schedule is not None:
                schedule.finish(train_loss["optimizer_steps"], train_loss["batches"] - train_loss["optimizer_steps"])
            val_loss = _loss_epoch(model, samples["val"], batch, device)
            optimizer_steps += train_loss["optimizer_steps"]
            predictions = _predict_samples(model, samples["val"], device)
            validation_map = float(evaluate(splits["val"], predictions, threshold=0.25, class_names=class_names)["map50_95"])
            if not math.isfinite(validation_map) or not 0 <= validation_map <= 1:
                raise ValueError(f"Invalid SSDLite validation mAP: {validation_map}")
            improved = validation_map > best_map
            if improved:
                _save_checkpoint(model, checkpoint, epoch, manifest_hash, validation_map, class_names)
                best_epoch, best_map = epoch, validation_map
            log.write(json.dumps({
                "epoch": epoch, "optimizer_steps": optimizer_steps, "train": train_loss, "val": val_loss,
                "validation_map50_95": validation_map, "checkpoint_saved": improved,
            }, allow_nan=False) + "\n")
            log.flush()
            print(f"SSDLite epoch {epoch}/{epochs} | train {train_loss['loss']:.4f} | "
                  f"val {val_loss['loss']:.4f} | val mAP50-95 {validation_map:.4f}", flush=True)
            if epoch < epochs and patience and epoch - best_epoch >= patience:
                stop_reason = "early_stopping"
                break

    if optimizer_steps < 1:
        raise RuntimeError("SSDLite did not perform any optimizer steps")
    return checkpoint, {
        "model": ARCHITECTURE,
        "input_size": [IMAGE_SIZE, IMAGE_SIZE],
        "preprocessing": "Torchvision SSD RGB [0, 1], native normalization and fixed resize",
        "augmentation": "none",
        "optimizer": "AdamW",
        "learning_rate": LEARNING_RATE,
        "weight_decay": WEIGHT_DECAY,
        "gradient_clip": GRADIENT_CLIP,
        "batch_norm_running_stats": "frozen",
        "negative_image_loss": (
            "no background anchors on wholly ignored images; other eligible background anchors use hard-negative mining"
            if class_names is not None else "native SSD hard-negative mining selects no anchors on background-only images"
        ),
        **({"class_names": list(class_names),
            "ignore_supervision": "unmatched anchors with centers inside explicit ignore boxes are excluded from classification"}
           if class_names is not None else {}),
        "seed": seed,
        "batch_size": batch,
        "epochs_requested": epochs,
        "epochs_completed": epoch,
        "optimizer_steps": optimizer_steps,
        "batches_observed": batches_observed,
        "fully_ignored_batches_skipped": batches_observed - optimizer_steps,
        **(schedule.metadata() if schedule is not None else {}),
        "patience": patience,
        "stop_reason": stop_reason,
        "best_epoch": best_epoch,
        "best_validation_map50_95": best_map,
        "history": history_path.relative_to(root).as_posix(),
        "loss_aggregation": "arithmetic mean across batches",
        "manifest_sha256": manifest_hash,
        "initial_weights": weights.relative_to(root).as_posix(),
        "initial_weights_sha256": sha256(weights),
        "initialized_background_anchors": initialized_background_anchors,
        "inference_nms_iou": model.nms_thresh,
        "inference_score_floor": MIN_SCORE,
        "inference_max_detections": MAX_DETECTIONS,
        "validation_inference_batch_size": INFERENCE_BATCH,
        "precision": "fp32",
        "device": str(device),
        "torch": str(torch.__version__),
        "torchvision": str(torchvision.__version__),
    }


def _load_inference_model(dataset, checkpoint, device, image_size, training_manifest_sha256=None, class_names=None):
    root = configure()
    dataset = project_path(root, dataset)
    checkpoint = project_path(root, checkpoint)
    if image_size != IMAGE_SIZE:
        raise ValueError("SSDLite inference requires native image size 320")
    _check_locked_classes(dataset, class_names)
    if class_names and training_manifest_sha256 and training_manifest_sha256 != sha256(dataset / "manifest.csv"):
        raise ValueError("Cannot substitute another training manifest for a locked Policenta model")

    import torch

    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    expected_names = list(class_names) if class_names is not None else None
    num_classes = len(class_names) + 1 if class_names is not None else 2
    if (saved["model"], saved["num_classes"], saved["input_size"], saved.get("class_names")) != (
        ARCHITECTURE, num_classes, IMAGE_SIZE, expected_names
    ):
        raise ValueError("Checkpoint does not match SSDLite native inference configuration")
    expected_manifest = training_manifest_sha256 or sha256(dataset / "manifest.csv")
    if saved["manifest_sha256"] != expected_manifest:
        raise ValueError("SSDLite checkpoint does not match the expected training manifest")
    model = make_model(num_classes)
    model.load_state_dict(saved["state_dict"], strict=True)
    model.to(device)
    return dataset, model


def predict(dataset, rows, checkpoint, *, device, image_size, training_manifest_sha256=None, class_names=None):
    """Reload and return foreground predictions in each image's original pixel space."""
    dataset, model = _load_inference_model(dataset, checkpoint, device, image_size, training_manifest_sha256, class_names)
    samples = _samples(dataset, rows, include_labels=False, class_names=class_names)
    return _predict_samples(model, samples, device)


def benchmark(dataset, rows, checkpoint, *, device, image_size, threshold, class_names=None):
    """Time synchronized batch-one native forward and JPEG-to-filtered-box inference."""
    if not MIN_SCORE <= threshold <= 1:
        raise ValueError("SSDLite timing threshold is outside the prediction score range")
    dataset, model = _load_inference_model(dataset, checkpoint, device, image_size, class_names=class_names)

    import torch

    samples = _samples(dataset, rows, include_labels=False, class_names=class_names)
    _inference_mode(model)
    device = torch.device(device)

    def synchronize():
        if device.type == "cuda":
            torch.cuda.synchronize(device)

    def measure(sample):
        synchronize()
        full_start = perf_counter_ns()
        images, _ = make_batch([sample], device)
        synchronize()
        model_start = perf_counter_ns()
        result = model(images)[0]
        synchronize()
        model_end = perf_counter_ns()
        _prediction(sample, result, threshold)
        full_end = perf_counter_ns()
        return {
            "image_id": sample.image_id,
            "model_ms": (model_end - model_start) / 1e6,
            "end_to_end_ms": (full_end - full_start) / 1e6,
        }

    with torch.inference_mode():
        for sample in samples[:5] * 2:
            measure(sample)
        return [measure(sample) for sample in samples]
