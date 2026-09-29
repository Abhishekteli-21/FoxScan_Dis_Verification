"""Central configuration for FoxScan distance verification.

Everything that a user might reasonably want to change lives here or is
overridable via environment variables, so switching from the free OpenStreetMap
engine to Google later is a one-line change (no code edits).
"""
from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
OUTPUT_DIR = ROOT / "output"
CACHE_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (no dependency). Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


_load_dotenv(ROOT / ".env")

# ---------------------------------------------------------------------------
# Engine selection:  "osm"  (free, no key)  |  "google" (needs API key)
# ---------------------------------------------------------------------------
ENGINE = os.environ.get("FOXSCAN_ENGINE", "osm").lower()
GOOGLE_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "")
# Places API (New): the POI search Maps uses when you type; sharpens informal
# addresses. Used only when plain geocoding is unsure; no-op until it is enabled.
USE_PLACES = os.environ.get("FOXSCAN_USE_PLACES", "true").lower() == "true"

# Site Engineers travel by bike -> two-wheeler routing (matches what Google Maps
# shows a rider). DRIVE/WALK/BICYCLE also valid.
TRAVEL_MODE = os.environ.get("FOXSCAN_TRAVEL_MODE", "TWO_WHEELER").upper()

# ---------------------------------------------------------------------------
# Gemini (optional): cleans messy addresses into geocodable landmark queries.
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("FOXSCAN_GEMINI_MODEL", "gemini-flash-lite-latest")
USE_GEMINI_CLEAN = os.environ.get("FOXSCAN_USE_GEMINI", "true").lower() == "true"

# Country context for geocoding. City/state are detected PER SHEET (SEs work in
# different cities — Ahmedabad, Hyderabad, …), never hardcoded to one region.
REGION_HINT = os.environ.get("FOXSCAN_REGION_HINT", "India")
COUNTRY_CODE = "in"

# ---------------------------------------------------------------------------
# Flagging rule (user's rule: flag if difference > 1 km).  Adjustable.
# ---------------------------------------------------------------------------
FLAG_KM = float(os.environ.get("FOXSCAN_FLAG_KM", "1.0"))     # min km diff to flag
FLAG_PCT = float(os.environ.get("FOXSCAN_FLAG_PCT", "0.0"))   # min % diff (0 = ignore %)
REQUIRE_BOTH = os.environ.get("FOXSCAN_REQUIRE_BOTH", "false").lower() == "true"
MAJOR_MULTIPLIER = 3.0  # diff beyond FLAG_KM * this => "major" severity

# Extra map-free cross-check: same route entered with distances differing by
# more than this many km across the dataset is itself suspicious.
REPEAT_TOLERANCE_KM = 0.6

# ---------------------------------------------------------------------------
# Networking / rate limits (be a good citizen on the free public servers)
# ---------------------------------------------------------------------------
USER_AGENT = "FoxScan-DistanceVerify/0.1 (travel reimbursement audit tool)"
NOMINATIM_MIN_INTERVAL = 1.1   # seconds between Nominatim calls (their policy)
PHOTON_MIN_INTERVAL = 0.4
OSRM_MIN_INTERVAL = 0.2
HTTP_TIMEOUT = 30
HTTP_RETRIES = 2
