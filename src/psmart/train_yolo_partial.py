"""Ultralytics YOLO detection with explicit ignored supervision regions."""

from copy import copy
from math import ceil
from pathlib import Path

import numpy as np
import torch
from torch.nn.utils.rnn import pad_sequence
from ultralytics.data.dataset import YOLODataset
from ultralytics.models.yolo.detect import DetectionTrainer, DetectionValidator
from ultralytics.nn.tasks import DetectionModel
from ultralytics.utils import LOGGER, RANK, nms, ops
from ultralytics.utils.loss import E2ELoss, v8DetectionLoss
from ultralytics.utils.tal import make_anchors

from .detection_metrics import evaluate


class PartialYOLODataset(YOLODataset):
    """Letterbox known targets and ignored regions with the same transform."""

    def __init__(self, *args, ignore_by_image, fully_ignored, schedule=None, **kwargs):
        self.ignore_by_image = ignore_by_image
        self.fully_ignored = fully_ignored
        self.schedule = schedule
        super().__init__(*args, **kwargs)
        if schedule is not None:
            self.policy_files = {Path(path).stem: Path(path) for path in self.im_files}
            if self.policy_files.keys() != schedule.rows.keys():
                raise RuntimeError("V3 train loader differs from the sampling population")

    def get_image_and_label(self, index):
        if self.schedule is None:
            return super().get_image_and_label(index)
        import cv2

        # The shared draw is still in source coordinates. Reproduce BaseDataset's
        # long-side resize before the native LetterBox and Format stages.
        key = self.schedule.order[index]
        path = self.policy_files[key]
        draw = self.schedule.load(key, path)
        image = cv2.cvtColor(draw.image, cv2.COLOR_RGB2BGR)
        h, w = image.shape[:2]
        ratio = self.imgsz / max(h, w)
        new_w, new_h = min(ceil(w * ratio), self.imgsz), min(ceil(h * ratio), self.imgsz)
        if (new_w, new_h) != (w, h):
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        boxes = np.concatenate((draw.boxes, draw.ignored))
        classes = np.concatenate((draw.classes, np.full(len(draw.ignored), -1, dtype=np.int64)))
        # The ignore markers are already included here. Avoid a second injection.
        return super().update_labels_info({
            "im_file": str(path), "img": image, "ori_shape": (h, w), "resized_shape": (new_h, new_w),
            "ratio_pad": (new_h / h, new_w / w), "normalized": True, "bbox_format": "xyxy",
            "bboxes": boxes, "cls": classes.astype(np.float32).reshape(-1, 1),
        })

    def update_labels_info(self, label):
        ignored = self.ignore_by_image[Path(label["im_file"]).stem]
        if ignored:
            if not label["normalized"] or label["bbox_format"] != "xywh":
                raise RuntimeError("Expected normalized YOLO xywh labels before letterboxing")
            boxes = ops.xyxy2xywh(np.asarray(ignored, dtype=np.float32))
            label["bboxes"] = np.concatenate((label["bboxes"], boxes))
            # The marker exists only within the transform and is removed before batching.
            label["cls"] = np.concatenate((label["cls"], np.full((len(boxes), 1), -1, dtype=np.float32)))
        return super().update_labels_info(label)

    def __getitem__(self, index):
        sample = super().__getitem__(index)
        ignored = sample["cls"].flatten() == -1
        sample["ignore_boxes"] = ops.xywh2xyxy(sample["bboxes"][ignored])
        sample["ignore_full_image"] = Path(sample["im_file"]).stem in self.fully_ignored
        for key in ("bboxes", "cls", "batch_idx"):
            sample[key] = sample[key][~ignored]
        return sample

    @staticmethod
    def collate_fn(samples):
        batch = YOLODataset.collate_fn(samples)
        batch["ignore_boxes"] = pad_sequence(batch["ignore_boxes"], batch_first=True)
        batch["ignore_full_image"] = torch.as_tensor(batch["ignore_full_image"], dtype=torch.bool)
        return batch


def ignored_anchor_mask(centers, boxes):
    """Return a per-image mask of normalized anchor centers in real ignore boxes."""
    low, high = boxes.unsqueeze(1).split(2, dim=-1)
    centers = centers[None, :, None]
    inside = (centers >= low) & (centers <= high) & (high > low)
    return inside.all(dim=-1).any(dim=-1)


def masked_classification_loss(bce, ignored, scores, targets):
    """Suppress background BCE inside ignore regions while retaining positive labels."""
    assigned = targets.gt(0).any(dim=-1)
    keep = ~ignored | assigned
    return bce(scores, targets) * keep.unsqueeze(-1)


class PartialDetectionLoss(v8DetectionLoss):
    def get_assigned_targets_and_loss(self, preds, batch):
        boxes = batch["ignore_boxes"]
        points, strides = make_anchors(preds["feats"], self.stride, 0.5)
        height, width = batch["img"].shape[-2:]
        scale = points.new_tensor((width, height))
        ignored = ignored_anchor_mask(points * strides / scale, boxes) | batch["ignore_full_image"][:, None]
        native_bce = self.bce
        self.bce = lambda scores, targets: masked_classification_loss(native_bce, ignored, scores, targets)
        try:
            return super().get_assigned_targets_and_loss(preds, batch)
        finally:
            self.bce = native_bce


