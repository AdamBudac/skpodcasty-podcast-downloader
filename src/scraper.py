"""Adaptívny HTML scraper pre skpodcasty.sk."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, urldefrag, urlencode, urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

from src.config import AUDIO_EXTENSIONS, CFG, KNOWN_AUDIO_HOST_MARKERS
from src.http_client import HttpClient
from src.models import Episode
from src.utils import decode_response_text, normalize_url, remove_diacritics, slugify


class SkPodcastyScraper:
    """
    Adaptívny crawler pre skpodcasty.sk.
    Rozpoznáva RSS odkazy na stránke, stránkovanie (?page=, /page/, /epage/, ?strana=, rel="next"),
    výpis epizód (#epizody) aj priame audio odkazy v HTML/JSON-LD/inline skriptoch.
    """

    def __init__(
        self,
        client: HttpClient,
        save_debug_html: bool = False,
        download_folder: str = ".",
    ) -> None:
        self.client = client
        self.save_debug_html = save_debug_html
        self.download_folder = download_folder

    def inspect_podcast_page(
        self, base_url: str
    ) -> Tuple[Optional[BeautifulSoup], str, Optional[str], bool]:
        """
        Stiahne úvodnú stránku podcastu.
        Vracia: (soup, page_title, discovered_rss_url, was_cloudflare_blocked)
        """
        response = self.client.get(base_url)
        if not response:
            return None, "", None, False

        if self.client.is_cloudflare_challenge(response):
            self._maybe_save_debug(decode_response_text(response), "cloudflare_block.html")
            return None, "", None, True

        raw_html = decode_response_text(response)

        if self.save_debug_html:
            self._maybe_save_debug(raw_html, CFG.DEBUG_HTML_FILENAME)

        soup = BeautifulSoup(raw_html, "html.parser")
        page_title = self._extract_page_title(soup)
        rss_url = self.discover_rss_in_html(soup, raw_html, base_url)
        return soup, page_title, rss_url, False

    def discover_rss_in_html(
        self, soup: BeautifulSoup, raw_html: str, base_url: str
    ) -> Optional[str]:
        """Hľadá priamy RSS feed podcastu v hlavičke, odkazoch alebo skriptoch stránky."""
        rss_mime_types = (
            "application/rss+xml",
            "application/atom+xml",
            "application/xml",
            "text/xml",
        )
        for link in soup.find_all("link", href=True):
            rels = [r.lower() for r in (link.get("rel") or [])]
            ltype = (link.get("type") or "").split(";")[0].strip().lower()
            if "alternate" in rels and (
                ltype in rss_mime_types or "rss" in ltype or "atom" in ltype
            ):
                href = urljoin(base_url, link["href"].strip())
                if not self._is_generic_site_feed(href):
                    logging.info("Nájdený RSS link v <head>: %s", href)
                    return href

        json_rss_patterns = (
            r'"(?:feedUrl|rssUrl|rss_url|feed_url|rssFeed|rss)"\s*:\s*"(https?:\\?/\\?/[^"]+)"',
            r"(https?://anchor\.fm/s/[a-zA-Z0-9]+/podcast/rss)",
            r"(https?://feeds\.[a-zA-Z0-9.-]+/[a-zA-Z0-9._/-]+)",
        )
        for pattern in json_rss_patterns:
            match = re.search(pattern, raw_html)
            if match:
                candidate = match.group(1).replace(r"\/", "/")
                if not self._is_generic_site_feed(candidate):
                    logging.info("Nájdený RSS feed v skriptoch stránky: %s", candidate)
                    return candidate

        return None

    def crawl_all_pages(
        self,
        base_url: str,
        first_soup: BeautifulSoup,
        podcast_slug: str,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> List[Episode]:
        """
        Prejde všetky podstránky podcastu a zozbiera unikátne epizódy
        výhradne z hlavnej obsahovej sekcie výpisu (#epizody), bez hero sekcie.
        """
        episodes: List[Episode] = []
        seen_episode_keys: Set[str] = set()
        visited_pages: Set[str] = set()

        clean_base_url, _ = urldefrag(base_url)
        pages_to_visit: List[str] = [clean_base_url]
        queued_pages: Set[str] = {normalize_url(clean_base_url)}
        known_total_pages: int = 1

        page_idx = 0
        while pages_to_visit and page_idx < CFG.MAX_PAGES_SAFETY_LIMIT:
            if self.client.stop_event.is_set():
                break

            current_url = pages_to_visit.pop(0)
            norm_page = normalize_url(current_url)
            if norm_page in visited_pages:
                continue
            visited_pages.add(norm_page)
            page_idx += 1

            total_hint = max(known_total_pages, page_idx + len(pages_to_visit))
            msg = f"Skenujem podstránku {page_idx}/{total_hint}: {current_url}"
            logging.info(msg)
            if progress_cb:
                progress_cb(msg)

            if page_idx == 1 and first_soup is not None:
                soup = first_soup
            else:
                self.client.sleep_interruptible(CFG.RATE_LIMIT_DELAY)
                if self.client.stop_event.is_set():
                    break
                resp = self.client.get(current_url, referer=clean_base_url)
                if not resp or self.client.is_cloudflare_challenge(resp):
                    logging.warning("Nepodarilo sa načítať podstránku %s, preskakujem.", current_url)
                    continue
                raw_html = decode_response_text(resp)
                soup = BeautifulSoup(raw_html, "html.parser")

            listing_nodes, _ = self._locate_listing_scope(soup, current_url, podcast_slug)

            found_on_page = self._extract_episodes_from_listing(
                soup, listing_nodes, current_url, podcast_slug
            )
            added_count = 0
            for ep in found_on_page:
                key = normalize_url(ep.audio_url or ep.page_url)
                if not key or key in seen_episode_keys:
                    continue
                seen_episode_keys.add(key)
                episodes.append(ep)
                added_count += 1

            logging.info(
                "Podstránka %d: nájdených %d nových epizód (spolu %d).",
                page_idx,
                added_count,
                len(episodes),
            )

            discovered_pages, detected_max_page = self._discover_pagination_urls(
                soup, current_url, clean_base_url
            )
            if detected_max_page > known_total_pages:
                known_total_pages = detected_max_page
                logging.info("Rozpoznaných celkom %d podstránok stránkovania.", known_total_pages)

            for next_url in discovered_pages:
                norm_next = normalize_url(next_url)
                if norm_next not in visited_pages and norm_next not in queued_pages:
                    queued_pages.add(norm_next)
                    pages_to_visit.append(next_url)

        return episodes

    def resolve_episode_audio_url(self, episode: Episode, referer: str) -> Optional[str]:
        """Ak epizóda zatiaľ nemá priamy audio odkaz, načíta jej detailnú stránku a extrahuje audio."""
        if episode.audio_url:
            return episode.audio_url
        if not episode.page_url:
            return None

        resp = self.client.get(episode.page_url, referer=referer)
        if not resp or self.client.is_cloudflare_challenge(resp):
            return None

        raw_html = decode_response_text(resp)
        soup = BeautifulSoup(raw_html, "html.parser")

        if not episode.title or episode.title == episode.slug:
            h1 = soup.find("h1")
            if h1 and h1.get_text(strip=True):
                episode.title = h1.get_text(strip=True)

        audio_url = self.extract_audio_url_from_page(soup, raw_html, episode.page_url)
        if audio_url:
            episode.audio_url = audio_url
        return audio_url

    def extract_audio_url_from_page(
        self, soup: BeautifulSoup, raw_html: str, page_url: str
    ) -> Optional[str]:
        """Viacstupňová extrakcia priameho audio odkazu z HTML detailu epizódy."""
        for audio in soup.find_all("audio"):
            for attr in ("src", "data-src", "data-audio", "data-url"):
                val = (audio.get(attr) or "").strip()
                if val:
                    return urljoin(page_url, val)

            source = audio.find("source", src=True)
            if source and source["src"].strip():
                return urljoin(page_url, source["src"].strip())

            a_tag = audio.find("a", href=True)
            if a_tag and a_tag["href"].strip():
                return urljoin(page_url, a_tag["href"].strip())

        data_attrs = (
            "data-audio",
            "data-audio-url",
            "data-audio-src",
            "data-mp3",
            "data-src",
            "data-stream-url",
            "data-enclosure",
            "data-episode-audio",
        )
        for attr in data_attrs:
            tag = soup.find(attrs={attr: True})
            if tag:
                val = (tag.get(attr) or "").strip()
                if val.startswith(("http://", "https://", "/")):
                    return urljoin(page_url, val)

        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                ld_data = json.loads(script.string)
                found = self._find_audio_in_json(ld_data)
                if found:
                    return urljoin(page_url, found)
            except ValueError:
                continue

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if self._looks_like_audio_url(href):
                return urljoin(page_url, href)

        unescaped_html = raw_html.replace(r"\/", "/").replace("&amp;", "&")
        audio_regex = re.compile(
            r"""https?://[^\s"'<>\\)]+\.(?:mp3|m4a|ogg|wav|aac)(?:\?[^\s"'<>\\)]*)?""",
            re.IGNORECASE,
        )
        for match in audio_regex.finditer(unescaped_html):
            candidate = match.group(0).rstrip(".,;}")
            if not any(bad in candidate.lower() for bad in ("favicon", "logo", "icon", ".css", ".js")):
                return candidate

        json_key_regex = re.compile(
            r'"(?:audioUrl|audio_url|enclosureUrl|enclosure_url|mediaUrl|media_url|mp3Url|contentUrl)"'
            r'\s*:\s*"(https?://[^"]+)"',
            re.IGNORECASE,
        )
        match = json_key_regex.search(unescaped_html)
        if match:
            return match.group(1)

        return None

    def _is_episode_link(self, full_url: str, podcast_slug: str) -> bool:
        """Overí, či URL smeruje na detail epizódy daného podcastu."""
        parsed = urlparse(full_url)
        if CFG.VALID_DOMAIN not in parsed.netloc.lower():
            return False

        path_low = parsed.path.lower()
        if any(marker in path_low for marker in CFG.EPISODE_PATH_MARKERS):
            return True

        parts = [p for p in parsed.path.split("/") if p]
        if (
            len(parts) >= 3
            and parts[0].lower() == "podcasty"
            and parts[1].lower() == podcast_slug.lower()
        ):
            if parts[2].lower() not in ("page", "epage", "strana", "stranka"):
                return True

        return False

    def _has_episode_links(self, node: object, current_url: str, podcast_slug: str) -> bool:
        """Zistí, či zadaný HTML uzol obsahuje aspoň jeden odkaz na epizódu."""
        if not hasattr(node, "find_all"):
            return False
        for a in node.find_all("a", href=True):  # type: ignore[attr-defined]
            raw_href = a["href"].strip()
            if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:")):
                continue
            if self._is_episode_link(urljoin(current_url, raw_href), podcast_slug):
                return True
        return False

    def _locate_listing_scope(
        self,
        soup: BeautifulSoup,
        current_url: str,
        podcast_slug: str,
    ) -> Tuple[List[object], bool]:
        """Nájde kontajner so samotným výpisom epizód (#epizody) a preskočí hero sekciu."""
        anchor = soup.find(id=re.compile(r"^(?:epizody|episodes)$", re.I))
        if anchor is not None:
            if self._has_episode_links(anchor, current_url, podcast_slug):
                return [anchor], True

            curr = anchor
            for _ in range(3):
                siblings = [s for s in curr.find_next_siblings() if hasattr(s, "find_all")]
                if any(self._has_episode_links(s, current_url, podcast_slug) for s in siblings):
                    return siblings, True
                parent = curr.parent
                if parent is None or parent.name in ("body", "html", "[document]", "main"):
                    break
                if parent.find("h1") is not None:
                    break
                curr = parent

        for nav in soup.find_all("nav"):
            aria = remove_diacritics(nav.get("aria-label") or "").lower()
            nav_text = remove_diacritics(nav.get_text(" ", strip=True)).lower()
            if "epizod" in aria or re.search(r"(?:strana|page)\s+\d+\s+(?:z|of|/)\s+\d+", nav_text):
                parent = nav.parent
                while parent is not None and parent.name not in ("body", "html", "[document]"):
                    if parent.find("h1") is not None:
                        break
                    if self._has_episode_links(parent, current_url, podcast_slug):
                        return [parent], True
                    parent = parent.parent

        return [soup], False

    def _build_episode_from_anchor(self, a: object, full_url: str, current_url: str) -> Episode:
        """Vytvorí objekt Episode z HTML odkazu <a> a jeho okolitej karty."""
        parsed = urlparse(full_url)
        parts = [p for p in parsed.path.split("/") if p]
        ep_slug = parts[-1] if parts else slugify(full_url)
        ep_title = a.get_text(" ", strip=True) or ep_slug  # type: ignore[attr-defined]

        if len(ep_title) < 3 or ep_title.lower() in ("vypočuť", "prehrať", "play", "detail"):
            parent_heading = a.find_parent(["article", "li", "div"])  # type: ignore[attr-defined]
            if parent_heading:
                heading = parent_heading.find(["h2", "h3", "h4"])
                if heading and heading.get_text(strip=True):
                    ep_title = heading.get_text(strip=True)

        direct_audio = ""
        card = a.find_parent(["article", "li", "section"])  # type: ignore[attr-defined]
        if card:
            card_audio = self.extract_audio_url_from_page(card, str(card), current_url)
            if card_audio:
                direct_audio = card_audio

        return Episode(
            title=ep_title,
            slug=slugify(ep_slug),
            page_url=full_url,
            audio_url=direct_audio,
        )

    def _extract_episodes_from_listing(
        self,
        soup: BeautifulSoup,
        listing_nodes: List[object],
        current_url: str,
        podcast_slug: str,
    ) -> List[Episode]:
        """Extrahuje zoznam epizód zo sekcie výpisu (#epizody) na jednej podstránke."""
        found: List[Episode] = []
        seen_urls: Set[str] = set()

        jsonld_by_url: Dict[str, Episode] = {}
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
                for ep in self._extract_episodes_from_jsonld(data, current_url):
                    key = normalize_url(ep.page_url or ep.audio_url)
                    if key and key not in jsonld_by_url:
                        jsonld_by_url[key] = ep
            except ValueError:
                continue

        for node in listing_nodes:
            for a in node.find_all("a", href=True):  # type: ignore[attr-defined]
                raw_href = a["href"].strip()
                if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:")):
                    continue

                full_url = urljoin(current_url, raw_href)
                if not self._is_episode_link(full_url, podcast_slug):
                    continue

                norm_ep = normalize_url(full_url)
                if norm_ep in seen_urls:
                    continue
                seen_urls.add(norm_ep)

                ep = self._build_episode_from_anchor(a, full_url, current_url)

                ld_ep = jsonld_by_url.get(norm_ep)
                if ld_ep:
                    if not ep.audio_url and ld_ep.audio_url:
                        ep.audio_url = ld_ep.audio_url
                    if not ep.pub_date and ld_ep.pub_date:
                        ep.pub_date = ld_ep.pub_date

                found.append(ep)

        if not found and jsonld_by_url:
            found.extend(jsonld_by_url.values())

        return found

    def _discover_pagination_urls(
        self,
        soup: BeautifulSoup,
        current_url: str,
        base_url: str,
    ) -> Tuple[List[str], int]:
        """Dynamicky objaví všetky nasledujúce podstránky stránkovania."""
        discovered: List[str] = []
        discovered_norm: Set[str] = set()
        base_parsed = urlparse(base_url)
        base_path_prefix = base_parsed.path.rstrip("/")

        def add_candidate(href: str) -> None:
            full, _ = urldefrag(urljoin(current_url, href.strip()))
            parsed = urlparse(full)
            if parsed.netloc.lower() != base_parsed.netloc.lower():
                return
            if not parsed.path.rstrip("/").startswith(base_path_prefix):
                return
            if any(marker in parsed.path.lower() for marker in CFG.EPISODE_PATH_MARKERS):
                return
            norm = normalize_url(full)
            if norm not in discovered_norm:
                discovered_norm.add(norm)
                discovered.append(full)

        for tag in soup.find_all(["link", "a"], rel=True, href=True):
            rels = [r.lower() for r in (tag.get("rel") or [])]
            if "next" in rels:
                add_candidate(tag["href"])

        numbered_pages: Dict[int, str] = {}
        path_page_pattern = re.compile(r"/(?:epage|page|strana|stranka)/(\d+)/?$", re.I)
        page_query_keys = ("page", "epage", "p", "strana", "pg")
        next_candidates: List[str] = []

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("#", "javascript:")):
                continue

            full, _ = urldefrag(urljoin(current_url, href))
            parsed = urlparse(full)
            if parsed.netloc.lower() != base_parsed.netloc.lower():
                continue
            if not parsed.path.rstrip("/").startswith(base_path_prefix):
                continue
            if any(marker in parsed.path.lower() for marker in CFG.EPISODE_PATH_MARKERS):
                continue

            classes = " ".join(a.get("class") or []).lower()
            text_clean = remove_diacritics(a.get_text(" ", strip=True) or "").lower()
            aria_clean = remove_diacritics(a.get("aria-label") or "").lower()

            if any(
                key in text_clean or key in aria_clean or key in classes
                for key in ("dals", "next", "→", "»", "›")
            ):
                next_candidates.append(full)

            matched_num: Optional[int] = None
            qs = parse_qs(parsed.query)
            for key in page_query_keys:
                if key in qs and qs[key] and qs[key][0].isdigit():
                    matched_num = int(qs[key][0])
                    break

            if matched_num is None:
                match = path_page_pattern.search(parsed.path)
                if match:
                    matched_num = int(match.group(1))

            if matched_num and matched_num > 1:
                numbered_pages[matched_num] = full

        detected_max_page = max(numbered_pages.keys()) if numbered_pages else 1
        for nav in soup.find_all("nav"):
            nav_text = remove_diacritics(nav.get_text(" ", strip=True)).lower()
            m_total = re.search(r"(?:strana|page)\s+\d+\s+(?:z|of|/)\s+(\d+)", nav_text)
            if m_total:
                total_from_text = int(m_total.group(1))
                if total_from_text > detected_max_page:
                    detected_max_page = total_from_text

        if detected_max_page > 1:
            capped_max = min(detected_max_page, CFG.MAX_PAGES_SAFETY_LIMIT)
            sample_item = next(iter(numbered_pages.items()), None)

            for num in range(2, capped_max + 1):
                if num in numbered_pages:
                    add_candidate(numbered_pages[num])
                elif sample_item is not None:
                    sample_num, sample_url = sample_item
                    constructed = self._construct_numbered_page(sample_url, sample_num, num)
                    if constructed:
                        add_candidate(constructed)
                else:
                    base_qs = parse_qs(base_parsed.query, keep_blank_values=True)
                    base_qs["page"] = [str(num)]
                    fallback_url = urlunparse(
                        base_parsed._replace(query=urlencode(base_qs, doseq=True), fragment="")
                    )
                    add_candidate(fallback_url)

        for nxt in next_candidates:
            add_candidate(nxt)

        return discovered, detected_max_page

    @staticmethod
    def _construct_numbered_page(sample_url: str, sample_num: int, target_num: int) -> Optional[str]:
        """Z ukážkovej URL vygeneruje URL pre zadané číslo strany."""
        clean_sample, _ = urldefrag(sample_url)
        parsed = urlparse(clean_sample)

        qs = parse_qs(parsed.query, keep_blank_values=True)
        for key in ("page", "epage", "p", "strana", "pg"):
            if key in qs and qs[key] == [str(sample_num)]:
                qs[key] = [str(target_num)]
                new_query = urlencode(qs, doseq=True)
                return urlunparse(parsed._replace(query=new_query, fragment=""))

        new_path, count = re.subn(
            rf"(/(?:epage|page|strana|stranka)/){sample_num}(/?)$",
            rf"\g<1>{target_num}\g<2>",
            parsed.path,
            flags=re.I,
        )
        if count > 0:
            return urlunparse(parsed._replace(path=new_path, fragment=""))

        return None

    def _extract_episodes_from_jsonld(self, data: object, base_url: str) -> List[Episode]:
        """Extrahuje objekty PodcastEpisode z JSON-LD bloku."""
        results: List[Episode] = []

        def walk(node: object) -> None:
            if isinstance(node, list):
                for item in node:
                    walk(item)
            elif isinstance(node, dict):
                node_type = str(node.get("@type", "")).lower()
                if "podcastepisode" in node_type or node_type == "episode":
                    title = str(node.get("name") or node.get("headline") or "").strip()
                    ep_url = str(node.get("url") or "").strip()
                    audio_url = self._find_audio_in_json(node) or ""
                    if ep_url or audio_url:
                        results.append(
                            Episode(
                                title=title or slugify(ep_url or audio_url),
                                slug=slugify(title or ep_url),
                                page_url=urljoin(base_url, ep_url) if ep_url else "",
                                audio_url=urljoin(base_url, audio_url) if audio_url else "",
                                pub_date=str(node.get("datePublished") or ""),
                            )
                        )
                for val in node.values():
                    if isinstance(val, (dict, list)):
                        walk(val)

        walk(data)
        return results

    def _find_audio_in_json(self, data: object) -> Optional[str]:
        """Rekurzívne nájde audio URL v JSON štruktúre."""
        if isinstance(data, list):
            for item in data:
                res = self._find_audio_in_json(item)
                if res:
                    return res
        elif isinstance(data, dict):
            for key in ("contentUrl", "audioUrl", "audio_url", "enclosureUrl", "mediaUrl"):
                val = data.get(key)
                if isinstance(val, str) and (self._looks_like_audio_url(val) or val.startswith("http")):
                    if key == "contentUrl":
                        if not any(
                            img in val.lower() for img in (".jpg", ".jpeg", ".png", ".webp", ".svg")
                        ):
                            return val
                    else:
                        return val

            for nested_key in ("associatedMedia", "audio", "encoding", "media"):
                if nested_key in data:
                    res = self._find_audio_in_json(data[nested_key])
                    if res:
                        return res

            for val in data.values():
                if isinstance(val, (dict, list)):
                    res = self._find_audio_in_json(val)
                    if res:
                        return res
        return None

    @staticmethod
    def _looks_like_audio_url(url: str) -> bool:
        """Overí, či URL pravdepodobne vedie na audio súbor."""
        low = url.lower().strip()
        if any(ext in low for ext in AUDIO_EXTENSIONS):
            return True
        return any(host in low for host in KNOWN_AUDIO_HOST_MARKERS)

    @staticmethod
    def _is_generic_site_feed(url: str) -> bool:
        """Odfiltruje generický RSS feed celého skpodcasty.sk."""
        parsed = urlparse(url.lower())
        if CFG.VALID_DOMAIN in parsed.netloc:
            path = parsed.path.strip("/")
            if path in ("feed", "rss", "rss.xml", "feed.xml", "comments/feed", "atom.xml"):
                return True
        return False

    @staticmethod
    def _extract_page_title(soup: BeautifulSoup) -> str:
        """Získa názov podcastu z H1, og:title alebo <title>."""
        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)

        og = soup.find("meta", property="og:title")
        if og and og.get("content"):
            return str(og["content"]).strip()

        if soup.title and soup.title.string:
            return soup.title.string.strip()

        return ""

    def _maybe_save_debug(self, html_content: str, filename: str) -> None:
        """Uloží stiahnuté HTML do súboru pre ľahšie ladenie."""
        try:
            os.makedirs(self.download_folder, exist_ok=True)
            path = os.path.join(self.download_folder, filename)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(html_content)
            logging.info("Debug HTML uložené do: %s", path)
        except OSError as exc:
            logging.warning("Nepodarilo sa uložiť debug HTML: %s", exc)
