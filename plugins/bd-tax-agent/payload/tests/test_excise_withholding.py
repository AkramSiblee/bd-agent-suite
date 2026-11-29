from datetime import date

import calc_excise as e
import calc_withholding as w


def test_bank_balance():
    assert e.bank_balance_excise(400_000) == 0
    assert e.bank_balance_excise(450_000) == 150
    assert e.bank_balance_excise(1_000_000) == 500
    assert e.bank_balance_excise(3_000_000) == 3000
    assert e.bank_balance_excise(6_000_000) == 5000
    assert e.bank_balance_excise(15_000_000) == 10000
    assert e.bank_balance_excise(30_000_000) == 20000
    assert e.bank_balance_excise(60_000_000) == 50000


def test_air_tickets():
    assert e.air_ticket_excise("domestic") == 700
    assert e.air_ticket_excise("europe_us_rest") == 4000


def test_travel_tax():
    far = "air_americas_europe_africa_oceania_east_asia"
    assert e.travel_tax(far) == 6000 and e.travel_tax(far, age=10) == 3000 and e.travel_tax(far, age=4) == 0
    assert e.travel_tax("air_domestic") == 200 and e.travel_tax("air_saarc", exempt=True) == 0


def test_wht():
    assert w.wht_rate("gold_and_jewellery_purchase", date(2026, 7, 1)) == 0.005
    assert w.wht_amount("gold_and_jewellery_purchase", 1_000_000, date(2026, 8, 1)) == 5000
    try:
        w.wht_rate("gold_and_jewellery_purchase", date(2026, 6, 30))
    except ValueError:
        pass
    else:
        raise AssertionError("before effective date must be refused")
    assert w.psr_default_uplift(100_000) == 150_000
