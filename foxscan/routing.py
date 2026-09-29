"""Routing: two coordinates -> real driving distance in km.

Returns a range, not a single number, because there is never one "true"
distance — Google offers several valid routes and a rider may take any of them
(or a longer detour around a closure). We keep:
    km      - Google's recommended route (what Maps shows first)
    km_max  - the LONGEST alternative Google offers (used for lenient flagging)
    km_min  - the shortest

Engine-pluggable:
  * "osm"    -> OSRM public server (free, no key).
  * "google" -> Routes API (computeRoutes), two-wheeler by default.
"""
from __future__ import annotations

import json
import math
import urllib.request

from . import config, http, usage

_OSRM = "https://router.project-osrm.org/route/v1/driving/"
_GOOGLE_ROUTES = "https://routes.googleapis.com/directions/v2:computeRoutes"


def _haversine_km(a, b) -> float:
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def _key(a, b) -> str:
    return f"{config.TRAVEL_MODE}|{a[0]:.5f},{a[1]:.5f}|{b[0]:.5f},{b[1]:.5f}"


def _route_osrm(a, b):
    url = (f"{_OSRM}{a[1]},{a[0]};{b[1]},{b[0]}"
           "?overview=false&alternatives=true")
    d = http.get_json(url, config.OSRM_MIN_INTERVAL)
    if d and d.get("code") == "Ok" and d.get("routes"):
        kms = [r["distance"] / 1000.0 for r in d["routes"]]
        return kms, None
    return None, None


def _route_google(a, b):
    body = {
        "origin": {"location": {"latLng": {"latitude": a[0], "longitude": a[1]}}},
        "destination": {"location": {"latLng": {"latitude": b[0], "longitude": b[1]}}},
        "travelMode": config.TRAVEL_MODE,
        "computeAlternativeRoutes": True,
    }
    # TWO_WHEELER/DRIVE support traffic-aware; keep it simple & reproducible.
    if config.TRAVEL_MODE in ("DRIVE", "TWO_WHEELER"):
        body["routingPreference"] = "TRAFFIC_AWARE"
    req = urllib.request.Request(
        _GOOGLE_ROUTES, data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": config.GOOGLE_API_KEY,
            "X-Goog-FieldMask": "routes.distanceMeters,routes.polyline.encodedPolyline",
            "User-Agent": config.USER_AGENT,
        }, method="POST")
    usage.bump("routes")
    try:
        with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT) as r:
            d = json.loads(r.read().decode())
        routes = d.get("routes") or []
        if not routes:
            return None, None
        kms = [rt["distanceMeters"] / 1000.0 for rt in routes]
        poly = routes[0].get("polyline", {}).get("encodedPolyline")
        return kms, poly
    except Exception:
        return None, None


def route_km(a, b, cache) -> dict:
    """Return {km, km_max, km_min, source, polyline}. a,b are (lat,lng)."""
    key = _key(a, b)
    cached = cache.get(key)
    if cached is not None:
        return cached

    poly = None
    if config.ENGINE == "google" and config.GOOGLE_API_KEY:
        kms, poly = _route_google(a, b)
        source = "google"
    else:
        kms, poly = _route_osrm(a, b)
        source = "osrm"

    if not kms:  # last-resort estimate so the run always completes
        est = round(_haversine_km(a, b) * 1.3, 2)
        kms, source = [est], "approx_haversine"

    result = {
        "km": round(kms[0], 2),
        "km_max": round(max(kms), 2),
        "km_min": round(min(kms), 2),
        "source": source,
        "polyline": poly,
    }
    cache.set(key, result)
    return result
