import requests
from bs4 import BeautifulSoup
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox
import logging
import shutil
import re
from typing import List, Optional, Tuple
from enum import Enum
from config import *


# Enums
class DownloadResult(Enum):
    """Result of a download attempt."""
    SUCCESS = 1
    SKIPPED = 2
    FAILED = 3


# Configure logging
def setup_logging(download_folder: str) -> None:
    """Setup logging to both file and console."""
    log_path = os.path.join(download_folder, LOG_FILENAME)
    
    # Create formatter
    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
    
    # Clear existing handlers to avoid duplicates
    logger = logging.getLogger()
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG)
    
    # File handler
    file_handler = logging.FileHandler(log_path, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)


# Helper functions
def extract_podcast_name(url: str) -> str:
    """Extract and sanitize podcast name from URL."""
    name = url.rstrip('/').split('/')[-1]
    # Remove query parameters
    name = name.split('?')[0]
    # Sanitize for filesystem (remove invalid characters)
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    if not name:
        raise ValueError("Cannot extract podcast name from URL")
    return name


def generate_filename(base_url: str, counter: int, episode_id: str, total_episodes: int) -> str:
    """Generate standardized filename for episode."""
    podcast_name = extract_podcast_name(base_url)
    total_digits = len(str(total_episodes))
    counter_str = str(counter).zfill(total_digits)
    return f"{podcast_name}_{counter_str}_{episode_id}{AUDIO_EXTENSION}"


def validate_url(url: str) -> bool:
    """Validate that URL is not empty, is from skpodcasty.sk domain, has correct format, and exists."""
    if not url or not url.strip():
        logging.error("URL is empty")
        messagebox.showerror("Error", "URL cannot be empty!")
        return False
    
    if VALID_DOMAIN not in url:
        logging.error(f"Invalid domain: {url}")
        messagebox.showerror(
            "Error", 
            f"URL must be from {VALID_DOMAIN}!\nExample: https://skpodcasty.sk/podcasty/podcast-name"
        )
        return False
    
    # Check URL format: must have /podcasty/ followed by podcast name
    if '/podcasty/' in url:
        # Extract part after /podcasty/
        parts = url.split('/podcasty/')
        if len(parts) > 1:
            podcast_part = parts[1].strip('/')
            if not podcast_part:
                logging.error(f"URL missing podcast name: {url}")
                messagebox.showerror(
                    "Error",
                    "URL must contain podcast name!\n"
                    "Correct format: https://skpodcasty.sk/podcasty/podcast-name\n"
                    "Incorrect format: https://skpodcasty.sk/podcasty/"
                )
                return False
        else:
            logging.error(f"Invalid URL format: {url}")
            messagebox.showerror(
                "Error",
                "URL must contain /podcasty/podcast-name!\n"
                "Example: https://skpodcasty.sk/podcasty/podcast-name"
            )
            return False
    else:
        logging.error(f"URL does not contain /podcasty/: {url}")
        messagebox.showerror(
            "Error",
            "URL must contain /podcasty/!\n"
            "Example: https://skpodcasty.sk/podcasty/podcast-name"
        )
        return False
    
    # Check if page exists (HTTP request)
    logging.info(f"Verifying page existence: {url}")
    try:
        response = requests.head(url, timeout=10, allow_redirects=True)
        if response.status_code == 404:
            logging.error(f"Page does not exist (404): {url}")
            messagebox.showerror(
                "Error",
                f"This page does not exist!\n"
                f"URL: {url}\n"
                f"Please check if you entered the correct podcast name."
            )
            return False
        elif response.status_code >= 400:
            logging.error(f"Error verifying page ({response.status_code}): {url}")
            messagebox.showerror(
                "Error",
                f"Failed to verify page (HTTP {response.status_code})\n"
                f"Please check the URL and try again."
            )
            return False
        logging.info(f"Page exists (HTTP {response.status_code})")
    except requests.RequestException as e:
        logging.error(f"Error verifying URL: {e}")
        messagebox.showerror(
            "Error",
            f"Failed to verify URL!\n"
            f"Error: {e}\n"
            f"Please check your internet connection."
        )
        return False
    
    return True


