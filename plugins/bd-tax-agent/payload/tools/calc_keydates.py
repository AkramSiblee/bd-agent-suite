"""Key tax, VAT, payroll and RJSC dates with the next-working-day shift. See domains/key_dates_calendar.md.

Working days: Friday and Saturday are the weekly holidays of government offices (weekday 4 and 5);
public holidays come from reference/public_holidays_bd.csv (2026-2027, [S-press]: the Ministry of Public
Administration lists as reported in the press; moon-dependent dates can move). Executive-order holidays
are counted by default because NBR and RJSC offices close on them [verify].

Shift rules used:
- income-tax return due date on a public holiday -> next working day, ITA s.170(3) [V];
- advance-tax instalments, quarterly withholding returns, VAT returns -> next working day [V per domain files];
- TDS deposit, RJSC filings -> next working day by the General Clauses Act 1897 s.10 principle [verify];
- the company early-filing cut-off ("at least 2 months before the due date") is NOT shifted (it is a latest
  date to qualify, computed from the unshifted due date) [verify].
Dates for years outside the holiday file are computed with weekends only and flagged.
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import calendar
import csv
import datetime as _dt
import os

from calc_common import REF, assessment_year_for, ay_start, norm_ay

WEEKEND = (4, 5)  # Friday, Saturday


def _date(d):
    return d if isinstance(d, _dt.date) else _dt.date.fromisoformat(str(d)[:10])


def _add_months(d, m):
    y, mo = divmod(d.month - 1 + m, 12)
    y, mo = d.year + y, mo + 1
    return _dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def _month_end(y, m):
    return _dt.date(y, m, calendar.monthrange(y, m)[1])


def load_holidays(include_executive=True, scope="national"):
    """Return (set of dates, set of covered years)."""
    out, years = set(), set()
    with open(os.path.join(REF, "public_holidays_bd.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = _dt.date.fromisoformat(r["date"])
            years.add(d.year)
            if r["scope"] not in ("national", scope):
                continue
            if r["type"] == "executive_order" and not include_executive:
                continue
            out.add(d)
    return out, years


def is_working_day(d, weekend=WEEKEND, include_executive=True):
    d = _date(d)
    hols, _ = load_holidays(include_executive)
    return d.weekday() not in weekend and d not in hols


def next_working_day(d, weekend=WEEKEND, include_executive=True):
    """d itself if it is a working day, else the next working day."""
    d = _date(d)
    hols, _ = load_holidays(include_executive)
    while d.weekday() in weekend or d in hols:
        d += _dt.timedelta(days=1)
    return d


def add_working_days(start, n, weekend=WEEKEND, include_executive=True):
    """The n-th working day after `start` (start itself not counted)."""
    d = _date(start)
    hols, _ = load_holidays(include_executive)
    count = 0
    while count < n:
        d += _dt.timedelta(days=1)
        if d.weekday() not in weekend and d not in hols:
            count += 1
    return d


def _item(name, statutory, rule, tag, shift=True, weekend=WEEKEND, include_executive=True):
    statutory = _date(statutory)
    due = next_working_day(statutory, weekend, include_executive) if shift else statutory
    _, years = load_holidays()
    note = "" if statutory.year in years else "holiday list not loaded for %d: weekends only [verify]" % statutory.year
    return {"item": name, "statutory_date": statutory, "due": due, "shifted": due != statutory,
            "rule": rule, "tag": tag, "note": note}


# ---------- income tax ----------

def company_return_due(income_year_end, **kw):
    """ITA s.170(2) as substituted by FA 2026: 15th day of the 9th month after the income year ends [V];
    the '15 September if earlier' limb is not modelled [verify]. Holiday -> next working day, s.170(3) [V].
    Also returns the early-filing cut-off (2 months before the unshifted due date) for the 5% rebate."""
    iye = _date(income_year_end)
    m = iye.month + 9
    statutory = _dt.date(iye.year + (m - 1) // 12, (m - 1) % 12 + 1, 15)
    main = _item("Company income-tax return (s.170(2))", statutory, "15th day of 9th month after income-year end; s.170(3) shift", "[V]", **kw)
    main["early_rebate_cutoff"] = _add_months(statutory, -2)
    return main


def individual_return_windows(ay):
    """ITA s.170(1) as substituted by FA 2026 [V]: windows from 1 July of the tax year: 1 Jul-30 Sep rebate
    (5%, max 25,000); 1 Oct-31 Dec no adjustment; 1 Jan-31 Mar +2% (min 3,000); 1 Apr-30 Jun +5% (min 5,000).
    Window end dates are shifted to the next working day by s.170(3) [verify that s.170(3) applies to window ends]."""
    y = ay_start(norm_ay(ay))
    ends = [("Individual return - end of rebate window", _dt.date(y, 9, 30)),
            ("Individual return - end of no-penalty window", _dt.date(y, 12, 31)),
            ("Individual return - end of +2% window", _dt.date(y + 1, 3, 31)),
            ("Individual return - end of +5% window (end of tax year)", _dt.date(y + 1, 6, 30))]
    return [_item(n, d, "s.170(1) windows (FA 2026)", "[V] windows; [verify] shift") for n, d in ends]


def advance_tax_dates(income_year, **kw):
    """ITA s.155 [V]: 15 Sep, 15 Dec, 15 Mar, 15 Jun of the income year; next working day if a holiday."""
    y = ay_start(income_year)
    return [_item("Advance tax instalment %d (s.155)" % (i + 1), d, "s.155: 4 equal instalments", "[V]", **kw)
            for i, d in enumerate([_dt.date(y, 9, 15), _dt.date(y, 12, 15), _dt.date(y + 1, 3, 15), _dt.date(y + 1, 6, 15)])]


def withholding_return_dates(income_year, **kw):
    """ITA s.177(3) as substituted by Act 89 of 2026 [V]: quarterly by 25 Oct, 25 Jan, 25 Apr, 25 Jul."""
    y = ay_start(income_year)
    qs = [("Jul-Sep", _dt.date(y, 10, 25)), ("Oct-Dec", _dt.date(y + 1, 1, 25)),
          ("Jan-Mar", _dt.date(y + 1, 4, 25)), ("Apr-Jun", _dt.date(y + 1, 7, 25))]
    return [_item("Withholding tax return %s (s.177)" % q, d, "s.177(3): quarterly, 25th after the quarter", "[V]", **kw) for q, d in qs]


def tds_deposit_due(deduction_date, **kw):
    """Withholding Tax Rules 2026 rule 9 [V text; June limbs partly garbled - verify]: tax deducted in July-May
    -> within 2 weeks after the end of the month; 1-20 June -> within 7 days; 21 June onwards -> next day
    (last working day of June -> same day). Holiday shift by General Clauses Act s.10 principle [verify]."""
    d = _date(deduction_date)
    if d.month != 6:
        statutory = _month_end(d.year, d.month) + _dt.timedelta(days=14)
        rule = "rule 9: within 2 weeks after the month of deduction"
    elif d.day <= 20:
        statutory = d + _dt.timedelta(days=7)
        rule = "rule 9: 1-20 June deductions within 7 days"
    else:
        last_wd = _month_end(d.year, 6)
        while not is_working_day(last_wd):
            last_wd -= _dt.timedelta(days=1)
        statutory = d if d >= last_wd else d + _dt.timedelta(days=1)
        rule = "rule 9: from 21 June next day; last working day of June same day [verify]"
        return _item("TDS deposit (rule 9)", statutory, rule, "[verify]", shift=False)
    return _item("TDS deposit (rule 9)", statutory, rule, "[V] rule; [verify] shift", **kw)


# ---------- VAT ----------

def vat_return_due(period_end, monthly=False, government_bank_insurer=False, **kw):
    """VAT & SD Act s.64 as substituted by FA 2026 [V]: quarterly return within 15 days after the end of every
    three tax periods (20 days for government/semi-government/autonomous bodies, banks, insurers and nil filers);
    monthly filers: any day of the next month. Holiday -> next working day [V]."""
    pe = _date(period_end)
    if monthly:
        nxt = _add_months(_dt.date(pe.year, pe.month, 1), 1)
        return _item("VAT return (monthly option, s.64)", _month_end(nxt.year, nxt.month), "s.64: during the next month", "[V]", **kw)
    days = 20 if government_bank_insurer else 15
    return _item("VAT return (quarterly, s.64)", pe + _dt.timedelta(days=days), "s.64: within %d days after the quarter" % days, "[V]", **kw)


# ---------- payroll (Labour Act 2006) ----------

def wage_payment_due(wage_period_end, weekend=WEEKEND):
    """Labour Act s.123(1) [V]: wages within 7 working days after the wage period (which may not exceed one
    month, s.122) ends. The establishment's own weekly holiday (s.103) decides the weekend: pass `weekend`."""
    d = add_working_days(wage_period_end, 7, weekend)
    return {"item": "Wages (Labour Act s.123(1))", "statutory_date": d, "due": d, "shifted": False,
            "rule": "7th working day after the wage period", "tag": "[V]", "note": ""}


