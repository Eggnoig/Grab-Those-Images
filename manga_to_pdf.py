#!/usr/bin/env python3
"""Preview and export manga pages as PDF or CBZ."""

import argparse
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG
from zipfile import ZipFile

from PIL import Image

from ImageLabeler import chapter_folders, natural_key, page_labels
from image_dimensions import add_dimension_arguments, read_dimension_limits
from output_files import temporary_output


IMAGE_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
IMAGE_SUFFIXES = set(IMAGE_EXTENSIONS.values()) | {".jpeg"}
STATE_FILE = ".manga_pdf_state"
LAST_CHAPTER = "/MangaLastChapter"
SOURCE_ID = "/MangaSourceId"
MAX_WIDTH = 1600


@dataclass(frozen=True)
class Page:
    path: Path
    size: tuple[int, int]
    extension: str


def scan_pages(base):
    pages = []
    empty_count = 0
    first_empty = None
    for folder in [base, *chapter_folders(base)]:
        if folder != base and folder.name.startswith("."):
            continue
        for path in sorted(folder.iterdir(), key=natural_key):
            if path.suffix.casefold() not in IMAGE_SUFFIXES:
                continue
            try:
                info = path.stat()
                if not S_ISREG(info.st_mode):
                    continue
                if info.st_size == 0:
                    empty_count += 1
                    if first_empty is None:
                        first_empty = path.relative_to(base)
                    continue
                with Image.open(path) as image:
                    extension = IMAGE_EXTENSIONS.get(image.format)
                    if extension is None:
                        print(f"[SKIP] {path.relative_to(base)}: unsupported image format")
                        continue
                    image.load()
                    pages.append(Page(path, image.size, extension))
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                print(f"[SKIP] {path.relative_to(base)}: could not decode image ({error})")
    if empty_count:
        print(f"[SKIP] Found {empty_count} empty (0-byte) image file(s), including {first_empty}.")
    if not pages:
        if empty_count:
            raise ValueError("No readable images. Restore or re-download the original images and try again.")
        raise ValueError("No readable JPEG, PNG, or WebP images found in the selected folder.")
    return pages


def select_pages(base, pages, limits, common_size, preview):
    counts = Counter(page.size for page in pages)
    if preview:
        print("Image sizes found:")
        for (width, height), count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
            print(f"  {width} x {height} px: {count} page(s)")

    standard = None
    if common_size and counts:
        ranked = counts.most_common(2)
        if len(ranked) == 2 and ranked[0][1] == ranked[1][1]:
            raise ValueError("No unique most common image size. Preview the sizes and enter limits.")
        standard = ranked[0][0]
        print(f"Most common size: {standard[0]} x {standard[1]} px")

    groups = defaultdict(list)
    for page in pages:
        if (standard is None or page.size == standard) and limits.matches(*page.size):
            groups[page.path.parent].append(page)
        else:
            width, height = page.size
            print(f"[SKIP] {page.path.relative_to(base)}: {width} x {height} px")
    selected = sum(len(group) for group in groups.values())
    print(f"Selected {selected} of {len(pages)} readable page(s).")
    return groups


def build_cbz(output, groups):
    chapters = [(folder, [page.path for page in pages]) for folder, pages in groups.items()]
    extensions = {page.path: page.extension for pages in groups.values() for page in pages}
    with temporary_output(output) as temporary, ZipFile(temporary, "w") as archive:
        for path, chapter, number in page_labels(chapters):
            # Readers that sort archive names still see the original page order.
            archive.write(path, arcname=f"{number}_CH{chapter}{extensions[path]}")
    print(f"CBZ created: {output}")


def last_pdf_chapter(reader, output, source_id, *, allow_legacy):
    metadata = reader.metadata or {}
    if metadata.get(SOURCE_ID, source_id if allow_legacy else "") != source_id:
        return ""
    if LAST_CHAPTER in metadata:
        return metadata[LAST_CHAPTER]

    # Older builds stored progress separately and included chapter bookmarks.
    for bookmark in reversed(reader.outline):
        if not isinstance(bookmark, list):
            return bookmark.title
    legacy_state = output.parent / STATE_FILE
    if output.stem == output.parent.name and legacy_state.is_file():
        return legacy_state.read_text().strip()
    return ""


