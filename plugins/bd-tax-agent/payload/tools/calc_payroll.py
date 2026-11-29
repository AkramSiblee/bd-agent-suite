"""Employer payroll: monthly salary TDS (ITA 2023 s.86), Labour Act 2006 overtime, leave, festival leave,
maternity benefit, gratuity, provident fund, and an employer annual-cost summary. See
domains/payroll_employer_obligations.md.

Rates and thresholds are NOT stored here: income tax comes from calc_salary / calc_pit (rates_by_assessment_year.json),
gratuity from calc_closure.labour_act_separation, WPPF from calc_licences.wppf.

Labour Act provisions read from the bdlaws consolidated Bangla text (act-952, to the Bangladesh Labour
(Amendment) Act 2026, Act 43 of 2026) on 2026-11-29 [V]:
  s.100 / s.102: 8 hours a day (10 with overtime), 48 a week (60 with overtime, 56 average a year);
  s.108(1): overtime at twice the ordinary rate of basic + dearness allowance + ad hoc/interim wage;
            not for piece-rate workers (s.108(2));
  s.115 casual leave 10 days; s.116 sick leave 14 days; s.117 annual leave (adult: 1 day per 18 days
            worked in shops, commercial and industrial establishments, factories and road transport);
  s.118 festival leave 13 days (Act 43 of 2026; was 11); working on a festival day -> 1 substitute day +
            2 days' compensatory wages;
  s.11 unused annual leave paid on separation; s.119 leave wage = daily average of the previous month's
            full-time wage + DA + ad hoc (excluding overtime and bonus);
  ss.45-48 maternity: 60 days before + 60 days after delivery (Act 43 of 2026; was 8 + 8 weeks), 6 months'
            service, not where 2 or more children are alive; daily rate = last monthly gross wage / 26 (s.48(2));
  s.264(9): provident fund contributions 7%-8% of monthly basic by the worker and the same by the employer.
Conventions [verify]: overtime hourly divisor 208 hours a month; leave-encashment daily rate monthly/30;
maternity benefit paid for 120 calendar days at the s.48(2) daily rate.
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

from calc_common import assessment_year_for, norm_ay, round2
from calc_closure import labour_act_separation
from calc_salary import salary_tax

OVERTIME_MULTIPLIER = 2.0
OVERTIME_HOURS_BASIS = 208  # 26 days x 8 hours [verify convention]
FESTIVAL_LEAVE_DAYS = 13
MATERNITY_DAYS = 120
MATERNITY_DIVISOR = 26
PF_MIN, PF_MAX = 0.07, 0.08


def monthly_tds(income_year, basic_monthly, allowances_monthly=0.0, bonus_annual=0.0, other_cash_annual=0.0,
                cars_cc=(), accommodation_value=0.0, other_benefits=0.0, excluded=0.0, other_income=0.0,
                eligible_investment=0.0, category="general", month_number=1, tds_to_date=0.0):
    """ITA s.86(1) [V]: deduct at the average rate applicable to the employee's ESTIMATED total income under the
    head; s.86(4) [V]: any earlier surplus or deficit is adjusted in later deductions. Here the year's tax on the
    estimate is spread over the remaining months: TDS this month = (annual tax - TDS to date) / months left.
    month_number: 1 = July (first month of the income year) ... 12 = June.
    Surcharge (net wealth) and the employee's other heads are ignored unless passed as other_income [verify]."""
    if not 1 <= month_number <= 12:
        raise ValueError("month_number must be 1 (July) to 12 (June)")
    ay = assessment_year_for(income_year)
    res = salary_tax(ay, other_income=other_income, eligible_investment=eligible_investment, category=category,
                     basic=basic_monthly * 12, allowances=allowances_monthly * 12, bonus=bonus_annual,
                     other_cash=other_cash_annual, cars_cc=tuple(cars_cc), accommodation_value=accommodation_value,
                     other_benefits=other_benefits, excluded=excluded)
    annual_tax = res["income_tax"]
    taxable = res["employment"]["taxable_employment_income"] + other_income
    months_left = 12 - month_number + 1
    this_month = round2(max(annual_tax - tds_to_date, 0.0) / months_left)
    return {"income_year": norm_ay(income_year), "assessment_year": ay,
            "gross_employment_income": res["employment"]["gross_employment_income"],
            "exempt_portion": res["employment"]["exempt_portion"], "taxable_income": round2(taxable),
            "annual_tax": annual_tax, "average_rate": round(annual_tax / taxable, 4) if taxable else 0.0,
            "rebate": res["rebate"], "minimum_tax_applied": res["minimum_tax_applied"],
            "tds_this_month": this_month, "months_left": months_left,
            "flat_monthly_tds": round2(annual_tax / 12.0),
            "rule": "s.86(1) average rate on estimated income; s.86(4) surplus/deficit adjustment [V]",
            "tag": res["tag"]}


def overtime_pay(hours, basic_monthly, da_monthly=0.0, adhoc_monthly=0.0, hours_basis=OVERTIME_HOURS_BASIS, piece_rate=False):
    """Labour Act s.108(1) [V]: twice the ordinary hourly rate of basic + DA + ad hoc/interim wage.
    Hourly rate = monthly / hours_basis (208 = 26 x 8) [verify convention]. Not for piece-rate workers."""
    if piece_rate:
        return {"overtime_pay": 0.0, "note": "s.108(2): not applicable to piece-rate workers [V]"}
    hourly = (basic_monthly + da_monthly + adhoc_monthly) / hours_basis
    return {"hourly_ordinary": round2(hourly), "overtime_rate": round2(hourly * OVERTIME_MULTIPLIER),
            "overtime_pay": round2(hours * hourly * OVERTIME_MULTIPLIER), "tag": "[V] rate; [verify] divisor"}


