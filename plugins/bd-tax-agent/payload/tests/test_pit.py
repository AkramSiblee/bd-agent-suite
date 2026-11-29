from datetime import date

import calc_pit as p


def test_nil_at_threshold():
    assert p.slab_tax("2026-27", 400000) == 0
    assert p.income_tax("2026-27", 400000)["income_tax"] == 0


def test_one_million():
    # 300,000 x 10% + 300,000 x 15% = 75,000
    assert p.slab_tax("2026-27", 1000000) == 75000


def test_five_million():
    # 30,000 + 60,000 + 100,000 + 500,000 + 1,400,000 x 30% (420,000) = 1,110,000
    assert p.slab_tax("2026-27", 5000000) == 1110000


def test_category_thresholds():
    assert p.slab_tax("2026-27", 450000, "woman_or_age65") == 0
    assert p.slab_tax("2026-27", 500000, "woman_or_age65") == 5000
    assert p.threshold("2026-27", "disabled_or_third_gender") == 525000
    assert p.threshold("2026-27", "general", parent_of_disabled_child=True) == 450000


def test_ay2025_26_has_five_percent_slab():
    # FA 2024 Sch.3 [V]: 100,000 x 5% + 400,000 x 10% + 150,000 x 15% = 67,500
    assert p.slab_tax("2025-26", 1000000) == 67500
    assert p.threshold("2025-26", "general", parent_of_disabled_child=True) == 400000


def test_minimum_tax():
    assert p.income_tax("2026-27", 410000)["income_tax"] == 5000
    assert p.income_tax("2026-27", 410000, new_taxpayer=True)["income_tax"] == 1000


def test_rebate():
    r = p.income_tax("2026-27", 1000000, eligible_investment=200000)
    assert r["rebate"] == 20000 and r["income_tax"] == 55000


def test_filing_windows():
    assert p.income_tax("2026-27", 1000000, eligible_investment=200000, filing_date=date(2026, 9, 1))["filing_adjustment"] == -2750
    assert p.income_tax("2026-27", 1000000, filing_date=date(2026, 11, 15))["filing_adjustment"] == 0
    assert p.income_tax("2026-27", 410000, filing_date=date(2027, 1, 15))["filing_adjustment"] == 3000
    assert p.income_tax("2026-27", 1000000, filing_date=date(2027, 4, 10))["filing_adjustment"] == 5000.0
    assert p.filing_adjustment(55000, date(2027, 4, 10)) == ("additional", 5000)
    assert p.filing_adjustment(55000, date(2027, 1, 15)) == ("additional", 3000)


def test_surcharge():
    r = p.income_tax("2026-27", 1000000, net_wealth=50_000_000)
    assert r["surcharge"] == 7500 and r["total_payable"] == 82500


def test_ay2028_29_gazette_bands():
    # Finance Act 2026 Sch.2 Part 1 Anuchhed-kha [V]: nil 450,000; 10/15/20/25%; next 26,350,000 at 30%; rest 35%
    assert p.slab_tax("2028-29", 1000000) == 67500
    assert p.slab_tax("2028-29", 40000000) == 12095000
    assert p.threshold("2029-30", "woman_or_age65") == 500000
    assert p.threshold("2028-29", "war_wounded_ff") == 600000


def test_ay2030_31_gazette_bands():
    # Anuchhed-ga [V]: nil 500,000; 30% band 26,300,000
    assert p.slab_tax("2030-31", 30000000) == 8580000
    assert p.threshold("2030-31", "disabled_or_third_gender") == 625000


def test_unlegislated_year_refused():
    try:
        p.slab_tax("2031-32", 1000000)
    except ValueError:
        return
    raise AssertionError("AY2031-32 is not legislated and must be refused")


def test_surcharge_other_trigger_rate():
    # Sch.2 Part 2: more than one car or house over 8,000 sq ft -> 10% even below BDT 4 crore [V]
    assert p.surcharge_rate(10_000_000, extra_trigger=True) == 0.10


def test_marginal_rate():
    assert p.marginal_rate("2026-27", 1000000) == 0.15
    assert p.marginal_rate("2026-27", 300000) == 0.0


def test_environmental_surcharge():
    # three cars: 1,300cc (25,000), 2,200cc (75,000), 3,200cc (200,000); cheapest exempt
    assert p.environmental_surcharge([1300, 2200, 3200]) == 275000
    assert p.environmental_surcharge([1800]) == 0


def test_ay2025_26_minimum_tax_by_location():
    # FA 2024 Sch.3 para (cha): Dhaka/Chattogram city corporations 5,000; other city corporations 4,000; elsewhere 3,000
    assert p.income_tax("2025-26", 360000, location="dhaka_ctg_city_corp")["income_tax"] == 5000
    assert p.income_tax("2025-26", 360000)["income_tax"] == 3000
