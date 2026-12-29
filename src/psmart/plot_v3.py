"""Verify independent V3 runs and publish a reproducible four-model comparison."""

import csv
import json
from math import isfinite
from pathlib import Path
import random
import shutil
from statistics import median, quantiles
from tempfile import TemporaryDirectory

from .bootstrap import configure, project_path
from .build_public_v0 import read_json, sha256, write_json
from .plot_baseline_comparison import (
    EXTRA_STYLE, INK, MODEL_STYLES, _require_match, class_metrics, confusion_matrices,
    footer, g1_errors, heading, horizontal_metrics, latency_metrics, metric_percent, style_axis,
)
from .policenta_detector_data import CLASS_NAMES_V3 as NAMES, DATASET_V3 as VERSION
from .web_evidence import _metrics


STYLES = (*MODEL_STYLES, EXTRA_STYLE)
MODELS = {key: label.split(" ·")[0] for key, label, _ in STYLES}
POLICIES = {"A": "Thông thường", "B": "Cân bằng", "C": "Biến đổi nhẹ", "D": "Kết hợp"}
HARDWARE = ("gpu", "driver", "cuda_build", "cudnn_version", "torch", "torchvision", "ultralytics")
RATES = ("map50", "map50_95", "precision", "recall", "f1")
SOURCE = f"data/processed/{VERSION}"


def _check(condition, description):
    if not condition:
        raise ValueError(description)


def _priority(metrics):
    narrow = metrics["g1_narrow"]["recall"]
    return metrics["map50_95"], -1 if narrow is None else narrow, -metrics["g1_false_alerts"]


def _delta(metrics, baseline):
    def values(item):
        return {**{k: item[k] for k in RATES}, "g1_recall": item["per_class"][NAMES[0]]["recall"],
                "g2_recall": item["per_class"][NAMES[1]]["recall"],
                "narrow_recall": item["g1_narrow"]["recall"]}

    a, b = values(metrics), values(baseline)
    return {"percentage_points": {k: 100 * (a[k] - b[k]) if None not in (a[k], b[k]) else None for k in a},
            "g1_fp_difference": metrics["g1_false_alerts"] - baseline["g1_false_alerts"]}


