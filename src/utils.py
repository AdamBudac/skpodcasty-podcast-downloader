"""Pomocné funkcie pre text, URL, súbory, kontrolu disku a systémové akcie."""

from __future__ import annotations

import html
import logging
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from typing import Optional, Tuple
from urllib.parse import urlparse, urlunparse

import requests

from src.config import (
    AUDIO_EXTENSIONS,
    CFG,
    CONTENT_TYPE_TO_EXT,
    KNOWN_RSS_HOST_MARKERS,
)
from src.models import Episode


def remove_diacritics(text: str) -> str:
    """Odstráni diakritiku (napr. 'Ekonómia ľudskou rečou' -> 'Ekonomia ludskou recou')."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def slugify(text: str, max_length: int = CFG.MAX_SLUG_LENGTH) -> str:
    """Vytvorí bezpečný názov pre súborový systém bez diakritiky a špeciálnych znakov."""
    clean = remove_diacritics(html.unescape(text or "")).lower().strip()
    clean = re.sub(r"[^a-z0-9]+", "-", clean).strip("-")
    if len(clean) > max_length:
        clean = clean[:max_length].rstrip("-")
    return clean or "epizoda"


def normalize_url(url: str) -> str:
    """Normalizuje URL pre spoľahlivú deduplikáciu (odstráni fragment a koncovú lomku)."""
    parsed = urlparse(url.strip())
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, ""))


def decode_response_text(response: requests.Response) -> str:
    """
    Spoľahlivo dekóduje text HTTP odpovede ako UTF-8, ak server neposlal explicitný charset.
    Opravuje predvolené správanie knižnice requests (ISO-8859-1 pre text/html).
    """
    content_type = (response.headers.get("Content-Type") or "").lower()
    if "charset=" not in content_type:
        try:
            return response.content.decode("utf-8")
        except UnicodeDecodeError:
            response.encoding = response.apparent_encoding or "utf-8"
            return response.text
    return response.text


def extract_podcast_slug(url: str) -> str:
    """Extrahuje bezpečný názov (slug) podcastu z URL."""
    parsed = urlparse(url.strip())
    parts = [p for p in parsed.path.split("/") if p]

    if "podcasty" in parts:
        idx = parts.index("podcasty")
        if idx + 1 < len(parts):
            return slugify(parts[idx + 1])

    if parts:
        for part in reversed(parts):
            if part.lower() not in ("rss", "feed", "podcast", "rss.xml", "feed.xml", "index.xml"):
                return slugify(part)

    return slugify(parsed.netloc or "podcast")


def is_probably_rss_url(url: str) -> bool:
    """Zistí, či URL vyzerá ako priamy RSS feed."""
    low = url.lower().strip()
    if CFG.VALID_DOMAIN in low and "/podcasty/" in low and not low.endswith((".xml", ".rss")):
        return False
    return any(marker in low for marker in KNOWN_RSS_HOST_MARKERS)


def is_valid_input_url(url: str) -> Tuple[bool, str]:
    """
    Overí formát zadanej URL (skpodcasty.sk/podcasty/... alebo ľubovoľný RSS feed).
    Vracia (je_platna, chybova_hlaska).
    """
    url = (url or "").strip()
    if not url:
        return False, "URL nemôže byť prázdna."

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Zadaj platnú URL začínajúcu na https:// alebo http://."

    if CFG.VALID_DOMAIN in parsed.netloc.lower():
        parts = [p for p in parsed.path.split("/") if p]
        if "podcasty" in parts:
            idx = parts.index("podcasty")
            if idx + 1 >= len(parts) or not parts[idx + 1].strip():
                return (
                    False,
                    "URL musí obsahovať názov podcastu!\n"
                    "Príklad: https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou",
                )
        elif not is_probably_rss_url(url):
            return (
                False,
                "URL z skpodcasty.sk musí viesť na konkrétny podcast (/podcasty/nazov-podcastu) "
                "alebo priamo na RSS feed.",
            )

    return True, ""


def detect_audio_extension(audio_url: str, mime_type: str = "", content_type: str = "") -> str:
    """Určí správnu príponu audio súboru podľa URL alebo hlavičky Content-Type."""
    path = urlparse(audio_url).path.lower()
    for ext in AUDIO_EXTENSIONS:
        if path.endswith(ext):
            return ext

    for ctype in (content_type, mime_type):
        if ctype:
            base_type = ctype.split(";")[0].strip().lower()
            if base_type in CONTENT_TYPE_TO_EXT:
                return CONTENT_TYPE_TO_EXT[base_type]

    return CFG.DEFAULT_AUDIO_EXT


def generate_episode_filename(
    podcast_slug: str,
    episode: Episode,
    total_episodes: int,
    extension: Optional[str] = None,
) -> str:
    """Vygeneruje jednotný názov súboru: <podcast>_<001>_<slug>.<ext>."""
    digits = max(3, len(str(max(1, total_episodes))))
    counter_str = str(episode.counter).zfill(digits)
    ext = extension or detect_audio_extension(episode.audio_url, episode.mime_type)
    ep_slug = slugify(episode.slug or episode.title)
    return f"{podcast_slug}_{counter_str}_{ep_slug}{ext}"


def cleanup_temp_files(download_folder: str) -> None:
    """Odstráni nedokončené .tmp súbory z priečinka."""
    if not os.path.exists(download_folder):
        return
    try:
        tmp_files = [f for f in os.listdir(download_folder) if f.endswith(CFG.TMP_EXTENSION)]
        if tmp_files:
            logging.info("Čistím %d nedokončených dočasných (.tmp) súborov...", len(tmp_files))
            for fname in tmp_files:
                try:
                    os.remove(os.path.join(download_folder, fname))
                except OSError as exc:
                    logging.warning("Nepodarilo sa odstrániť %s: %s", fname, exc)
    except OSError as exc:
        logging.error("Chyba pri čistení dočasných súborov: %s", exc)


def check_disk_space(path: str, min_space_mb: int = CFG.MIN_DISK_SPACE_MB) -> Tuple[bool, float]:
    """Skontroluje voľné miesto na disku. Vracia (je_dostatok, volne_mb)."""
    try:
        target = path if os.path.exists(path) else os.path.dirname(os.path.abspath(path)) or "."
        stat = shutil.disk_usage(target)
        free_mb = stat.free / (1024 * 1024)
        return (free_mb >= min_space_mb), free_mb
    except OSError as exc:
        logging.warning("Nepodarilo sa overiť miesto na disku: %s", exc)
        return True, -1.0


def format_bytes(num_bytes: int) -> str:
    """Naformátuje veľkosť súboru do čitateľnej podoby (KB / MB / GB)."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    if num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB"


def open_folder_in_file_manager(path: str) -> bool:
    """Otvorí zadaný priečinok v systémovom správcovi súborov."""
    target = os.path.abspath(path)
    if not os.path.isdir(target):
        return False
    try:
        if sys.platform == "win32":
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
        return True
    except OSError:
        return False
