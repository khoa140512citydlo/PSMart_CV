"""Render local photo thumbnails and full filenames for visual dataset review."""

from pathlib import Path


COLUMNS = 5
ROWS_PER_PAGE = 4
CARD_WIDTH = 344
THUMBNAIL_HEIGHT = 245
PADDING = 11
GUTTER = 16
MARGIN = 24
HEADER_HEIGHT = 69
CAPTION_LINE_HEIGHT = 19


def _wrap_filename(filename, draw, font, width):
    lines = []
    current = ""
    for character in filename:
        if current and draw.textlength(current + character, font=font) > width:
            lines.append(current)
            current = ""
        current += character
    if current:
        lines.append(current)
    return lines


def write_contact_sheets(
    items: list[tuple[str, Path, str]], output_dir: Path, *, title: str = "PS MART | Contact sheet",
) -> list[Path]:
    """Write the readable (review ID, path, filename) entries into numbered JPEG sheets."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    output_dir.mkdir(parents=True, exist_ok=True)
    page_size = COLUMNS * ROWS_PER_PAGE
    page_count = (len(items) + page_size - 1) // page_size
    title_font = ImageFont.load_default(size=28)
    number_font = ImageFont.load_default(size=17)
    name_font = ImageFont.load_default(size=14)
    thumb_width = CARD_WIDTH - 2 * PADDING
    sheet_width = 2 * MARGIN + COLUMNS * CARD_WIDTH + (COLUMNS - 1) * GUTTER
    paths = []

    for start in range(0, len(items), page_size):
        page = items[start : start + page_size]
        page_number = start // page_size + 1
        with Image.new("RGB", (1, 1)) as measurement:
            measure = ImageDraw.Draw(measurement)
            captions = [_wrap_filename(filename, measure, name_font, thumb_width) for _, _, filename in page]
        caption_height = CAPTION_LINE_HEIGHT * max(len(lines) for lines in captions)
        card_height = 3 * PADDING + THUMBNAIL_HEIGHT + 23 + caption_height
        row_count = (len(page) + COLUMNS - 1) // COLUMNS
        sheet_height = HEADER_HEIGHT + row_count * card_height + (row_count - 1) * GUTTER + MARGIN

        target = output_dir / f"contact_sheet_{page_number:02d}.jpg"
        with Image.new("RGB", (sheet_width, sheet_height), "#f2f4f7") as sheet:
            draw = ImageDraw.Draw(sheet)
            draw.text((MARGIN, 17), title, fill="#152234", font=title_font)
            draw.text(
                (sheet_width - MARGIN, 23),
                f"Trang {page_number}/{page_count}  |  {start + 1}-{start + len(page)} / {len(items)}",
                fill="#36465a", font=number_font, anchor="ra",
            )

            for index, ((review_id, image_path, _), caption) in enumerate(zip(page, captions, strict=True)):
                row, column = divmod(index, COLUMNS)
                x = MARGIN + column * (CARD_WIDTH + GUTTER)
                y = HEADER_HEIGHT + row * (card_height + GUTTER)
                draw.rectangle((x, y, x + CARD_WIDTH - 1, y + card_height - 1), fill="white", outline="#ccd4df")
                thumb_x, thumb_y = x + PADDING, y + PADDING
                draw.rectangle((thumb_x, thumb_y, thumb_x + thumb_width - 1, thumb_y + THUMBNAIL_HEIGHT - 1), fill="#e6eaf0")

                with Image.open(image_path) as source, ImageOps.exif_transpose(source) as oriented:
                    with oriented.convert("RGB") as thumb:
                        thumb.thumbnail((thumb_width, THUMBNAIL_HEIGHT), Image.Resampling.LANCZOS)
                        center_x = thumb_x + (thumb_width - thumb.width) // 2
                        center_y = thumb_y + (THUMBNAIL_HEIGHT - thumb.height) // 2
                        sheet.paste(thumb, (center_x, center_y))

                text_y = thumb_y + THUMBNAIL_HEIGHT + 7
                draw.text((thumb_x, text_y), f"#{review_id}", fill="#13365a", font=number_font)
                for line_number, line in enumerate(caption):
                    draw.text((thumb_x, text_y + 23 + CAPTION_LINE_HEIGHT * line_number), line, fill="#27374c", font=name_font)

            with target.open("xb") as output:
                sheet.save(output, format="JPEG", quality=92, optimize=True)
        paths.append(target)

    return paths
