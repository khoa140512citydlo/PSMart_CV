"""Render the locked Policenta G1–G5 comparison for the report and demo."""

import argparse
from math import ceil, isfinite
import tempfile

from .bootstrap import configure, project_path
from .build_public_v0 import read_json, sha256, write_json
from .policenta_detector_data import CLASS_NAMES, DATASET_NAME


MODEL_STYLES = (
    ("ssdlite", "SSDLite320 · baseline", "#627385"),
    ("yolo11n", "YOLO11n", "#128571"),
    ("yolo11s", "YOLO11s", "#325F9D"),
)
EXTRA_STYLE = ("yolo26n", "YOLO26n", "#B85216")
INK = "#172A39"
MUTED = "#43576B"
GRID = "#DEE5EB"


def metric_percent(value):
    if not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"Expected a metric between zero and one, got {value}")
    return 100 * value


def decimal(value):
    return f"{value:.2f}".replace(".", ",")


def heading(figure, title, subtitle):
    figure.text(0.055, 0.952, title, fontsize=21, weight="bold", va="top")
    figure.text(0.055, 0.952 - 30 / (72 * figure.get_figheight()),
                subtitle, fontsize=11, va="top", color=MUTED)


def footer(figure, lines):
    for index, text in enumerate(reversed(lines)):
        figure.text(0.055, 0.037 + index * 13 / (72 * figure.get_figheight()),
                    text, fontsize=9.3, color=MUTED)


def style_axis(axis, *, value_axis="x"):
    axis.grid(axis=value_axis, color=GRID, linewidth=0.8, zorder=1)
    axis.tick_params(axis="both", length=0, labelsize=10, colors=INK)
    axis.spines[["right", "top", "left", "bottom"]].set_visible(False)


def horizontal_metrics(plt, title, subtitle, panels, notes, x_max, styles=MODEL_STYLES):
    from matplotlib.ticker import PercentFormatter

    figure, axes = plt.subplots(3, 1, figsize=(8.0, 7.7 if len(styles) == 3 else 9.2), sharex=True)
    figure.subplots_adjust(left=0.255, right=0.948, bottom=0.146, top=0.805, hspace=0.60)
    heading(figure, title, subtitle)

    model_names = [name for _, name, _ in styles]
    colors = [color for _, _, color in styles]
    # Keep room to print the narrow-gap numerator and denominator for better-performing models.
    if len(styles) > 3:
        x_max = max(x_max, *(max((v for v in values if v is not None), default=0)
                             / (0.70 if any(labels) else 0.84) for _, values, labels in panels))
    positions = range(len(model_names))
    for axis, (metric_title, percentages, labels) in zip(axes, panels, strict=True):
        axis.set_title(metric_title, loc="left", fontsize=12.5, weight="bold", color=INK, pad=10)
        axis.set_yticks(positions, model_names, color=INK)
        axis.set_ylim(len(model_names) - 0.5, -0.5)
        axis.barh(positions, [float("nan") if v is None else v for v in percentages],
                  color=colors, height=0.54, zorder=3)
        axis.set_xlim(0, x_max)
        axis.set_xticks(range(0, min(100, int(x_max)) + 1, 10))
        axis.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        style_axis(axis)
        for position, value, note in zip(positions, percentages, labels, strict=True):
            if value is None:
                axis.text(1, position, "Thiếu mẫu", va="center", fontsize=10, color=MUTED)
                continue
            label = decimal(value) + "%" + note
            axis.annotate(label, (value, position), xytext=(6, 0), textcoords="offset points",
                          va="center", fontsize=10, weight="bold", color=INK)

    footer(figure, notes)
    return figure


