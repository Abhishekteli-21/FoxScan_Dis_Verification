"""Gemini address cleanup.

Messy hand-typed Indian addresses fool Google's geocoder (it grabs the wrong
token and jumps to the wrong town). Gemini reads the address like a human and
extracts the single best geocodable query — the strongest landmark / society /
POI + the address's OWN city + state.

Region is detected PER SHEET from the addresses themselves — never hardcoded —
so a Hyderabad engineer's sheet stays in Hyderabad and an Ahmedabad one in
Ahmedabad. Used only to clean text before geocoding, never for distances.
"""
from __future__ import annotations

import json
import re
import urllib.request

from . import config, usage

_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

# City -> State, for detecting a sheet's dominant region (fallback for lines
# that don't name their own city). Extend as the company enters new cities.
_REGIONS = [
    ("Hyderabad", "Telangana"), ("Secunderabad", "Telangana"), ("Warangal", "Telangana"),
    ("Ahmedabad", "Gujarat"), ("Gandhinagar", "Gujarat"), ("Surat", "Gujarat"),
    ("Vadodara", "Gujarat"), ("Rajkot", "Gujarat"),
    ("Bengaluru", "Karnataka"), ("Bangalore", "Karnataka"), ("Mysuru", "Karnataka"),
    ("Mumbai", "Maharashtra"), ("Pune", "Maharashtra"), ("Nagpur", "Maharashtra"),
    ("Delhi", "Delhi"), ("Noida", "Uttar Pradesh"), ("Gurugram", "Haryana"), ("Gurgaon", "Haryana"),
    ("Chennai", "Tamil Nadu"), ("Coimbatore", "Tamil Nadu"),
    ("Kolkata", "West Bengal"), ("Jaipur", "Rajasthan"), ("Kochi", "Kerala"),
    ("Visakhapatnam", "Andhra Pradesh"), ("Vijayawada", "Andhra Pradesh"), ("Indore", "Madhya Pradesh"),
]
_STATES = {s for _, s in _REGIONS}

_PROMPT = """You clean messy, hand-typed Indian addresses so Google Maps can locate them accurately.

Context: these are site-inspection visits in India. Most addresses in THIS batch are around {region}.

For each numbered address, return the SINGLE best short Google Maps search query that pinpoints it. Rules:
- Lead with the strongest locator PRESENT in the text: a named landmark, society/apartment/complex, business or POI.
- Keep the address in ITS OWN city and state exactly as written (e.g. Hyderabad, Telangana). If it names no city, use {region}.
- NEVER move an address to a different city or state than the one it mentions, and never invent a locality, area, highway or pincode that is not in the text — a wrong guess sends the pin to the wrong place.
- Fix obvious typos. Drop flat/room/plot numbers and person names.
- End the query with its city, state, India.

Return ONLY a JSON array of strings, one per input, in the same order. No extra text.

Addresses:
{items}"""


def _detect_region(raws) -> str:
    text = " \n ".join(r for r in raws if r).lower()
    best, best_n = None, 0
    for city, state in _REGIONS:
        n = len(re.findall(r"\b" + re.escape(city.lower()) + r"\b", text))
        n += len(re.findall(r"\b" + re.escape(state.lower()) + r"\b", text))
        if n > best_n:
            best, best_n = f"{city}, {state}", n
    return best or "the city named in each address, India"


def _call(prompt: str) -> str | None:
    url = _ENDPOINT.format(model=config.GEMINI_MODEL, key=config.GEMINI_API_KEY)
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": config.USER_AGENT},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read().decode())
        usage.bump("gemini")
        return d["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None


def _clean_batch(raws: list[str], region: str) -> dict[str, str]:
    items = "\n".join(f"{i+1}. {a}" for i, a in enumerate(raws))
    out = _call(_PROMPT.format(region=region, items=items))
    result: dict[str, str] = {}
    if not out:
        return result
    try:
        arr = json.loads(out)
        if isinstance(arr, list):
            for raw, cleaned in zip(raws, arr):
                if isinstance(cleaned, str) and cleaned.strip():
                    result[raw] = cleaned.strip()
    except (json.JSONDecodeError, TypeError):
        pass
    return result


def clean_addresses(raws, cache, batch_size: int = 15, progress=None) -> dict:
    """Return {raw_address: cleaned_query} using Gemini, cached per address.
    Region is detected from the addresses passed (one sheet's worth at a time)."""
    if not (config.USE_GEMINI_CLEAN and config.GEMINI_API_KEY):
        return {}
    region = _detect_region(list(raws))
    uniq = [r for r in dict.fromkeys(raws) if r and cache.get("g:" + r) is None]
    for i in range(0, len(uniq), batch_size):
        chunk = uniq[i:i + batch_size]
        if progress:
            progress(i, len(uniq))
        cleaned = _clean_batch(chunk, region)
        for raw in chunk:
            cache.set("g:" + raw, cleaned.get(raw, ""))
    cache.save()
    return {r: (cache.get("g:" + r) or "") for r in dict.fromkeys(raws)}


def cleaned_for(raw: str, cache) -> str:
    v = cache.get("g:" + raw)
    return v or ""
