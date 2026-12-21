"""HTTP klient s perzistentnou reláciou, exponential backoff a detekciou Cloudflare."""

from __future__ import annotations

import logging
import threading
from typing import Dict, Optional

import requests

from src.config import CFG

# Voliteľný cloudscraper – ak je nainštalovaný, pomôže obísť Cloudflare blokovanie
try:
    import cloudscraper  # type: ignore

    HAS_CLOUDSCRAPER = True
except ImportError:
    HAS_CLOUDSCRAPER = False


class HttpClient:
    """HTTP klient s perzistentnou reláciou, hlavičkami prehliadača a exponential backoff."""

    def __init__(self, stop_event: Optional[threading.Event] = None) -> None:
        self.stop_event = stop_event or threading.Event()
        if HAS_CLOUDSCRAPER:
            self.session: requests.Session = cloudscraper.create_scraper(
                browser={"browser": "chrome", "platform": "windows", "mobile": False}
            )
            logging.debug("Používam cloudscraper HTTP session.")
        else:
            self.session = requests.Session()
            self.session.headers.update(dict(CFG.DEFAULT_HEADERS))

    def is_cloudflare_challenge(self, response: requests.Response) -> bool:
        """Rozpozná Cloudflare JS/Turnstile blokovaciu stránku."""
        if response.status_code in (403, 503):
            body_head = response.text[:3000].lower()
            markers = (
                "just a moment",
                "cf-browser-verification",
                "challenge-platform",
                "enable javascript and cookies to continue",
                "attention required! | cloudflare",
            )
            if any(marker in body_head for marker in markers):
                return True
        return False

    def get(
        self,
        url: str,
        stream: bool = False,
        referer: Optional[str] = None,
        max_attempts: int = CFG.MAX_RETRY_ATTEMPTS,
    ) -> Optional[requests.Response]:
        """Vykoná HTTP GET s opakovaním pri výpadku siete alebo dočasnej chybe servera."""
        headers: Dict[str, str] = {}
        if referer:
            headers["Referer"] = referer

        for attempt in range(1, max_attempts + 1):
            if self.stop_event.is_set():
                return None

            try:
                response = self.session.get(
                    url,
                    headers=headers,
                    stream=stream,
                    timeout=CFG.REQUEST_TIMEOUT,
                    allow_redirects=True,
                )

                if not stream and self.is_cloudflare_challenge(response):
                    logging.warning(
                        "Server vrátil Cloudflare overenie (HTTP %s) pre %s",
                        response.status_code,
                        url,
                    )
                    return response

                if response.status_code == 404:
                    logging.error("Stránka neexistuje (HTTP 404): %s", url)
                    return None

                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", "5"))
                    logging.warning("Rate limit (429) pre %s – čakám %ds...", url, retry_after)
                    self.sleep_interruptible(retry_after)
                    continue

                response.raise_for_status()
                return response

            except requests.RequestException as exc:
                if attempt < max_attempts and not self.stop_event.is_set():
                    delay = CFG.INITIAL_RETRY_DELAY * (CFG.RETRY_BACKOFF_FACTOR ** (attempt - 1))
                    logging.warning(
                        "Pokus %d/%d zlyhal pre %s (%s). Skúsim znova o %.1fs...",
                        attempt,
                        max_attempts,
                        url,
                        exc,
                        delay,
                    )
                    self.sleep_interruptible(delay)
                else:
                    logging.error("Všetky pokusy zlyhali pre %s: %s", url, exc)
                    return None
        return None

    def sleep_interruptible(self, seconds: float) -> None:
        """Čakanie, ktoré sa dá okamžite prerušiť tlačidlom Zastaviť."""
        if seconds > 0:
            self.stop_event.wait(timeout=seconds)
