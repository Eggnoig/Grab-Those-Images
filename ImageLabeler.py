#!/usr/bin/env python3
"""Continuously number JPEG images across numerically ordered chapter folders."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import uuid
from pathlib import Path
from typing import Iterator, Sequence


JPEG_EXTENSIONS = {".jpg", ".jpeg"}


def natural_key(path: Path) -> tuple[list[tuple[int, int | str]], str]:
    """Return a key that sorts embedded numbers by value instead of as text."""
    parts = re.split(r"(\d+)", path.name.casefold())
    key = [(0, int(part)) if part.isdecimal() else (1, part) for part in parts]
    return key, path.name


def chapter_folders(
    main_folder: Path, excluded_folder: Path | None = None
) -> list[Path]:
    """Find and naturally sort immediate subfolders of the main folder."""
    return sorted(
        (
            item
            for item in main_folder.iterdir()
            if item.is_dir() and item != excluded_folder
        ),
        key=natural_key,
    )


def jpeg_images(folder: Path) -> list[Path]:
    """Find and naturally sort JPEG files directly inside one chapter."""
    return sorted(
        (
            item
            for item in folder.iterdir()
            if item.is_file() and item.suffix.casefold() in JPEG_EXTENSIONS
        ),
        key=natural_key,
    )


def page_labels(
    images_by_chapter: Sequence[tuple[Path, Sequence[Path]]],
) -> Iterator[tuple[Path, int, str]]:
    """Yield the chapter number and continuous, padded sequence for each image."""
    total = sum(len(images) for _, images in images_by_chapter)
    width = max(5, len(str(total)))

    number = 1
    for chapter_index, (chapter, images) in enumerate(images_by_chapter, start=1):
        chapter_match = re.search(r"\d+", chapter.name)
        chapter_number = int(chapter_match.group()) if chapter_match else chapter_index
        for image in images:
            yield image, chapter_number, f"{number:0{width}d}"
            number += 1


def build_rename_plan(
    main_folder: Path, excluded_folder: Path | None = None
) -> list[tuple[Path, Path]]:
    chapters = chapter_folders(main_folder, excluded_folder)
    images_by_chapter = [(chapter, jpeg_images(chapter)) for chapter in chapters]
    return [
        (image, image.with_name(f"CH{chapter}_{number}.jpg"))
        for image, chapter, number in page_labels(images_by_chapter)
    ]


def rename_safely(plan: list[tuple[Path, Path]]) -> None:
    """Use temporary names first so existing numbered files cannot collide."""
    sources = {source for source, _ in plan}
    destinations = [destination for _, destination in plan]

    if len(set(destinations)) != len(destinations):
        raise RuntimeError("The rename plan contains duplicate destination names.")

    for destination in destinations:
        if destination.exists() and destination not in sources:
            raise FileExistsError(
                f"Cannot overwrite unrelated file: {destination}"
            )

    staged: list[tuple[Path, Path, Path]] = []
    try:
        for source, destination in plan:
            temporary = source.with_name(f".__image_labeler_{uuid.uuid4().hex}.tmp")
            source.rename(temporary)
            staged.append((source, temporary, destination))

        for _, temporary, destination in staged:
            temporary.rename(destination)
    except Exception:
        # Restore temporary and already-finalized files after any failure.
        for source, temporary, destination in reversed(staged):
            if temporary.exists():
                temporary.rename(source)
            elif destination.exists():
                destination.rename(source)
        raise


def validate_copy_plan(plan: list[tuple[Path, Path]], copy_folder: Path) -> None:
    """Check all copy destinations before any images are renamed."""
    if copy_folder.exists() and not copy_folder.is_dir():
        raise NotADirectoryError(f"Copy destination is not a folder: {copy_folder}")

    for _, renamed_image in plan:
        copy_destination = copy_folder / renamed_image.name
        if copy_destination.exists():
            raise FileExistsError(
                f"Cannot overwrite an existing copied image: {copy_destination}"
            )


def copy_renamed_images(
    plan: list[tuple[Path, Path]], copy_folder: Path
) -> None:
    """Copy renamed images into one consolidated folder."""
    copy_folder.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    try:
        for _, renamed_image in plan:
            copy_destination = copy_folder / renamed_image.name
            shutil.copy2(renamed_image, copy_destination)
            copied.append(copy_destination)
    except Exception:
        # Remove only copies created by this run; leave pre-existing data alone.
        for copied_image in reversed(copied):
            copied_image.unlink(missing_ok=True)
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rename JPEGs with one continuous sequence across naturally sorted "
            "chapter folders."
        )
    )
    parser.add_argument("main_folder", type=Path, help="Folder containing chapters")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the planned names without changing any files",
    )
    parser.add_argument(
        "--copy-to",
        metavar="FOLDER",
        help=(
            "also copy all renamed images into this folder inside the main folder"
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    main_folder = args.main_folder.expanduser().resolve()

    if not main_folder.is_dir():
        print(f"Error: not a folder: {main_folder}", file=sys.stderr)
        return 2

    copy_folder: Path | None = None
    if args.copy_to:
        requested_copy_folder = Path(args.copy_to)
        if requested_copy_folder.is_absolute():
            print("Error: --copy-to must be a relative folder name.", file=sys.stderr)
            return 2
        copy_folder = (main_folder / requested_copy_folder).resolve()
        if copy_folder == main_folder or main_folder not in copy_folder.parents:
            print(
                "Error: --copy-to must remain inside the main folder.",
                file=sys.stderr,
            )
            return 2

    plan = build_rename_plan(main_folder, copy_folder)
    if not plan:
        print("No JPEG images found in the chapter folders.")
        return 0


    if copy_folder is not None:
        try:
            validate_copy_plan(plan, copy_folder)
        except (FileExistsError, NotADirectoryError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1

    for source, destination in plan:
        print(f"{source} -> {destination.name}")

    if copy_folder is not None:
        print(f"\nCopies to create in {copy_folder}:")
        for _, renamed_image in plan:
            print(f"{renamed_image} -> {copy_folder / renamed_image.name}")

    if args.dry_run:
        copy_summary = (
            f" and copied to {copy_folder}" if copy_folder is not None else ""
        )
        print(
            f"\nDry run: {len(plan)} image(s) would be renamed{copy_summary}."
        )
    else:
        rename_safely(plan)
        if copy_folder is not None:
            copy_renamed_images(plan, copy_folder)
            print(
                f"\nDone: renamed and copied {len(plan)} image(s) "
                f"to {copy_folder}."
            )
        else:
            print(f"\nDone: renamed {len(plan)} image(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