class _Evidence:
    """Keep a digest for every input, including the original checkpoint binaries."""

    def __init__(self, root):
        self.root = root
        self.sources = {}
        self.dataset = project_path(root, SOURCE)
        self.lock = self.read(self.dataset / "lock.json")
        _check(self.lock["dataset_version"] == VERSION and tuple(self.lock["class_names"]) == NAMES,
               "Expected the locked three-class Policenta dataset")
        for name in ("manifest.csv", "ignore_regions.json", "splits.json"):
            _check(self.digest(self.dataset / name) == self.lock["metadata_sha256"][name], f"Changed {name}")
        self.ids = self.read(self.dataset / "splits.json")
        for split, count in (("val", 197), ("test", 112)):
            _check(len(set(self.ids[split])) == len(self.ids[split]) == count == self.lock["splits"][split]["images"],
                   f"Unexpected {split} image list")
        _check(not set(self.ids["val"]).intersection(self.ids["test"]), "Validation and test overlap")

    def digest(self, path):
        path = project_path(self.root, path)
        key = path.relative_to(self.root).as_posix()
        if key not in self.sources:
            self.sources[key] = sha256(path)
        return self.sources[key]

    def read(self, path):
        self.digest(path)
        return read_json(path)

    def selection(self, run, name, *, trial=None):
        _check(run.parent == self.root / "outputs/train" and project_path(self.root, run) == run,
               "Each model must reference an independent run in outputs/train")
        config = self.read(run / "configuration.json")
        expected = {
            "dataset": SOURCE, "manifest_sha256": self.digest(self.dataset / "manifest.csv"),
            "lock_sha256": self.digest(self.dataset / "lock.json"), "class_names": list(NAMES),
            "ignore_regions_sha256": self.digest(self.dataset / "ignore_regions.json"),
            "input_sizes": {name: 320 if name == "ssdlite" else 640}, "seed": 42,
            "purpose": "trial" if trial else "train", "precision": "fp32",
            "annotation_scope": "original_source_void_only", "splits": self.lock["splits"],
        }
        _require_match(expected, config, expected)
        _check(config["test_used"] is False and config["policy"] in POLICIES and
               (not trial or (config["policy"] == trial and config["patience"] == 0)),
               "Unexpected trial, seed or policy")
        _check(config["development_ids"]["val"] == self.ids["val"] and
               config["source_hashes"]["detection_metrics"] == self.digest(self.root / "src/psmart/detection_metrics.py"),
               "Changed validation set or evaluator")
        validation = self.read(run / "validation_results.json")
        _check(set(validation) == {name}, "Mismatched validation model")
        selected = validation[name]
        _check(selected == self.read(run / name / "selection.json") and 0 <= selected["threshold"] <= 1
               and selected["validation_images"] == len(self.ids["val"])
               and selected["threshold_selection"] == "Maximum micro F1 on validation at IoU 0.50",
               f"Invalid validation selection for {name}")
        checkpoint = project_path(run / name, run / selected["checkpoint"])
        _check(self.digest(checkpoint) == selected["checkpoint_sha256"], f"Changed checkpoint for {name}")
        _check(selected["validation_predictions_sha256"] == self.digest(run / name / "validation_predictions.json"),
               "Validation predictions changed after selection")
        val = self.lock["splits"]["val"]
        _metrics(selected["metrics"], val, NAMES, val["fully_ignored"])
        train = selected["training"]
        steps = train.get("optimizer_steps", train.get("optimizer_updates", 0))
        _check(0 < train["best_epoch"] <= train["epochs_completed"] <= config["epochs_requested"]
               and steps > 0 and train["policy"] == config["policy"] and train["seed"] == config["seed"]
               and (not trial or train["epochs_completed"] == config["epochs_requested"]),
               "Invalid training or stopping evidence")
        if name == "ssdlite":
            history = project_path(run / name, self.root / train["history"])
            self.digest(history)
            epochs = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines()]
            learning = [item["validation_map50_95"] for item in epochs]
        else:
            epochs = train["history"]
            learning = [item["metrics/mAP50-95(B)"] for item in epochs]
        _check(len(learning) == train["epochs_completed"] and all(isfinite(v) and 0 <= v <= 1 for v in learning),
               "Unexpected learning history")
        return config, selected, learning

    def main(self, run, name, config, selected):
        test = self.read(run / "test/results.json")
        identity = ("dataset", "manifest_sha256", "class_names", "lock_sha256")
        _require_match(config, test, identity)
        _check(test["test_set"] == VERSION and test["test_manifest_sha256"] == config["manifest_sha256"]
               and test["image_ids"] == self.ids["test"] and set(test["models"]) == {name}, "Invalid test identity")
        tested = test["models"][name]
        split = self.lock["splits"]["test"]
        _metrics(tested["metrics"], split, NAMES, split["fully_ignored"])
        self.digest(run / "test" / f"{name}_predictions.json")
        timing_paths = list(run.glob("latency_*/results.json"))
        _check(len(timing_paths) == 1, "Expected one complete latency report for each model")
        timing = self.read(timing_paths[0])
        _require_match(config, timing, identity)
        _require_match(config["environment"], timing["environment"], HARDWARE)
        expected_ids = random.Random(42).sample(self.ids["val"], 40)
        _check(timing["image_ids"] == expected_ids and timing["split"] == "val" and timing["batch"] == 1
               and timing["precision"] == "fp32" and timing["sampling_seed"] == 42 and set(timing["models"]) == {name},
               "Invalid latency protocol")
        _check(timing["warmup"] == "First five images repeated twice per model", "Unknown latency warmup")
        timed = timing["models"][name]
        original = self.read(timing_paths[0].parent / f"{name}.json")
        _check([row["image_id"] for row in original] == expected_ids, "Latency order differs from sampling plan")
        for metric in ("model_ms", "end_to_end_ms"):
            samples = [r[metric] for r in original]
            _check(all(isfinite(v) and v >= 0 for v in samples)
                   and timed[metric]["median"] == median(samples)
                   and timed[metric]["p90"] == quantiles(samples, n=10, method="inclusive")[8],
                   "Latency summary differs from raw measurements")
        train = self.read(run / name / "train_evaluation.json")
        training_split = self.lock["splits"]["train"]
        _check(train["images"] == training_split["images"] and train["augmentation"] is False
               and train["input_size"] == config["input_sizes"][name] and train["parameters"] > 0
               and train["profile_method"] and (train["flops"] is None or train["flops"] > 0),
               "Missing training-set evaluation or profile")
        _metrics(train["metrics"], training_split, NAMES, training_split["fully_ignored"])
        self.digest(run / name / "train_predictions.json")
        for evidence in (tested, timed, train):
            _require_match(selected, evidence, ("threshold", "checkpoint_sha256"))
        directory = run / name / "v3_analysis"
        analysis = self.read(directory / "analysis.json")
        _require_match(selected, analysis, ("threshold", "metrics"))
        _check(analysis["split"] == "val" and tuple(analysis["class_names"]) == NAMES and
               analysis["dataset"] == VERSION, "Different validation analysis")
        for key, digest in analysis["sha256"].items():
            _check(self.digest(project_path(directory, key)) == digest, "Changed validation evidence")
        return test, timing, train, analysis


