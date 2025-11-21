# skpodcasty.sk podcast downloader

Slovenská verzia návodu je tu: [README-SK.md](README-SK.md)

## Description

Tool for downloading podcasts from skpodcasty.sk. The program creates a folder with the podcast name, downloads, sorts and names all available episodes.

## Features

### Basic
- Automatic detection of page and episode count
- Chunked streaming download
- Graphical interface for easy use
- Preserves episode order by publication date
- Supports only podcasts from skpodcasty.sk

### Advanced
- 🔄 **Retry mechanisms** - Automatic retry on failure (3 attempts with exponential backoff)
- 💾 **Disk space monitoring** - Check before and after each download + pause/resume capability
- 🛡️ **Incomplete download protection** - Temporary files approach with atomic rename operations
- ✓ **Advanced URL validation** - Format, domain and page existence verification
- ♻️ **Bulk overwrite confirmation** - One-time decision for all existing files
- ⏸️ **Resume capability** - Continue download after interruption

## Requirements

- Python 3.12/3.13
- requests 2.31.0 or higher
- beautifulsoup 4.12.0 or higher

## Installation

1. Install [Python](https://www.python.org/) 3.12/3.13 
2. Install the required packages:
```bash
pip install -r requirements.txt
```

## Usage

1. Run the script by double-clicking or in the console:
```bash
python skpodcasty.py
```
2. Enter the podcast URL from skpodcasty.sk in the window
   - Example: `https://skpodcasty.sk/podcasty/podcast-name`
3. Click the "Download" button
4. The program will create a folder with the podcast name and download all available episodes to this folder

## Output

The program creates a folder with the podcast name containing:

- **MP3 files** in the format: `{podcast-name}_{episode_number}_{episode_id}.mp3`
- **episodes.txt** - List of all episodes with their URLs (temporary file)
- **downloader.log** - Detailed log of the entire download process with timestamps (temporary file)

**Note:** After successful completion, `episodes.txt` and `downloader.log` are automatically deleted.

## Key Features in Detail

### 🛡️ Incomplete Download Protection
The program uses a "temporary files approach" for maximum reliability:
- Files are downloaded to `.tmp` files (e.g., `episode.mp3.tmp`)
- After successful completion, an **atomic rename** is performed to the final name
- If the program crashes or is interrupted, incomplete `.tmp` files are automatically deleted on next run
- Finalized files are always **complete and functional**

### 🔄 Retry Mechanisms
On download failure (network error, timeout, server error), the program automatically retries:
- 3 attempts total
- Exponential backoff: 1s, 2s, 4s between attempts
- All attempts are logged

### 💾 Disk Space Monitoring
- Check available space **before** each download
- Check available space **after** each download
- When space is low (< 100 MB), a dialog appears:
  - **Yes** - Program rechecks space (in case you freed up space)
  - **No** - Program exits safely
- After clicking "Yes", space is rechecked (even if user ignored the warning)

### ✓ Advanced URL Validation
The program validates URLs at multiple levels:
- Check that URL is not empty
- Check that URL is from `skpodcasty.sk` domain
- Check that URL contains podcast name (format: `/podcasty/podcast-name`)
- **HTTP verification** - Verify that the page actually exists (HTTP status check)
- User-friendly error messages with examples

### ♻️ Bulk Overwrite Confirmation
If the program finds existing files:
- **One** dialog appears with the count of existing files
- User chooses:
  - **Yes** = Overwrite all existing files
  - **No** = Skip all existing files
- Decision applies to all files in the current run

### 🧹 Automatic Cleanup
- **During run:** Incomplete `.tmp` files are automatically deleted on startup
- **After completion:** `downloader.log` and `episodes.txt` are automatically deleted
- Only final MP3 files remain

## License

Free
