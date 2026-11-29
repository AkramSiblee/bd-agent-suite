import calc_customs as c


def test_cd_only():
    r = c.duty_stack(1_000_000, cd=0.25)
    assert r["assessable_value"] == 1_010_000 and r["total_taxes"] == 587_062.5 and r["tti"] == 0.5813


def test_cd_and_sd():
    r = c.duty_stack(1_000_000, cd=0.10, sd=0.20, landing=0.0)
    assert (r["cd"], r["sd"], r["vat"], r["ait"], r["at"]) == (100_000, 220_000, 198_000, 50_000, 99_000)
    assert r["total_taxes"] == 667_000


def test_de_minimis_threshold_by_date():
    from calc_customs import de_minimis
    assert de_minimis(3500, 1800, date="2026-07-01")["applies"] is True
    assert de_minimis(3500, 1800, date="2025-01-15")["applies"] is False
    assert de_minimis(3500, 1800, date="2025-01-15")["limit"] == 2000.0
    assert de_minimis(5000, 1000)["applies"] is False
    assert de_minimis(1000, 300, commercial=True)["applies"] is False
