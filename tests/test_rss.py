"""Pytest testy pre RSS parser a Apple Podcasts lookup (src.rss)."""

from unittest.mock import Mock

from src.http_client import HttpClient
from src.rss import RssHandler


def test_parse_rss_xml_and_deduplication(monkeypatch) -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Test Podcast</title>
        <item>
          <title>Epizóda 2</title>
          <enclosure url="https://cdn.example.com/ep2.mp3" type="audio/mpeg"/>
        </item>
        <item>
          <title>Duplicitná epizóda</title>
          <enclosure url="https://cdn.example.com/ep2.mp3" type="audio/mpeg"/>
        </item>
        <item>
          <title>Epizóda 1</title>
          <enclosure url="https://cdn.example.com/ep1.m4a" type="audio/mp4"/>
        </item>
      </channel>
    </rss>"""

    mock_resp = Mock()
    mock_resp.headers = {"Content-Type": "application/xml; charset=utf-8"}
    mock_resp.text = rss_xml
    mock_resp.content = rss_xml.encode("utf-8")

    client = HttpClient()
    monkeypatch.setattr(client, "get", lambda *a, **kw: mock_resp)
    monkeypatch.setattr(client, "is_cloudflare_challenge", lambda _: False)

    handler = RssHandler(client)
    title, episodes = handler.parse_rss_url("https://example.com/rss")

    assert title == "Test Podcast"
    assert len(episodes) == 2
    assert episodes[0].audio_url == "https://cdn.example.com/ep2.mp3"
    assert episodes[1].mime_type == "audio/mp4"


def test_parse_invalid_xml_returns_empty(monkeypatch) -> None:
    mock_resp = Mock()
    mock_resp.headers = {"Content-Type": "text/html; charset=utf-8"}
    mock_resp.text = "<html>not xml"
    mock_resp.content = b"<html>not xml"

    client = HttpClient()
    monkeypatch.setattr(client, "get", lambda *a, **kw: mock_resp)
    monkeypatch.setattr(client, "is_cloudflare_challenge", lambda _: False)

    handler = RssHandler(client)
    title, episodes = handler.parse_rss_url("https://example.com/broken.xml")
    assert title == ""
    assert episodes == []


def test_pick_best_itunes_match() -> None:
    results = [
        {"collectionName": "Úplne iný podcast", "feedUrl": "https://example.com/other.rss"},
        {"collectionName": "Ekonómia ľudskou rečou", "feedUrl": "https://anchor.fm/s/123/podcast/rss"},
    ]
    match = RssHandler._pick_best_itunes_match(results, "Ekonómia ľudskou rečou", "ekonomia ludskou recou")
    assert match is not None
    assert match["feedUrl"] == "https://anchor.fm/s/123/podcast/rss"

    no_match = RssHandler._pick_best_itunes_match(results[:1], "Ekonómia ľudskou rečou", "ekonomia ludskou recou")
    assert no_match is None
