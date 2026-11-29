"""Export processing zones (BEPZA) – tax holiday scale, domestic (DTA) sale cap, and worker separation
benefits under the Bangladesh EPZ Labour Act 2019 (Act 2 of 2019).

Sources (read 11-12 Nov 2026):
- BEPZA Investment Promotional Brochure (Dec 2025) [V-office]: 5-year holiday (Chattogram, Dhaka,
  Cumilla, Adamjee, Karnaphuli EPZ), 7-year (Uttara, Ishwardi, Mongla EPZ), 10-year (BEPZA Economic
  Zone); DTA sales 10% (EPZs) / 20% (BEPZA EZ), garments excluded. The 5/7-year scale matches SRO
  219-Law/Income Tax/2012 (under the repealed Income Tax Ordinance 1984). Its legal basis under the
  Income Tax Act 2023 has not been confirmed [verify] – see domains/epz_bepza_hitech.md.
- EPZ Labour Act 2019 (bdlaws act-1285) ss.13, 15, 19, 20, 22, 23, 24 [V].

Day's wage = monthly wage / 30 (working convention; the Act defines 'wage' for these purposes as the
average basic + dearness allowance + ad hoc/interim wage of the last 12 months, s.13(3)) [verify].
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

from calc_common import round2

HOLIDAY = {
    # zone group: exemption % by year of commercial operation
    "epz_5yr": [100, 100, 50, 50, 25],               # Chattogram, Dhaka, Cumilla, Adamjee, Karnaphuli
    "epz_7yr": [100, 100, 100, 50, 50, 50, 25],      # Uttara, Ishwardi, Mongla
    "bepza_ez": [100, 100, 100, 80, 70, 60, 50, 40, 30, 20],  # BEPZA Economic Zone (Mirsharai)
}
ZONE_GROUP = {
    "chattogram": "epz_5yr", "dhaka": "epz_5yr", "cumilla": "epz_5yr", "adamjee": "epz_5yr",
    "karnaphuli": "epz_5yr", "uttara": "epz_7yr", "ishwardi": "epz_7yr", "mongla": "epz_7yr",
    "bepza_ez": "bepza_ez", "mirsharai": "bepza_ez",
}


def tax_exemption_pct(zone, year_no):
    """Income-tax exemption % for the year_no-th year (1 = first year of commercial production)."""
    grp = ZONE_GROUP.get(zone.lower(), zone.lower())
    if grp not in HOLIDAY:
        raise ValueError("unknown zone %r – use one of %s" % (zone, sorted(ZONE_GROUP)))
    scale = HOLIDAY[grp]
    return scale[year_no - 1] if 1 <= year_no <= len(scale) else 0


def dta_sale_cap(previous_year_exports, zone_type="epz", garments=False):
    """Maximum sales into the domestic tariff area (DTA) – 10% of the previous year's exports for EPZs,
    20% for BEPZA EZ; garments are excluded. Duties and VAT apply as on imports [V-office]."""
    if garments:
        return 0.0
    return round2(previous_year_exports * (0.20 if zone_type == "bepza_ez" else 0.10))


def _day(monthly):
    return monthly / 30.0


def separation_benefit(kind, monthly_wage, years, permanent=True, monthly_basic=None, pay_in_lieu=True):
    """Statutory separation amounts under the EPZ Labour Act 2019.
    kind: 'retrenchment' (s.19), 'termination' (s.22, by employer without cause), 'discharge' (s.20),
          'resignation' (s.23), 'retirement' (s.24).
    monthly_wage: average basic + DA + ad hoc of the last 12 months (s.13(3)); monthly_basic for the
    'basic wage' items (discharge, retirement) – defaults to monthly_wage.
    years: completed years of continuous service (240 days worked in 12 months = 1 year, s.13(1)).
    Returns notice-pay (if paid in lieu) and compensation; provident fund is extra (s.25)."""
    basic = monthly_basic if monthly_basic is not None else monthly_wage
    yrs = int(years)
    notice_pay = comp = 0.0
    rule = ""
    if kind == "retrenchment":
        if yrs >= 1:
            notice_pay = monthly_wage if pay_in_lieu else 0.0   # 1 month's notice or wages in lieu
            comp = 30 * _day(monthly_wage) * yrs
        rule = "s.19: 1 month notice/pay + 30 days' wages per year (service >= 1 year); notify BEPZA"
    elif kind == "termination":
        days = 120 if permanent else 60
        notice_pay = days * _day(monthly_wage) if pay_in_lieu else 0.0
        comp = 30 * _day(monthly_wage) * yrs if permanent else 0.0
        rule = "s.22: 120/60 days notice or pay; permanent worker +30 days' wages per year; 10+ workers at once: consult the zone's Additional Inspector General"
    elif kind == "discharge":
        comp = 30 * _day(basic) * yrs if yrs >= 1 else 0.0
        rule = "s.20: 30 days' basic wage per completed year (service >= 1 year)"
    elif kind == "resignation":
        if permanent and 5 <= yrs < 10:
            comp = 15 * _day(monthly_wage) * yrs
        elif permanent and 10 <= yrs < 25:
            comp = 30 * _day(monthly_wage) * yrs
        elif permanent and yrs >= 25:
            comp = 45 * _day(basic) * yrs
        rule = "s.23: worker gives 30 days (permanent) / 15 days notice; employer pays 15 days/yr (5-<10 yrs), 30 days/yr (10-<25 yrs); 25+ years treated as s.24 retirement [verify]"
    elif kind == "retirement":
        comp = 45 * _day(basic) * yrs if permanent else 0.0
        rule = "s.24: age 60 (or after 25 years' service on 30 days' notice); 45 days' basic wage per year"
    else:
        raise ValueError("kind must be retrenchment, termination, discharge, resignation or retirement")
    return {"notice_pay": round2(notice_pay), "compensation": round2(comp),
            "total": round2(notice_pay + comp), "rule": rule}


def layoff_compensation(monthly_basic_da, monthly_house_rent, layoff_days):
    """s.15: workers with 1+ year's service on the master roll – per lay-off day (weekly holidays
    excluded): half of basic + DA (+ ad hoc) and the full house rent; normally max 45 days in a
    calendar year (s.15(4); longer lay-offs follow s.15(5)). Not for establishments with fewer than
    5 workers (s.14)."""
    days = min(int(layoff_days), 45)
    per_day = (0.5 * monthly_basic_da + monthly_house_rent) / 30.0
    return {"days_paid": days, "per_day": round2(per_day), "total": round2(per_day * days)}
