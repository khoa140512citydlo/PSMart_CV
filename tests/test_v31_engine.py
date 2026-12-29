"""CPU fixtures for V3.1 interventions. No model downloads, training runs or real test images."""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from functools import partial

from src.psmart.bootstrap import configure
from src.psmart import v3_policy
from src.psmart.v31 import engine


def row(key="source"):
    return dict(image_id=key, split="train", group_id=key, ignore_full_image=False, confirmed_negative=False,
                box_count=3, label_rows=json.dumps(["0 .5 .5 .05 .2", "1 .2 .8 .04 .1", "2 .3 .5 .1 .02"]),
                ignore_boxes=[[.92, .85, .995, .95]], width="64", height="64")


class PolicyTest(TestCase):
    @classmethod
    def setUpClass(cls):
        configure()

    def test_e0_exact_inputs_labels_and_json(self):
        import numpy as np
        from PIL import Image

        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = [row(str(i)) for i in range(8)]
            for i in range(8):
                Image.new("RGB", (64, 64), (i, 33, 44)).save(path / f"{i}.png")
            seen = []
            for directory, policy in (("v3", v3_policy.TrainPolicy),
                                      ("v31", partial(engine.InputPolicy, changes=()))):
                folder = path / directory
                folder.mkdir()
                schedule = policy(rows, 42, "D", folder)
                order = schedule.begin(1)
                samples = [schedule.load(key, path / f"{key}.png") for key in order]
                schedule.finish(2, 0)
                seen.append((samples, (folder / "policy" / "epoch-001.json").read_bytes()))
            self.assertEqual(seen[0][1], seen[1][1])
            for expected, actual in zip(seen[0][0], seen[1][0], strict=True):
                for field in ("image", "boxes", "classes", "ignored"):
                    np.testing.assert_array_equal(getattr(expected, field), getattr(actual, field))
            summary = schedule.metadata()["input_history"][0]
            self.assertEqual(summary["g2_draws"], 8)
            self.assertEqual(len(summary["input_sha256"]), 64)
            self.assertEqual([sum(values) for values in summary["bands_by_class"]], [8] * 3)

    def test_sampler_and_size_boundary(self):
        self.assertEqual(engine.policy_for(("E1", "E3")), "C")
        self.assertEqual(engine.policy_for(("E6",)), "D")
        self.assertEqual(engine.narrow_classes(row()), {1, 2})
        for invalid in ("E1", ("E7",), ("E1", "E1")):
            with self.assertRaises(ValueError):
                engine.policy_for(invalid)
        ids = [str(i) for i in range(100)]
        order = v3_policy.epoch_order([row(i) for i in ids], 42, 1, engine.policy_for(("E1",)))
        self.assertEqual(sorted(order), sorted(ids))

    def test_retry_when_ignore_is_clipped_and_e6(self):
        import numpy as np
        image = np.full((100, 100, 3), 75, np.uint8)
        regions = np.array([[.1, .1, .3, .3], [.90, .1, .99, .3]], np.float32)
        params = dict(dx=.05, dy=0., flip=False, scale=1., degrees=0., brightness=1.1, contrast=1.)
        _, _, original = engine.augment(image, regions, params, changes=(), has_narrow=True)
        self.assertTrue(original["rejected"])
        _, mapped, retry = engine.augment(image, regions, params, changes=("E3",), has_narrow=True)
        self.assertFalse(retry["rejected"])
        self.assertEqual(len(retry["previous_rejected"]), 2)
        self.assertEqual(retry["params"]["dx"], .0125)
        self.assertEqual(retry["params"]["brightness"], 1.1)
        np.testing.assert_allclose(mapped[:, 0], regions[:, 0] + .0125, atol=1e-6)
        for has_narrow, expected in ((True, 1.), (False, .92)):
            _, _, result = engine.augment(image, regions, dict(params, dx=0., scale=.92),
                                          changes=("E3", "E6"), has_narrow=has_narrow)
            self.assertEqual(result["params"]["scale"], expected)
        fallback = engine.augment(image, regions, dict(params, dx=.20), changes=("E3",), has_narrow=True)
        self.assertTrue(fallback[2]["rejected"])
        np.testing.assert_array_equal(fallback[0], image)
        np.testing.assert_array_equal(fallback[1], regions)

    def test_lr_and_nonfinite(self):
        import torch

        self.assertEqual(engine.ssd_lr(.01, (), 30, 27, 2, 153), .01)
        self.assertEqual(engine.ssd_lr(.01, ("E2a",), 30, 1, 0, 153), 0.)
        self.assertEqual(engine.ssd_lr(.01, ("E2a",), 30, 4, 0, 153), .01)
        self.assertAlmostEqual(engine.ssd_lr(.01, ("E2b",), 30, 16, 0, 153), .00505)
        trace = engine.StepLog(StringIO())
        parameter = torch.nn.Parameter(torch.ones(1))
        optimizer = SimpleNamespace(param_groups=[dict(lr=.01, weight_decay=.01, betas=(.9, .999))])
        original = torch.nn.utils.clip_grad_norm_
        with trace.trace(optimizer, 1):
            parameter.grad = torch.full((1,), 3.)
            torch.nn.utils.clip_grad_norm_([parameter], 1.)
            parameter.grad = torch.full((1,), float("inf"))
            with self.assertRaises(RuntimeError):
                torch.nn.utils.clip_grad_norm_([parameter], 1.)
        self.assertIs(torch.nn.utils.clip_grad_norm_, original)
        self.assertEqual(trace.peak_norm, 3.)
        self.assertEqual(trace.count, 1)


