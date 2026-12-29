"""Compare the YOLO11n augmentation runs on saved validation predictions."""

import argparse
import json
import sys

from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, read_json, sha256
from .run_detector_comparison import LIGHT_YOLO_RUN
from .train_yolo import augmentation_options


DATASET = "data/processed/public_v5"
BASELINE = "outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe"
IMAGE_SIZE = 640
NARROW_SIDE = 32


def _read_run(root, relative, purpose, provenance):
    import yaml

    run = project_path(root, relative)
    if run.parent != project_path(root, "outputs/train"):
        raise ValueError("Expected a run directory directly under outputs/train")
    config = read_json(project_path(run, "configuration.json"))
    if (config["purpose"], config["test_used"]) != (purpose, False):
        raise ValueError(f"Unexpected training configuration for {run}")
    if any(config[key] != value for key, value in provenance.items()):
        raise ValueError(f"Run used a different locked dataset: {run}")
    selection = read_json(project_path(run, "validation_results.json"))["yolo11n"]
    checkpoint = project_path(run, selection["checkpoint"])
    if checkpoint != project_path(run, "yolo11n/train/weights/best.pt"):
        raise ValueError(f"Unexpected YOLO11n checkpoint path: {checkpoint}")
    if sha256(checkpoint) != selection["checkpoint_sha256"]:
        raise ValueError(f"YOLO11n checkpoint changed after validation: {checkpoint}")
    training = selection["training"]
    if config["input_sizes"]["yolo11n"] != IMAGE_SIZE or training["image_size"] != IMAGE_SIZE:
        raise ValueError(f"Expected 640 px inputs for {run}")
    native = yaml.safe_load(project_path(run, "yolo11n/train/args.yaml").read_text(encoding="utf-8"))
    expected_aug = augmentation_options(purpose == LIGHT_YOLO_RUN)
    if purpose == LIGHT_YOLO_RUN and config["augmentation"] != expected_aug:
        raise ValueError(f"Unexpected augmentation profile in {run}")
    if any(native[key] != value for key, value in expected_aug.items()):
        raise ValueError(f"Native augmentation settings differ from the experiment in {run}")
    prediction_file = project_path(run, "yolo11n/validation_predictions.json")
    predictions = read_json(prediction_file)
    record = {
        "run": run.relative_to(root).as_posix(),
        "checkpoint_sha256": selection["checkpoint_sha256"],
        "validation_predictions_sha256": sha256(prediction_file),
        "augmentation": expected_aug,
        "epochs_completed": training["epochs_completed"],
        "best_epoch": training["best_epoch"],
    }
    return record, config, native, selection, predictions


def _target_counts(rows, predictions_by_image, truth, threshold):
    from .detection_metrics import _pairwise_iou

    narrow_count = matches_narrow = matches_total = flagged_negatives = 0
    for row in rows:
        image_id = row["image_id"]
        targets = truth[image_id]
        boxes, scores = predictions_by_image[image_id]
        confident = scores >= threshold
        if not targets:
            flagged_negatives += int(confident.any())
            continue
        resize = IMAGE_SIZE / max(int(row["width"]), int(row["height"]))
        narrow = [min(x2 - x1, y2 - y1) * resize < NARROW_SIDE for x1, y1, x2, y2 in targets]
        narrow_count += sum(narrow)
        available = set(range(len(targets)))
        for overlaps in _pairwise_iou(boxes[confident], targets):
            if not available:
                break
            # Match the common evaluator's greedy score order and last-target IoU tie break.
            target = max(available, key=lambda index: (overlaps[index], index))
            if overlaps[target] >= 0.50:
                available.remove(target)
                matches_narrow += int(narrow[target])
                matches_total += 1
    return matches_total, {
        "narrow_targets": narrow_count,
        "narrow_tp": matches_narrow,
        "narrow_recall": matches_narrow / narrow_count if narrow_count else None,
        "flagged_negative_images": flagged_negatives,
    }


def _operating_points(rows, predictions, selection, budgets=None):
    import numpy as np

    from .detection_metrics import (
        AP_IOUS, _predictions_by_image, _ranked_matches, _summarize, _truth_by_image,
    )

    truth = _truth_by_image(rows)
    by_image = _predictions_by_image(predictions)
    scores, matches, targets = _ranked_matches(rows, predictions, AP_IOUS + (0.50,))
    threshold = float(selection["threshold"])
    if not np.isfinite(threshold) or not 0 <= threshold <= 1 or selection["validation_images"] != len(rows):
        raise ValueError("Saved YOLO11n validation selection does not match the locked validation split")

    def summary(cutoff):
        metrics = _summarize(scores, matches, targets, cutoff)
        counted, detail = _target_counts(rows, by_image, truth, cutoff)
        if counted != metrics["tp"]:
            raise RuntimeError("Per-target assignment differs from the common evaluator")
        return {"threshold": cutoff, **metrics, **detail}

    f1_point = summary(threshold)
    if any(f1_point[key] != value for key, value in selection["metrics"].items()):
        raise ValueError("Saved validation metrics disagree with the predictions")
    output = {"saved_f1_operating_point": f1_point}
    if budgets is not None:
        cutoffs = np.unique(np.append(scores, 1.0))[::-1]
        detections = np.searchsorted(-scores, -cutoffs, side="right")
        true_positives = np.concatenate(([0], np.cumsum(matches[-1])))
        false_positives = detections - true_positives[detections]
        neg_scores = sorted(
            (values[0] for key, (_, values) in by_image.items() if not truth[key] and len(values)),
            reverse=True,
        )
        negative_images = np.searchsorted(-np.asarray(neg_scores), -cutoffs, side="right")
        feasible = np.flatnonzero(
            (false_positives <= budgets["fp"]) & (negative_images <= budgets["flagged_negative_images"])
        )
        output["at_baseline_false_alarm_budgets"] = None
        if len(feasible):
            # Greedy matches persist as the cutoff drops. Maximizing all matches also maximizes narrow matches.
            # Prefer the highest cutoff on equal matches to avoid adding any extra false alarms.
            most_matches = true_positives[detections[feasible]].argmax()
            output["at_baseline_false_alarm_budgets"] = summary(float(cutoffs[feasible[most_matches]]))
    return output


