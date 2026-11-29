"""Official worked examples – NBR Aykor Nirdeshika (income tax guide) 2026-27, tax year 2026-27 (AY 2026-27,
income year ended 30 Jun 2026). Page numbers are the printed ones."""
import calc_individual as ind
import calc_pit as pit


def test_p56_slab_tables():
    assert pit.slab_tax("2026-27", 5_000_000) == 1_110_000
    assert pit.slab_tax("2026-27", 5_000_000, category="woman_or_age65") == 1_095_000


def test_example_18_woman_with_savings_interest_and_rebate():
    # total income 9,80,000 incl. savings-certificate interest (TDS 5,000) and bank interest (TDS 1,400)
    r = ind.individual_tax("2026-27", other_slab=980_000, category="woman_or_age65",
                           eligible_investment=317_000, tds_paid=6_400)
    assert r["rebate"] == 29_400
    assert r["slab_tax_after_rebate_and_minimum"] == 35_100
    assert r["balance_payable"] == 28_700


def test_example_19_pensioner():
    r = ind.individual_tax("2026-27", house_property=520_000, agricultural=110_000, other_slab=50_000,
                           eligible_investment=198_000, tds_paid=5_000)
    assert r["rebate"] == 19_800
    assert r["balance_payable"] == 3_200


def test_p102_business_minimum_tax_after_rebate():
    r = ind.individual_tax("2026-27", business=530_000, category="woman_or_age65", eligible_investment=100_000)
    assert r["minimum_tax_applied"] is True
    assert r["total_tax"] == 5_000


def test_p101_professional():
    assert pit.slab_tax("2026-27", 2_840_000) == 500_000
