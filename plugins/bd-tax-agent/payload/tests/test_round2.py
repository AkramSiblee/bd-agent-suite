import json
import os
import sys

import calc_vat as v

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from bd_annual.engine import company_due_date, compute  # noqa: E402
from datetime import date  # noqa: E402

TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "templates", "company_intake_example.json")


def test_trader_stage_vat():
    assert v.trader_stage_vat(1_000_000) == 75_000
    assert v.trader_stage_vat(1_000_000, "medicine") == 30_000
    assert v.trader_stage_vat(1_000_000, "fuel") == 20_000


def test_company_due_date():
    assert company_due_date(date(2026, 6, 30)) == date(2027, 3, 15)
    assert company_due_date(date(2026, 12, 31)) == date(2027, 9, 15)


def test_company_filing_window():
    intake = json.load(open(TEMPLATE, encoding="utf-8"))
    early = compute(dict(intake, filing_date="2027-01-10"))
    assert early["filing_adjustment"] == -25_000 and early["balance_payable"] == 2_350_000
    late = compute(dict(intake, filing_date="2027-04-01"))
    assert late["filing_adjustment"] == 197_500 and late["balance_payable"] == 2_572_500
