import argparse
import os
import time
import re
import uuid
import requests

from pathlib import Path
from urllib.parse import urlparse, urljoin, parse_qs, unquote
from playwright.sync_api import sync_playwright

from image_dimensions import DimensionLimits, add_dimension_arguments, read_dimension_limits
from output_files import temporary_output

# Profiles
BASE_PROFILE_DIR = os.path.expanduser("~/.config/chromium-playwright-profiles")

# Settings
NAV_TIMEOUT = 180_000
WAIT_AFTER_LOAD = 4000  # slight delay for page load
DOM_TIMEOUT = 5000
DOWNLOAD_RETRIES = 3
DOWNLOAD_DELAY = 0.1  # seconds

# Utils
def ensure_dir(p: Path):
    # Create output directory tree if missing.
    p.mkdir(parents=True, exist_ok=True)

def derive_download_dir(url, output_dir=None):
    # Keep chapter folders grouped by site under the selected parent.
    parsed = urlparse(url)
    if not parsed.hostname:
        raise ValueError("Enter a series index URL with a hostname.")
    site = re.sub(r"[^\w-]", "_", parsed.hostname)
    if (port := parsed.port) is not None:
        site += f"_{port}"
    parent = Path.home() / "Pictures" if output_dir is None else Path(output_dir)
    return parent / site

def is_supported_image(url):
    return url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".webp", ".png"))

def extract_srcset(urls):
    out = []
    for entry in urls:
        if not entry:
            continue
        for part in entry.split(","):
            url = part.strip().split(" ", 1)[0]
            if url:
                out.append(url)
    return out

def numeric_sort_key(url):
    m = re.search(r"chapter[-/](\d+(?:[.-]\d+)*)", url, re.I)
    if not m:
        return [0]
    return [int(p) for p in re.split(r"[.-]", m.group(1))]

def unwrap_proxy_image(url):
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "url" in qs:
        return unquote(qs["url"][0])
    return url

def parse_retry_set(expr):
    # Parse "1,3-5" into a set of chapter identifiers.
    out = set()
    for part in expr.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            for i in range(int(a), int(b) + 1):
                out.add(str(i))
        else:
            out.add(part)
    return out

# Lazy-load helper
def auto_scroll(page, steps=12, delay_ms=300):
    # Trigger lazy-loaders by scrolling the page.
    for _ in range(steps):
        page.evaluate("window.scrollBy(0, document.body.scrollHeight);")
        page.wait_for_timeout(delay_ms)

# CDN / Network helpers
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/117.0.0.0 Safari/537.36",
}

def download_image(url, path, headers, limits, page=None):
    # Download with requests, then fall back to browser fetch if needed.
    for attempt in range(1, DOWNLOAD_RETRIES + 1):
        try:
            r = requests.get(url, timeout=30, headers=headers)
            r.raise_for_status()
            if not limits.allows(r.content, path.name):
                return False
            with temporary_output(path) as temporary:
                temporary.write_bytes(r.content)
            return True
        except Exception as e:
            if attempt < DOWNLOAD_RETRIES:
                print(f"[WARN] Retry {attempt} failed for {url}, waiting 1s...")
                time.sleep(1)
            else:
                if page:  # fallback to browser fetch
                    try:
                        content = page.evaluate(
                            """async url => {
                                const resp = await fetch(url);
                                const buf = await resp.arrayBuffer();
                                return Array.from(new Uint8Array(buf));
                            }""",
                            url
                        )
                        content = bytes(content)
                        if not limits.allows(content, path.name):
                            return False
                        with temporary_output(path) as temporary:
                            temporary.write_bytes(content)
                        print(f"[OK] Browser fallback succeeded: {path.name}")
                        return True
                    except Exception as e2:
                        print(f"[FAIL] Browser fallback failed {url}: {e2}")
                else:
                    print(f"[FAIL] Download failed {url}: {e}")
    return False

