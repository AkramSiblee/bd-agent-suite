import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import calc_keydates as k


def test_working_days():
    assert not k.is_working_day("2026-03-26")          # Independence Day
    assert not k.is_working_day("2026-11-13")          # Friday
    assert k.next_working_day("2026-08-14") == dt.date(2026, 8, 16)   # Fri -> Sun
    assert k.next_working_day("2027-05-14") == dt.date(2027, 5, 23)   # Fri, Sat, Eid-ul-Azha block 15-20 May, Fri, Sat


def test_company_return_and_rebate_cutoff():
    r = k.company_return_due("2026-06-30")
    assert r["due"] == dt.date(2027, 3, 15) and r["early_rebate_cutoff"] == dt.date(2027, 1, 15)


def test_shifted_deadlines():
    v = k.vat_return_due("2026-12-31")                 # 15 Jan 2027 is a Friday
    assert v["statutory_date"] == dt.date(2027, 1, 15) and v["due"] == dt.date(2027, 1, 17) and v["shifted"]
    t = k.tds_deposit_due("2026-10-20")                # 14 Nov 2026 is a Saturday
    assert t["due"] == dt.date(2026, 11, 15)
    assert k.tds_deposit_due("2026-06-10")["statutory_date"] == dt.date(2026, 6, 17)
    a = k.advance_tax_dates("2026-27")
    assert [x["due"] for x in a] == [dt.date(2026, 9, 15), dt.date(2026, 12, 15), dt.date(2027, 3, 15), dt.date(2027, 6, 15)]


def test_labour_dates():
    assert k.wage_payment_due("2026-03-31")["due"] == dt.date(2026, 4, 9)   # 14 Apr holiday not reached
    assert k.wage_payment_due("2026-03-31", weekend=(4,))["due"] == dt.date(2026, 4, 8)  # factory: Friday only
    assert k.final_settlement_due("2026-07-01")["due"] > dt.date(2026, 8, 5)


def test_company_calendar():
    cal = k.company_calendar("2026-06-30", agm_date="2026-12-20")
    ret = [x for x in cal if x["item"].startswith("Company income-tax return")][0]
    assert ret["assessment_year"] == "2026-27" and ret["income_year"] == "2025-26"
    adv = [x for x in cal if x["item"].startswith("Advance tax")]
    assert len(adv) == 4 and adv[0]["assessment_year"] == "2027-28"
    assert cal == sorted(cal, key=lambda x: x["due"])
    assert not any(x["note"] for x in cal)               # 2026-2027 holidays loaded


def test_sc12_dates():
    # scenarios/sc12_payroll_monthly_tds.md
    assert k.tds_deposit_due("2026-07-31")["due"] == dt.date(2026, 8, 16)
    assert k.withholding_return_dates("2026-27")[0]["due"] == dt.date(2026, 10, 25)
    assert k.wage_payment_due("2026-07-31")["due"] == dt.date(2026, 8, 11)   # 5 Aug Mass Uprising Day
