"""Compare the three baseline detectors or run YOLO26n on versioned Policenta datasets."""

import argparse
import gc
import math
from datetime import datetime, timezone
from importlib import import_module
import json
import os
import random
import statistics
import tempfile
from time import perf_counter

from .bootstrap import configure, project_path
from .build_public_v0 import read_json, sha256, write_json
from .freeze_policenta_void import VERSION as POLICENTA_VOID
from .freeze_policenta_void_approved import VERSION as POLICENTA_APPROVED
from .policenta_detector_data import DATASET_NAME as POLICENTA_FIVE, DATASET_V3
from .policenta_detector_data import comparison_rows, read_class_names, smoke_rows


DATASETS = ("public_v1", "public_v4", "public_v5", POLICENTA_VOID, POLICENTA_APPROVED, POLICENTA_FIVE, DATASET_V3)
LIGHT_YOLO_RUN = "yolo11n-light"
MODELS = {
    "ssdlite": ("train_ssdlite", "ssdlite", 320, "cuda:0"),
    "yolo11n": ("train_yolo", "yolo", 640, "0"),
    "yolo11s": ("train_yolo", "yolo11s", 640, "0"),
    "yolo26n": ("train_yolo", "yolo26n", 640, "0"),
}
BASELINE = ("ssdlite", "yolo11n", "yolo11s")
EXTENSION = ("yolo26n",)


def run_models(root, run_arg):
    """Load only the two supported configurations. Older runs have exactly the baseline keys."""
    run = project_path(project_path(root, "outputs/train"), project_path(root, run_arg))
    sizes = read_json(project_path(run, "configuration.json"))["input_sizes"]
    config = read_json(run / "configuration.json")
    if config.get("dataset") == "data/processed/" + DATASET_V3:
        if sizes and all(n in MODELS and v == MODELS[n][2] for n,v in sizes.items()):
            return tuple(sizes)
        raise ValueError("Nonstandard sizes cannot enter the main comparison")
    for names in (BASELINE, EXTENSION):
        if sizes == {name: MODELS[name][2] for name in names}:
            return names
    raise ValueError("Unsupported model group or input sizes for comparison")


def preflight(root, dataset_name="public_v1", names=BASELINE):
    from .smoke_train import environment_report

    if dataset_name not in DATASETS:
        raise ValueError(f"Unsupported comparison dataset: {dataset_name}")
    if dataset_name == DATASET_V3:
        if not names or not set(names) <= MODELS.keys():
            raise ValueError("Unknown detector")
    elif names not in (BASELINE, EXTENSION) or (names == EXTENSION and dataset_name != POLICENTA_FIVE):
        raise ValueError(f"The YOLO26n extension requires {POLICENTA_FIVE}")
    relative = f"data/processed/{dataset_name}"
    dataset = project_path(root, relative)
    if dataset_name == DATASET_V3:
        from .build_policenta_v3 import verify
        if sha256(dataset / "lock.json") != "b4ebd0edea08afa3117ca7992d6f3fdd2c4e8fd9820664c3a2495b6066b0225b":
            raise ValueError("Unexpected V3 lock")
        verification = verify(root,dataset)
    elif dataset_name == POLICENTA_FIVE:
        from .build_policenta_void_g1_g5 import FULL, verify

        verification = verify(root, dataset, project_path(root, FULL))
    elif dataset_name == POLICENTA_APPROVED:
        from .freeze_policenta_void_approved import verify

        verification = verify(root, dataset, dataset)
    elif dataset_name == POLICENTA_VOID:
        from .freeze_policenta_void import verify

        verification = verify(root, dataset, dataset)
    elif dataset_name == "public_v5":
        from .build_public_v5 import verify_v5

        verification = verify_v5(dataset, dataset)
    elif dataset_name == "public_v4":
        from .build_public_v4 import verify_v4

        verification = verify_v4(dataset, dataset)
    else:
        from .build_public_v1 import verify

        verification = verify(root, dataset, dataset)
    weight_dir = project_path(root, "models/pretrained")
    provenance = read_json(weight_dir / "checkpoints.json")
    weights = {}
    for name in names:
        key = MODELS[name][1]
        record = provenance[key]
        path = project_path(weight_dir, record["file"])
        if path.parent != weight_dir or sha256(path) != record["sha256"]:
            raise ValueError(f"Pretrained checkpoint hash does not match: {path}")
        weights[name] = record
    report = {
        "dataset": relative,
        "manifest_sha256": sha256(dataset / "manifest.csv"),
        "lock_sha256": sha256(dataset / "lock.json"),
        "splits": verification["splits"],
        "pretrained": weights,
        "environment": environment_report(root),
    }
    if dataset_name in (POLICENTA_FIVE, DATASET_V3):
        report["class_names"] = list(read_class_names(dataset))
        report["annotation_scope"] = "original_source_void_only"
        report["ignore_regions_sha256"] = sha256(dataset / "ignore_regions.json")
        report["background_supervision"] = "Explicit ignore regions override background. Zero-class images are unscored."
    return dataset, report


