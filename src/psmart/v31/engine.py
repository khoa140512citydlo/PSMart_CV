"""Isolated V3.1 experiments over the locked V3 input, losses and validation loops.

The caller runs a single backend per process, with a single device and workers=0.
All scoped overrides are restored even on an exception. Checkpoints use the original
V3 model types and remain readable through the original inference entry points.
"""

from collections import Counter
from contextlib import ExitStack, contextmanager
from functools import partial
from hashlib import sha256
import json
import math
from unittest.mock import patch

from .. import v3_policy as base
from ..bootstrap import configure, project_path
from ..ssdlite_ignored import compute_partial_loss

CHANGES = ("E1", "E2a", "E2b", "E3", "E4", "E5", "E6")
G2_FACTOR = 1.5
WARMUP = 3
LAST_LR_FRACTION = 0.01
_transform = base.transform


def policy_for(changes):
    """An empty tuple denotes E0. E7 contains the actual changes being combined."""
    if isinstance(changes, str) or set(changes) - set(CHANGES) or len(changes) != len(set(changes)):
        raise ValueError(f"Expected a unique subset of {CHANGES}, got {changes!r}")
    return "C" if "E1" in changes else "D"


def narrow_classes(row):
    """Use original normalized label dimensions before any float32 conversion."""
    width, height = int(row["width"]), int(row["height"])
    ratio = 640 / max(width, height)
    result = set()
    for label in json.loads(row["label_rows"]):
        num, _, _, w, h = map(float, label.split())
        if min(w * width, h * height) * ratio < 32 - 1e-10:
            result.add(int(num))
    return result


def augment(image, boxes, params, *, changes, has_narrow):
    """E3 reuses the same image, boxes, brightness, contrast, flip and random draw."""
    if "E6" in changes and has_narrow and params["scale"] < 1:
        params = dict(params, scale=1.0)
    result = _transform(image, boxes, params)
    if "E3" not in changes or not result[2]["rejected"]:
        return result
    rejected = []
    for strength in (0.5, 0.25):
        rejected.append(result[2]["params"])
        adjusted = dict(params, scale=1 + (params["scale"] - 1) * strength)
        for key in ("degrees", "dx", "dy"):
            adjusted[key] = params[key] * strength
        result = _transform(image, boxes, adjusted)
        if not result[2]["rejected"]:
            break
    result[2]["previous_rejected"] = rejected
    return result


class InputPolicy(base.TrainPolicy):
    """Retain V3 logs verbatim for E0. Track the RGB and all supervision before resizing."""

    def __init__(self, rows, seed, policy, output, *, changes):
        if policy != policy_for(changes):
            raise ValueError("Wrong sampler for the requested changes")
        super().__init__(rows, seed, policy, output)
        self.changes = changes
        self.narrow = {key: narrow_classes(row) for key, row in self.rows.items()}
        self.input_history = []
        self.examples = {}

    def begin(self, epoch):
        self.digest = sha256()
        self.counts = Counter()
        self.histogram = [[0] * 4 for _ in range(3)]
        return super().begin(epoch)

    def load(self, key, path):
        import numpy as np

        narrow = self.narrow[key]
        row = self.rows[key]

        def apply(image, regions, params):
            rgb, mapped, record = augment(image, regions, params, changes=self.changes, has_narrow=bool(narrow))
            if record["pixels_changed"] and len(self.examples) < 3:
                classes = base._classes(row)
                targets = regions[:len(classes)]
                edge = len(targets) and ((targets[:, :2] <= .02).any() or (targets[:, 2:] >= .98).any())
                for kind, eligible in (("edge", edge), ("G1_narrow", 0 in narrow), ("G3", 2 in classes)):
                    if eligible and kind not in self.examples:
                        base._overlay(self.directory / f"{kind}.png", (image, regions), (rgb, mapped), classes)
                        self.examples[kind] = dict(epoch=self.epoch, image_id=key, draw=len(self.draws))
            return rgb, mapped, record

        with patch.object(base, "transform", apply):
            draw = super().load(key, path)
        if len(draw.boxes) != int(row["box_count"]) or len(draw.ignored) != len(row["ignore_boxes"]):
            raise RuntimeError(f"Changed supervision count in {key}")
        self.digest.update(key.encode("ascii"))
        self.digest.update(bytes([draw.full]))
        for array in (draw.image, draw.boxes, draw.classes, draw.ignored):
            self.digest.update(str((array.shape, array.dtype.str)).encode("ascii"))
            self.digest.update(array.tobytes())
        record = self.draws[-1]
        self.counts["retry_draws"] += int("previous_rejected" in record)
        self.counts["retries"] += len(record.get("previous_rejected", ()))
        if 1 in draw.classes:
            self.counts["g2_draws"] += 1
            self.counts["g2_rejected"] += int(record.get("rejected", False))
        h, w = draw.image.shape[:2]
        for regions in (draw.boxes, draw.ignored):
            if not (np.isfinite(regions).all() and (regions >= 0).all() and (regions <= 1).all()
                    and (regions[:, 2:] > regions[:, :2]).all()):
                raise ValueError(f"Invalid transformed geometry in {key}")
        for cls, (x1, y1, x2, y2) in zip(draw.classes, draw.boxes, strict=True):
            side = min((float(x2) - x1) * w, (float(y2) - y1) * h) * 640 / max(w, h)
            self.histogram[cls][sum(side >= limit for limit in (16, 32, 64))] += 1
        return draw

    def finish(self, updates, skipped):
        super().finish(updates, skipped)
        self.input_history.append(dict(epoch=self.epoch, input_sha256=self.digest.hexdigest(),
                                       bands_by_class=self.histogram, **self.counts))

    def metadata(self):
        return dict(**super().metadata(), input_history=self.input_history, extra_examples=self.examples,
                    transformed_short_side_bands_px640=[0, 16, 32, 64])