def class_metrics(plt, subtitle, metrics, classes, supports, styles=MODEL_STYLES):
    from matplotlib.patches import Patch
    from matplotlib.ticker import PercentFormatter
    import numpy as np

    figure, axes = plt.subplots(1, 2, figsize=(11.4, 6.5 if len(styles) == 3 else 8.1))
    figure.subplots_adjust(left=0.22, right=0.95, top=0.77, bottom=0.19, wspace=0.42)
    heading(figure, f"Hiệu quả theo nhóm G1–G{len(classes)}", subtitle)
    figure.legend(handles=[Patch(facecolor=color, label=name) for _, name, color in styles],
                  loc="lower center", bbox_to_anchor=(0.57, 0.095), ncols=len(styles), frameon=False)
    positions = np.arange(len(classes))
    labels = [f"{name} · {support} ô" for name, support in zip(classes, supports, strict=True)]
    for side, (axis, (key, title)) in enumerate(zip(axes, (("map50_95", "AP50–95"), ("recall", "Recall theo ngưỡng")), strict=True)):
        axis.set_title(title, loc="left", fontsize=13, weight="bold", pad=12)
        axis.set_yticks(positions, labels if side == 0 else [name.split()[0] for name in classes])
        axis.set_ylim(len(classes) - 0.48, -0.48)
        maximum = 0
        step = 0.23 if len(styles) == 3 else 0.19
        for index, ((_, _, color), item) in enumerate(zip(styles, metrics, strict=True)):
            values = [metric_percent(item["per_class"][name][key]) if support else None
                      for name, support in zip(classes, supports, strict=True)]
            maximum = max([maximum, *(v for v in values if v is not None)])
            positions_for_model = positions + (index - (len(styles) - 1) / 2) * step
            axis.barh(positions_for_model, [np.nan if v is None else v for v in values],
                      color=color, height=step - 0.04, zorder=3)
            for row, value in zip(positions_for_model, values, strict=True):
                if value is None:
                    axis.text(0.4, row, "Thiếu mẫu", va="center", fontsize=8, color=MUTED)
                    continue
                axis.annotate(decimal(value) + "%", (value, row), xytext=(3, 0), textcoords="offset points",
                              va="center", fontsize=8, color=INK)
        axis.set_xlim(0, 10 * ceil((maximum + 8) / 10))
        axis.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        style_axis(axis)
    footer(figure, ("Số ô cạnh mỗi nhóm là số khung chuẩn trên test.",))
    return figure


def g1_errors(plt, subtitle, metrics, g1_class, support, styles=MODEL_STYLES):
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator
    import numpy as np

    figure, axis = plt.subplots(figsize=(8.5, 5.8))
    figure.subplots_adjust(left=0.11, right=0.96, top=0.79, bottom=0.24)
    heading(figure, "Kết quả phát hiện G1", subtitle)
    kinds = (("tp", "Phát hiện đúng"), ("fp", "Báo nhầm"), ("fn", "Bỏ sót"))
    positions = np.arange(len(kinds))
    largest = 0
    step = 0.23 if len(styles) == 3 else 0.20
    for index, ((_, _, color), item) in enumerate(zip(styles, metrics, strict=True)):
        values = [item["per_class"][g1_class][key] for key, _ in kinds]
        largest = max(largest, *values)
        bars = axis.bar(positions + (index - (len(styles) - 1) / 2) * step, values,
                        width=step - 0.03, color=color, zorder=3)
        axis.bar_label(bars, padding=4, fontsize=10, color=INK)
    axis.set_title(f"Số khung · {support} ô G1 trong nhãn chuẩn", loc="left", fontsize=12, weight="bold", pad=12)
    axis.set_xticks(positions, [name for _, name in kinds])
    axis.set_ylim(0, largest * 1.19)
    axis.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    style_axis(axis, value_axis="y")
    figure.legend(handles=[Patch(facecolor=color, label=name) for _, name, color in styles],
                  loc="lower center", bbox_to_anchor=(0.54, 0.10), ncols=len(styles), frameon=False)
    footer(figure, ("Đếm ở ngưỡng tin cậy chọn trên validation, với IoU tối thiểu 0,50.",))
    return figure


