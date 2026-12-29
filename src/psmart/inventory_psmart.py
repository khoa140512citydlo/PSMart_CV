"""Inventory one PS MART import batch without editing raw files or assigning splits."""

import argparse
import csv
import hashlib
import re
import stat
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from itertools import combinations
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .bootstrap import configure, project_path


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".heif", ".avif", ".jfif"}
PHASH_LIMIT = 10  # Review candidates only, based on a 64-bit pHash.


@dataclass
class Photo:
    path: Path
    sha256: str
    number: str = ""
    format: str = ""
    size: tuple[int, int] | None = None
    orientation: int | None = None
    has_capture_time: bool = False
    display_size: tuple[int, int] | None = None
    phash: int | None = None
    error: str = ""
    confirmed_image: bool = False

    @property
    def readable(self) -> bool:
        return self.phash is not None


def raw_files(directory: Path) -> list[Path]:
    files = []
    for path in directory.rglob("*"):
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise RuntimeError(f"Unexpected redirected path in raw data: {path}")
        if path.is_file():
            files.append(path)
    return sorted(files, key=lambda path: path.relative_to(directory).as_posix())


def inspect_photo(path: Path) -> Photo:
    from PIL import Image, ImageOps
    import imagehash

    with path.open("rb") as file:
        photo = Photo(path, hashlib.file_digest(file, "sha256").hexdigest())
    try:
        with Image.open(path) as image:
            photo.confirmed_image = True
            photo.format = image.format or "unknown"
            photo.size = image.size
            image.verify()
        with Image.open(path) as image:
            image.load()
            exif = image.getexif()
            photo.orientation = exif.get(274)
            photo.has_capture_time = bool(exif.get_ifd(34665).get(36867) or exif.get(306))
            with ImageOps.exif_transpose(image) as displayed:
                photo.display_size = displayed.size
                photo.phash = int(str(imagehash.phash(displayed)), 16)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        photo.error = f"{type(error).__name__}: {error}"
    return photo


def find_candidates(photos: list[Photo]) -> tuple[list[list[Photo]], list[tuple[Photo, Photo, int]], list[list[str]], list[tuple[Photo, Photo, int]]]:
    by_hash = defaultdict(list)
    neighbors = defaultdict(set)
    pairs = []
    ranked_pairs = []
    for photo in photos:
        by_hash[photo.sha256].append(photo)
    for first, second in combinations((photo for photo in photos if photo.readable), 2):
        if first.sha256 == second.sha256:
            continue
        distance = (first.phash ^ second.phash).bit_count()
        ranked_pairs.append((first, second, distance))
        if distance <= PHASH_LIMIT:
            pairs.append((first, second, distance))
            neighbors[first.number].add(second.number)
            neighbors[second.number].add(first.number)
    groups = []
    unvisited = set(neighbors)
    while unvisited:
        connected = set()
        pending = [min(unvisited)]
        while pending:
            member = pending.pop()
            if member in unvisited:
                unvisited.remove(member)
                connected.add(member)
                pending.extend(neighbors[member] & unvisited)
        groups.append(sorted(connected))
    closest = sorted(ranked_pairs, key=lambda pair: (pair[2], pair[0].number, pair[1].number))[:6]
    return [group for group in by_hash.values() if len(group) > 1], pairs, groups, closest


def compare_other_sources(root: Path, batch_dir: Path, photos: list[Photo]) -> tuple[Counter, list[tuple[str, str, str, int]]]:
    """Compare candidates from this batch with currently extracted raw images."""
    others_root = project_path(root, "data/raw")
    counts = Counter()
    matches = []
    for path in raw_files(others_root):
        if path.is_relative_to(batch_dir) or path.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        other = inspect_photo(path)
        source = path.relative_to(others_root).parts
        source_name = "/".join(source[:2])
        counts[source_name, "files"] += 1
        counts[source_name, "readable"] += other.readable
        for photo in photos:
            if photo.sha256 == other.sha256:
                matches.append((photo.number, path.relative_to(root).as_posix(), "SHA-256", 0))
            elif photo.readable and other.readable:
                distance = (photo.phash ^ other.phash).bit_count()
                if distance <= PHASH_LIMIT:
                    matches.append((photo.number, path.relative_to(root).as_posix(), "pHash", distance))
    return counts, matches


def write_manifest(path: Path, template: Path, root: Path, batch: str, photos: list[Photo], exact, groups) -> None:
    with template.open(encoding="utf-8-sig", newline="") as file:
        fields = next(csv.reader(file))
    fields = list(dict.fromkeys([*fields, "import_batch", "review_id"]))
    exact_ids = {photo.number: f"EX-{i:02}" for i, items in enumerate(exact, 1) for photo in items}
    near_ids = {item: f"ND-{i:02}" for i, items in enumerate(groups, 1) for item in items}
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for photo in photos:
            relative = photo.path.relative_to(root).as_posix()
            notes = []
            if photo.error:
                notes.append("read_error: " + photo.error)
            if photo.orientation not in (None, 1):
                notes.append(f"exif_orientation={photo.orientation}")
            if photo.number in exact_ids:
                notes.append(f"exact_duplicate={exact_ids[photo.number]}")
            if photo.number in near_ids:
                notes.append(f"near_duplicate_candidate={near_ids[photo.number]}")
            width, height = photo.display_size or photo.size or (None, None)
            writer.writerow({
                "image_id": "psmart_" + hashlib.sha256(relative.encode()).hexdigest()[:24],
                "source": "psmart", "import_batch": batch, "review_id": photo.number,
                "original_filename": photo.path.name, "relative_image_path": relative,
                "sha256": photo.sha256, "perceptual_hash": f"{photo.phash:016x}" if photo.readable else "",
                "label_status": "unlabeled", "width": width, "height": height, "notes": "; ".join(notes),
            })


