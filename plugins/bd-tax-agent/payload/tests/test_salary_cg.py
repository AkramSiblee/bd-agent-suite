import calc_salary as s
import calc_capital_gains as cg


def test_exempt_cap_by_year():
    assert s.exempt_cap("2025-26") == 450000 and s.exempt_cap("2026-27") == 500000


def test_car_benefit_tables():
    assert s.car_benefit("2025-26", 1800) == 120000      # 10,000 x 12 (FA 2024 text)
    assert s.car_benefit("2026-27", 1800) == 240000      # 20,000 x 12 (Act 89)
    assert s.car_benefit("2026-27", 3000) == 600000


def test_employment_income_ay2026_27():
    # basic 1.2m + allowances 600k + bonus 200k + 1,800cc car (240k) = 2.24m; exempt min(746,667, 500,000)
    r = s.employment_income("2026-27", basic=1_200_000, allowances=600_000, bonus=200_000, cars_cc=(1800,))
    assert r["gross_employment_income"] == 2_240_000
    assert r["exempt_portion"] == 500_000 and r["taxable_employment_income"] == 1_740_000


def test_salary_tax_runs_through_pit():
    r = s.salary_tax("2026-27", basic=600_000, allowances=300_000)
    # gross 900,000; exempt 300,000; taxable 600,000 -> 200,000 x 10% = 20,000
    assert r["income_tax"] == 20_000


def test_capital_gains_rules():
    assert cg.gain(10_000_000, 4_000_000, fmv=11_000_000) == 7_000_000
    r = cg.capital_gains_tax("individual", "listed_security", 6_000_000)
    assert r["exempt"] == 5_000_000 and r["separate_tax"] == 150_000
    assert cg.capital_gains_tax("individual", "other", 1_000_000, holding_years=7)["separate_tax"] == 150_000
    assert cg.capital_gains_tax("individual", "other", 1_000_000, holding_years=3)["add_to_total_income"] == 1_000_000
    assert cg.capital_gains_tax("company", "other", 1_000_000)["separate_tax"] == 150_000
    assert cg.landowner_development_tax(30_000_000, 10_000_000) == {"tax": 3_000_000, "instalment": 1_000_000}
