"""Set project paths before importing any dataset or model libraries."""

import os
import site
import sys
import sysconfig
import tempfile
from pathlib import Path


ENV_PATHS = {
    "PIP_CACHE_DIR": ".cache/pip",
    "TORCH_HOME": ".cache/torch",
    "HF_HOME": ".cache/huggingface",
    "HF_HUB_CACHE": ".cache/huggingface/hub",
    "HF_DATASETS_CACHE": ".cache/huggingface/datasets",
    "HF_ASSETS_CACHE": ".cache/huggingface/assets",
    "HF_XET_CACHE": ".cache/huggingface/xet",
    "HF_TOKEN_PATH": ".cache/huggingface/token",
    "YOLO_CONFIG_DIR": ".config/ultralytics",
    "MPLCONFIGDIR": ".config/matplotlib",
    "TEMP": ".cache/tmp",
    "TMP": ".cache/tmp",
    "TMPDIR": ".cache/tmp",
}


def project_path(root: Path, candidate: Path | str) -> Path:
    path = (root / candidate).resolve()
    if not path.is_relative_to(root):
        raise RuntimeError(f"Path is outside the project: {path}")
    return path


def configure() -> Path:
    root = Path(__file__).resolve().parents[2]
    if os.name != "nt" or root.drive.upper() != "D:":
        raise RuntimeError(f"PSMart_CV must be on Windows drive D: (found {root})")

    venv = project_path(root, ".venv")
    if Path(sys.prefix).resolve() != venv or Path(sys.executable).resolve() != project_path(
        root, ".venv/Scripts/python.exe"
    ) or sys.prefix == sys.base_prefix:
        raise RuntimeError(f"Use the project interpreter at {venv / 'Scripts' / 'python.exe'}")
    for location in {sysconfig.get_path("purelib"), sysconfig.get_path("platlib"), *site.getsitepackages()}:
        if not project_path(root, location).is_relative_to(venv):
            raise RuntimeError(f"Package path is outside the project venv: {location}")
    if site.ENABLE_USER_SITE:
        raise RuntimeError("User site-packages are active. Restart Python using the project launcher.")

    locations = {variable: project_path(root, path) for variable, path in ENV_PATHS.items()}
    for variable, location in locations.items():
        directory = location.parent if variable == "HF_TOKEN_PATH" else location
        directory.mkdir(parents=True, exist_ok=True)
        os.environ[variable] = str(location)
    os.environ["SHELF_PROJECT_ROOT"] = str(root)
    os.environ["PYTHONNOUSERSITE"] = "1"
    os.environ["PIP_REQUIRE_VIRTUALENV"] = "true"
    os.environ["PIP_CONFIG_FILE"] = os.devnull
    os.environ["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

    # A debugger may have already asked tempfile for the default path.
    tempfile.tempdir = None
    if Path(tempfile.gettempdir()).resolve() != locations["TEMP"]:
        raise RuntimeError(f"Project temp directory is not usable: {locations['TEMP']}")
    return root
