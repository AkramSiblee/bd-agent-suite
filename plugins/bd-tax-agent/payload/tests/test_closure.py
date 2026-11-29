import datetime as dt

import calc_closure as c


def test_winding_up_dates():
    r = c.voluntary_winding_up_dates("2027-01-10", final_meeting="2027-09-30")
    assert r["gazette_and_newspaper_notice_by"] == dt.date(2027, 1, 20)
    assert r["liquidator_notice_to_tax_by"] == dt.date(2027, 2, 9)
    assert r["final_meeting_notice_by"] == dt.date(2027, 8, 30)
    assert r["final_account_and_return_to_rjsc_by"] == dt.date(2027, 10, 7)


def test_tax_and_office_dates():
    assert c.discontinuance_tax_dates("2027-03-31")["notice_and_return_by"] == dt.date(2027, 4, 15)
    o = c.foreign_office_closure_dates("2027-06-30", creditor_notice_date="2027-03-01")
    assert o["public_closure_notice_by"] == dt.date(2027, 3, 30)
    assert o["creditor_claims_close"] == dt.date(2027, 5, 1)


def test_labour_act_separation():
    r = c.labour_act_separation("retrenchment", 30_000, 4)
    assert r["notice_pay"] == 30_000 and r["compensation"] == 120_000
    t = c.labour_act_separation("termination", 30_000, 12)
    assert t["notice_pay"] == 120_000 and t["compensation"] == 540_000   # gratuity 45 days x 12 > 30 days x 12
