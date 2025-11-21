"""
Configuration file for skpodcasty podcast downloader.
Contains all constants, selectors, and settings.
"""

# HTML Selectors
PAGE_NUMBERS_SELECTOR = 'a.page-numbers'
AUDIO_TAG = 'audio'

# URL Validation
VALID_DOMAIN = 'skpodcasty.sk'
EPISODE_PATH_MARKER = '/epizoda/'

# Retry Settings
MAX_RETRY_ATTEMPTS = 3
RETRY_BACKOFF_FACTOR = 2  # Exponential backoff: 1s, 2s, 4s
INITIAL_RETRY_DELAY = 1  # seconds

# Download Settings
DOWNLOAD_CHUNK_SIZE = 8192  # bytes
RATE_LIMIT_DELAY = 1  # seconds between downloads

# Disk Space Settings
MIN_DISK_SPACE_MB = 100  # Minimum free space in megabytes

# File Naming
EPISODE_LIST_FILENAME = 'episodes.txt'
LOG_FILENAME = 'downloader.log'
AUDIO_EXTENSION = '.mp3'
TMP_EXTENSION = '.tmp'


# Logging Settings
LOG_FORMAT = '%(asctime)s - %(levelname)s - %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

# GUI Settings
WINDOW_WIDTH = 500
WINDOW_HEIGHT = 200
WINDOW_TITLE = "skpodcasty podcast downloader"
URL_PROMPT = "Enter podcast URL from skpodcasty.sk:"
DOWNLOAD_BUTTON_TEXT = "Download"

