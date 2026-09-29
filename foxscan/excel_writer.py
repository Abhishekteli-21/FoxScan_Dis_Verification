"""Write results to Excel: a clean formatted per-engineer report + master summary.

Displayed "Google km" is the longest reasonable route Google offers - the same
number the flag is computed against - so SE km, Google km and Over-claim always
reconcile (SE - Google = Over-claim when positive).
"""
from __future__ import annotations

import urllib.parse
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config

_HEAD_FILL = PatternFill("solid", fgColor="1F3B57")
_INFO_FILL = PatternFill("solid", fgColor="EAF1FB")
_RED = PatternFill("solid", fgColor="F8D0D4")
_AMBER = PatternFill("solid", fgColor="FCE9BE")
_GREEN = PatternFill("solid", fgColor="E7F4E7")
_WHITE_BOLD = Font(color="FFFFFF", bold=True, size=11)
_TITLE = Font(color="FFFFFF", bold=True, size=16)
_thin = Side(style="thin", color="D5DBE3")
_BORDER = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
_WRAP = Alignment(wrap_text=True, vertical="top")
_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

_COLS = [
    ("Sr", 6, "center"), ("Date", 12, "center"),
    ("From", 40, "wrap"), ("To", 40, "wrap"),
    ("Client", 18, "left"), ("Purpose", 16, "left"),
    ("SE km", 9, "center"), ("Google km", 10, "center"), ("Difference km", 13, "center"),
    ("Status", 9, "center"), ("Reason", 24, "wrap"), ("Verify", 11, "center"),
]
_STATUS = {"none": "OK", "minor": "CHECK", "major": "FLAG"}


def _gmaps(frm, to):
    return ("https://www.google.com/maps/dir/?api=1&origin="
            + urllib.parse.quote(frm or "") + "&destination=" + urllib.parse.quote(to or ""))


