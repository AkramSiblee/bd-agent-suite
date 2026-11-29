import calc_epz as e


def test_holiday_scales():
    assert [e.tax_exemption_pct("dhaka", y) for y in range(1, 7)] == [100, 100, 50, 50, 25, 0]
    assert e.tax_exemption_pct("mongla", 6) == 50 and e.tax_exemption_pct("mongla", 7) == 25
    assert e.tax_exemption_pct("bepza_ez", 4) == 80 and e.tax_exemption_pct("bepza_ez", 10) == 20
    assert e.tax_exemption_pct("bepza_ez", 11) == 0


def test_dta_cap():
    assert e.dta_sale_cap(10_000_000) == 1_000_000
    assert e.dta_sale_cap(10_000_000, "bepza_ez") == 2_000_000
    assert e.dta_sale_cap(10_000_000, garments=True) == 0


def test_separation():
    r = e.separation_benefit("retrenchment", 30_000, 4)
    assert r["notice_pay"] == 30_000 and r["compensation"] == 120_000
    t = e.separation_benefit("termination", 30_000, 4)
    assert t["notice_pay"] == 120_000 and t["compensation"] == 120_000
    assert e.separation_benefit("resignation", 30_000, 6)["compensation"] == 90_000
    assert e.separation_benefit("resignation", 30_000, 4)["compensation"] == 0
    assert e.separation_benefit("retirement", 40_000, 10, monthly_basic=20_000)["compensation"] == 300_000


def test_layoff():
    r = e.layoff_compensation(20_000, 6_000, 60)
    assert r["days_paid"] == 45 and r["per_day"] == 533.33
