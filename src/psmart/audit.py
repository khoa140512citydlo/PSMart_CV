"""Audit YOLO detection labels without changing the source or assigning semantic labels."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import re
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from itertools import combinations
from pathlib import Path
from uuid import uuid4
from zipfile import BadZipFile

from .audit_sources import (
    SOURCES, Source, archive_path, class_names, declared_identity, extract_archive, locate_yaml,
    split_directories, under, verify_archive,
)
from .bootstrap import configure, project_path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
EXPECTED_CLASS_NAME = "Empty-space"  # Only used to flag other source names for review.
MIN_BOX_AREA = 0.001
MAX_BOX_AREA = 0.90
BOX_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Box:
    class_id: int
    bounds: tuple[float, float, float, float]


@dataclass
class ImageEntry:
    image_id: str
    split: str
    path: Path
    label: Path | None = None
    sha256: str = ""
    label_sha256: str = ""
    phash: str = ""
    width: int | None = None
    height: int | None = None
    format: str = ""
    valid_image: bool = False
    boxes: list[Box] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)

    def flag(self, code: str, **details: object) -> None:
        self.issues.append({"code": code, **details})


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def stem_key(base: Path, file: Path) -> str:
    return file.relative_to(base).with_suffix("").as_posix().casefold()


def entries_for_split(root: Path, export: Path, split: str, images: Path) -> tuple[list[ImageEntry], list[dict]]:
    image_paths = sorted(path for path in images.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
    labels = under(export, images.with_name("labels"))
    image_groups, label_groups = defaultdict(list), defaultdict(list)
    for path in image_paths:
        under(export, path)
        image_groups[stem_key(images, path)].append(path)
    if labels.is_dir():
        for path in sorted(labels.rglob("*")):
            if path.is_file() and path.suffix.casefold() == ".txt":
                under(export, path)
                label_groups[stem_key(labels, path)].append(path)
    entries, unmatched_labels = [], []
    for key, paths in image_groups.items():
        label_paths = label_groups.get(key, [])
        for path in paths:
            rel = path.relative_to(root).as_posix()
            image_id = hashlib.sha256(rel.encode("utf-8")).hexdigest()[:24]
            entry = ImageEntry(image_id, split, path)
            if not label_paths:
                entry.flag("missing_label")
            if len(paths) == 1 and len(label_paths) == 1:
                entry.label = label_paths[0]
            elif len(paths) > 1 or len(label_paths) > 1:
                entry.flag("ambiguous_pair", images=len(paths), labels=len(label_paths))
            entries.append(entry)
    for key, paths in label_groups.items():
        image_count = len(image_groups.get(key, []))
        if image_count != 1 or len(paths) != 1:
            code = "orphan_label" if image_count == 0 else "ambiguous_pair"
            unmatched_labels.extend({"split": split, "label": p.relative_to(root).as_posix(), "reason": code} for p in paths)
    return entries, unmatched_labels


def inspect_image(entry: ImageEntry) -> None:
    from PIL import Image
    import imagehash

    try:
        entry.sha256 = sha256(entry.path)
        with Image.open(entry.path) as photo:
            entry.width, entry.height = photo.size
            entry.format = photo.format or ""
            photo.verify()
        with Image.open(entry.path) as photo:
            photo.load()
            entry.valid_image = True
            orientation = photo.getexif().get(274, 1)
            if orientation != 1:
                entry.flag("exif_orientation", value=str(orientation))
            entry.phash = str(imagehash.phash(photo))
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        code = "invalid_image" if not entry.valid_image else "image_hash_error"
        entry.flag(code, detail=str(error))


def inspect_label(entry: ImageEntry, names: dict[int, str]) -> None:
    if entry.label is None:
        return
    try:
        raw = entry.label.read_bytes()
        entry.label_sha256 = hashlib.sha256(raw).hexdigest()
        lines = raw.decode("utf-8-sig").splitlines()
    except (OSError, UnicodeError) as error:
        entry.flag("unreadable_label", detail=str(error))
        return
    if not any(line.strip() for line in lines):
        entry.flag("empty_label")
        return
    for line_number, line in enumerate(lines, 1):
        values = line.split()
        if not values:
            continue
        if len(values) != 5:
            entry.flag("wrong_column_count", line=line_number, columns=len(values))
            continue
        if not re.fullmatch(r"[0-9]+", values[0]) or len(values[0]) > 10:
            entry.flag("invalid_class_id", line=line_number, value=values[0])
            continue
        class_id = int(values[0])
        if class_id not in names:
            entry.flag("unknown_class_id", line=line_number, class_id=class_id)
        elif names[class_id] != EXPECTED_CLASS_NAME:
            entry.flag("class_needs_review", line=line_number, class_id=class_id, name=names[class_id])
        try:
            x, y, width, height = map(float, values[1:])
        except ValueError:
            entry.flag("nonnumeric_box", line=line_number)
            continue
        if not all(map(math.isfinite, (x, y, width, height))):
            entry.flag("nonfinite_box", line=line_number)
            continue
        if width <= 0 or height <= 0:
            entry.flag("nonpositive_box", line=line_number)
            continue
        if any(not 0 <= value <= 1 for value in (x, y, width, height)):
            entry.flag("out_of_bounds_box", line=line_number, normalized_values=(x, y, width, height))
            continue
        bounds = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
        if min(bounds) < -BOX_TOLERANCE or max(bounds) > 1 + BOX_TOLERANCE:
            entry.flag("out_of_bounds_box", line=line_number, bounds=bounds)
            continue
        area = width * height
        if area < MIN_BOX_AREA or area > MAX_BOX_AREA:
            entry.flag("unusual_box_area", line=line_number, area=area)
        entry.boxes.append(Box(class_id, bounds))


def duplicate_evidence(entries: list[ImageEntry], max_distance: int) -> tuple[dict, list[dict]]:
    by_sha = defaultdict(list)
    for entry in entries:
        if entry.sha256:
            by_sha[entry.sha256].append(entry)
    groups = {}
    for digest, same in by_sha.items():
        if len(same) < 2:
            continue
        cross_split = len({entry.split for entry in same}) > 1
        groups[digest] = {"image_ids": [entry.image_id for entry in same], "cross_split": cross_split}
        for entry in same:
            entry.flag("exact_duplicate_cross_split" if cross_split else "exact_duplicate")

    valid = [(entry, int(entry.phash, 16)) for entry in entries if entry.phash]
    candidates = []
    near_ids = set()
    for (first, hash_a), (second, hash_b) in combinations(valid, 2):
        if first.split == second.split or first.sha256 == second.sha256:
            continue
        distance = (hash_a ^ hash_b).bit_count()
        if distance <= max_distance:
            candidates.append({"image_id_a": first.image_id, "image_id_b": second.image_id, "hamming_distance": distance})
            near_ids.update((first.image_id, second.image_id))
    for entry in entries:
        if entry.image_id in near_ids:
            entry.flag("near_duplicate_cross_split_candidate")
    return groups, candidates


def choose_samples(entries: list[ImageEntry], count: int) -> set[str]:
    by_stratum = defaultdict(list)
    for entry in entries:
        if entry.valid_image:
            classes = tuple(sorted({box.class_id for box in entry.boxes}))
            by_stratum[entry.split, classes].append(entry.image_id)
    rng = random.Random(42)
    for group in by_stratum.values():
        rng.shuffle(group)
    selected = set()
    while by_stratum and len(selected) < count:
        for key in sorted(by_stratum):
            selected.add(by_stratum[key].pop())
            if not by_stratum[key]:
                del by_stratum[key]
            if len(selected) == count:
                break
    return selected


def overlay(entry: ImageEntry, out: Path, names: dict[int, str]) -> str:
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(entry.path) as raw:
        photo = raw.convert("RGB")
    photo.thumbnail((1200, 1200))
    header = 68
    canvas = Image.new("RGB", (max(photo.width, 720), photo.height + header), "#121b26")
    canvas.paste(photo, (0, header))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=15)
    draw.text((8, 5), f"{entry.split} | {entry.path.name}", fill="white", font=font)
    draw.text((8, 25), f"Image ID {entry.image_id} | {len(entry.boxes)} drawable boxes", fill="white", font=font)
    reasons = ", ".join(dict.fromkeys(issue["code"] for issue in entry.issues))
    draw.text((8, 45), reasons or "Sample for visual review", fill="#ffcc70", font=font)
    for box in entry.boxes:
        x1, y1, x2, y2 = (max(0, min(1, value)) for value in box.bounds)
        xs, xe = round(x1 * (photo.width - 1)), round(x2 * (photo.width - 1))
        ys, ye = round(y1 * (photo.height - 1)) + header, round(y2 * (photo.height - 1)) + header
        name = names.get(box.class_id, "unknown class")
        color = "#68f0b3" if name == EXPECTED_CLASS_NAME else "#ff945a"
        draw.rectangle((xs, ys, xe, ye), outline=color, width=2)
        draw.text((xs + 3, ys + 2), f"{box.class_id}: {name}", fill=color, stroke_width=2, stroke_fill="#111111", font=font)
    target = Path("overlays") / entry.split / f"{entry.image_id}.jpg"
    (out / target).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out / target, quality=92)
    return target.as_posix()


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path: Path, columns: list[str], rows) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def write_outputs(root, out, source: Source, yaml_path, export, archive, downloaded_at, freshly_extracted,
                  verified_entries, metadata, licenses, entries, unmatched, groups, candidates, names, identity,
                  warnings, sample_count, distance, final_run):
    samples = choose_samples(entries, sample_count)
    preview_paths = {}
    for entry in entries:
        if entry.valid_image and (entry.issues or entry.image_id in samples):
            preview_paths[entry.image_id] = overlay(entry, out, names)

    def rel(path: Path | None) -> str:
        return path.relative_to(root).as_posix() if path else ""

    with (root / "templates/image_manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        manifest_fields = next(csv.reader(file))
    write_csv(out / "image_manifest_draft.csv", manifest_fields, (
        {
            "image_id": e.image_id, "source": source.name, "source_version": str(source.version), "original_filename": e.path.name,
            "relative_image_path": rel(e.path), "relative_label_path": rel(e.label), "sha256": e.sha256,
            "label_sha256": e.label_sha256, "perceptual_hash": e.phash,
            "group_id": f"exact_sha256:{e.sha256}" if e.sha256 in groups else e.image_id,
            "source_split": e.split, "label_status": "needs_review", "width": e.width, "height": e.height,
            "box_count": sum(box.class_id in names for box in e.boxes),
            "notes": ", ".join(dict.fromkeys(issue["code"] for issue in e.issues)),
        } for e in entries
    ))
    review = [
        {"image_id": e.image_id, "source_split": e.split, "image": rel(e.path), "label": rel(e.label),
         "reasons": ", ".join(dict.fromkeys(i["code"] for i in e.issues)), "overlay": preview_paths.get(e.image_id, ""),
         "decision": "", "reviewer": ""}
        for e in entries if e.issues or e.image_id in samples
    ]
    for row in review:
        if not row["reasons"]:
            row["reasons"] = "representative_sample"
    write_csv(out / "review_queue.csv", ["image_id", "source_split", "image", "label", "reasons", "overlay", "decision", "reviewer"], review)
    write_csv(out / "representative_samples.csv", ["image_id", "source_split", "image", "overlay"], (
        {key: row[key] for key in ("image_id", "source_split", "image", "overlay")}
        for row in review if row["image_id"] in samples
    ))
    write_csv(out / "near_duplicate_candidates.csv", ["image_id_a", "image_id_b", "hamming_distance"], candidates)
    write_csv(out / "unmatched_labels.csv", ["split", "label", "reason"], unmatched)
    write_json(out / "exact_duplicate_groups.json", groups)
    write_json(out / "image_issues.json", {e.image_id: e.issues for e in entries if e.issues})

    split_counts = {}
    for split in ("train", "val", "test"):
        subset = [e for e in entries if e.split == split]
        boxes = Counter(box.class_id for e in subset for box in e.boxes)
        split_counts[split] = {
            "images": len(subset), "valid_images": sum(e.valid_image for e in subset),
            "matched_labels": sum(e.label is not None for e in subset),
            "label_files": sum(e.label is not None for e in subset) + sum(row["split"] == split for row in unmatched),
            "unmatched_labels": sum(row["split"] == split for row in unmatched),
            "box_counts_by_class_id": {class_id: boxes[class_id] for class_id in names},
            "images_by_dimensions": dict(Counter(f"{e.width}x{e.height}" for e in subset if e.valid_image)),
            "images_by_format": dict(Counter(e.format for e in subset if e.valid_image)),
            "flagged_images": sum(bool(e.issues) for e in subset),
            "flagged_by_reason": dict(Counter(code for e in subset for code in {i["code"] for i in e.issues})),
        }
    record = json.loads((root / "templates/source_record.example.json").read_text(encoding="utf-8-sig"))
    record["example_only"] = False
    if source.key != "policenta_v15":
        record.update(source_id=source.key, publisher=source.publisher, project_url=source.project_url,
                      version_url=source.version_url, version_id=source.version, version_display_name=None,
                      license_as_listed=None, web_information_checked_on=None, published_metadata={})
    record["notes"] = (
        "Observed counts describe the supplied files. Declared YAML metadata does not authenticate the publisher. "
        "No semantic mapping or split assignment was performed."
    )
    record["download_record"].update(
        downloaded_at=downloaded_at.isoformat() if downloaded_at else None,
        export_format="YOLO detection structure" if entries else None,
        relative_zip_path=rel(archive) or None, zip_sha256=sha256(archive) if archive else None,
        relative_export_directory=rel(export),
        archive_linkage=("verified_by_member_sha256" if verified_entries is not None else
                         "extracted_this_run" if freshly_extracted else "not_verified" if archive else "archive_missing"),
        archive_verified_entry_count=verified_entries,
        download_date_evidence=None if downloaded_at else "Actual user download date not confirmed.",
    )
    record["observed_export"].update(
        verified=True, image_count=len(entries), split_counts={key: counts["images"] for key, counts in split_counts.items()},
        class_id_to_name=names, source_readme_paths=[path for path in metadata if Path(path).name.lower().startswith("readme")],
        source_license_paths=[path for path in metadata if Path(path).name.lower().startswith(("license", "licence", "copying", "notice"))],
        source_yaml_path=rel(yaml_path), audit_report_path=rel(final_run / "report.json"),
        source_identity=identity, license_evidence=licenses,
    )
    write_json(out / "source_record.json", record)
    write_json(out / "report.json", {
        "audited_at_utc": datetime.now(timezone.utc).isoformat(), "publication_counts_are_observed": False,
        "source_id": source.key, "raw_zip_sha256": record["download_record"]["zip_sha256"],
        "archive_verified_entry_count": verified_entries, "license_evidence": licenses,
        "class_id_to_name": names, "source_metadata_files": metadata, "yaml_split_path_notes": warnings,
        "source_identity": identity, "overlay_coordinates": "stored_image_pixels_without_exif_rotation",
        "observed_image_count": len(entries), "splits": split_counts, "unmatched_labels": len(unmatched),
        "exact_duplicate_groups": len(groups), "exact_duplicate_cross_split_groups": sum(g["cross_split"] for g in groups.values()),
        "near_duplicate_cross_split_candidates": len(candidates), "phash_hamming_threshold": distance,
        "near_duplicate_policy": "Visual review required. No source files or split assignments were changed.",
        "geometric_thresholds": {"bounds_epsilon": BOX_TOLERANCE, "unusual_area_below": MIN_BOX_AREA, "unusual_area_above": MAX_BOX_AREA},
        "sample_seed": 42, "representative_samples": len(samples), "review_queue_images": len(review),
        "overlays_written": len(preview_paths), "label_semantic_review": "pending",
    })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=SOURCES, default="policenta_v15")
    parser.add_argument("--archive", type=Path, help="Project-relative or absolute path to input ZIP")
    parser.add_argument("--export", type=Path, help="Project path to the extracted export")
    parser.add_argument("--extract", action="store_true", help="Create a new export directory from the ZIP before the audit")
    parser.add_argument("--verify-archive", action="store_true", help="Check ZIP/export file list and each file's SHA-256")
    parser.add_argument("--downloaded-at", type=date.fromisoformat, help="Actual download date, if known (YYYY-MM-DD)")
    parser.add_argument("--sample-size", type=int, default=120)
    parser.add_argument("--phash-distance", type=int, default=6)
    args = parser.parse_args()
    if args.sample_size < 0 or not 0 <= args.phash_distance <= 64:
        parser.error("Sample size must be nonnegative and pHash distance must be between 0 and 64.")
    try:
        root = configure()
        import yaml

        source = SOURCES[args.source]
        raw_dir = project_path(root, source.directory)
        archive = archive_path(root, raw_dir, args.archive)
        export = project_path(root, args.export or source.directory / "export")
        if args.extract:
            if archive is None:
                raise ValueError(f"No ZIP to extract. Place it under {source.directory} or supply --archive.")
            under(raw_dir, export)
            extract_archive(root, archive, export)
        if not export.is_dir():
            raise ValueError(f"No exported dataset at {export}. Supply an export or use --extract with a ZIP.")
        if args.verify_archive and archive is None:
            raise ValueError(f"Cannot verify the archive without a ZIP under {source.directory} or --archive.")
        verified_entries = verify_archive(archive, export) if args.verify_archive else None
        yaml_path = locate_yaml(export)
        try:
            config = yaml.safe_load(yaml_path.read_text(encoding="utf-8-sig"))
        except yaml.YAMLError as error:
            raise ValueError(f"Invalid data.yaml: {error}") from error
        if not isinstance(config, dict):
            raise ValueError("data.yaml does not contain a mapping.")
        names = class_names(config)
        identity = declared_identity(config, source)
        split_paths, warnings = split_directories(export, yaml_path, config)
        metadata = []
        licenses = {}
        yaml_license = identity["roboflow_yaml_metadata"].get("license")
        if yaml_license:
            licenses[yaml_path.relative_to(root).as_posix()] = yaml_license
        for folder in {export, yaml_path.parent}:
            for path in sorted(folder.iterdir()):
                if path.is_file() and path.name.lower().startswith(("readme", "license", "licence", "copying", "notice")):
                    under(export, path)
                    contents = path.read_text(encoding="utf-8-sig", errors="replace")
                    relative_path = path.relative_to(root).as_posix()
                    metadata.append(relative_path)
                    license_line = re.search(r"^\s*license\s*:\s*(\S[^\r\n]*)", contents, re.IGNORECASE | re.MULTILINE)
                    if license_line:
                        licenses[relative_path] = license_line.group(1).strip()
        entries, unmatched = [], []
        for split, folder in split_paths.items():
            found, unpaired = entries_for_split(root, export, split, folder)
            if not found:
                warnings.append(f"{split}: no supported image files found.")
            entries.extend(found)
            unmatched.extend(unpaired)
        if not entries:
            raise ValueError("No supported image files in the declared splits.")
        for entry in entries:
            inspect_image(entry)
            inspect_label(entry, names)
        groups, candidates = duplicate_evidence(entries, args.phash_distance)
        runs = project_path(root, "outputs/audits")
        runs.mkdir(parents=True, exist_ok=True)
        run_name = f"{source.key}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}"
        final_run = runs / run_name
        with tempfile.TemporaryDirectory(prefix=f"{source.key}_report_", dir=project_path(root, ".cache/tmp")) as directory:
            out = Path(directory) / "reports"
            out.mkdir()
            write_outputs(root, out, source, yaml_path, export, archive, args.downloaded_at, args.extract,
                          verified_entries, sorted(metadata), licenses, entries, unmatched, groups, candidates,
                          names, identity, warnings, args.sample_size, args.phash_distance, final_run)
            out.rename(final_run)
    except (OSError, RuntimeError, ValueError, BadZipFile) as error:
        print(f"Audit stopped: {error}", file=sys.stderr)
        return 1
    print(f"Audit output: {final_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