def confusion_matrices(plt, subtitle, metrics, classes, styles=MODEL_STYLES):
    from matplotlib.ticker import PercentFormatter
    import numpy as np

    figure, axes = plt.subplots(1, len(styles), figsize=(11.6 if len(styles) == 3 else 14.8, 5.35))
    figure.subplots_adjust(left=0.11, right=0.89, top=0.77, bottom=0.23, wspace=0.32)
    heading(figure, "Các nhóm dễ nhầm lẫn", subtitle)
    codes = [name.split()[0] for name in classes]
    for index, (axis, ((_, name, _), item)) in enumerate(zip(axes, zip(styles, metrics, strict=True), strict=True)):
        confusion = item["confusion_matrix"]
        counts = np.asarray(confusion["true_by_predicted"])
        if tuple(confusion["class_names"]) != classes or counts.shape != (len(classes), len(classes)):
            raise ValueError("Unexpected confusion-matrix labels or shape")
        support = counts.sum(axis=1, keepdims=True)
        fractions = np.divide(counts, support, out=np.zeros_like(counts, dtype=float), where=support > 0)
        matrix = axis.imshow(fractions, cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
        axis.set_title(name, color=INK, fontsize=11, weight="bold", pad=10)
        axis.set_xticks(range(len(codes)), codes)
        axis.set_yticks(range(len(codes)), codes)
        axis.tick_params(length=0, labelsize=9, colors=INK)
        for spine in axis.spines.values():
            spine.set_visible(False)
        for row, values in enumerate(counts):
            for column, count in enumerate(values):
                axis.text(column, row, str(count) if support[row, 0] else "–", ha="center", va="center",
                          fontsize=10, weight="bold" if row == column else "normal",
                          color="white" if fractions[row, column] >= 0.60 else INK)
        if index == 0:
            axis.set_ylabel("Nhóm thật", color=INK)
    figure.text(0.51, 0.16, "Nhóm dự đoán", ha="center", fontsize=10)
    color_axis = figure.add_axes((0.91, 0.24, 0.012, 0.52))
    figure.colorbar(matrix, cax=color_axis, ticks=(0, 0.5, 1), format=PercentFormatter(xmax=1))
    color_axis.tick_params(length=0, labelsize=8)
    footer(figure, ("Các số đếm ghép theo vị trí với IoU từ 0,50, rồi đối chiếu nhóm dự đoán.",
                    "Màu biểu thị tỷ lệ trên số khung ghép được trong từng hàng."))
    return figure


def latency_metrics(plt, test, run, styles=MODEL_STYLES):
    if (run["dataset"] != test["dataset"] or run["manifest_sha256"] != test["manifest_sha256"]
        or run["split"] != "val" or not run["image_ids"] or len(set(run["image_ids"])) != len(run["image_ids"])):
        raise ValueError("Latency needs the same locked dataset and a valid validation-image list")
    figure, axes = plt.subplots(2, 1, figsize=(8.5, 6.2 if len(styles) == 3 else 7.7), sharex=True)
    figure.subplots_adjust(left=0.27, right=0.94, top=0.77, bottom=0.21, hspace=0.72)
    subtitle = (f"{len(run['image_ids'])} ảnh validation · batch {run['batch']} · "
                f"{run['precision'].upper()} · {run['environment']['gpu']}")
    heading(figure, "Thời gian xử lý một ảnh", subtitle)
    scopes = (("model_ms", "Suy luận và hậu xử lý"), ("end_to_end_ms", "Từ tệp ảnh đến khung dự đoán"))
    positions = range(len(styles))
    largest = 0
    for axis, (kind, title) in zip(axes, scopes, strict=True):
        axis.set_title(title, loc="left", fontsize=12.5, weight="bold", pad=10)
        axis.set_yticks(positions, [name for _, name, _ in styles])
        axis.set_ylim(len(styles) - 0.45, -0.55)
        for row, (key, _, color) in zip(positions, styles, strict=True):
            model = run["models"][key]
            median, p90 = (model[kind][stat] for stat in ("median", "p90"))
            if not (isfinite(median) and isfinite(p90) and 0 <= median <= p90
                    and model["threshold"] == test["models"][key]["threshold"]):
                raise ValueError(f"Unexpected latency or operating threshold for {key}")
            largest = max(largest, p90)
            axis.plot([median, p90], [row, row], color=color, linewidth=2, zorder=3)
            axis.scatter([median, p90], [row, row], color=color, facecolors=[color, "white"], edgecolors=color, s=38, zorder=5)
            axis.annotate(decimal(median), (median, row), xytext=(-4, 6), textcoords="offset points",
                          ha="right", fontsize=9, color=INK)
            axis.annotate(decimal(p90), (p90, row), xytext=(5, -8), textcoords="offset points",
                          ha="left", fontsize=9, color=INK)
        style_axis(axis)
    axes[-1].set_xlim(0, 5 * ceil((largest + 3) / 5))
    axes[-1].set_xlabel("Mili giây trên mỗi ảnh (ms)", color=INK)
    footer(figure, ("Chấm đặc là trung vị, chấm rỗng là phân vị 90 (P90).",
                    "Thời gian được đo trong tiến trình cục bộ."))
    return figure


def render(results, directory, latency=None):
    return _render(read_json(results), directory, read_json(latency) if latency else None, MODEL_STYLES)


def _require_match(first, second, keys):
    for key in keys:
        if key not in first or key not in second or first[key] != second[key]:
            raise ValueError(f"Comparison evidence differs or is missing: {key}")


def _verified_run(root, results, latency, sizes):
    """Tie test and timing files to one completed run and its validation selection."""
    run = results.parent.parent
    if (run.parent != project_path(root, "outputs/train") or results != run / "test/results.json"
            or latency.parent.parent != run or not latency.parent.name.startswith("latency_")
            or latency.name != "results.json"):
        raise ValueError("Expected test and validation latency results from the same training run")
    config = read_json(run / "configuration.json")
    selections = read_json(run / "validation_results.json")
    test, timing = read_json(results), read_json(latency)
    if (config["purpose"] != "train" or config["test_used"] is not False or config["input_sizes"] != sizes
            or tuple(config["class_names"]) != CLASS_NAMES or config["annotation_scope"] != "original_source_void_only"
            or any(set(items) != set(sizes) for items in (selections, test["models"], timing["models"]))):
        raise ValueError(f"Unexpected comparison configuration or model set in {run}")
    _require_match(config, test, ("dataset", "manifest_sha256", "class_names"))
    _require_match(config, timing, ("dataset", "manifest_sha256"))
    if (test["manifest_sha256"] != test["test_manifest_sha256"]
            or len(test["image_ids"]) != config["splits"]["test"]["images"]
            or len(set(test["image_ids"])) != len(test["image_ids"])
            or set(test["image_ids"]).intersection(timing["image_ids"])):
        raise ValueError("Invalid test manifest or image identities")
    for name, selection in selections.items():
        tested, timed = test["models"][name], timing["models"][name]
        _require_match(selection, tested, ("checkpoint_sha256", "threshold"))
        _require_match(selection, timed, ("threshold",))
        # Historical timing files predate explicit per-model checkpoint hashes.
        if name == EXTRA_STYLE[0] or "checkpoint_sha256" in timed:
            _require_match(selection, timed, ("checkpoint_sha256",))
        checkpoint = project_path(run / name, run / selection["checkpoint"])
        if (selection != read_json(run / name / "selection.json") or not 0 <= selection["threshold"] <= 1
                or sha256(checkpoint) != selection["checkpoint_sha256"]):
            raise ValueError(f"Invalid validation selection or checkpoint for {name}")
    return config, test, timing


def combined_evidence(root, results, latency, extra_results, extra_latency):
    config, test, timing = _verified_run(root, results, latency, {"ssdlite": 320, "yolo11n": 640, "yolo11s": 640})
    extra, extra_test, extra_timing = _verified_run(root, extra_results, extra_latency, {"yolo26n": 640})
    _require_match(config, extra, ("lock_sha256", "ignore_regions_sha256", "splits", "seed", "batch",
                                   "epochs_requested", "patience"))
    _require_match(test, extra_test, ("dataset", "manifest_sha256", "test_set", "test_manifest_sha256",
                                      "class_names", "image_ids"))
    _require_match(timing, extra_timing, ("split", "sampling_seed", "image_ids", "batch", "precision", "warmup",
                                          "model_ms_scope", "end_to_end_ms_scope"))
    _require_match(timing["environment"], extra_timing["environment"],
                   ("gpu", "driver", "cuda_build", "cudnn_version", "torch", "torchvision", "ultralytics"))
    test["models"].update(extra_test["models"])
    timing["models"].update(extra_timing["models"])
    return test, timing


def render_expanded(root, results, latency, extra_results, extra_latency):
    destination = project_path(root, "deliverables/yolo26n")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite comparison evidence: {destination}")
    test, timing = combined_evidence(root, results, latency, extra_results, extra_latency)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".comparison_") as staging:
        directory = project_path(root, staging) / "yolo26n"
        _render(test, directory, timing, (*MODEL_STYLES, EXTRA_STYLE))
        write_json(directory / "metadata.json", {
            "run": extra_results.parent.parent.relative_to(root).as_posix(),
            "baseline_run": results.parent.parent.relative_to(root).as_posix(),
            "sources": {path.relative_to(root).as_posix(): sha256(path)
                        for path in (results, latency, extra_results, extra_latency)},
            "files": {path.name: sha256(path) for path in sorted(directory.iterdir())},
        })
        directory.rename(destination)
    return destination / "baseline_comparison"


