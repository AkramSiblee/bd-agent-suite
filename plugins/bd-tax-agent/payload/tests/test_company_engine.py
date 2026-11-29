import json
import os

from bd_annual.engine import IntakeError, compute
import importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sample():
    return json.load(open(os.path.join(ROOT, "templates", "company_intake_example.json")))


def test_sample():
    r = compute(_sample())
    assert r["taxable_income"] == 39_500_000 and r["normal_tax"] == 9_875_000
    assert r["credits"] == 7_500_000 and r["balance_payable"] == 2_375_000
    assert r["income_year"] == "2025-26"


def test_missing_field():
    d = _sample()
    del d["turnover"]
    try:
        compute(d)
    except IntakeError as ex:
        assert "turnover" in str(ex)
        return
    raise AssertionError("expected IntakeError")


def test_loss_year_flag():
    d = _sample()
    d["accounting_profit"] = -5_000_000
    d["add_backs"], d["deductions"] = [], []
    r = compute(d)
    assert r["normal_tax"] == 0 and r["turnover_tax_governs"]
    assert any("Loss year" in f for f in r["flags"])


def test_number_check():
    spec = importlib.util.spec_from_file_location("cca", os.path.join(ROOT, "tools", "calc_company_annual.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    r = compute(_sample())
    assert m.check_recommendations("Tax is BDT 9,875,000 on 39,500,000.", r) == []
    assert m.check_recommendations("Tax is BDT 9,999,999.", r) == ["9,999,999"]