def construct_page_url(base_url: str, page: int) -> str:
    """Construct URL for a specific page number."""
    return f"{base_url}/epage/{page}/" if page > 1 else base_url


def extract_episode_links(soup: BeautifulSoup) -> List[str]:
    """Extract all episode links from a BeautifulSoup object."""
    return [
        a['href'] for a in soup.find_all('a', href=True)
        if EPISODE_PATH_MARKER in a['href']
    ]


def cleanup_temp_files(download_folder: str) -> None:
    """Remove all temporary (.tmp) files from download folder."""
    if not os.path.exists(download_folder):
        return
    
    try:
        tmp_files = [f for f in os.listdir(download_folder) if f.endswith(TMP_EXTENSION)]
        if tmp_files:
            logging.info(f"Cleaning up {len(tmp_files)} incomplete temporary files...")
            for tmp_file in tmp_files:
                tmp_path = os.path.join(download_folder, tmp_file)
                try:
                    os.remove(tmp_path)
                    logging.debug(f"Removed: {tmp_file}")
                except Exception as e:
                    logging.warning(f"Failed to remove {tmp_file}: {e}")
    except Exception as e:
        logging.error(f"Error during temp file cleanup: {e}")


def check_disk_space(path: str, min_space_mb: int = MIN_DISK_SPACE_MB) -> bool:
    """Check if there's enough free disk space."""
    try:
        stat = shutil.disk_usage(path)
        free_mb = stat.free / (1024 * 1024)
        
        if free_mb < min_space_mb:
            logging.warning(f"Low disk space: {free_mb:.2f} MB free")
            return False
        return True
    except Exception as e:
        logging.error(f"Error checking disk space: {e}")
        return True  # Continue if we can't check


def show_disk_space_dialog() -> bool:
    """Show dialog when disk space is low. Returns True to continue, False to exit."""
    result = messagebox.askquestion(
        "Low Disk Space",
        f"Free disk space is less than {MIN_DISK_SPACE_MB} MB!\n"
        "Free up some space and click 'Yes' to continue,\n"
        "or 'No' to exit.",
        icon='warning'
    )
    return result == 'yes'


def handle_disk_space_check(download_folder: str, context: str = "") -> bool:
    """
    Check disk space and show dialog loop if needed.
    Returns True if space is OK or user freed space, False if user wants to exit.
    """
    if not check_disk_space(download_folder):
        while True:
            if show_disk_space_dialog():
                # User clicked Continue - check space again
                if check_disk_space(download_folder):
                    return True  # Space freed
                else:
                    logging.warning(f"Still not enough space {context}")
                    continue  # Ask again
            else:
                # User clicked Exit
                logging.info(f"User cancelled download due to low disk space {context}")
                return False
    return True


def show_overwrite_dialog(file_count: int) -> bool:
    """Show bulk confirmation dialog for overwriting existing files."""
    result = messagebox.askyesno(
        "Existing Files",
        f"Found {file_count} existing files.\n"
        "Do you want to overwrite all existing files?\n"
        "Yes = Overwrite all\n"
        "No = Skip existing",
        icon='question'
    )
    return result


def retry_request(url: str, max_attempts: int = MAX_RETRY_ATTEMPTS, stream: bool = False) -> Optional[requests.Response]:
    """Make HTTP request with exponential backoff retry."""
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.get(url, stream=stream, timeout=30)
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            if attempt < max_attempts:
                delay = INITIAL_RETRY_DELAY * (RETRY_BACKOFF_FACTOR ** (attempt - 1))
                logging.warning(f"Attempt {attempt}/{max_attempts} failed for {url}: {e}. Retrying in {delay}s...")
                time.sleep(delay)
            else:
                logging.error(f"All attempts failed for {url}: {e}")
                return None


