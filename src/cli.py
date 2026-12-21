"""Príkazový riadok (CLI) rozhranie pre SKPodcasty Downloader."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading

from src.downloader import PodcastDownloaderEngine
from src.logging_setup import configure_console_logging
from src.models import ScrapeStrategy
from src.utils import is_valid_input_url


def build_arg_parser() -> argparse.ArgumentParser:
    """Vytvorí parser argumentov príkazového riadku."""
    parser = argparse.ArgumentParser(
        description="SKPodcasty Podcast Downloader (HTML scraping + RSS)"
    )
    parser.add_argument(
        "--url",
        help="URL podcastu na skpodcasty.sk alebo priamo RSS feed (spustí CLI režim)",
    )
    parser.add_argument(
        "--out",
        default=os.getcwd(),
        help="Cieľový priečinok (predvolene aktuálny priečinok)",
    )
    parser.add_argument(
        "--strategy",
        choices=("auto", "web", "rss"),
        default="auto",
        help="Stratégia získania epizód: auto (predvolené), web (HTML scraping), rss",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Prepísať existujúce audio súbory",
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Zmazať log a episodes.txt po úspešnom dokončení",
    )
    parser.add_argument(
        "--debug-html",
        action="store_true",
        help="Uložiť stiahnuté HTML do debug_page.html",
    )
    return parser


def run_cli(args: argparse.Namespace) -> int:
    """Spustí sťahovanie z príkazového riadku bez GUI."""
    valid, err = is_valid_input_url(args.url)
    if not valid:
        print(f"Chyba: {err}", file=sys.stderr)
        return 1

    configure_console_logging()

    strategy_lookup = {
        "auto": ScrapeStrategy.AUTO,
        "web": ScrapeStrategy.WEB_ONLY,
        "rss": ScrapeStrategy.RSS_DIRECT,
    }

    stop_event = threading.Event()
    engine = PodcastDownloaderEngine(stop_event=stop_event)

    try:
        summary = engine.run(
            input_url=args.url,
            output_base_dir=args.out,
            strategy=strategy_lookup[args.strategy],
            overwrite_existing=args.overwrite,
            keep_metadata_files=not args.cleanup,
            save_debug_html=args.debug_html,
        )
        return 0 if summary.total > 0 and summary.failed == 0 else 2
    except KeyboardInterrupt:
        stop_event.set()
        logging.info("Prerušené používateľom (Ctrl+C).")
        return 130
