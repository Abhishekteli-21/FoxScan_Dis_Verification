"""Local counter of Google/Gemini API calls this tool makes, so the app can
show how much of the daily free quota is used / remaining.

Counts are what THIS tool calls (cache hits don't count). Persisted per day.
"""
from __future__ import annotations

import datetime
import json
import threading

from . import config

_PATH = config.CACHE_DIR / "usage.json"
_lock = threading.Lock()
_session: dict[str, int] = {}   # counts since last flush

# Google's free ceilings (see foxscan-external-setup): 10k/month per API,
# with our own hard daily cap of 5k set in the Cloud console.
DAILY_CAP = 5000
FREE_MONTH = 10000


def bump(kind: str, n: int = 1) -> None:
    with _lock:
        _session[kind] = _session.get(kind, 0) + n


def flush() -> None:
    with _lock:
        if not _session:
            return
        data = _read()
        today = datetime.date.today().isoformat()
        day = data.setdefault(today, {})
        for k, v in _session.items():
            day[k] = day.get(k, 0) + v
        _session.clear()
        _write(data)


def _read() -> dict:
    if _PATH.exists():
        try:
            return json.loads(_PATH.read_text("utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _write(data: dict) -> None:
    tmp = _PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), "utf-8")
    tmp.replace(_PATH)


def today() -> dict:
    return _read().get(datetime.date.today().isoformat(), {})


def month() -> dict:
    ym = datetime.date.today().strftime("%Y-%m")
    out: dict[str, int] = {}
    for day, kinds in _read().items():
        if day.startswith(ym):
            for k, v in kinds.items():
                out[k] = out.get(k, 0) + v
    return out


def credits():
    """Single monthly-credit view. The FREE tier is 10,000 / MONTH per API
    (Geocoding, Routes); 5,000/day is only our safety cap. We report the
    most-consumed API this month against the monthly free limit."""
    m = month()
    used = max(m.get("geocode", 0), m.get("routes", 0))
    return {"used": used, "limit": FREE_MONTH, "left": max(FREE_MONTH - used, 0),
            "places": m.get("places", 0), "gemini": m.get("gemini", 0)}
