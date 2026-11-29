"""Income from employment (salary) – ITA 2023 ss.32-33 and Sixth Schedule Part 1 para 27 [V].

Year rules (assessment year = tax year):
- AY 2025-26 (income year 2024-25): exempt portion = lower of 1/3 or BDT 450,000; car benefit BDT 10,000 a
  month (<=2,500 cc) or 25,000 (>2,500 cc) per car (ITA English text, FA 2024).
- AY 2026-27 onward (income year 2025-26 onward): exempt portion = lower of 1/3 or BDT 500,000; car benefit
  15,000 (<=1,500 cc) / 20,000 (<=2,000) / 30,000 (<=2,500) / 50,000 (>2,500) a month (Finance (FY2025-26)
  Act 2026, Act 89, ss.41 and 135, effective for income year 2025-26 [V]).
Not employment income: employer-paid group insurance premium; medical costs for listed major operations
(non-shareholder-director); conveyance/travel/daily allowances wholly spent on duties (s.32(2)).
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

from calc_common import norm_ay, ay_start, round2
from calc_pit import income_tax

CAR_TABLES = {
    "old": ((2500, 10000), (None, 25000)),
    "new": ((1500, 15000), (2000, 20000), (2500, 30000), (None, 50000)),
}


def _regime(ay):
    return "old" if ay_start(norm_ay(ay)) < ay_start("2026-27") else "new"


def exempt_cap(ay):
    return 450000 if _regime(ay) == "old" else 500000


def car_benefit(ay, engine_cc, months=12):
    """Annual taxable value of one employer-provided car (s.33 table, item 2)."""
    for limit, monthly in CAR_TABLES[_regime(ay)]:
        if limit is None or engine_cc <= limit:
            return monthly * months
    raise ValueError("bad engine size")


def employment_income(ay, basic, allowances=0.0, bonus=0.0, other_cash=0.0, cars_cc=(),
                      car_months=12, accommodation_value=0.0, other_benefits=0.0,
                      excluded=0.0):
    """Taxable income from employment.
    allowances/bonus/other_cash: all cash items treated as salary (incl. house rent, medical, leave
    encashment, festival bonus); excluded: amounts outside employment income under s.32(2)
    (e.g. group-insurance premium, duty travel spent, listed medical operations).
    accommodation_value: annual cost of employer-provided accommodation (s.33 item 1)."""
    car = sum(car_benefit(ay, cc, car_months) for cc in cars_cc)
    gross = basic + allowances + bonus + other_cash + car + accommodation_value + other_benefits - excluded
    gross = max(gross, 0.0)
    exempt = min(gross / 3.0, exempt_cap(ay))
    return {"assessment_year": norm_ay(ay), "gross_employment_income": round2(gross),
            "car_benefit": round2(car), "exempt_portion": round2(exempt),
            "taxable_employment_income": round2(gross - exempt), "tag": "[V]"}


def salary_tax(ay, other_income=0.0, eligible_investment=0.0, category="general", **salary_kwargs):
    """Employment income plus other income through calc_pit.income_tax (slabs, rebate, minimum tax)."""
    emp = employment_income(ay, **salary_kwargs)
    total = emp["taxable_employment_income"] + other_income
    res = income_tax(ay, total, category=category, eligible_investment=eligible_investment)
    res["employment"] = emp
    res["monthly_tds_estimate"] = round2(res["income_tax"] / 12.0)
    return res
