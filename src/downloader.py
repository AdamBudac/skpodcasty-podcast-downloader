"""Hlavný engine sťahovania – orchestrácia stratégií, manifestu a atómického ukladania."""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Callable, List, Optional, Tuple

from src.config import AUDIO_EXTENSIONS, CFG
from src.http_client import HttpClient
from src.logging_setup import attach_file_logging, detach_file_logging
from src.models import DownloadResult, DownloadSummary, Episode, ScrapeStrategy
from src.rss import RssHandler
from src.scraper import SkPodcastyScraper
from src.utils import (
    check_disk_space,
    cleanup_temp_files,
    detect_audio_extension,
    extract_podcast_slug,
    format_bytes,
    generate_episode_filename,
    is_probably_rss_url,
    slugify,
)


class PodcastDownloaderEngine:
    """Spája získanie zoznamu epizód (HTML scraping / RSS / iTunes fallback) a samotné sťahovanie."""

    def __init__(
        self,
        stop_event: Optional[threading.Event] = None,
        status_cb: Optional[Callable[[str], None]] = None,
        progress_cb: Optional[Callable[[int, int, str], None]] = None,
        stats_cb: Optional[Callable[[int, int, int, int], None]] = None,
        low_disk_prompt_cb: Optional[Callable[[float], bool]] = None,
    ) -> None:
        self.stop_event = stop_event or threading.Event()
        self.status_cb = status_cb
        self.progress_cb = progress_cb
        self.stats_cb = stats_cb
        self.low_disk_prompt_cb = low_disk_prompt_cb
        self.client = HttpClient(stop_event=self.stop_event)
        self.rss_handler = RssHandler(self.client)

    def _emit_status(self, message: str) -> None:
        if self.status_cb:
            self.status_cb(message)

    def _emit_progress(self, current: int, total: int, detail: str = "") -> None:
        if self.progress_cb:
            self.progress_cb(current, total, detail)

    def _emit_stats(self, total: int, successful: int, skipped: int, failed: int) -> None:
        if self.stats_cb:
            self.stats_cb(total, successful, skipped, failed)

    def run(
        self,
        input_url: str,
        output_base_dir: str,
        strategy: ScrapeStrategy = ScrapeStrategy.AUTO,
        overwrite_existing: bool = False,
        keep_metadata_files: bool = True,
        save_debug_html: bool = False,
    ) -> DownloadSummary:
        """Spustí celý proces: príprava priečinka -> získanie epizód -> sťahovanie -> súhrn."""
        input_url = input_url.strip()
        podcast_slug = extract_podcast_slug(input_url)
        download_folder = os.path.join(output_base_dir, podcast_slug)
        os.makedirs(download_folder, exist_ok=True)

        attach_file_logging(download_folder)
        cleanup_temp_files(download_folder)

        logging.info("=" * 60)
        logging.info("SKPODCASTY PODCAST DOWNLOADER")
        logging.info("URL: %s", input_url)
        logging.info("Stratégia: %s | Priečinok: %s", strategy.value, download_folder)
        logging.info("=" * 60)

        scraper = SkPodcastyScraper(
            client=self.client,
            save_debug_html=save_debug_html,
            download_folder=download_folder,
        )

        episodes, source_used, resolved_slug = self._collect_episodes(
            input_url=input_url,
            podcast_slug=podcast_slug,
            strategy=strategy,
            scraper=scraper,
        )

        if resolved_slug:
            podcast_slug = resolved_slug

        summary = DownloadSummary(
            total=len(episodes),
            source_used=source_used,
            download_folder=download_folder,
        )

        if self.stop_event.is_set():
            summary.cancelled = True
            return summary

        if not episodes:
            logging.error("Neboli nájdené žiadne epizódy.")
            return summary

        total = len(episodes)
        for idx, ep in enumerate(episodes):
            ep.counter = total - idx

        self._save_episodes_manifest(episodes, podcast_slug, download_folder, total)

        logging.info("Začínam sťahovanie %d epizód (zdroj: %s)...", total, source_used)
        self._emit_progress(0, total, f"Nájdených {total} epizód")
        self._emit_stats(total, 0, 0, 0)

        for idx, ep in enumerate(episodes, start=1):
            if self.stop_event.is_set():
                summary.cancelled = True
                logging.info("Sťahovanie bolo zastavené používateľom.")
                break

            short_title = (ep.title[:65] + "...") if len(ep.title) > 65 else ep.title
            self._emit_status(f"[{idx}/{total}] {short_title}")
            self._emit_progress(idx - 1, total, f"Epizóda {idx}/{total}")
            logging.info("[%d/%d] Spracovávam: %s", idx, total, ep.title)

            if not ep.audio_url:
                resolved_audio = scraper.resolve_episode_audio_url(ep, referer=input_url)
                if not resolved_audio:
                    logging.warning("Nepodarilo sa nájsť audio odkaz pre: %s (%s)", ep.title, ep.page_url)
                    summary.failed += 1
                    self._emit_stats(total, summary.successful, summary.skipped, summary.failed)
                    continue
                self.client.sleep_interruptible(CFG.RATE_LIMIT_DELAY)

            result = self._download_single_episode(
                episode=ep,
                podcast_slug=podcast_slug,
                total_episodes=total,
                download_folder=download_folder,
                overwrite=overwrite_existing,
                referer=ep.page_url or input_url,
                idx=idx,
                queue_total=total,
            )

            if result == DownloadResult.SUCCESS:
                summary.successful += 1
                self.client.sleep_interruptible(CFG.RATE_LIMIT_DELAY)
            elif result == DownloadResult.SKIPPED:
                summary.skipped += 1
            elif result == DownloadResult.CANCELLED:
                summary.cancelled = True
                break
            else:
                summary.failed += 1

            self._emit_stats(total, summary.successful, summary.skipped, summary.failed)
            self._emit_progress(idx, total, f"Dokončené {idx}/{total}")

        self._log_summary(summary)

        if not keep_metadata_files and summary.failed == 0 and not summary.cancelled:
            self._cleanup_metadata_files(download_folder)

        return summary

    def _collect_episodes(
        self,
        input_url: str,
        podcast_slug: str,
        strategy: ScrapeStrategy,
        scraper: SkPodcastyScraper,
    ) -> Tuple[List[Episode], str, str]:
        """Získa epizódy pomocou najlepšej dostupnej metódy."""
        if is_probably_rss_url(input_url) or (
            strategy == ScrapeStrategy.RSS_DIRECT and CFG.VALID_DOMAIN not in input_url
        ):
            self._emit_status("Načítavam zadaný RSS feed...")
            title, eps = self.rss_handler.parse_rss_url(input_url)
            better_slug = slugify(title) if title else ""
            return eps, "Priamy RSS feed", better_slug

        self._emit_status("Analyzujem stránku podcastu na skpodcasty.sk...")
        soup, page_title, discovered_rss, cf_blocked = scraper.inspect_podcast_page(input_url)

        if discovered_rss and strategy != ScrapeStrategy.WEB_ONLY:
            self._emit_status("Nájdený RSS feed priamo na stránke – sťahujem zoznam epizód...")
            _, eps = self.rss_handler.parse_rss_url(discovered_rss)
            if eps:
                return eps, f"RSS nájdené na stránke ({discovered_rss})", ""

        if strategy == ScrapeStrategy.RSS_DIRECT:
            self._emit_status("Hľadám oficiálny RSS feed cez Apple Podcasts API...")
            itunes_rss = self.rss_handler.find_rss_via_itunes(podcast_slug, page_title)
            if itunes_rss:
                _, eps = self.rss_handler.parse_rss_url(itunes_rss)
                if eps:
                    return eps, f"Apple Podcasts RSS ({itunes_rss})", ""
            return [], "RSS nenájdené", ""

        web_episodes: List[Episode] = []
        if soup is not None and not cf_blocked:
            self._emit_status("Prechádzam všetky podstránky podcastu...")
            web_episodes = scraper.crawl_all_pages(
                base_url=input_url,
                first_soup=soup,
                podcast_slug=podcast_slug,
                progress_cb=self._emit_status,
            )

        if web_episodes:
            if strategy == ScrapeStrategy.AUTO and not web_episodes[0].audio_url:
                self._emit_status("Overujem dostupnosť audio prehrávača na detaile epizódy...")
                test_audio = scraper.resolve_episode_audio_url(web_episodes[0], referer=input_url)
                if test_audio:
                    return web_episodes, "HTML scraping (skpodcasty.sk)", ""
                logging.warning(
                    "Detail epizódy na skpodcasty.sk neobsahuje statický audio odkaz "
                    "(pravdepodobne JS prehrávač). Prepínam na oficiálny RSS feed..."
                )
            else:
                return web_episodes, "HTML scraping (skpodcasty.sk)", ""

        if strategy == ScrapeStrategy.AUTO:
            reason = (
                "Cloudflare ochrana zablokovala scraping"
                if cf_blocked
                else "HTML neobsahovalo priame epizódy/audio"
            )
            logging.info("%s – skúšam automatický fallback cez Apple Podcasts RSS API...", reason)
            self._emit_status("Web používa JS/Cloudflare – hľadám oficiálny RSS feed...")

            itunes_rss = self.rss_handler.find_rss_via_itunes(podcast_slug, page_title)
            if itunes_rss:
                _, rss_eps = self.rss_handler.parse_rss_url(itunes_rss)
                if rss_eps:
                    return rss_eps, f"Automatický RSS fallback ({itunes_rss})", ""

        if web_episodes:
            return web_episodes, "HTML scraping (skpodcasty.sk)", ""

        return [], "Žiadny zdroj nezabral", ""

    def _download_single_episode(
        self,
        episode: Episode,
        podcast_slug: str,
        total_episodes: int,
        download_folder: str,
        overwrite: bool,
        referer: str,
        idx: int,
        queue_total: Optional[int] = None,
    ) -> DownloadResult:
        """Stiahne jeden audio súbor atómicky (cez .tmp -> os.replace)."""
        display_total = queue_total or total_episodes
        provisional_name = generate_episode_filename(podcast_slug, episode, total_episodes)
        provisional_path = os.path.join(download_folder, provisional_name)

        if not overwrite:
            existing_match = self._find_existing_episode_file(
                download_folder, podcast_slug, episode, total_episodes
            )
            if existing_match:
                logging.info("Preskakujem existujúci súbor: %s", existing_match)
                return DownloadResult.SKIPPED

        if not self._ensure_disk_space(download_folder):
            return DownloadResult.CANCELLED

        temp_path = provisional_path + CFG.TMP_EXTENSION
        try:
            response = self.client.get(episode.audio_url, stream=True, referer=referer)
            if self.stop_event.is_set():
                return DownloadResult.CANCELLED
            if not response:
                logging.error("Nepodarilo sa stiahnuť audio: %s", episode.audio_url)
                return DownloadResult.FAILED

            ctype = response.headers.get("Content-Type", "")
            final_ext = detect_audio_extension(episode.audio_url, episode.mime_type, ctype)
            final_name = generate_episode_filename(
                podcast_slug, episode, total_episodes, extension=final_ext
            )
            final_path = os.path.join(download_folder, final_name)
            temp_path = final_path + CFG.TMP_EXTENSION

            if not overwrite and os.path.exists(final_path):
                response.close()
                logging.info("Preskakujem existujúci súbor: %s", final_name)
                return DownloadResult.SKIPPED

            total_bytes = int(response.headers.get("Content-Length", "0") or 0)
            downloaded = 0
            last_ui_update = 0.0

            with open(temp_path, "wb") as handle:
                for chunk in response.iter_content(chunk_size=CFG.DOWNLOAD_CHUNK_SIZE):
                    if self.stop_event.is_set():
                        response.close()
                        self._safe_remove(temp_path)
                        return DownloadResult.CANCELLED
                    if not chunk:
                        continue
                    handle.write(chunk)
                    downloaded += len(chunk)

                    now = time.monotonic()
                    if now - last_ui_update >= 0.25:
                        last_ui_update = now
                        if total_bytes > 0:
                            pct = min(100, int(downloaded * 100 / total_bytes))
                            self._emit_progress(
                                idx - 1,
                                display_total,
                                f"Epizóda {idx}/{display_total} – {format_bytes(downloaded)} / {format_bytes(total_bytes)} ({pct}%)",
                            )
                        else:
                            self._emit_progress(
                                idx - 1,
                                display_total,
                                f"Epizóda {idx}/{display_total} – {format_bytes(downloaded)}",
                            )

            response.close()

            if downloaded == 0:
                logging.error("Stiahnutý súbor je prázdny (0 B): %s", final_name)
                self._safe_remove(temp_path)
                return DownloadResult.FAILED

            os.replace(temp_path, final_path)
            logging.info("✓ Stiahnuté (%s): %s", format_bytes(downloaded), final_name)
            return DownloadResult.SUCCESS

        except Exception as exc:
            logging.error("Chyba pri sťahovaní %s: %s", provisional_name, exc)
            self._safe_remove(temp_path)
            return DownloadResult.FAILED

    def _find_existing_episode_file(
        self,
        download_folder: str,
        podcast_slug: str,
        episode: Episode,
        total_episodes: int,
    ) -> Optional[str]:
        """Skontroluje, či už epizóda existuje na disku (s ktoroukoľvek audio príponou)."""
        for ext in AUDIO_EXTENSIONS:
            fname = generate_episode_filename(podcast_slug, episode, total_episodes, extension=ext)
            if os.path.exists(os.path.join(download_folder, fname)):
                return fname
        return None

    def _ensure_disk_space(self, download_folder: str) -> bool:
        """Overí voľné miesto na disku a prípadne sa spýta používateľa, či chce pokračovať."""
        while True:
            ok, free_mb = check_disk_space(download_folder)
            if ok:
                return True
            logging.warning(
                "Málo miesta na disku: %.1f MB voľných (minimum %d MB).",
                free_mb,
                CFG.MIN_DISK_SPACE_MB,
            )
            if self.low_disk_prompt_cb:
                should_retry = self.low_disk_prompt_cb(free_mb)
                if not should_retry:
                    return False
            else:
                logging.error("Nedostatok miesta na disku – ukončujem sťahovanie.")
                return False

    @staticmethod
    def _save_episodes_manifest(
        episodes: List[Episode],
        podcast_slug: str,
        download_folder: str,
        counter_base: Optional[int] = None,
    ) -> None:
        """Uloží zoznam nájdených epizód do episodes.txt."""
        manifest_path = os.path.join(download_folder, CFG.EPISODE_LIST_FILENAME)
        total = len(episodes)
        padding_base = counter_base or max(1, total)
        try:
            with open(manifest_path, "w", encoding="utf-8") as handle:
                handle.write("SUBOR\tNAZOV\tDATUM\tAUDIO_URL\tSTRANKA\n")
                for ep in episodes:
                    fname = generate_episode_filename(podcast_slug, ep, padding_base)
                    handle.write(
                        f"{fname}\t{ep.title}\t{ep.pub_date}\t{ep.audio_url}\t{ep.page_url}\n"
                    )
            logging.info("Zoznam %d epizód uložený do %s", total, CFG.EPISODE_LIST_FILENAME)
        except OSError as exc:
            logging.warning("Nepodarilo sa uložiť %s: %s", CFG.EPISODE_LIST_FILENAME, exc)

    @staticmethod
    def _cleanup_metadata_files(download_folder: str) -> None:
        """Voliteľne zmaže log a episodes.txt po bezchybnom dokončení."""
        detach_file_logging()
        for fname in (CFG.LOG_FILENAME, CFG.EPISODE_LIST_FILENAME):
            fpath = os.path.join(download_folder, fname)
            if os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass

    @staticmethod
    def _safe_remove(path: str) -> None:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass

    @staticmethod
    def _log_summary(summary: DownloadSummary) -> None:
        logging.info("=" * 60)
        logging.info("SÚHRN SŤAHOVANIA")
        logging.info("Zdroj: %s", summary.source_used)
        logging.info("Celkom epizód: %d", summary.total)
        logging.info("Úspešne stiahnuté: %d", summary.successful)
        logging.info("Preskočené (existujúce): %d", summary.skipped)
        logging.info("Zlyhané: %d", summary.failed)
        if summary.cancelled:
            logging.info("Stav: Zastavené používateľom")
        logging.info("=" * 60)
