#!/usr/bin/env python3
import shlex
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
# Use the current interpreter (venv-friendly) when launching scripts.
PYTHON = sys.executable


def prompt(text, default=None):
    # Simple input helper with optional default.
    suffix = f" [{default}]" if default else ""
    value = input(f"{text}{suffix}: ").strip()
    return value or default


def prompt_yes_no(text, default=False):
    # Consistent yes/no prompt with a default.
    default_str = "y" if default else "n"
    value = input(f"{text} [y/n] (default {default_str}): ").strip().lower()
    if not value:
        return default
    return value in {"y", "yes"}


def run_cmd(args):
    # Run a subprocess and surface non-zero exit codes.
    pretty = " ".join(shlex.quote(a) for a in args)
    print(f"\nRunning: {pretty}\n")
    result = subprocess.run(args)
    if result.returncode != 0:
        print(f"\nCommand failed (exit {result.returncode}).")


def run_scraper():
    # Collect scrape options and invoke scraper.py.
    index_url = prompt("Index URL (series page)")
    if not index_url:
        print("Index URL is required.")
        return

    args = [PYTHON, str(ROOT / "scraper.py"), index_url]

    if prompt_yes_no("Extract URLs only (no downloads)?", default=False):
        args.append("--extract-only")

    retry = prompt("Retry chapter(s) (e.g., 12 or 12-15,18). Leave blank to skip")
    if retry:
        args.extend(["--retry-chapter", retry])

    if prompt_yes_no("Use requests for index fetch?", default=False):
        args.append("--use-requests")

    run_cmd(args)


def run_cdn_downloader():
    # Point at a folder with chapter_*.txt files.
    folder = prompt("Root folder containing chapter_*.txt files")
    if not folder:
        print("Folder is required.")
        return
    args = [PYTHON, str(ROOT / "cdn_downloader.py"), "--folder", folder]
    run_cmd(args)


def run_manga_to_pdf():
    # Convert a chapter folder into a single PDF.
    folder = prompt("Manga base folder (chapters inside)")
    if not folder:
        print("Folder is required.")
        return

    name = prompt("Output PDF name (no .pdf). Leave blank to use folder name")
    rebuild = prompt_yes_no("Rebuild from scratch (ignore previous state)?", default=False)

    args = [PYTHON, str(ROOT / "manga_to_pdf.py"), folder]
    if name:
        args.extend(["--name", name])
    if rebuild:
        args.append("--rebuild")

    run_cmd(args)


def main():
    actions = {
        "1": ("Scrape chapters", run_scraper),
        "2": ("CDN downloader (from chapter_*.txt)", run_cdn_downloader),
        "3": ("Manga to PDF", run_manga_to_pdf),
        "4": ("Exit", None),
    }

    while True:
        print("\nGrab-Those-Images TUI")
        for key, (label, _) in actions.items():
            print(f"{key}) {label}")

        choice = input("Select an option: ").strip()
        action = actions.get(choice)
        if not action:
            print("Invalid option.")
            continue
        if action[1] is None:
            return
        action[1]()


if __name__ == "__main__":
    main()