def _collect(root, runs, default_model, ablation):
    _check(set(runs) == set(MODELS) and default_model in runs and set(ablation) == set(POLICIES)
           and len(set((*runs.values(), *ablation.values()))) == 8, "Expected four models and four independent trials")
    trace = _Evidence(root)
    trials, configs, histories, validations, trains, errors = {}, {}, {}, {}, {}, {}
    common = ("batch", "epochs_requested", "patience", "samples_per_epoch", "development_ids", "source_hashes")
    for policy in POLICIES:
        config, selected, learning = trace.selection(ablation[policy], "yolo11n", trial=policy)
        if trials:
            _require_match(trials["A"]["config"], config, (*common, "pretrained"))
        trials[policy] = {"config": config, "selection": selected, "learning": learning}
    best = max(POLICIES, key=lambda p: _priority(trials[p]["selection"]["metrics"]))
    for policy, item in trials.items():
        item["versus"] = {b: _delta(item["selection"]["metrics"], trials[b]["selection"]["metrics"])
                          for b in (("A", "B", "C") if policy == "D" else ("A",))}

    for name in MODELS:
        config, selected, learning = trace.selection(runs[name], name)
        _check(config["policy"] == best, "Main training policy is not the validation winner")
        testing, timing, train, analysis = trace.main(runs[name], name, config, selected)
        if configs:
            _require_match(configs["ssdlite"], config, common)
            _require_match(latency, timing, ("warmup", "model_ms_scope", "end_to_end_ms_scope"))
            _require_match(latency["environment"], timing["environment"], HARDWARE)
            test["models"].update(testing["models"])
            latency["models"].update(timing["models"])
        else:
            test, latency = testing, timing
        configs[name], validations[name], histories[name], trains[name] = config, selected, learning, train
        errors[name] = {k: analysis[k] for k in ("error_counts", "examples", "notes", "error_names")}
    winner = max(MODELS, key=lambda k: _priority(validations[k]["metrics"]))
    _check(default_model == winner, "Default model must be selected on validation")
    baseline = test["models"]["ssdlite"]["metrics"]
    deltas = {m: _delta(row["metrics"], baseline) for m, row in test["models"].items()}
    return {"test": test, "latency": latency, "configs": configs, "validation": validations,
            "train": trains, "errors": errors, "learning": histories, "ablation": trials,
            "policy": best, "default_model": default_model, "versus_ssdlite": deltas}, trace.sources


def _pct(value):
    return "—" if value is None else f"{100 * value:.2f}%".replace(".", ",")


def _diff(value):
    return "—" if value is None else f"{value:+.2f}".replace(".", ",")


def _table(plt, title, subtitle, headers, rows, notes, *, widths=None):
    """A consistent wide table for the printable appendix."""
    height = max(5, 3.45 + len(rows) * .42)
    figure = plt.figure(figsize=(13.0, height))
    heading(figure, title, subtitle)
    axis = figure.add_axes((.055, 1.16 / height, .89, 1 - 2.69 / height))
    axis.set_axis_off()
    table = axis.table(cellText=rows, colLabels=headers, colWidths=widths,
                       cellLoc="center", bbox=(0, 0, 1, 1))
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("white")
        cell.set_facecolor(INK if not r else ("#EBF1F6" if r % 2 else "#F5F8FA"))
        cell.set_text_props(color="white" if not r else INK, weight="bold" if not r or not c else "normal")
    footer(figure, notes)
    return figure


