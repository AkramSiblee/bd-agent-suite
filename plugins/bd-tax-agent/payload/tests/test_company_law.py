import datetime as dt

import calc_company_law as c


def test_capital_fee_bands():
    assert c.capital_fee(10_00_000) == 0
    assert c.capital_fee(50_00_000) == 40 * 80                  # 3,200
    assert c.capital_fee(1_00_00_000) == 3_200 + 50 * 130       # 9,700
    assert c.capital_fee(10_50_001) == 80                       # part of a lakh counts as a lakh


def test_registration_cost_private_one_crore():
    r = c.rjsc_registration_cost("private", 1_00_00_000)
    assert r["aoa_stamp"] == 30_000 and r["moa_stamp"] == 2_000
    assert r["filing_fee"] == 1_200 and r["name_clearance"] == 500
    assert r["total"] == 500 + 2_000 + 30_000 + 1_200 + 9_700


def test_registration_cost_foreign():
    assert c.rjsc_registration_cost("foreign")["total"] == 6_000


def test_articles_stamp_bands():
    assert c.articles_stamp_duty(40_00_000) == 10_000
    assert c.articles_stamp_duty(12 * c.CRORE) == 30_000
    assert c.articles_stamp_duty(12 * c.CRORE + 1) == 50_000


def test_late_filing_fee():
    assert c.filing_fee(0)["total"] == 200
    assert c.filing_fee(400)["late_fee"] == 1_000      # 2 years x 500
    assert c.filing_fee(4 * 365 + 1)["late_fee"] == 3_500   # 5 years x 700 (reading flagged [verify])


def test_charge_fee():
    assert c.charge_filing_fee(5_00_000) == 250
    assert c.charge_filing_fee(50_00_000) == 250 + 9 * 200
    assert c.charge_filing_fee(1_00_00_000) == 250 + 9 * 200 + 10 * 100


def test_deadlines():
    d = c.filing_deadline("allotment", "2026-11-01")
    assert d["due"] == dt.date(2026, 12, 31) and d["form"] == "Form XV"
    assert c.filing_deadline("charge", "2026-01-10")["due"] == dt.date(2026, 1, 31)


def test_agm_deadline():
    assert c.agm_deadline("2025-03-15")["latest"] == dt.date(2026, 9, 15)
    # last AGM 30 Nov 2025 -> 15 months = 28 Feb 2027, but the 2026 AGM must fall in 2026
    assert c.agm_deadline("2020-01-01", "2025-11-30", year=2026)["latest"] == dt.date(2026, 12, 31)
    assert c.agm_deadline("2020-01-01", "2025-06-30", year=2026, extension_days=90)["latest"] == dt.date(2026, 12, 29)
    assert c.agm_deadline("2020-01-01", "2025-08-31", year=2026, extension_days=90)["latest"] == dt.date(2026, 12, 31)
    assert c.agm_deadline("2020-01-01", "2025-03-31", year=2026, extension_days=30)["latest"] == dt.date(2026, 7, 30)


def test_accounts_period():
    assert c.accounts_period_ok("2026-06-30", "2027-03-30")
    assert not c.accounts_period_ok("2026-06-30", "2027-04-15")


def test_opc_and_structure():
    assert c.opc_check(25_00_000)["within_limits"]
    assert not c.opc_check(20_00_000)["within_limits"]
    assert c.opc_check(6 * c.CRORE, 60 * c.CRORE)["may_convert"]
    assert not c.structure_check("private", 2, 1)["ok"]
    assert c.structure_check("public", 7, 3)["ok"]
    assert not c.structure_check("private", 3, 2, corporate_directors=1)["ok"]


def test_share_transfer_costs():
    r = c.share_transfer_costs(5_000_000, 1_000_000, fmv=6_000_000, holding_years=7)
    assert r["stamp_duty"] == 75_000
    assert r["gain"] == 5_000_000
    assert r["capital_gains"]["separate_tax"] == 750_000
    assert c.director_loan_cap(1_000_000) == 500_000