def extract_image_urls(page):
    # Pull image URLs from DOM, srcset, and meta tags.
    urls = page.eval_on_selector_all(
        "img",
        """els => els.map(img =>
            img.src ||
            img.dataset.src ||
            img.dataset.lazySrc ||
            img.dataset.srcset ||
            img.getAttribute("data-src") ||
            img.getAttribute("data-lazy-src") ||
            img.getAttribute("data-original") ||
            img.getAttribute("data-echo") ||
            img.getAttribute("srcset")
        )"""
    )
    meta_urls = page.eval_on_selector_all(
        "meta[property='og:image'], meta[property='twitter:image'], meta[name='twitter:image']",
        "els => els.map(el => el.getAttribute('content'))"
    )
    srcsets = page.eval_on_selector_all(
        "source[srcset]",
        "els => els.map(el => el.getAttribute('srcset'))"
    )
    urls.extend(meta_urls)
    urls.extend(extract_srcset(srcsets))
    urls.extend(extract_srcset(urls))
    cleaned = []
    for url in urls:
        if not url:
            continue
        if url.startswith("data:") or url.startswith("blob:"):
            continue
        if url.startswith("//"):
            url = f"{urlparse(page.url).scheme}:{url}"
        elif not url.startswith("http://") and not url.startswith("https://"):
            url = urljoin(page.url, url)
        url = unwrap_proxy_image(url).split("?")[0]
        path_suffix = Path(urlparse(url).path).suffix.lower()
        if is_supported_image(url) or path_suffix == "":
            cleaned.append(url)
    return list(dict.fromkeys(cleaned))

def capture_images_via_network(page, chapter_url, wait_ms=8000):
    # Capture image responses directly from network traffic.
    captured = []
    def on_response(response):
        try:
            url = unwrap_proxy_image(response.url).split("?")[0]
            content_type = response.headers.get("content-type", "").lower()
            if content_type.startswith("image/") or is_supported_image(url):
                captured.append(url)
        except:
            pass
    page.on("response", on_response)
    try:
        page.goto(chapter_url, wait_until="domcontentloaded", timeout=DOM_TIMEOUT)
        auto_scroll(page)
        page.wait_for_timeout(wait_ms)
    except Exception as e:
        print(f"[WARN] Network capture issue: {e}")
    page.remove_listener("response", on_response)
    return list(dict.fromkeys(captured))

def save_url_list(chapter, urls, out_dir):
    # Persist URLs for reuse with CDN downloader.
    f = out_dir / f"chapter_{chapter}.txt"
    with temporary_output(f) as temporary, temporary.open("w") as fp:
        for u in urls:
            fp.write(u + "\n")
    return f

# Cloudflare / ads bypass
def is_cloudflare(page):
    #check for common Cloudflare challenge text.
    html = page.content().lower()
    return "just a moment" in html or "cf-challenge" in html

def setup_page(page):
    # Block popups and common ad networks for stability.
    page.add_init_script("""
        Object.defineProperty(window, 'open', { value: () => null, writable: false });
    """)
    def block(route):
        if any(x in route.request.url.lower() for x in [
            "ads","doubleclick","redirect","pop","traffic",
            "googlesyndication","taboola","outbrain"
        ]):
            route.abort()
        else:
            route.continue_()
    page.route("**/*", block)

# Chapter scrape
def scrape_chapter(page, chapter_url, chapter_dir, headers, limits, extract_only):
    ensure_dir(chapter_dir)
    m = re.search(r"chapter[-/](\d+(?:[.-]\d+)*)", chapter_url, re.I)
    chapter_name = m.group(1) if m else "unknown"
    print(f"\n=== Chapter {chapter_name} ===")
    images = []

    try:
        page.goto(chapter_url, wait_until="domcontentloaded", timeout=DOM_TIMEOUT)
        page.wait_for_timeout(WAIT_AFTER_LOAD)
        auto_scroll(page)
        if not is_cloudflare(page):
            images = extract_image_urls(page)
    except Exception:
        print("[WARN] DOM extraction failed")

    if not images:
        print("[WARN] Using network capture")
        images = capture_images_via_network(page, chapter_url, wait_ms=WAIT_AFTER_LOAD)

    if not images:
        print("[FAIL] No images found for this chapter")
        return

    url_list = save_url_list(chapter_name, images, chapter_dir)
    print(f"Saved URL list: {url_list}")

    if extract_only:
        return

    for i, url in enumerate(images, 1):
        ext = os.path.splitext(urlparse(url).path)[1].lower() or ".jpg"
        img_path = chapter_dir / f"{i:03d}{ext}"
        if img_path.exists():
            continue
        if download_image(url, img_path, headers, limits, page=page):
            print(f"Downloaded {img_path.name}")
        time.sleep(DOWNLOAD_DELAY)