def batch_digest(batch_dir: Path, files: list[Photo]) -> str:
    lines = [f"{photo.path.relative_to(batch_dir).as_posix()}\t{photo.sha256}" for photo in files]
    return hashlib.sha256(("\n".join(lines) + "\n").encode("utf-8")).hexdigest()


def write_report(path: Path, batch_dir: Path, manifest_link: str, files, photos, non_images, sheets, exact, pairs, groups, closest, counts, matches):
    readable = [p for p in photos if p.readable]
    formats = Counter(p.format for p in readable)
    sizes = Counter(p.size for p in readable)
    corrected = [p for p in readable if p.orientation in range(2, 9)]
    odd_exif = [p for p in readable if p.orientation not in (None, 1, *range(2, 9))]
    direct = sum(p.path.parent == batch_dir for p in photos)
    lines = [
        f"# Kiểm kê PS MART · {batch_dir.name}", "",
        f"Thư mục kiểm tra `{batch_dir}` có {len(files)} tệp. Có **{len(photos)} ảnh** hoặc tệp mang đuôi ảnh, "
        f"gồm {direct} tệp trực tiếp và {len(photos) - direct} tệp trong thư mục con. "
        f"**{len(readable)}/{len(photos)}** ảnh đọc được qua cả xác minh và giải mã pixel.", "",
        f"Định dạng đọc được: {', '.join(f'{n} {name}' for name, n in sorted(formats.items())) or 'không có' }.",
        f"Hướng EXIF: {sum(p.orientation is None for p in readable)} ảnh không có tag Orientation; "
        f"{sum(p.orientation == 1 for p in readable)} ảnh có tag hướng chuẩn; {len(corrected)} ảnh cần hiệu chỉnh "
        f"khi hiển thị; {len(odd_exif)} ảnh có giá trị ngoài chuẩn. "
        "Thumbnail áp dụng EXIF trên bản đọc trong bộ nhớ. Hướng cảnh thực tế vẫn cần nhìn ảnh.",
        f"Thời gian chụp EXIF: {sum(p.has_capture_time for p in readable)}/{len(readable)} ảnh có DateTimeOriginal hoặc DateTime.", "",
        "| Kích thước pixel gốc (rộng × cao) | Số ảnh |", "|---|---:|",
        *[f"| {w} × {h} | {n} |" for (w, h), n in sorted(sizes.items())], "",
        f"Tệp không phải ảnh: {len(non_images)}. Lỗi đọc ảnh: {len(photos) - len(readable)}.", "",
    ]
    for photo in non_images:
        lines.append(f"- Tệp ngoài danh mục ảnh: `{photo.path.relative_to(batch_dir).as_posix()}`.")
    for photo in photos:
        if not photo.readable or photo in corrected or photo in odd_exif:
            lines.append(f"- {photo.number} `{photo.path.name}` · {photo.error or f'EXIF {photo.orientation}, {photo.size} → {photo.display_size}'}.")
    lines.extend(["", "## Ảnh trùng và ứng viên gần trùng", "",
                  f"Trong batch có **{len(exact)} nhóm trùng byte** theo SHA-256 và **{len(pairs)} cặp nghi gần trùng** "
                  f"theo pHash 64 bit (Hamming ≤ {PHASH_LIMIT}), nối thành **{len(groups)} nhóm ứng viên**.", ""])
    for index, group in enumerate(exact, 1):
        lines.append(f"- EX-{index:02} · {', '.join(photo.number for photo in group)} · SHA-256 `{group[0].sha256}`")
    for index, group in enumerate(groups, 1):
        lines.append(f"- ND-{index:02} · {', '.join(group)}")
    if pairs:
        lines.extend(["", "Bảng liệt kê các cặp đạt ngưỡng. Cần nhìn ảnh để xác nhận chúng có cùng cảnh hay không.", "",
                      "| Ảnh A | Ảnh B | Khoảng cách pHash |", "|---|---|---:|",
                      *[f"| {a.number} | {b.number} | {distance} |" for a, b, distance in pairs]])
    elif closest:
        lines.extend(["", "Các cặp dưới đây có khoảng cách nhỏ nhất trong batch. Chúng vượt ngưỡng và chỉ là gợi ý rà bằng mắt.", "",
                      "| Ảnh A | Ảnh B | Khoảng cách pHash |", "|---|---|---:|",
                      *[f"| {a.number} | {b.number} | {distance} |" for a, b, distance in closest]])
    lines.extend(["", "So với ảnh raw đã giải nén của các nguồn hoặc batch khác, trên mọi thư mục split hiện có:", ""])
    for source in sorted({name for name, _ in counts}):
        lines.append(f"- `{source}`: {counts[source, 'readable']}/{counts[source, 'files']} ảnh đọc được.")
    lines.append(f"- Kết quả liên nguồn: {sum(method == 'SHA-256' for _, _, method, _ in matches)} cặp trùng byte, "
                 f"{sum(method == 'pHash' for _, _, method, _ in matches)} cặp nghi gần trùng.")
    for number, other, method, distance in matches:
        lines.append(f"  - {number} ↔ `{other}` · {method}{f' = {distance}' if method == 'pHash' else ''}.")
    lines.extend(["", "## Danh mục và contact sheet", "", f"- [Manifest]({manifest_link})"])
    lines.extend(f"- [Contact sheet {i}]({sheet.name})" for i, sheet in enumerate(sheets, 1))
    lines.extend([
        "", "Dùng số ở mỗi ô để tra `review_id`. `import_batch` là mã đợt nhập. "
        "Các trường kệ, buổi chụp, nhóm và split đang để trống. `unlabeled` nghĩa là chưa gán nhãn, và `box_count` chưa được đo.",
        "", f"Dấu vân tay toàn batch (danh sách đường dẫn tương đối và SHA-256 của từng tệp): `{batch_digest(batch_dir, files)}`.",
        "", "## Thông tin cần xác nhận trước khi gán nhãn", "",
        "1. Ghép `review_id` với mã kệ hoặc khu vực kệ. Ghi riêng nếu một ảnh có nhiều kệ hoặc khó xác định.",
        "2. Cho biết nhóm ảnh cùng buổi chụp hoặc cùng video và những lần đổi bố trí, nếu biết. Có thể để trống thông tin chưa xác định.",
        "3. Rà các nhóm nghi gần trùng, các ảnh khó quan sát và ranh giới vùng kệ cần gán nhãn. "
        "Xác nhận quy tắc với khe tự nhiên, hàng lùi sâu và vùng bị che trước khi khoanh các vùng trống.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", help="Import folder name under data/raw/psmart, e.g. batch_001")
    args = parser.parse_args()
    if not re.fullmatch(r"batch_[0-9]+", args.batch):
        parser.error("Expected a folder name such as batch_001")
    root = configure()
    source = project_path(root, "data/raw/psmart")
    batch_dir = project_path(root, source / args.batch)
    if batch_dir != source / args.batch or not batch_dir.is_dir():
        parser.error(f"Raw batch directory not found or redirected: {batch_dir}")

    from .contact_sheet import write_contact_sheets

    files = [inspect_photo(path) for path in raw_files(batch_dir)]
    photos = [p for p in files if p.confirmed_image or p.path.suffix.lower() in IMAGE_SUFFIXES]
    non_images = [p for p in files if p not in photos]
    for index, photo in enumerate(photos, 1):
        photo.number = f"{index:03d}"
    exact, pairs, groups, closest = find_candidates(photos)
    counts, matches = compare_other_sources(root, batch_dir, photos)

    try:
        local_time = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
    except ZoneInfoNotFoundError:
        from datetime import timezone, timedelta
        local_time = datetime.now(timezone(timedelta(hours=7)))
    tag = f"psmart_{args.batch}_{local_time:%Y%m%dT%H%M%S%z}_{uuid4().hex[:6]}"
    out = project_path(root, Path("outputs/audits") / tag)
    manifest_dir = project_path(root, "data/manifests")
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest = project_path(root, manifest_dir / f"psmart_{args.batch}.csv")
    if manifest.exists():
        manifest = project_path(root, manifest_dir / f"{tag}.csv")
    template = project_path(root, "templates/image_manifest.csv")
    with tempfile.TemporaryDirectory(prefix="psmart_inventory_", dir=project_path(root, ".cache/tmp")) as stage:
        stage = Path(stage)
        stage_out = stage / "report"
        stage_out.mkdir()
        sheets = write_contact_sheets([
            (p.number, p.path, p.path.relative_to(batch_dir).as_posix()) for p in photos if p.readable
        ], stage_out)
        write_report(stage_out / "report.md", batch_dir, f"../../../data/manifests/{manifest.name}",
                     files, photos, non_images, sheets, exact, pairs, groups, closest, counts, matches)
        write_manifest(stage / "manifest.csv", template, root, args.batch, photos, exact, groups)
        out.parent.mkdir(parents=True, exist_ok=True)
        stage_out.rename(out)
        (stage / "manifest.csv").rename(manifest)
    print(f"Batch: {batch_dir}")
    print(f"Photos: {len(photos)}, readable: {sum(p.readable for p in photos)}, non-images: {len(non_images)}")
    print(f"Exact groups: {len(exact)}, candidate pairs: {len(pairs)}, candidate groups: {len(groups)}")
    print(f"Matches outside batch: {len(matches)}")
    print(f"Manifest: {manifest}")
    print(f"Report: {out / 'report.md'}")


if __name__ == "__main__":
    main()
