"""Pytest testy pre HTML scraper (src.scraper)."""

from bs4 import BeautifulSoup
import pytest

from src.http_client import HttpClient
from src.scraper import SkPodcastyScraper


@pytest.fixture
def scraper() -> SkPodcastyScraper:
    return SkPodcastyScraper(HttpClient())


def test_listing_scope_skips_hero(scraper: SkPodcastyScraper) -> None:
    html = """
    <html>
      <body>
        <header>
          <h1>Test Podcast</h1>
          <a href="/podcasty/test/epizoda/hero-epizoda">Latest Hero</a>
        </header>
        <section id="epizody">
          <article><a href="/podcasty/test/epizoda/epizoda-1">Epizóda 1</a></article>
          <article><a href="/podcasty/test/epizoda/epizoda-2">Epizóda 2</a></article>
        </section>
      </body>
    </html>
    """
    soup = BeautifulSoup(html, "html.parser")
    base_url = "https://skpodcasty.sk/podcasty/test"

    nodes, scoped = scraper._locate_listing_scope(soup, base_url, "test")
    assert scoped is True

    episodes = scraper._extract_episodes_from_listing(soup, nodes, base_url, "test")
    assert [ep.slug for ep in episodes] == ["epizoda-1", "epizoda-2"]


def test_discover_pagination_query_and_total(scraper: SkPodcastyScraper) -> None:
    html = """
    <html><body>
      <nav aria-label="Epizódy">
        <span>Strana 1 z 4</span>
        <a href="/podcasty/test?page=2#epizody">Ďalšia →</a>
      </nav>
    </body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    base_url = "https://skpodcasty.sk/podcasty/test"

    urls, max_page = scraper._discover_pagination_urls(soup, base_url, base_url)
    assert max_page == 4
    assert "https://skpodcasty.sk/podcasty/test?page=2" in urls
    assert "https://skpodcasty.sk/podcasty/test?page=3" in urls
    assert "https://skpodcasty.sk/podcasty/test?page=4" in urls


def test_extract_audio_url_from_audio_tag(scraper: SkPodcastyScraper) -> None:
    html = """
    <html><body>
      <audio controls><source src="https://cdn.example.com/audio/ep42.mp3" type="audio/mpeg"></audio>
    </body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    audio = scraper.extract_audio_url_from_page(
        soup, html, "https://skpodcasty.sk/podcasty/test/epizoda/ep42"
    )
    assert audio == "https://cdn.example.com/audio/ep42.mp3"


def test_extract_audio_url_from_jsonld(scraper: SkPodcastyScraper) -> None:
    html = """
    <html><head>
      <script type="application/ld+json">
        {"@type": "PodcastEpisode", "name": "Ep 1", "associatedMedia": {"contentUrl": "https://cdn.example.com/e1.m4a"}}
      </script>
    </head><body></body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    audio = scraper.extract_audio_url_from_page(
        soup, html, "https://skpodcasty.sk/podcasty/test/epizoda/ep1"
    )
    assert audio == "https://cdn.example.com/e1.m4a"


def test_discover_rss_ignores_generic_site_feed(scraper: SkPodcastyScraper) -> None:
    html = """
    <html><head>
      <link rel="alternate" type="application/rss+xml" href="https://skpodcasty.sk/feed/">
      <link rel="alternate" type="application/rss+xml" href="https://anchor.fm/s/abc123/podcast/rss">
    </head><body></body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    rss = scraper.discover_rss_in_html(soup, html, "https://skpodcasty.sk/podcasty/test")
    assert rss == "https://anchor.fm/s/abc123/podcast/rss"
