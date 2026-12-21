"""Spracovanie podcastových RSS feedov a vyhľadávanie cez Apple Podcasts / iTunes API."""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from typing import List, Optional, Set, Tuple
from urllib.parse import urlencode

from src.config import AUDIO_EXTENSIONS
from src.http_client import HttpClient
from src.models import Episode
from src.utils import decode_response_text, normalize_url, slugify


class RssHandler:
    """Spracovanie podcastových RSS feedov a vyhľadanie feedu cez Apple Podcasts API."""

    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def parse_rss_url(self, rss_url: str) -> Tuple[str, List[Episode]]:
        """Stiahne a naparsuje RSS XML feed. Vracia (nazov_podcastu, zoznam_epizod)."""
        logging.info("Načítavam RSS feed: %s", rss_url)
        response = self.client.get(rss_url)
        if not response or self.client.is_cloudflare_challenge(response):
            logging.error("Nepodarilo sa stiahnuť RSS feed: %s", rss_url)
            return "", []

        raw_xml = decode_response_text(response).lstrip("\ufeff \t\r\n")
        raw_xml = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw_xml)

        try:
            root = ET.fromstring(raw_xml)
        except ET.ParseError as exc:
            logging.error("Chyba pri parsovaní RSS XML (%s): %s", rss_url, exc)
            return "", []

        channel = root.find("channel")
        if channel is None:
            for elem in root.iter():
                if elem.tag.lower().endswith("channel"):
                    channel = elem
                    break

        if channel is None:
            logging.error("RSS dokument neobsahuje element <channel>.")
            return "", []

        podcast_title = self._child_text(channel, "title")
        episodes: List[Episode] = []
        seen_audio: Set[str] = set()

        for item in channel:
            if not item.tag.lower().endswith("item"):
                continue

            title = self._child_text(item, "title") or "Bez názvu"
            pub_date = self._child_text(item, "pubdate")
            link = self._child_text(item, "link")
            audio_url, mime_type = self._extract_enclosure(item)

            if not audio_url:
                continue

            norm_audio = normalize_url(audio_url)
            if norm_audio in seen_audio:
                continue
            seen_audio.add(norm_audio)

            episodes.append(
                Episode(
                    title=title,
                    slug=slugify(title),
                    page_url=link,
                    audio_url=audio_url,
                    pub_date=pub_date,
                    mime_type=mime_type,
                )
            )

        logging.info(
            "RSS feed '%s' obsahuje %d stiahnuteľných epizód.",
            podcast_title or rss_url,
            len(episodes),
        )
        return podcast_title, episodes

    def find_rss_via_itunes(self, podcast_slug: str, page_title: str = "") -> Optional[str]:
        """Vyhľadá oficiálny RSS feed podcastu cez verejné Apple Podcasts / iTunes API."""
        candidates: List[str] = []
        if page_title:
            cleaned_title = re.split(
                r"\s*[\|–—-]\s*(?:skpodcasty|slovensk)", page_title, flags=re.I
            )[0].strip()
            if cleaned_title:
                candidates.append(cleaned_title)

        slug_query = podcast_slug.replace("-", " ").replace("_", " ").strip()
        if slug_query and slug_query.lower() not in [c.lower() for c in candidates]:
            candidates.append(slug_query)

        if not candidates:
            return None

        logging.info("Hľadám oficiálny RSS feed cez Apple Podcasts API (dopyty: %s)...", candidates)

        for query in candidates:
            for country in ("sk", "cz", "us"):
                params = urlencode(
                    {
                        "term": query,
                        "media": "podcast",
                        "entity": "podcast",
                        "country": country,
                        "limit": 10,
                    }
                )
                api_url = f"https://itunes.apple.com/search?{params}"
                resp = self.client.get(api_url, max_attempts=2)
                if not resp:
                    continue

                try:
                    data = resp.json()
                except ValueError:
                    continue

                results = data.get("results", [])
                best_match = self._pick_best_itunes_match(results, query, slug_query)
                if best_match and best_match.get("feedUrl"):
                    logging.info(
                        "Nájdený zhodný podcast v Apple Podcasts: '%s' -> %s",
                        best_match.get("collectionName"),
                        best_match.get("feedUrl"),
                    )
                    return str(best_match["feedUrl"])

        logging.warning("Nepodarilo sa nájsť spoľahlivú zhodu v Apple Podcasts API.")
        return None

    @staticmethod
    def _pick_best_itunes_match(
        results: List[dict],
        query: str,
        slug_query: str,
    ) -> Optional[dict]:
        """Vyberie najpresnejšiu zhodu podcastu podľa normalizovaného názvu."""
        targets = {
            slugify(query).replace("-", " "),
            slugify(slug_query).replace("-", " "),
        }
        targets.discard("")

        best_item: Optional[dict] = None
        best_score = 0.0

        for item in results:
            feed_url = item.get("feedUrl")
            name = item.get("collectionName") or item.get("trackName") or ""
            if not feed_url or not name:
                continue

            norm_name = slugify(name).replace("-", " ")
            name_words = set(norm_name.split())

            for target in targets:
                target_words = set(target.split())
                if not target_words:
                    continue

                if norm_name == target:
                    score = 1.0
                elif target in norm_name or norm_name in target:
                    overlap = len(name_words & target_words) / max(len(name_words), len(target_words))
                    score = 0.75 + 0.2 * overlap
                else:
                    union = name_words | target_words
                    score = len(name_words & target_words) / len(union) if union else 0.0

                if score > best_score:
                    best_score = score
                    best_item = item

        return best_item if best_score >= 0.70 else None

    @staticmethod
    def _child_text(parent: ET.Element, tag_name_lower: str) -> str:
        """Vráti text prvého dieťaťa zhodného s názvom tagu (nezávisle od namespace)."""
        for child in parent:
            local = child.tag.split("}")[-1].lower()
            if local == tag_name_lower and child.text:
                return child.text.strip()
        return ""

    @staticmethod
    def _extract_enclosure(item: ET.Element) -> Tuple[str, str]:
        """Nájde URL audio súboru v <enclosure> alebo <media:content>."""
        for child in item:
            local = child.tag.split("}")[-1].lower()
            if local == "enclosure":
                url = child.attrib.get("url", "").strip()
                mime = child.attrib.get("type", "").strip()
                if url:
                    return url, mime
            elif local == "content":
                url = child.attrib.get("url", "").strip()
                mime = child.attrib.get("type", "").strip()
                if url and (
                    "audio" in mime.lower() or any(ext in url.lower() for ext in AUDIO_EXTENSIONS)
                ):
                    return url, mime
        return "", ""
