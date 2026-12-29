"""Validation-only evidence using the same ranking and assignments as the box evaluator."""

from collections import Counter
import csv
import json
from math import isfinite

from .bootstrap import configure, project_path
from .build_public_v0 import sha256
from .detection_metrics import (
    AP_IOUS, MAX_DETECTIONS, _match_multiclass_image, _multiclass_ranks, _multiclass_summary,
    _multiclass_truth, _predictions_by_image, _validate_class_names,
)


ERROR_NAMES = {
    "low_score": "Điểm thấp",
    "boundary": "Sai biên",
    "wrong_class": "Nhầm lớp",
    "duplicate": "Dự đoán trùng",
    "miss": "Bỏ sót",
    "unmatched": "Dự đoán không ghép được",
}
COLORS = ("#D34418", "#1666BB", "#028650")
BOUNDARY_IOU = 0.10


def _errors(row, truth, ranked, cutoff):
    """Attribute each FP and FN once. Related FP/FN can refer to the same box."""
    import numpy as np

    targets, true_ids, ignored, _, full = truth
    if full:
        return
    boxes, scores, ids = ranked
    iou, matched, located, _, omitted = _match_multiclass_image(
        boxes, ids, targets, true_ids, ignored, (0.50,),
    )
    active = (scores >= cutoff) & ~omitted
    paired = matched[0]

    def event(side, kind, p=None, t=None):
        data = {"image_id": row["image_id"], "code": row.get("code"), "side": side, "kind": kind}
        if p is not None:
            data.update(prediction_rank=int(p) + 1, prediction=boxes[p].tolist(),
                        score=float(scores[p]), predicted_id=int(ids[p]))
        if t is not None:
            data.update(label_number=int(t) + 1, target=targets[t].tolist(), true_id=int(true_ids[t]))
        if t is not None and p is not None:
            data["iou"] = float(iou[p, t])
        return data

    for p in np.flatnonzero(active & (paired < 0)):
        same = true_ids == ids[p]
        plausible = (iou[p] >= BOUNDARY_IOU) & (iou[p] < 0.5)
        for kind, candidates in (
            ("duplicate", same & (iou[p] >= 0.5)),
            ("wrong_class", ~same & (iou[p] >= 0.5)),
            ("boundary", same & plausible),
        ):
            if candidates.any():
                target = np.where(candidates, iou[p], -1).argmax()
                yield event("fp", kind, p, target)
                break
        else:
            yield event("fp", "unmatched", p)

    detected = set(paired[active])
    for t, true_id in enumerate(true_ids):
        if t in detected:
            continue
        below = np.flatnonzero((scores < cutoff) & ~omitted & (paired == t))
        wrong = np.flatnonzero(active & (located == t) & (ids != true_id))
        nearby = active & (paired < 0) & (ids == true_id) & (iou[:, t] >= BOUNDARY_IOU) & (iou[:, t] < 0.5)
        if len(below):
            yield event("fn", "low_score", below[0], t)
        elif len(wrong):
            yield event("fn", "wrong_class", wrong[0], t)
        elif nearby.any():
            yield event("fn", "boundary", np.where(nearby, iou[:, t], -1).argmax(), t)
        else:
            yield event("fn", "miss", t=t)


def _curve(ranks, class_id, cutoff):
    import numpy as np

    keep = ~ranks.ignored_at_operating_point
    if class_id is not None:
        keep &= ranks.classes == class_id
    n = int(ranks.support.sum() if class_id is None else ranks.support[class_id])
    scores = ranks.scores[keep]
    matched = ranks.class_matches[keep, -1]
    thresholds = np.unique(np.append(scores, [0.0, cutoff, 1.0]))[::-1]
    counts = np.searchsorted(-scores, -thresholds, side="right")
    tp = np.append(0, np.cumsum(matched))[counts]
    precision = np.divide(tp, counts, out=np.full(len(tp), np.nan), where=counts > 0)
    recall = tp / n if n else np.full(len(tp), np.nan)
    f1 = 2 * tp / (counts + n) if n else np.full(len(tp), np.nan)
    return thresholds, tp, counts - tp, n - tp, precision, recall, f1