def release_cuda():
    import torch

    gc.collect()
    torch.cuda.empty_cache()


def class_options(report):
    return {"class_names": tuple(report["class_names"])} if "class_names" in report else {}


def fit_model(root, dataset, splits, run, name, args, epochs, report):
    from .detection_metrics import select_threshold

    module, _, image_size, device = MODELS[name]
    if args.step == "trial":
        image_size = args.image_size
    backend = import_module(f".{module}", __package__)
    output = run / name
    output.mkdir()
    weights = project_path(root, "models/pretrained/" + report["pretrained"][name]["file"])
    print(f"Training {name} at {image_size} px", flush=True)
    started = perf_counter()
    options = {"light_augmentation": True} if args.step == LIGHT_YOLO_RUN else {}
    if dataset.name == DATASET_V3:
        options.update(policy=args.policy)
    classes = class_options(report)
    checkpoint, training = backend.train(
        root, dataset, splits, weights, output, epochs=epochs, batch=args.batch,
        seed=args.seed, device=device, patience=args.patience, image_size=image_size, **options, **classes,
    )
    training["fit_wall_seconds"] = perf_counter() - started
    checkpoint = project_path(output, checkpoint)
    checkpoint_hash = sha256(checkpoint)
    val = splits["val"]
    predictions = backend.predict(dataset, val, checkpoint, device=device, image_size=image_size, **classes)
    threshold, metrics = select_threshold(val, predictions, **classes)
    write_json(output / "validation_predictions.json", predictions)
    selection = {
        "checkpoint": checkpoint.relative_to(run).as_posix(),
        "checkpoint_sha256": checkpoint_hash,
        "validation_images": len(val),
        "threshold": threshold,
        "threshold_selection": "Maximum micro F1 on validation at IoU 0.50" if classes else "Maximum F1 on validation at IoU 0.50",
        "metrics": metrics,
        "training": training,
    }
    if dataset.name == DATASET_V3:
        if training.get("optimizer_updates", training.get("optimizer_steps",0)) <= 0 or not math.isfinite(metrics["map50_95"]):
            raise ValueError("No finite training results or optimizer updates")
        if [r["image_id"] for r in predictions] != [r["image_id"] for r in val]:
            raise ValueError("Wrong validation order")
        selection["validation_predictions_sha256"] = sha256(output / "validation_predictions.json")
        if args.step in ("smoke","pilot"):
            sanity_overlay(dataset, val, predictions, threshold, output)
    write_json(output / "selection.json", selection)
    release_cuda()
    display = {key: metrics[key] for key in ("map50", "map50_95", "f1")} if classes else metrics
    print(f"Finished {name}: {json.dumps(display)}", flush=True)
    return selection


def sanity_overlay(dataset,rows,predictions,threshold,output):
    from PIL import Image, ImageDraw
    panels=Image.new("RGB",(416*3,416))
    for col,(r,p) in enumerate(list(zip(rows,predictions,strict=True))[:3]):
        im=Image.open(dataset/r["image_path"]).convert("RGB")
        draw=ImageDraw.Draw(im)
        for box in r["ignore_boxes"]:
            draw.rectangle(tuple(v*416 for v in box),outline="grey")
        for txt in json.loads(r["label_rows"]):
            c,x,y,w,h=map(float,txt.split())
            draw.rectangle(tuple(t*416 for t in (x-w/2,y-h/2,x+w/2,y+h/2)),outline="lime",width=2)
        for box,score in zip(p["boxes"],p["scores"],strict=True):
            if score>=threshold:
                draw.rectangle(box,outline="orange",width=2)
        draw.text((5,4),r["code"],fill="white",stroke_width=2,stroke_fill="black")
        panels.paste(im,(416*col,0))
    panels.save(output/"orientation.jpg",quality=93)