def compare(root, candidate=None):
    dataset = project_path(root, DATASET)
    manifest = project_path(dataset, "manifest.csv")
    lock_path = project_path(dataset, "lock.json")
    lock = read_json(lock_path)
    manifest_hash = sha256(manifest)
    if lock["status"] != "locked" or manifest_hash != lock["files_sha256"]["manifest.csv"]:
        raise ValueError("The public_v5 manifest does not match its lock")
    rows = [row for row in read_csv(manifest) if row["split"] == "val"]
    negatives = sum(row["label_status"] == "reviewed_negative" for row in rows)
    expected = lock["summary"]["splits"]["val"]
    if len(rows) != expected["images"] or negatives != expected["negative"] or any(
        (int(row["box_count"]) == 0) != (row["label_status"] == "reviewed_negative") for row in rows
    ):
        raise ValueError("The validation manifest differs from the locked counts or negative labels")
    provenance = {"dataset": DATASET, "manifest_sha256": manifest_hash, "lock_sha256": sha256(lock_path)}
    base, base_config, base_native, base_selection, base_predictions = _read_run(root, BASELINE, "train", provenance)
    base.update(_operating_points(rows, base_predictions, base_selection))
    report = {
        **provenance,
        "split": "val",
        "validation_images": len(rows),
        "negative_images": negatives,
        "narrow_short_side_below_px_at_640": NARROW_SIDE,
        "baseline": base,
    }
    if candidate is not None:
        result, config, native, selection, predictions = _read_run(root, candidate, LIGHT_YOLO_RUN, provenance)
        for key in ("epochs_requested", "batch", "seed", "patience"):
            if config[key] != base_config[key]:
                raise ValueError(f"Run differs from the baseline in {key}")
        if config["pretrained"]["yolo11n"]["sha256"] != base_config["pretrained"]["yolo11n"]["sha256"]:
            raise ValueError("Run used different YOLO11n initialization weights")
        ignored = {"data", "project", "save_dir", *result["augmentation"]}
        differences = sorted(
            key for key in native.keys() | base_native.keys()
            if key not in ignored and native.get(key) != base_native.get(key)
        )
        if differences:
            raise ValueError(f"Other native YOLO settings changed: {', '.join(differences)}")
        base_point = base["saved_f1_operating_point"]
        budgets = {key: base_point[key] for key in ("fp", "flagged_negative_images")}
        result.update(_operating_points(rows, predictions, selection, budgets))
        report.update(candidate=result, baseline_false_alarm_budgets=budgets)
    return report


def format_report(report):
    baseline = report["baseline"]
    lines = [
        f"Validation public_v5 · {report['validation_images']} ảnh",
        f"Lượt mốc `{baseline['run']}`",
    ]
    points = [("Mốc · ngưỡng F1", baseline["saved_f1_operating_point"])]
    candidate = report.get("candidate")
    if candidate is not None:
        lines.append(f"Lượt tăng cường `{candidate['run']}`")
        points.extend((
            ("Tăng cường · ngưỡng F1", candidate["saved_f1_operating_point"]),
            ("Tăng cường · mức báo nhầm của mốc", candidate["at_baseline_false_alarm_budgets"]),
        ))
    lines.extend((
        "",
        "| Lượt | Ngưỡng | mAP50–95 | F1 | Tìm đúng vùng hẹp | Khung báo nhầm | Ảnh âm bị báo nhầm |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ))
    for name, metrics in points:
        if metrics is None:
            lines.append(f"| {name} | — | — | — | — | — | — |")
            continue
        narrow = f"{metrics['narrow_tp']}/{metrics['narrow_targets']}"
        if metrics["narrow_recall"] is not None:
            narrow += f" ({metrics['narrow_recall']:.1%})"
        lines.append(
            f"| {name} | {metrics['threshold']:.4f} | {metrics['map50_95']:.2%} | {metrics['f1']:.2%} | "
            f"{narrow} | {metrics['fp']} | {metrics['flagged_negative_images']}/{report['negative_images']} |"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", help=f"path of a completed {LIGHT_YOLO_RUN} run")
    mode.add_argument("--baseline-only", action="store_true", help="report the verified baseline validation metrics")
    parser.add_argument("--json", action="store_true", help="write the full validation report as JSON to stdout")
    args = parser.parse_args()
    try:
        report = compare(configure(), args.run)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(format_report(report))


if __name__ == "__main__":
    main()