class LossTest(TestCase):
    @classmethod
    def setUpClass(cls):
        from src.psmart.train_yolo import _load_ultralytics
        _load_ultralytics(configure())

    def test_yolo26_both_branches_and_yolo11(self):
        import torch
        from src.psmart import train_yolo_partial as yolo

        def run(dual, factor):
            bins = 1 if dual else 16
            head = SimpleNamespace(nc=3, stride=torch.tensor([8.]), reg_max=bins)
            model = SimpleNamespace(end2end=dual, model=[head], parameters=lambda: iter([torch.zeros(1)]),
                                    args=SimpleNamespace(box=7.5, cls=.5, dfl=1.5, epochs=30))
            batch = dict(img=torch.zeros(2, 3, 32, 32), batch_idx=torch.tensor([0]), cls=torch.tensor([[1.]]),
                         bboxes=torch.tensor([[.125, .125, .25, .25]]),
                         ignore_boxes=torch.tensor([[[0., 0., .5, .25]], [[0., 0., 0., 0.]]]),
                         ignore_full_image=torch.tensor([False, True]))
            heads = {}
            for key in ("one2one", "one2many") if dual else ("native",):
                boxes = torch.full((2, 4 * bins, 16), .5)
                if bins > 1:
                    boxes.view(2, 4, bins, 16)[:, :, :2] = 18.
                heads[key] = dict(feats=[torch.zeros(2, 1, 4, 4)], scores=torch.zeros(2, 3, 16, requires_grad=True),
                                  boxes=boxes.requires_grad_())
            masked = yolo.masked_classification_loss
            fn = masked if factor is None else partial(engine.weighted_yolo_bce, masked, factor=factor)
            with patch.object(yolo, "masked_classification_loss", fn):
                loss, _ = yolo.PartialDetectionModel.init_criterion(model)(heads if dual else heads["native"], batch)
                loss.sum().backward()
            return loss.detach(), {key: value["scores"].grad for key, value in heads.items()}

        for dual in (False, True):
            raw, grads = run(dual, None)
            torch.testing.assert_close((raw, grads), run(dual, 1.))
            weighted, modified = run(dual, 1.5)
            self.assertGreater(float(weighted[1]), float(raw[1]))
            torch.testing.assert_close(raw[[0, 2]], weighted[[0, 2]])
            for key, grad in modified.items():
                self.assertLess(float(grad[0, 1, 0]), float(grads[key][0, 1, 0]))
                torch.testing.assert_close(grad[0, [0, 2]], grads[key][0, [0, 2]])
                self.assertFalse(grad[1].any())
                self.assertFalse(grad[0, :, 1].any())
                self.assertGreater(float(grad[0, 1, 2]), 0.)

    def test_ssd_foreground_id_two_and_hard_negatives(self):
        import torch
        from torchvision.models.detection._utils import BoxCoder

        def run(factor):
            anchors = torch.tensor([[12., 12., 28., 28.], [31., 12., 47., 28.], [90., 40., 110., 60.]])
            model = SimpleNamespace(transform=SimpleNamespace(fixed_size=(320, 160)),
                                    box_coder=BoxCoder((10., 10., 5., 5.)), neg_to_pos_ratio=3)
            logits = torch.zeros((1, 3, 4), requires_grad=True)
            predictions = dict(cls_logits=logits, bbox_regression=torch.zeros((1, 3, 4), requires_grad=True))
            targets = [dict(boxes=anchors[:1], labels=torch.tensor([2]),
                            normalized_ignore_boxes=torch.tensor([[0., 0., .15, .25]]))]
            fn = engine.compute_partial_loss if factor is None else partial(engine.weighted_ssd_loss, factor=factor)
            loss = fn(model, targets, predictions, [anchors], [torch.tensor([0, -1, -1])])
            sum(loss.values()).backward()
            return logits.grad[0]
        raw = run(None)
        torch.testing.assert_close(raw, run(1.))
        weighted = run(1.5)
        torch.testing.assert_close(weighted[0], raw[0] * 1.5)
        torch.testing.assert_close(weighted[1:], raw[1:])
        self.assertFalse(weighted[1].any())
        self.assertLess(float(weighted[2, 0]), 0.)
