"""Run and record the Prompt 4 environment and train/validation smoke checks."""

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile

from .bootstrap import ENV_PATHS, configure, project_path
from .build_public_v0 import read_json, sha256, write_json


def check_cuda(root):
    import torch
    import torchvision

    if not torch.cuda.is_available():
        raise RuntimeError(f"PyTorch {torch.__version__} cannot access CUDA")
    device = torch.device("cuda:0")
    matrix = torch.tensor([[1.0, 2.0], [3.0, 4.0]], device=device)
    product = (matrix @ matrix).tolist()
    boxes = torch.tensor([[0., 0., 4., 4.], [0., 0., 3., 3.]], device=device)
    indices = torchvision.ops.nms(boxes, torch.tensor([0.9, 0.8], device=device), 0.5).tolist()
    if product != [[7.0, 10.0], [15.0, 22.0]] or indices != [0]:
        raise RuntimeError("CUDA matrix multiplication or Torchvision CUDA NMS returned an unexpected value")
    venv = project_path(root, ".venv")
    for location in (torch.__file__, torchvision.__file__):
        if not Path(location).resolve().is_relative_to(venv):
            raise RuntimeError(f"GPU library loaded outside the project venv: {location}")
    torch_hub = project_path(root, torch.hub.get_dir())
    if not torch_hub.is_relative_to(project_path(root, ENV_PATHS["TORCH_HOME"])):
        raise RuntimeError(f"Unexpected Torch Hub directory: {torch_hub}")
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True,
    ).splitlines()[0].strip()
    return {
        "gpu": torch.cuda.get_device_name(device), "driver": driver,
        "compute_capability": torch.cuda.get_device_capability(device),
        "cuda_build": torch.version.cuda, "cudnn_version": torch.backends.cudnn.version(),
        "cublas_workspace_config": os.environ["CUBLAS_WORKSPACE_CONFIG"],
        "torch": torch.__version__, "torchvision": torchvision.__version__, "ultralytics": version("ultralytics"),
        "torch_package": torch.__file__, "torchvision_package": torchvision.__file__,
        "torch_hub": str(torch_hub), "matrix_product": product, "cuda_nms_keep": indices,
    }


def environment_report(root):
    report = check_cuda(root)
    pip = [sys.executable, "-m", "pip"]
    report.update({
        "workspace": str(root), "python": sys.executable, "python_version": sys.version.split()[0],
        "site_packages": sysconfig.get_path("purelib"), "temp": tempfile.gettempdir(),
        "pip_cache": str(project_path(root, subprocess.check_output([*pip, "cache", "dir"], text=True).strip())),
        "pip_check": subprocess.check_output([*pip, "check"], text=True).strip(),
        "project_environment": {name: os.environ[name] for name in ENV_PATHS},
    })
    return report


def run_model(root, model, seed):
    package = project_path(root, "data/processed/public_v0")
    lock = read_json(package / "lock.json")
    manifest_hash = sha256(package / "manifest.csv")
    if lock["dataset_version"] != "public_v0" or lock["status"] != "locked" or (
        manifest_hash != lock["metadata_sha256"]["manifest.csv"]
    ):
        raise RuntimeError("Expected an unchanged, locked public_v0 manifest")

    weight_dir = project_path(root, "models/pretrained")
    record = read_json(weight_dir / "checkpoints.json")[model]
    weights = project_path(root, weight_dir / record["file"])
    if weights.parent != weight_dir or sha256(weights) != record["sha256"]:
        raise RuntimeError(f"Pretrained checkpoint hash does not match provenance: {weights}")

    gpu = check_cuda(root)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outputs = project_path(root, "outputs/train")
    outputs.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix=f"prompt4_{model}_{stamp}_", dir=outputs))
    print(f"Run directory: {run_dir}", flush=True)
    run = {
        "purpose": "Prompt 4 training pipeline smoke test", "model": model, "dataset": "public_v0",
        "manifest_sha256": manifest_hash,
        "splits": {split: lock["splits"][split] for split in ("train", "val")},
        "pretrained_checkpoint": record, "seed": seed, "environment": gpu,
    }
    write_json(run_dir / "configuration.json", run)
    if model == "ssdlite":
        from .smoke_ssdlite import run_ssdlite

        run_ssdlite(root, package, weights, run_dir / "ssdlite320", "cuda:0", seed)
    else:
        from .smoke_yolo import run_yolo

        run_yolo(root, package, weights, run_dir, "0", seed)
    if sha256(package / "manifest.csv") != manifest_hash or read_json(package / "lock.json") != lock:
        raise RuntimeError("Locked dataset metadata changed during the run")
    write_json(run_dir / "completed.json", {"status": "passed", "run_directory": run_dir.relative_to(root).as_posix()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("environment", "ssdlite", "yolo"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    root = configure()
    # Set this before the first CUDA operation, including the availability check.
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    if args.step == "environment":
        report = environment_report(root)
        output = project_path(root, "outputs/environment/prompt4-environment.json")
        output.parent.mkdir(parents=True, exist_ok=True)
        write_json(output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        run_model(root, args.step, args.seed)


if __name__ == "__main__":
    main()