def final_settlement_due(separation_date, weekend=WEEKEND):
    """Labour Act s.123(2) [V]: all dues on retirement, retrenchment, discharge, removal, resignation or other
    termination within 30 working days of the termination date."""
    d = add_working_days(separation_date, 30, weekend)
    return {"item": "Final settlement (Labour Act s.123(2))", "statutory_date": d, "due": d, "shifted": False,
            "rule": "30th working day after separation", "tag": "[V]", "note": ""}


def wppf_due(year_end, **kw):
    """Labour Act s.234 [V]: WPPF contribution within 9 months of the year-end (see calc_licences.wppf)."""
    return _item("WPPF contribution (Labour Act s.234)", _add_months(_date(year_end), 9), "9 months after year-end",
                 "[V] period; [verify] shift", **kw)


# ---------- RJSC ----------

def rjsc_annual_return_due(agm_date, **kw):
    """Companies Act 1994 s.36(3) [V]: Schedule X annual return within 21 days of the AGM."""
    return _item("Schedule X annual return (Companies Act s.36)", _date(agm_date) + _dt.timedelta(days=21),
                 "21 days after AGM", "[V] period; [verify] shift", **kw)


# ---------- combined calendar ----------

def company_calendar(income_year_end, agm_date=None, include_vat=True):
    """All recurring dates for a company whose income year ends on `income_year_end` (normally 30 June):
    the return for that year, and the next income year's advance tax, withholding returns, VAT returns,
    monthly TDS deposits and WPPF. Sorted by due date."""
    iye = _date(income_year_end)
    nxt_iy = "%d-%02d" % (iye.year, (iye.year + 1) % 100)  # the income year starting the day after iye
    items = [company_return_due(iye), wppf_due(iye)]
    items += advance_tax_dates(nxt_iy) + withholding_return_dates(nxt_iy)
    start = iye + _dt.timedelta(days=1)
    for k in range(12):
        m = _add_months(start, k)
        if m.month != 6:
            items.append(tds_deposit_due(_month_end(m.year, m.month)))
    if include_vat:
        for k in (2, 5, 8, 11):
            m = _add_months(start, k)
            items.append(vat_return_due(_month_end(m.year, m.month)))
    if agm_date:
        items.append(rjsc_annual_return_due(agm_date))
    ended_iy = "%d-%02d" % (iye.year - 1, iye.year % 100)
    for k, it in enumerate(items):
        iy = ended_iy if k < 2 else nxt_iy   # the return and WPPF relate to the year that has ended
        it["income_year"], it["assessment_year"] = iy, assessment_year_for(iy)
    return sorted(items, key=lambda x: x["due"])
