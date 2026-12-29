"""Compare image hashes across the current public exports and PS MART batch."""

import argparse
import csv
import json
import os
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from uuid import uuid4

from .audit_sources import locate_yaml, split_directories
from .bootstrap import configure, project_path
from .inventory_psmart import IMAGE_SUFFIXES, inspect_photo, raw_files


PUBLIC_SOURCES = ("policenta_v15", "fyp_v4")
FULL_LIMIT = 10
CROP_LIMIT = 6
CROP_MARGIN = 0.05


@dataclass(frozen=True)
class ImageRecord:
    key: str
    source: str
    split: str
    path: Path
    sha256: str
    full_hash: int | None
    crop_hash: int | None
    error: str

    @property
    def location(self) -> str:
        return f"{self.source}/{self.split}"


@dataclass(frozen=True)
class Match:
    first: ImageRecord
    second: ImageRecord
    method: str
    full: int | None
    crop: int | None

    @property
    def relation(self) -> str:
        if self.first.source != self.second.source:
            return "between_sources"
        if self.first.split != self.second.split:
            return "between_splits"
        return "within_split"


def source_directories(root: Path):
    import yaml

    for name in PUBLIC_SOURCES:
        parent = project_path(root, f"data/raw/public/{name}")
        # Scan entries for redirected paths before reading any files in the export.
        raw_files(parent)
        yaml_path = locate_yaml(parent)
        config = yaml.safe_load(yaml_path.read_text(encoding="utf-8-sig"))
        splits, _ = split_directories(yaml_path.parent, yaml_path, config)
        for split, directory in sorted(splits.items()):
            yield name, split, directory

    batch = project_path(root, "data/raw/psmart/batch_001")
    if not batch.is_dir():
        raise FileNotFoundError(batch)
    yield "psmart/batch_001", "unsplit", batch


def centered_hash(path: Path) -> int:
    from PIL import Image, ImageOps
    import imagehash

    with Image.open(path) as image, ImageOps.exif_transpose(image) as displayed:
        width, height = displayed.size
        dx, dy = int(width * CROP_MARGIN), int(height * CROP_MARGIN)
        with displayed.crop((dx, dy, width - dx, height - dy)) as center:
            return int(str(imagehash.phash(center)), 16)


def read_images(root: Path) -> list[ImageRecord]:
    records = []
    for source, split, directory in source_directories(root):
        for path in raw_files(directory):
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            photo = inspect_photo(path)
            center, error = None, photo.error
            if photo.readable:
                try:
                    center = centered_hash(path)
                except (OSError, ValueError) as issue:
                    error = f"Center crop pHash: {issue}"
            records.append(ImageRecord(f"P{len(records) + 1:04d}", source, split,
                                       path, photo.sha256, photo.phash, center, error))
    return records


def compare(records: list[ImageRecord]) -> tuple[list[Match], Counter]:
    matches = []
    opportunities = Counter()
    for a, b in combinations(records, 2):
        locations = tuple(sorted((a.location, b.location)))
        readable = a.full_hash is not None and b.full_hash is not None
        opportunities[(*locations, "sha256_pairs_tested")] += 1
        opportunities[(*locations, "full_phash_pairs_tested")] += readable
        if a.sha256 == b.sha256:
            matches.append(Match(a, b, "sha256", None, None))
            continue
        if not readable:
            continue
        full = (a.full_hash ^ b.full_hash).bit_count()
        crops = []
        if a.crop_hash is not None:
            crops.append((a.crop_hash ^ b.full_hash).bit_count())
        if b.crop_hash is not None:
            crops.append((a.full_hash ^ b.crop_hash).bit_count())
            if a.crop_hash is not None:
                crops.append((a.crop_hash ^ b.crop_hash).bit_count())
        crop = min(crops, default=None)
        if full <= FULL_LIMIT:
            matches.append(Match(a, b, "full_phash", full, crop))
        elif crop is not None and crop <= CROP_LIMIT:
            matches.append(Match(a, b, "crop_probe", full, crop))
    return matches, opportunities


