"""Intellectual property terms and anti-money-laundering penalty limits.

Sources (bdlaws, read 12 Nov 2026) [V]:
- Trademarks Act 2009 (act-1010): s.18 opposition within 2 months of advertisement; s.20 registration
  effective from the application date, certificate within 150 working days if unopposed; s.22 term
  7 years, renewals 10 years each, restoration within 1 year; s.29 validity conclusive after 7 years;
  s.42 removal for 5 years' non-use; ss.44-45 registered users.
- Bangladesh Patent Act 2023 (act-1472): s.6(2) pharmaceutical and agrochemical products excluded while
  the TRIPS LDC waiver lasts; s.28 term 20 years from filing/priority date, annual fees; s.31 assignments
  and licences must be recorded (not effective against third parties until recorded).
- Bangladesh Industrial Design Act 2023 (act-1439): s.15 term 10 years from filing/priority, renewable
  every 5 years up to 3 times.
- Copyright Act 2023 (act-1452): s.22(1) author's life + 60 years.
- Money Laundering Prevention Act 2012 (act-1088): s.4(2) 4-12 years + fine of twice the property value
  or BDT 10 lakh, whichever is higher; s.25(2) reporting organisation fine BDT 50,000 - 25 lakh;
  s.25(1)(b) records kept at least 5 years after an account closes.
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

LAKH = 100_000


def _date(d):
    return d if isinstance(d, _dt.date) else _dt.date.fromisoformat(str(d))


def _add_years(d, n):
    d = _date(d)
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def _add_months(d, m):
    d = _date(d)
    y, mo = divmod(d.month - 1 + m, 12)
    y, mo = d.year + y, mo + 1
    return _dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def trademark_dates(application_date, renewals=0):
    """Registration runs from the application date (s.20(1)): first term 7 years, then 10 years per
    renewal (s.22). Restoration possible within 1 year after expiry (s.22(4))."""
    a = _date(application_date)
    expiry = _add_years(a, 7 + 10 * renewals)
    return {"registration_effective": a, "expiry": expiry,
            "restoration_deadline": _add_years(expiry, 1),
            "validity_conclusive_from": _add_years(a, 7),
            "non_use_removal_risk_after_years": 5}


def trademark_opposition_deadline(advertisement_date):
    """s.18(1): opposition within 2 months of the advertisement."""
    return _add_months(advertisement_date, 2)


def patent_expiry(filing_or_priority_date):
    """s.28(1): 20 years from the filing date or, where claimed, the priority date; annual fees due."""
    return _add_years(filing_or_priority_date, 20)


def pharma_product_patentable(on_date, ldc_graduation=_dt.date(2029, 11, 24)):
    """Patent Act 2023 s.6(2): pharmaceutical and agrochemical products are excluded while the TRIPS
    Council LDC waiver applies to Bangladesh. The waiver runs to 1 Jan 2033 for LDCs, but ends for
    Bangladesh on graduation. UNGA deferred graduation to 24 Nov 2029 (decision 29 Oct 2026 [S-press]).
    The Government may change the period by gazette. Returns False while excluded."""
    waiver_end = min(_dt.date(2033, 1, 1), ldc_graduation)
    return _date(on_date) >= waiver_end


def design_dates(filing_or_priority_date, renewals=0):
    """s.15: 10 years, then up to 3 renewals of 5 years (maximum 25 years)."""
    if renewals > 3:
        raise ValueError("at most 3 renewals")
    return {"expiry": _add_years(filing_or_priority_date, 10 + 5 * renewals),
            "maximum_expiry": _add_years(filing_or_priority_date, 25)}


def copyright_expiry_year(author_death_year):
    """s.22(1): life + 60 years. Runs to the end of the 60th year after death [verify counting rule]."""
    return author_death_year + 60


def ml_offence_fine(property_value):
    """MLPA s.4(2): 4-12 years' imprisonment plus a fine of twice the property value or BDT 10 lakh,
    whichever is higher."""
    return {"min_years": 4, "max_years": 12, "fine": max(2 * property_value, 10 * LAKH)}


def reporting_org_fine_range():
    """MLPA s.25(2): BFIU/regulator may fine a non-compliant reporting organisation BDT 50,000 to 25 lakh
    and suspend or cancel the licence of the organisation or a branch/agent."""
    return {"min": 50_000, "max": 25 * LAKH}
