"""A small HTTP helper shared by the download scripts: retries plus polite rate limiting."""

from __future__ import annotations

import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class PoliteSession:
    """A requests.Session that waits `min_interval` seconds between calls and retries
    transient failures (429 Too Many Requests, 5xx) with exponential backoff."""

    def __init__(self, min_interval: float = 0.5, timeout: float = 60.0):
        self.min_interval = min_interval
        self.timeout = timeout
        self._last_call = 0.0
        self.session = requests.Session()
        # Keep requests' default User-Agent ("python-requests/x.y"): it is honest, and
        # CDC's CDN rejects unfamiliar custom User-Agent strings with 403.
        retry = Retry(
            total=4,
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def get(self, url: str, **kwargs) -> requests.Response:
        wait = self.min_interval - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        try:
            response = self.session.get(url, timeout=self.timeout, **kwargs)
        finally:
            self._last_call = time.monotonic()
        response.raise_for_status()
        return response
