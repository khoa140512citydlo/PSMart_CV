"""Rendering must preserve missing measurements and any previous evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.psmart.bootstrap import configure
from src.psmart.v31 import charts


class ChartTests(unittest.TestCase):
    def test_null_is_distinct_from_zero(self):
        self.assertEqual(charts._pct(None), "—")
        self.assertEqual(charts._pct(0), "0,00%")
        self.assertEqual(charts._delta(.2, None), "—")
        self.assertEqual(charts._frac({"tp": 0, "support": 0}), "—")
        self.assertEqual(charts._frac({"tp": 0, "support": 1}), "0/1")
        with self.assertRaises(ValueError):
            charts._pct(float("nan"))

    def test_deltas_use_unrounded_points(self):
        self.assertEqual(charts._delta(.164114, .167328), "−0,32")
        self.assertEqual(charts._delta(.164051, .164049), "+0,0002")

    def test_existing_pdf_or_png_blocks_publication(self):
        root = configure()
        for name in ("baseline_report.pdf", "baseline_ablation.png"):
            with TemporaryDirectory(dir=root/".cache/tmp") as temp:
                dest = Path(temp)
                previous = dest/name
                previous.write_bytes(b"previous")
                with self.assertRaises(FileExistsError):
                    charts.render(root, dest, {})
                self.assertEqual(previous.read_bytes(), b"previous")
                self.assertEqual(list(dest.iterdir()), [previous])