def weighted_yolo_bce(masked, bce, ignored, scores, targets, factor=G2_FACTOR):
    """Weight only -target[G2]*log(sigmoid(score[G2])). Keep negative terms, even for soft labels."""
    from torch.nn import functional as F

    if factor == 1:
        return masked(bce, ignored, scores, targets)
    if scores.shape[-1] != 3 or bce.reduction != "none" or bce.pos_weight is not None or bce.weight is not None:
        raise ValueError("Expected unweighted BCE for three classes")

    def positive_loss(logits, labels):
        return F.binary_cross_entropy_with_logits(
            logits, labels, reduction="none", pos_weight=logits.new_tensor([1., factor, 1.])
        )
    return masked(positive_loss, ignored, scores, targets)


def weighted_ssd_loss(model, targets, head_outputs, anchors, matched_idxs, factor=G2_FACTOR):
    """Preserve native hard negatives. Add only the increment on matched foreground label 2."""
    import torch

    result = compute_partial_loss(model, targets, head_outputs, anchors, matched_idxs)
    if factor == 1:
        return result
    positive = torch.stack(matched_idxs) >= 0
    g2 = torch.zeros_like(positive)
    for mask, fg, target, indices in zip(g2, positive, targets, matched_idxs, strict=True):
        mask[fg] = target["labels"][indices[fg]] == 2
    log_prob = head_outputs["cls_logits"].log_softmax(dim=-1)
    extra = -log_prob[..., 2][g2].sum() / positive.sum().clamp_min(1)
    result["classification"] = result["classification"] + (factor - 1) * extra
    return result


class StepLog:
    """Observe the existing pre-clip gradient norm and effective optimizer groups."""

    def __init__(self, stream):
        self.stream = stream
        self.count = 0
        self.peak_norm = 0.0
        self.groups = None

    @contextmanager
    def trace(self, optimizer, epoch, before_step=None):
        import torch

        original = torch.nn.utils.clip_grad_norm_

        def capture(*args, **kwargs):
            kwargs["error_if_nonfinite"] = True
            norm = original(*args, **kwargs)
            if before_step is not None:
                before_step(optimizer)
            values = [float(group["lr"]) for group in optimizer.param_groups]
            if not all(math.isfinite(value) and value >= 0 for value in values) or not math.isfinite(float(norm)):
                raise RuntimeError("Non-finite gradient or invalid learning rate")
            groups = [dict(name=group.get("param_group", "all"), betas=list(group["betas"]),
                           weight_decay=group["weight_decay"]) for group in optimizer.param_groups]
            if self.groups is None:
                self.groups = groups
            elif groups != self.groups:
                raise RuntimeError("AdamW momentum or decay changed during training")
            self.count += 1
            self.peak_norm = max(self.peak_norm, float(norm))
            record = dict(epoch=epoch, step=self.count, lr=values, grad_norm=float(norm))
            self.stream.write(json.dumps(record, allow_nan=False) + "\n")
            return norm

        with patch.object(torch.nn.utils, "clip_grad_norm_", capture):
            yield


def _configure_yolo(stack, changes, trace, root):
    from .. import train_yolo
    train_yolo._load_ultralytics(root)
    from .. import train_yolo_partial as yolo
    from ultralytics.cfg import DEFAULT_CFG

    class Trainer(yolo.PartialDetectionTrainer):
        def __init__(self, *, overrides, **kwargs):
            options = dict(overrides)
            if "E2a" in changes:
                options.update(warmup_epochs=float(WARMUP), warmup_bias_lr=0.0)
            if "E2b" in changes:
                options.update(cos_lr=True, lrf=LAST_LR_FRACTION)
            if "E4" in changes:
                options["weight_decay"] = float(DEFAULT_CFG.weight_decay) * 2
            super().__init__(overrides=options, **kwargs)

        def optimizer_step(self):
            with trace.trace(self.optimizer, self.epoch + 1):
                return super().optimizer_step()

    stack.enter_context(patch.object(yolo, "PartialDetectionTrainer", Trainer))
    if "E5" in changes:
        # Shared call inside PartialDetectionLoss covers both YOLO26 branches.
        weighted = partial(weighted_yolo_bce, yolo.masked_classification_loss)
        stack.enter_context(patch.object(yolo, "masked_classification_loss", weighted))
    return train_yolo


