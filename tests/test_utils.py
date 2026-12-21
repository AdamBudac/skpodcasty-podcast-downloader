"""Pytest testy pre pomocné funkcie (src.utils)."""

from unittest.mock import Mock

import pytest

from src.config import CFG
from src.models import Episode
from src.utils import (
    check_disk_space,
    cleanup_temp_files,
    decode_response_text,
    detect_audio_extension,
    extract_podcast_slug,
    format_bytes,
    generate_episode_filename,
    is_probably_rss_url,
    is_valid_input_url,
    normalize_url,
    remove_diacritics,
    slugify,
)


@pytest.mark.parametrize(
    "url,expected",
    [
        ("", False),
        ("   ", False),
        ("skpodcasty.sk/podcasty/test", False),
        ("ftp://skpodcasty.sk/podcasty/test", False),
        ("https://skpodcasty.sk/", False),
        ("https://skpodcasty.sk/podcasty/", False),
        ("https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou", True),
        ("https://anchor.fm/s/be6639c4/podcast/rss", True),
    ],
)
def test_is_valid_input_url(url: str, expected: bool) -> None:
    ok, err = is_valid_input_url(url)
    assert ok is expected
    if expected:
        assert err == ""
    else:
        assert err != ""


def test_is_probably_rss_url() -> None:
    assert is_probably_rss_url("https://anchor.fm/s/be6639c4/podcast/rss") is True
    assert is_probably_rss_url("https://example.com/feed.xml") is True
    assert is_probably_rss_url("https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou") is False


def test_text_and_slug_helpers() -> None:
    assert remove_diacritics("Ekonómia ľudskou rečou") == "Ekonomia ludskou recou"
    assert slugify("Ekonómia ľudskou rečou #12!") == "ekonomia-ludskou-recou-12"
    assert slugify("   ") == "epizoda"
    assert (
        extract_podcast_slug("https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou/")
        == "ekonomia-ludskou-recou"
    )
    assert (
        normalize_url("HTTPS://SKPodcasty.sk/podcasty/test/#epizody")
        == "https://skpodcasty.sk/podcasty/test"
    )


def test_decode_response_text_utf8_fallback() -> None:
    resp = Mock()
    resp.headers = {"Content-Type": "text/html"}
    resp.content = "Ďalšia epizóda".encode("utf-8")
    resp.text = "broken"
    assert decode_response_text(resp) == "Ďalšia epizóda"


def test_detect_audio_extension() -> None:
    assert detect_audio_extension("https://cdn.example.com/ep1.m4a?token=1") == ".m4a"
    assert detect_audio_extension("https://cdn.example.com/stream", mime_type="audio/ogg") == ".ogg"
    assert (
        detect_audio_extension("https://cdn.example.com/stream", content_type="audio/mpeg; charset=binary")
        == ".mp3"
    )
    assert detect_audio_extension("https://cdn.example.com/unknown") == CFG.DEFAULT_AUDIO_EXT


def test_generate_episode_filename_padding() -> None:
    ep = Episode(
        title="Úvodná epizóda",
        slug="uvodna-epizoda",
        audio_url="https://cdn.example.com/a.mp3",
        counter=5,
    )
    assert generate_episode_filename("moj-podcast", ep, total_episodes=150) == "moj-podcast_005_uvodna-epizoda.mp3"
    assert generate_episode_filename("moj-podcast", ep, total_episodes=1200) == "moj-podcast_0005_uvodna-epizoda.mp3"


def test_cleanup_temp_files(work_dir) -> None:
    tmp_file = work_dir / "ep1.mp3.tmp"
    final_file = work_dir / "ep1.mp3"
    tmp_file.write_bytes(b"partial")
    final_file.write_bytes(b"complete")

    cleanup_temp_files(str(work_dir))

    assert not tmp_file.exists()
    assert final_file.exists()


def test_check_disk_space(monkeypatch) -> None:
    monkeypatch.setattr("src.utils.shutil.disk_usage", lambda _: Mock(free=500 * 1024 * 1024))
    ok, free_mb = check_disk_space("/some/path", min_space_mb=100)
    assert ok is True
    assert free_mb == pytest.approx(500.0)

    monkeypatch.setattr("src.utils.shutil.disk_usage", lambda _: Mock(free=40 * 1024 * 1024))
    ok, free_mb = check_disk_space("/some/path", min_space_mb=100)
    assert ok is False
    assert free_mb == pytest.approx(40.0)

    def raise_oserror(_):
        raise OSError("disk error")

    monkeypatch.setattr("src.utils.shutil.disk_usage", raise_oserror)
    ok, free_mb = check_disk_space("/some/path")
    assert ok is True
    assert free_mb == -1.0


def test_format_bytes() -> None:
    assert format_bytes(500) == "500 B"
    assert format_bytes(2048) == "2.0 KB"
    assert format_bytes(5 * 1024 * 1024) == "5.0 MB"
