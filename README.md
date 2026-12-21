# SKPodcasty Podcast Downloader

> **Language:** **English** | [Slovenčina](docs/README-SK.md) | [Čeština](docs/README-CZ.md)  
> **Simple User Guide (non-technical):** [English](docs/README-USER.md) | [Slovenčina](docs/README-USER-SK.md) | [Čeština](docs/README-USER-CZ.md)

## Overview

Desktop (Tkinter GUI) and CLI application for downloading podcast episodes from **skpodcasty.sk** as well as direct **RSS feeds**. The tool creates a dedicated podcast folder, numbers episodes chronologically (`001` = oldest), and reliably downloads all available audio files.

![SKPodcasty Downloader](docs/screenshot.png)

## Project Structure

```text
├── README.md                 # Main technical documentation (EN)
├── requirements.txt          # Pinned runtime, test, and build dependencies
├── docs/
│   ├── README-SK.md          # Technical documentation (SK)
│   ├── README-CZ.md          # Technical documentation (CZ)
│   ├── README-USER.md        # Step-by-step user guide (EN)
│   ├── README-USER-SK.md     # Step-by-step user guide (SK)
│   ├── README-USER-CZ.md     # Step-by-step user guide (CZ)
│   └── screenshot.png        # Application UI screenshot
├── src/
│   ├── main.py               # Application entry point (GUI / CLI router)
│   ├── cli.py                # Command-line argument parser and runner
│   ├── gui.py                # Modern HiDPI-aware Tkinter interface
│   ├── config.py             # Central configuration, constants, UI theme
│   ├── models.py             # Dataclasses & enums (Episode, Summary, Strategy)
│   ├── logging_setup.py      # Console, GUI queue, and file logging setup
│   ├── utils.py              # URL validation, slugify, disk checks, file helpers
│   ├── http_client.py        # Session, exponential backoff retries, Cloudflare detection
│   ├── rss.py                # RSS XML parser & Apple Podcasts / iTunes API lookup
│   ├── scraper.py            # Adaptive HTML scraper & pagination crawler
│   └── downloader.py         # Download orchestration & atomic file saving
├── tests/                    # Modular pytest unit test suite
├── tools/
│   └── build_exe.py          # PyInstaller one-file executable builder
├── build/                    # PyInstaller temporary build artifacts
└── dist/                     # Compiled standalone executable output
```

## Key Features

- **Multi-layer episode discovery (`Auto` mode):**
  - Detects embedded RSS feeds directly on the podcast page
  - Adaptive HTML scraping across all pagination pages (`?page=`, `/page/`, `/epage/`, `rel="next"`, `#epizody` container scoping)
  - Automatic fallback to Apple Podcasts / iTunes RSS lookup when a page uses JS-only playback or Cloudflare protection
- **Direct RSS support:** paste any podcast RSS feed URL directly
- **Modern HiDPI Tkinter GUI:** Windows Per-Monitor V2 DPI awareness, custom scaled widgets, background worker thread, live counters, progress bar, dark log console, clipboard paste, and quick folder open
- **Resilient downloads:** `.tmp` -> `os.replace()` atomic writes, retries with exponential backoff, HTTP 429 handling, automatic extension detection (`.mp3`, `.m4a`, `.ogg`, `.wav`, `.aac`, `.opus`), episode deduplication, and disk space checks

## Requirements

- Python 3.10+ (verified on Python 3.13)
- Dependencies listed in [requirements.txt](requirements.txt)
- Optional: `cloudscraper` (only needed if stricter Cloudflare protection is encountered)

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### GUI Mode

```bash
python -m src.main
# or
python src/main.py
```

Available fetch modes (*Režim získania*):
- **Auto (HTML scraping + RSS fallback)** *(default)*
- **Len HTML scraping (skpodcasty.sk)**
- **Priamo RSS / Apple Podcasts API**

### CLI Mode

```bash
python -m src.main --url "https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou" --out "./podcasts"
```

CLI options:
- `--url` – Podcast page URL on `skpodcasty.sk` or direct RSS feed URL
- `--out` – Output base directory (defaults to current working directory)
- `--strategy {auto,web,rss}` – Episode discovery strategy (default: `auto`)
- `--overwrite` – Overwrite already downloaded audio files
- `--cleanup` – Remove `episodes.txt` and `downloader.log` after a successful run
- `--debug-html` – Save fetched page HTML to `debug_page.html`

## Building Standalone Executable

To build a single-file executable into `dist/skpodcasty-podcast-downloader.exe` (with intermediate artifacts in `build/`):

```bash
python tools/build_exe.py
```

Use `--console` if you want a console window attached for debugging or CLI output on Windows:

```bash
python tools/build_exe.py --console
```

## Running Tests

```bash
python -m pytest
```

## License

Free