def fit(root, dataset, report, args):
    epochs = 1 if args.step in ("smoke", "pilot") else args.epochs
    splits = {name: comparison_rows(dataset, name) for name in ("train", "val")}
    if args.step == "smoke":
        splits = {name: smoke_rows(rows, args.seed) for name, rows in splits.items()}
    elif dataset.name == DATASET_V3:
        splits["train"]=[r for r in splits["train"] if not r["ignore_full_image"]]
    outputs = project_path(root, "outputs/train")
    outputs.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    names = ("yolo11n",) if args.step == LIGHT_YOLO_RUN else tuple(report["pretrained"])
    tag = "yolo26n" if names == EXTENSION else "prompt6a"
    if dataset.name == DATASET_V3:
        tag="v3_"+args.policy+"_"+("-".join(names) if len(names)<4 else "all")
    prefix = f"{tag}_{dataset.name}_{args.step}_{stamp}_"
    run = project_path(root, tempfile.mkdtemp(prefix=prefix, dir=outputs))
    print(f"Run directory: {run}", flush=True)
    configuration = {
        **report, "purpose": args.step, "epochs_requested": epochs,
        "batch": args.batch, "seed": args.seed, "patience": args.patience,
        "input_sizes": {name: MODELS[name][2] for name in names},
        "test_used": False,
    }
    if dataset.name == DATASET_V3:
        if args.step == "trial":
            configuration["input_sizes"]={"yolo11n":args.image_size}
        configuration.update(policy=args.policy, samples_per_epoch=len(splits["train"]), precision="fp32",
                             development_ids={s:[r["image_id"] for r in v] for s,v in splits.items()},
                             source_hashes={f:sha256(root/"src/psmart"/(f+".py")) for f in
                                  ("detection_metrics","v3_policy","train_yolo","train_ssdlite","train_yolo_partial",
                                   "ssdlite_ignored","policenta_detector_data","run_detector_comparison")})
    if args.step == LIGHT_YOLO_RUN:
        from .train_yolo import augmentation_options

        configuration["augmentation"] = augmentation_options(True)
    if args.step == "smoke":
        configuration["smoke_image_ids"] = {name: [row["image_id"] for row in rows] for name, rows in splits.items()}
    write_json(run / "configuration.json", configuration)
    models = {}
    for name in names:
        models[name] = fit_model(root, dataset, splits, run, name, args, epochs, report)
    for filename in ("manifest", "lock"):
        suffix = "csv" if filename == "manifest" else "json"
        if sha256(dataset / f"{filename}.{suffix}") != report[f"{filename}_sha256"]:
            raise ValueError(f"Locked dataset {filename} changed during training")
    if dataset.name == DATASET_V3:
        from .build_policenta_v3 import verify
        verify(root, dataset)
    write_json(run / "validation_results.json", models)
    print(f"Validation results: {run / 'validation_results.json'}", flush=True)
    return run


def trained_models(root, report, run_arg, *, allow_pilot=False):
    run = project_path(root, run_arg)
    if not run.is_relative_to(project_path(root, "outputs/train")):
        raise ValueError("Expected a completed run under outputs/train")
    configuration = read_json(run / "configuration.json")
    if configuration["purpose"] == LIGHT_YOLO_RUN:
        raise ValueError("Use the validation comparison for the YOLO11n augmentation experiment")
    if configuration["purpose"] == "smoke":
        raise ValueError("The short smoke run is for pipeline verification only")
    if configuration["purpose"] != "train" and not (allow_pilot and configuration["purpose"] == "pilot"):
        raise ValueError("Final test evaluation requires a completed comparison, not a pilot")
    for key in ("dataset", "manifest_sha256", "lock_sha256"):
        if configuration[key] != report[key]:
            raise ValueError(f"Training used a different dataset: {key}")
    selections = read_json(run / "validation_results.json")
    names = run_models(root, run)
    if set(selections) != set(names) or set(report["pretrained"]) != set(names):
        raise ValueError("Model group differs between preflight, training and validation")
    if "class_names" in report:
        for key in ("class_names", "ignore_regions_sha256", "annotation_scope"):
            if configuration[key] != report[key]:
                raise ValueError(f"Training used different labels: {key}")
    for name in names:
        if selections[name] != read_json(run / name / "selection.json"):
            raise ValueError(f"Selection changed after validation for {name}")
        if "class_names" in report and (
            selections[name]["validation_images"] != report["splits"]["val"]["images"]
            or selections[name]["threshold_selection"] != "Maximum micro F1 on validation at IoU 0.50"
            or not 0 <= selections[name]["threshold"] <= 1
        ):
            raise ValueError(f"Invalid validation selection for {name}")
        checkpoint = project_path(run / name, run / selections[name]["checkpoint"])
        if sha256(checkpoint) != selections[name]["checkpoint_sha256"]:
            raise ValueError(f"Checkpoint changed after validation: {checkpoint}")
    return run, selections


