"""Read-only, validated development evidence for the Policenta V3 web report."""

from bisect import bisect_left
import csv
from functools import lru_cache
import re

from .bootstrap import project_path
from .build_public_v0 import read_csv, read_json, sha256
from .plot_v3 import POLICIES, _Evidence, _priority
from .policenta_detector_data import CLASS_NAMES_V3 as NAMES, DATASET_V3
from .web_evidence import _count, _metrics, _rate


ERROR_GROUPS = {
    "fn": ("low_score", "boundary", "wrong_class", "miss"),
    "fp": ("boundary", "wrong_class", "duplicate", "unmatched"),
}


def _export(registry, name):
    path = project_path(registry.report_dir, name)
    if path != registry.report_dir / name or sha256(path) != registry.report_files[name]:
        raise ValueError("Changed development evidence")
    return path


@lru_cache(maxsize=8)
def _curve(path, digest, support, cutoff):
    """Cache only by verified content. Keep exact measured points and the selected threshold."""
    scores, points = [], []
    previous_tp = previous_fp = 0
    first_prediction = selected = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["group"] != "Micro · Ba lớp":
                break
            score = _rate(float(row["threshold"]))
            tp, fp, fn = (_count(int(row[k])) for k in ("tp", "fp", "fn"))
            if ((scores and -score <= scores[-1]) or tp < previous_tp or fp < previous_fp
                    or tp + fn != support or not support):
                raise ValueError("Inconsistent validation counts or threshold order")
            previous_tp, previous_fp = tp, fp
            precision = _rate(float(row["precision"])) if row["precision"] else None
            recall, f1 = _rate(float(row["recall"])), _rate(float(row["f1"]))
            if (precision != (tp / (tp + fp) if tp + fp else None)
                    or recall != tp / support or f1 != 2 * tp / (support + tp + fp)):
                raise ValueError("Validation curve disagrees with counts")
            if precision is not None and first_prediction is None:
                first_prediction = len(points)
            if score == cutoff:
                selected = len(points)
            points.append(dict(threshold=score, precision=precision, recall=recall, f1=f1))
            scores.append(-score)
    if (not points or scores[0] != -1 or scores[-1] != 0 or selected is None
            or selected != max(range(len(points)), key=lambda i: points[i]["f1"])):
        raise ValueError("Missing curve endpoints or wrong validation optimum")
    # Mix rank and threshold spacing to retain detail even for tightly clustered scores.
    indices = {i * (len(points) - 1) // 100 for i in range(101)}
    indices.update(bisect_left(scores, -i / 100) for i in range(1, 100))
    indices.add(selected)
    if first_prediction is not None:
        indices.add(first_prediction)
    return [points[i] for i in sorted(indices)], points[selected]


def _validation(registry, trace, raw, run, name, selected, codes):
    folder = run / name / "v3_analysis"
    analysis = trace.read(folder / "analysis.json")
    prefix = f"validation/{name}/"
    val = selected["metrics"]
    if (trace.digest(folder / "analysis.json") != sha256(_export(registry, prefix + "analysis.json"))
            or analysis["dataset"] != DATASET_V3 or tuple(analysis["class_names"]) != NAMES
            or analysis["split"] != "val" or analysis["images"] != selected["validation_images"]
            or analysis["threshold"] != selected["threshold"] or analysis["metrics"] != val or analysis["iou"] != .5
            or any(analysis[k] != raw["errors"][name][k] for k in ("error_counts", "examples"))):
        raise ValueError("Inconsistent error analysis")
    errors = {}
    for side, kinds in ERROR_GROUPS.items():
        errors[side] = {kind: _count(analysis["error_counts"][side][kind]) for kind in kinds}
        if sum(errors[side].values()) != val[side]:
            raise ValueError("Validation error counts do not add up")
    examples = {}
    for kind, example in analysis["examples"].items():
        code, side = example["code"], example["side"]
        row = codes[code]
        if (kind != example["kind"] or not errors[side][kind] or not re.fullmatch(r"P[0-9]{3}", code)
                or row["image_id"] != example["image_id"]):
            raise ValueError("Invalid validation example")
        width, height = int(row["width"]), int(row["height"])
        left, top, right, bottom = example["target" if side == "fn" else "prediction"]
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError("Invalid validation example bounds")
        examples[kind] = dict(code=code, side=side, box=[left / width, top / height, right / width, bottom / height])
    path = _export(registry, prefix + "thresholds.csv")
    digest = registry.report_files[prefix + "thresholds.csv"]
    if digest != analysis["sha256"]["thresholds.csv"] or digest != trace.digest(folder / "thresholds.csv"):
        raise ValueError("Inconsistent validation curve provenance")
    try:
        curve, optimum = _curve(path, digest, val["support"], selected["threshold"])
    except csv.Error as exc:
        raise ValueError("Invalid validation curve") from exc
    if any(val[k] != optimum[k] for k in ("precision", "recall", "f1")):
        raise ValueError("Curve and validation selection disagree")
    return dict(errors=errors, examples=examples, curve=curve)


def _ablation(registry, trace, raw, report):
    rows, metrics = [], {}
    if set(report["ablation"]) != set(POLICIES) or set(raw["ablation"]) != set(POLICIES):
        raise ValueError("Expected all four trials")
    for policy in POLICIES:
        run = project_path(registry.root, report["ablation"][policy])
        config, chosen, learning = trace.selection(run, "yolo11n", trial=policy)
        item = raw["ablation"][policy]
        if (config != item["config"] or chosen != item["selection"] or learning != item["learning"]
                or (rows and len(learning) != rows[0]["epochs_completed"])):
            raise ValueError("Inconsistent ablation evidence")
        scores = metrics[policy] = chosen["metrics"]
        rows.append(dict(policy=policy, epochs_completed=len(learning), map50_95=scores["map50_95"],
                         f1=scores["f1"], g1_recall=scores["per_class"][NAMES[0]]["recall"],
                         narrow_recall=scores["g1_narrow"]["recall"], g2_recall=scores["per_class"][NAMES[1]]["recall"],
                         g1_fp=scores["g1_false_alerts"]))
    if max(POLICIES, key=lambda key: _priority(metrics[key])) != raw["policy"]:
        raise ValueError("Ablation policy disagrees with validation")
    return rows


def development_summary(registry, specs):
    """Called after the web registry has verified the comparison and its metadata."""
    report = read_json(project_path(registry.report_dir, "metadata.json"))
    raw = read_json(_export(registry, "raw_data.json"))
    if (registry.dataset_name != DATASET_V3 or raw["policy"] != report["policy"]
            or raw["default_model"] != registry.default_model or set(registry.report_models) != set(specs)):
        raise ValueError("Mismatched development report")
    trace = _Evidence(registry.root)
    train, val = (trace.lock["splits"][s] for s in ("train", "val"))
    codes = {r["code"]: r for r in read_csv(trace.dataset / "manifest.csv")
             if r["split"] == "val" and r["ignore_full_image"] == "0"}
    if (len(codes) != val["images"] - val["fully_ignored"]
            or not {r["image_id"] for r in codes.values()}.issubset(trace.ids["val"])):
        raise ValueError("Invalid validation codes")
    models = []
    for name in registry.report_models:
        run = registry.runs[name]
        config, selected, learning = trace.selection(run, name)
        measured = trace.read(run / name / "train_evaluation.json")
        trace.digest(run / name / "train_predictions.json")
        if (config != raw["configs"][name] or config["policy"] != raw["policy"]
                or selected != raw["validation"][name] or learning != raw["learning"][name]
                or measured != raw["train"][name] or measured["augmentation"] is not False
                or measured["images"] != train["images"] or measured["input_size"] != specs[name][1]
                or measured["threshold"] != selected["threshold"]
                or measured["checkpoint_sha256"] != selected["checkpoint_sha256"]):
            raise ValueError("Inconsistent training and validation evidence")
        _metrics(measured["metrics"], train, NAMES, train["fully_ignored"])
        models.append(dict(
            id=name, name=specs[name][0], threshold=_rate(selected["threshold"]),
            best_epoch=_count(selected["training"]["best_epoch"]), epochs_completed=len(learning),
            learning=[_rate(v) for v in learning],
            train={k: measured["metrics"][k] for k in ("map50_95", "f1")},
            validation={k: selected["metrics"][k] for k in ("map50_95", "f1", "precision", "recall")},
            **_validation(registry, trace, raw, run, name, selected, codes),
        ))
    ablation = _ablation(registry, trace, raw, report)
    if any(registry.report_sources[k] != v for k, v in trace.sources.items()):
        raise ValueError("Training or validation sources changed after publication")
    return dict(dataset=DATASET_V3, split="val", seed=42, policy=raw["policy"], default_model=registry.default_model,
                validation_images=val["images"], validation_scored=len(codes),
                train_images=train["images"], train_scored=train["images"] - train["fully_ignored"],
                models=models, ablation=ablation)
