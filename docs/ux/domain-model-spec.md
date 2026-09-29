# Domain Model Spec — FoxScan Distance Verification (Accountant Review UI)

> Produced before any UI code. Approved by: __________ · Date: 2026-09-28
> Method: `ux-architect/references/01-domain-model.md`
> Frontend session. Backend contract owned by the "Site engineer distance fraud detection" session.
> Stack (agreed): React + Vite + TypeScript · Leaflet + OSM tiles · Option B (local FastAPI).

---

## 1. Workflow

Every month each site engineer fills a sheet listing the trips they made by bike to visit
clients — for each trip the place they started, the place they went, and how many kilometres
it was. The accountant gathers everyone's sheets for the month, hands them over to be
checked, and gets back the real driving distance for every trip alongside what the engineer
wrote down. The accountant looks first at who claimed the most extra kilometres, opens that
engineer to read their trips one by one, sees the padded trips highlighted, opens a
suspicious trip to look at the two addresses and the route on a map, decides whether it is
an honest mistake or padding, and finally hands the marked-up sheets and a summary to
whoever signs off the petrol reimbursement.

## 2. Roles

| Role | What they are trying to finish | Frequency | Context |
|---|---|---|---|
| Accountant (sole user) | Find and confirm padded travel claims for the month, produce a defensible marked-up summary | Monthly, in one sitting | Office desk, mouse+keyboard, one screen, files sit locally |
| Site engineer | *(not a UI user)* — their sheet is the input; they never log in | — | — |

## 3. Objects

Noun-forage from §1: month, engineer, sheet, **trip** (from-place, to-place, kilometres),
client, real distance, claimed distance, padded trips, map/route, addresses, verdict, summary.

| Object | Attributes | Sort / filter by | Relationships (cardinality) | CTAs (accountant) |
|---|---|---|---|---|
| **Report** | month, generated_at, engine badge (`google_maps`), threshold (pct, km, both/either), totals {se_count, leg_count, flagged_leg_count, se_total_km, ai_total_km, total_padded_km} | — (one active at a time) | 1 Report → many Engineers | create (drop sheets + set threshold → Process), view dashboard, export, start new |
| **Engineer** | employee_id, employee_name, month, source_file, se_total_km, ai_total_km, diff_km, diff_pct, flagged_count, padded_km, status (`ok` / `has_errors` / `unlocatable_addresses`) | padded_km ↓, flagged_count ↓, diff_pct ↓, name, status | 1 Report · many Legs | open detail, download this engineer's marked-up sheet |
| **Leg** *(shown to user as "Trip")* | row, sr_no, date, client, purpose, se_km, ai_km, diff_km, diff_pct, flag (`none`/`minor`/`major`), reasons[], needs_review, from{…}, to{…}, route_polyline | flag severity, needs_review, diff_km, date | 1 Engineer | open detail, **record verdict** (mark OK / confirm padding / correct pin), filter "flagged only" |

**Deliberately NOT objects** (attributes / implementation detail):
- **Address** (from / to) — a sub-part of a Leg: `raw`, `clean`, `lat`, `lng`, `geocode_confidence`. Rendered inside the Leg detail, never listed on its own.
- **Sheet / Excel file** — the input medium that populates a Report and the export artifact; `source_file` is an attribute of Engineer. Never a first-class browsable object (M2: avoids "upload/file" as a user concept).
- **Job / progress** — implementation of Report creation; surfaced only as the *processing state* of the Report, never as a thing the user manages.
- **Route / polyline** — an attribute of a Leg, drawn only in its detail.
- **Flag / reason** — attributes of a Leg, shown as color + chips.

> Vocabulary note (M7): backend field is `legs[]`. UI surfaces each as **"Trip"** because that
> is the accountant's word; every code identifier stays `leg` to match the contract. This is a
> single documented label mapping, not a second vocabulary. Confirm this is acceptable, else
> we use "Leg" in the UI too.

## 4. Create / See / Correct

