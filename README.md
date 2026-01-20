# Grab-Those-Images

Grab-Those-Images is a **CLI-based manga image scraper** designed to reliably download **entire manga chapters** from modern manga websites that employ aggressive anti-bot protections, lazy loading, CDN restrictions, or request blocking.

Unlike some scrapers that rely solely on `requests`, Grab-Those-Images uses **Playwright-driven browser automation with network interception** to capture image responses directly from a real browser session. This enables successful scraping on sites that return `403 Forbidden`, reset connections, or block direct image downloads entirely.

---

## Features

-  Full chapter scraping (all pages)
-  Browser-based image capture (CDN-safe)
-  Handles lazy-loaded images
-  Automatic image ordering with zero-padded filenames
-  Saves per-chapter image URL lists
-  Retry support for individual chapters
-  Resume-safe (skips already-downloaded images)
-  Works on sites where direct downloads fail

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
sudo pip install -r requirements.txt
```

### 4. Install Playwright Browsers

```bash
sudo playwright install chromium
```

---

## `requirements.txt`

```
certifi==2026.1.4
charset-normalizer==3.4.4
greenlet==3.3.0
idna==3.11
playwright==1.57.0
pyee==13.0.0
requests==2.32.5
typing_extensions==4.15.0
urllib3==2.6.3
```

---

## Usage

### Basic Scraping

```bash
python scraper.py https://examplemangasite.com/manga/series-name/
```

This will:

- Fetch the manga index page
- Enumerate all chapters
- Create per-chapter directories
- Capture and download all images in correct order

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

Each chapter directory will contain a `.txt` file listing all detected image URLs.

---

## CLI Help

```
usage: scraper.py [-h] [--retry-chapter N] [--extract-only] INDEX_URL

positional arguments:
  INDEX_URL            Manga index URL (series page)

optional arguments:
  -h, --help           Show this help message and exit
  --retry-chapter N    Re-scrape a specific chapter number
  --extract-only       Only extract and save image URLs, do not download images
```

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

Scrape-Those-Images works best on sites that:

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
- CBZ / PDF export
- Parallel chapter processing
- Metadata extraction (title, volume, chapter info)

---

## License

MIT License

---

## Contributing

Pull requests are welcome.

If you encounter a partially working site, open an issue with logs (do **not** include copyrighted links).