def get_podcast_url() -> Optional[str]:
    """Display GUI to get podcast URL from user. Returns None if user closes window."""
    podcast_url = ""
    window_closed = False
    
    def on_submit():
        nonlocal podcast_url
        podcast_url = url_entry.get()
        root.quit()
        root.destroy()
    
    def on_close():
        nonlocal window_closed
        window_closed = True
        root.quit()
        root.destroy()
    
    root = tk.Tk()
    root.title(WINDOW_TITLE)
    
    # Handle window close (X button)
    root.protocol("WM_DELETE_WINDOW", on_close)
    
    # Center window
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    center_x = int(screen_width/2 - WINDOW_WIDTH/2)
    center_y = int(screen_height/2 - WINDOW_HEIGHT/2)
    root.geometry(f'{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{center_x}+{center_y}')
    
    url_label = ttk.Label(root, text=URL_PROMPT)
    url_label.pack(pady=10)
    
    url_entry = ttk.Entry(root, width=50)
    url_entry.pack(pady=10)
    url_entry.focus()
    
    # Bind Enter key
    url_entry.bind('<Return>', lambda e: on_submit())
    
    submit_btn = ttk.Button(root, text=DOWNLOAD_BUTTON_TEXT, command=on_submit)
    submit_btn.pack(pady=10)
    
    root.mainloop()
    
    # Return None only if window was closed with X button
    if window_closed:
        return None
    
    # Return the URL (even if empty string - will be validated later)
    return podcast_url


def get_page_count(url: str) -> int:
    """Get the number of pages for the podcast."""
    logging.info(f"Getting page count from: {url}")
    
    response = retry_request(url)
    if not response:
        logging.error("Failed to get page count")
        return 1
    
    soup = BeautifulSoup(response.text, 'html.parser')
    page_links = soup.select(PAGE_NUMBERS_SELECTOR)
    
    if not page_links:
        logging.info("Found 1 page")
        return 1
        
    page_numbers = []
    for link in page_links:
        try:
            text = link.text.strip()
            if text.isdigit():
                page_numbers.append(int(text))
        except ValueError:
            continue
    
    count = max(page_numbers) if page_numbers else 1
    logging.info(f"Found {count} pages")
    return count


def fetch_all_episodes(base_url: str, page_count: int, download_folder: str) -> Tuple[List[Tuple[str, str, int]], int]:
    """
    Fetch all episodes in a single pass (optimized).
    Returns (episode_list, total_episodes)
    Also saves to episodes.txt
    """
    episode_list = []
    
    logging.info("Fetching all episodes...")
    
    # First pass: collect all episodes
    for page in range(1, page_count + 1):
        url = construct_page_url(base_url, page)
        logging.debug(f"Processing page {page}/{page_count}")
        
        response = retry_request(url)
        if not response:
            logging.warning(f"Failed to get page {page}, skipping")
            continue
        
        soup = BeautifulSoup(response.text, 'html.parser')
        episode_links = extract_episode_links(soup)
        
        for episode_link in episode_links:
            try:
                episode_id = episode_link.split(EPISODE_PATH_MARKER)[1].strip("/")
                episode_list.append((episode_link, episode_id, 0))  # Counter placeholder
            except (IndexError, AttributeError) as e:
                logging.warning(f"Failed to extract ID from {episode_link}: {e}")
                continue
    
    # Calculate total and assign counters
    total_episodes = len(episode_list)
    for i, (link, ep_id, _) in enumerate(episode_list):
        episode_list[i] = (link, ep_id, total_episodes - i)
    
    logging.info(f"Total episodes found: {total_episodes}")
    
    # Save episode list to file
    episodes_file = os.path.join(download_folder, EPISODE_LIST_FILENAME)
    try:
        with open(episodes_file, 'w', encoding='utf-8') as f:
            for episode_link, episode_id, counter in episode_list:
                filename = generate_filename(base_url, counter, episode_id, total_episodes)
                f.write(f"{filename}\t{episode_link}\n")
        
        logging.info(f"Episode list saved to {EPISODE_LIST_FILENAME}")
    except Exception as e:
        logging.error(f"Failed to save episode list: {e}")
    
    return episode_list, total_episodes


