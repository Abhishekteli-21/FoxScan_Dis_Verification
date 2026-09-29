"""FoxScan · Distance Verification — drag-drop UI for the accountant.

Drop SE travel sheets -> AI checks every leg on Google Maps (bike routing,
Gemini-cleaned addresses) -> flags over-claims -> download annotated Excels.
"""
from __future__ import annotations

import io
import tempfile
import urllib.parse
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

from foxscan import analyze, config, excel_writer, usage

st.set_page_config(page_title="FoxScan · Distance Verification",
                   page_icon="🛵", layout="wide")

# --------------------------------------------------------------------------- CSS
st.markdown("""
<style>
#MainMenu, footer {visibility:hidden;}
.block-container {padding-top:1.4rem; max-width:1250px;}
.hero {background:linear-gradient(100deg,#1F3B57 0%,#2563EB 100%); color:#fff;
       border-radius:16px; padding:22px 28px; margin-bottom:18px;}
.hero h1 {margin:0; font-size:1.7rem; font-weight:800; letter-spacing:-.02em;}
.hero p  {margin:.35rem 0 0; opacity:.9; font-size:.98rem;}
.pill {display:inline-block; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.25);
       padding:3px 11px; border-radius:999px; font-size:.78rem; margin-right:6px; margin-top:10px;}
.kpi {background:#fff; border:1px solid #E7ECF2; border-radius:14px; padding:16px 18px;
      box-shadow:0 1px 3px rgba(16,32,58,.05);}
.kpi .n {font-size:1.9rem; font-weight:800; line-height:1.1; color:#12233B;}
.kpi .l {font-size:.8rem; color:#66788C; text-transform:uppercase; letter-spacing:.05em; margin-top:2px;}
.kpi.red   .n{color:#E03131;} .kpi.amber .n{color:#E8940C;} .kpi.green .n{color:#2F9E44;}
.legcard{border:1px solid #E7ECF2;border-left:5px solid #E03131;border-radius:10px;
         padding:10px 14px;margin-bottom:8px;background:#FFF8F8;}
.legcard.minor{border-left-color:#E8940C;background:#FFFCF3;}
.legcard .lchead{margin-bottom:5px;font-size:.95rem;}
.over{color:#E03131;font-weight:800;margin-left:8px;}
.legcard.minor .over{color:#E8940C;}
.badge{font-size:.72rem;font-weight:700;padding:1px 8px;border-radius:999px;
       background:#FDE7E9;color:#C92A38;margin-left:6px;}
.legcard.minor .badge{background:#FCF0D8;color:#9A6700;}
.sumline{font-size:1.02rem;margin:.4rem 0 1rem;}
small.muted{color:#7A8899;}
a.gm{background:#2563EB;color:#fff!important;padding:4px 10px;border-radius:7px;
     text-decoration:none;font-size:.8rem;font-weight:600;}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------- header
key_ok = bool(config.GOOGLE_API_KEY)
st.markdown(f"""
<div class="hero">
  <h1>🛵 FoxScan · Distance Verification</h1>
  <p>Drop the site engineers' travel sheets — every trip is checked against Google Maps and
     over-claimed distances are flagged for you.</p>
  <span class="pill">Engine: {'Google Maps' if config.ENGINE=='google' else 'OpenStreetMap'}</span>
  <span class="pill">Routing: two-wheeler 🏍️</span>
  <span class="pill">Address AI: {'Gemini ✓' if config.GEMINI_API_KEY else 'off'}</span>
</div>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    threshold = st.slider("Flag when claimed **over the longest route** by more than (km)",
                          0.5, 6.0, 2.0, 0.5,
                          help="Higher = fewer, only bigger over-claims. Lower = stricter.")
    st.divider()
    st.markdown("**How it works**")
    st.markdown(
        "1. Reads every From→To leg\n"
        "2. Gemini cleans the messy address\n"
        "3. Google finds the bike distance\n"
        "4. Flags legs claimed **higher** than the real route\n"
        "5. Uncertain locations are marked *verify on map* — never auto-blamed")
    if not key_ok:
        st.error("No Google key found in .env — running on the free OSM engine (less accurate).")

    st.divider()
    st.markdown("**📊 Google usage** (5,000/day cap · 10,000/month free)")
    tday, tmon = usage.today(), usage.month()

    def _quota(label, kind):
        used = tday.get(kind, 0)
        left = max(usage.DAILY_CAP - used, 0)
        st.caption(f"{label}: **{used:,}** used today · **{left:,}** left of the {usage.DAILY_CAP:,}/day cap")
        st.progress(min(used / usage.DAILY_CAP, 1.0))

    _quota("Geocoding", "geocode")
    _quota("Routes", "routes")
    mtot = tmon.get("geocode", 0) + tmon.get("routes", 0)
    st.caption(f"This month: **{mtot:,}** calls of the {usage.FREE_MONTH:,}/month free limit")
    st.caption(f"Gemini (address AI) today: **{tday.get('gemini', 0):,}**")
    st.caption("_Counts calls this tool made — cached lookups are free and don't count._")

# --------------------------------------------------------------------------- helpers
def gmaps_link(frm: str, to: str) -> str:
    return ("https://www.google.com/maps/dir/?api=1&origin="
            + urllib.parse.quote(frm) + "&destination=" + urllib.parse.quote(to))


def kpi(col, n, label, kind=""):
    col.markdown(f'<div class="kpi {kind}"><div class="n">{n}</div>'
                 f'<div class="l">{label}</div></div>', unsafe_allow_html=True)


def legs_dataframe(legs, flagged_only=False):
    rows = []
    for l in legs:
        if flagged_only and l["flag"] == "none":
            continue
        diff = (round(l["se_km"] - l["ai_km_max"], 1)
                if l["se_km"] is not None and l["ai_km_max"] is not None else None)
        rows.append({
            "Row": l["row"], "Date": l["date"],
            "From": (l["from"]["raw"] or "").replace("\n", " ")[:38],
            "To": (l["to"]["raw"] or "").replace("\n", " ")[:38],
            "Client": l["client"],
            "SE km": round(l["se_km"], 1) if l["se_km"] is not None else None,
            "Google km": round(l["ai_km_max"], 1) if l["ai_km_max"] is not None else None,
            "Difference": diff,
            "Status": {"none": "✅ OK", "minor": "🟠 CHECK", "major": "🔴 FLAG"}[l["flag"]],
        })
    return pd.DataFrame(rows)


def style_legs(df):
    def color(row):
        if "🔴" in row["Status"]:
            return ["background-color:#F8D7DA"] * len(row)
        if "🟠" in row["Status"]:
            return ["background-color:#FDECC8"] * len(row)
        return ["background-color:#EDF7ED"] * len(row)   # OK rows = soft green
    return (df.style.apply(color, axis=1)
            .format({"SE km": "{:.1f}", "Google km": "{:.1f}", "Difference": "{:+.1f}"},
                    na_rep="—"))

# --------------------------------------------------------------------------- upload
st.subheader("1 · Drop the travel sheets")
files = st.file_uploader("Drag & drop one or many SE Excel files (.xlsx, .xls, .xlsm)",
                         type=["xlsx", "xls", "xlsm"], accept_multiple_files=True)

c1, c2 = st.columns([1, 3])
run_clicked = c1.button("▶ Run verification", type="primary", disabled=not files,
                        width="stretch")
if files:
    c2.caption(f"{len(files)} file(s) ready: " + ", ".join(f.name for f in files[:6])
               + (" …" if len(files) > 6 else ""))

if run_clicked and files:
    tmpdir = Path(tempfile.mkdtemp(prefix="foxscan_"))
    src_paths = {}
    for f in files:
        p = tmpdir / f.name
        p.write_bytes(f.getbuffer())
        src_paths[f.name] = str(p)

    config.FLAG_KM = float(threshold)   # apply the slider
    bar = st.progress(0.0, text="Starting…")

    def cb(done, total, name, msg):
        frac = done / max(total, 1)
        if msg.startswith("leg "):
            try:
                j, n = msg.split()[1].split("/")
                frac = (done + int(j) / int(n)) / max(total, 1)
            except Exception:
                pass
        bar.progress(min(frac, 1.0), text=f"{name} — {msg}")

    with st.spinner("Checking every trip on Google Maps…"):
        run = analyze.analyze_files(list(src_paths.values()), progress=cb)
    bar.progress(1.0, text="Done")
    st.session_state["run"] = run
    st.session_state["src_paths"] = src_paths
    st.rerun()   # refresh so the usage panel reflects this run's calls

# --------------------------------------------------------------------------- results
run = st.session_state.get("run")
if run:
    t = run["run"]["totals"]
    st.subheader("2 · Results")
    cols = st.columns(5)
    kpi(cols[0], t["se_count"], "Engineers")
    kpi(cols[1], t["leg_count"], "Trips checked")
    kpi(cols[2], t["flagged_leg_count"], "Flagged", "red" if t["flagged_leg_count"] else "green")
    kpi(cols[3], f'{t["total_padded_km"]:.0f}', "Over-claimed km", "amber")
    kpi(cols[4], f'{t["se_total_km"]:.0f}', "SE total km")

    tab1, tab2, tab3 = st.tabs(["🏆 Top offenders", "👤 By engineer", "⬇️ Downloads"])

    # ---- Top offenders
    with tab1:
        rows = [{
            "Rank": i + 1, "Employee": e.get("employee_name", ""),
            "ID": e.get("employee_id", ""), "Legs": len(e["legs"]),
            "Flagged": e.get("flagged_count", 0), "Over-claimed km": e.get("padded_km", 0),
            "SE total km": e.get("se_total_km", 0), "Google total km": e.get("ai_total_km", 0),
            "File": e.get("source_file", ""),
        } for i, e in enumerate(run["engineers"])]
        df = pd.DataFrame(rows)
        st.caption("Ranked by over-claimed km — check the top of this list first.")
        st.dataframe(df, width="stretch", hide_index=True, column_config={
            "Over-claimed km": st.column_config.ProgressColumn(
                "Over-claimed km", format="%.1f",
                max_value=float(max([r["Over-claimed km"] for r in rows] + [1]))),
            "SE total km": st.column_config.NumberColumn(format="%.0f"),
            "Google total km": st.column_config.NumberColumn(format="%.0f"),
        })

    # ---- By engineer
    with tab2:
        names = [f'{e.get("employee_name","(?)")}  ·  {e.get("flagged_count",0)} flags'
                 for e in run["engineers"]]
        idx = st.selectbox("Select an engineer", range(len(names)),
                           format_func=lambda i: names[i])
        e = run["engineers"][idx]
        m = st.columns(4)
        kpi(m[0], len(e["legs"]), "Trips")
        kpi(m[1], e.get("flagged_count", 0), "Over-claimed",
            "red" if e.get("flagged_count") else "green")
        kpi(m[2], f'{e.get("padded_km",0):.1f}', "Total over km", "amber")
        kpi(m[3], f'{e.get("se_total_km",0):.0f} → {e.get("ai_total_km",0):.0f}', "SE → Google km")

        ok = sum(1 for l in e["legs"] if l["flag"] == "none")
        st.markdown(f'<p class="sumline">✅ <b>{ok}</b> trips look fine &nbsp;·&nbsp; '
                    f'🚩 <b>{e.get("flagged_count",0)}</b> over-claimed &nbsp;·&nbsp; '
                    f'total over-claimed <b>{e.get("padded_km",0):.1f} km</b></p>',
                    unsafe_allow_html=True)

        flagged = [l for l in e["legs"] if l["flag"] != "none"]
        if flagged:
            st.markdown(f"#### 🚩 {len(flagged)} trips to review")
            for l in flagged:
                cls = "minor" if l["flag"] == "minor" else ""
                se = l["se_km"] if l["se_km"] is not None else 0.0
                frm = (l["from"]["raw"] or "").replace(chr(10), " ")[:52]
                to = (l["to"]["raw"] or "").replace(chr(10), " ")[:52]
                if l["ai_km"] is None:            # address couldn't be located
                    head = '<span class="over">📍 location not found — verify manually</span>'
                    body = (f"SE wrote <b>{se:.1f} km</b> &nbsp;·&nbsp; "
                            "Google couldn't locate one of the addresses")
                else:
                    over = l["over_km"] or 0.0
                    aimax = l["ai_km_max"] if l["ai_km_max"] is not None else 0.0
                    badge = "FLAG" if l["flag"] == "major" else "CHECK"
                    if over > 0.05:
                        tag = f"▲ +{over:.1f} km over-claimed"
                    elif "repeat_inconsistent" in l["reasons"]:
                        tag = "🔁 same trip logged with different distances"
                    else:
                        tag = "needs a look"
                    head = f'<span class="badge">{badge}</span><span class="over">{tag}</span>'
                    body = (f"SE wrote <b>{se:.1f} km</b> &nbsp;·&nbsp; "
                            f"real bike route ≈ <b>{aimax:.1f} km</b>")
                st.markdown(f"""
<div class="legcard {cls}">
  <div class="lchead"><b>Row {l['row']}</b> · {l['date']} {head}</div>
  {body} &nbsp;<small class="muted">{', '.join(l['reasons'])}</small><br>
  <small class="muted">{frm} → {to}</small>
  &nbsp; <a class="gm" href="{gmaps_link(l['from']['clean'], l['to']['clean'])}" target="_blank">Verify on Google Maps ↗</a>
</div>""", unsafe_allow_html=True)
        else:
            st.success("✅ No over-claims for this engineer — all trips check out.")

        with st.expander("Show all trips (full table)"):
            only = st.checkbox("Flagged only", value=False, key=f"only{idx}")
            st.dataframe(style_legs(legs_dataframe(e["legs"], only)),
                         width="stretch", hide_index=True)

        src = st.session_state.get("src_paths", {}).get(e.get("source_file", ""))
        if src:
            out = excel_writer.write_annotated(e, src)
            st.download_button("⬇️ Download this engineer's annotated Excel",
                               data=Path(out).read_bytes(), file_name=out.name,
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    # ---- Downloads
    with tab3:
        st.markdown("Download everything the accountant needs:")
        if st.button("📦 Prepare all files (annotated sheets + summary)"):
            src_paths = st.session_state.get("src_paths", {})
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                summ = excel_writer.write_summary(run)
                z.write(summ, summ.name)
                for e in run["engineers"]:
                    src = src_paths.get(e.get("source_file", ""))
                    if src:
                        ap = excel_writer.write_annotated(e, src)
                        z.write(ap, ap.name)
            st.session_state["zip"] = buf.getvalue()
        if st.session_state.get("zip"):
            st.download_button("⬇️ Download ZIP (all results)", data=st.session_state["zip"],
                               file_name="FoxScan_results.zip", mime="application/zip")
else:
    st.info("⬆️ Drop one or more SE travel sheets above, then press **Run verification**.")
