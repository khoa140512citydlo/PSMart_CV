"""Read public YOLO exports and verify ZIPs without overwriting source files."""

from __future__ import annotations

import hashlib
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit, urlunsplit
from zipfile import ZipFile

from .bootstrap import project_path


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    publisher: str
    workspace: str
    project: str
    version: int

    @property
    def directory(self) -> Path:
        return Path("data/raw/public") / self.key

    @property
    def project_url(self) -> str:
        return f"https://universe.roboflow.com/{self.workspace}/{self.project}"

    @property
    def version_url(self) -> str:
        return f"{self.project_url}/dataset/{self.version}"


SOURCES = {
    "policenta_v15": Source("policenta_v15", "policenta", "Policenta", "policenta", "empty-shelf-detection", 15),
    "fyp_v4": Source("fyp_v4", "fyp", "FYP", "fyp-ormnr", "supermarket-empty-shelf-detector", 4),
    "retail_shelf_v2": Source(
        "retail_shelf_v2", "retail_shelf_v2", "retailshelfobjectdetection",
        "retailshelfobjectdetection", "retail-shelf-object-detection", 2,
    ),
}
SOURCE_DIR = SOURCES["policenta_v15"].directory
SPLIT_KEYS = {"train": "train", "val": "val", "test": "test"}


def under(directory: Path, candidate: Path) -> Path:
    if not candidate.is_absolute():
        candidate = directory / candidate
    actual = candidate.resolve()
    if not actual.is_relative_to(directory):
        raise ValueError(f"Path is outside its source directory: {candidate}")
    return actual


def archive_path(root: Path, source: Path, requested: Path | None) -> Path | None:
    if requested is None:
        matches = sorted(source.glob("*.zip"))
        if len(matches) > 1:
            raise ValueError("More than one ZIP in the source folder. Select one with --archive.")
        requested = next(iter(matches), None)
        if requested is None:
            return None
    archive = project_path(root, requested)
    if not archive.is_file() or archive.suffix.casefold() != ".zip":
        raise ValueError(f"Expected a ZIP file: {archive}")
    return archive


def zip_member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        "\\" in name or path.is_absolute() or not path.parts or ".." in path.parts
        or any(":" in part or part.endswith((".", " ")) or PureWindowsPath(part).is_reserved()
               for part in path.parts)
    ):
        raise ValueError(f"Unsupported path in ZIP: {name!r}")
    return path


def regular_zip_members(zipped: ZipFile):
    entries = zipped.infolist()
    if len(entries) > 10_000 or sum(entry.file_size for entry in entries) > 3 * 1024**3:
        raise ValueError("ZIP exceeds the limits of this public dataset tool.")
    seen = set()
    for entry in entries:
        name = zip_member_path(entry.filename)
        key = name.as_posix().casefold()
        file_type = stat.S_IFMT(entry.external_attr >> 16)
        if key in seen or file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError(f"Duplicate or special entry in ZIP: {entry.filename!r}")
        seen.add(key)
        yield name, entry


def verify_archive(archive: Path, export: Path) -> int:
    """Check that every regular file in the export is identical to its ZIP member."""
    observed = set()
    for path in export.rglob("*"):
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Unverifiable redirected export path: {path}")
        under(export, path)
        if path.is_file():
            observed.add(path.relative_to(export).as_posix())
    with ZipFile(archive) as zipped:
        entries = {name.as_posix(): entry for name, entry in regular_zip_members(zipped) if not entry.is_dir()}
        if observed != entries.keys():
            extra = sorted(observed.difference(entries))
            missing = sorted(entries.keys() - observed)
            raise ValueError(f"ZIP/export file list differs: {len(missing)} missing ({missing[:3]}), "
                             f"{len(extra)} extra ({extra[:3]})")
        for name, entry in entries.items():
            with zipped.open(entry) as archived, (export / name).open("rb") as extracted:
                if hashlib.file_digest(archived, "sha256").digest() != hashlib.file_digest(extracted, "sha256").digest():
                    raise ValueError(f"ZIP/export content differs: {name}")
    return len(entries)