def _curves(directory, ranks, cutoff, names):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter, PercentFormatter
    import numpy as np

    figure = Figure(figsize=(13, 7), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2)
    figure.suptitle(f"Validation · IoU ≥ 0,50 · Ngưỡng đã chọn {cutoff:.4f}".replace(".", ","),
                    color="#172A39", size=16, weight="bold")
    with (directory / "thresholds.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("group", "threshold", "tp", "fp", "fn", "precision", "recall", "f1"))
        for ax, class_id in zip(axes.flat, (None, 0, 1, 2), strict=True):
            label = "Micro · Ba lớp" if class_id is None else names[class_id]
            values = _curve(ranks, class_id, cutoff)
            for point in zip(*values, strict=True):
                writer.writerow([label, *(v if isfinite(v) else "" for v in point)])
            for key, color, y in zip(("Precision", "Recall", "F1"), COLORS, values[4:], strict=True):
                ax.step(values[0], y, where="post", label=key, color=color, linewidth=1.6)
            ax.axvline(cutoff, linestyle="--", linewidth=1.1, color="#43576B")
            ax.set(title=label, xlabel="Ngưỡng điểm", xlim=(0, 1), ylim=(-0.02, 1.02))
            if np.isnan(values[-1]).all():
                ax.text(0.5, 0.5, "Không có khung chuẩn", ha="center", transform=ax.transAxes)
            ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
            ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.1f}".replace(".", ",")))
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(alpha=0.2)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, ncols=3, loc="outside lower center", frameon=False)
    figure.savefig(directory / "pr_f1.png", dpi=150)


def _overlay(path, image_path, row, truth, ranked, event, cutoff):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle
    from PIL import Image, ImageOps

    if row.get("sha256") and sha256(image_path) != row["sha256"]:
        raise ValueError("Validation overlay source digest mismatch")
    with Image.open(image_path) as image:
        photo = ImageOps.exif_transpose(image).convert("RGB")
    if photo.size != (int(row["width"]), int(row["height"])):
        raise ValueError("Validation overlay dimensions do not match the oriented photo")
    targets, target_ids, ignored, _, _ = truth
    boxes, scores, ids = ranked
    _, _, _, _, excluded = _match_multiclass_image(boxes, ids, targets, target_ids, ignored, (0.5,))
    figure = Figure(figsize=(11, 6.5), layout="constrained")
    FigureCanvasAgg(figure)
    left, right = figure.subplots(1, 2)
    code = row.get("code", row["image_id"])
    label = ERROR_NAMES[event["kind"]]
    if event["kind"] == "wrong_class":
        label += f" G{event['true_id'] + 1} → G{event['predicted_id'] + 1}"
    detail = f" · IoU {event['iou']:.2f}" if "iou" in event else ""
    figure.suptitle(f"{code} · {label} ({event['side'].upper()}){detail} · Ngưỡng {cutoff:.3f}".replace(".", ","),
                    color="#172A39", size=15, weight="bold")
    for axis, title in ((left, "Nhãn chuẩn và vùng bỏ qua"), (right, "Dự đoán trong ảnh gốc")):
        axis.imshow(photo)
        axis.set_title(title, fontsize=11, color="#43576B")
        axis.set_axis_off()
        for x, y, x2, y2 in ignored:
            axis.add_patch(Rectangle((x, y), x2 - x, y2 - y, fill=False, edgecolor="#ADB9C7",
                                     hatch="///", linewidth=0.8))

    def annotate(axis, box, cls, focus, score=None):
        x, y, x2, y2 = box
        text = f"G{cls + 1}"
        if score is not None and focus:
            text += f" {score:.3f}".replace(".", ",")
        below = score is not None and score < cutoff
        color = COLORS[cls]
        axis.add_patch(Rectangle((x, y), x2 - x, y2 - y, fill=False, edgecolor=color,
                                 alpha=1 if focus else 0.75, linewidth=3 if focus else 1,
                                 linestyle="--" if below else "-", zorder=4 if focus else 2))
        axis.text(x if x < photo.width * 0.80 else x2, y, text, fontsize=8 if focus else 6,
                  color="white", va="bottom" if focus and y > .06 * photo.height else "top",
                  ha="left" if x < photo.width * 0.80 else "right",
                  bbox={"facecolor": color, "edgecolor": "none", "pad": 1.3},
                  zorder=6 if focus else 3, clip_on=True)

    for i, (box, cls) in enumerate(zip(targets, target_ids, strict=True), 1):
        annotate(left, box, cls, i == event.get("label_number"))
    for i, (box, cls, score) in enumerate(zip(boxes, ids, scores, strict=True), 1):
        focus = i == event.get("prediction_rank")
        if not excluded[i - 1] and (score >= cutoff or focus):
            annotate(right, box, cls, focus, score)
    figure.supxlabel("Nét đậm đánh dấu ca đang xét. Nét đứt chỉ dự đoán dưới ngưỡng. Gạch chéo chỉ vùng bỏ qua.",
                     fontsize=10, color="#43576B")
    figure.savefig(path, dpi=150)


