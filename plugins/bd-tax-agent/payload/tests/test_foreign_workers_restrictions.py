import datetime as dt

import calc_foreign_workers as fw
import calc_restrictions as r


def test_minimum_salary():
    assert fw.nationality_group("India") == "A"
    assert fw.nationality_group("China") == "B"
    assert fw.nationality_group("Germany") == "C"
    assert fw.minimum_salary(8, "Canada")["usd_per_month"] == 3000
    assert fw.minimum_salary(3, "India")["usd_per_month"] == 1500
    assert fw.minimum_salary(6, "Thailand")["usd_per_month"] == 2200
    s = fw.salary_meets_minimum(5, "Japan", 1800)
    assert not s["ok"] and s["shortfall"] == 100


def test_fees_and_dates():
    assert fw.work_permit_fees(1, vat=False)["fee"] == 10_000
    f = fw.work_permit_fees(2, amendments=1, new=False)
    assert f["fee"] == 23_000 and f["vat"] == 3_450 and f["total"] == 26_450
    assert fw.office_fees("new") == 25_000 and fw.office_fees("cancellation") == 0
    try:
        fw.office_fees("extension", years=3)
        assert False
    except ValueError:
        pass
    t = fw.permit_timeline("2026-12-01")
    assert t["apply_permit_by"] == dt.date(2026, 12, 16)
    assert t["permit_expiry"] == dt.date(2027, 11, 30)
    assert t["apply_extension_by"] == dt.date(2027, 9, 30)


def test_expat_tax_status():
    assert fw.is_resident(183) and not fw.is_resident(182)
    assert fw.is_resident(100, 400) and not fw.is_resident(80, 400)
    assert fw.expatriate_tax_status(120)["rate"] == 0.30


def test_sector_and_import_checks():
    assert r.sector_check("nuclear power plant")["status"] == "reserved"
    assert r.sector_check("Private insurance company")["status"] == "controlled"
    assert r.sector_check("pharmaceutical formulation plant")["status"] == "open"
    assert len(r.RESERVED) == 4 and len(r.CONTROLLED) == 22
    assert r.import_check("used electric vehicle")["status"] == "prohibited"
    assert r.import_check("API for tablets")["status"] != "prohibited"
    assert r.used_machinery_importable("plant_machinery", 10)["ok"]
    assert not r.used_machinery_importable("plant_machinery", 11)["ok"]
    assert not r.used_machinery_importable("electric_vehicle", 1)["ok"]
    assert r.ipo_valid_until() == dt.date(2029, 12, 31)


def test_competition_and_land():
    assert r.competition_penalty_cap(1_000_000_000)["max_penalty"] == 100_000_000
    assert r.competition_penalty_cap(1_000_000_000, cartel_profit=50_000_000)["max_penalty"] == 150_000_000
    a = r.agricultural_land_ceiling(1_500, 600)
    assert a["ceiling_decimals"] == 1_980 and not a["ok"] and a["excess"] == 120
    assert r.agricultural_land_ceiling(1_500, 600, exempt_use=True)["ok"]


def test_ownership_caps():
    assert r.bank_shareholding_check(10) == {"allowed": True, "needs_bb_approval": True}
    assert not r.bank_shareholding_check(10.5)["allowed"]
    assert not r.bank_shareholding_check(4)["needs_bb_approval"]
    assert r.finance_company_shareholding_check(15)["allowed"]
    assert not r.finance_company_shareholding_check(12, foreign_limit_pct=10)["allowed"]
    assert r.ownership_rule("telecom_access")["foreign_cap_pct"] == 85
    assert r.ownership_rule("shipping")["foreign_cap_exclusive"]  # foreign must be below 50%
    assert r.ownership_rule("pharmaceutical")["foreign_cap_pct"] == 100
