import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.psmart.bootstrap import configure
from src.psmart.ssdlite_ignored import compute_partial_loss


class SSDLiteIgnoreLossTest(unittest.TestCase):
    def _loss(self, matches, *, ignore_full_image=False):
        configure()
        import torch
        from torchvision.models.detection._utils import BoxCoder

        # Both first anchor centers fall inside the normalized ignore region after a non-square resize.
        anchors = torch.tensor([[12., 12., 28., 28.], [31., 12., 47., 28.], [90., 40., 110., 60.]])
        foreground_boxes = anchors[:1] if matches[0] >= 0 else anchors[:0]
        model = SimpleNamespace(transform=SimpleNamespace(fixed_size=(320, 160)),
                                box_coder=BoxCoder((10., 10., 5., 5.)), neg_to_pos_ratio=3)
        logits = torch.zeros((1, len(anchors), 6), requires_grad=True)
        regress = torch.zeros((1, len(anchors), 4), requires_grad=True)
        targets = [{"boxes": foreground_boxes, "labels": torch.full((len(foreground_boxes),), 5),
                    "normalized_ignore_boxes": torch.tensor([[0., 0., 0.15, 0.25]])}]
        if ignore_full_image:
            targets[0]["ignore_full_image"] = torch.ones((), dtype=torch.bool)
        losses = compute_partial_loss(model, targets, {"cls_logits": logits, "bbox_regression": regress},
                                      [anchors], [torch.tensor(matches)])
        sum(losses.values()).backward()
        return logits.grad[0]

    def test_class_five_target_wins_over_ignore_on_the_same_anchor(self):
        gradient = self._loss([0, -1, -1])
        self.assertLess(float(gradient[0, 5]), 0)
        self.assertEqual(int(gradient[1].count_nonzero()), 0)
        self.assertLess(float(gradient[2, 0]), 0)

    def test_ignore_only_image_still_mines_background_outside_the_region(self):
        gradient = self._loss([-1, -1, -1])
        self.assertEqual(int(gradient[:2].count_nonzero()), 0)
        self.assertLess(float(gradient[2, 0]), 0)

    def test_fully_ignored_image_produces_no_background_gradient(self):
        gradient = self._loss([-1, -1, -1], ignore_full_image=True)
        self.assertEqual(int(gradient.count_nonzero()), 0)

    def test_fully_ignored_batch_skips_optimizer_weight_decay(self):
        configure()
        import torch

        from src.psmart.train_ssdlite import _loss_epoch

        class ZeroLossModel(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.weight = torch.nn.Parameter(torch.tensor(1.))

            def forward(self, images, targets):
                zero = self.weight * 0
                return {"bbox_regression": zero, "classification": zero}

        model = ZeroLossModel()
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.1, weight_decay=0.1)
        with patch("src.psmart.train_ssdlite.make_batch", return_value=([], [])):
            result = _loss_epoch(model, [SimpleNamespace(image_id="ignored", ignore_full_image=True)], 1, "cpu", optimizer)
        self.assertEqual(result["optimizer_steps"], 0)
        self.assertEqual(float(model.weight.detach()), 1.)


if __name__ == "__main__":
    unittest.main()
