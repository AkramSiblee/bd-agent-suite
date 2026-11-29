"""Closing a business – statutory dates and worker separation costs (outside EPZs).

Sources (read 12 Nov 2026):
- Companies Act 1994 ss.289 (Gazette + newspaper notice within 10 days of the winding-up resolution),
  290 (declaration of solvency: debts paid within 3 years; auditor's report; file with RJSC),
  296 (final meeting on 1 month's notice; liquidator's account and return to RJSC within 1 week;
  dissolution on registration of the return – RJSC page says 3 months after, see conflicts #45) [V].
- Income Tax Act 2023 s.191(3) (notice of discontinuance + return within 15 days), s.258 (liquidator's
  notice to the DCT within 30 days; DCT names the tax reserve within 3 months), s.262 (TIN
  cancellation), s.257 (directors of private companies liable for unrecoverable tax) [V].
- VAT & SD Act 2012 s.9 (cancellation; final return; return the certificate) [V].
- Invest Bangladesh 2023 Guideline (foreign offices: creditor notice in 2 newspapers, claims within
  2 months; unclaimed money to the exchequer after 3 years) [V-office]; KPMG exit guide (public notice
  of office closure at least 3 months before the cut-off date) [S: KPMG].
- Bangladesh Labour Act 2006 ss.2(10), 20, 26, 28 (consolidated to the 2026 amendment) [V].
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
import datetime as _dt

from calc_common import round2


def _date(d):
    return d if isinstance(d, _dt.date) else _dt.date.fromisoformat(str(d))


def _add_months(d, m):
    d = _date(d)
    y, mo = divmod(d.month - 1 + m, 12)
    y, mo = d.year + y, mo + 1
    return _dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def _days(d, n):
    return _date(d) + _dt.timedelta(days=n)


def voluntary_winding_up_dates(resolution_date, liquidator_appointed=None, final_meeting=None):
    """Members' voluntary winding up – key statutory dates."""
    r = _date(resolution_date)
    liq = _date(liquidator_appointed) if liquidator_appointed else r
    out = {
        "winding_up_commences": r,                                    # s.287
        "gazette_and_newspaper_notice_by": _days(r, 10),              # s.289(1)
        "special_resolution_to_rjsc_by": _days(r, 15),                # s.88 (Form VIII)
        "liquidator_notice_to_tax_by": _days(liq, 30),                # ITA s.258(1)
        "tax_reserve_notified_by_dct_by": _add_months(liq, 3) + _dt.timedelta(days=30),  # s.258(2): 3 months from receipt
        "annual_meeting_if_over_1_year": _add_months(r, 12),          # s.295 (liquidator's annual meeting)
    }
    if final_meeting:
        fm = _date(final_meeting)
        out.update({
            "final_meeting_notice_by": _add_months(fm, -1),           # s.296(2): at least 1 month before
            "final_account_and_return_to_rjsc_by": _days(fm, 7),      # s.296(3)
            "dissolution_per_act": "on registration of the return (s.296(4)); RJSC page: 3 months after [verify #45]",
        })
    return out


def discontinuance_tax_dates(cessation_date):
    """ITA s.191(3): notice of discontinuance to the DCT with a return for the part-year, within 15 days.
    Penalty for no notice: up to the previous assessment year's tax (s.191(4))."""
    c = _date(cessation_date)
    return {"notice_and_return_by": _days(c, 15)}


def foreign_office_closure_dates(cut_off_date, creditor_notice_date=None):
    """Branch/liaison/representative/project office: public notice of closure at least 3 months before
    the cut-off [S: KPMG]; creditor notice in 2 newspapers (one English) inviting claims within 2 months
    [V-office]; unclaimed amounts deposited with a designated bank; claims time-barred 3 years after
    closure and credited to the exchequer [V-office]."""
    c = _date(cut_off_date)
    out = {"public_closure_notice_by": _add_months(c, -3)}
    if creditor_notice_date:
        n = _date(creditor_notice_date)
        out["creditor_claims_close"] = _add_months(n, 2)
    out["unclaimed_to_exchequer_after"] = _add_months(c, 36)
    return out


def labour_act_separation(kind, monthly_wage, years, months_extra=0, monthly_paid=True, permanent=True):
    """Bangladesh Labour Act 2006 (non-EPZ). monthly_wage = last wage (basic + DA + ad hoc).
    Gratuity (s.2(10)): at least 30 days' last wage per completed year (or part above 6 months);
    45 days per year where service exceeds 10 years. Day's wage = monthly / 30 [verify convention].
    kind: 'retrenchment' (s.20: 1 month notice/pay; 30 days' wages per year OR gratuity, the higher),
          'termination' (s.26: permanent 120 days notice if monthly-paid, else 60; temporary 30/14;
          permanent workers get 30 days per year OR gratuity, the higher)."""
    day = monthly_wage / 30.0
    yrs = int(years) + (1 if months_extra > 6 else 0)
    gratuity = (45 if yrs > 10 else 30) * day * yrs
    comp_30 = 30 * day * int(years)
    if kind == "retrenchment":
        notice = monthly_wage if int(years) >= 1 else 0.0
        comp = max(comp_30, gratuity) if int(years) >= 1 else 0.0
        rule = "s.20: 1 month notice/pay (copy to Chief Inspector and CBA); max(30 days/yr, gratuity)"
    elif kind == "termination":
        if permanent:
            notice = (120 if monthly_paid else 60) * day
            comp = max(comp_30, gratuity)
        else:
            notice = (30 if monthly_paid else 14) * day
            comp = 0.0
        rule = "s.26: notice 120/60 days (permanent) or 30/14 (temporary), or pay in lieu; permanent: max(30 days/yr, gratuity)"
    else:
        raise ValueError("kind must be 'retrenchment' or 'termination'")
    return {"notice_pay": round2(notice), "compensation": round2(comp), "gratuity_reference": round2(gratuity),
            "total": round2(notice + comp), "rule": rule}