def _main_charts(plt, data):
    test = data["test"]
    models = [test["models"][key]["metrics"] for key in MODELS]
    supports = [models[0]["per_class"][name]["support"] for name in NAMES]
    size = models[0]["evaluated_images"]
    subtitle = f"Policenta V3 · G1–G3 · Chấm {size}/{len(test['image_ids'])} ảnh test · Seed 42"

    def panel(key, title):
        return title, [metric_percent(m[key]) for m in models], [""] * len(models)

    narrow = [m["g1_narrow"] for m in models]
    overview = (
        panel("map50_95", "mAP50–95 trên ba lớp"), panel("f1", "F1 micro trên ba lớp"),
        ("Recall G1 hẹp", [metric_percent(v["recall"]) if v["support"] else None for v in narrow],
         [f"  ({v['tp']}/{v['support']})" for v in narrow]),
    )
    quality = (panel("map50", "mAP50 trên ba lớp"), panel("precision", "Precision micro"),
               panel("recall", "Recall micro"))
    yield "baseline_comparison", horizontal_metrics(
        plt, "So sánh mô hình với SSDLite320", subtitle, overview,
        ("F1 và Recall dùng ngưỡng chọn riêng trên validation.",
         "G1 hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài của ảnh về 640 px."), 64, STYLES)
    yield "baseline_quality", horizontal_metrics(
        plt, "Chất lượng phát hiện tổng thể", subtitle, quality,
        ("AP tính từ xếp hạng điểm trước khi áp dụng ngưỡng vận hành.",
         "Precision và Recall tổng hợp số khung của cả ba lớp ở IoU từ 0,50."), 60, STYLES)
    yield "baseline_classes", class_metrics(plt, subtitle, models, NAMES, supports, STYLES)
    yield "baseline_g1_errors", g1_errors(plt, subtitle, models, NAMES[0], supports[0], STYLES)
    yield "baseline_confusion", confusion_matrices(plt, subtitle, models, NAMES, STYLES)
    yield "baseline_latency", latency_metrics(plt, test, data["latency"], STYLES)


def _learning(plt, data):
    from matplotlib.ticker import MaxNLocator, PercentFormatter

    figure, axes = plt.subplots(2, 1, figsize=(11, 8.6))
    figure.subplots_adjust(left=.10, right=.82, top=.80, bottom=.13, hspace=.60)
    heading(figure, "Diễn biến mAP50–95 trên validation", "Mỗi điểm tương ứng một epoch. Vòng tròn đánh dấu checkpoint được giữ lại.")
    experiments = data["ablation"]
    groups = [
        ("Bốn mô hình chính", MODELS, data["learning"], data["validation"]),
        ("Đối chứng YOLO11n 640 px", POLICIES, {k: v["learning"] for k, v in experiments.items()},
         {k: v["selection"] for k, v in experiments.items()}),
    ]
    for axis, (title, labels, curves, choices) in zip(axes, groups, strict=True):
        for (key, label), (_, _, color) in zip(labels.items(), STYLES, strict=True):
            values = curves[key]
            best = choices[key]["training"]["best_epoch"]
            prefix = f"{key} · " if key in POLICIES else ""
            axis.plot(range(1, len(values) + 1), values, label=prefix + label, color=color, lw=1.8)
            axis.scatter(best, values[best - 1], color=color, edgecolor="white", linewidth=.8, zorder=3)
        axis.set_title(title, loc="left", weight="bold", pad=10)
        axis.set_xlabel("Epoch")
        axis.xaxis.set_major_locator(MaxNLocator(nbins=12, integer=True))
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.set_ylim(bottom=0)
        axis.legend(loc="center left", bbox_to_anchor=(1.00, .50), frameon=False, fontsize=9)
        style_axis(axis, value_axis="y")
    footer(figure, ("Đồ thị lấy trực tiếp từ lịch sử huấn luyện. Độ chính xác số thập phân phụ thuộc nhật ký từng mô hình.",))
    return figure


