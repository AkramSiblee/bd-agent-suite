"""calc_corporate_filings: RJSC deadlines and fees per transaction (Companies Act 1994 periods via calc_company_law)."""
import datetime as dt

import calc_corporate_filings as cf


def _due(rows, form):
    return [r["due"] for r in rows if r["form"] == form]


def test_allotment_deadlines():
    rows = cf.corpfile_deadlines("allotment", dt.date(2026, 7, 1))
    assert _due(rows, "Form XV") == ["2026-08-30"]          # 60 days, s.151(1)


def test_director_appointment():
    rows = cf.corpfile_deadlines("director_appointment", "2026-07-01")
    assert _due(rows, "Form IX") == ["2026-07-31"] and _due(rows, "Form XII") == ["2026-07-15"]
    assert any("[verify]" in r["filing"] for r in rows if r["form"] == "Form XII")


def test_first_agm_and_opc_accounts():
    rows = cf.corpfile_deadlines("incorporation_private", "2026-03-10")
    assert [r["due"] for r in rows if r["section"] == "s.81(1)"] == ["2027-09-10"]   # 18 months
    rows = cf.corpfile_deadlines("incorporation_opc", "2026-03-10")
    assert [r["due"] for r in rows if r["section"] == "s.392I(1)"] == [None]


def test_fees():
    f = cf.corpfile_fees("incorporation_private", "private", authorised_capital=10_000_000)
    assert f["total"] == 43_400                                  # formation domain example
    f = cf.corpfile_fees("share_transfer", transfer_price=5_000_000)
    assert ("Stamp duty on the transfer instrument (1.5%)", 75_000.0) in f["items"] and f["total"] == 75_400
    f = cf.corpfile_fees("authorised_capital_increase")
    assert any(a is None for _, a in f["items"]) and "[verify]" in f["notes"][0]


def test_unknown_transaction():
    try:
        cf.corpfile_events("merger")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
