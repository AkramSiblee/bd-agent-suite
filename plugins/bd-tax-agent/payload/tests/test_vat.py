import calc_vat as v


def test_net_vat_with_exempt_sales():
    r = v.net_vat(1_000_000, 100_000, exempt_sales=250_000)
    assert r["output_vat"] == 150_000 and r["itc_allowed"] == 80_000 and r["net_vat_payable"] == 70_000


def test_carry_forward():
    r = v.net_vat(100_000, 40_000)
    assert r["net_vat_payable"] == 0 and r["carry_forward"] == 25_000


def test_regime():
    assert v.regime_for_turnover(6_000_000) == "standard_vat_registration"
    assert v.regime_for_turnover(4_000_000) == "turnover_tax"
    assert v.regime_for_turnover(2_000_000) == "below_enlistment_threshold"


def test_turnover_tax():
    assert v.turnover_tax_payable(4_000_000) == 160_000