def _appendix(plt, data):
    models = {k: v["metrics"] for k, v in data["test"]["models"].items()}
    selection = data["validation"]
    policy = data["policy"]
    config = data["configs"]["ssdlite"]
    info = config["splits"]["test"]
    heading_test = f"Policenta v15 · Test V3 · {info['images']} ảnh · {info['fully_ignored']} ảnh bỏ qua · IoU từ 0,50"
    rows = []
    for name, label in MODELS.items():
        m = models[name]
        loc, cls = m["localization"], m["conditional_classification"]
        rows.append([label, loc["tp"], loc["fp"], loc["fn"], *(_pct(loc[k]) for k in RATES[2:]),
                     f"{cls['correct']}/{cls['matched_pairs']}", _pct(cls["accuracy"])])
    yield "localization", _table(
        plt, "Định vị và phân loại khi đã tìm thấy vị trí", heading_test,
        ["Mô hình", "TP", "FP", "FN", "Precision", "Recall", "F1", "Đúng lớp", "Tỷ lệ"], rows,
        ("Ba cột số đếm đầu ghép một dự đoán với tối đa một khung thật, chưa xét lớp.",
         "Hai cột cuối chỉ xét các cặp ghép được. Bộ chấm thực hiện lại phép ghép theo lớp khi tính AP và F1 phát hiện."))

    rows = []
    for model, label in MODELS.items():
        m = models[model]
        for name in NAMES:
            group = m["per_class"][name]
            conditional = m["conditional_classification"]["per_class"][name]
            rows.append([label, name.split()[0], group["support"], *(group[k] for k in ("tp", "fp", "fn")),
                         *(_pct(group[k]) for k in RATES),
                         f"{conditional['correct']}/{conditional['matched_pairs']}"])
    yield "class_scores", _table(
        plt, "Kết quả phát hiện từng lớp", heading_test,
        ["Mô hình", "Lớp", "Mẫu", "TP", "FP", "FN", "AP50", "AP50–95", "Precision", "Recall", "F1", "Đúng/ghép"],
        rows, ("Cột cuối chỉ đo phân loại trên các cặp đã ghép theo vị trí. Dấu gạch chỉ tỷ lệ thiếu mẫu số.",
               "AP lấy 101 mốc Recall, tối đa 100 dự đoán mỗi ảnh. mAP lấy trung bình AP các lớp có khung chuẩn."),
        widths=[.13, .05, .06, .05, .05, .05, .09, .095, .10, .09, .09, .12])

    rows = []
    for key, label in MODELS.items():
        matrix = models[key]["confusion_matrix"]["true_by_predicted"]
        rows.append([label, *(matrix[i][j] for i, j in ((0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)))])
    yield "pair_errors", _table(
        plt, "Chiều nhầm lớp trên các cặp đã định vị", heading_test,
        ["Mô hình", "G1 → G2", "G2 → G1", "G1 → G3", "G3 → G1", "G2 → G3", "G3 → G2"], rows,
        ("Mũi tên đi từ nhãn chuẩn tới dự đoán. G1 bị nhận thành G2 hoặc G3 có thể làm mất cảnh báo.",
         "Nhầm theo chiều ngược lại có thể tạo báo nhầm. Đổi giữa G2 và G3 không làm phát sinh cảnh báo G1."))

    comparisons = []
    for key, label in MODELS.items():
        changes = data["versus_ssdlite"][key]
        relative = changes["percentage_points"]
        comparisons.append([label, *(_diff(relative[field]) for field in
                                     ("map50", "map50_95", "f1", "g1_recall", "narrow_recall", "g2_recall")),
                            f"{changes['g1_fp_difference']:+d}"])
    yield "differences", _table(
        plt, "Chênh lệch so với SSDLite320", "Tỷ lệ tính bằng điểm phần trăm. Cột cuối tính bằng số khung.",
        ["Mô hình", "mAP50", "mAP50–95", "F1", "Recall G1", "G1 hẹp", "Recall G2", "FP G1"], comparisons,
        ("Chênh lệch được tính trên cùng ảnh test với ngưỡng chọn riêng cho từng mô hình.",
         "Nhãn chỉ bao phủ các Void gốc. Một dự đoán ngoài khung chuẩn vẫn có thể chỉ ra vùng chưa được gán nhãn."))

    rows = []
    for key, item in data["ablation"].items():
        metrics = item["selection"]["metrics"]
        delta = item["versus"]["A"]["percentage_points"]
        rows.append([f"{key} · {POLICIES[key]}", _pct(metrics["map50_95"]), _pct(metrics["f1"]),
                     _pct(metrics["per_class"][NAMES[0]]["recall"]), _pct(metrics["g1_narrow"]["recall"]),
                     _pct(metrics["per_class"][NAMES[1]]["recall"]), metrics["g1_false_alerts"],
                     _diff(delta["map50_95"])])
    trial = data["ablation"]["A"]["config"]
    yield "ablation", _table(
        plt, "Đối chứng trên YOLO11n", f"Validation · 640 px · Seed 42 · {trial['epochs_requested']} epoch"
        f" · Batch {trial['batch']} · {trial['samples_per_epoch']} ảnh mỗi epoch",
        ["Phương án", "mAP50–95", "F1", "Recall G1", "G1 hẹp", "Recall G2", "FP G1", "Δ mAP với A"], rows,
        (f"Chọn {policy} theo mAP50–95, sau đó ưu tiên Recall G1 hẹp cao và ít báo nhầm G1. Cột Δ tính bằng điểm phần trăm.",
         "B cân bằng lấy mẫu, C biến đổi ảnh nhẹ, D kết hợp B và C. Các lượt này không tham gia bảng điểm test."),
        widths=[.20, .12, .10, .12, .12, .12, .09, .13])
    rows = []
    for name in ("B", "C", "D"):
        for reference, delta in data["ablation"][name]["versus"].items():
            change = delta["percentage_points"]
            rows.append([f"{name} so với {reference}",
                         *(_diff(change[k]) for k in ("map50_95", "f1", "g1_recall", "narrow_recall", "g2_recall")),
                         f"{delta['g1_fp_difference']:+d}"])
    yield "ablation_effect", _table(
        plt, "Ảnh hưởng của từng thay đổi", "Hiệu trên validation theo điểm phần trăm. Cột cuối tính số khung báo nhầm tăng hoặc giảm.",
        ["Đối chứng", "mAP50–95", "F1", "Recall G1", "G1 hẹp", "Recall G2", "FP G1"], rows,
        ("mAP tăng vẫn có thể đi kèm giảm Recall G1 hoặc G1 hẹp. Dấu âm ở cột FP G1 nghĩa là ít báo nhầm hơn.",
         "Đây là phép thăm dò trên YOLO11n. Các mô hình chính cùng dùng phương án đã chọn."))
    yield "learning_curves", _learning(plt, data)

    rows = []
    for model, label in MODELS.items():
        val = selection[model]["metrics"]
        train = data["train"][model]["metrics"]
        delta = _delta(train, val)["percentage_points"]
        totals = data["errors"][model]["error_counts"]
        rows.append([label, _pct(train["map50_95"]), _pct(val["map50_95"]), _diff(delta["map50_95"]),
                     totals["fn"]["low_score"], totals["fn"]["boundary"], totals["fn"]["wrong_class"],
                     totals["fn"]["miss"], totals["fp"]["duplicate"]])
    yield "validation_errors", _table(
        plt, "Chênh lệch train và validation trên ảnh gốc",
        "Cùng checkpoint và ngưỡng đã chọn. Bốn cột FN phân tách số khung bỏ sót trên validation.",
        ["Mô hình", "Train", "Val", "Δ", "Điểm thấp", "Sai biên", "Nhầm lớp", "Bỏ sót", "FP trùng"], rows,
        ("Ba cột sau tên mô hình lần lượt là mAP50–95 train, validation và hiệu tính bằng điểm phần trăm.",
         "Sai biên dùng khung cùng lớp có IoU từ 0,10 đến dưới 0,50. Ví dụ và danh sách lỗi nằm trong thư mục validation."))

    rows = []
    for key, label in MODELS.items():
        params, train = data["train"][key], selection[key]["training"]
        flops = params.get("flops")
        rows.append([label, config["seed"], data["configs"][key]["input_sizes"][key], train["epochs_completed"],
                     train["best_epoch"], train.get("optimizer_steps", train.get("optimizer_updates")),
                     train["fully_ignored_batches_skipped"], f"{selection[key]['threshold']:.5f}".replace(".", ","),
                     f"{params['parameters'] / 1e6:.2f}".replace(".", ","),
                     "—" if flops is None else f"{flops / 1e9:.2f}".replace(".", ",")])
    yield "conditions", _table(
        plt, "Điều kiện thực nghiệm", f"Batch {config['batch']} · Tối đa {config['epochs_requested']} epoch"
        f" · Patience {config['patience']} · FP32 · {config['environment']['gpu']}",
        ["Mô hình", "Seed", "Cạnh ảnh", "Epoch", "Tốt nhất", "Bước", "Bỏ qua", "Ngưỡng", "Triệu TS", "GFLOPs"], rows,
        (f"Web dùng {MODELS[data['default_model']]} theo validation. Một seed chưa đủ để ước lượng độ lệch chuẩn.",
         "TS là tham số. Bỏ qua đếm batch không cập nhật trọng số. GFLOPs chỉ tính toán tử mà FlopCounterMode hỗ trợ.",
         "Ảnh nguồn 416 × 416 px. Sai khác tiền xử lý và hậu xử lý thuộc cấu hình của từng detector."))

    rows = []
    for key, label in MODELS.items():
        measured = data["latency"]["models"][key]
        value = [f"{measured[scope][stat]:.2f}".replace(".", ",")
                 for scope in ("model_ms", "end_to_end_ms") for stat in ("median", "p90")]
        rows.append([label, *value])
    yield "measurement", _table(
        plt, "Đo tốc độ và chi phí tính toán",
        "40 ảnh validation theo seed 42 · Cùng thứ tự · Mỗi ảnh đo một lần · Batch 1 · FP32 · Đơn vị ms/ảnh",
        ["Mô hình", "Suy luận · Trung vị", "Suy luận · P90", "Toàn bộ · Trung vị", "Toàn bộ · P90"], rows,
        ("Làm nóng bằng năm ảnh đầu lặp hai lần. Đồng bộ GPU. Suy luận tính từ dữ liệu đã chuẩn bị trên GPU đến sau hậu xử lý.",
         "Toàn bộ tính từ lúc đọc JPEG đến khi có khung đúng tọa độ trên CPU, đã lọc theo ngưỡng. Thời gian không bao gồm truyền ảnh qua web.",
         "PyTorch FlopCounterMode dùng CPU FP32, batch 1, mô hình chưa gộp lớp, một MAC tính hai FLOPs. Dấu gạch chỉ số đo thiếu."))

    rows = []
    for key, label in MODELS.items():
        m = models[key]
        rows.append([label, m["evaluated_images"], m["ignored_source_regions"], m["ignored_predictions"],
                     m["fully_ignored_predictions"], m["confirmed_negative_images"],
                     m["negative_images_with_fp"] if m["confirmed_negative_images"] else "—"])
    yield "coverage", _table(
        plt, "Phạm vi được chấm", heading_test,
        ["Mô hình", "Ảnh chấm", "Vùng bỏ qua", "Dự đoán bỏ", "Do bỏ ảnh", "Ảnh âm", "Âm có FP"], rows,
        ("Dự đoán bỏ gồm các khung trên ảnh bỏ qua toàn bộ. Chỉ tính tại ngưỡng vận hành. Thiếu ảnh âm thì không đo được báo nhầm trên ảnh âm.",
         "Tập chia riêng của dự án đã được dùng để chấm V2. Kết quả chỉ phản ánh Policenta, chưa xác nhận hiệu quả tại PS MART."))


