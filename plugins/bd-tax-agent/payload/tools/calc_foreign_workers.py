"""Foreign workers – BIDA/Invest Bangladesh fees, minimum salaries and tax checks.

Sources:
- BIDA "Guideline for granting permission to foreign commercial offices, recommending visas for
  foreign workers, and issuing work permits to foreign workers, 2023" (circular 03.219.344.00.00.
  1142.2019-849, 29 May 2023), read from the scanned PDF on 12 Nov 2026 [V-office]:
  Annexure-12 (fees, cl.13.6) and Annexure-13 (minimum basic salary, cl.14.1).
  Annexure-12 note: the Authority/Inter-Ministerial Committee may revise fees at any time; VAT as set by
  the Government is payable on top.
- Income Tax Act 2023: s.2(45) residence (183 days, or 90 days + 365 days in the 4 preceding years);
  s.86 salary withholding; s.193 assessment of persons leaving Bangladesh; s.243 tax clearance
  certificate [V]. Finance Act 2026 Sch.2 Part 1: non-resident other than a non-resident Bangladeshi
  pays a flat 30% [V].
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

import datetime as _dt

from calc_common import round2

VAT_RATE = 0.15  # standard VAT on the service fee [verify current rate on the OSS invoice]

# Annexure-12 fees in BDT
FEES = {
    "office_new": 25_000,          # commercial office permission, up to 3 years
    "office_extension": 10_000,    # extension, up to 2 years
    "office_amendment": 3_000,
    "office_cancellation": 0,
    "visa_recommendation_new": 0,
    "visa_recommendation_amendment": 3_000,
    "work_permit_new": 10_000,        # per year
    "work_permit_extension": 10_000,  # per year
    "work_permit_amendment": 3_000,
    "work_permit_cancellation": 0,
}

# Annexure-13 minimum basic salary, USD per month: level -> (Group A, Group B, Group C)
SALARY_LEVELS = {
    1: ("Technician / medical technologist / pathologist", (1200, 1400, 1500)),
    2: ("Senior technician / supervisor / junior QC / chef", (1400, 1500, 1600)),
    3: ("Teacher / lecturer / junior doctor / junior engineer / junior chemist / IT programmer / QC",
        (1500, 1600, 1700)),
    4: ("Assistant professor / senior doctor / engineer / deputy manager", (1600, 1700, 1800)),
    5: ("Associate professor / consultant / senior manager / technical adviser / senior engineer / "
        "senior chemist / coach", (1700, 1800, 1900)),
    6: ("Professor / consultant physician / general manager / head of operations", (2000, 2200, 2300)),
    7: ("Vice-chancellor / director / adviser / COO / CFO / CTO / executive director / pilot / "
        "aeronautical maintenance engineer", (2300, 2400, 2500)),
    8: ("CEO / country manager / managing director / chairman / president / foreign investor",
        (2500, 2800, 3000)),
}

# Annexure-13 nationality groups (named countries; "similar" countries are a judgement call)
GROUP_B = {"malaysia", "china", "thailand", "hong kong", "south korea", "south africa"}
GROUP_C = {"united states", "usa", "united kingdom", "uk", "japan", "australia", "singapore",
           "united arab emirates", "uae", "saudi arabia", "new zealand", "canada",
           # EU members
           "austria", "belgium", "bulgaria", "croatia", "cyprus", "czechia", "denmark", "estonia",
           "finland", "france", "germany", "greece", "hungary", "ireland", "italy", "latvia",
           "lithuania", "luxembourg", "malta", "netherlands", "poland", "portugal", "romania",
           "slovakia", "slovenia", "spain", "sweden"}
# Canada is not named; it is grouped as an "other developed country" [verify with Invest Bangladesh].


def nationality_group(country):
    """Return 'A', 'B' or 'C' (Annexure-13). Group A: South Asia, Myanmar, Indonesia, Africa except
    South Africa and other developing countries (the default here)."""
    c = country.strip().lower()
    if c in GROUP_C:
        return "C"
    if c in GROUP_B:
        return "B"
    return "A"


def minimum_salary(level, country):
    """Minimum basic salary in USD a month for a work permit (Annexure-13)."""
    title, row = SALARY_LEVELS[level]
    g = nationality_group(country)
    return {"level": level, "post": title, "group": g, "usd_per_month": row["ABC".index(g)]}


def salary_meets_minimum(level, country, basic_usd_per_month):
    m = minimum_salary(level, country)
    return {**m, "proposed": basic_usd_per_month,
            "ok": basic_usd_per_month >= m["usd_per_month"],
            "shortfall": max(0, m["usd_per_month"] - basic_usd_per_month)}


def work_permit_fees(years=1, amendments=0, new=True, vat=True):
    """BDT fees for one worker: work permit fee is per year (new or extension), plus amendments.
    Visa recommendation is free. VAT added on top if vat=True."""
    base = FEES["work_permit_new" if new else "work_permit_extension"] * years
    base += FEES["work_permit_amendment"] * amendments
    v = round2(base * VAT_RATE) if vat else 0
    return {"fee": base, "vat": v, "total": round2(base + v)}


def office_fees(event, years=None):
    """Commercial office permission fees: event in new/extension/amendment/cancellation.
    New covers up to 3 years, extension up to 2 years (fee is per permission, not per year)."""
    limits = {"new": 3, "extension": 2}
    if years and event in limits and years > limits[event]:
        raise ValueError("%s covers at most %d years" % (event, limits[event]))
    return FEES["office_" + event]


def is_resident(days_in_year, days_in_prior_4_years=0):
    """ITA 2023 s.2(45)(a): 183+ days in the income year, or 90+ days with 365+ days in the
    preceding 4 years."""
    return days_in_year >= 183 or (days_in_year >= 90 and days_in_prior_4_years >= 365)


def expatriate_tax_status(days_in_year, days_in_prior_4_years=0):
    """Rate basis for a foreign national (not a non-resident Bangladeshi)."""
    if is_resident(days_in_year, days_in_prior_4_years):
        return {"resident": True, "basis": "slab rates on worldwide income (calc_pit.income_tax)"}
    return {"resident": False, "basis": "flat 30% on Bangladesh-source income, no slabs/threshold",
            "rate": 0.30}


def permit_timeline(arrival_date, permit_start=None, permit_years=1):
    """Key dates: apply for the work permit within 15 days of arrival; apply for extension at least
    2 months before expiry (2023 Guideline)."""
    a = arrival_date if isinstance(arrival_date, _dt.date) else _dt.date.fromisoformat(str(arrival_date))
    start = permit_start or a
    if not isinstance(start, _dt.date):
        start = _dt.date.fromisoformat(str(start))
    try:
        expiry = start.replace(year=start.year + permit_years) - _dt.timedelta(days=1)
    except ValueError:  # 29 Feb
        expiry = start.replace(year=start.year + permit_years, day=28)
    m, y = expiry.month - 2, expiry.year
    if m <= 0:
        m, y = m + 12, y - 1
    import calendar
    ext = _dt.date(y, m, min(expiry.day, calendar.monthrange(y, m)[1]))
    return {"apply_permit_by": a + _dt.timedelta(days=15), "permit_expiry": expiry,
            "apply_extension_by": ext}
