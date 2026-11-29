import calc_corporate as c


def test_rates():
    assert c.company_rate("non_listed_company", "2026-27") == 0.275
    assert c.company_rate("non_listed_company", "2026-27", True) == 0.25
    assert c.company_rate("listed_bank_fi_insurance", "2026-27") == 0.375
    assert c.company_rate("private_university_medical_dental_engineering_it_college", "2028-29") == 0.05


def test_company_tax_normal_governs():
    r = c.company_tax("non_listed_company", "2026-27", 10_000_000, 200_000_000, True)
    assert r["normal_tax"] == 2_500_000 and r["turnover_tax"] == 2_000_000 and not r["turnover_tax_governs"]
    assert r["bank_transfer_saving_vs_standard"] == 250_000


def test_company_tax_turnover_floor():
    r = c.company_tax("non_listed_company", "2026-27", 10_000_000, 300_000_000, True)
    assert r["turnover_tax_governs"] and r["liability"] == 3_000_000


def test_credits():
    r = c.company_tax("non_listed_company", "2026-27", 10_000_000, 100_000_000, True, source_tax_credit=1_000_000, advance_tax_paid=500_000)
    assert r["balance_payable"] == 1_000_000
    r = c.company_tax("non_listed_company", "2026-27", 10_000_000, 100_000_000, True, source_tax_credit=3_000_000)
    assert r["balance_payable"] == 0 and r["refund_or_carry_forward"] == 500_000


def test_ay2025_26_rates_fa2024():
    # Finance Act 2024 Sch.3 [V]
    assert c.company_rate("non_listed_company", "2025-26") == 0.275
    assert c.company_rate("non_listed_company", "2025-26", bank_transfer_compliant=True) == 0.25
    assert c.company_rate("private_university_medical_dental_engineering_it_college", "2025-26") == 0.15


def test_unverified_year_refused():
    try:
        c.company_rate("non_listed_company", "2024-25")
    except ValueError:
        return
    raise AssertionError("AY2024-25 company rates are not in the verified table")


def test_turnover_rates_s163_fa2026():
    import calc_corporate as c
    assert c.sector_turnover_rate("tobacco") == 0.03
    assert c.sector_turnover_rate("beverage") == 0.025
    assert c.sector_turnover_rate("mobile_operator") == 0.015
    assert c.sector_turnover_rate("other") == 0.01
    # SRO 324-Law/Income Tax-05/2026 bands (Paripatra 2026-27 p.71; example 27: 2.5 crore -> 0.5%)
    assert c.sector_turnover_rate("other", gross_receipts=15_000_000) == 0.0
    assert c.sector_turnover_rate("other", gross_receipts=25_000_000) == 0.005
    assert c.sector_turnover_rate("other", gross_receipts=60_000_000) == 0.01
    assert c.sector_turnover_rate("other", first_three_years_manufacturing=True) == 0.002
    assert c.sector_turnover_rate("money_exchange") == 0.0


def test_turnover_tax_governs_and_carries_forward():
    import calc_corporate as c
    r = c.company_tax("non_listed_company", "2026-27", taxable_income=1_000_000, turnover=100_000_000)
    # normal 275,000; turnover tax 1% = 1,000,000 governs; excess 725,000 carried forward (s.163(6) proviso)
    assert r["liability"] == 1_000_000 and r["excess_turnover_tax_carried_forward"] == 725_000


def test_tobacco_turnover_rate_from_category():
    import calc_corporate as c
    r = c.company_tax("tobacco", "2026-27", taxable_income=0, turnover=10_000_000)
    assert r["turnover_tax"] == 300_000


def test_paripatra_example_27():
    # Paripatra 2026-27 example 27: turnover 2.5 crore, tax on income 4,40,000 vs turnover tax 1,25,000 -> 4,40,000
    import calc_corporate as c
    assert c.sector_turnover_rate("other", gross_receipts=25_000_000) * 25_000_000 == 125_000
