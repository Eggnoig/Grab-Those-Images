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
-  Optional tools for CDN-only downloads and PDF or CBZ export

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

Use the **Scrape chapters** tab to enter a series URL, **Download from URL lists** to choose a folder of saved chapter lists, or **Export...** to export images from a local folder. The **Activity** panel shows progress and skipped images.

Select **Save log…** in the **Activity** panel to save the current status and log lines as a JSON file. You can save a snapshot while a job is running or wait until it finishes to capture the full output.

Select **Stop job** in the **Activity** panel to cancel a running scrape, download, preview, or export. The log stays available and you can start another job once the stop completes.

In **Scrape chapters**, use **Browse** next to **Output folder** to choose where the site folder is created. For example, choosing `Downloads` saves chapters under `Downloads/examplemangasite_com/Chapter_1`. Leave **Output folder** blank to use **Pictures**.

### Export a manga folder

In the **Export...** tab, select **Browse** next to **Manga folder** and choose a folder containing JPEG, PNG, or WebP images. The exporter reads images directly in the selected folder, then images in its immediate chapter subfolders. Chapters and pages sort by embedded numbers, so Chapter 2 comes before Chapter 10.

1. Use **Preview page sizes** to see how many images share each width and height.
2. Select **Keep only the most common exact image size** to exclude other sizes. When two or more sizes are tied, use the preview counts to set your own limits. To require an exact size, enter the same minimum and maximum for both width and height. Leave all limits blank to include any size.
3. Use **Browse** next to **Output folder** to choose a destination, or leave it blank to save in the manga folder. Choose **PDF** or **CBZ** and select **Export manga**. The filename defaults to the manga folder name.

The Activity panel lists skipped images. Preview and export leave source images untouched. CBZ entries use ImageLabeler's continuous page numbering and chapter labels, for example `00001_CH2.jpg`. See [the ImageLabeler guide](README2.md) for the standalone bulk rename and copy commands.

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
| `manga_to_pdf.py` | Previews image dimensions and exports PDF or CBZ |
| `ImageLabeler.py` | Plans chapter and page labels for CBZ export and supports standalone JPEG renaming |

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

### Manga to PDF or CBZ

```bash
python manga_to_pdf.py /path/to/manga_root --name MySeries
python manga_to_pdf.py /path/to/manga_root --preview
python manga_to_pdf.py /path/to/manga_root --format cbz --common-size --name MySeries
```

PDFs include chapter bookmarks. For unfiltered exports from chapter subfolders, PDF export appends newer chapters to an existing export from the same source folder. Use `--rebuild` after editing, adding pages to, or removing earlier chapters. Filtered PDFs, PDFs with pages in the manga folder itself, and CBZ archives are built in full on each run.

---

## CLI Reference

TUI (quick launcher):

```
python tui.py
```

Scraper:

```
usage: scraper.py <index_url> [--output-dir FOLDER] [--extract-only] [--retry-chapter X]
                  [--use-requests] [size limits]

positional arguments:
  INDEX_URL            Manga index URL (series page)

optional arguments:
  --output-dir FOLDER  Existing parent folder for the site and chapter folders (default: Pictures)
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

Manga exporter:

```
usage: manga_to_pdf.py FOLDER [--format {pdf,cbz}] [--name NAME] [--rebuild]
                      [--output-dir FOLDER] [--preview] [--common-size | size limits]
```

The exporter accepts the same four pixel limits as the downloaders. `--preview` reports source dimensions and the number of pages that match the current filter. `--format` defaults to PDF. Use `--output-dir` to save the export in another existing folder.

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
- Parallel chapter processing
- Metadata extraction (title, volume, chapter info)

---

## License

MIT License

---

## Contributing

Pull requests are welcome.

If you encounter a partially working site, open an issue with logs (do **not** include copyrighted links).
