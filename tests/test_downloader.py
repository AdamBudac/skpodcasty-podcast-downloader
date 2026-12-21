"""Pytest testy pre hlavný download engine (src.downloader)."""

from unittest.mock import Mock

from src.config import CFG
from src.downloader import PodcastDownloaderEngine
from src.logging_setup import detach_file_logging
from src.models import Episode, ScrapeStrategy


def test_engine_downloads_and_skips_existing(work_dir, monkeypatch) -> None:
    episodes = [
        Episode(
            title="Druhá epizóda",
            slug="druha-epizoda",
            audio_url="https://cdn.example.com/ep2.mp3",
            mime_type="audio/mpeg",
        ),
        Episode(
            title="Prvá epizóda",
            slug="prva-epizoda",
            audio_url="https://cdn.example.com/ep1.mp3",
            mime_type="audio/mpeg",
        ),
    ]

    # Predvytvoríme prvú epizódu (counter=1), aby sa overilo preskočenie existujúceho súboru
    podcast_dir = work_dir / "test-podcast"
    podcast_dir.mkdir()
    existing_file = podcast_dir / "test-podcast_001_prva-epizoda.mp3"
    existing_file.write_bytes(b"already-here")

    engine = PodcastDownloaderEngine()
    monkeypatch.setattr(engine.rss_handler, "parse_rss_url", lambda _: ("Test Podcast", episodes))
    monkeypatch.setattr(engine.client, "sleep_interruptible", lambda _: None)

    fake_audio_resp = Mock()
    fake_audio_resp.headers = {"Content-Type": "audio/mpeg", "Content-Length": "10"}
    fake_audio_resp.iter_content = lambda chunk_size: [b"0123456789"]
    fake_audio_resp.close = lambda: None
    monkeypatch.setattr(engine.client, "get", lambda *a, **kw: fake_audio_resp)

    summary = engine.run(
        input_url="https://example.com/test-podcast/rss",
        output_base_dir=str(work_dir),
        strategy=ScrapeStrategy.RSS_DIRECT,
        overwrite_existing=False,
        keep_metadata_files=True,
    )
    detach_file_logging()

    assert summary.total == 2
    assert summary.successful == 1
    assert summary.skipped == 1
    assert summary.failed == 0
    assert (podcast_dir / "test-podcast_002_druha-epizoda.mp3").read_bytes() == b"0123456789"
    assert existing_file.read_bytes() == b"already-here"
    assert (podcast_dir / CFG.EPISODE_LIST_FILENAME).is_file()


def test_engine_cleanup_removes_metadata(work_dir, monkeypatch) -> None:
    episodes = [
        Episode(
            title="Ep 1",
            slug="ep-1",
            audio_url="https://cdn.example.com/ep1.mp3",
            mime_type="audio/mpeg",
        )
    ]

    engine = PodcastDownloaderEngine()
    monkeypatch.setattr(engine.rss_handler, "parse_rss_url", lambda _: ("Clean Podcast", episodes))
    monkeypatch.setattr(engine.client, "sleep_interruptible", lambda _: None)

    fake_audio_resp = Mock()
    fake_audio_resp.headers = {"Content-Type": "audio/mpeg", "Content-Length": "4"}
    fake_audio_resp.iter_content = lambda chunk_size: [b"data"]
    fake_audio_resp.close = lambda: None
    monkeypatch.setattr(engine.client, "get", lambda *a, **kw: fake_audio_resp)

    summary = engine.run(
        input_url="https://example.com/clean-podcast/rss",
        output_base_dir=str(work_dir),
        strategy=ScrapeStrategy.RSS_DIRECT,
        keep_metadata_files=False,
    )

    podcast_dir = work_dir / "clean-podcast"
    assert summary.successful == 1
    assert not (podcast_dir / CFG.EPISODE_LIST_FILENAME).exists()
    assert not (podcast_dir / CFG.LOG_FILENAME).exists()