def _csv(directory, data):
    with (directory / "scores.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        columns = (*RATES, "tp", "fp", "fn", "support")
        writer.writerow(("model", "split", "class", "threshold", *columns, "correct_among_pairs", "matched_pairs"))
        for key in MODELS:
            for split, group in (("train", data["train"]), ("val", data["validation"]),
                                 ("test", data["test"]["models"])):
                m = group[key]["metrics"]
                cond = m["conditional_classification"]
                for cls in ("all", *NAMES):
                    current = m if cls == "all" else m["per_class"][cls]
                    matched = cond if cls == "all" else cond["per_class"][cls]
                    writer.writerow((key, split, cls, group[key]["threshold"], *(current[k] for k in columns),
                                     matched["correct"], matched["matched_pairs"]))
    with (directory / "ablation.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("trial", "threshold", *RATES, "recall_g1", "recall_narrow_g1", "recall_g2", "fp_g1",
                         "epochs_completed", "optimizer_updates", "skipped_batches"))
        for policy, item in data["ablation"].items():
            selected = item["selection"]
            metrics, training = selected["metrics"], selected["training"]
            writer.writerow((policy, selected["threshold"], *(metrics[k] for k in RATES),
                             metrics["per_class"][NAMES[0]]["recall"], metrics["g1_narrow"]["recall"],
                             metrics["per_class"][NAMES[1]]["recall"], metrics["g1_false_alerts"],
                             training["epochs_completed"], training["optimizer_updates"],
                             training["fully_ignored_batches_skipped"]))


