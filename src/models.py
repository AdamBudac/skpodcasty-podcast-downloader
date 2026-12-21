"""Dátové modely a výčtové typy pre SKPodcasty Downloader."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DownloadResult(Enum):
    """Výsledok pokusu o stiahnutie jednej epizódy."""

    SUCCESS = "success"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScrapeStrategy(Enum):
    """Stratégia získania zoznamu epizód."""

    AUTO = "auto"          # RSS na stránke -> HTML scraping -> iTunes RSS fallback
    WEB_ONLY = "web"       # Len HTML scraping z skpodcasty.sk
    RSS_DIRECT = "rss"     # Priamo zadaný RSS feed alebo vyhľadanie cez iTunes


@dataclass
class Episode:
    """Reprezentácia jednej podcastovej epizódy."""

    title: str
    slug: str
    page_url: str = ""
    audio_url: str = ""
    pub_date: str = ""
    mime_type: str = ""
    counter: int = 0       # Chronologické číslo (1 = najstaršia, N = najnovšia)


@dataclass
class DownloadSummary:
    """Súhrnné štatistiky po dokončení sťahovania."""

    total: int = 0
    successful: int = 0
    skipped: int = 0
    failed: int = 0
    cancelled: bool = False
    source_used: str = ""
    download_folder: str = ""
