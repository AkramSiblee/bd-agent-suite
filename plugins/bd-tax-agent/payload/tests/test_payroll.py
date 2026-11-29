import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import calc_payroll as p


def test_monthly_tds_sc12():
    # scenarios/sc12_payroll_monthly_tds.md: basic 100,000 + allowances 50,000 a month, festival bonus 200,000,
    # declared rebate investment 300,000; income year 2026-27 = AY 2027-28
    r = p.monthly_tds("2026-27", 100_000, allowances_monthly=50_000, bonus_annual=200_000, eligible_investment=300_000)
    assert r["assessment_year"] == "2027-28"
    assert r["gross_employment_income"] == 2_000_000 and r["exempt_portion"] == 500_000
    assert r["taxable_income"] == 1_500_000
    assert r["rebate"] == 30_000 and r["annual_tax"] == 140_000
    assert r["tds_this_month"] == 11_666.67
    # January (month 7) after only 60,000 deducted: the deficit is spread over the 6 months left (s.86(4))
    r2 = p.monthly_tds("2026-27", 100_000, allowances_monthly=50_000, bonus_annual=200_000,
                       eligible_investment=300_000, month_number=7, tds_to_date=60_000)
    assert r2["months_left"] == 6 and r2["tds_this_month"] == 13_333.33


def test_overtime_and_leave():
    o = p.overtime_pay(20, 20_800)
    assert o["overtime_rate"] == 200 and o["overtime_pay"] == 4_000
    assert p.overtime_pay(20, 20_800, piece_rate=True)["overtime_pay"] == 0
    assert p.annual_leave_days(290) == 16
    assert p.leave_encashment(15, 30_000) == 15_000
    assert p.festival_day_work(1_000)["compensatory_wages"] == 2_000


def test_maternity():
    m = p.maternity_benefit(26_000, 8)
    assert m["eligible"] and m["daily_rate"] == 1_000 and m["amount"] == 120_000
    assert not p.maternity_benefit(26_000, 5)["eligible"]
    assert not p.maternity_benefit(26_000, 12, living_children=2)["eligible"]


def test_gratuity_pf_cost():
    assert p.gratuity(30_000, 12) == 540_000          # 45 days x 12 years (service above 10 years)
    assert p.gratuity(30_000, 4, months_extra=7) == 150_000   # 30 days x 5 (part year above 6 months)
    assert p.provident_fund(50_000)["employer_annual"] == 48_000
    try:
        p.provident_fund(50_000, 0.10)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    c = p.employer_annual_cost([{"basic_monthly": 100_000, "allowances_monthly": 50_000,
                                 "festival_bonus_annual": 200_000, "pf_rate": 0.08, "paid_by_bank": False}])
    assert c["total"] == 2_096_000 and any("bank transfer" in f for f in c["flags"])


def test_sc12_no_declaration():
    r = p.monthly_tds("2026-27", 100_000, allowances_monthly=50_000, bonus_annual=200_000)
    assert r["annual_tax"] == 170_000 and r["tds_this_month"] == 14_166.67 and r["average_rate"] == 0.1133
