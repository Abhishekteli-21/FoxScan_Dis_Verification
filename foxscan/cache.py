"""Persistent JSON cache for geocoding and routing results.

This is the piece that keeps us inside the free tiers and makes re-runs fast:
we never look up the same address or the same point-to-point pair twice.
Every leg is still evaluated — we just reuse saved answers.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from . import config


class JsonCache:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._data: dict = {}
        if path.exists():
            try:
                self._data = json.loads(path.read_text("utf-8"))
            except (json.JSONDecodeError, OSError):
                self._data = {}

    def get(self, key: str):
        return self._data.get(key)

    def set(self, key: str, value) -> None:
        with self._lock:
            self._data[key] = value

    def save(self) -> None:
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=0), "utf-8")
            tmp.replace(self.path)

    def __len__(self):
        return len(self._data)


def geocode_cache() -> JsonCache:
    return JsonCache(config.CACHE_DIR / f"geocode_{config.ENGINE}.json")


def route_cache() -> JsonCache:
    return JsonCache(config.CACHE_DIR / f"route_{config.ENGINE}.json")
