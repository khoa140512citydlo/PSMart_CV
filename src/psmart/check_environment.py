"""Print verified paths and check the installed dataset libraries."""

import argparse
import importlib
import importlib.metadata
import os
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

from .bootstrap import ENV_PATHS, configure, project_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before-install", action="store_true")
    args = parser.parse_args()

    root = configure()
    print(f"Workspace: {root}")
    print(f"Python: {sys.executable} ({sys.version.split()[0]})")
    print(f"Base Python: {sys.base_prefix}")
    package_dir = project_path(root, sysconfig.get_path("purelib"))
    print(f"Site-packages: {package_dir}")

    pip = [sys.executable, "-m", "pip"]
    pip_location = project_path(root, importlib.import_module("pip").__file__)
    if not pip_location.is_relative_to(package_dir):
        raise RuntimeError(f"pip is outside site-packages: {pip_location}")
    print(f"pip: {importlib.metadata.version('pip')} ({pip_location})")
    cache = subprocess.check_output([*pip, "cache", "dir"], text=True).strip()
    if project_path(root, cache) != Path(os.environ["PIP_CACHE_DIR"]):
        raise RuntimeError(f"Unexpected pip cache: {cache}")
    print(f"pip cache: {cache}")
    with tempfile.NamedTemporaryFile(prefix="psmart-env-") as probe:
        if Path(probe.name).resolve().parent != Path(os.environ["TEMP"]):
            raise RuntimeError(f"Unexpected temp file location: {probe.name}")
        probe.write(b"PSMart_CV environment check")
        probe.flush()
        print(f"Temp (write verified): {tempfile.gettempdir()}")
    for variable in ENV_PATHS:
        if variable != "HF_TOKEN_PATH":
            print(f"{variable}: {os.environ[variable]}")

    if args.before_install:
        return
    for distribution, module in (
        ("Pillow", "PIL"), ("PyYAML", "yaml"), ("ImageHash", "imagehash"),
        ("numpy", "numpy"), ("scipy", "scipy"), ("PyWavelets", "pywt"),
    ):
        module_path = project_path(root, importlib.import_module(module).__file__)
        if not module_path.is_relative_to(package_dir):
            raise RuntimeError(f"{distribution} is outside site-packages: {module_path}")
        print(f"{distribution} {importlib.metadata.version(distribution)}: {module_path}")
    from PIL import Image
    import imagehash
    import yaml

    buffer_path = project_path(root, tempfile.gettempdir())
    with tempfile.TemporaryDirectory(prefix="psmart-dataset-", dir=buffer_path) as check_dir:
        image_path = Path(check_dir) / "check.png"
        image = Image.new("RGB", (32, 32), "white")
        image.paste("black", (0, 0, 16, 16))
        image.save(image_path)
        with Image.open(image_path) as reopened:
            computed_hash = imagehash.phash(reopened)
        if computed_hash - imagehash.phash(image) != 0:
            raise RuntimeError("ImageHash failed the PNG round trip")
        if yaml.safe_load("names: [Empty-space]") != {"names": ["Empty-space"]}:
            raise RuntimeError("PyYAML failed to read a sample class list")
    print("Dataset smoke check: OK (temporary PNG, pHash, YAML)", flush=True)
    subprocess.run([*pip, "check"], check=True)


if __name__ == "__main__":
    main()
