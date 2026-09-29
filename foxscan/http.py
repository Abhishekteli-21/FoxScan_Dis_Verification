"""Tiny HTTP helper built on the standard library (no external deps needed for
the core).  Adds per-host rate limiting and simple retries so we stay within
the free public services' usage policies.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError

from . import config

_last_call: dict[str, float] = {}


def _throttle(host: str, min_interval: float) -> None:
    now = time.time()
    wait = min_interval - (now - _last_call.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.time()


def get_json(url: str, min_interval: float = 0.0):
    """GET a URL and parse JSON, with throttling + retries.

    Returns the parsed object, or None on a hard failure (never raises for the
    caller — geocoding one bad address must not kill a 5,000-row run).
    """
    host = urllib.parse.urlparse(url).netloc
    last_err = None
    for attempt in range(config.HTTP_RETRIES + 1):
        if min_interval:
            _throttle(host, min_interval)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except HTTPError as e:
            last_err = e
            if e.code in (429, 503) and attempt < config.HTTP_RETRIES:
                time.sleep(1.5 * (attempt + 1))
                continue
            return None
        except (URLError, TimeoutError, ValueError) as e:
            last_err = e
            if attempt < config.HTTP_RETRIES:
                time.sleep(1.0 * (attempt + 1))
                continue
            return None
    return None


def qs(params: dict) -> str:
    return urllib.parse.urlencode(params)