def analyze(dataset, rows, predictions, threshold, output, *, class_names):
    """Create a separate immutable validation analysis in a model output directory."""
    root = configure()
    dataset = project_path(root, dataset)
    output = project_path(root, output)
    rows, predictions = list(rows), list(predictions)
    _validate_class_names(class_names)
    if len(class_names) != 3 or not rows or any(row["split"] != "val" for row in rows):
        raise ValueError("Expected three classes and a validation-only split")
    if not isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Invalid validation threshold")
    ranks = _multiclass_ranks(rows, predictions, AP_IOUS + (0.5,), 3)
    metrics = _multiclass_summary(ranks, threshold, class_names)
    truth = _multiclass_truth(rows, 3)
    by_image = _predictions_by_image(predictions, class_count=3)
    images = {row["image_id"]: row for row in rows}
    events = []
    samples = {}
    for key in sorted(images):
        for event in _errors(images[key], truth[key], by_image[key], threshold):
            events.append(event)
            samples.setdefault(event["kind"], event)
    counts = {}
    for side in ("fp", "fn"):
        observed = Counter(e["kind"] for e in events if e["side"] == side)
        if observed.total() != metrics[side]:
            raise RuntimeError("Validation error counts disagree with the common evaluator")
        counts[side] = {name: observed[name] for name in ERROR_NAMES}

    directory = project_path(output, "v3_analysis")
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "overlays").mkdir()
    _curves(directory, ranks, threshold, class_names)
    examples = {}
    for kind, event in samples.items():
        key = event["image_id"]
        row = images[key]
        relative = f"overlays/{kind}.png"
        _overlay(directory / relative, project_path(dataset, row["image_path"]), row, truth[key],
                 by_image[key], event, threshold)
        examples[kind] = {"path": relative, **event}
    report = {
        "dataset": dataset.name, "split": "val", "class_names": list(class_names),
        "threshold": threshold, "iou": 0.5, "max_detections_per_image": MAX_DETECTIONS,
        "images": len(rows), "metrics": metrics, "error_counts": counts,
        "error_names": ERROR_NAMES, "examples": examples, "events": events,
        "thresholds": "thresholds.csv", "curves": "pr_f1.png",
        "notes": [
            "Khung theo xyxy trên ảnh gốc đã định hướng. Số nhãn tính từ 1 trong tệp lớp hợp lệ.",
            "Mỗi FP và FN được tính một lần. Một lỗi biên hoặc lớp có thể tạo cả FP lẫn FN.",
            "FN ưu tiên khớp đúng dưới ngưỡng, rồi nhầm lớp, sai biên và bỏ sót.",
            "FP ưu tiên khung trùng, rồi nhầm lớp, sai biên và dự đoán không ghép được.",
            f"Sai biên dùng cùng lớp với IoU từ {BOUNDARY_IOU:.2f} đến dưới 0.50.",
            "AP lấy trung bình các lớp có nhãn chuẩn trước khi lọc theo ngưỡng vận hành.",
            "Chỉ các Void gốc được rà. FP ngoài nhãn không xác nhận chắc chắn đó là nền.",
        ],
    }
    report["sha256"] = {path.relative_to(directory).as_posix(): sha256(path)
                        for path in sorted(directory.rglob("*")) if path.is_file()}
    with (directory / "analysis.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return report
