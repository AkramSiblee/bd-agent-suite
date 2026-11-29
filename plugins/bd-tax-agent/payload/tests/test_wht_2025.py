from datetime import date

import calc_withholding as w


def test_fy2025_26_nonresident_rates_differ_from_2026_rules():
    assert w.wht_rate("nr_interest", date(2025, 10, 1)) == 0.2
    assert w.wht_rate("nr_interest", date(2026, 10, 1)) == 0.1
    assert w.wht_rate("nr_dividend_other", date(2025, 10, 1)) == 0.3
    assert w.wht_rate("nr_supply_or_contract", date(2025, 10, 1)) == 0.075


def test_fy2025_26_resident_rates():
    assert w.wht_rate("supply_agricultural_produce", date(2026, 3, 1)) == 0.005
    assert w.wht_rate("catering_event_pr_courier_gross", date(2026, 3, 1)) == 0.02
    assert w.wht_rate("catering_event_pr_courier_gross", date(2026, 7, 1)) == 0.02  # gazette 5 Jul 2026
    assert w.wht_rate("cleaning_security_manpower_media_gross", date(2026, 7, 1)) == 0.01
