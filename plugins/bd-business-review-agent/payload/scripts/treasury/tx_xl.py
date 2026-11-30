"""Treasury workbooks: shared layout and the formula-driven check.

Firm rule: every number is an input or a formula. Treasury workbooks therefore put the records the engine used on
input / data tabs (blue on yellow) and compute every result with Excel formulas; excel_check() then recalculates
the workbook in desktop Excel, compares the cells the engine also computed, runs scripts/qa/xlsx_audit.py and saves
the calculated values into the file.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import datetime as dt
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qa"))
import xlsx_audit  # noqa: E402

HEAD = PatternFill("solid", fgColor="1F3864")
INPUT_FILL, INPUT_FONT = PatternFill("solid", fgColor="FFF7D6"), Font(color="0000CC")
FILLS = {"PASS": "C6EFCE", "OK": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C", "WARN": "FFEB9C", "INFO": "EDEDED"}
MONEY, PCT, PCT2, DATE = "#,##0;(#,##0);-", "0.0%", "0.00%", "yyyy-mm-dd"


def col(j):
    return get_column_letter(j)


def title(ws, client, t, note, as_of, stamp):
    ws["A1"], ws["A2"], ws["A3"] = f"{client} -- {t}", note, f"As of {as_of} | {stamp}"
    ws["A1"].font, ws["A2"].font, ws["A3"].font = Font(bold=True, size=13), Font(italic=True, size=9), Font(size=8, color="7F7F7F")


def hdr(ws, r, vals, c0=1):
    for j, v in enumerate(vals, start=c0):
        c = ws.cell(r, j, v)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, horizontal="center")


def inp(cell, v, fmt=None):
    if isinstance(v, str) and len(v) == 10 and v[4] == "-" and v[7] == "-":
        try:
            v = dt.date.fromisoformat(v)
        except ValueError:
            pass
    cell.value = v
    cell.font, cell.fill = INPUT_FONT, INPUT_FILL
    if fmt:
        cell.number_format = fmt
    elif isinstance(v, (dt.date, dt.datetime)):
        cell.number_format = DATE
    elif isinstance(v, float) and abs(v) >= 1000:
        cell.number_format = MONEY
    return cell


def f(cell, formula, fmt=None, bold=False):
    cell.value = formula
    if fmt:
        cell.number_format = fmt
    if bold:
        cell.font = Font(bold=True)
    return cell


def data_table(ws, r0, cols, records, widths=None):
    """cols: [(key, label, fmt or None)]. Writes a header at r0 and one input-styled row per record. Returns
    ({key: absolute range}, {key: column letter}, first row, last row)."""
    hdr(ws, r0, [lab for _, lab, _ in cols])
    for i, rec in enumerate(records, start=r0 + 1):
        for j, (k, _, fmt) in enumerate(cols, start=1):
            v = rec.get(k) if isinstance(rec, dict) else rec[j - 1]
            inp(ws.cell(i, j), v, fmt)
    a, z = r0 + 1, max(r0 + 1, r0 + len(records))
    letters = {k: col(j) for j, (k, _, _) in enumerate(cols, start=1)}
    rng = {k: f"'{ws.title}'!${c}${a}:${c}${z}" for k, c in letters.items()}
    for j, w in enumerate(widths or [], start=1):
        ws.column_dimensions[col(j)].width = w
    return rng, letters, a, z


def params(ws, r0, rows, wb=None):
    """rows: [(name, label, value, fmt, note)] as input cells in column B; defines workbook names when wb is given.
    Returns {name: absolute ref}."""
    from openpyxl.workbook.defined_name import DefinedName
    hdr(ws, r0, ["Parameter", "Value", "Note"])
    out = {}
    for i, (nm, lab, v, fmt, note) in enumerate(rows, start=r0 + 1):
        ws.cell(i, 1, lab)
        inp(ws.cell(i, 2), v, fmt)
        ws.cell(i, 3, note or "").font = Font(italic=True, size=9, color="6B7280")
        out[nm] = f"'{ws.title}'!$B${i}"
        if wb is not None:
            wb.defined_names[nm] = DefinedName(nm, attr_text=out[nm])
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, 48)
    ws.column_dimensions["B"].width = max(ws.column_dimensions["B"].width or 0, 14)
    return out


def checks_sheet(wb, client, as_of, stamp, checks):
    ck = wb.create_sheet("Checks")
    title(ck, client, "Checks", "", as_of, stamp)
    hdr(ck, 5, ["Check", "Result", "Detail"])
    for k, c in enumerate(checks, start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=FILLS.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
    ck.column_dimensions["A"].width, ck.column_dimensions["C"].width = 30, 120
    return ck


def _num(v):
    if hasattr(v, "year") and hasattr(v, "month"):
        return dt.date(v.year, v.month, v.day).isoformat()
    return v


def excel_check(path, expect, tol_money=0.5, tol_rate=1e-6, checks_sheet="Checks"):
    """expect: [(sheet, cell, engine value, label)]. Recalculates in desktop Excel, compares, saves the values.
    Returns {"result": PASS / FAIL / NOT RUN, "compared": n, "mismatches": [...], "audit": {...}}."""
    au = xlsx_audit.audit(path)
    out = {"compared": 0, "mismatches": [], "audit": {"result": au["result"], "typed": au["typed_violations"][:10],
                                                       "literals": au["literal_violations"][:10]}}
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        out["result"] = f"NOT RUN (desktop Excel not available: {ex})"
        return out
    xl.Visible, xl.DisplayAlerts = False, False
    try:
        wb = xl.Workbooks.Open(os.path.abspath(path))
        xl.CalculateFull()
        for sheet, cell, exp, lab in expect:
            v = _num(wb.Worksheets(sheet).Range(cell).Value)
            out["compared"] += 1
            if isinstance(exp, (int, float)) and not isinstance(exp, bool):
                tol = tol_money if abs(exp) >= 100 else tol_rate
                ok = isinstance(v, (int, float)) and abs(v - exp) <= tol
            else:
                ok = (v if v not in (None, "") else None) == (exp if exp not in (None, "") else None)
            if not ok:
                out["mismatches"].append(f"{lab} ({sheet}!{cell}): Excel {v} vs engine {exp}")
        out["result"] = "PASS" if not out["mismatches"] and au["result"] == "PASS" else "FAIL"
        if checks_sheet:
            row = check_row(out)
            ws = wb.Worksheets(checks_sheet)
            r = ws.Cells(ws.Rows.Count, 1).End(-4162).Row + 1          # xlUp
            ws.Cells(r, 1).Value, ws.Cells(r, 2).Value, ws.Cells(r, 3).Value = row["check"], row["result"], row["detail"]
            ws.Cells(r, 2).Interior.Color = 0xCEEFC6 if row["result"] == "PASS" else 0xCEC7FF
        wb.Save()
        wb.Close(False)
    finally:
        xl.Quit()
    return out


def check_row(xc):
    """A Checks-tab row for the formula-driven check."""
    if xc["result"].startswith("NOT RUN"):
        return {"check": "Workbook formulas = engine", "result": "REVIEW", "detail": xc["result"], "rule": ""}
    det = (f"{xc['compared']} figures recalculated in Excel equal the engine; formula-driven audit {xc['audit']['result']}"
           if xc["result"] == "PASS" else "; ".join(xc["mismatches"][:3] + xc["audit"]["typed"][:2] + xc["audit"]["literals"][:2]))
    return {"check": "Workbook formulas = engine", "result": xc["result"], "detail": det, "rule": ""}
