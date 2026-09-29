"""The core: read sheets -> geocode -> route -> compare -> flag.

Produces the run dict that matches the agreed frontend data contract, so the
same output feeds the Streamlit preview now and the Next.js UI later.
"""
from __future__ import annotations

from pathlib import Path

from . import address, cache as cachemod, config, excel_reader, gemini, geocode, routing, usage

_CONF_RANK = {"high": 3, "medium": 2, "low": 1, "none": 0}


def _combine_conf(a: str, b: str) -> str:
    return min([a, b], key=lambda c: _CONF_RANK.get(c, 0))


def _endpoint(raw: str, gcache, query: str = "") -> dict:
    """Geocode one address. `query` is the Gemini-cleaned search string (if any);
    we geocode that but keep the original `raw` for display."""
    q = address.build_queries(raw)
    res = geocode.geocode(query or raw, gcache)
    display_clean = query or q["clean"]
    if res:
        return {"raw": raw, "clean": display_clean, "lat": res["lat"], "lng": res["lng"],
                "geocode_confidence": res["confidence"], "matched": res.get("matched", "")}
    return {"raw": raw, "clean": display_clean, "lat": None, "lng": None,
            "geocode_confidence": "none", "matched": ""}


def _assess(se_km, ai_km, ai_km_max, measurable):
    """Fraud = claiming MORE than the trip is worth. We compare the SE's number
    against Google's LONGEST reasonable route (lenient), and only flag an
    over-claim beyond the threshold. Under-claims are never fraud.

    Returns (flag, reasons, over_km).
    """
    if not measurable:
        return ("major", ["unmeasurable"], None) if se_km is not None else ("none", [], None)
    if se_km is None:
        return "none", [], None
    over = round(se_km - ai_km_max, 2)  # + => claimed beyond even the longest route
    if over > config.FLAG_KM:
        sev = "major" if over > config.FLAG_KM * config.MAJOR_MULTIPLIER else "minor"
        return sev, ["overclaim"], over
    return "none", [], max(over, 0.0)


