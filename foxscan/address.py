"""Address cleanup + query-building for messy, hand-typed Indian addresses.

Goal: turn things like
    "7 D trade centre above Gwalia sweet satdium cross Raod\nNavrangpura Ahmedabad"
into geocodable queries, and produce a *cascade* of progressively looser
queries so a landmark miss can fall back to locality / pincode.
"""
from __future__ import annotations

import re

from . import config

# Common typos / shorthand seen in the real sheets -> corrected forms.
_FIXES = {
    r"\bsatdium\b": "stadium",
    r"\bsatadium\b": "stadium",
    r"\braod\b": "road",
    r"\bamdavad\b": "ahmedabad",
    r"\bahemdabad\b": "ahmedabad",
    r"\bsetelite\b": "satellite",
    r"\bapprtment\b": "apartment",
    r"\bappartment\b": "apartment",
    r"\bapprt  ment\b": "apartment",
    r"\bbunglows\b": "bungalows",
    r"\bbunglow\b": "bungalow",
    r"\bnilyam\b": "nilayam",
    r"\bnr\.?\b": "near",
    r"\bopp\.?\b": "opposite",
    r"\bsoc\.?\b": "society",
    r"\bnr\b": "near",
}

_PINCODE_RE = re.compile(r"\b(\d{6})\b")
# leading flat/house/block codes like "B-402", "C1 161", "A-404", "I 401", "G-35"
_UNIT_RE = re.compile(r"^[a-z]{0,2}[-\s]?\d{1,4}([/-]\d{1,4})*[a-z]?$", re.I)


def extract_pincode(raw: str) -> str | None:
    m = _PINCODE_RE.search(raw or "")
    return m.group(1) if m else None


def clean(raw: str) -> str:
    """Normalise whitespace and fix common typos. Keeps the meaning intact."""
    if not raw:
        return ""
    s = raw.replace("\r", " ").replace("\n", ", ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(,\s*)+", ", ", s).strip(" ,")
    low = s.lower()
    for pat, rep in _FIXES.items():
        low = re.sub(pat, rep, low)
    # Rebuild with fixes applied (lowercase is fine for geocoders).
    return low.strip(" ,")


def _chunks(s: str) -> list[str]:
    parts = re.split(r"[,\n]", s)
    return [p.strip() for p in parts if p.strip()]


def build_queries(raw: str) -> dict:
    """Return the query cascade + extracted pincode for one raw address.

    keys:
      full     - cleaned full address (best shot at exact match)
      locality - looser query dropping flat/house codes (area + city + pincode)
      pincode  - the 6-digit pincode, if any (last-resort centroid)
    """
    cleaned = clean(raw)
    pincode = extract_pincode(cleaned)

    chunks = _chunks(cleaned)
    kept = [c for c in chunks if not _UNIT_RE.match(c)]
    # Keep the most place-like tail (localities/city), cap length for a tight query.
    locality_parts = kept[-4:] if len(kept) > 4 else kept
    locality = ", ".join(locality_parts)

    # Only ensure the country is present — never force a specific state/city
    # (SEs work in different cities; the address's own city must be respected).
    def ensure_region(q: str) -> str:
        ql = q.lower()
        if q and "india" not in ql:
            q = f"{q}, {config.REGION_HINT}"
        return q

    full = ensure_region(cleaned)
    locality_q = ensure_region(locality) if locality else full

    return {
        "raw": raw,
        "clean": cleaned,
        "full": full,
        "locality": locality_q,
        "pincode": pincode,
    }