def _est_lines(text, width):
    longest = max((len(seg) for seg in str(text).split("\n")), default=0)
    return max(1, -(-longest // max(width - 3, 8)), str(text).count("\n") + 1)


def write_annotated(engineer, src_path=None, out_dir=None):
    out_dir = Path(out_dir or config.OUTPUT_DIR)
    out_dir.mkdir(exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Verification"
    ws.sheet_view.showGridLines = False
    ncol = len(_COLS)
    last = get_column_letter(ncol)

    ws.merge_cells("A1:" + last + "1")
    c = ws["A1"]
    c.value, c.fill, c.font, c.alignment = "FoxScan \u00b7 Distance Verification", _HEAD_FILL, _TITLE, _CENTER
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:" + last + "2")
    c = ws["A2"]
    c.value = ("Employee: {}        ID: {}        Month: {}".format(
        engineer.get("employee_name", ""), engineer.get("employee_id", ""),
        engineer.get("month", "")))
    c.font, c.alignment, c.fill = Font(bold=True, size=11), _LEFT, _INFO_FILL
    ws.row_dimensions[2].height = 20

    ws.merge_cells("A3:" + last + "3")
    c = ws["A3"]
    c.value = ("Trips: {}        Flagged: {}        Over-claimed: {:.1f} km        "
               "SE total: {:.0f} km        Google total: {:.0f} km        "
               "Flag rule: over-claim > {:g} km".format(
                   len(engineer["legs"]), engineer.get("flagged_count", 0),
                   engineer.get("padded_km", 0), engineer.get("se_total_km", 0),
                   engineer.get("ai_total_km", 0), config.FLAG_KM))
    c.font, c.alignment, c.fill = Font(size=10, color="41505F"), _LEFT, _INFO_FILL
    ws.row_dimensions[3].height = 18

    hr = 5
    for i, (name, width, _a) in enumerate(_COLS, 1):
        cell = ws.cell(row=hr, column=i, value=name)
        cell.fill, cell.font, cell.alignment, cell.border = _HEAD_FILL, _WHITE_BOLD, _CENTER, _BORDER
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[hr].height = 24

    r = hr + 1
    for leg in engineer["legs"]:
        google = leg.get("ai_km_max")
        diff = (round(leg.get("se_km") - google, 1)
                if leg.get("se_km") is not None and google is not None else None)
        frm = (leg["from"]["raw"] or "").replace("\r", " ").strip()
        to = (leg["to"]["raw"] or "").replace("\r", " ").strip()
        vals = [
            leg.get("sr_no", ""), leg.get("date", ""), frm, to,
            leg.get("client", ""), leg.get("purpose", ""),
            leg.get("se_km"), google, diff, _STATUS[leg["flag"]], ", ".join(leg["reasons"]),
        ]
        for i, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=i, value=v)
            align = _COLS[i - 1][2]
            cell.alignment = _WRAP if align == "wrap" else (_CENTER if align == "center" else _LEFT)
            if _COLS[i - 1][0] == "Difference km":
                cell.number_format = "+0.0;-0.0;0.0"
            elif _COLS[i - 1][0].endswith("km"):
                cell.number_format = "0.0"

        fill = _RED if leg["flag"] == "major" else _AMBER if leg["flag"] == "minor" else _GREEN
        for i in range(1, ncol + 1):
            cc = ws.cell(row=r, column=i)
            cc.fill, cc.border = fill, _BORDER

        if leg["flag"] != "none":
            vc = ws.cell(row=r, column=ncol, value="Open \u2197")
            vc.hyperlink = _gmaps(leg["from"]["clean"], leg["to"]["clean"])
            vc.font = Font(color="2563EB", underline="single", bold=True)
            vc.alignment = _CENTER

        lines = max(_est_lines(frm, 40), _est_lines(to, 40))
        ws.row_dimensions[r].height = 15 * min(max(lines, 1), 4) + 6
        r += 1

    ws.freeze_panes = "A" + str(hr + 1)
    stem = (Path(src_path).stem if src_path else "") or engineer.get("employee_name", "report")
    out = out_dir / (stem + "__checked.xlsx")
    wb.save(out)
    return out


def write_summary(run, out_dir=None):
    out_dir = Path(out_dir or config.OUTPUT_DIR)
    out_dir.mkdir(exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Top Offenders"
    ws.sheet_view.showGridLines = False
    headers = ["Rank", "Employee", "ID", "Month", "Trips", "Flagged",
               "Over-claimed km", "SE total km", "Google total km", "File", "Status"]

    last = get_column_letter(len(headers))
    ws.merge_cells("A1:" + last + "1")
    c = ws["A1"]
    c.value, c.fill, c.font, c.alignment = "FoxScan \u00b7 Top Offenders (all engineers)", _HEAD_FILL, _TITLE, _CENTER
    ws.row_dimensions[1].height = 28

    for k, h in enumerate(headers, 1):
        cell = ws.cell(row=2, column=k, value=h)
        cell.fill, cell.font, cell.alignment, cell.border = _HEAD_FILL, _WHITE_BOLD, _CENTER, _BORDER
    ws.row_dimensions[2].height = 22

    for i, e in enumerate(run["engineers"], 1):
        row = [i, e.get("employee_name", ""), e.get("employee_id", ""), e.get("month", ""),
               len(e["legs"]), e.get("flagged_count", 0), round(e.get("padded_km", 0), 1),
               round(e.get("se_total_km", 0), 1), round(e.get("ai_total_km", 0), 1),
               e.get("source_file", ""), e.get("status", "")]
        for k, v in enumerate(row, 1):
            cell = ws.cell(row=i + 2, column=k, value=v)
            cell.border = _BORDER
            cell.alignment = _CENTER if k not in (2, 4, 10) else _LEFT
            if headers[k - 1].endswith("km"):
                cell.number_format = "0.0"
        if e.get("padded_km", 0) >= 10:
            for k in range(1, len(headers) + 1):
                ws.cell(row=i + 2, column=k).fill = _RED

    for k, w in enumerate([6, 22, 12, 16, 7, 8, 14, 12, 14, 26, 9], 1):
        ws.column_dimensions[get_column_letter(k)].width = w
    ws.freeze_panes = "A3"
    out = out_dir / "FoxScan_summary.xlsx"
    wb.save(out)
    return out