def build_pdf(output, groups, incremental, *, source):
    from io import BytesIO

    from PyPDF2 import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas

    writer = PdfWriter()
    # Identify the source for append without putting the local folder path in the PDF.
    source_id = sha256(os.fsencode(os.path.normcase(source))).hexdigest()
    last_done = ""
    last_chapter = ""
    if incremental and output.is_file():
        existing = PdfReader(output)
        last_done = last_pdf_chapter(existing, output, source_id, allow_legacy=output.parent == source)
        if last_done:
            writer.append(existing)

    for folder, pages in groups.items():
        if last_done and natural_key(folder) <= natural_key(Path(last_done)):
            continue
        print(f"Adding {folder.name} ({len(pages)} page(s))")
        with BytesIO() as chapter_pdf:
            chapter = canvas.Canvas(chapter_pdf)
            for page in pages:
                with Image.open(page.path) as source, source.convert("RGB") as image:
                    if image.width > MAX_WIDTH:
                        height = max(1, image.height * MAX_WIDTH // image.width)
                        image.thumbnail((MAX_WIDTH, height), Image.Resampling.LANCZOS)
                    width, height = image.size
                    chapter.setPageSize((width, height))
                    chapter.drawInlineImage(image, 0, 0, width, height)
                    chapter.showPage()
            chapter.save()
            chapter_pdf.seek(0)
            writer.append(PdfReader(chapter_pdf), outline_item=folder.name)
        last_chapter = folder.name

    if not last_chapter:
        print("No new chapters to add.")
        return

    writer.add_metadata({
        LAST_CHAPTER: last_chapter if incremental else "",
        SOURCE_ID: source_id,
    })
    with temporary_output(output) as temporary, temporary.open("wb") as handle:
        writer.write(handle)
    print(f"PDF created: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", help="Folder of images or chapter subfolders")
    parser.add_argument("--output-dir", type=Path, help="Folder where the PDF or CBZ is saved")
    parser.add_argument("--name", help="Output filename (extension optional)")
    parser.add_argument("--format", choices=("pdf", "cbz"), default="pdf")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild the entire PDF")
    parser.add_argument("--preview", action="store_true", help="Report sizes and selected pages")
    parser.add_argument("--common-size", action="store_true", help="Keep the most common exact size")
    add_dimension_arguments(parser)
    args = parser.parse_args()
    limits = read_dimension_limits(parser, args)
    if args.common_size and limits.active:
        parser.error("Choose either --common-size or explicit dimension limits.")

    base = Path(args.folder).expanduser().resolve()
    if not base.is_dir():
        parser.error("Select an existing manga folder.")
    output_dir = base
    if args.output_dir is not None and not args.preview:
        output_dir = args.output_dir.expanduser().resolve()
        if not output_dir.is_dir():
            parser.error("Select an existing output folder.")
    suffix = f".{args.format}"
    name = args.name if args.name is not None else base.name or "manga"
    if args.name is not None and name.lower().endswith(suffix):
        name = name[:-len(suffix)]
    if not name.strip(" .") or any(character in name for character in '/\\:*?"<>|'):
        parser.error("Enter an output filename without a folder path.")
    output = output_dir / f"{name}{suffix}"

    try:
        pages = scan_pages(base)
        groups = select_pages(base, pages, limits, args.common_size, args.preview)
        if args.preview:
            return
        if not groups:
            raise ValueError("No pages matched. Check the folder and image size settings.")
        if args.format == "cbz":
            build_cbz(output, groups)
        else:
            incremental = not (args.rebuild or args.common_size or limits.active or base in groups)
            build_pdf(output, groups, incremental, source=base)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
