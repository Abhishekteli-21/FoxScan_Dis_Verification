"""Quick command-line test:  python run_cli.py <sheet.xlsx> [more.xlsx ...]

Prints a per-leg table and a summary so you can see the pipeline working
before the Streamlit UI. Uses the free OSM engine by default.
"""
from __future__ import annotations

import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console is cp1252 by default
except Exception:
    pass

from foxscan.analyze import analyze_files


def _p(done, total, name, msg):
    print(f"  [{done}/{total}] {name} … {msg}", end="\r", flush=True)


def main(paths):
    run = analyze_files(paths, progress=_p)
    print(" " * 70, end="\r")
    t = run["run"]["totals"]
    print("\n" + "=" * 78)
    print(f"ENGINE: {run['run']['engine']}   threshold: >{run['run']['threshold']['km']} km")
    print(f"SEs: {t['se_count']}  legs: {t['leg_count']}  FLAGGED: {t['flagged_leg_count']}")
    print(f"SE total: {t['se_total_km']} km   AI total: {t['ai_total_km']} km   "
          f"padded: {t['total_padded_km']} km")
    for e in run["engineers"]:
        print("\n" + "-" * 78)
        print(f"{e['employee_name']} ({e['employee_id']})  [{e['status']}]  "
              f"flagged {e.get('flagged_count',0)}  padded {e.get('padded_km',0)} km")
        if e["status"] != "ok":
            print("   ERROR:", e.get("error")); continue
        # confidence + route-source breakdown tells us how trustworthy the run is
        from collections import Counter
        conf = Counter(l["from"]["geocode_confidence"] for l in e["legs"])
        conf.update(l["to"]["geocode_confidence"] for l in e["legs"])
        src = Counter(l["route_source"] for l in e["legs"] if l["route_source"])
        print("   geocode confidence (both endpoints):", dict(conf))
        print("   route source:", dict(src))
        print(f"   {'row':>4} {'date':<11} {'SE':>6} {'AI':>6} {'diff':>6} {'flag':<6} reasons")
        for l in e["legs"]:
            mark = {"none": "   ", "minor": " ! ", "major": "###"}.get(l["flag"], "")
            se = f"{l['se_km']:.1f}" if l["se_km"] is not None else "-"
            ai = f"{l['ai_km']:.1f}" if l["ai_km"] is not None else "-"
            df = f"{l['diff_km']:+.1f}" if l["diff_km"] is not None else "-"
            print(f" {mark}{l['row']:>4} {l['date']:<11} {se:>6} {ai:>6} {df:>6} "
                  f"{l['flag']:<6} {','.join(l['reasons'])}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python run_cli.py <sheet.xlsx> [more.xlsx ...]"); sys.exit(1)
    main(sys.argv[1:])
