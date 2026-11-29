"""The intake contract for the annual company engine: one place that lists every field, its label in the Excel
workbook, its type and whether it is required. Used by the JSON validator, the Excel reader, the workbook builder
and docs/intake-collection.md.

An intake is a plain dict (the JSON form). The Excel workbook is read into the same dict.
"""
from datetime import date

from calc_common import load_csv, norm_ay


class IntakeError(Exception):
    """Raised with every missing or invalid field named, so the user can be asked once for all of them."""


# (key, workbook label, type, required, help). Types: text, ay, date, number, bool, category, sector.
COMPANY_FIELDS = [
    ("company_name", "Company name", "text", True, "Registered name as on the RJSC certificate"),
    ("tin", "TIN", "text", False, "12-digit e-TIN (checked for format only)"),
    ("assessment_year", "Assessment year (tax year)", "ay", True, "e.g. 2026-27 = income year 2025-26"),
    ("income_year_end", "Income year end date", "date", False, "usually 30 June; needed for the due date and advance-tax plan"),
    ("category", "Rate category", "category", True, "row of reference/corporate_rates_by_ay.csv"),
    ("turnover_sector", "Turnover-tax sector", "sector", False, "blank = from the category; see s.163(6)"),
    ("first_three_years_manufacturing", "Industrial undertaking in first 3 years of production", "bool", False, "0.2% turnover tax"),
    ("bank_transfer_compliant", "ALL transactions in the income year by bank transfer", "bool", False, "reduced company rate test"),
    ("filing_date", "Return filing date (actual or planned)", "date", False, "applies the filing-window rebate or charge"),
]
PL_FIELDS = [
    ("turnover", "Gross receipts (turnover)", "number", True, "all receipts for the s.163 turnover tax"),
    ("accounting_profit", "Accounting profit before tax", "number", True, "from the audited statements; negative for a loss"),
    ("accounting_depreciation", "Accounting depreciation charged", "number", False, "required when fixed assets are entered"),
]
EXPENSE_FIELDS = [
    ("entertainment", "Entertainment expense", "number", False, "s.55 cap"),
    ("promotion", "Promotional expense (not advertising)", "number", False, "s.55 cap"),
    ("overseas_travel", "Overseas travel expense", "number", False, "s.55 cap"),
    ("royalty_technical_fees", "Royalty, technical and licence fees", "number", False, "s.55 cap"),
    ("payments_total_excl_salary_rent_raw_materials", "Total payments other than salary, rent and raw materials", "number", False, "s.55 non-bank test"),
    ("payments_non_bank", "Of which paid outside banking channels", "number", False, "s.55 non-bank test"),
]
CREDIT_FIELDS = [
    ("source_tax_credit", "Tax deducted or collected at source (credit)", "number", False, "Part 7 certificates"),
    ("advance_tax_paid", "Advance tax paid (s.154-155 instalments)", "number", False, ""),
    ("turnover_tax_bf", "Excess turnover tax brought forward from last year", "number", False, "s.163(6)"),
    ("unabsorbed_depreciation_bf", "Unabsorbed depreciation brought forward", "number", False, "s.71 - collected, not applied [verify]"),
]
DIVIDEND_FIELDS = [
    ("post_tax_profit", "Post-tax net profit", "number", False, "listed companies: s.22"),
    ("cash_dividend", "Cash dividend declared", "number", False, "s.22-23"),
    ("stock_dividend", "Stock dividend declared", "number", False, "s.23"),
]
TOP_LEVEL = COMPANY_FIELDS + PL_FIELDS + CREDIT_FIELDS
SECTORS = ["other", "tobacco", "beverage", "mobile_operator", "nttn", "commission", "delivery_order",
           "money_exchange", "gold_jewellery", "govt_essentials"]


def categories():
    return sorted({r["category"] for r in load_csv("corporate_rates_by_ay.csv")})


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(intake):
    """Check the whole intake and raise one IntakeError naming every problem."""
    problems = []
    for key, label, typ, req, _ in TOP_LEVEL:
        v = intake.get(key)
        if v in (None, ""):
            if req:
                problems.append("missing %s (%s)" % (key, label))
            continue
        if typ == "number" and not _num(v):
            problems.append("%s must be a number" % key)
        elif typ == "ay":
            try:
                norm_ay(v)
            except ValueError as e:
                problems.append(str(e))
        elif typ == "date":
            try:
                date.fromisoformat(str(v)[:10])
            except ValueError:
                problems.append("%s must be a date like 2026-06-30" % key)
        elif typ == "category" and v not in categories():
            problems.append("category %r is not in reference/corporate_rates_by_ay.csv (%s)" % (v, ", ".join(categories())))
        elif typ == "sector" and v not in SECTORS:
            problems.append("turnover_sector %r must be one of %s" % (v, ", ".join(SECTORS)))
    if _num(intake.get("turnover")) and intake["turnover"] < 0:
        problems.append("turnover cannot be negative")
    tin = intake.get("tin")
    if tin and not (str(tin).isdigit() and len(str(tin)) == 12):
        problems.append("tin %r does not look like a 12-digit e-TIN" % tin)
    for blk in ("add_backs", "deductions"):
        for i, x in enumerate(intake.get(blk) or [], 1):
            if not _num(x.get("amount")):
                problems.append("%s row %d: amount must be a number" % (blk, i))
    if intake.get("fixed_assets") and not _num(intake.get("accounting_depreciation")):
        problems.append("missing accounting_depreciation (needed to replace book depreciation with the tax allowance)")
    for key, _, _, _, _ in EXPENSE_FIELDS:
        v = (intake.get("expenses") or {}).get(key)
        if v not in (None, "") and not _num(v):
            problems.append("expenses.%s must be a number" % key)
    for i, l in enumerate(intake.get("losses_brought_forward") or [], 1):
        if not _num(l.get("amount")) or not l.get("assessment_year"):
            problems.append("losses_brought_forward row %d needs assessment_year and amount" % i)
    if problems:
        raise IntakeError("; ".join(problems))
    return True