def analyze_files(paths, progress=None) -> dict:
    gcache, rcache = cachemod.geocode_cache(), cachemod.route_cache()
    gemcache = cachemod.JsonCache(config.CACHE_DIR / "gemini.json")
    engineers = []
    total = len(paths)

    for i, path in enumerate(paths):
        name = Path(path).name
        if progress:
            progress(i, total, name, "reading")
        try:
            sheet = excel_reader.read_sheet(path)
        except Exception as e:  # noqa: BLE001 - one bad file must not kill the run
            engineers.append({"employee_name": "", "employee_id": "", "month": "",
                              "source_file": name, "status": "error", "error": str(e),
                              "legs": [], "se_total_km": 0, "ai_total_km": 0,
                              "flagged_count": 0, "padded_km": 0})
            continue

        # Clean this sheet's addresses with Gemini first (batched + cached), so
        # geocoding gets a good landmark query instead of the messy raw text.
        sheet_raws = [x for lg in sheet["legs"] for x in (lg["from_raw"], lg["to_raw"])]
        if progress:
            progress(i, total, name, "cleaning addresses (AI)")
        gemini.clean_addresses(sheet_raws, gemcache)

        legs_out = []
        for j, leg in enumerate(sheet["legs"]):
            if progress:
                progress(i, total, name, f"leg {j+1}/{len(sheet['legs'])}")
            frm = _endpoint(leg["from_raw"], gcache, gemini.cleaned_for(leg["from_raw"], gemcache))
            to = _endpoint(leg["to_raw"], gcache, gemini.cleaned_for(leg["to_raw"], gemcache))

            measurable = frm["lat"] is not None and to["lat"] is not None
            ai_km = ai_km_max = diff_km = diff_pct = over_km = None
            route_source = route_poly = None
            if measurable:
                r = routing.route_km((frm["lat"], frm["lng"]), (to["lat"], to["lng"]), rcache)
                ai_km, ai_km_max = r["km"], r["km_max"]
                route_source, route_poly = r["source"], r["polyline"]
                if leg["se_km"] is not None:
                    diff_km = round(ai_km - leg["se_km"], 2)
                    diff_pct = round((abs(diff_km) / leg["se_km"] * 100), 1) if leg["se_km"] else None

            flag, reasons, over_km = _assess(leg["se_km"], ai_km, ai_km_max, measurable)

            conf = _combine_conf(frm["geocode_confidence"], to["geocode_confidence"])
            if measurable and conf == "low" and "geocode_low_confidence" not in reasons:
                reasons.append("geocode_low_confidence")

            legs_out.append({
                "row": leg["row"], "sr_no": leg["sr_no"], "date": leg["date"],
                "from": {k: frm[k] for k in ("raw", "clean", "lat", "lng", "geocode_confidence")},
                "to": {k: to[k] for k in ("raw", "clean", "lat", "lng", "geocode_confidence")},
                "client": leg["client"], "purpose": leg["purpose"],
                "se_km": leg["se_km"], "ai_km": ai_km, "ai_km_max": ai_km_max,
                "diff_km": diff_km, "diff_pct": diff_pct, "over_km": over_km,
                "flag": flag, "reasons": reasons,
                "route_source": route_source, "route_polyline": route_poly,
                "needs_review": flag != "none" or conf in ("low", "none"),
                "_pair": (frm["clean"], to["clean"]),
            })

        _cross_checks(legs_out)

        se_total = round(sum(l["se_km"] for l in legs_out if l["se_km"]), 1)
        ai_total = round(sum(l["ai_km"] for l in legs_out if l["ai_km"]), 1)
        padded = round(sum(l["over_km"] for l in legs_out
                           if l["flag"] != "none" and l.get("over_km")), 1)
        for l in legs_out:
            l.pop("_pair", None)

        engineers.append({
            "employee_name": sheet["employee_name"], "employee_id": sheet["employee_id"],
            "month": sheet["month"], "source_file": name, "status": "ok",
            "se_total_km": se_total, "ai_total_km": ai_total,
            "diff_km": round(ai_total - se_total, 1),
            "diff_pct": round(abs(ai_total - se_total) / se_total * 100, 1) if se_total else 0,
            "flagged_count": sum(1 for l in legs_out if l["flag"] != "none"),
            "padded_km": padded, "legs": legs_out,
        })

    gcache.save(); rcache.save(); usage.flush()
    if progress:
        progress(total, total, "", "done")

    return _build_run(engineers)


def _cross_checks(legs) -> None:
    """Map-free suspicion signals: same route entered inconsistently."""
    from collections import defaultdict
    by_pair = defaultdict(list)
    for l in legs:
        if l["se_km"] is not None:
            by_pair[l["_pair"]].append(l)
    for pair, group in by_pair.items():
        vals = [l["se_km"] for l in group]
        if max(vals) - min(vals) > config.REPEAT_TOLERANCE_KM:
            for l in group:
                if "repeat_inconsistent" not in l["reasons"]:
                    l["reasons"].append("repeat_inconsistent")
                l["needs_review"] = True
                if l["flag"] == "none":
                    l["flag"] = "minor"


def _build_run(engineers) -> dict:
    import datetime as dt
    leg_count = sum(len(e["legs"]) for e in engineers)
    flagged = sum(e.get("flagged_count", 0) for e in engineers)
    return {
        "run": {
            "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
            "engine": "google_maps" if config.ENGINE == "google" else "osm",
            "threshold": {"km": config.FLAG_KM, "pct": config.FLAG_PCT,
                          "require_both": config.REQUIRE_BOTH},
            "totals": {
                "se_count": len(engineers),
                "leg_count": leg_count,
                "flagged_leg_count": flagged,
                "se_total_km": round(sum(e.get("se_total_km", 0) for e in engineers), 1),
                "ai_total_km": round(sum(e.get("ai_total_km", 0) for e in engineers), 1),
                "total_padded_km": round(sum(e.get("padded_km", 0) for e in engineers), 1),
            },
        },
        "engineers": sorted(engineers, key=lambda e: e.get("padded_km", 0), reverse=True),
    }