| Item | CREATE (what they tap) | SEE (which screen) | CORRECT (what they tap) | Pass? |
|---|---|---|---|---|
| Report | "New Report" → drop month's sheets → set threshold → **Process** | Report dashboard | "Start new report" (re-drop) / "Re-run with new threshold" | ✓ |
| Report ↔ Engineers | falls out of Process (each sheet = one Engineer) | dashboard table rows | re-run report | ✓ |
| Engineer ↔ Legs | falls out of Process | Engineer detail → Trips section | re-run report | ✓ |
| Threshold (pct, km, both/either) | fields + toggle on New Report screen | shown as a chip on dashboard header | "Re-run with new threshold" | ✓ |
| Flag severity (none/minor/major) | computed by backend at process time | color on Trip row + legend + Engineer badge | (not user-set — comes from backend) | ✓ |
| Geocoded pin (from/to lat,lng) | backend geocodes | Leg detail map + confidence chip | **"Correct pin"** in Leg detail → drag/drop marker | ⚠ see §8-R2 |
| **Accountant verdict** (OK / confirmed padding / corrected) | **buttons in Leg detail** | chip on Trip row + "reviewed" filter + summary count | re-open Leg, change verdict | ⚠ see §8-R1 |
| Export (marked-up sheets + summary) | "Export" on dashboard, "Download sheet" on Engineer | download starts (browser permission) | re-download | ✓ |

Two ⚠ rows are unresolved at the **model/contract** level, not the layout level. They go to §8.
No screen is designed for them until the contract question is settled.

## 5. Screens

| # | Screen | Object | Type | Primary action | Nested sections | States needed |
|---|---|---|---|---|---|---|
| 1 | New Report | Report | form / create | **Process files** | drop-list of added sheets; threshold settings | ideal, empty (no files yet), partial (some files invalid type), error (nothing droppable) |
| 2 | Processing | Report | wizard (progress) | *(none — auto-advances)* | live per-file progress; warnings list | loading (determinate: files_done/files_total + current_file), partial (finished with warnings), error (job failed) |
| 3 | Report dashboard | Report → Engineers | dashboard + collection | **Open top offender** (implicit: click a row) | KPI cards (totals); "top offenders" engineer table; export | ideal, empty (0 flagged — clean month), partial (some engineers `has_errors`/`unlocatable`), loading (re-run), error |
| 4 | Engineer detail | Engineer → Legs | detail | **Review flagged trips** | engineer header (claimed vs measured, padded km); Trips table (flagged red); "flagged only" filter; download sheet | ideal, empty (engineer with no legs), partial (some legs unmeasurable), loading, error |
| 5 | Leg (Trip) detail | Leg | detail (modal/side panel) | **Record verdict** | raw vs cleaned address; map with 2 pins + route; flag reasons chips; verdict buttons | ideal, partial (route_polyline null → straight line + note; ai_km null → "couldn't measure"), low-confidence banner, error |

Navigation map:
```
Report (dashboard, #3)
  └─ Engineer (detail, #4)
       └─ Leg / "Trip" (detail modal, #5)
(New Report #1 → Processing #2 → Report dashboard #3)
```
N2 check — from any object every relative is one action away: dashboard→engineer (row click),
engineer→leg (row click), leg→engineer (back/breadcrumb), engineer→dashboard (breadcrumb). ✓

## 6. Flow order

1. **New Report** — accountant drops the month's sheets and sets the threshold. *(container first: the Report is created before its contents are known)*
2. **Processing** — watch each sheet being checked; note any warnings.
3. **Report dashboard** — land on the ranked "top offenders" + month totals.
4. **Engineer detail** — open the worst offender, scan all their trips, flagged ones red.
5. **Leg detail** — open a suspicious trip, look at addresses + map, record a verdict.
6. **Export** — download the marked-up sheets and summary for sign-off.

Why this order matches the real work: the accountant physically gathers the sheets first,
then reviews worst-first, then hands off — data never flows "organise later." Container
(Report) before contents (Engineers, Legs).

## 7. AI / model-driven surfaces

