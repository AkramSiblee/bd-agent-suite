import datetime as dt

import calc_licences as c


def test_wppf():
    r = c.wppf(20 * c.CRORE, 5 * c.CRORE, 30 * c.CRORE, "2026-06-30")
    assert r["total"] == 1 * c.CRORE and r["participation_fund"] == 8_000_000
    assert r["due_by"] == dt.date(2027, 3, 30)
    assert not c.wppf(5_000_000, 5_000_000, 10_000_000, "2026-06-30")["applies"]
    assert c.wppf(5_000_000, 5_000_000, 25_000_000, "2026-06-30")["applies"]


def test_dates_and_forms():
    assert c.factory_licence_renewal("2026-01-15") == dt.date(2031, 1, 15)
    assert c.factory_licence_renewal("2026-01-15", contractor=True) == dt.date(2027, 1, 15)
    d = c.drug_licence_dates("2026-03-01")
    assert d["expiry"] == dt.date(2028, 3, 1) and d["renewal_window_opens"] == dt.date(2027, 12, 2)
    assert c.drug_licence_dates("2026-03-01", "drug_registration")["expiry"] == dt.date(2031, 3, 1)
    assert not c.entity_form_check("partnership", 21)["ok"]
    assert c.entity_form_check("partnership", 5)["ok"]
