"""Annual company income-tax engine (Bangladesh). Company / AOP / firm / cooperative only.

Order of the computation (docs/tax-calculation.md has the detail and the law for each step):
  1. accounting profit + manual add-backs - manual deductions
  2. book depreciation replaced by the Third Schedule allowance (when a fixed-asset schedule is given)
  3. automatic s.55 disallowances (entertainment, promotion, overseas travel, royalty, perquisites, non-bank payments)
  4. s.70 brought-forward business losses (6 years, oldest first)
  5. company rate (bank-transfer test) vs s.163(6) turnover tax; excess turnover tax brought forward
  6. tobacco 2.5% surcharge; listed-company ss.22-23 distribution taxes
  7. credits (source tax, advance tax), filing-window rebate or charge, advance-tax plan for next year
Reads an intake dict, never prints: the CLI does that.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from calc_common import income_year_for, load_rates, norm_ay, regime_for, round2  # noqa: E402
from calc_corporate import company_tax, rate_row  # noqa: E402

from bd_annual.calc.advance_tax import instalment_plan  # noqa: E402
from bd_annual.calc.depreciation import DepreciationError, compute_depreciation  # noqa: E402
from bd_annual.calc.disallowances import compute_disallowances  # noqa: E402
from bd_annual.calc.distributions import compute_distribution_taxes  # noqa: E402
from bd_annual.calc.losses import compute_loss_setoff  # noqa: E402
from bd_annual.intake.schema import IntakeError, validate as _validate  # noqa: E402

TOBACCO_SURCHARGE = 0.025


def _fmt(x):
    return format(x, ",.2f")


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
    return _validate(intake)


def compute(intake):
    validate(intake)
    ay = norm_ay(intake["assessment_year"])
    if regime_for(ay) != "ITA2023":
        raise IntakeError("AY %s is governed by the Income Tax Ordinance 1984; this engine covers ITA 2023 years only" % ay)
    flags = []
    cat = intake["category"]
    turnover = float(intake["turnover"])

    # 1. manual adjustments
    add_backs = round2(sum(x["amount"] for x in intake.get("add_backs", [])))
    deductions = round2(sum(x["amount"] for x in intake.get("deductions", [])))
    profit = intake["accounting_profit"] + add_backs - deductions

    # 2. depreciation
    try:
        dep = compute_depreciation(intake.get("fixed_assets"), ay)
    except (DepreciationError, ValueError) as e:
        raise IntakeError(str(e))
    book_dep = float(intake.get("accounting_depreciation") or 0.0) if intake.get("fixed_assets") else 0.0
    profit += book_dep - dep["total_allowance"]
    flags += dep["flags"]
    profit = round2(profit)

    # 3. s.55 disallowances
    try:
        dis = compute_disallowances(intake.get("expenses"), ay, turnover, profit)
    except ValueError as e:
        raise IntakeError(str(e))
    flags += dis["flags"]
    income_before_losses = round2(profit + dis["total_disallowed"])

    # 4. losses
    try:
        loss = compute_loss_setoff(intake.get("losses_brought_forward"), ay, income_before_losses)
    except ValueError as e:
        raise IntakeError(str(e))
    flags += loss["flags"]
    taxable = round2(income_before_losses - loss["used"])
    if intake.get("unabsorbed_depreciation_bf"):
        flags.append("Unabsorbed depreciation brought forward BDT %s is recorded but not set off: s.71 is not yet modelled [verify]."
                     % _fmt(float(intake["unabsorbed_depreciation_bf"])))

    # 5. company tax vs turnover tax
    bank_ok = bool(intake.get("bank_transfer_compliant", False))
    try:
        rate_row(cat, ay)
    except ValueError as e:
        raise IntakeError(str(e) + " - check the category for this year in reference/corporate_rates_by_ay.csv")
    res = company_tax(cat, ay, taxable, turnover, bank_ok, intake.get("source_tax_credit", 0.0),
                      intake.get("advance_tax_paid", 0.0), sector=intake.get("turnover_sector"),
                      first_three_years_manufacturing=bool(intake.get("first_three_years_manufacturing")))
    row = rate_row(cat, ay)
    tt_bf = float(intake.get("turnover_tax_bf") or 0.0)
    tt_bf_used = round2(min(tt_bf, max(res["normal_tax"] - res["turnover_tax"], 0.0)))
    if tt_bf:
        flags.append("Excess turnover tax brought forward BDT %s: BDT %s adjusted this year, limited so that tax does not fall below "
                     "this year's turnover tax (s.163(6)) [verify convention]; BDT %s still to carry forward."
                     % (_fmt(tt_bf), _fmt(tt_bf_used), _fmt(tt_bf - tt_bf_used)))
    income_tax = round2(res["liability"] - tt_bf_used)

    # 6. surcharge and distribution taxes
    surcharge = round2(max(taxable, 0.0) * TOBACCO_SURCHARGE) if cat == "tobacco" else 0.0
    if surcharge:
        flags.append("Tobacco: 2.5%% surcharge on tobacco-manufacturing income BDT %s (FA 2026 Sch.2) [V]; the whole taxable income is "
                     "treated as tobacco income - split it if the company has other income [verify]." % _fmt(surcharge))
    dist = compute_distribution_taxes(cat, ay, intake.get("dividends"))
    flags += dist["flags"]
    total_tax = round2(income_tax + surcharge + dist["retained_earnings_tax"] + dist["stock_dividend_tax"])

    credits = res["credits"]
    bal = round2(total_tax - credits)
    res.update({
        "company_name": intake["company_name"], "income_year": income_year_for(ay),
        "accounting_profit": intake["accounting_profit"], "add_backs": add_backs, "deductions": deductions,
        "accounting_depreciation": round2(book_dep), "tax_depreciation": dep["total_allowance"],
        "s55_disallowed": dis["total_disallowed"], "income_before_losses": income_before_losses,
        "losses_set_off": loss["used"], "losses_carried_forward": loss["carried_forward_total"],
        "taxable_income": taxable, "turnover": turnover, "rate_tag": row["tag"], "rate_source": row["source"],
        "turnover_tax_bf_used": tt_bf_used, "turnover_tax_cf": round2(res["excess_turnover_tax_carried_forward"] + tt_bf - tt_bf_used),
        "income_tax": income_tax, "tobacco_surcharge": surcharge,
        "retained_earnings_tax": dist["retained_earnings_tax"], "stock_dividend_tax": dist["stock_dividend_tax"],
        "total_tax": total_tax,
        "balance_payable": bal if bal > 0 else 0.0, "refund_or_carry_forward": round2(-bal) if bal < 0 else 0.0,
        "depreciation_schedule": dep["rows"], "disallowance_items": dis["items"], "loss_schedule": loss["rows"],
        "limits_source": dis["limits_source"],
    })
    if taxable <= 0:
        flags.insert(0, "Loss year: normal tax is nil; turnover-tax exposure remains (s.163(6)) [V].")
    if res["turnover_tax_governs"]:
        flags.append("Turnover tax exceeds normal tax: the excess (BDT %s) can be set against tax on other heads or carried "
                     "forward/back (NBR Paripatra 2026-27 example 28) [V]." % _fmt(res.get("excess_turnover_tax_carried_forward", 0)))
    res["potential_bank_transfer_saving"] = round2(max(taxable, 0.0) * (float(row["rate_standard"]) - float(row["rate_bank_transfer"])))
    res.setdefault("filing_adjustment", 0.0)
    if row["rate_bank_transfer"] != row["rate_standard"] and not bank_ok:
        note = (" - but turnover tax governs this year, so the cash saving would be nil" if res["turnover_tax_governs"] else "")
        flags.append("The lower bank-transfer rate is available only if ALL types of transactions in the income year are made by bank "
                     "transfer (Finance Act 2026 Sch.2 Part 1) [V]; meeting it would cut normal tax by BDT %s%s."
                     % (_fmt(res["potential_bank_transfer_saving"]), note))
    if intake.get("advance_tax_paid", 0) == 0 and taxable > 1_000_000:
        flags.append("Total income above BDT 10 lakh: advance tax is payable in 4 instalments (15 Sep, 15 Dec, 15 Mar, 15 Jun) under "
                     "ITA s.154-155 (threshold raised from 6 lakh by FA 2026) [V]; none shown paid.")
    if cat in ("listed_ge10pct_float", "listed_lt10pct_float"):
        flags.append("Listed-company rate depends on the IPO float and listing status at year-end [verify].")
        if not intake.get("dividends"):
            flags.append("Listed company: enter the dividends block (post-tax profit, cash and stock dividend) to test ss.22-23 [V].")

    # 7. filing window and next year's advance tax
    iye = date.fromisoformat(intake["income_year_end"][:10]) if intake.get("income_year_end") else None
    if iye and intake.get("filing_date"):
        kind, adj, due = filing_adjustment(income_tax, iye, date.fromisoformat(intake["filing_date"][:10]))
        res.update({"due_date": due.isoformat(), "filing_adjustment_kind": kind, "filing_adjustment": adj,
                    "balance_payable": 0.0, "refund_or_carry_forward": 0.0})
        net = round2(total_tax + adj - credits)  # the rebate or charge nets against a refund too
        res["balance_payable" if net > 0 else "refund_or_carry_forward"] = abs(net)
    elif iye:
        due = company_due_date(iye)
        res["due_date"] = due.isoformat()
        flags.append("Return due %s; filing at least 2 months earlier earns a 5%% rebate (max BDT 25,000); filing late adds 2%% "
                     "(min BDT 25,000) [V]. Add filing_date to the intake to apply it." % due.isoformat())
    if iye:
        plan = instalment_plan(taxable, income_tax, float(intake.get("source_tax_credit") or 0.0), iye)
        res["advance_tax_plan"] = plan
        res["advance_tax_next_year"] = plan["estimate"]
        if plan["required"]:
            flags.append("Advance tax for the next income year: estimate BDT %s in 4 instalments from %s (s.155) [V]; the estimate "
                         "uses this year's tax less this year's source tax [verify convention]."
                         % (_fmt(plan["estimate"]), plan["instalments"][0]["due"]))
            today = date.fromisoformat(intake["as_of"][:10]) if intake.get("as_of") else date.today()
            past = [i["due"] for i in plan["instalments"] if date.fromisoformat(i["due"]) < today]
            if past:
                flags.append("Advance-tax instalment(s) due %s are already past at %s: unpaid instalments roll into the next one "
                             "(s.155) and a missed instalment makes the company an assessee in default (s.157); interest under "
                             "s.162 [V]. Confirm what was paid." % (", ".join(past), today.isoformat()))
    res["flags"] = flags
    res["tag"] = "[V] rates, turnover tax, depreciation rates, s.55 limits and filing window; conventions as flagged [verify]"
    return res
