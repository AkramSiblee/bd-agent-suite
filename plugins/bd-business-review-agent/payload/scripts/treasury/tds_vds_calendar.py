"""Treasury module (6), feature 9: TDS / VDS deduction check and deposit calendar.

For every payment the company makes as a withholding entity:
  * TDS: the expected deduction = gross x the tax-table rate for the payment's category (wht_rate), +50% when the
    payee cannot show proof of submission of return (wht_no_psr_uplift); compared with what was deducted;
  * VDS: the expected VAT deducted at source = the value excluding VAT x the VDS Rules 2025 schedule rate for the
    service code (tax-table vds_rate, 52 codes incl. the 2026 amendment), when the company is a withholding entity; nil
    in the rule 5 cases (category 'none', or a PKI / POS invoice showing the buyer's BIN); every tenant pays VAT on rent.
And the calendar of what must be paid and filed, from the tax table:
  * TDS deposit: Tax at Source Rules 2026 (SRO 273) rule 9, same as the 2024 Rules -- July-May within 2 weeks after the month-end; June 1-20 within
    7 days, other June days the next day, the last working day of June the same day (wht_deposit_rule);
  * VDS: a VAT-registered company adds it to its own VAT return (monthly, 15 days after the month-end, from 1 Oct 2026;
    quarterly before: vat_filing_rules) and pays it with the net VAT; an unregistered one deposits it within 15 days of paying the
    supplier (vds_rules);
  * Mushak 6.6 certificates to suppliers within 3 working days of filing the return (registered) or of depositing;
  * quarterly withholding-tax returns by the 25th of the month after the quarter (wht_return_rule).
Bangladesh weekend (Friday, Saturday) moves a due date to the next working day; public holidays are not modelled.
Late items get indicative interest: TDS 2% a month for at most 24 months (ITA 2023 s.143(3)-(4)); VAT 1% a month (VAT Act 2012 s.127).

Input: Input/Treasury/Withholding.xlsx (blank: --make-template). Output:
<outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_TDS_VDS_BDT.xlsx and _handoff/tds_vds.json.

    python scripts/treasury/tds_vds_calendar.py [--client X] [--as-of YYYY-MM-DD]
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

import argparse
import calendar
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "report"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "qa"))
import json  # noqa: E402

import brlib  # noqa: E402
import tax_tables  # noqa: E402
from cash_position import _paths  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402
from statements import to_date  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
COLS = ["Date paid", "Voucher", "Payee", "TDS category", "Value excl. VAT", "Payee PSR", "TDS deducted", "TDS deposited on",
        "VDS category", "VAT on invoice", "PKI / POS invoice", "VDS deducted", "VDS deposited on", "Mushak 6.6 issued on"]
SETTINGS = [("as_of", None, "YYYY-MM-DD"), ("vat_registered", "yes", "is the company VAT-registered?"),
            ("withholding_entity", "yes", "yes for a limited company, bank, NGO, school, government body or turnover above "
                                          "Tk 10 crore (VDS Rules 2025 rule 2(1)(b)); no = only VAT on rent applies"),
            ("vat_return_frequency", "monthly", "monthly (required from 1 Oct 2026) / quarterly (Jul-Sep 2026 only)")]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def working_day(d):
    """Bangladesh weekend is Friday and Saturday: move to Sunday."""
    while d.weekday() in (4, 5):
        d += dt.timedelta(days=1)
    return d


def add_working_days(d, n):
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() not in (4, 5):
            n -= 1
    return d


def month_end(d):
    return dt.date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def last_working_day_of_june(year):
    d = dt.date(year, 6, 30)
    while d.weekday() in (4, 5):
        d -= dt.timedelta(days=1)
    return d


def tds_due(d):
    """Deposit deadline for TDS deducted on date d: Tax at Source Rules 2026 (SRO 273), rule 9 (tax-table BD-WHT-DEPOSIT).
    July-May: within 2 weeks after the month-end (moved off a Friday / Saturday); June 1-20: within 7 days; other June
    days: the next day; the last working day of June: the same day."""
    if d.month == 6:
        if d >= last_working_day_of_june(d.year):
            return d
        if d.day <= 20:
            return d + dt.timedelta(days=7)
        return d + dt.timedelta(days=1)
    return working_day(month_end(d) + dt.timedelta(days=14))


def vat_period_end(d, freq):
    if freq == "monthly":
        return month_end(d)
    q_end_month = ((d.month - 1) // 3 + 1) * 3
    return month_end(dt.date(d.year, q_end_month, 1))


def vat_return_due(period_end, freq, rules):
    if freq == "monthly" and rules.get("monthly_days_after_period_end"):  # VAT Act s.64 from 1 Oct 2026
        return working_day(period_end + dt.timedelta(days=int(rules["monthly_days_after_period_end"])))
    if freq == "monthly":
        n = period_end + dt.timedelta(days=1)
        return working_day(month_end(n))
    return working_day(period_end + dt.timedelta(days=int(rules["quarterly_days_after_period_end"])))


def deposit_status(rs, amt_key, dep_key, due, as_of, paid_word):
    """Status of one due-date group, by amount: what is outstanding (and overdue once the due date has passed), what was
    deposited on time and what was deposited late -- a partial deposit must not show the whole obligation as overdue."""
    on_time = sum(r[amt_key] for r in rs if r[dep_key] and r[dep_key] <= due)
    late_paid = sum(r[amt_key] for r in rs if r[dep_key] and r[dep_key] > due)
    unpaid = sum(r[amt_key] for r in rs if not r[dep_key])
    paid = on_time + late_paid
    parts = []
    if unpaid and as_of > due:
        parts.append(f"overdue {unpaid:,.0f} not {paid_word}")
    elif unpaid:
        parts.append(f"{unpaid:,.0f} to {'deposit' if paid_word == 'deposited' else 'pay'}")
    if late_paid:
        parts.append(f"{late_paid:,.0f} {paid_word} late")
    if on_time and parts:
        parts.append(f"{on_time:,.0f} {paid_word} on time")
    status = "; ".join(parts) if parts else paid_word
    return status, {"deposited": round(paid, 2), "outstanding": round(unpaid, 2),
                    "overdue": round(unpaid, 2) if as_of > due else 0.0, "deposited_late": round(late_paid, 2)}


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    tbl = tax_tables.load()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Payments"
    ws.append(COLS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    # long lists go on a hidden Lists sheet: an inline Excel list is limited to 255 characters
    ls = wb.create_sheet("Lists")
    lists = {"D": tax_tables.categories("wht_rate", tbl) + ["salary", "none"],
             "I": tax_tables.categories("vds_rate", tbl) + ["none"], "F": ["yes", "no"], "K": ["yes", "no"]}
    for j, (col, opts) in enumerate(lists.items(), start=1):
        letter = openpyxl.utils.get_column_letter(j)
        for i, o in enumerate(opts, start=1):
            ls.cell(i, j, o)
        dv = DataValidation(type="list", formula1=f"=Lists!${letter}$1:${letter}${len(opts)}", allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}3000")
    ls.sheet_state = "hidden"
    for i in range(1, len(COLS) + 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 15
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    for k, v, n in SETTINGS:
        st.append([k, v, n])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_input(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    it = wb["Payments"].iter_rows(values_only=True)
    hdr = [str(h).strip() if h else "" for h in next(it)]
    rows = []
    for r in it:
        d = dict(zip(hdr, r))
        amt = d.get("Value excl. VAT", d.get("Gross amount"))
        if amt in (None, "") or not d.get("Date paid"):
            continue
        g = lambda k: to_date(d.get(k)) if d.get(k) else None  # noqa: E731
        rows.append({"date": g("Date paid"), "voucher": d.get("Voucher"), "payee": d.get("Payee"),
                     "tds_cat": str(d.get("TDS category") or "none").strip(), "gross": float(amt),
                     "psr": str(d.get("Payee PSR") or "yes").strip().lower() != "no",
                     "tds": float(d.get("TDS deducted") or 0), "tds_dep": g("TDS deposited on"),
                     "vds_cat": str(d.get("VDS category") or "none").strip(), "vat_inv": float(d.get("VAT on invoice") or 0),
                     "pki": str(d.get("PKI / POS invoice") or "no").strip().lower() == "yes",
                     "vds": float(d.get("VDS deducted") or 0), "vds_dep": g("VDS deposited on"), "m66": g("Mushak 6.6 issued on")})
    st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]}
    return rows, st


def build(client=None, as_of=None):
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    p = os.path.join(inputs, "Treasury", "Withholding.xlsx")
    if not os.path.exists(p):
        raise SystemExit(f"[{MODULE}] no {p}: create it with --make-template")
    rows, st = read_input(p)
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or max(r["date"] for r in rows))[:10])
    tbl = tax_tables.load()
    reg = str(st.get("vat_registered") or "yes").lower() in ("yes", "y", "true")
    wentity = str(st.get("withholding_entity") or "yes").lower() in ("yes", "y", "true")
    freq = str(st.get("vat_return_frequency") or "").lower()
    uplift = tax_tables.lookup("wht_no_psr_uplift", "BD", as_of, tbl)["value"]["uplift"]
    dep_rule = tax_tables.lookup("wht_deposit_rule", "BD", as_of, tbl)
    ret_rule = tax_tables.lookup("wht_return_rule", "BD", as_of, tbl)["value"]
    vds_rules = tax_tables.lookup("vds_rules", "BD", as_of, tbl)["value"]
    vat_rule = tax_tables.lookup("vat_filing_rules", "BD", as_of, tbl)
    vat_filing = vat_rule["value"]
    freq_note = ""
    if freq not in ("monthly", "quarterly"):
        freq = vat_filing["default_frequency"]
    elif freq == "quarterly" and not vat_filing.get("quarterly_allowed", True):
        freq, freq_note = "monthly", "quarterly VAT returns are no longer allowed (VAT Act s.64 from 1 Oct 2026) -> monthly"
    tds_int = dep_rule["value"]["late_interest_per_month"]
    vat_int = 0.01
    entries = {"BD-WHT-NO-PSR", dep_rule["id"], "BD-WHT-RETURN", "BD-VDS-RULES", vat_rule["id"]}
    checks, cal = [], []
    if freq_note:
        checks.append(chk("VAT return frequency", "REVIEW", freq_note))
    asked = str(st.get("vat_return_frequency") or "").lower()

    def row_vat_rule(d):
        # the VAT-return rule in force on the payment date: quarterly allowed for Jul-Sep 2026, monthly from 1 Oct 2026
        try:
            e = tax_tables.lookup("vat_filing_rules", "BD", d, tbl)
        except LookupError:
            return freq, vat_filing
        entries.add(e["id"])
        v = e["value"]
        f = asked if asked in ("monthly", "quarterly") else v["default_frequency"]
        if f == "quarterly" and not v.get("quarterly_allowed", True):
            f = "monthly"
        return f, v
    for r in rows:
        # ---- TDS
        r["tds_rate"], r["tds_expected"] = 0.0, 0.0
        if r["tds_cat"] not in ("none", "salary"):
            try:
                e = tax_tables.lookup("wht_rate", "BD", r["date"], tbl, key=r["tds_cat"])
                entries.add(e["id"])
                r["tds_rate"] = e["value"]["rate"] * (1 + (0 if r["psr"] else uplift))
                r["tds_expected"] = round(r["gross"] * r["tds_rate"], 2)
            except LookupError:
                checks.append(chk(f"{r['voucher']} TDS category", "FAIL", f"'{r['tds_cat']}' is not a wht_rate category"))
        r["tds_short"] = max(0.0, r["tds_expected"] - r["tds"])
        r["tds_due"] = tds_due(r["date"]).isoformat() if r["tds"] > 0 or r["tds_expected"] > 0 else None
        # ---- VDS
        # VDS (VDS Rules 2025): only the rule 3(1) schedule and procurement providers; a withholding entity deducts,
        # every tenant pays VAT on rent; nothing on PKI / POS invoices and the other rule 5 cases ('none')
        r["vds_expected"] = 0.0
        if r["vds_cat"] not in ("none", "") and not r["pki"] and (wentity or r["vds_cat"] == "rent_premises"):
            try:
                e = tax_tables.lookup("vds_rate", "BD", r["date"], tbl, key=r["vds_cat"])
                entries.add(e["id"])
                r["vds_rate"] = e["value"]["rate"]
                r["vds_expected"] = round(r["gross"] * e["value"]["rate"], 2)   # on the value excluding VAT
            except LookupError:
                checks.append(chk(f"{r['voucher']} VDS category", "FAIL", f"'{r['vds_cat']}' is not a service code in the "
                                                                          "VDS Rules 2025 schedule (tax-table vds_rate) or "
                                                                          "not in force on that date"))
        elif r["vds"] > 0 and not wentity and r["vds_cat"] != "rent_premises":
            checks.append(chk(f"{r['voucher']} VDS not required", "REVIEW", "the company is not a withholding entity: "
                                                                             "VAT should not have been deducted"))
        r["vds_short"] = max(0.0, r["vds_expected"] - r["vds"])
        if r["vds"] > 0 or r["vds_expected"] > 0:
            if reg:
                rf, rrule = row_vat_rule(r["date"])
                pe = vat_period_end(r["date"], rf)
                due = vat_return_due(pe, rf, rrule)
                r["vds_due"] = due.isoformat()
                r["m66_due"] = add_working_days(due, vds_rules["certificate_working_days"]).isoformat()
            else:
                due = working_day(r["date"] + dt.timedelta(days=vds_rules["unregistered_deposit_days_after_payment"]))
                r["vds_due"] = due.isoformat()
                base = r["vds_dep"] or due
                r["m66_due"] = add_working_days(base, vds_rules["certificate_working_days"]).isoformat()
        else:
            r["vds_due"] = r["m66_due"] = None
    # ---- deductions short
    st_tds = [r for r in rows if r["tds_short"] > 0.5]
    st_vds = [r for r in rows if r["vds_short"] > 0.5]
    checks.insert(0, chk("TDS deducted in full", "PASS" if not st_tds else "FAIL",
                         "every payment" if not st_tds else f"{len(st_tds)} payment(s) short by "
                         f"{sum(r['tds_short'] for r in st_tds):,.0f} BDT, e.g. "
                         + "; ".join(f"{r['voucher']} {r['payee']} expected {r['tds_expected']:,.0f}, deducted {r['tds']:,.0f}"
                                     + ("" if r["psr"] else " (no PSR: +50%)") for r in st_tds[:3])
                         + " -- the company is liable for tax it should have deducted"))
    checks.insert(1, chk("VDS deducted in full", "PASS" if not st_vds else "FAIL",
                         "every payment" if not st_vds else f"{len(st_vds)} payment(s) short by "
                         f"{sum(r['vds_short'] for r in st_vds):,.0f} BDT, e.g. "
                         + "; ".join(f"{r['voucher']} {r['payee']} expected {r['vds_expected']:,.0f}, deducted {r['vds']:,.0f}"
                                     for r in st_vds[:3])))
    # ---- calendar: TDS deposits grouped by due date
    groups = {}
    for r in rows:
        if r["tds_due"] and r["tds"] > 0:
            groups.setdefault(r["tds_due"], []).append(r)
    for due, rs in sorted(groups.items()):
        d = dt.date.fromisoformat(due)
        amt = sum(r["tds"] for r in rs)
        late = [r for r in rs if (r["tds_dep"] and r["tds_dep"] > d) or (not r["tds_dep"] and as_of > d)]
        status, split = deposit_status(rs, "tds", "tds_dep", d, as_of, "deposited")
        cal.append({"date": due, "item": "TDS deposit (A-challan / e-payment)", "amount": amt, "status": status,
                    "count": len(rs), **split})
        for r in late:
            months = min(dep_rule["value"].get("late_interest_max_months", 24),
                         max(1, ((r["tds_dep"] or as_of) - d).days / 30.4375))
            checks.append(chk(f"{r['voucher']} TDS deposit late", "FAIL",
                              f"{r['tds']:,.0f} due {d:%d %b %Y}, " + (f"deposited {r['tds_dep']:%d %b %Y}" if r["tds_dep"] else
                                                                     "not deposited") +
                              f": indicative interest {r['tds'] * tds_int * months:,.0f} BDT at 2% a month (ITA s.143(3), max 24 months)", "BD-WHT-DEPOSIT"))
        if split["outstanding"] and not split["overdue"] and 0 <= (d - as_of).days <= 14:
            checks.append(chk(f"TDS deposit due {d:%d %b %Y}", "REVIEW", f"{split['outstanding']:,.0f} BDT still to deposit "
                                                                        f"(of {amt:,.0f} from {len(rs)} payment(s))"))
    # ---- VDS
    vg = {}
    for r in rows:
        if r["vds_due"] and r["vds"] > 0:
            vg.setdefault(r["vds_due"], []).append(r)
    for due, rs in sorted(vg.items()):
        d = dt.date.fromisoformat(due)
        amt = sum(r["vds"] for r in rs)
        label = "VDS in the VAT return (paid with the net VAT)" if reg else "VDS deposit (A-challan / e-payment)"
        late = [r for r in rs if (r["vds_dep"] and r["vds_dep"] > d) or (not r["vds_dep"] and as_of > d)]
        status, split = deposit_status(rs, "vds", "vds_dep", d, as_of, "paid")
        cal.append({"date": due, "item": label, "amount": amt, "status": status, "count": len(rs), **split})
        for r in late:
            months = max(1, ((r["vds_dep"] or as_of) - d).days / 30.4375)
            checks.append(chk(f"{r['voucher']} VDS late", "FAIL", f"{r['vds']:,.0f} due {d:%d %b %Y}: indicative interest "
                                                                  f"{r['vds'] * vat_int * months:,.0f} BDT at 1% a month",
                              "BD-VDS-RULES / BD-VAT-FILING"))
    m66 = [r for r in rows if r.get("m66_due") and r["vds"] > 0]
    for r in m66:
        due = dt.date.fromisoformat(r["m66_due"])
        if not r["m66"] and as_of > due:
            checks.append(chk(f"{r['voucher']} Mushak 6.6 not issued", "FAIL",
                              f"certificate to {r['payee']} was due {due:%d %b %Y}: the supplier needs it for its decreasing "
                              "adjustment (within 6 tax periods)", "BD-VDS-RULES"))
        elif r["m66"] and r["m66"] > due:
            checks.append(chk(f"{r['voucher']} Mushak 6.6 late", "REVIEW", f"issued {r['m66']:%d %b %Y}, due {due:%d %b %Y}"))
    # ---- withholding returns (quarterly) for quarters with deductions
    qs = sorted({(r["date"].year, (r["date"].month - 1) // 3) for r in rows if r["tds"] > 0})
    for y, q in qs:
        qe = month_end(dt.date(y, q * 3 + 3, 1))
        nxt = qe + dt.timedelta(days=1)
        due = working_day(dt.date(nxt.year, nxt.month, int(ret_rule["due_day_of_following_month"])))
        cal.append({"date": due.isoformat(), "item": f"Withholding tax return, quarter to {qe:%d %b %Y}", "amount": None,
                    "status": "due" if due >= as_of else "check filed", "count": None})
    cal.sort(key=lambda e: e["date"])
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "vat_registered": reg, "vat_return_frequency": freq,
           "rows": [{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in r.items()} for r in rows],
           "calendar": cal, "tax_entries": sorted(entries), "checks": checks, "stamp": module_stamp(MODULE, eng, as_of)}
    res["withholding_entity"] = "yes" if wentity else "no"
    pth = write_workbook(res, root, uplift)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    res["workbook"] = os.path.relpath(pth, root)
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "tds_vds.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "tds_vds_calendar", "type": "⚙ Script",
                                 "inputs": ["Input/Treasury/Withholding.xlsx"], "tax_entries": sorted(entries),
                                 "outputs": [res["workbook"], "_handoff/tds_vds.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def write_workbook(res, root, uplift):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    import tx_xl as X
    head, inp = PatternFill("solid", fgColor="1F3864"), X.INPUT_FILL
    fills = {"PASS": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C", "INFO": "EDEDED"}
    MONEY = "#,##0;(#,##0);-"

    def title(ws, t, note):
        ws["A1"], ws["A2"], ws["A3"] = f"{res['client']} -- {t}", note, f"As of {res['as_of']} | {res['stamp']}"
        ws["A1"].font, ws["A2"].font, ws["A3"].font = Font(bold=True, size=13), Font(italic=True, size=9), Font(size=8, color="7F7F7F")

    def hdr(ws, r, vals):
        for j, v in enumerate(vals, start=1):
            c = ws.cell(r, j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(wrap_text=True, horizontal="center")

    cl = wb.active
    cl.title = "Calendar"
    title(cl, "TDS / VDS deposit and filing calendar", "Due dates from the tax table; Friday / Saturday move to Sunday; "
                                                       "public holidays not modelled.")
    hdr(cl, 5, ["Due date", "What", "Amount (BDT)", "Payments", "Status", "Deposited / paid (BDT)", "Outstanding (BDT)"])
    for k, e in enumerate(res["calendar"], start=6):
        cl.cell(k, 1, dt.date.fromisoformat(e["date"])).number_format = "dd mmm yyyy"
        cl.cell(k, 2, e["item"])
        cl.cell(k, 3, e["amount"]).number_format = MONEY
        cl.cell(k, 4, e["count"])
        x = cl.cell(k, 5, e["status"])
        if e.get("overdue") or e.get("deposited_late"):
            x.fill = PatternFill("solid", fgColor="FFC7CE")
        if e["amount"] is not None:
            X.inp(cl.cell(k, 6), e.get("deposited", 0.0), MONEY)        # from the register's deposit dates
            cl.cell(k, 7, f"=C{k}-F{k}").number_format = MONEY          # outstanding = obligation - deposited
    for col, w in zip("ABCDEFG", (13, 48, 15, 9, 40, 15, 15)):
        cl.column_dimensions[col].width = w
    ws = wb.create_sheet("Deductions")
    title(ws, "Expected vs actual deductions", "Expected TDS = gross x rate (x 1.5 without PSR); shortfalls are formulas.")
    ws["J4"] = "No-PSR uplift"
    X.inp(ws["K4"], uplift, "0%")
    ws["M4"] = "Company is a VAT withholding entity"
    X.inp(ws["N4"], res.get("withholding_entity", "yes"))
    hdr(ws, 5, ["Date", "Voucher", "Payee", "TDS category", "Value excl. VAT", "PSR", "Table rate", "Rate applied", "Expected TDS",
                "TDS deducted", "TDS short", "TDS due", "VDS category", "VAT on invoice", "Expected VDS", "VDS deducted",
                "VDS short", "VDS due", "Mushak 6.6 due", "PKI / POS invoice", "VDS rate (table)"])
    expect = []
    for k, r in enumerate(res["rows"], start=6):
        base_rate = r["tds_rate"] / (1 + (0 if r["psr"] else uplift)) if r["tds_rate"] else 0
        for j, v in enumerate([r["date"], r["voucher"], r["payee"], r["tds_cat"]], start=1):
            ws.cell(k, j, v)
        X.inp(ws.cell(k, 5), r["gross"], MONEY)
        X.inp(ws.cell(k, 6), "yes" if r["psr"] else "no")
        X.inp(ws.cell(k, 7), base_rate, "0.00%")
        ws.cell(k, 8, f'=G{k}*IF(F{k}="no",1+$K$4,1)').number_format = "0.00%"
        ws.cell(k, 9, f"=ROUND(E{k}*H{k},2)").number_format = MONEY
        X.inp(ws.cell(k, 10), r["tds"], MONEY)
        ws.cell(k, 11, f"=MAX(0,I{k}-J{k})").number_format = MONEY
        ws.cell(k, 12, r["tds_due"])
        ws.cell(k, 13, r["vds_cat"])
        X.inp(ws.cell(k, 14), r["vat_inv"], MONEY)
        ws.cell(k, 15, f'=IF(AND(M{k}<>"none",M{k}<>"",T{k}<>"yes",OR($N$4="yes",M{k}="rent_premises")),'
                       f'ROUND(E{k}*U{k},2),0)').number_format = MONEY
        X.inp(ws.cell(k, 16), r["vds"], MONEY)
        ws.cell(k, 17, f"=MAX(0,O{k}-P{k})").number_format = MONEY
        ws.cell(k, 18, r["vds_due"])
        ws.cell(k, 19, r["m66_due"])
        X.inp(ws.cell(k, 20), "yes" if r.get("pki") else "no")
        X.inp(ws.cell(k, 21), r.get("vds_rate") or 0, "0.00%")
        expect += [("Deductions", f"I{k}", r["tds_expected"], f"{r['voucher']} expected TDS"),
                   ("Deductions", f"O{k}", r["vds_expected"], f"{r['voucher']} expected VDS")]
    n = 5 + len(res["rows"])
    ws.cell(n + 1, 1, "Total").font = Font(bold=True)
    for col in ("I", "J", "K", "O", "P", "Q"):
        ws.cell(n + 1, openpyxl.utils.column_index_from_string(col), f"=SUM({col}6:{col}{n})").number_format = MONEY
    for k, e in enumerate(res["calendar"], start=6):
        if e["amount"] is None:
            continue
        due_c, amt_c = ("L", "J") if e["item"].startswith("TDS") else ("R", "P")
        cl.cell(k, 3, f'=SUMIFS(Deductions!${amt_c}$6:${amt_c}${n},Deductions!${due_c}$6:${due_c}${n},TEXT(A{k},"yyyy-mm-dd"),'
                      f'Deductions!${amt_c}$6:${amt_c}${n},">0")').number_format = MONEY
        cl.cell(k, 4, f'=COUNTIFS(Deductions!${due_c}$6:${due_c}${n},TEXT(A{k},"yyyy-mm-dd"),Deductions!${amt_c}$6:${amt_c}${n},">0")')
        expect += [("Calendar", f"C{k}", e["amount"], f"{e['date']} {e['item'][:20]} amount"),
                   ("Calendar", f"D{k}", e["count"], f"{e['date']} {e['item'][:20]} payments"),
                   ("Calendar", f"G{k}", e["outstanding"], f"{e['date']} {e['item'][:20]} outstanding")]
    ck = wb.create_sheet("Checks")
    title(ck, "Checks", "Tax-table entries used: " + ", ".join(res["tax_entries"]) + " (secondary sources until confirmed "
                                                                                       "against the NBR text).")
    hdr(ck, 5, ["Check", "Result", "Detail", "Rule"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
        ck.cell(k, 4, c["rule"])
    ck.column_dimensions["A"].width, ck.column_dimensions["C"].width = 34, 110
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_TDS_VDS_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    ap.add_argument("--make-template", metavar="PATH")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[{MODULE}] wrote", make_template(a.make_template))
        return 0
    res, root = build(a.client, a.as_of)
    for e in res["calendar"]:
        print(f"[{MODULE}] {e['date']} {e['item']}: {e['amount'] or '':} {e['status']}")
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
