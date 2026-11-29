from datetime import date

import calc_individual as ind


def test_manager_case_from_testing():
    r = ind.individual_tax("2026-27",
                           salary=dict(basic=3_600_000, allowances=1_200_000, bonus=600_000, cars_cc=(1800,)),
                           capital_gains=[{"asset": "listed_security", "gain": 7_000_000}],
                           eligible_investment=500_000, net_wealth=20_000_000)
    assert r["slab_income"] == 5_140_000
    assert r["slab_tax_after_rebate_and_minimum"] == 1_102_000
    assert r["capital_gains_exempt"] == 5_000_000
    assert r["capital_gains_separate_tax"] == 300_000
    assert r["net_wealth_surcharge"] == 0
    assert r["total_tax"] == 1_402_000


def test_short_term_gain_goes_to_slab_and_surcharge_and_credits():
    r = ind.individual_tax("2026-27", business=1_000_000,
                           capital_gains=[{"asset": "other", "gain": 500_000, "holding_years": 3}],
                           net_wealth=150_000_000, tds_paid=100_000)
    # slab income 1.5m, threshold 400k -> 30k + 60k + 20% x 400k = 170k; surcharge 20% (10-20 crore) = 34k
    assert r["slab_income"] == 1_500_000
    assert r["slab_tax_after_rebate_and_minimum"] == 170_000
    assert r["net_wealth_surcharge"] == 34_000
    assert r["balance_payable"] == 104_000


def test_environmental_surcharge_and_filing_rebate():
    r = ind.individual_tax("2026-27", other_slab=1_000_000, cars_cc=(1500, 2500),
                           filing_date=date(2026, 9, 1))
    assert r["filing_adjustment"] == -3_750
    assert r["environmental_surcharge"] > 0
