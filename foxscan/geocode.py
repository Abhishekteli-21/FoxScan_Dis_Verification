"""Geocoding: address text -> (lat, lng) with a confidence label.

Engine-pluggable:
  * "osm"    -> Photon (primary) with Nominatim pincode fallback. Free, no key.
  * "google" -> Google Geocoding API. Dormant until GOOGLE_MAPS_API_KEY is set.

Confidence:
  high    - matched the full address (pincode agrees)
  medium  - matched only the locality / area
  low     - fell back to a pincode centroid (approximate)
  (none)  - could not locate at all -> returns None
"""
from __future__ import annotations

import json
import urllib.request

from . import address, config, http, usage

_PHOTON = "https://photon.komoot.io/api/"
_NOMINATIM = "https://nominatim.openstreetmap.org/search"
_GOOGLE = "https://maps.googleapis.com/maps/api/geocode/json"
_PLACES = "https://places.googleapis.com/v1/places:searchText"


# ---------------------------------------------------------------------------
# OSM implementation
# ---------------------------------------------------------------------------
def _photon(query: str, pincode: str | None):
    if not query:
        return None
    url = _PHOTON + "?" + http.qs({"q": query, "limit": 1, "lang": "en"})
    d = http.get_json(url, config.PHOTON_MIN_INTERVAL)
    feats = (d or {}).get("features") or []
    if not feats:
        return None
    f = feats[0]
    lng, lat = f["geometry"]["coordinates"]
    props = f.get("properties", {})
    matched = ", ".join(
        str(props[k]) for k in ("name", "street", "district", "city", "postcode", "state")
        if props.get(k)
    )
    # confidence: does the returned postcode agree with the address pincode?
    if pincode and str(props.get("postcode", "")) == pincode and props.get("name"):
        conf = "high"
    elif props.get("name") or props.get("street"):
        conf = "medium"
    else:
        conf = "medium"
    return {"lat": lat, "lng": lng, "confidence": conf, "source": "photon", "matched": matched}


def _nominatim_pincode(pincode: str):
    if not pincode:
        return None
    url = _NOMINATIM + "?" + http.qs(
        {"postalcode": pincode, "country": "India", "format": "json", "limit": 1})
    d = http.get_json(url, config.NOMINATIM_MIN_INTERVAL)
    if not d:
        return None
    r = d[0]
    return {"lat": float(r["lat"]), "lng": float(r["lon"]), "confidence": "low",
            "source": "nominatim_pincode", "matched": r.get("display_name", "")[:80]}


def _geocode_osm(q: dict):
    # 1) full address
    res = _photon(q["full"], q["pincode"])
    if res and res["confidence"] in ("high", "medium") and q["pincode"]:
        # Sanity: if Photon ignored the pincode entirely, still accept but keep medium.
        return res
    if res and not q["pincode"]:
        return res
    # 2) locality-level query
    if q["locality"] and q["locality"] != q["full"]:
        res2 = _photon(q["locality"], q["pincode"])
        if res2:
            res2["confidence"] = "medium"
            return res2
    if res:  # first result existed but pincode disagreed – still usable
        return res
    # 3) pincode centroid
    return _nominatim_pincode(q["pincode"])


# ---------------------------------------------------------------------------
# Google implementation (dormant until a key is provided)
# ---------------------------------------------------------------------------
def _places_search(query: str):
    """Google Places Text Search (New) - the POI search Maps uses when you type.
    Better than plain geocoding for informal / business / landmark addresses.
    Returns None (graceful) if the Places API is not enabled on the key."""
    if not query:
        return None
    body = {"textQuery": query, "regionCode": "IN", "maxResultCount": 1}
    req = urllib.request.Request(
        _PLACES, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "X-Goog-Api-Key": config.GOOGLE_API_KEY,
                 "X-Goog-FieldMask": "places.location,places.formattedAddress,places.displayName",
                 "User-Agent": config.USER_AGENT}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT) as resp:
            d = json.loads(resp.read().decode())
        usage.bump("places")
        places = d.get("places") or []
        if not places:
            return None
        loc = places[0]["location"]
        return {"lat": loc["latitude"], "lng": loc["longitude"], "confidence": "medium",
                "source": "places", "matched": places[0].get("formattedAddress", "")[:80]}
    except Exception:
        return None


def _geocode_google(q: dict):
    if not config.GOOGLE_API_KEY:
        raise RuntimeError("ENGINE=google but GOOGLE_MAPS_API_KEY is not set.")
    url = _GOOGLE + "?" + http.qs(
        {"address": q["clean"], "region": "in", "key": config.GOOGLE_API_KEY})
    d = http.get_json(url)
    usage.bump("geocode")
    if not d or d.get("status") != "OK" or not d.get("results"):
        return _nominatim_pincode(q["pincode"])  # graceful fallback
    r = d["results"][0]
    loc = r["geometry"]["location"]
    loc_type = r["geometry"].get("location_type", "")
    conf = {"ROOFTOP": "high", "RANGE_INTERPOLATED": "high",
            "GEOMETRIC_CENTER": "medium", "APPROXIMATE": "low"}.get(loc_type, "medium")
    result = {"lat": loc["lat"], "lng": loc["lng"], "confidence": conf,
              "source": "google", "matched": r.get("formatted_address", "")}
    if conf != "high" and config.USE_PLACES:   # sharpen informal addresses via POI search
        pl = _places_search(q["clean"])
        if pl:
            return pl
    return result


# ---------------------------------------------------------------------------
# Public API (cached)
# ---------------------------------------------------------------------------
def geocode(raw: str, cache) -> dict | None:
    """Return {lat,lng,confidence,source,matched} for a raw address, or None."""
    q = address.build_queries(raw)
    key = q["clean"]
    if not key:
        return None
    cached = cache.get(key)
    if cached is not None:
        return cached or None  # cached can be {} meaning "known miss"

    if config.ENGINE == "google":
        res = _geocode_google(q)
    else:
        res = _geocode_osm(q)

    cache.set(key, res or {})  # remember misses too, to avoid re-querying
    return res