def _render(directory, runs, data):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    (directory / "appendix").mkdir()
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK, "pdf.fonttype": 42}), \
            PdfPages(directory / "baseline_report.pdf", metadata={"Title": "Policenta V3 · Bốn detector"}) as pdf:
        for charts, folder in ((_main_charts, directory), (_appendix, directory / "appendix")):
            for label, figure in charts(plt, data):
                try:
                    figure.savefig(folder / f"{label}.png", dpi=180, facecolor="white")
                    if label == "baseline_comparison":
                        figure.savefig(directory / f"{label}.pdf", facecolor="white")
                    pdf.savefig(figure, facecolor="white")
                finally:
                    plt.close(figure)
        for key, label in MODELS.items():
            source = runs[key] / key / "v3_analysis"
            stage = directory / "validation" / key
            stage.mkdir(parents=True)
            for filename in ("analysis.json", *read_json(source / "analysis.json")["sha256"]):
                target = project_path(stage, filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(project_path(source, filename), target)
            pages = ["pr_f1.png"]
            examples = data["errors"][key]["examples"]
            if examples:
                # Show a different error type per model where available.
                preferred = {"ssdlite": "low_score", "yolo11n": "wrong_class",
                             "yolo11s": "boundary", "yolo26n": "duplicate"}
                pages.append(examples.get(preferred[key], next(iter(examples.values())))["path"])
            for relative in pages:
                figure = plt.figure(figsize=(13, 7.9))
                figure.text(.05, .95, f"{label} · Validation", size=18, weight="bold", color=INK)
                axis = figure.add_axes((.03, .02, .94, .90))
                axis.imshow(plt.imread(project_path(stage, relative)))
                axis.set_axis_off()
                pdf.savefig(figure)
                plt.close(figure)


def publish(root, runs, default_model, ablation, output):
    """Publish only verified reports. Never score test predictions or overwrite a previous release."""
    root = project_path(configure(), root)
    destination = project_path(root, output)
    if destination.exists():
        raise FileExistsError(f"Comparison already exists: {destination}")
    runs = {key: Path(path) for key, path in runs.items()}
    ablation = {key: Path(path) for key, path in ablation.items()}
    data, sources = _collect(root, runs, default_model, ablation)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".staging_v3_") as tmp:
        directory = Path(tmp) / "report"
        directory.mkdir()
        _render(directory, runs, data)
        _csv(directory, data)
        write_json(directory / "raw_data.json", data)
        for relative, digest in sources.items():
            _check(sha256(project_path(root, relative)) == digest, f"Evidence changed while rendering: {relative}")
        metadata = {
            "dataset": VERSION, "class_names": list(NAMES), "seed": 42, "default_model": default_model,
            "runs": {key: path.relative_to(root).as_posix() for key, path in runs.items()},
            "ablation": {key: path.relative_to(root).as_posix() for key, path in ablation.items()},
            "policy": data["policy"], "sources": sources,
            "files": {path.relative_to(directory).as_posix(): sha256(path)
                      for path in sorted(directory.rglob("*")) if path.is_file()},
        }
        write_json(directory / "metadata.json", metadata)
        directory.rename(destination)
    return destination
