"""Public V3 gallery metadata derived solely from locked validation targets."""

from .detection_metrics import NARROW_SHORT_SIDE, _multiclass_truth
from .policenta_detector_data import CLASS_NAMES_V3, DATASET_V3, comparison_rows
from .web_evidence import _locked_files


def sample_index(dataset, gallery):
    """Retain the paginated gallery's order, exposing no paths or non-validation entries."""
    if dataset.name != DATASET_V3 or not gallery:
        raise ValueError("No verified V3 validation gallery")
    lock = _locked_files(dataset, ("manifest.csv", "data_spec.yaml", "ignore_regions.json", "nhan_theo_void.csv"))
    rows = comparison_rows(dataset, "val")
    by_code = {row["code"]: row for row in rows}
    if (by_code.keys() != gallery.keys() or len(rows) != len(gallery)
            or len(rows) != lock["splits"]["val"]["images"]):
        raise ValueError("Validation gallery differs from the locked split")

    truth = _multiclass_truth(rows, len(CLASS_NAMES_V3))
    samples = []
    for code, (name, path, digest) in gallery.items():
        row = by_code[code]
        if (path.as_posix(), digest) != (row["image_path"], row["sha256"]):
            raise ValueError("Validation gallery image changed")
        boxes, classes, _, scale, full = truth[row["image_id"]]
        counts = {label.split()[0]: int((classes == i).sum()) for i, label in enumerate(CLASS_NAMES_V3)}
        # Match the evaluator's strict 32 px cutoff and tolerance after resizing the long side.
        short = (boxes[:, 2:] - boxes[:, :2]).min(axis=1) * scale
        narrow = int(((classes == 0) & (short < NARROW_SHORT_SIDE - 1e-10)).sum())
        # Full-image exclusions have a synthetic training mask. Count source regions only.
        samples.append({
            "id": code, "name": name, "url": f"/demo-samples/{code}.jpg", "counts": counts,
            "narrow_g1": narrow, "ignored": int(row["ignored_voids"]), "ignore_full_image": full,
        })
    return {"dataset": DATASET_V3, "samples": samples}
