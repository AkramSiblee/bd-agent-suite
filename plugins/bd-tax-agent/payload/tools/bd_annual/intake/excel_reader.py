"""Read a filled Company Intake Workbook into the engine's intake dict (the same shape as the JSON intake).

Label-based lookup: a field is found by its label in column A of its sheet (the trailing " *" of required fields
is ignored), so a reviewer can insert rows without breaking the reader. Tables are read from the header row down
to the last non-blank row. Template placeholders and blanks become "not given".
"""
from datetime import date, datetime

from openpyxl import load_workbook

from . import layout as LY
from .schema import DIVIDEND_FIELDS, EXPENSE_FIELDS, IntakeError


def _norm(s):
    return str(s or "").replace("*", "").strip().lower()


def _value(v, typ):
    if v is None or (isinstance(v, str) and (not v.strip() or v.strip().lower().startswith("e.g"))):
        return None
    if typ == "bool":
        return str(v).strip().lower() in ("yes", "y", "true", "1")
    if typ == "date":
        if isinstance(v, datetime):
            return v.date().isoformat()
        if isinstance(v, date):
            return v.isoformat()
        return str(v).strip()[:10]
    if typ == "number":
        if isinstance(v, (int, float)):
            return float(v) if isinstance(v, float) else v
        try:
            return float(str(v).replace(",", ""))
        except ValueError:
            return str(v)  # left for the validator to name
    if typ == "ay":
        return str(v).strip()
    return str(v).strip() if isinstance(v, str) else v


def _fields(ws, fields):
    labels = {}
    for r in range(1, ws.max_row + 1):
        lab = _norm(ws.cell(row=r, column=1).value)
        if lab:
            labels[lab] = ws.cell(row=r, column=2).value
    out = {}
    for key, label, typ, _req, _h in fields:
        v = _value(labels.get(_norm(label)), typ)
        if v is not None:
            out[key] = v
    return out


def _rows(ws, first_col, ncols, start_row):
    rows = []
    for r in range(start_row, ws.max_row + 1):
        vals = [ws.cell(row=r, column=first_col + j).value for j in range(ncols)]
        if all(v in (None, "") for v in vals):
            continue
        rows.append(vals)
    return rows


def read_workbook(path):
    try:
        wb = load_workbook(path, data_only=False)
    except Exception as e:  # noqa: BLE001
        raise IntakeError("cannot open %s: %s" % (path, e))
    missing = [s for s in (LY.SH_COMPANY, LY.SH_PL, LY.SH_ADJ, LY.SH_EXP, LY.SH_FA, LY.SH_LOSS, LY.SH_CRED) if s not in wb.sheetnames]
    if missing:
        raise IntakeError("not a Company Intake Workbook: missing sheet(s) %s (start from templates/Company_Intake_Workbook.xlsx)"
                          % ", ".join(missing))
    intake = {}
    for sheet, fields in LY.FIELD_SHEETS:
        got = _fields(wb[sheet], fields)
        if sheet == LY.SH_EXP:
            if got:
                intake["expenses"] = got
        elif sheet == LY.SH_CRED:
            div_keys = {f[0] for f in DIVIDEND_FIELDS}
            div = {k: v for k, v in got.items() if k in div_keys}
            intake.update({k: v for k, v in got.items() if k not in div_keys})
            if div:
                intake["dividends"] = div
        else:
            intake.update(got)
    # manual adjustments
    for kind, desc, amt in _rows(wb[LY.SH_ADJ], 1, 3, LY.TABLE_HEADER_ROW + 1):
        if amt in (None, ""):
            continue
        blk = "deductions" if _norm(kind).startswith("deduct") else "add_backs"
        intake.setdefault(blk, []).append({"label": desc or "", "amount": _value(amt, "number")})
    # perquisites
    perqs = [_value(v[1], "number") for v in _rows(wb[LY.SH_EXP], LY.PERQ_START_COL, 2, 4) if v[1] not in (None, "")]
    if perqs:
        intake.setdefault("expenses", {})["perquisites_by_employee"] = perqs
    # fixed assets (input columns A-J only)
    for v in _rows(wb[LY.SH_FA], 1, 10, LY.TABLE_HEADER_ROW + 1):
        desc, cls, opening, adds, first, car, disp, proceeds, acc, cost = v
        if not cls:
            raise IntakeError("fixed asset row %r has no asset class" % (desc or "?"))
        a = {"description": desc, "asset_class": str(cls).strip(), "opening_wdv": _value(opening, "number") or 0.0,
             "additions": _value(adds, "number") or 0.0}
        for k, raw in (("first_year", first), ("passenger_car", car), ("disposed", disp)):
            if _value(raw, "bool"):
                a[k] = True
        if proceeds not in (None, ""):
            a["disposal_proceeds"] = _value(proceeds, "number")
        if acc not in (None, ""):
            a["accelerated_year"] = int(_value(acc, "number"))
        if cost not in (None, ""):
            a["cost"] = _value(cost, "number")
        intake.setdefault("fixed_assets", []).append(a)
    # losses
    for v in _rows(wb[LY.SH_LOSS], 1, 2, LY.TABLE_HEADER_ROW + 1):
        if v[0] in (None, ""):
            raise IntakeError("losses sheet: a loss amount has no assessment year")
        intake.setdefault("losses_brought_forward", []).append({"assessment_year": str(v[0]).strip(), "amount": _value(v[1], "number")})
    return intake


EXPENSE_KEYS = [f[0] for f in EXPENSE_FIELDS]
