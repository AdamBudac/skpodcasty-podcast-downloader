"""Centrálna konfigurácia, konštanty a farebná téma aplikácie."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class Config:
    """Centrálna konfigurácia sťahovača."""

    # Doména a cesty
    VALID_DOMAIN: str = "skpodcasty.sk"
    EPISODE_PATH_MARKERS: Tuple[str, ...] = ("/epizoda/", "/epizody/", "/episode/", "/episodes/")

    # HTTP hlavičky simulujúce bežný prehliadač (Chrome na Windows)
    DEFAULT_HEADERS: Tuple[Tuple[str, str], ...] = (
        (
            "User-Agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36",
        ),
        (
            "Accept",
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,*/*;q=0.8",
        ),
        ("Accept-Language", "sk-SK,sk;q=0.9,cs;q=0.8,en-US;q=0.7,en;q=0.6"),
        ("Cache-Control", "no-cache"),
        ("Upgrade-Insecure-Requests", "1"),
    )

    # Opakovanie požiadaviek (exponential backoff)
    REQUEST_TIMEOUT: int = 30
    MAX_RETRY_ATTEMPTS: int = 3
    RETRY_BACKOFF_FACTOR: int = 2
    INITIAL_RETRY_DELAY: float = 1.0

    # Sťahovanie a ochrana pred preťažením servera
    DOWNLOAD_CHUNK_SIZE: int = 32768  # 32 KB pre rýchlejšie sťahovanie
    RATE_LIMIT_DELAY: float = 0.5     # sekundy medzi požiadavkami
    MAX_PAGES_SAFETY_LIMIT: int = 250 # poistka proti nekonečnej slučke pri stránkovaní

    # Kontrola miesta na disku
    MIN_DISK_SPACE_MB: int = 100

    # Názvy súborov a limity
    EPISODE_LIST_FILENAME: str = "episodes.txt"
    LOG_FILENAME: str = "downloader.log"
    DEBUG_HTML_FILENAME: str = "debug_page.html"
    DEFAULT_AUDIO_EXT: str = ".mp3"
    TMP_EXTENSION: str = ".tmp"
    MAX_SLUG_LENGTH: int = 90

    # Logovanie
    LOG_FORMAT: str = "%(asctime)s - %(levelname)s - %(message)s"
    LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    GUI_LOG_DATE_FORMAT: str = "%H:%M:%S"

    # GUI nastavenia (logické pixely pri 96 DPI, automaticky škálované pre HiDPI)
    WINDOW_TITLE: str = "SKPodcasty Downloader"
    WINDOW_WIDTH: int = 960
    WINDOW_HEIGHT: int = 720


CFG = Config()

URL_PLACEHOLDER = "Zadajte URL podcastu"

# Známe domény a prípony pre detekciu priamych audio odkazov
AUDIO_EXTENSIONS: Tuple[str, ...] = (".mp3", ".m4a", ".ogg", ".wav", ".aac", ".opus")

KNOWN_AUDIO_HOST_MARKERS: Tuple[str, ...] = (
    "anchor.fm/s/",
    "d3ctxlq1ktw2nl.cloudfront.net",
    "traffic.megaphone.fm",
    "megaphone.fm",
    "buzzsprout.com",
    "podbean.com",
    "dts.podtrac.com",
    "traffic.libsyn.com",
    "chtbl.com",
    "chrt.fm",
    "op3.dev",
    "pdst.fm",
    "mgln.ai",
    "api.spreaker.com",
    "feeds.soundcloud.com",
    "media.transistor.fm",
    "audio.simplecast.com",
    "cdn.simplecast.com",
    "anchor.fm",
    "podmaz.sk",
    "skpodcasty.sk/wp-content/uploads",
)

KNOWN_RSS_HOST_MARKERS: Tuple[str, ...] = (
    "/rss",
    "/feed",
    ".rss",
    ".xml",
    "anchor.fm/s/",
    "feeds.buzzsprout.com",
    "feeds.simplecast.com",
    "feeds.megaphone.fm",
    "feeds.transistor.fm",
    "feeds.acast.com",
    "feeds.captivate.fm",
    "feed.podbean.com",
    "spreaker.com/show/",
)

CONTENT_TYPE_TO_EXT: Dict[str, str] = {
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/m4a": ".m4a",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg",
    "audio/opus": ".opus",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


@dataclass(frozen=True)
class UITheme:
    """Farebná paleta moderného tmavého rozhrania (Dark Slate)."""

    bg: str = "#0F172A"
    header_bg: str = "#131C31"
    card_bg: str = "#162033"
    card_border: str = "#26334A"
    divider: str = "#233047"

    text: str = "#E2E8F0"
    text_secondary: str = "#CBD5E1"
    text_muted: str = "#94A3B8"
    placeholder: str = "#64748B"

    input_bg: str = "#0D1526"
    input_border: str = "#334155"
    input_focus: str = "#3B82F6"
    input_disabled_bg: str = "#111A2C"

    accent: str = "#3B82F6"
    accent_hover: str = "#2563EB"
    accent_active: str = "#1D4ED8"
    accent_soft: str = "#172554"
    accent_text: str = "#93C5FD"

    secondary_bg: str = "#1E293B"
    secondary_hover: str = "#29374E"
    secondary_active: str = "#334155"
    secondary_border: str = "#334155"

    danger: str = "#DC2626"
    danger_hover: str = "#B91C1C"
    danger_active: str = "#991B1B"
    danger_soft: str = "#3B161B"
    danger_text: str = "#FCA5A5"

    success_soft: str = "#0F2E24"
    success_text: str = "#6EE7B7"

    warning_soft: str = "#332510"
    warning_text: str = "#FCD34D"

    neutral_soft: str = "#1E293B"
    neutral_text: str = "#CBD5E1"

    disabled_bg: str = "#1E293B"
    disabled_fg: str = "#475569"

    progress_track: str = "#1E293B"
    progress_fill: str = "#3B82F6"

    log_bg: str = "#090F1D"
    log_fg: str = "#E2E8F0"
    log_ts: str = "#64748B"
    log_info: str = "#CBD5E1"
    log_success: str = "#34D399"
    log_warning: str = "#FBBF24"
    log_error: str = "#F87171"
    log_select: str = "#1E3A5F"


THEME = UITheme()
