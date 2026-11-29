"""Annual company income-tax engine (Bangladesh). Company/AOP/firm/cooperative only.

Reads an intake JSON, validates it, computes taxable income, selects the rate, applies the
turnover-tax floor and credits, and returns flags. Never prints from here: the CLI does that.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from calc_common import income_year_for, load_rates, norm_ay, regime_for, round2  # noqa: E402
from calc_corporate import company_tax, rate_row  # noqa: E402

REQUIRED = ["company_name", "assessment_year", "category", "turnover", "accounting_profit"]
OPTIONAL_NUM = ["source_tax_credit", "advance_tax_paid"]


class IntakeError(Exception):
    pass


def company_due_date(income_year_end):
    """15th day of the 9th month after the income year ends (ITA s.170(2) as substituted by FA 2026) [V];
    e.g. 30 Jun 2026 -> 15 Mar 2027. (The '15 September if earlier' limb is not modelled [verify].)"""
    m = income_year_end.month + 9
    y = income_year_end.year + (m - 1) // 12
    return date(y, (m - 1) % 12 + 1, 15)


def filing_adjustment(tax, income_year_end, filing_date):
    """Company filing window [V]: filed at least 2 months before the due date -> rebate 5% capped at BDT 25,000;
    after the due date (within the tax year) -> additional 2%, minimum BDT 25,000. Returns (kind, amount, due)."""
    rule = load_rates()["filing_windows_individual"]["non_individual"]
    due = company_due_date(income_year_end)
    early_m = due.month - 2
    early = date(due.year + (early_m - 1) // 12, (early_m - 1) % 12 + 1, due.day)
    if filing_date <= early:
        return "rebate", -round2(min(tax * rule["early_2_months_before"]["pct"], rule["early_2_months_before"]["cap"])), due
    if filing_date > due:
        return "additional", round2(max(tax * rule["after_due_date_within_tax_year"]["pct"], rule["after_due_date_within_tax_year"]["min"])), due
    return "none", 0.0, due


def validate(intake):
    missing = [k for k in REQUIRED if intake.get(k) in (None, "")]
    if missing:
        raise IntakeError("Missing required intake field(s): " + ", ".join(missing))
    for k in ("turnover", "accounting_profit"):
        if not isinstance(intake[k], (int, float)):
            raise IntakeError("Field %s must be a number" % k)
    if intake["turnover"] < 0:
        raise IntakeError("turnover cannot be negative")
    norm_ay(intake["assessment_year"])
    return True


def compute(intake):
    validate(intake)
    ay = norm_ay(intake["assessment_year"])
    flags = []
    if regime_for(ay) != "ITA2023":
        raise IntakeError("AY %s is governed by the Income Tax Ordinance 1984; this engine covers ITA 2023 years only" % ay)
    add_backs = sum(x["amount"] for x in intake.get("add_backs", []))
    deductions = sum(x["amount"] for x in intake.get("deductions", []))
    taxable = round2(intake["accounting_profit"] + add_backs - deductions)
    bank_ok = bool(intake.get("bank_transfer_compliant", False))
    res = company_tax(intake["category"], ay, taxable, intake["turnover"], bank_ok,
                      intake.get("source_tax_credit", 0.0), intake.get("advance_tax_paid", 0.0))
    row = rate_row(intake["category"], ay)
    res.update({"company_name": intake["company_name"], "income_year": income_year_for(ay),
                "accounting_profit": intake["accounting_profit"], "add_backs": round2(add_backs),
                "deductions": round2(deductions), "taxable_income": taxable,
                "turnover": intake["turnover"], "rate_tag": row["tag"], "rate_source": row["source"]})
    if taxable < 0:
        flags.append("Loss year: normal tax is nil; turnover-tax exposure remains. Loss carry-forward is not modelled [verify].")
    if res["turnover_tax_governs"]:
        flags.append("Turnover tax exceeds normal tax: the excess (BDT %s) can be set against tax on other heads or carried forward/back (NBR Paripatra 2026-27 example 28) [V]." % format(res.get("excess_turnover_tax_carried_forward", 0), ",.2f"))
    res["potential_bank_transfer_saving"] = round2(max(taxable, 0.0) * (float(row["rate_standard"]) - float(row["rate_bank_transfer"])))
    res.setdefault("filing_adjustment", 0.0)
    if row["rate_bank_transfer"] != row["rate_standard"] and not bank_ok:
        note = (" – but turnover tax governs this year, so the cash saving would be nil" if res["turnover_tax_governs"] else "")
        flags.append("The lower bank-transfer rate is available only if ALL types of transactions in the income year are made by bank transfer (Finance Act 2026 Sch.2 Part 1) [V]; meeting it would cut normal tax by BDT %s%s." % (format(res["potential_bank_transfer_saving"], ",.2f"), note))
    if intake["category"] == "tobacco":
        flags.append("Tobacco: 2.5% surcharge on tobacco-manufacturing income (FA 2026 Sch.2 Anuchhed-kha) [V] is not added here – compute it separately.")
    if intake.get("advance_tax_paid", 0) == 0 and taxable > 1_000_000:
        flags.append("Total income above BDT 10 lakh: advance tax is payable in 4 instalments (15 Sep, 15 Dec, 15 Mar, 15 Jun) under ITA s.154-155 (threshold raised from 6 lakh by FA 2026) [V]; none shown paid.")
    if intake.get("category") in ("listed_ge10pct_float", "listed_lt10pct_float"):
        flags.append("Listed-company rate depends on the IPO float and listing status at year-end [verify].")
    if intake.get("filing_date") and intake.get("income_year_end"):
        kind, adj, due = filing_adjustment(res["liability"], date.fromisoformat(intake["income_year_end"]),
                                           date.fromisoformat(intake["filing_date"]))
        res.update({"due_date": due.isoformat(), "filing_adjustment_kind": kind, "filing_adjustment": adj,
                    "balance_payable": round2(max(res["balance_payable"] + adj, 0.0))})
    elif intake.get("income_year_end"):
        due = company_due_date(date.fromisoformat(intake["income_year_end"]))
        res["due_date"] = due.isoformat()
        flags.append("Return due %s; filing at least 2 months earlier earns a 5%% rebate (max BDT 25,000); filing late adds 2%% (min BDT 25,000) [V]. Add filing_date to the intake to apply it." % due.isoformat())
    res["flags"] = flags
    res["tag"] = "[V] rates, turnover tax and filing window; computation conventions as flagged"
    return res
