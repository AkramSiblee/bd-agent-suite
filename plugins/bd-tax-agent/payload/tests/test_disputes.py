import datetime as dt

import calc_disputes as c


def test_arbitration_and_commercial_court():
    assert c.award_set_aside_deadline("2027-01-01") == dt.date(2027, 3, 2)
    assert c.arbitration_forum(True).startswith("High Court")
    assert c.arbitration_forum(False).startswith("District")
    assert c.commercial_court_appeal_deadline("2027-02-01") == dt.date(2027, 4, 2)


def test_artha_rin():
    a = c.artha_rin_appeal(80 * c.LAKH)
    assert a["forum"] == "High Court Division" and a["days"] == 60 and a["deposit"] == 40 * c.LAKH
    b = c.artha_rin_appeal(50 * c.LAKH, already_deposited_10pct=True)
    assert b["forum"] == "District Judge" and b["days"] == 30 and b["deposit"] == 20 * c.LAKH
    assert c.artha_rin_appeal(80 * c.LAKH, appellant_is_fi=True)["deposit"] == 0


def test_insolvency_and_cheques():
    d = c.company_statutory_demand(10_000, "2027-01-04")
    assert d["eligible"] and d["deemed_unable_to_pay_from"] == dt.date(2027, 1, 25)
    assert not c.company_statutory_demand(5_000, "2027-01-04")["eligible"]
    assert c.bankruptcy_creditor_petition(5 * c.LAKH, "2026-03-01", "2027-02-01")["eligible"]
    assert not c.bankruptcy_creditor_petition(4 * c.LAKH, "2026-03-01", "2027-02-01")["eligible"]
    assert not c.bankruptcy_creditor_petition(9 * c.LAKH, "2025-12-01", "2027-02-01")["eligible"]
    assert c.cheque_case_court(6 * c.LAKH) == "Joint Sessions Judge"
    assert c.cheque_case_court(5 * c.LAKH).startswith("Magistrate")
