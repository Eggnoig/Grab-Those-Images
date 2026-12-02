#!/usr/bin/env python3
import requests
from pathlib import Path
import argparse
from PIL import Image

from image_dimensions import add_dimension_arguments, read_dimension_limits
from output_files import temporary_output

# ---------- WebP → JPG ----------
def convert_webp_to_jpg(webp_path: Path, remove_original=True):
    jpg_path = webp_path.with_suffix(".jpg")
    try:
        with Image.open(webp_path) as im:
            im = im.convert("RGB")
            with temporary_output(jpg_path) as temporary:
                im.save(temporary, "JPEG", quality=95)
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
def download_image(url, path_base, limits):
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
        with requests.get(url, headers=headers, stream=True, timeout=30) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").lower()
            if not content_type.startswith("image/"):
                print(f"⛔ Skipped non-image: {url} ({content_type})")
                return False

            ext_map = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
            ext = ext_map.get(content_type.split(";")[0], ".img")
            path = path_base.with_suffix(ext)
            if path.exists():
                print(f"⏭️ Exists, skipping: {path.name}")
                return False

            if limits.active:
                content = response.content
                if not limits.allows(content, path.name):
                    return False
                with temporary_output(path) as temporary:
                    temporary.write_bytes(content)
            else:
                with temporary_output(path) as temporary, temporary.open("wb") as output:
                    for chunk in response.iter_content(8192):
                        output.write(chunk)
    except (requests.RequestException, OSError) as error:
        print(f"❌ Download failed: {url} ({error})")
        return False

    print(f"⬇️ Downloaded {path.name}")

    # ---- Auto WebP → JPG ----
    if path.suffix == ".webp":
        # Convert WebP to JPG for compatibility if desired.
        convert_webp_to_jpg(path)

    return True

def main():
    parser = argparse.ArgumentParser(description="Download images from chapter URL lists")
    parser.add_argument("--folder", "-f", required=True, help="Root folder containing chapter URL lists")
    add_dimension_arguments(parser)
    args = parser.parse_args()
    limits = read_dimension_limits(parser, args)

    root_folder = Path(args.folder)
    if not root_folder.is_dir():
        parser.exit(1, f"Folder does not exist: {root_folder}\n")

    txt_files = sorted(root_folder.rglob("chapter_*.txt"))
    if not txt_files:
        parser.exit(1, f"No chapter_*.txt files found under {root_folder}\n")

    for txt_file in txt_files:
        chapter_dir = txt_file.parent
        print(f"\n📂 Processing {txt_file.name} → {chapter_dir}")
        urls = [url for url in txt_file.read_text().splitlines() if url.strip()]
        if not urls:
            print("⚠️ Empty URL list, skipping")
            continue

        for idx, url in enumerate(urls, 1):
            download_image(url, chapter_dir / f"{idx:03d}", limits)

    print("\n✅ All chapters processed!")


if __name__ == "__main__":
    main()