The geocoding, distance measurement, and flagging are the "model" here. Invariants applied:

| Surface | What it does | Interpretation shown FIRST | Correction path | Manual fallback | Confirm needed |
|---|---|---|---|---|---|
| Leg detail | cleans address text, geocodes both ends, measures driving distance, flags padding | raw→cleaned address, pins on map, measured route + `ai_km`, confidence in words — *before* the flag verdict (AI1) | "Correct pin" (AI2); verdict override always available | low-confidence & unmeasurable legs still listed and reviewable — no dead end (AI3) | confirming padding is an internal record, not external — soft confirm only (AI6) |

- **AI4** confidence shown as words (high / medium / low), not raw scores.
- **AI5** the measured value (`ai_km`) is visually distinct from the engineer-entered value (`se_km`) — different column style/label ("Measured" vs "Claimed"), never blended.
- Empty-state capability line (screen 5 / dashboard):
  > "Distances are measured by Google Maps driving routes and compared to what each engineer wrote. It flags likely padding — it does not decide fraud; you do."

## 8. Flagged risks

| # | Risk | Invariant | Proposed model-level fix (needs backend + user agreement) |
|---|---|---|---|
| **R1** | **Accountant verdict has nowhere to live.** The Leg detail offers "mark OK / confirm padding / correct pin," but the data contract is read-only backend output with no verdict field and Option B has no save endpoint. Verdicts would vanish on refresh — the accountant redoes work every session. | M5, S6, A4 | Add a `verdict` attribute to Leg (`unreviewed`/`ok`/`confirmed`/`corrected`) + optional `note`. Persist via a new endpoint (`POST /jobs/{id}/legs/{row}/verdict`) **or** a local `verdicts.json` the app writes. Backend + user to choose. Until then, screen 5's verdict buttons are **designed but disabled with reason** (A5), not faked. |
| **R2** | **"Correct pin" implies recompute.** Dragging a corrected geocode point should change `ai_km` and possibly the flag — that's backend distance logic, which is not on the frontend. | M5, AI2 | Either (a) "Correct pin" submits new coords → backend recomputes that leg, or (b) drop "correct pin" from v1 and keep verdict-only. Recommend (b) for v1, (a) later. |
| **R3** | "Trip" vs "Leg" label mapping. | M7 | Confirm friendly label "Trip" over field name `leg`, or standardize on "Leg". Low risk, one-line decision. |

**No screen 5 verdict UI is finalized until R1 is resolved.** Everything else (screens 1–4,
map, dashboard, filtering, export, states) is unblocked.

## 9. Out of scope (v1)

- Login / multi-user / roles — single local accountant, no auth.
- Historical report archive / month-over-month trends — one active Report at a time.
- Editing engineer source sheets in-app — sheets are read-only inputs; corrections happen via verdict/export, never by rewriting the SE's file.
- Any distance calculation, geocoding, or threshold logic on the frontend — all comes from backend.
- Notifying engineers / emailing anyone — export hand-off only.

## 10. Validation plan

| Method | Participants | Task given | Success criterion |
|---|---|---|---|
| First-click test (wireframe) | The accountant + 2–4 finance peers | "Find the engineer who padded the most kilometres this month." | ≥4/5 click the top dashboard row / KPI, not settings or export |
| First-click test | same | "Show only the suspicious trips for this engineer." | ≥4/5 find the "flagged only" filter |
| Moderated walkthrough | The accountant | Full flow: drop sheets → find padding → mark a verdict → export | Finishes without asking what a screen means |

---

### Approval gate

- [ ] §1 workflow confirmed by the accountant (or user on their behalf)
- [ ] §4 — R1 and R2 resolved with backend (§8) so there are zero open ⚠ before screen 5 build
- [ ] §5 screen set agreed
- [ ] §6 order agreed
- [ ] §3 "Trip" vs "Leg" label decided (R3)

**Build begins only after these are checked.** Next deliverable after approval: low-fidelity
wireframes for screens 1→5, one surface per pass.