def score_test(root, dataset, report, run_arg, test_set):
    from .detection_metrics import evaluate

    classes = class_options(report)
    if classes and test_set != dataset.name:
        raise ValueError("Five-class checkpoints require the same locked Policenta five-class test split")
    run, selections = trained_models(root, report, run_arg)
    if dataset.name == DATASET_V3:
        from .v3_protocol import require_seal
        require_seal(root, run)
    if test_set == dataset.name:
        test_data = dataset
        rows = comparison_rows(dataset, "test")
        test = project_path(run, "test")
    elif test_set == "public_test/v001":
        from .build_public_test import DESTINATION, verify

        test_data = project_path(root, DESTINATION)
        rows, _ = verify(root, test_data)
        test = project_path(run, "test_public_test_v001")
    else:
        raise ValueError("Use the selected dataset's test split or public_test/v001")
    if test.exists():
        raise FileExistsError(f"Final test evidence already exists: {test}")
    attempt = project_path(run, tempfile.mkdtemp(prefix="test_attempt_", dir=run))
    results = {}
    for name in selections:
        module, _, image_size, device = MODELS[name]
        backend = import_module(f".{module}", __package__)
        checkpoint = run / selections[name]["checkpoint"]
        provenance = {"training_manifest_sha256": report["manifest_sha256"]} if name == "ssdlite" else {}
        predictions = backend.predict(test_data, rows, checkpoint, device=device, image_size=image_size,
                                      **provenance, **classes)
        threshold = selections[name]["threshold"]
        write_json(attempt / f"{name}_predictions.json", predictions)
        results[name] = {
            "threshold": threshold,
            "checkpoint_sha256": selections[name]["checkpoint_sha256"],
            "metrics": evaluate(rows, predictions, threshold=threshold, **classes),
        }
        if not classes and test_set != "public_v1":
            representative_rows = [row for row in rows if not row["duplicate_of"]]
            representatives = {row["image_id"] for row in representative_rows}
            representative_predictions = [item for item in predictions if item["image_id"] in representatives]
            results[name]["metrics_unique_sha256"] = evaluate(
                representative_rows, representative_predictions, threshold=threshold,
            )
        release_cuda()
    write_json(attempt / "results.json", {
        "dataset": report["dataset"], "manifest_sha256": report["manifest_sha256"],
        "test_set": test_set, "test_manifest_sha256": sha256(test_data / "manifest.csv"),
        "image_ids": [row["image_id"] for row in rows], "models": results, **classes,
        **({"lock_sha256": report["lock_sha256"]} if dataset.name==DATASET_V3 else {}),
    })
    attempt.rename(test)
    print(f"Test results: {test / 'results.json'}", flush=True)