def _render(data, directory, latency, styles):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    if data["dataset"] != f"data/processed/{DATASET_NAME}" or data["test_set"] != DATASET_NAME:
        raise ValueError("Expected the locked Policenta G1–G5 test result")
    metrics = [data["models"][model]["metrics"] for model, _, _ in styles]
    classes = tuple(data["class_names"])
    supports = tuple(metrics[0]["per_class"][name]["support"] for name in classes)
    if (len(classes) != 5 or not classes[0].startswith("G1 ")
        or any(tuple(item["per_class"][name]["support"] for name in classes) != supports for item in metrics)):
        raise ValueError("Ground-truth class supports disagree")
    image_count = len(data["image_ids"])
    (ignored,) = set(item["fully_ignored_images"] for item in metrics)
    (narrow_support,) = set(item["g1_narrow"]["support"] for item in metrics)
    if not (0 < image_count and 0 <= ignored < image_count and narrow_support > 0):
        raise ValueError("Invalid scored-image count or G1 ground truth")

    def panel(key, title):
        return title, [metric_percent(item[key]) for item in metrics], [""] * len(metrics)

    subtitle = f"Policenta v15 · G1–G5 · {image_count} ảnh test, {ignored} ảnh bỏ qua khi chấm"
    overview = (
        panel("map50_95", "mAP50–95 trên năm lớp"),
        panel("f1", "F1 trên năm lớp"),
        ("Recall G1 hẹp", [metric_percent(item["g1_narrow"]["recall"]) for item in metrics],
         [f"  ({item['g1_narrow']['tp']}/{narrow_support})" for item in metrics]),
    )
    quality = (panel("map50", "mAP50 trên năm lớp"), panel("precision", "Precision tổng hợp"),
               panel("recall", "Recall tổng hợp"))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK, "pdf.fonttype": 42})
    figures = {
        "baseline_comparison": horizontal_metrics(plt, "So sánh mô hình với SSDLite320", subtitle, overview,
                                                   ("F1 và Recall dùng ngưỡng đã chọn trên validation.",
                                                    "G1 hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài của ảnh về 640 px."), 64, styles),
        "baseline_quality": horizontal_metrics(plt, "Chất lượng phát hiện tổng thể", subtitle, quality,
                                                ("Precision và Recall dùng ngưỡng đã chọn trên validation.",), 60, styles),
        "baseline_classes": class_metrics(plt, subtitle, metrics, classes, supports, styles),
        "baseline_g1_errors": g1_errors(plt, subtitle, metrics, classes[0], supports[0], styles),
        "baseline_confusion": confusion_matrices(plt, subtitle, metrics, classes, styles),
    }
    if latency is not None:
        figures["baseline_latency"] = latency_metrics(plt, data, latency, styles)

    directory.mkdir(parents=True, exist_ok=True)
    with PdfPages(directory / "baseline_report.pdf") as report:
        for name, figure in figures.items():
            figure.savefig(directory / f"{name}.png", dpi=220, facecolor="white")
            if name == "baseline_comparison":
                figure.savefig(directory / f"{name}.pdf", facecolor="white")
            report.savefig(figure, facecolor="white")
            plt.close(figure)
    return directory / "baseline_comparison"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True, help="Saved test/results.json path inside the workspace")
    parser.add_argument("--latency", help="Saved validation latency results.json path inside the workspace")
    parser.add_argument("--extra-results", help="Completed YOLO26n test/results.json for a four-model report")
    parser.add_argument("--extra-latency", help="YOLO26n validation latency results from the same run")
    parser.add_argument("--output-dir", default="deliverables")
    args = parser.parse_args()
    root = configure()
    results, directory = project_path(root, args.results), project_path(root, args.output_dir)
    latency = project_path(root, args.latency) if args.latency else None
    if args.extra_results or args.extra_latency:
        if not (args.extra_results and args.extra_latency and latency):
            parser.error("Four-model charts require --latency, --extra-results and --extra-latency")
        if directory not in (root / "deliverables", root / "deliverables/yolo26n"):
            parser.error("Four-model charts are written only to deliverables/yolo26n")
        output = render_expanded(root, results, latency, project_path(root, args.extra_results),
                                 project_path(root, args.extra_latency))
    else:
        if directory == root / "deliverables/yolo26n":
            parser.error("deliverables/yolo26n is reserved for four-model evidence")
        output = render(results, directory, latency)
    print(f"Saved comparison charts and {output.parent / 'baseline_report.pdf'}")


if __name__ == "__main__":
    main()
