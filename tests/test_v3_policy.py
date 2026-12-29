"""CPU-only checks for the shared V3 training policy and native detection adapters."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from src.psmart.bootstrap import configure
from src.psmart.v3_policy import TrainPolicy, check_supervision, epoch_order, transform


def _row(i, classes=(0, 1, 2)):
    return dict(image_id=f"img{i}", split="train", group_id=str(i), sampling_group=f"pair{i // 2}",
                label_rows=json.dumps([f"{c} {0.25 + 0.2 * c} 0.5 0.12 0.25" for c in classes]),
                width=64, height=32, box_count=len(classes), ignore_full_image=False,
                confirmed_negative=False, ignore_boxes=[[0.2, 0.15, 0.75, 0.35]])


class SamplingTest(unittest.TestCase):
    def test_schedules_do_not_depend_on_native_loader_order(self):
        rows = [_row(i, (0,) if i > 1 else (0, 1)) for i in range(30)]
        rows.append(dict(_row(30, ()), ignore_full_image=True))
        rare = Counter()
        for epoch in range(1, 31):
            plain = epoch_order(rows, 42, epoch, "A")
            self.assertEqual(plain, epoch_order(rows[::-1], 42, epoch, "C"))
            self.assertEqual(len(set(plain)), len(rows))
            balanced = epoch_order(rows, 42, epoch, "B")
            self.assertEqual(balanced, epoch_order(rows[::-1], 42, epoch, "D"))
            self.assertEqual(len(balanced), len(rows))
            self.assertEqual(balanced.count("img30"), 1)
            self.assertLessEqual(max(Counter(balanced).values()), 3)
            group_counts = Counter(int(k[3:]) // 2 for k in balanced)
            self.assertLessEqual(max(group_counts.values()), 4)
            rare.update({epoch: group_counts[0]})
        self.assertGreater(sum(rare.values()), 60)
        self.assertNotEqual(plain, epoch_order(rows, 43, epoch, "A"))
        with self.assertRaises(ValueError):
            epoch_order([dict(rows[0], split="val")], 42, 1, "B")
        with self.assertRaises(ValueError):
            epoch_order(rows, 42, 1, "E")

    def test_only_reviewed_negatives_are_eligible(self):
        empty = dict(_row(0, ()), ignore_boxes=[])
        with self.assertRaises(ValueError):
            check_supervision(empty)
        check_supervision(dict(empty, confirmed_negative=True))
        check_supervision(dict(empty, ignore_full_image=True))
        for invalid in (dict(empty, confirmed_negative=True, ignore_boxes=[[0, 0, 1, 1]]),
                        dict(empty, ignore_full_image="False"), dict(_row(0), ignore_full_image=True),
                        _row(0, (3,))):
            with self.assertRaises(ValueError):
                check_supervision(invalid)


class GeometryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure()

    def test_pixel_and_box_flip_clipping_rejection_and_empty(self):
        import numpy as np

        image = np.arange(32 * 64 * 3, dtype=np.uint8).reshape(32, 64, 3)
        regions = np.array([[0.25, 0.2, 0.5, 0.4], [0.0, 0.2, 0.1, 0.4]])
        p = dict(degrees=0, scale=1, dx=0, dy=0, flip=True, contrast=1, brightness=1)
        flipped, boxes, info = transform(image, regions, p)
        self.assertTrue(info["pixels_changed"])
        np.testing.assert_array_equal(flipped, image[:, ::-1])
        np.testing.assert_allclose(boxes, [[0.5, 0.2, 0.75, 0.4], [0.9, 0.2, 1.0, 0.4]])
        clipped, boxes, info = transform(image, regions, dict(p, dx=-0.005))
        self.assertFalse(info["rejected"])
        self.assertEqual(info["clipped_boxes"], 1)
        self.assertEqual(boxes[1, 2], 1)
        # Clipping just the ignore rectangle too far must cancel the whole draw.
        same, original, info = transform(image, regions, dict(p, dx=-0.05))
        self.assertTrue(info["rejected"])
        np.testing.assert_array_equal(same, image)
        np.testing.assert_array_equal(original, regions)
        _, empty, _ = transform(image, regions[:0], p)
        self.assertEqual(empty.shape, (0, 4))

    def test_rotated_bounds_enclose_all_corners_and_matrix_is_invertible(self):
        import numpy as np

        p = dict(degrees=3, scale=0.93, dx=0.04, dy=-0.03, flip=True, contrast=1.05, brightness=1.15)
        image = np.full((96, 48, 3), 100, dtype=np.uint8)
        _, boxes, info = transform(image, np.array([[0.25, 0.25, 0.75, 0.75]]), p)
        corners = np.array([[12, 24, 1], [36, 24, 1], [36, 72, 1], [12, 72, 1]])
        matrix = np.vstack([info["edge_affine"], [0, 0, 1]])
        rotated = corners @ matrix.T
        np.testing.assert_allclose(rotated @ np.linalg.inv(matrix).T, corners)
        low = rotated[:, :2].min(axis=0)
        high = rotated[:, :2].max(axis=0)
        np.testing.assert_allclose(boxes[0] * [48, 96, 48, 96], [*low, *high], atol=1e-5)

    def test_exif_rotation_requires_oriented_source(self):
        from PIL import Image

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            photo = Image.new("RGB", (64, 32))
            exif = photo.getexif()
            exif[274] = 6
            photo.save(folder / "img1.jpg", exif=exif)
            schedule = TrainPolicy([_row(1)], 42, "C", folder)
            schedule.begin(1)
            with self.assertRaises(ValueError):
                schedule.load("img1", folder / "img1.jpg")

    def test_native_yolo_and_ssd_consume_same_draw_on_both_aspects(self):
        from src.psmart.train_yolo import _load_ultralytics

        _load_ultralytics(configure())
        import numpy as np
        from PIL import Image
        from ultralytics.cfg import DEFAULT_CFG
        from ultralytics.utils.ops import xywh2xyxy

        from src.psmart.train_ssdlite import _policy_batch
        from src.psmart.train_yolo_partial import PartialYOLODataset

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ("images", "labels", "ssd", "yolo"):
                (folder / name).mkdir()
            rows = [_row(1), dict(_row(2), width=32, height=64),
                    dict(_row(3, ()), ignore_full_image=True, ignore_boxes=[[0., 0., 1., 1.]]),
                    dict(_row(4, ()), confirmed_negative=True, ignore_boxes=[])]
            for row in rows:
                key = row["image_id"]
                picture = Image.new("RGB", (row["width"], row["height"]), (120, 50, 220))
                picture.save(folder / "images" / f"{key}.jpg")
                (folder / "labels" / f"{key}.txt").write_text("\n".join(json.loads(row["label_rows"])), encoding="ascii")
            a = TrainPolicy(rows, 42, "C", folder / "ssd")
            b = TrainPolicy(rows[::-1], 42, "C", folder / "yolo")
            order = a.begin(1)
            self.assertEqual(order, b.begin(1))
            samples = [SimpleNamespace(image_id=key, image_path=folder / "images" / f"{key}.jpg",
                                       size=(a.rows[key]["width"], a.rows[key]["height"])) for key in order]
            images, targets = _policy_batch(samples, "cpu", a)
            ds = PartialYOLODataset(img_path=str(folder / "images"), imgsz=64, batch_size=4, augment=False,
                                    hyp=DEFAULT_CFG, rect=False, stride=32, pad=0, task="detect",
                                    data={"names": {0: "G1", 1: "G2", 2: "G3"}, "channels": 3},
                                    ignore_by_image={r["image_id"]: r["ignore_boxes"] for r in rows},
                                    fully_ignored={"img3"}, schedule=b)
            items = [ds[i] for i in range(len(order))]
            result = ds.collate_fn([item.copy() for item in items])
            self.assertEqual(result["ignore_full_image"].sum().item(), 1)
            self.assertEqual(result["cls"].shape, (6, 1))
            for i, key in enumerate(order):
                item = items[i]
                self.assertEqual(Path(item["im_file"]).stem, key)
                w, h = samples[i].size
                x, y = (64 - w) // 2, (64 - h) // 2
                shift = np.array([x, y, x, y])
                np.testing.assert_allclose(item["img"][:, y:y+h, x:x+w].numpy(), images[i].numpy() * 255, atol=1e-4)
                np.testing.assert_allclose(xywh2xyxy(item["bboxes"]).numpy() * 64 - shift,
                                           targets[i]["boxes"].numpy(), atol=1e-4)
                np.testing.assert_array_equal(item["cls"].flatten().numpy() + 1, targets[i]["labels"].numpy())
                if len(item["cls"]):
                    np.testing.assert_allclose(item["ignore_boxes"].numpy() * 64 - shift,
                                               targets[i]["normalized_ignore_boxes"].numpy() * [w, h, w, h], atol=1e-4)
            a.finish(1, 0)
            b.finish(1, 0)
            self.assertEqual(a.metadata()["policy_history"], b.metadata()["policy_history"])
            self.assertTrue((a.directory / "mixed.png").is_file())
            self.assertTrue((a.directory / "G2.png").is_file())
            self.assertGreater(a.history[0]["pixels_changed"], 0)


class LossTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.psmart.train_yolo import _load_ultralytics

        _load_ultralytics(configure())

    def test_three_class_yolo_mask_positive_negative_and_full_ignore(self):
        import torch

        from src.psmart.train_yolo_partial import PartialDetectionModel

        for end2end in (True, False):
            reg_max = 1 if end2end else 16
            head = SimpleNamespace(nc=3, stride=torch.tensor([8.]), reg_max=reg_max)
            model = SimpleNamespace(end2end=end2end, model=[head], parameters=lambda: iter([torch.zeros(1)]),
                                    args=SimpleNamespace(box=7.5, cls=0.5, dfl=1.5, epochs=10))
            batch = {"img": torch.zeros(3, 3, 32, 32), "batch_idx": torch.tensor([0]),
                     "cls": torch.tensor([[0.]]), "bboxes": torch.tensor([[0.125, 0.125, 0.25, 0.25]]),
                     "ignore_boxes": torch.tensor([[[0., 0., 0.5, 0.25]], [[0.] * 4], [[0.] * 4]]),
                     "ignore_full_image": torch.tensor([False, True, False])}
            branches = {name: {"feats": [torch.zeros(3, 1, 4, 4)],
                               "scores": torch.zeros(3, 3, 16, requires_grad=True),
                               "boxes": torch.full((3, 4 * reg_max, 16), 0.5, requires_grad=True)}
                        for name in (("one2many", "one2one") if end2end else ("one2many",))}
            criterion = PartialDetectionModel.init_criterion(model)
            loss, _ = criterion(branches if end2end else branches["one2many"], batch)
            loss.sum().backward()
            for branch in branches.values():
                grad = branch["scores"].grad
                self.assertEqual(grad[0, :, 1].count_nonzero().item(), 0)
                self.assertEqual(grad[1].count_nonzero().item(), 0)
                self.assertGreater(grad[2].count_nonzero().item(), 0)
                self.assertGreater(grad[0, :, 0].count_nonzero().item(), 0)

    def test_all_ignored_skips_forward_optimizer_decay_and_ema(self):
        import torch

        from src.psmart.train_yolo_partial import PartialDetectionModel, PartialDetectionTrainer

        model = SimpleNamespace(training=True, criterion=object())
        batch = {"img": torch.zeros(1, 3, 32, 32), "_skip_model_update": True}
        loss, _ = PartialDetectionModel.loss(model, batch)
        loss.sum().backward()
        p = torch.nn.Parameter(torch.ones(1))
        trainer = SimpleNamespace(accumulate=1, fully_ignored_batch=True, skipped_ignored_batches=0,
                                  optimizer=torch.optim.AdamW([p], lr=0.1, weight_decay=0.1))
        PartialDetectionTrainer.optimizer_step(trainer)
        self.assertEqual(p.item(), 1.)
        self.assertEqual(trainer.skipped_ignored_batches, 1)

    def test_ssd_true_negative_and_hard_negative_mask_on_four_columns(self):
        import torch
        from torchvision.models.detection._utils import BoxCoder

        from src.psmart.ssdlite_ignored import compute_partial_loss

        anchors = torch.tensor([[0., 0., 12., 12.], [12., 0., 24., 12.], [32., 0., 44., 12.]])
        model = SimpleNamespace(transform=SimpleNamespace(fixed_size=(64, 32)),
                                box_coder=BoxCoder((10., 10., 5., 5.)), neg_to_pos_ratio=3)
        logits = torch.zeros((2, 3, 4), requires_grad=True)
        targets = [{"boxes": anchors[:1], "labels": torch.tensor([1]),
                    "normalized_ignore_boxes": torch.tensor([[0., 0., 0.5, 1.]])},
                   {"boxes": anchors[:0], "labels": torch.empty(0, dtype=torch.int64), "ignore_full_image": False}]
        result = compute_partial_loss(model, targets, {"cls_logits": logits, "bbox_regression": torch.zeros_like(logits)},
                                      [anchors, anchors], [torch.tensor([0, -1, -1]), torch.tensor([-1, -1, -1])])
        sum(result.values()).backward()
        self.assertLess(logits.grad[0, 0, 1].item(), 0)
        self.assertEqual(logits.grad[0, 1].count_nonzero().item(), 0)
        self.assertLess(logits.grad[1, 0, 0].item(), 0)
