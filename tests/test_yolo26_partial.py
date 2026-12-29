"""Small CPU checks for partial supervision with the native YOLO26 dual detection head."""

from types import SimpleNamespace
from unittest import TestCase

from src.psmart.bootstrap import configure
from src.psmart.train_yolo import _load_ultralytics


class PartialYOLOLossTest(TestCase):
    @classmethod
    def setUpClass(cls):
        _load_ultralytics(configure())

    def _example(self, *, end2end=True):
        import torch

        reg_max = 1 if end2end else 16
        head = SimpleNamespace(nc=5, stride=torch.tensor([8.]), reg_max=reg_max)
        model = SimpleNamespace(end2end=end2end, model=[head], parameters=lambda: iter([torch.zeros(1)]),
                                args=SimpleNamespace(box=7.5, cls=0.5, dfl=1.5, epochs=30))

        def predictions():
            return {
                "feats": [torch.zeros(2, 1, 4, 4)],
                "scores": torch.zeros(2, 5, 16, requires_grad=True),
                "boxes": torch.full((2, 4 * reg_max, 16), 0.5, requires_grad=True),
            }

        # The first anchor is a perfect G5 match. The next is uncertain and the third is background.
        batch = {
            "img": torch.zeros(2, 3, 32, 32),
            "batch_idx": torch.tensor([0]),
            "cls": torch.tensor([[4.]]),
            "bboxes": torch.tensor([[0.125, 0.125, 0.25, 0.25]]),
            "ignore_boxes": torch.tensor([[[0., 0., 0.5, 0.25]], [[0., 0., 0., 0.]]]),
            "ignore_full_image": torch.tensor([False, True]),
        }
        preds = {"one2many": predictions(), "one2one": predictions()} if end2end else predictions()
        return model, preds, batch

    def test_both_branches_keep_positive_and_ignore_uncertain_background(self):
        from src.psmart.train_yolo_partial import PartialDetectionModel

        model, preds, batch = self._example()
        criterion = PartialDetectionModel.init_criterion(model)
        loss, _ = criterion(preds, batch)
        loss.sum().backward()
        for name, branch in preds.items():
            with self.subTest(branch=name):
                grad = branch["scores"].grad
                self.assertLess(float(grad[0, 4, 0]), 0)
                self.assertEqual(int(grad[0, :, 1].count_nonzero()), 0)
                self.assertGreater(float(grad[0, 4, 2]), 0)
                self.assertEqual(int(grad[1].count_nonzero()), 0)

    def test_no_ignored_regions_matches_native_loss_and_schedule(self):
        import torch
        from ultralytics.nn.tasks import DetectionModel

        from src.psmart.train_yolo_partial import PartialDetectionModel

        for end2end in (False, True):
            with self.subTest(end2end=end2end):
                model, preds, batch = self._example(end2end=end2end)
                batch["ignore_boxes"] = torch.empty(2, 0, 4)
                batch["ignore_full_image"].zero_()
                native = DetectionModel.init_criterion(model)
                partial = PartialDetectionModel.init_criterion(model)
                if end2end:
                    native.update()
                    partial.update()
                    self.assertEqual((partial.o2m, partial.o2o), (native.o2m, native.o2o))
                torch.testing.assert_close(partial((None, preds), batch), native((None, preds), batch))

    def test_yolo26_validator_filters_without_suppressing_overlapping_boxes(self):
        import torch

        from src.psmart.train_yolo_partial import PartialDetectionValidator

        validator = SimpleNamespace(end2end=True, args=SimpleNamespace(conf=0.25, iou=0.7, max_det=2))
        ranked = torch.tensor([[[1., 1., 10., 10., 0.95, 4.], [1., 1., 10., 10., 0.90, 4.],
                                [2., 2., 12., 12., 0.15, 0.]]])
        prediction, = PartialDetectionValidator.postprocess(validator, (ranked, {}))
        torch.testing.assert_close(prediction["conf"], ranked[0, :2, 4])
        torch.testing.assert_close(prediction["cls"], ranked[0, :2, 5])