def measure_latency(root, dataset, report, run_arg):
    run, selections = trained_models(root, report, run_arg, allow_pilot=True)
    rows = comparison_rows(dataset, "val")
    seed = 42
    rows = random.Random(seed).sample(rows, 40)
    output = project_path(run, tempfile.mkdtemp(prefix="latency_", dir=run))
    summary = {
        "dataset": report["dataset"], "manifest_sha256": report["manifest_sha256"], "split": "val",
        "environment": report["environment"], "sampling_seed": seed,
        "image_ids": [row["image_id"] for row in rows], "batch": 1, "precision": "fp32",
        "warmup": "First five images repeated twice per model",
        "model_ms_scope": "Native prepared input on GPU through model output with native postprocessing",
        "end_to_end_ms_scope": "Local JPEG path through scored original-coordinate boxes on CPU",
        "models": {},
    }
    for name in selections:
        module, _, image_size, device = MODELS[name]
        print(f"Measuring {name} on {len(rows)} validation images", flush=True)
        backend = import_module(f".{module}", __package__)
        checkpoint = run / selections[name]["checkpoint"]
        threshold = selections[name]["threshold"]
        timings = backend.benchmark(dataset, rows, checkpoint, device=device, image_size=image_size,
                                    threshold=threshold, **class_options(report))
        if [item["image_id"] for item in timings] != summary["image_ids"]:
            raise ValueError(f"Benchmark images differ for {name}")
        write_json(output / f"{name}.json", timings)
        metrics = {}
        for metric in ("model_ms", "end_to_end_ms"):
            values = [item[metric] for item in timings]
            metrics[metric] = {
                "median": statistics.median(values),
                "p90": statistics.quantiles(values, n=10, method="inclusive")[8],
            }
        summary["models"][name] = {
            "threshold": threshold, "checkpoint_sha256": selections[name]["checkpoint_sha256"], **metrics,
        }
        release_cuda()
    if dataset.name == DATASET_V3:
        summary.update(class_names=report["class_names"],lock_sha256=report["lock_sha256"])
    write_json(output / "results.json", summary)
    print(f"Latency results: {output / 'results.json'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASETS, default="public_v1")
    actions = parser.add_subparsers(dest="step", required=True)
    precheck = actions.add_parser("preflight")
    precheck.add_argument("--model", choices=("baseline", "all", *MODELS), default="baseline")
    for action in ("smoke", "pilot", "train", "trial", LIGHT_YOLO_RUN):
        help_text = "train only YOLO11n with light augmentation on public_v5" if action == LIGHT_YOLO_RUN else None
        if action == "smoke":
            help_text = "verify the partial-supervision train/validation path on 12 images per split"
        command = actions.add_parser(action, help=help_text)
        if action != LIGHT_YOLO_RUN:
            command.add_argument("--model", choices=("baseline", "all", *MODELS), default="baseline",
                                 help="baseline runs the original three detectors. yolo26n runs only the extension.")
        command.add_argument("--policy", choices=tuple("ABCD"), default="A")
        if action == "trial":
            command.add_argument("--image-size", type=int, choices=(640,960), default=640)
            command.set_defaults(model="yolo11n")
        command.add_argument("--batch", type=int, default=4)
        command.add_argument("--seed", type=int, default=42)
        command.add_argument("--patience", type=int, default=12)
        if action in ("train", "trial", LIGHT_YOLO_RUN):
            command.add_argument("--epochs", type=int, required=True)
    test = actions.add_parser("test")
    test.add_argument("--run", required=True)
    test.add_argument("--test-set", choices=(*DATASETS, "public_test/v001"))
    actions.add_parser("latency").add_argument("--run", required=True)
    args = parser.parse_args()
    if args.step=="trial" and (args.dataset!=DATASET_V3 or args.model!="yolo11n" or args.patience!=0):
        parser.error("trial requires V3, --model yolo11n --patience 0")
    if args.dataset!=DATASET_V3 and (getattr(args,"model","baseline") not in ("baseline","yolo26n") or getattr(args,"policy","A")!="A"):
        parser.error("Separate runs and policies require V3")
    if hasattr(args,"batch") and (args.batch<1 or args.patience<int(args.step!="trial")):
        parser.error("--batch and --patience must be positive")
    if args.step in {"train", "trial", LIGHT_YOLO_RUN} and args.epochs < 2:
        parser.error("--epochs must be at least 2 for a training comparison")
    if args.step == LIGHT_YOLO_RUN and args.dataset != "public_v5":
        parser.error("The YOLO11n augmentation experiment uses the locked public_v5 dataset")
    if args.step == "smoke" and args.dataset not in (POLICENTA_FIVE,DATASET_V3):
        parser.error(f"The short smoke run uses {POLICENTA_FIVE}")
    root = configure()
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    names = EXTENSION if getattr(args, "model", None) == "yolo26n" else BASELINE
    if args.dataset==DATASET_V3 and hasattr(args,"model"):
        names={"baseline":BASELINE,"all":tuple(MODELS)}.get(args.model,(args.model,))
    if args.step in ("test", "latency"):
        names = run_models(root, args.run)
    if names == EXTENSION and args.dataset not in (POLICENTA_FIVE,DATASET_V3):
        parser.error(f"YOLO26n requires --dataset {POLICENTA_FIVE}")
    dataset, report = preflight(root, args.dataset, names)
    if args.step == "preflight":
        print(json.dumps(report, indent=2))
    elif args.step == "test":
        score_test(root, dataset, report, args.run, args.test_set or dataset.name)
    elif args.step == "latency":
        measure_latency(root, dataset, report, args.run)
    else:
        fit(root, dataset, report, args)


if __name__ == "__main__":
    main()