def check_existing_files(episode_list: List[Tuple[str, str, int]], download_folder: str, 
                         base_url: str, total_episodes: int) -> Tuple[bool, int]:
    """
    Check if any episode files already exist (ignoring .tmp files).
    Returns (overwrite_all, existing_count)
    """
    existing_files = []
    
    for episode_link, episode_id, counter in episode_list:
        filename = generate_filename(base_url, counter, episode_id, total_episodes)
        file_path = os.path.join(download_folder, filename)
        
        # Only check for final files, ignore .tmp files
        if os.path.exists(file_path):
            existing_files.append(filename)
    
    if existing_files:
        logging.info(f"Found {len(existing_files)} existing files")
        overwrite_all = show_overwrite_dialog(len(existing_files))
        return overwrite_all, len(existing_files)
    
    return True, 0  # No existing files, proceed


def download_audio(url: str, counter: int, episode_id: str, download_folder: str, 
                   total_episodes: int, base_url: str, overwrite: bool) -> DownloadResult:
    """Download audio file with retry mechanism to .tmp file, then atomic rename. Returns DownloadResult enum."""
    temp_path = None  # Initialize to avoid NameError in exception handler
    
    try:
        filename = generate_filename(base_url, counter, episode_id, total_episodes)
        file_path = os.path.join(download_folder, filename)
        temp_path = file_path + TMP_EXTENSION
        
        # Check if file exists and we're not overwriting
        if os.path.exists(file_path) and not overwrite:
            logging.info(f"Skipping existing file: {filename}")
            return DownloadResult.SKIPPED
        
        # Check disk space BEFORE download
        if not handle_disk_space_check(download_folder, "(before download)"):
            return DownloadResult.FAILED
        
        logging.info(f"Downloading: {filename}")
        
        # Download with retry to temporary file
        response = retry_request(url, stream=True)
        if not response:
            logging.error(f"Failed to download {filename} after all attempts")
            return DownloadResult.FAILED
        
        # Save to disk in chunks (to .tmp file)
        with open(temp_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
                f.write(chunk)
        
        # Atomic rename from .tmp to final filename
        os.rename(temp_path, file_path)
        
        logging.info(f"✓ Successfully downloaded: {filename}")
        
        # Check disk space AFTER download
        if not handle_disk_space_check(download_folder, "(after download)"):
            return DownloadResult.FAILED
        
        return DownloadResult.SUCCESS
        
    except Exception as e:
        logging.error(f"Unexpected error downloading {filename}: {e}")
        # Clean up temp file if it exists
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except:
                pass
        return DownloadResult.FAILED


def download_all_episodes(episode_list: List[Tuple[str, str, int]], download_folder: str, 
                          base_url: str, total_episodes: int, overwrite_all: bool) -> None:
    """Download all episodes from the generated list."""
    
    total = len(episode_list)
    successful = 0
    failed = 0
    skipped = 0
    
    logging.info(f"Starting download of {total} episodes...")
    
    for idx, (episode_link, episode_id, counter) in enumerate(episode_list, 1):
        logging.info(f"[{idx}/{total}] Processing episode: {episode_link}")
        
        # Get episode page with retry
        episode_response = retry_request(episode_link)
        if not episode_response:
            logging.error(f"Failed to get episode page: {episode_link}")
            failed += 1
            continue
        
        episode_soup = BeautifulSoup(episode_response.text, 'html.parser')
        
        # Find audio tags
        audio_tags = episode_soup.find_all(AUDIO_TAG)
        
        if not audio_tags:
            logging.warning(f"No audio tag found for episode: {episode_link}")
            failed += 1
            continue
        
        # Extract MP3 link
        audio_downloaded = False
        for audio in audio_tags:
            a_tag = audio.find('a')
            if a_tag and 'href' in a_tag.attrs:
                audio_href = a_tag['href']
                logging.debug(f"Found MP3 link: {audio_href}")
                
                # Attempt download
                result = download_audio(
                    audio_href, counter, episode_id, download_folder, 
                    total_episodes, base_url, overwrite_all
                )
                
                if result == DownloadResult.SUCCESS:
                    successful += 1
                    audio_downloaded = True
                elif result == DownloadResult.SKIPPED:
                    skipped += 1
                    audio_downloaded = True
                else:  # FAILED
                    # Check if user cancelled
                    logging.error("Download cancelled or failed")
                    # Print summary and exit
                    _print_summary(total, successful, skipped, failed)
                    return
                
                # Rate limiting
                time.sleep(RATE_LIMIT_DELAY)
                break
        
        if not audio_downloaded:
            logging.warning(f"Could not find MP3 link for episode: {episode_link}")
            failed += 1
    
    # Print summary
    _print_summary(total, successful, skipped, failed)


def _print_summary(total: int, successful: int, skipped: int, failed: int) -> None:
    """Print download summary."""
    logging.info(f"\n{'='*50}")
    logging.info("DOWNLOAD SUMMARY")
    logging.info(f"{'='*50}")
    logging.info(f"Total episodes: {total}")
    logging.info(f"Successful: {successful}")
    logging.info(f"Skipped: {skipped}")
    logging.info(f"Failed: {failed}")
    
    if failed > 0:
        logging.warning(f"\n⚠ {failed} episodes failed to download. Check log for details.")


def cleanup_after_success(download_folder: str) -> None:
    """Remove log and episodes.txt files after successful download completion."""
    try:
        log_file = os.path.join(download_folder, LOG_FILENAME)
        episodes_file = os.path.join(download_folder, EPISODE_LIST_FILENAME)
        
        if os.path.exists(log_file):
            os.remove(log_file)
            logging.info(f"Removed {LOG_FILENAME}")
        
        if os.path.exists(episodes_file):
            os.remove(episodes_file)
            logging.info(f"Removed {EPISODE_LIST_FILENAME}")
    except Exception as e:
        logging.warning(f"Failed to cleanup files: {e}")


if __name__ == "__main__":
    try:
        # Get URL from user - loop until valid URL is entered
        while True:
            base_url = get_podcast_url()
            
            # Check if user closed the window
            if base_url is None:
                logging.info("User closed window, exiting")
                exit(0)
            
            # Validate URL
            if validate_url(base_url):
                break  # Valid URL, continue with download
            # If invalid, loop will show dialog again
        
        # Extract podcast name for folder
        podcast_name = extract_podcast_name(base_url)
        download_folder = podcast_name
        
        # Create download folder
        if not os.path.exists(download_folder):
            os.makedirs(download_folder)
        
        # Setup logging
        setup_logging(download_folder)
        
        # Cleanup incomplete temporary files from previous runs
        cleanup_temp_files(download_folder)
        
        logging.info("="*50)
        logging.info("SKPODCASTY PODCAST DOWNLOADER")
        logging.info("="*50)
        logging.info(f"Podcast: {podcast_name}")
        logging.info(f"URL: {base_url}")
        
        # Get page count
        page_count = get_page_count(base_url)
        logging.info(f"Page count: {page_count}")
        
        # Fetch all episodes (optimized - single pass)
        episode_list, total_episodes = fetch_all_episodes(base_url, page_count, download_folder)
        
        if total_episodes == 0:
            logging.error("No episodes found!")
            messagebox.showerror("Error", "No episodes found at this URL!")
            exit(1)
        
        if not episode_list:
            logging.error("Failed to generate episode list!")
            messagebox.showerror("Error", "Failed to generate episode list!")
            exit(1)
        
        # Check for existing files
        overwrite_all, existing_count = check_existing_files(
            episode_list, download_folder, base_url, total_episodes
        )
        
        if existing_count > 0:
            if overwrite_all:
                logging.info("User chose to overwrite all existing files")
            else:
                logging.info("User chose to skip existing files")
        
        # Download all episodes
        download_all_episodes(episode_list, download_folder, base_url, total_episodes, overwrite_all)
        
        logging.info("\n✓ Download complete!")
        
        # Cleanup log and episodes.txt after successful completion
        cleanup_after_success(download_folder)
        
        messagebox.showinfo("Complete", "Download complete! Check log for details.")
        
    except KeyboardInterrupt:
        logging.info("\nDownload interrupted by user")
    except Exception as e:
        logging.error(f"Critical error: {e}", exc_info=True)
        messagebox.showerror("Critical Error", f"An unexpected error occurred:\n{e}")