def extract_archive(root: Path, archive: Path, export: Path) -> None:
    if export.exists():
        raise ValueError(f"Export already exists and will not be overwritten: {export}")
    if not export.parent.is_dir():
        raise ValueError(f"The export parent directory must exist: {export.parent}")
    with tempfile.TemporaryDirectory(prefix="public_extract_", dir=project_path(root, ".cache/tmp")) as tmp:
        tree = Path(tmp) / "export"
        tree.mkdir()
        with ZipFile(archive) as zipped:
            for name, entry in regular_zip_members(zipped):
                target = tree.joinpath(*name.parts)
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zipped.open(entry) as incoming, target.open("xb") as outgoing:
                        shutil.copyfileobj(incoming, outgoing)
        locate_yaml(tree)
        tree.rename(export)  # Windows fails if the destination was created concurrently.


def locate_yaml(export: Path) -> Path:
    direct = export / "data.yaml"
    if direct.is_file():
        return under(export, direct)
    candidates = sorted(export.glob("*/data.yaml"))
    if len(candidates) != 1:
        raise ValueError(f"Expected one data.yaml at the export root or one folder below: {export}")
    return under(export, candidates[0])


def class_names(config: dict) -> dict[int, str]:
    names = config.get("names")
    if isinstance(names, list):
        names = dict(enumerate(names))
    if not isinstance(names, dict) or not names:
        raise ValueError("data.yaml must declare a nonempty names list or class mapping.")
    normalized = {}
    for key, label in names.items():
        if not isinstance(label, str) or not label.strip() or not str(key).isascii() or not str(key).isdigit():
            raise ValueError("data.yaml contains an invalid class ID or name.")
        index = int(key)
        if index in normalized:
            raise ValueError("data.yaml contains repeated class IDs.")
        normalized[index] = label
    if set(normalized) != set(range(len(normalized))) or len(set(normalized.values())) != len(normalized):
        raise ValueError("data.yaml class IDs must be contiguous from zero and names must be unique.")
    if "nc" in config and (type(config["nc"]) is not int or config["nc"] != len(normalized)):
        raise ValueError("data.yaml nc disagrees with names.")
    return normalized


def declared_identity(config: dict, source: Source = SOURCES["policenta_v15"]) -> dict:
    raw = config.get("roboflow")
    raw = raw if isinstance(raw, dict) else {}
    metadata = {key: raw[key] for key in ("workspace", "project", "version", "license")
                if key in raw and type(raw[key]) in (str, int)}
    try:
        url = urlsplit(raw.get("url", "")) if isinstance(raw.get("url"), str) else None
        if url and url.scheme in {"http", "https"} and url.hostname and not url.username and not url.password:
            metadata["url"] = urlunsplit((url.scheme, url.netloc, url.path, "", ""))
    except ValueError:
        pass  # Preserve other declared metadata if the URL is malformed.

    expected = {"workspace": source.workspace, "project": source.project, "version": str(source.version)}
    present = {key: str(metadata[key]) for key in expected if key in metadata}
    if any(value != expected[key] for key, value in present.items()):
        status = "declared_metadata_differs"
    elif present == expected:
        status = "declared_metadata_matches_target"
    else:
        status = "declared_metadata_incomplete"
    return {"status": status, "authenticated": False, "roboflow_yaml_metadata": metadata}


def split_directories(export: Path, yaml_path: Path, config: dict) -> tuple[dict[str, Path], list[str]]:
    dataset_root = yaml_path.parent
    if "path" in config:
        if not isinstance(config["path"], str):
            raise ValueError("data.yaml path must be a directory path.")
        dataset_root = under(export, dataset_root / config["path"])
    directories, warnings = {}, []
    for split in SPLIT_KEYS:
        raw = config.get(split)
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"data.yaml must specify a folder for {split}.")
        relative = Path(raw)
        # Roboflow exports can list ../valid/images although valid/ is beside data.yaml.
        conventional_names = {"val", "valid"} if split == "val" else {split}
        fallback = (
            len(relative.parts) == 3 and relative.parts[0] == ".."
            and relative.parts[1] in conventional_names and relative.parts[2] == "images"
        )
        declared = (dataset_root / relative).resolve()
        local = dataset_root.joinpath(*relative.parts[1:])
        if fallback and (not declared.is_relative_to(export) or not declared.is_dir()) and local.is_dir():
            declared = local
            warnings.append(f"{split}: {raw!r} resolved to the adjacent export directory {local.name!r}.")
        folder = under(export, declared)
        if folder.name.casefold() != "images" or not folder.is_dir():
            raise ValueError(f"Missing images directory declared for {split}: {folder}")
        if folder in directories.values():
            raise ValueError(f"More than one split points to the same images directory: {folder}")
        directories[split] = folder
    return directories, warnings
