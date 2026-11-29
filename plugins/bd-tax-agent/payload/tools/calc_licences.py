"""Business forms and operating licences – checks and dates.

Sources (bdlaws, read 12 Nov 2026) [V]:
- Bangladesh Labour Act 2006 (act-952, consolidated to the Labour (Amendment) Act 2026): s.232
  (WPPF applicability), s.234 (5% of net profit, 80:10:10, within 9 months of year-end), s.326
  (factory licence renewed every 5 years; contractors 1 year).
- Drugs and Cosmetics Act 2023 (act-1447): s.15 (licence 2 years; renew within 90 days before expiry),
  s.23 (product registration 5 years; renew within 90 days before expiry).
- Partnership Act 1932 (act-157); Companies Act 1994 s.4 (more than 20 partners -> must be a company;
  banking: more than 10).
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

CRORE = 10_000_000


def _date(d):
    return d if isinstance(d, _dt.date) else _dt.date.fromisoformat(str(d))


def _add_months(d, m):
    d = _date(d)
    y, mo = divmod(d.month - 1 + m, 12)
    y, mo = d.year + y, mo + 1
    return _dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def wppf(net_profit, paid_up_capital, fixed_assets, year_end, hundred_pct_export=False):
    """Workers' Profit Participation Fund (Labour Act ss.232-234): applies if, at the year-end,
    paid-up capital >= BDT 1 crore OR fixed assets >= BDT 2 crore. Contribution 5% of the year's net
    profit, split 80% participation fund : 10% welfare fund : 10% Bangladesh Labour Welfare Foundation,
    paid within 9 months of the year-end. 100% export-oriented / foreign-exchange-earning sectors follow
    sector-wise central funds under rules (s.232(3)) – not computed here [verify]."""
    applies = paid_up_capital >= 1 * CRORE or fixed_assets >= 2 * CRORE
    if hundred_pct_export:
        return {"applies": applies, "note": "sector central fund under s.232(3) rules [verify]"}
    if not applies or net_profit <= 0:
        return {"applies": applies, "total": 0.0}
    total = 0.05 * net_profit
    return {"applies": True, "total": round2(total), "participation_fund": round2(total * 0.8),
            "welfare_fund": round2(total * 0.1), "foundation_fund": round2(total * 0.1),
            "due_by": _add_months(year_end, 9)}


def factory_licence_renewal(issue_date, contractor=False):
    """Labour Act s.326(1)(b): renew every 5 years (contractor agencies every year)."""
    return _add_months(issue_date, 12 if contractor else 60)


def drug_licence_dates(issue_date, kind="manufacturing_licence"):
    """Drugs and Cosmetics Act 2023: manufacturing/sale licence valid 2 years (s.15); drug registration
    and marketing authorisation 5 years (s.23). Renewal application no earlier than 90 days before expiry
    (both sections say 'within 90 days before expiry')."""
    months = {"manufacturing_licence": 24, "drug_registration": 60}[kind]
    expiry = _add_months(issue_date, months)
    return {"expiry": expiry, "renewal_window_opens": expiry - _dt.timedelta(days=90)}


def entity_form_check(form, members):
    """form: 'proprietorship', 'partnership', 'partnership_banking'. Companies Act 1994 s.4: an
    association of more than 20 persons for business (10 for banking) must register as a company."""
    if form == "proprietorship":
        return {"ok": members == 1, "note": "one owner; unlimited liability; no RJSC registration"}
    limit = 10 if form == "partnership_banking" else 20
    ok = 2 <= members <= limit
    return {"ok": ok, "note": "partnership needs 2-%d partners; above that incorporate (Companies Act s.4)" % limit}