def annual_leave_days(days_worked, establishment="commercial_industrial_factory"):
    """Labour Act s.117(1) [V]: adult worker after 1 year's continuous service: 1 day per 18 days worked
    (shop, commercial, industrial, factory, road transport), tea garden 1 per 22, newspaper 1 per 11.
    Accumulation stops at 40 days (factory, road transport) or 60 days (tea, shop, commercial, industrial) (s.117(5))."""
    per = {"commercial_industrial_factory": 18, "tea_garden": 22, "newspaper": 11}[establishment]
    return int(days_worked // per)


def leave_encashment(unused_days, monthly_wage, day_divisor=30):
    """Labour Act s.11 [V]: unused annual leave is paid on separation at the leave wage (s.119: daily average
    of the previous month's full-time wage + DA + ad hoc, excluding overtime and bonus). Daily rate here =
    monthly / 30 [verify convention]. Taxable as salary (ITA s.32 'leave encashment') [V]."""
    return round2(unused_days * monthly_wage / day_divisor)


def festival_day_work(daily_wage):
    """Labour Act s.118(3) [V]: a worker asked to work on a festival holiday gets 1 substitute day off and
    2 days' compensatory wages."""
    return {"substitute_days": 1, "compensatory_wages": round2(2 * daily_wage), "festival_leave_days": FESTIVAL_LEAVE_DAYS}


def maternity_benefit(last_monthly_gross, months_served, living_children=0):
    """Labour Act ss.46-48 (Act 43 of 2026) [V]: 60 days before + 60 days after delivery; needs at least 6
    months' service immediately before delivery; not payable if 2 or more children are alive at delivery
    (leave still allowed); daily rate = last monthly gross wage / 26 (s.48(2)). Paid in cash, bank or EFT.
    Benefit = daily rate x 120 days [verify that 120 calendar days are paid at the daily rate]."""
    if months_served < 6:
        return {"eligible": False, "amount": 0.0, "reason": "less than 6 months' service before delivery (s.46(1))"}
    if living_children >= 2:
        return {"eligible": False, "amount": 0.0, "reason": "2 or more living children (s.46(2)); leave only"}
    daily = last_monthly_gross / MATERNITY_DIVISOR
    return {"eligible": True, "daily_rate": round2(daily), "days": MATERNITY_DAYS,
            "amount": round2(daily * MATERNITY_DAYS), "tag": "[V] days and divisor; [verify] payment convention"}


def gratuity(last_monthly_wage, years, months_extra=0):
    """Labour Act s.2(10) [V]: at least 30 days' last wage per completed year (or part above 6 months);
    45 days per year where service exceeds 10 years. Computed by calc_closure.labour_act_separation."""
    return labour_act_separation("retrenchment", last_monthly_wage, years, months_extra)["gratuity_reference"]


def provident_fund(basic_monthly, rate=PF_MAX):
    """Labour Act s.264(9) [V]: worker 7%-8% of monthly basic, employer the same rate, after 1 year's service.
    Income tax: recognised PF (Second Schedule Part 3) - employer contribution not above the employee's;
    not a perquisite (s.32 Explanation) [V] - see employment_benefits_funds.md."""
    if not PF_MIN <= rate <= PF_MAX:
        raise ValueError("Labour Act s.264(9) rate is 7% to 8% of basic unless the scheme agreement differs")
    c = round2(basic_monthly * rate)
    return {"employee_monthly": c, "employer_monthly": c, "employer_annual": round2(c * 12)}


def employer_annual_cost(employees):
    """Sum of an employer's yearly cost. Each employee dict: basic_monthly, allowances_monthly, festival_bonus_annual,
    other_annual (overtime, leave encashment paid, group insurance...), pf_rate (0 if no PF), paid_by_bank (bool),
    perquisites_annual (for the s.55 check). Flags the s.55 points the annual company engine applies [V]:
    salary not paid by bank transfer is inadmissible; perquisites above the per-employee cap are inadmissible."""
    total, flags, rows = 0.0, [], []
    for i, e in enumerate(employees, 1):
        basic = e.get("basic_monthly", 0.0)
        gross = 12 * (basic + e.get("allowances_monthly", 0.0)) + e.get("festival_bonus_annual", 0.0) + e.get("other_annual", 0.0)
        pf = provident_fund(basic, e["pf_rate"])["employer_annual"] if e.get("pf_rate") else 0.0
        cost = round2(gross + pf)
        total += cost
        rows.append({"employee": e.get("name", "employee %d" % i), "gross_pay": round2(gross), "employer_pf": pf, "cost": cost})
        if e.get("paid_by_bank") is False:
            flags.append("%s: salary not paid by bank transfer is inadmissible for the employer (s.55) [V]." % rows[-1]["employee"])
        if e.get("perquisites_annual"):
            flags.append("%s: check perquisites BDT %s against the s.55 per-employee cap (annual company engine) [V]."
                         % (rows[-1]["employee"], format(e["perquisites_annual"], ",.0f")))
    return {"rows": rows, "total": round2(total), "flags": flags}
