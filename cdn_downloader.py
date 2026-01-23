#!/usr/bin/env python3
import os
import sys
import requests
from pathlib import Path
import argparse
from PIL import Image

# ---------- CLI ----------
parser = argparse.ArgumentParser(
    description="Automated CDN image downloader from chapter URL lists"
)
parser.add_argument(
    "--folder", "-f", required=True,
    help="Root folder containing chapter subfolders with chapter_*.txt files"
)
args = parser.parse_args()

root_folder = Path(args.folder)
if not root_folder.is_dir():
    # Fail fast if the provided root folder is invalid.
    print(f"❌ Folder does not exist: {root_folder}")
    sys.exit(1)

# ---------- Find all txt files ----------
txt_files = sorted(root_folder.rglob("chapter_*.txt"))
if not txt_files:
    # Nothing to download if URL lists are missing.
    print(f"❌ No chapter_*.txt files found under {root_folder}")
    sys.exit(1)

# ---------- WebP → JPG ----------
def convert_webp_to_jpg(webp_path: Path, remove_original=True):
    jpg_path = webp_path.with_suffix(".jpg")
    try:
        with Image.open(webp_path) as im:
            im = im.convert("RGB")
            im.save(jpg_path, "JPEG", quality=95)
    except Exception as e:
        print(f"❌ WebP → JPG failed: {webp_path.name} ({e})")
        return False

    if remove_original:
        try:
            webp_path.unlink()
        except Exception:
            pass

    print(f"🔁 Converted {webp_path.name} → {jpg_path.name}")
    return True

# ---------- Download Function ----------
def download_image(url, path_base):
    # Use a hotlink-friendly header set.
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120 Safari/537.36"
        ),
        # Universal hotlink bypass
        "Referer": url
    }

    try:
        r = requests.get(url, headers=headers, stream=True, timeout=30)
        r.raise_for_status()
    except Exception as e:
        print(f"❌ Request failed: {url} ({e})")
        return False

    content_type = r.headers.get("Content-Type", "").lower()

    if not content_type.startswith("image/"):
        # Skip HTML/error pages masquerading as images.
        print(f"⛔ Skipped non-image: {url} ({content_type})")
        return False

    # Decide extension from Content-Type
    ext_map = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }

    ext = ext_map.get(content_type.split(";")[0], ".img")
    path = path_base.with_suffix(ext)

    if path.exists():
        # Keep existing files to allow safe resume.
        print(f"⏭️ Exists, skipping: {path.name}")
        return False

    try:
        with open(path, "wb") as f:
            for chunk in r.iter_content(8192):
                if chunk:
                    f.write(chunk)
    except Exception as e:
        print(f"❌ Write failed: {path} ({e})")
        return False

    print(f"⬇️ Downloaded {path.name}")

    # ---- Auto WebP → JPG ----
    if path.suffix == ".webp":
        # Convert WebP to JPG for compatibility if desired.
        convert_webp_to_jpg(path)

    return True

# ---------- Process each txt file ----------
for txt_file in txt_files:
    chapter_dir = txt_file.parent
    print(f"\n📂 Processing {txt_file.name} → {chapter_dir}")

    urls = [u for u in txt_file.read_text().splitlines() if u.strip()]
    if not urls:
        print("⚠️ Empty URL list, skipping")
        continue

    for idx, url in enumerate(urls, 1):
        filename_base = chapter_dir / f"{idx:03d}"
        download_image(url, filename_base)

print("\n✅ All chapters processed!")