def candidate_groups(matches: list[Match]) -> dict[str, str]:
    neighbors = defaultdict(set)
    for match in matches:
        a, b = match.first.key, match.second.key
        neighbors[a].add(b)
        neighbors[b].add(a)

    unassigned = set(neighbors)
    assigned = {}
    count = 0
    while unassigned:
        count += 1
        pending = [min(unassigned)]
        while pending:
            current = pending.pop()
            if current in unassigned:
                unassigned.remove(current)
                assigned[current] = f"DG{count:03d}"
                pending.extend(neighbors[current] & unassigned)
    return assigned


def write_csv(path: Path, header: tuple[str, ...], rows) -> None:
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def write_results(root: Path, out: Path, readonly: Path, records, matches, opportunities) -> None:
    group_ids = candidate_groups(matches)
    by_method = Counter((pair.relation, pair.method) for pair in matches)
    by_location = Counter((*sorted((pair.first.location, pair.second.location)), pair.method) for pair in matches)
    cells = sorted({locations[:2] for locations in opportunities})
    write_csv(out / "pair_counts.csv", ("left", "right", "sha256_pairs_tested", "full_phash_pairs_tested", "sha256_matches", "full_phash_candidates", "crop_probe_only"), (
        (a, b, opportunities[a, b, "sha256_pairs_tested"], opportunities[a, b, "full_phash_pairs_tested"],
         by_location[a, b, "sha256"], by_location[a, b, "full_phash"], by_location[a, b, "crop_probe"])
        for a, b in cells
    ))
    write_csv(out / "matches.csv", ("group_candidate", "relation", "method", "full_hamming", "crop_hamming", "id_a", "source_a", "split_a", "path_a", "id_b", "source_b", "split_b", "path_b", "review_decision"), (
        (group_ids[pair.first.key], pair.relation, pair.method, pair.full, pair.crop,
         pair.first.key, pair.first.source, pair.first.split, pair.first.path.relative_to(root).as_posix(),
         pair.second.key, pair.second.source, pair.second.split, pair.second.path.relative_to(root).as_posix(), "")
        for pair in matches
    ))
    write_csv(out / "image_hashes.csv", ("id", "source", "source_split", "path", "sha256", "full_phash64", "central_phash64", "group_candidate", "error"), (
        (item.key, item.source, item.split, item.path.relative_to(root).as_posix(), item.sha256,
         f"{item.full_hash:016x}" if item.full_hash is not None else "",
         f"{item.crop_hash:016x}" if item.crop_hash is not None else "",
         group_ids.get(item.key, ""), item.error)
        for item in records
    ))
    counts = Counter(item.location for item in records)
    summary = {
        "images": len(records),
        "full_phash_images": sum(item.full_hash is not None for item in records),
        "center_phash_images": sum(item.crop_hash is not None for item in records),
        "images_by_source_and_split": dict(sorted(counts.items())),
        "sha256_pairs_tested": sum(value for (*_, kind), value in opportunities.items() if kind == "sha256_pairs_tested"),
        "full_phash_pairs_tested": sum(value for (*_, kind), value in opportunities.items() if kind == "full_phash_pairs_tested"),
        "pair_matches": {method: sum(pair.method == method for pair in matches) for method in ("sha256", "full_phash", "crop_probe")},
        "full_phash_candidates_le_6": sum(pair.method == "full_phash" and pair.full <= 6 for pair in matches),
        "candidate_components": len(set(group_ids.values())),
        "images_in_candidate_components": len(group_ids),
        "full_phash_max_hamming": FULL_LIMIT,
        "crop_probe_max_hamming": CROP_LIMIT,
        "crop_margin_per_side": CROP_MARGIN,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Đối chiếu ảnh trùng và gần trùng giữa ba nguồn", "",
        f"Đã tính SHA-256 cho **{len(records)} ảnh** và so **{summary['sha256_pairs_tested']:,} cặp**. "
        f"Có {summary['full_phash_images']} ảnh tính được pHash chuẩn, tương ứng {summary['full_phash_pairs_tested']:,} cặp kiểm tra.", "",
        "Ảnh public được tìm theo thư mục split của YAML trong bản export. `unsplit` dành cho batch PS MART chưa chia tập.", "",
        "| Nguồn và split | Số ảnh |", "|---|---:|", *[f"| {key} | {n} |" for key, n in sorted(counts.items())], "",
        "| Phạm vi | Trùng byte SHA-256 | pHash toàn ảnh | Thử cắt viền bổ sung |",
        "|---|---:|---:|---:|",
    ]
    for relation, label in (("within_split", "Cùng nguồn, cùng split"), ("between_splits", "Cùng nguồn, khác split"), ("between_sources", "Khác nguồn, mọi split")):
        lines.append(f"| {label} | {by_method[relation, 'sha256']} | {by_method[relation, 'full_phash']} | {by_method[relation, 'crop_probe']} |")
    lines.extend([
        "", f"pHash 64 bit áp dụng hướng EXIF trong bản đọc, dùng khoảng cách Hamming ≤{FULL_LIMIT} trên toàn ảnh. "
        f"Có {summary['full_phash_candidates_le_6']} cặp toàn ảnh đạt ngưỡng chặt hơn ≤6. "
        f"Phép thử bổ sung cắt {CROP_MARGIN:.0%} mỗi cạnh và lấy khoảng cách nhỏ nhất trong ba so sánh có ảnh cắt. "
        f"Chỉ đưa vào cột bổ sung nếu Hamming ≤{CROP_LIMIT} và cặp chưa đạt theo toàn ảnh.", "",
        f"Có {summary['candidate_components']} nhóm ứng viên nối từ các cặp, gồm {len(group_ids)} ảnh. "
        "ID nhóm dùng để rà thủ công. Ảnh cùng nhóm chưa được xác nhận cùng cảnh, cùng phiên chụp hoặc cùng trạng thái hàng. "
        "Cần duyệt trực quan trước khi gán nhóm độc lập và quyết định chia tập. pHash có thể bỏ sót ảnh đổi góc hoặc crop lớn.", "",
        "- [Bảng kiểm theo cặp nguồn và split](pair_counts.csv)",
        "- [Danh sách cặp cần rà](matches.csv)",
        "- [Hash của từng ảnh](image_hashes.csv)",
        "- [Số liệu máy đọc](summary.json)", "",
        "## Mở các cặp để rà", "",
    ])
    if not matches:
        lines.append("Không có cặp nào đạt ngưỡng của lần kiểm tra.")
    ordered = sorted(matches, key=lambda item: (item.relation == "within_split", item.method != "sha256", item.full if item.full is not None else -1))
    for pair in ordered:
        a, b = pair.first, pair.second
        a_link, b_link = (Path(os.path.relpath(item.path, readonly)).as_posix() for item in (a, b))
        lines.append(f"- {group_ids[a.key]} · {pair.method} · [{a.key} {a.location}](<{a_link}>) và [{b.key} {b.location}](<{b_link}>)")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    root = configure()
    records = read_images(root)
    matches, opportunities = compare(records)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = project_path(root, f"outputs/audits/duplicate_check_{timestamp}_{uuid4().hex[:6]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="duplicate_check_", dir=project_path(root, ".cache/tmp")) as scratch:
        staged = Path(scratch) / "report"
        staged.mkdir()
        write_results(root, staged, out, records, matches, opportunities)
        staged.rename(out)
    print((out / "summary.json").read_text(encoding="utf-8"))
    print(f"Report: {out / 'report.md'}")


if __name__ == "__main__":
    main()