class PartialDetectionModel(DetectionModel):
    def loss(self, batch, preds=None):
        # Skip even the forward pass for these training batches so that BN running
        # statistics cannot drift when the optimizer and EMA are both skipped.
        if self.training and batch.get("_skip_model_update", False):
            if getattr(self, "criterion", None) is None:
                self.criterion = self.init_criterion()
            zero = batch["img"].new_zeros(3, requires_grad=True)
            return zero, zero.detach()
        return super().loss(batch, preds)

    def init_criterion(self):
        if self.end2end:
            # Keep YOLO26's native assignments and epoch-dependent loss weights.
            # Both branches must ignore background in the same uncertain regions.
            return E2ELoss(self, loss_fn=PartialDetectionLoss)
        return PartialDetectionLoss(self)


class PartialDetectionValidator(DetectionValidator):
    """Choose the checkpoint with the project's ignore-aware multiclass mAP."""

    def __init__(self, dataloader, *, rows, class_names, **kwargs):
        self.rows = rows
        self.class_names = class_names
        super().__init__(dataloader, **kwargs)

    def init_metrics(self, model):
        super().init_metrics(model)
        self.predictions = []

    def postprocess(self, preds):
        # As in predict(), YOLO11 uses best-class NMS and YOLO26 filters its ranked detections directly.
        outputs = nms.non_max_suppression(
            preds, self.args.conf, self.args.iou, max_det=self.args.max_det, end2end=self.end2end
        )
        return [{"bboxes": result[:, :4], "conf": result[:, 4], "cls": result[:, 5]} for result in outputs]

    def update_metrics(self, preds, batch):
        for index, pred in enumerate(preds):
            gain, pad = batch["ratio_pad"][index]
            boxes = pred["bboxes"].clone()
            # BaseDataset rounds each resized side, so undo the gains independently.
            boxes[:, 0::2] = (boxes[:, 0::2] - pad[0]) / gain[1]
            boxes[:, 1::2] = (boxes[:, 1::2] - pad[1]) / gain[0]
            boxes = ops.clip_boxes(boxes, batch["ori_shape"][index])
            valid = (boxes[:, 2:] > boxes[:, :2]).all(dim=1)
            self.predictions.append({
                "image_id": Path(batch["im_file"][index]).stem,
                "boxes": boxes[valid].cpu().tolist(),
                "scores": pred["conf"][valid].cpu().tolist(),
                "class_ids": pred["cls"][valid].to(torch.int64).cpu().tolist(),
            })

    def get_stats(self):
        if (len(self.rows) != len(self.predictions) or
                {row["image_id"] for row in self.rows} != {row["image_id"] for row in self.predictions}):
            raise RuntimeError("YOLO validation predictions differ from the locked validation set")
        results = evaluate(self.rows, self.predictions, threshold=self.args.conf, class_names=self.class_names)
        keys = ("precision", "recall", "map50", "map50_95")
        self.project_metrics = dict(zip(self.metrics.keys, (results[key] for key in keys), strict=True))
        return {**self.project_metrics, "fitness": results["map50_95"]}

    def print_results(self):
        summary = ", ".join(f"{metric} {value:.4f}" for metric, value in self.project_metrics.items())
        LOGGER.info(f"Project validation ({len(self.predictions)} images): {summary}")


class PartialDetectionTrainer(DetectionTrainer):
    def __init__(self, *args, splits, class_names, schedule=None, **kwargs):
        self.splits = splits
        self.class_names = class_names
        self.schedule = schedule
        self.skipped_ignored_batches = 0
        super().__init__(*args, **kwargs)

    def get_model(self, cfg=None, weights=None, verbose=True):
        model = PartialDetectionModel(cfg, nc=self.data["nc"], ch=self.data["channels"], verbose=verbose and RANK == -1)
        if weights:
            model.load(weights)
        return model

    def build_dataset(self, img_path, mode="train", batch=None):
        ignore_by_image = {row["image_id"]: row["ignore_boxes"] for row in self.splits[mode]}
        fully_ignored = {row["image_id"] for row in self.splits[mode] if row.get("ignore_full_image")}
        return PartialYOLODataset(img_path=img_path, imgsz=self.args.imgsz, batch_size=batch,
                                  augment=False, hyp=self.args, rect=False, stride=self.stride,
                                  pad=0.0, prefix=f"{mode}: ",
                                  schedule=self.schedule if mode == "train" else None,
                                  task="detect", data=self.data, ignore_by_image=ignore_by_image, fully_ignored=fully_ignored)

    def get_dataloader(self, dataset_path, batch_size=16, rank=0, mode="train"):
        if self.schedule is None or mode != "train":
            return super().get_dataloader(dataset_path, batch_size, rank, mode)
        if self.args.workers or self.world_size > 1 or self.args.close_mosaic:
            raise ValueError("V3 policy expects one device, workers=0 and no mosaic")
        dataset = self.build_dataset(dataset_path, mode, batch_size)
        # Only the policy may shuffle or repeat a draw. No prefetch across epochs.
        return torch.utils.data.DataLoader(dataset, batch_size=batch_size, shuffle=False,
                                           num_workers=0, collate_fn=dataset.collate_fn, drop_last=False)

    def preprocess_batch(self, batch):
        self.fully_ignored_batch = bool(batch["ignore_full_image"].all())
        batch["_skip_model_update"] = self.fully_ignored_batch
        return super().preprocess_batch(batch)

    def optimizer_step(self):
        if self.accumulate != 1:
            raise RuntimeError("Partial YOLO training requires one batch per optimizer step")
        if self.fully_ignored_batch:
            self.optimizer.zero_grad(set_to_none=True)
            self.skipped_ignored_batches += 1
            return
        super().optimizer_step()

    def get_validator(self):
        self.loss_names = "box_loss", "cls_loss", "dfl_loss"
        return PartialDetectionValidator(self.test_loader, save_dir=self.save_dir, args=copy(self.args),
                                         _callbacks=self.callbacks, rows=self.splits["val"], class_names=self.class_names)
