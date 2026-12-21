#!/usr/bin/env python3
"""Vstupný bod aplikácie SKPodcasty Podcast Downloader."""

from __future__ import annotations

import os
import sys
from typing import Optional, Sequence

# Zabezpečenie fungovania pri priamom spustení (python src/main.py) aj cez python -m src.main
if __package__ in (None, ""):
    _PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _PROJECT_ROOT not in sys.path:
        sys.path.insert(0, _PROJECT_ROOT)

from src.cli import build_arg_parser, run_cli
from src.gui import HAS_TKINTER, DownloaderGUI


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Hlavný vstupný bod: spustí CLI pri zadanom --url, inak otvorí GUI."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.url:
        return run_cli(args)

    if not HAS_TKINTER:
        print("Tkinter nie je dostupný. Použi CLI režim: python -m src.main --url <URL>")
        return 1

    app = DownloaderGUI()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
