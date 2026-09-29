"""Read a Site Engineer's travel-reimbursement sheet into structured data.

Handles the real layout seen in the sample:
  rows 1-4  : title + "Employee Full Name:", "Employee ID:", "Month:"
  row  5    : column headers
  rows 6+   : one travel leg per row (From / To / Client / Purpose / Distance)
  last row  : grand total (From & To blank)

Columns are located by header *name*, so a small layout shift won't break it.
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

import openpyxl


def open_workbook(path, data_only: bool = True):
    """Load a workbook from .xlsx/.xlsm (openpyxl) or legacy .xls (via pandas/xlrd,
    rebuilt as an openpyxl grid so the rest of the code is format-agnostic)."""
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        return openpyxl.load_workbook(path, data_only=data_only)
    import pandas as pd  # xlrd backend handles .xls
    df = pd.read_excel(path, header=None, dtype=object, sheet_name=0)
    wb = openpyxl.Workbook()
    ws = wb.active
    for _, row in df.iterrows():
        ws.append([None if pd.isna(v) else v for v in row.tolist()])
    return wb


def _norm(v) -> str:
    return "" if v is None else str(v).strip()


def _find_label(ws, label: str) -> str | None:
    pat = re.compile(re.escape(label), re.I)
    for row in ws.iter_rows(min_row=1, max_row=6):
        for cell in row:
            t = _norm(cell.value)
            if pat.search(t):
                # value may be "Employee ID: UR010214" in one cell
                after = re.split(pat, t, maxsplit=1)[-1].lstrip(":;- ").strip()
                if after:
                    return after
    return None


def _locate_header(ws):
    for r in range(1, 12):
        labels = {c.column: _norm(c.value).lower() for c in ws[r]}
        joined = " | ".join(labels.values())
        if "from location" in joined and "to location" in joined:
            colmap = {}
            for col, text in labels.items():
                if "from location" in text: colmap["from"] = col
                elif "to location" in text: colmap["to"] = col
                elif "client" in text: colmap["client"] = col
                elif "purpose" in text: colmap["purpose"] = col
                elif "distance" in text: colmap["se_km"] = col
                elif "date" in text: colmap["date"] = col
                elif text.startswith("sr") or "sr. no" in text: colmap["sr_no"] = col
            return r, colmap
    return None, {}


def _fmt_date(v) -> str:
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.strftime("%Y-%m-%d")
    return _norm(v)


def _to_float(v):
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(\.\d+)?", _norm(v))
    return float(m.group()) if m else None


def read_sheet(path: str | Path) -> dict:
    """Return {employee_name, employee_id, month, source_file, legs:[...]}."""
    path = Path(path)
    wb = open_workbook(path, data_only=True)
    ws = wb[wb.sheetnames[0]]

    meta = {
        "employee_name": _find_label(ws, "Employee Full Name") or _find_label(ws, "Name") or "",
        "employee_id": _find_label(ws, "Employee ID") or "",
        "month": _find_label(ws, "Month") or "",
        "source_file": path.name,
    }

    header_row, cm = _locate_header(ws)
    if not header_row:
        raise ValueError(f"Could not find the 'From Location / To Location' header row in {path.name}")

    legs = []
    last_date, last_sr = "", ""
    for r in range(header_row + 1, ws.max_row + 1):
        def cell(colkey):
            col = cm.get(colkey)
            return ws.cell(row=r, column=col).value if col else None

        frm = _norm(cell("from"))
        to = _norm(cell("to"))
        if not frm and not to:
            continue  # blank line or the grand-total row

        d = _fmt_date(cell("date"))
        if d:
            last_date = d
        sr = _norm(cell("sr_no"))
        if sr:
            last_sr = sr

        legs.append({
            "row": r,
            "sr_no": last_sr,
            "date": last_date,
            "from_raw": frm,
            "to_raw": to,
            "client": _norm(cell("client")),
            "purpose": _norm(cell("purpose")),
            "se_km": _to_float(cell("se_km")),
        })

    return {**meta, "legs": legs}
