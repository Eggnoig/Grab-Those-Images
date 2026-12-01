# Grab-Those-Images

Grab-Those-Images is a **manga image scraper with a desktop GUI and command-line tools** designed to download manga chapters from websites that use lazy loading and CDNs.

Unlike some scrapers that rely solely on `requests`, Grab-Those-Images uses Playwright with network interception to capture image responses directly from a real browser session. This enables successful scraping on sites that return `403 Forbidden`, reset connections, or block direct image downloads entirely.

---

## Features

-  Full chapter scraping (all pages)
-  Browser-based image capture (CDN-safe)
-  Handles lazy-loaded images and meta-based image lists
-  Automatic image ordering with zero-padded filenames
-  Saves per-chapter image URL lists
-  Retry support for individual chapters
-  Resume-safe (skips already-downloaded images)
-  Optional minimum and maximum image dimensions
-  Works on sites where direct downloads fail
-  Optional tools for CDN-only downloads and PDF export

---

## Requirements

### System Requirements

- Linux, macOS, or Windows
- Internet connection
- Chromium-compatible system

### Software Requirements

- **Python 3.10+**
- **pip**
- **Playwright (Chromium)**
- **Pillow**, **PyPDF2**, **reportlab** (installed via `requirements.txt`)
- **Tkinter** for the desktop GUI (included with standard Windows Python installations)

---

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/Eggnoig/Grab-Those-Images.git
cd Grab-Those-Images
```

### 2. Create and Activate a Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
venv\\Scripts\\activate     # Windows
```

### 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Playwright Browsers

```bash
playwright install chromium
```

---

## Usage

### Desktop GUI

After installing the dependencies and Chromium, launch the Tkinter app:

```bash
python gui.py
```

Use the **Scrape chapters** tab to enter a series URL, **Download from URL lists** to choose a folder of saved chapter lists, or **Build PDF** to choose a manga folder. The **Activity** panel shows progress and skipped downloads.

### Filter images by size

Enter **720** for minimum width and **1200** for minimum height to save images at least 720 pixels wide and 1200 pixels tall. An image that falls outside either limit is skipped. You can set a width limit or a height limit on its own, add maximums, or leave all fields blank to disable filtering. The limits include images that match them exactly.

The command-line equivalents are:

```bash
python scraper.py https://examplemangasite.com/manga/ --min-width 720 --min-height 1200
python cdn_downloader.py --folder /path/to/manga_root --min-width 720 --min-height 1200
```

The downloader checks the image bytes before writing a file. Ads within the range can still be saved, and manga pages outside the range are skipped. Existing files stay on disk. Saved URL lists still contain every detected URL, so you can retry with different bounds. When using **Save URLs only**, apply the filter later in **Download from URL lists**.

### TUI Launcher

`tui.py` is a quick, easy way to run the scraper,
but each script can still be used independently when needed.

Run the interactive menu to launch the scraper, CDN downloader, or PDF builder:

```bash
python tui.py
```

### Scripts Overview

| Script | Purpose |
| --- | --- |
| `gui.py` | Desktop launcher for all three tools with download filters and live progress |
| `tui.py` | Interactive menu for running the tools quickly |
| `scraper.py` | Browser-based chapter scraper and URL list generator |
| `cdn_downloader.py` | Downloads images from saved `chapter_*.txt` lists |
| `manga_to_pdf.py` | Builds or updates a PDF from chapter image folders |

### Basic Scraping

```bash
python scraper.py https://examplemangasite.com/manga/
```

This will fetch the manga index page that has all of the chapters, if the site doesn't link all the chapters, it will be harder to successfully extract each one. It then enumerates through the index list and creates per chapter directories where it will capture/download all images in the correct order.

---

### Retry a Specific Chapter

If a chapter was skipped or failed:

```bash
python scraper.py https://examplemangasite.com/manga/series-name/ --retry-chapter 225
```

Only the specified chapter will be reprocessed.

---

### Extract URLs Only (No Image Downloads)

```bash
python scraper.py https://examplemangasite.com/manga/series-name/ --extract-only
```

Each chapter directory will contain a `.txt` file listing all detected image URLs. This can then be used later on with the CDN downloader script to fully download the chapter for that .txt file. This is used particularly with sites that deploy harder ad redirects.

---

## Additional Tools

### CDN Downloader (from saved URL lists)

```bash
python cdn_downloader.py --folder /path/to/manga_root
```

### Manga to PDF

```bash
python manga_to_pdf.py /path/to/manga_root --name MySeries
```

Generates one PDF with chapter breaks from all the images with the manga root folder. It is reccomended to double check the images before pdf regeneration in case you are missing pages/ have extras you do not want within the finished PDF.

---

## CLI Reference

TUI (quick launcher):

```
python tui.py
```

Scraper:

```
usage: scraper.py <index_url> [--extract-only] [--retry-chapter X] [--use-requests] [size limits]

positional arguments:
  INDEX_URL            Manga index URL (series page)

optional arguments:
  --extract-only       Only extract and save image URLs, do not download images
  --retry-chapter X    Re-scrape specific chapter(s), e.g. 12 or 12-15,18
  --use-requests       Fetch the index page via requests instead of browser
```

CDN downloader:

```
usage: cdn_downloader.py --folder FOLDER [size limits]
```

--folder: Root folder that contains chapter subfolders with `chapter_*.txt` URL lists.

Both downloaders accept `--min-width`, `--max-width`, `--min-height`, and `--max-height` in pixels.

PDF builder:

```
usage: manga_to_pdf.py FOLDER PATH [--name NAME] [--rebuild]
```

FOLDER: Manga base folder containing chapter image directories.
--rebuild: Ignore any previous state and regenerate the PDF from scratch.

---

## Output Structure

```
Pictures/
└── site_domain/
    └── Chapter_225/
        ├── 001.jpg
        ├── 002.jpg
        ├── 003.jpg
        └── chapter_225.txt
```

- Images are zero-padded for proper ordering
- URL lists are always saved for recovery or reuse

---

## How It Works

1. Loads chapter pages in a real Chromium browser
2. Listens for network image responses
3. Captures image bytes directly from the browser session
4. Saves images locally without making direct CDN requests

This approach avoids:

- 403 Forbidden errors
- CDN connection resets
- Missing lazy-loaded pages
- Broken or partially loaded chapters

---

## Supported Sites

Grab-Those-Images works best on sites that:

- Load images dynamically
- Use `<img>` tags or JavaScript-based rendering
- Employ common manga CDNs

Behavior varies per site; some may still require site-specific adjustments.

---

## Troubleshooting

### Chapter Stuck or Incomplete

- Use `--retry-chapter`
- Inspect the saved `.txt` URL list

### Images Missing

- The site may require scrolling or delayed loading
- Open an issue with logs (do **not** include copyrighted URLs)

### Connection Resets

- Handled automatically via browser capture
- Direct CDN requests are intentionally avoided

---

## Legal Disclaimer

This project is intended for **educational and personal archival use only**.

- Do not scrape content you do not have rights to
- Respect website Terms of Service
- Support original creators and publishers

The author assumes **no responsibility** for misuse.

---

## Roadmap

- Automatic lazy-scroll detection
- CBZ export
- Parallel chapter processing
- Metadata extraction (title, volume, chapter info)

---

## License

MIT License

---

## Contributing

Pull requests are welcome.

If you encounter a partially working site, open an issue with logs (do **not** include copyrighted links).