# Main
def scrape(index_url, *, extract_only=False, retry_set=None, use_requests=False,
           limits=DimensionLimits(), output_dir=None):
    out_root = derive_download_dir(index_url, output_dir)
    ensure_dir(out_root)
    print(f"Output folder: {out_root}")
    headers = {**HEADERS, "Referer": index_url}
    run_profile = os.path.join(BASE_PROFILE_DIR, f"profile-{uuid.uuid4().hex}")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=run_profile,
            headless=False,
            timeout=NAV_TIMEOUT,
            args=["--no-sandbox","--disable-blink-features=AutomationControlled"]
        )
        page = context.new_page()
        setup_page(page)

        #Fetch index
        if use_requests:
            print(f"Fetching index via requests: {index_url}")
            try:
                r = requests.get(index_url, timeout=30, headers=headers)
                r.raise_for_status()
                raw = re.findall(r'href="([^"]*chapter[^"]*)"', r.text, re.I)
                chapters = sorted({urljoin(index_url, u) for u in raw}, key=numeric_sort_key)
            except Exception as e:
                print(f"[FAIL] requests.get failed: {e}, falling back to browser")
                page.goto(index_url, wait_until="domcontentloaded", timeout=DOM_TIMEOUT)
                page.wait_for_timeout(WAIT_AFTER_LOAD)
                raw = page.eval_on_selector_all("a[href*='chapter']", "els => els.map(a => a.href)")
                chapters = sorted({urljoin(index_url, u) for u in raw}, key=numeric_sort_key)
        else:
            print(f"Fetching index via browser: {index_url}")
            page.goto(index_url, wait_until="domcontentloaded", timeout=DOM_TIMEOUT)
            page.wait_for_timeout(WAIT_AFTER_LOAD)
            raw = page.eval_on_selector_all("a[href*='chapter']", "els => els.map(a => a.href)")
            chapters = sorted({urljoin(index_url, u) for u in raw}, key=numeric_sort_key)

        if retry_set:
            chapters = [
                c for c in chapters
                if (m := re.search(r"chapter[-/](\d+(?:[.-]\d+)*)", c, re.I))
                and m.group(1) in retry_set
            ]
            if not chapters:
                print("[FAIL] No matching chapters found for retry")
                context.close()
                return
            print(f"[RETRY] Retrying chapters: {', '.join(sorted(retry_set))}")

        print(f"Found {len(chapters)} chapters\n")

        #Scrape each chapter
        for chapter_url in chapters:
            m = re.search(r"chapter[-/](\d+(?:[.-]\d+)*)", chapter_url, re.I)
            chapter_name = m.group(1) if m else "unknown"
            chapter_dir = out_root / f"Chapter_{chapter_name}"
            scrape_chapter(page, chapter_url, chapter_dir, headers, limits, extract_only)

        context.close()

    print("\n[OK] Scrape complete")

def main():
    parser = argparse.ArgumentParser(description="Download chapter images from a manga index")
    parser.add_argument("index_url", help="Manga index URL (series page)")
    parser.add_argument("--output-dir", type=Path, help="Parent folder for the site's chapter collection")
    parser.add_argument("--extract-only", action="store_true", help="Save only image URL lists")
    parser.add_argument("--retry-chapter", help="Chapters to retry, e.g. 12 or 12-15,18")
    parser.add_argument("--use-requests", action="store_true", help="Fetch the index via requests")
    add_dimension_arguments(parser)
    args = parser.parse_args()
    limits = read_dimension_limits(parser, args)
    output_dir = args.output_dir
    if output_dir is not None:
        output_dir = output_dir.expanduser().resolve()
        if not output_dir.is_dir():
            parser.error("Select an existing output folder.")
    try:
        retry_set = parse_retry_set(args.retry_chapter) if args.retry_chapter else None
    except ValueError:
        parser.error("Use chapter numbers or ranges, e.g. 12 or 12-15,18.")
    scrape(args.index_url, extract_only=args.extract_only, retry_set=retry_set,
           use_requests=args.use_requests, limits=limits, output_dir=output_dir)


if __name__ == "__main__":
    main()
