"""Audit and compare public_v5 training labels without opening the historical test split."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
import sys
from time import perf_counter
from tempfile import mkdtemp

from .bootstrap import configure, project_path
from .build_public_v0 import read_json, sha256, write_json
from . import gap_review as review


HISTORICAL = "outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd"
PROFILE = {"epochs": 50, "batch": 4, "patience": 12, "precision": "float32", "device": "0"}


def _write_table(path, heading, parts, note):
    lines = [f"# {heading}", "", note, "",
             "| Phần | Nhãn | Ảnh | TP | FP | FN | mAP50–95 | Recall khe hẹp | Cảnh báo ảnh âm |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for role, metrics in parts.items():
        for label, row in metrics.items():
            narrow = row["narrow_recall"]
            formatted = f"{narrow:.2%}" if narrow is not None else "–"
            lines.append(f"| {role} | {label} | {row['image_count']} | {row['tp']} | {row['fp']} | "
                         f"{row['fn']} | {row['map50_95']:.2%} | {formatted} | {row['flagged_negative_images']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _new_output(root, folder, purpose):
    parent = project_path(root, folder)
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return project_path(root, mkdtemp(prefix=f"gap_{purpose}_{stamp}_", dir=parent))


def _historical(root, provenance):
    run = project_path(root, HISTORICAL)
    config = read_json(run / "configuration.json")
    if (config["purpose"] != "yolo11n-light" or config["test_used"]
            or any(config[key] != value for key, value in provenance.items())):
        raise ValueError("Historical run is not the locked public_v5 validation baseline")
    info = read_json(run / "validation_results.json")["yolo11n"]
    if sha256(project_path(run, info["checkpoint"])) != info["checkpoint_sha256"]:
        raise ValueError("Historical checkpoint changed after validation")
    source = run / "yolo11n/validation_predictions.json"
    payload = read_json(source)
    predictions = {item["image_id"]: item for item in payload}
    if len(predictions) != len(payload) or len(payload) != info["validation_images"]:
        raise ValueError("Historical predictions have missing or repeated images")
    return predictions, info["threshold"], sha256(source)


def _rows_prediction(rows, by_id):
    return [by_id[row["image_id"]] for row in rows]


def rescore(root, decisions_path=None):
    from .gap_metrics import score

    _, source_rows, sample, _, lock = review._load_review(root)
    roles = ("val_tune", "val_audit")
    if decisions_path:
        decisions = review.review_decisions(root, decisions_path, sample, lock["review_id"])
        selected = review.choose_reviewed(sample, decisions, lock["quotas"], roles)
    else:
        decisions = None
        selected = [row for row in sample if row["role"] in roles
                    and int(row["priority"]) <= lock["quotas"][row["role"]][row["stratum"]]]
    provenance = {key: lock[key] for key in ("dataset", "manifest_sha256", "lock_sha256")}
    predictions, threshold, prediction_hash = _historical(root, provenance)
    if set(predictions) != {row["image_id"] for row in source_rows if row["split"] == "val"}:
        raise ValueError("Prediction IDs do not match public_v5 validation")
    results = {}
    deltas = {}
    for role in roles:
        original = [row for row in selected if row["role"] == role]
        saved = _rows_prediction(original, predictions)
        old = score(original, saved, threshold, include_per_image=True)
        report = {"Nhãn nguồn": old}
        if decisions is not None:
            corrected = [review._label_change(row, decisions[row["image_id"]]) for row in original]
            review._ensure_classes(corrected, role)
            new = score(corrected, saved, threshold, include_per_image=True)
            report["Nhãn đã rà"] = new
            deltas[role] = {key: new[key] - old[key] if new[key] is not None and old[key] is not None else None
                            for key in ("tp", "fp", "fn", "map50_95", "narrow_recall", "flagged_negative_images")}
        results[role] = report
    output = _new_output(root, "outputs/audits", "rescore" if decisions_path else "source_labels")
    write_json(output / "results.json", {
        **provenance, "review_id": lock["review_id"], "threshold": threshold,
        "prediction_file_sha256": prediction_hash, "same_predictions": True, "reviewed_comparison": decisions is not None,
        "review_decisions_sha256": sha256(project_path(root, decisions_path)) if decisions_path else None,
        "images": [row["image_id"] for row in selected], "roles": results, "reviewed_minus_original": deltas,
    })
    note = ("Đối chiếu cùng hình, cùng dự đoán và ngưỡng. Chỉ thay nhãn để đo ảnh hưởng lên điểm."
            if decisions_path else "Mốc trên nhãn hiện có. Lô này chưa được duyệt nhãn để đối chiếu trước/sau.")
    _write_table(output / "report.md", "Chấm lại dự đoán validation", results, note)
    return output


def preflight(root):
    pair = project_path(root, review.PAIR)
    if not pair.is_dir():
        raise ValueError("Chưa khóa bộ A/B. Hoàn tất rà nhãn rồi chạy freeze trước khi train.")
    lock, arms = review._verify_pair(pair)
    _, _, source = review.public_source(root)
    if (lock["source_manifest_sha256"], lock["source_lock_sha256"]) != (source["manifest_sha256"], source["lock_sha256"]):
        raise ValueError("Paired data was derived from a different public_v5 lock")
    return pair, lock, arms


def _load_run(root, relative, pair):
    run = project_path(root, relative)
    if run.parent != project_path(root, "outputs/train"):
        raise ValueError("Expected a run directly under outputs/train")
    info = read_json(run / "result.json")
    if (info["kind"] != "public_gap_train_labels_ab" or info["pair_sha256"] != sha256(pair / "lock.json")
            or info["test_used"]):
        raise ValueError("Expected a completed run on the current locked public experiment")
    for name, expected in info["outputs_sha256"].items():
        path = review.checked_file(run, name, run)
        if sha256(path) != expected:
            raise ValueError(f"Run artifact changed: {name}")
    return run, info


def _high_resolution_gate(root, args, pair):
    if not args.base_run:
        raise ValueError("960 px needs its completed 640 px --base-run")
    _, base = _load_run(root, args.base_run, pair)
    if (base["smoke"] or base["image_size"] != 640 or base["arm"] != args.arm or base["seed"] != args.seed):
        raise ValueError("960 px requires a completed 640 px run with the same arm and seed")
    audit = base["audit"]["candidate"]
    if audit["narrow_recall"] is None or audit["wide_recall"] is None or audit["wide_recall"] - audit["narrow_recall"] < 0.10:
        raise ValueError("The 640 px run does not show a wide-versus-narrow Recall gap of at least 10 points")
    if not args.smoke:
        if not args.smoke_run:
            raise ValueError("Run the 960 px one-epoch smoke check first and supply --smoke-run")
        _, smoke = _load_run(root, args.smoke_run, pair)
        if (not smoke["smoke"] or smoke["image_size"] != 960 or smoke["arm"] != args.arm
                or smoke["seed"] != args.seed or smoke["profile"]["batch"] != PROFILE["batch"]):
            raise ValueError("The smoke run did not verify the matching 960 px configuration")
    return base


def train(root, args):
    from .gap_metrics import choose_threshold, passes_gate, score
    from .smoke_train import environment_report
    from . import train_yolo

    pair, lock, arms = preflight(root)
    base = _high_resolution_gate(root, args, pair) if args.image_size == 960 else None
    dataset = project_path(pair, args.arm)
    rows = arms[args.arm]
    splits = {name: [row for row in rows if row["split"] == name] for name in ("train", "val", "audit")}
    source = {"dataset": lock["dataset"], "manifest_sha256": lock["source_manifest_sha256"],
              "lock_sha256": lock["source_lock_sha256"]}
    baseline, old_threshold, baseline_hash = _historical(root, source)
    weights = project_path(root, "models/pretrained/yolo11n.pt")
    pair_hash = sha256(pair / "lock.json")
    run = _new_output(root, "outputs/train", f"{args.arm}{args.image_size}_{'smoke' if args.smoke else 'train'}")
    profile = {**PROFILE, "epochs": 1 if args.smoke else PROFILE["epochs"]}
    metadata = {
        "kind": "public_gap_train_labels_ab", "arm": args.arm, "seed": args.seed, "image_size": args.image_size,
        "smoke": args.smoke, "profile": profile, "pair_sha256": pair_hash, "test_used": False,
        "archived_predictions_sha256": baseline_hash, "initial_weights_sha256": sha256(weights),
        "manifest_sha256": lock["bundles"][args.arm]["manifest_sha256"],
        "environment": environment_report(root),
    }
    write_json(run / "configuration.json", metadata)
    print(f"Run directory: {run}", flush=True)
    started = perf_counter()
    checkpoint, training = train_yolo.train(
        root, dataset, {name: splits[name] for name in ("train", "val")}, weights,
        run / "yolo11n", epochs=profile["epochs"], batch=profile["batch"], seed=args.seed,
        device=profile["device"], patience=profile["patience"], image_size=args.image_size, light_augmentation=True,
    )
    training["fit_wall_seconds"] = perf_counter() - started
    tuning = splits["val"]
    audit = splits["audit"]
    tuning_predictions = train_yolo.predict(dataset, tuning, checkpoint, device=profile["device"], image_size=args.image_size)
    tuning_reference = score(tuning, _rows_prediction(tuning, baseline), old_threshold)
    candidate = choose_threshold(tuning, tuning_predictions, tuning_reference["fp"], tuning_reference["flagged_negative_images"])
    threshold = candidate["threshold"]
    # Save threshold selection before producing any predictions for val_audit.
    write_json(run / "threshold.json", {"threshold": threshold, "reference": tuning_reference, "candidate": candidate})
    write_json(run / "val_tune_predictions.json", tuning_predictions)
    audit_predictions = train_yolo.predict(dataset, audit, checkpoint, device=profile["device"], image_size=args.image_size)
    audit_reference = score(audit, _rows_prediction(audit, baseline), old_threshold, include_per_image=True)
    audit_candidate = score(audit, audit_predictions, threshold, include_per_image=True)
    write_json(run / "val_audit_predictions.json", audit_predictions)
    if sha256(pair / "lock.json") != pair_hash:
        raise ValueError("Dataset lock changed during training")
    paths = [checkpoint.relative_to(run).as_posix(), "threshold.json", "val_tune_predictions.json", "val_audit_predictions.json"]
    result = {
        **metadata, "checkpoint": paths[0], "threshold": threshold, "training": training,
        "audit": {"reference": audit_reference, "candidate": audit_candidate},
        "passes_on_audit": passes_gate(audit_reference, audit_candidate) and not args.smoke,
        "outputs_sha256": {name: sha256(run / name) for name in paths},
    }
    table = {"Mốc": audit_reference}
    if base:
        table["Đối chứng 640 px"] = base["audit"]["candidate"]
        result["resolution_comparison"] = {
            "base_run": args.base_run,
            "passes_vs_640": not args.smoke and passes_gate(base["audit"]["candidate"], audit_candidate),
        }
    table["Ứng viên"] = audit_candidate
    write_json(run / "result.json", result)
    _write_table(run / "report.md", "Kết quả trên validation đối chiếu", {"val_audit": table},
                 "Ngưỡng chọn trên val_tune trước khi chạy val_audit. Tập test lịch sử không dùng trong lượt này.")
    return run


def compare(root, references):
    from .gap_metrics import passes_gate

    pair, _, _ = preflight(root)
    loaded = [_load_run(root, relative, pair) for relative in references]
    pairs, tables = {}, {}
    for (run_a, a), (run_b, b) in zip(loaded[::2], loaded[1::2], strict=True):
        if ((a["arm"], b["arm"]) != ("a", "b") or a["smoke"] or b["smoke"]
                or a["image_size"] != 640 or any(a[key] != b[key] for key in (
                    "seed", "image_size", "profile", "initial_weights_sha256", "archived_predictions_sha256",
                )) or a["audit"]["reference"] != b["audit"]["reference"]):
            raise ValueError("Compare 640 px A and B runs with the same seed, images and training profile")
        seed = str(a["seed"])
        if seed in pairs:
            raise ValueError("Provide one A/B pair per seed")
        old, new = a["audit"]["candidate"], b["audit"]["candidate"]
        pairs[seed] = {
            "arm_a": run_a.name, "arm_b": run_b.name, "label_effect_gate": passes_gate(old, new),
            "arm_b_operating_gate_vs_historical": b["passes_on_audit"],
            "narrow_recall_delta": None if old["narrow_recall"] is None or new["narrow_recall"] is None
            else new["narrow_recall"] - old["narrow_recall"],
        }
        tables[f"seed {seed}"] = {"Mốc đã lưu": b["audit"]["reference"], "A · nhãn cũ": old, "B · nhãn sửa": new}
    confirmed = set(pairs) == {"42", "43"} and all(
        entry["label_effect_gate"] and entry["arm_b_operating_gate_vs_historical"] for entry in pairs.values()
    )
    output = _new_output(root, "outputs/audits", "ab_comparison")
    write_json(output / "results.json", {"pair_sha256": sha256(pair / "lock.json"), "pairs": pairs,
                                         "confirmed_across_two_seeds": confirmed})
    note = ("B đạt tiêu chí so với A và mô hình mốc ở cả hai seed." if confirmed
            else "Chưa xác nhận B đạt tiêu chí so với A và mô hình mốc ở cả hai seed.")
    _write_table(output / "report.md", "Đối chiếu nhãn huấn luyện A/B", tables, note)
    return output


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("prepare")
    actions.add_parser("refresh-viewer", help="Regenerate only the review HTML from its unchanged lock")
    rescore_parser = actions.add_parser("rescore", help="Re-score saved validation predictions without training")
    rescore_parser.add_argument("--decisions", help="Reviewed decisions exported from the HTML package")
    actions.add_parser("freeze").add_argument("--decisions", required=True)
    actions.add_parser("preflight")
    fit = actions.add_parser("train")
    fit.add_argument("--arm", choices=("a", "b"), required=True)
    fit.add_argument("--seed", choices=(42, 43), type=int, default=42)
    fit.add_argument("--image-size", choices=(640, 960), type=int, default=640)
    fit.add_argument("--smoke", action="store_true")
    fit.add_argument("--base-run")
    fit.add_argument("--smoke-run")
    compare_parser = actions.add_parser("compare")
    compare_parser.add_argument("--seed42", nargs=2, metavar=("RUN_A", "RUN_B"), required=True)
    compare_parser.add_argument("--seed43", nargs=2, metavar=("RUN_A", "RUN_B"), default=[])
    args = parser.parse_args()
    try:
        root = configure()
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        if args.action == "prepare":
            result = review.prepare(root)
        elif args.action == "refresh-viewer":
            result = review.refresh_viewer(root)
        elif args.action == "rescore":
            result = rescore(root, args.decisions)
        elif args.action == "freeze":
            result = review.freeze(root, args.decisions)
        elif args.action == "preflight":
            result, _, arms = preflight(root)
            print({arm: dict(Counter(row["split"] for row in rows)) for arm, rows in arms.items()})
        elif args.action == "train":
            result = train(root, args)
        else:
            result = compare(root, args.seed42 + args.seed43)
        print(result)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
