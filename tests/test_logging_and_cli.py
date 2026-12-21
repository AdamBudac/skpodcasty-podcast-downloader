"""Pytest testy pre logovanie (src.logging_setup) a CLI rozhranie (src.cli)."""

import logging
import queue

from src.cli import build_arg_parser, run_cli
from src.logging_setup import (
    attach_file_logging,
    configure_console_logging,
    configure_gui_logging,
    detach_file_logging,
)


def test_queue_log_handler_receives_messages() -> None:
    q: queue.Queue = queue.Queue()
    configure_gui_logging(q, level=logging.INFO)
    logging.info("Test správa do GUI")

    event_type, payload = q.get_nowait()
    assert event_type == "log"
    level, msg = payload
    assert level == "INFO"
    assert "Test správa do GUI" in msg


def test_file_logging_attach_and_detach(work_dir) -> None:
    configure_console_logging()
    log_path = attach_file_logging(str(work_dir))
    logging.info("Zápis do súborového logu")
    detach_file_logging()

    content = (work_dir / "downloader.log").read_text(encoding="utf-8")
    assert log_path.endswith("downloader.log")
    assert "Zápis do súborového logu" in content


def test_cli_arg_parser_defaults() -> None:
    parser = build_arg_parser()
    args = parser.parse_args(["--url", "https://skpodcasty.sk/podcasty/test"])
    assert args.url == "https://skpodcasty.sk/podcasty/test"
    assert args.strategy == "auto"
    assert args.overwrite is False
    assert args.cleanup is False
    assert args.debug_html is False


def test_cli_rejects_invalid_url(capsys) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(["--url", "nie-je-url"])
    code = run_cli(args)
    captured = capsys.readouterr()
    assert code == 1
    assert "Chyba:" in captured.err