def ssd_lr(initial, changes, epochs, epoch, index, batches):
    """Use a constant base for SSD unless E2b requests the same cosine multiplier as YOLO."""
    multiplier = 1.0
    if "E2b" in changes:
        cosine = (1 + math.cos(math.pi * (epoch - 1) / epochs)) * 0.5
        multiplier = LAST_LR_FRACTION + (1 - LAST_LR_FRACTION) * cosine
    if "E2a" in changes:
        multiplier *= min(1., ((epoch - 1) * batches + index) / (WARMUP * batches))
    return initial * multiplier


def _configure_ssd(stack, changes, trace, epochs):
    from .. import train_ssdlite as ssd, ssdlite_ignored
    if "E4" in changes:
        stack.enter_context(patch.object(ssd, "WEIGHT_DECAY", ssd.WEIGHT_DECAY * 2))
    if "E5" in changes:
        stack.enter_context(patch.object(ssdlite_ignored, "compute_partial_loss", weighted_ssd_loss))
    native_epoch = ssd._loss_epoch

    def loss_epoch(model, samples, batch, device, optimizer=None, *, policy=None):
        if optimizer is None:
            return native_epoch(model, samples, batch, device)
        batches = math.ceil(len(samples) / batch)

        def set_lr(opt):
            index = math.ceil(len(policy.draws) / batch) - 1
            rate = ssd_lr(ssd.LEARNING_RATE, changes, epochs, policy.epoch, index, batches)
            for group in opt.param_groups:
                group["lr"] = rate

        with trace.trace(optimizer, policy.epoch, set_lr):
            return native_epoch(model, samples, batch, device, optimizer, policy=policy)

    stack.enter_context(patch.object(ssd, "_loss_epoch", loss_epoch))
    return ssd


def train(root, dataset, splits, weights, output, *, name, changes, epochs, batch, seed, device,
          patience, image_size, class_names):
    """Same return value as V3 backend.train with auditable, per-run overrides."""
    if root != configure():
        raise ValueError("Unexpected project root")
    from ..build_public_v0 import read_json, sha256 as file_hash
    from ..policenta_detector_data import DATASET_V3, CLASS_NAMES_V3
    from ..run_detector_comparison import MODELS
    import torch

    policy = policy_for(changes)
    dataset = project_path(root, dataset)
    if dataset != root / "data" / "processed" / DATASET_V3 or tuple(class_names) != tuple(CLASS_NAMES_V3):
        raise ValueError("Expected the original locked three-class dataset")
    if set(splits) != {"train", "val"} or any(
            not rows or any(row["split"] != split for row in rows) for split, rows in splits.items()):
        raise ValueError("Expected only train and validation")
    if name not in MODELS or image_size != MODELS[name][2]:
        raise ValueError("Unexpected detector or input size")
    pretrained = root / "models" / "pretrained"
    record = read_json(pretrained / "checkpoints.json")[MODELS[name][1]]
    if project_path(root, weights) != pretrained / record["file"] or file_hash(weights) != record["sha256"]:
        raise ValueError("Unexpected pretrained checkpoint")
    output = project_path(root, output)
    if not output.is_relative_to(root / "outputs" / "train") or output.name != name:
        raise ValueError("Expected a dedicated model folder in outputs/train")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite {output}")
    cuda = str(device) != "cpu"
    if cuda:
        torch.cuda.reset_peak_memory_stats(0)
    log = output / "optimizer.jsonl"
    with ExitStack() as stack:
        trace = StepLog(stack.enter_context(log.open("x", encoding="utf8", newline="\n", buffering=1)))
        engine = (_configure_ssd(stack, changes, trace, epochs) if name == "ssdlite"
                  else _configure_yolo(stack, changes, trace, root))
        stack.enter_context(patch.object(engine, "TrainPolicy", partial(InputPolicy, changes=changes)))
        checkpoint, info = engine.train(
            root, dataset, splits, weights, output, epochs=epochs, batch=batch, seed=seed, device=device,
            patience=patience, image_size=image_size, class_names=class_names, policy=policy
        )
    updates = info.get("optimizer_updates", info.get("optimizer_steps"))
    if not trace.count or updates != trace.count or trace.count != sum(e["optimizer_steps"] for e in info["policy_history"]):
        raise RuntimeError("Optimizer updates, EMA/SSD counters and gradient checks disagree")
    info.update(
        changes=list(changes), gradient_checks=trace.count, max_gradient_norm=trace.peak_norm,
        optimizer_groups=trace.groups, optimizer_trace_sha256=file_hash(log),
        peak_vram_bytes=torch.cuda.max_memory_allocated(0) if cuda else None,
        lr_schedule="cosine" if "E2b" in changes else ("constant" if name == "ssdlite" else "linear"),
        warmup_epochs=WARMUP if "E2a" in changes else 0, accumulation=1,
        positive_g2_factor=G2_FACTOR if "E5" in changes else 1.0,
    )
    return checkpoint, info
