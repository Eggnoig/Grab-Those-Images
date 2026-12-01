#!/usr/bin/env python3

import argparse
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import portrait
from PyPDF2 import PdfReader, PdfWriter

IMAGE_EXTS = (".jpg", ".jpeg", ".png")
STATE_FILE = ".manga_pdf_state"

MAX_WIDTH = 1600
JPEG_QUALITY = 85


def numeric_key(name: str):
    # Natural sort for chapter names with numbers.
    out, buf = [], ""
    for c in name:
        if c.isdigit():
            buf += c
        else:
            if buf:
                out.append(int(buf))
                buf = ""
            out.append(c)
    if buf:
        out.append(int(buf))
    return out


def load_state(base: Path):
    # Track last merged chapter to allow incremental builds.
    f = base / STATE_FILE
    return f.read_text().strip() if f.exists() else None


def save_state(base: Path, chapter: str):
    # Persist latest processed chapter.
    (base / STATE_FILE).write_text(chapter)


def resize_image(path: Path):
    # Downscale oversized pages for smaller PDFs.
    img = Image.open(path).convert("RGB")
    if img.width > MAX_WIDTH:
        r = MAX_WIDTH / img.width
        img = img.resize((MAX_WIDTH, int(img.height * r)), Image.LANCZOS)
    return img


def build_chapter_pdf(chapter_dir: Path, tmp_pdf: Path):
    # Render a single chapter into a temporary PDF.
    c = canvas.Canvas(str(tmp_pdf))
    page_count = 0

    images = sorted(
        [p for p in chapter_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS],
        key=lambda p: numeric_key(p.name),
    )

    for img_path in images:
        img = resize_image(img_path)
        w, h = img.size
        c.setPageSize(portrait((w, h)))
        c.drawInlineImage(img, 0, 0, w, h)
        c.showPage()
        page_count += 1

    c.save()
    return page_count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="Manga base folder")
    ap.add_argument("--name", help="Output PDF name (no .pdf)")
    ap.add_argument("--rebuild", action="store_true", help="Ignore previous state")
    args = ap.parse_args()

    base = Path(args.folder).expanduser().resolve()
    if not base.is_dir():
        raise SystemExit("Invalid manga folder")

    out_name = args.name if args.name else base.name
    output_pdf = base / f"{out_name}.pdf"

    last_done = None if args.rebuild else load_state(base)

    chapters = sorted(
        [p for p in base.iterdir() if p.is_dir()],
        key=lambda p: numeric_key(p.name),
    )

    writer = PdfWriter()
    current_page = 0

    if output_pdf.exists() and not args.rebuild:
        # Append new chapters to the existing PDF.
        reader = PdfReader(output_pdf)
        for p in reader.pages:
            writer.add_page(p)
        current_page = len(reader.pages)

    for chapter in chapters:
        if last_done and numeric_key(chapter.name) <= numeric_key(last_done):
            # Skip chapters already merged in previous runs.
            continue

        print(f"Adding {chapter.name}")

        tmp = base / f".{chapter.name}.tmp.pdf"
        pages = build_chapter_pdf(chapter, tmp)
        if pages == 0:
            tmp.unlink()
            print(f"Skipping {chapter.name}: no supported images")
            continue

        reader = PdfReader(tmp)
        for p in reader.pages:
            writer.add_page(p)

        writer.add_outline_item(chapter.name, current_page)
        current_page += pages

        tmp.unlink()
        save_state(base, chapter.name)

    if current_page == 0:
        print("Nothing new to add")
        return

    with open(output_pdf, "wb") as f:
        writer.write(f)

    print(f"✔ PDF updated: {output_pdf}")


if __name__ == "__main__":
    main()
