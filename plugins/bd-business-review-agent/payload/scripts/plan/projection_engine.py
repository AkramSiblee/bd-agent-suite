"""Plan module (3) -- deterministic projection engine.

Reads one Plan input workbook (tabs 00_Plan_Setup ... 04_Seasonality, see packs/<pack>/reference.md and
scripts/plan/make_plan_template.py), an industry pack (packs/<pack>/pack.json) and the Bangladesh tax table,
then writes:
  <client>/Output/<engagement>/3_Plan/<engagement>_Plan_Model_<CCY>.xlsx   formula-driven model
  <client>/Output/<engagement>/_handoff/assumptions.json                  assumptions register
  <client>/Output/<engagement>/_handoff/projection.json                   all scenarios, monthly + annual
  <client>/Output/<engagement>/_handoff/manifest.json                     run record (appended)

One definition drives both outputs: every model line is an expression (e.g. "revenue * product_cost_pct").
The same expression is evaluated in Python (projection.json) and rendered as an Excel formula (workbook),
so the two cannot drift. verify_plan.py proves it by recalculating the workbook in Excel and comparing.

    python scripts/plan/projection_engine.py --input <Plan_Input.xlsx> [--engagement 2027-Plan] [--client X]
                                             [--outputs <dir>] [--as-of 2026-11-19]
Exit: 0 = all checks PASS; 1 = a FAIL (balance sheet, cash, register); 2 = bad input.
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
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import datetime as dt
import json
import os
import re
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "qa"))
import brlib  # noqa: E402
import tax_tables  # noqa: E402

MODULE, VERSION = "Plan", "1.0"
SCENARIOS = ["Base", "Downside", "Upside"]
FUNCS = {"MIN", "MAX", "IF", "ABS", "SAFEDIV", "SUMLAST"}

# ----------------------------------------------------------------------------------------------- core lines
# Engine-owned drivers (every pack gets these). Values come from the 03_Assumptions tab like pack drivers.
CORE_DRIVERS = {
    "dso_days":       {"label": "Receivable days (DSO), on revenue", "unit": "days", "fmt": "ratio"},
    "dio_days":       {"label": "Inventory days (DIO), on product cost", "unit": "days", "fmt": "ratio"},
    "dpo_days":       {"label": "Payable days (DPO), on product cost", "unit": "days", "fmt": "ratio"},
    "prepaid":        {"label": "Prepaid expenses (balance)", "unit": "CCY", "fmt": "money"},
    "term_amort":     {"label": "Term loan scheduled principal per month", "unit": "CCY", "fmt": "money"},
    "term_rate":      {"label": "Term loan interest rate (annual)", "unit": "rate", "fmt": "pct"},
    "revolver_rate":  {"label": "Revolver interest rate (annual)", "unit": "rate", "fmt": "pct"},
    "cash_rate":      {"label": "Interest earned on cash (annual)", "unit": "rate", "fmt": "pct"},
    "dividends":      {"label": "Dividends paid", "unit": "CCY", "fmt": "money"},
    "equity_issued":  {"label": "New share capital issued", "unit": "CCY", "fmt": "money"},
    # optional (default 0 when the input has no rows for them)
    "term_draw":      {"label": "Term loan drawn", "unit": "CCY", "fmt": "money", "default": 0},
    "deferred_days":  {"label": "Deferred revenue days (on the pack's deferred-revenue base)", "unit": "days",
                       "fmt": "ratio", "default": 0},
}
# Engine-generated drivers (calendar and tax table) -- written to the register with source ENGINE / TAX-TABLE.
GEN_DRIVERS = {
    "corp_rate":        {"label": "Corporate income-tax rate for the company category (tax table)", "fmt": "pct"},
    "tot_rate":         {"label": "Turnover tax rate on gross receipts (tax table)", "fmt": "pct"},
    "wppf_rate":        {"label": "Workers' Profit Participation Fund rate (tax table; 0 if not applicable)", "fmt": "pct"},
    "exempt_share":     {"label": "Share of income exempt from tax (setup, or a pack exemption from the tax table)", "fmt": "pct"},
    "is_fy_start":      {"label": "First month of the income year flag", "fmt": "count"},
    "is_wppf_pay":      {"label": "WPPF payment month flag (9th month after the year-end)", "fmt": "count"},
    "is_quarter_end":   {"label": "Quarter-end flag", "fmt": "count"},
    "is_fy_end":        {"label": "Fiscal year-end flag", "fmt": "count"},
    "months_elapsed":   {"label": "Months since start", "fmt": "count"},
    "fy":               {"label": "Fiscal year", "fmt": "year"},
}
OPENING_KEYS = ("cash", "ar", "inventory", "prepaid", "ap", "tax_payable", "wppf_payable", "term_loan", "revolver",
                "share_capital", "retained_earnings", "deferred_tax", "loss_pool", "tot_credit", "deferred_rev",
                "other_recv", "retention", "land")
# Company categories and turnover-tax categories accepted on 00_Plan_Setup (keys of the tax table).
DEFAULT_CATEGORY, DEFAULT_TOT = "non_listed_company", "general"


def yes(v, default=False):
    if v in (None, ""):
        return default
    return str(v).strip().lower() in ("yes", "true", "1", "y")


def core_lines(classes):
    """Statement mechanics shared by every pack. Order matters (dependencies first)."""
    L = []

    def add(name, label, expr, section, kind="flow", fmt="money", bold=False, opening=None):
        L.append({"name": name, "label": label, "expr": expr, "section": section, "kind": kind, "fmt": fmt,
                  "bold": bold, "opening": opening, "core": True})

    add("gross_profit", "Gross profit", "revenue - cogs", "Income statement", bold=True)
    add("ebitda", "EBITDA", "gross_profit - opex", "Income statement", bold=True)
    # capex, book depreciation and tax depreciation (Third Schedule) per class
    for c in classes:
        add(f"capex_{c}", f"Capex, class {c}", f"capex_expr_{c}", "Capex & tax depreciation")
        add(f"assist_{c}", f"Government grant / assistance, class {c}", f"assist_expr_{c}", "Capex & tax depreciation")
        add(f"addition_{c}", f"Additions to class {c} (capex less assistance)", f"capex_{c} - assist_{c}",
            "Capex & tax depreciation")
    add("capex_total", "Capex, total", " + ".join(f"capex_{c}" for c in classes), "Capex & tax depreciation", bold=True)
    add("assist_total", "Government grants / assistance earned", " + ".join(f"assist_{c}" for c in classes),
        "Capex & tax depreciation")
    for c in classes:
        add(f"gross_{c}", f"Gross cost, class {c}", f"gross_{c}[-1] + addition_{c}", "Capex & tax depreciation", "balance",
            opening=f"gross_{c}")
        add(f"dep_{c}", f"Book depreciation, class {c}",
            f"MIN(nbv_{c}[-1] + addition_{c}, (gross_{c}[-1] + addition_{c} / 2) / book_life_{c} / ppy)",
            "Capex & tax depreciation")
        add(f"nbv_{c}", f"Net book value, class {c}", f"nbv_{c}[-1] + addition_{c} - dep_{c}", "Capex & tax depreciation",
            "balance", opening=f"nbv_{c}")
        # Accelerated depreciation (acc_<c> = 1 when the class is on it): additions get year1 (60%) of cost in the
        # month they are made and year2 (40%) spread over the next income year; they never enter the normal pool.
        # accytd = this income year's accelerated additions; accprev = last income year's (claimed at year2 / ppy).
        add(f"accytd_{c}", f"Accelerated additions this income year, class {c}",
            f"IF(is_fy_start, 0, accytd_{c}[-1]) + addition_{c} * acc_{c}", "Capex & tax depreciation", "balance",
            opening=f"accytd_{c}")
        add(f"accprev_{c}", f"Accelerated additions last income year, class {c}",
            f"IF(is_fy_start, accytd_{c}[-1], accprev_{c}[-1])", "Capex & tax depreciation", "balance",
            opening=f"accprev_{c}")
        # normal pool: reducing balance on the written-down value; straight-line classes (software, R&D,
        # pre-commencement) on cost
        add(f"taxdepn_{c}", f"Tax depreciation, normal allowance, class {c}",
            f"IF(dep_sl_{c}, MIN(wdvn_{c}[-1] + addition_{c}, (gross_{c}[-1] + addition_{c}) * dep_rate_{c} / ppy), "
            f"dep_rate_{c} / ppy * wdvn_{c}[-1] + addition_{c} * (1 - acc_{c}) * dep_rate_{c} * dep_first_year_factor / ppy)",
            "Capex & tax depreciation")
        add(f"taxdep_{c}", f"Tax depreciation claimed, class {c}",
            f"taxdepn_{c} + acc_{c} * (addition_{c} * acc_y1 + accprev_{c} * acc_y2 / ppy)", "Capex & tax depreciation")
        add(f"wdvn_{c}", f"Tax written-down value, normal pool, class {c}",
            f"wdvn_{c}[-1] + addition_{c} * (1 - acc_{c}) - taxdepn_{c}", "Capex & tax depreciation", "balance",
            opening=f"wdvn_{c}")
        add(f"wdv_{c}", f"Tax written-down value, class {c}", f"wdv_{c}[-1] + addition_{c} - taxdep_{c}",
            "Capex & tax depreciation", "balance", opening=f"wdv_{c}")
    add("depreciation", "Depreciation (book)", " + ".join(f"dep_{c}" for c in classes), "Income statement")
    add("taxdep_total", "Tax depreciation (Third Schedule)", " + ".join(f"taxdep_{c}" for c in classes),
        "Capex & tax depreciation")
    add("ppe_net", "Property and equipment, net", " + ".join(f"nbv_{c}" for c in classes), "Balance sheet", "balance",
        opening="ppe_net")
    add("wdv_total", "Tax written-down value, all classes", " + ".join(f"wdv_{c}" for c in classes),
        "Capex & tax depreciation", "balance", opening="wdv_total")
    add("ebit", "Operating income (EBIT)", "ebitda - depreciation", "Income statement", bold=True)
    add("interest_term", "Interest, term loan", "term_loan[-1] * term_rate / ppy", "Income statement")
    add("interest_revolver", "Interest, revolver", "revolver[-1] * revolver_rate / ppy", "Income statement")
    add("interest_exp", "Interest expense", "interest_term + interest_revolver", "Income statement")
    add("interest_inc", "Interest income", "MAX(0, cash[-1]) * cash_rate / ppy", "Income statement")
    add("pretax_pre_wppf", "Profit before WPPF and tax", "ebit - interest_exp + interest_inc", "Income statement")
    # Workers' Profit Participation Fund: 5% of the income year's profit before WPPF and tax (year-to-date true-up)
    add("pbw_ytd", "Profit before WPPF and tax, income year to date",
        "IF(is_fy_start, 0, pbw_ytd[-1]) + pretax_pre_wppf", "WPPF", "balance")
    add("wppf_ytd", "WPPF on year-to-date profit", "wppf_rate * MAX(0, pbw_ytd)", "WPPF", "balance")
    add("wppf", "Workers' Profit Participation Fund", "wppf_ytd - IF(is_fy_start, 0, wppf_ytd[-1])", "Income statement")
    add("pretax", "Income before tax", "pretax_pre_wppf - wppf", "Income statement", bold=True)
    # Bangladesh income tax: book-to-tax, loss pool, then the higher of regular tax and turnover tax for the income
    # year (year-to-date true-up), with excess turnover tax carried forward as a credit against later regular tax
    add("tax_base_pre", "Taxable income before losses", "pretax + depreciation - taxdep_total", "Tax")
    # income tax is assessed on the whole income year: losses inside the year net off before any carry-forward
    add("base_ytd", "Taxable income before losses, income year to date",
        "IF(is_fy_start, 0, base_ytd[-1]) + tax_base_pre", "Tax", "balance")
    add("loss_open", "Business losses brought forward at the start of the income year",
        "IF(is_fy_start, loss_pool[-1], loss_open[-1])", "Tax", "balance", opening="loss_pool")
    add("loss_used_ytd", "Losses brought forward applied, income year to date",
        "MIN(loss_open, MAX(0, base_ytd))", "Tax", "balance")
    add("loss_used", "Business losses brought forward, applied",
        "loss_used_ytd - IF(is_fy_start, 0, loss_used_ytd[-1])", "Tax")
    add("loss_pool", "Business loss pool (6-year carry-forward; final at the income-year end)",
        "loss_open - loss_used_ytd + MAX(0, 0 - base_ytd)", "Tax", "balance", opening="loss_pool")
    add("taxable_ytd", "Taxable income, income year to date", "MAX(0, base_ytd) - loss_used_ytd", "Tax", "balance")
    add("taxable", "Taxable income", "taxable_ytd - IF(is_fy_start, 0, taxable_ytd[-1])", "Tax")
    add("regular_tax", "Regular tax (taxable income x corporate rate, after exempt share)",
        "corp_rate * taxable * (1 - exempt_share)", "Tax")
    add("turnover_tax", "Turnover tax (gross receipts x turnover rate, relieved for the exempt share)",
        "tot_rate * revenue * (1 - exempt_share)", "Tax")
    add("reg_ytd", "Regular tax, income year to date", "IF(is_fy_start, 0, reg_ytd[-1]) + regular_tax", "Tax", "balance")
    add("tot_ytd", "Turnover tax, income year to date", "IF(is_fy_start, 0, tot_ytd[-1]) + turnover_tax", "Tax", "balance")
    add("tot_credit_open", "Turnover tax credit available at the start of the income year",
        "IF(is_fy_start, tot_credit[-1], tot_credit_open[-1])", "Tax", "balance", opening="tot_credit")
    add("tax_due_ytd", "Tax payable for the income year to date (higher of regular, after credit, and turnover)",
        "MAX(tot_ytd, reg_ytd - tot_credit_open)", "Tax", "balance")
    add("tot_credit", "Turnover tax credit carried forward",
        "tot_credit_open - MAX(0, MIN(tot_credit_open, reg_ytd - tot_ytd)) + MAX(0, tot_ytd - reg_ytd)", "Tax",
        "balance", opening="tot_credit")
    add("current_tax", "Current income tax", "tax_due_ytd - IF(is_fy_start, 0, tax_due_ytd[-1])", "Tax")
    add("deferred_tax", "Deferred tax liability",
        "IF(tax_method_deferred, corp_rate * (1 - exempt_share) * (ppe_net - wdv_total), 0)", "Balance sheet", "balance",
        opening="deferred_tax")
    add("deferred_tax_exp", "Deferred tax expense", "deferred_tax - deferred_tax[-1]", "Tax")
    add("income_tax", "Income tax expense", "current_tax + deferred_tax_exp", "Income statement")
    add("net_income", "Net income", "pretax - income_tax", "Income statement", bold=True)
    # working capital
    add("ar", "Accounts receivable", f"{{ar_base}} * dso_days / days_per_period", "Balance sheet", "balance", opening="ar")
    add("inventory", "Inventory", f"{{inventory_base}} * dio_days / days_per_period", "Balance sheet", "balance",
        opening="inventory")
    add("prepaid_bal", "Prepaid expenses", "prepaid", "Balance sheet", "balance", opening="prepaid")
    add("ap", "Accounts payable", f"{{ap_base}} * dpo_days / days_per_period", "Balance sheet", "balance", opening="ap")
    add("deferred_rev", "Deferred revenue / contract liabilities", "{deferred_rev_expr}", "Balance sheet",
        "balance", opening="deferred_rev")
    add("retention", "Retention / holdback receivable", "retention[-1] + {retention_in} - {retention_out}", "Balance sheet",
        "balance", opening="retention")
    add("land_purchased", "Land purchased", "{land_in}", "Capex & tax depreciation")
    add("land", "Land (not depreciated)", "land[-1] + land_purchased", "Balance sheet", "balance", opening="land")
    add("recv_collected", "Assistance / ITCs collected", "{recv_out}", "Cash flow")
    add("other_recv", "Other receivables (assistance / ITCs)", "other_recv[-1] + assist_total - recv_collected",
        "Balance sheet", "balance", opening="other_recv")
    add("tax_payable", "Income tax payable", "current_tax", "Balance sheet", "balance", opening="tax_payable")
    add("cash_taxes", "Income tax paid", "tax_payable[-1]", "Cash flow")
    # WPPF accrued during the income year is paid in the 9th month after the year-end (Labour Act 2006)
    add("wppf_prior_ye", "WPPF payable at the last year-end, not yet paid",
        "IF(is_fy_start, wppf_payable[-1], wppf_prior_ye[-1]) - wppf_paid[-1]", "WPPF", "balance", opening="wppf_payable")
    add("wppf_paid", "WPPF paid", "IF(is_wppf_pay, wppf_prior_ye, 0)", "Cash flow")
    add("wppf_payable", "WPPF payable", "wppf_payable[-1] + wppf - wppf_paid", "Balance sheet", "balance",
        opening="wppf_payable")
    # cash flow and debt
    add("cfo", "Cash from operations",
        "net_income + depreciation + deferred_tax_exp - (ar - ar[-1]) - (inventory - inventory[-1]) "
        "- (prepaid_bal - prepaid_bal[-1]) + (ap - ap[-1]) + (tax_payable - tax_payable[-1]) "
        "+ (wppf_payable - wppf_payable[-1]) "
        "+ (deferred_rev - deferred_rev[-1]) - (retention - retention[-1])", "Cash flow", bold=True)
    add("cfi", "Cash from investing (capex and land, less assistance / ITCs collected)",
        "0 - capex_total - land_purchased + recv_collected",
        "Cash flow", bold=True)
    add("fcf", "Free cash flow", "cfo + cfi", "Cash flow", bold=True)
    add("term_repay", "Term loan principal repaid", "MIN(term_loan[-1], term_amort)", "Debt")
    add("term_loan", "Term loan", "term_loan[-1] - term_repay + term_draw", "Balance sheet", "balance", opening="term_loan")
    add("cash_pre", "Cash before revolver", "cash[-1] + fcf - term_repay + term_draw - dividends + equity_issued", "Debt")
    add("revolver", "Revolver drawn", "MIN(revolver_limit, MAX(0, revolver[-1] + min_cash - cash_pre))",
        "Balance sheet", "balance", opening="revolver")
    add("revolver_draw", "Revolver draw / (repayment)", "revolver - revolver[-1]", "Cash flow")
    add("cff", "Cash from financing", "0 - term_repay + term_draw + revolver_draw - dividends + equity_issued", "Cash flow",
        bold=True)
    add("net_cash_flow", "Net change in cash", "cfo + cfi + cff", "Cash flow", bold=True)
    add("cash", "Cash", "cash_pre + revolver_draw", "Balance sheet", "balance", opening="cash")
    # equity and totals
    add("share_capital", "Share capital", "share_capital[-1] + equity_issued", "Balance sheet", "balance",
        opening="share_capital")
    add("retained_earnings", "Retained earnings", "retained_earnings[-1] + net_income - dividends", "Balance sheet",
        "balance", opening="retained_earnings")
    add("total_assets", "Total assets", "cash + ar + inventory + prepaid_bal + other_recv + retention + land + ppe_net",
        "Balance sheet", "balance",
        bold=True, opening="total_assets")
    add("total_liabilities", "Total liabilities",
        "ap + tax_payable + wppf_payable + deferred_rev + deferred_tax + term_loan + revolver",
        "Balance sheet", "balance", bold=True, opening="total_liabilities")
    add("total_equity", "Total equity", "share_capital + retained_earnings", "Balance sheet", "balance", bold=True,
        opening="total_equity")
    # checks and covenant
    add("check_bs", "CHECK: assets - liabilities - equity (must be 0)",
        "total_assets - total_liabilities - total_equity", "Checks", "balance", fmt="money2", opening="check_bs")
    add("check_cash", "CHECK: cash roll-forward (must be 0)", "cash - cash[-1] - net_cash_flow", "Checks", "point", fmt="money2")
    add("check_revolver_cap", "FLAG: cash below minimum with revolver at limit (1 = yes)",
        "IF(cash < min_cash - 0.5, 1, 0)", "Checks", "point", fmt="count")
    add("debt_service", "Debt service (interest + scheduled principal)", "interest_exp + term_repay", "Covenant")
    add("dscr_ttm", "DSCR, trailing 12 months (tested at quarter-end)",
        "IF(is_quarter_end * (months_elapsed >= cov_start), SAFEDIV(SUMLAST(ebitda, 12) - SUMLAST(cash_taxes, 12), "
        "SUMLAST(debt_service, 12)), 0)", "Covenant", "point", fmt="ratio")
    add("covenant_breach", "FLAG: DSCR below covenant minimum (1 = breach)",
        "IF(is_quarter_end * (months_elapsed >= cov_start) * (SUMLAST(debt_service, 12) > 0) * (dscr_ttm < min_dscr), 1, 0)",
        "Covenant", "point", fmt="count")
    add("debt_ebitda_ttm", "Funded debt / EBITDA, trailing 12 months (na_ratio_value on Setup = EBITDA not positive)",
        "IF(is_quarter_end * (months_elapsed >= cov_start), IF(SUMLAST(ebitda, 12) <= 0, IF(term_loan + revolver > 0, na_ratio_value, 0), "
        "SAFEDIV(term_loan + revolver, SUMLAST(ebitda, 12))), 0)", "Covenant", "point", fmt="ratio")
    add("leverage_breach", "FLAG: funded debt / EBITDA above covenant maximum (1 = breach; 0 if not tested)",
        "IF(max_debt_ebitda > 0, IF(is_quarter_end * (months_elapsed >= cov_start) * (debt_ebitda_ttm > max_debt_ebitda), 1, 0), 0)",
        "Covenant", "point", fmt="count")
    return L


# ------------------------------------------------------------------------------------------- expression DSL
TOKEN_RE = re.compile(r"SUMLAST\(\s*([A-Za-z_]\w*)\s*,\s*(\d+)\s*\)|([A-Za-z_]\w*)(\[-(\d+)\])?|(\d+\.\d+|\d+)|"
                      r"(<=|>=|[-+*/(),<>^])|(\s+)")


def tokens(expr):
    pos, out = 0, []
    while pos < len(expr):
        m = TOKEN_RE.match(expr, pos)
        if not m:
            raise ValueError(f"Cannot parse expression near: {expr[pos:pos + 20]!r} in {expr!r}")
        pos = m.end()
        if m.group(8):
            continue
        if m.group(1):
            out.append(("sumlast", m.group(1), int(m.group(2))))
        elif m.group(3):
            out.append(("fn" if m.group(3) in FUNCS else "id", m.group(3), int(m.group(5)) if m.group(5) else 0))
        elif m.group(6):
            out.append(("num", m.group(6)))
        else:
            out.append(("op", m.group(7)))
    return out


def to_python(expr):
    parts = []
    for tk in tokens(expr):
        if tk[0] == "sumlast":
            parts.append(f"_sumlast({tk[1]!r}, t, {tk[2]})")
        elif tk[0] == "fn":
            parts.append("_" + tk[1])
        elif tk[0] == "id":
            parts.append(f"_v({tk[1]!r}, t-{tk[2]})" if tk[2] else f"_v({tk[1]!r}, t)")
        elif tk[0] == "op" and tk[1] == "^":
            parts.append("**")  # note: Excel binds unary minus tighter than ^; packs must not write -x^y
        else:
            parts.append(tk[1])
    return "".join(parts)


def to_excel(expr, resolve):
    """resolve(name, lag, kind, n) -> Excel reference text (lag = 0 for the current period)."""
    parts = []
    for tk in tokens(expr):
        if tk[0] == "sumlast":
            parts.append(resolve(tk[1], False, "sumlast", tk[2]))
        elif tk[0] == "fn":
            parts.append({"SAFEDIV": "_SAFEDIV"}.get(tk[1], tk[1]))
        elif tk[0] == "id":
            parts.append(resolve(tk[1], tk[2], "ref", None))
        else:
            parts.append(tk[1])
    f = "".join(parts)
    # SAFEDIV(a, b) -> IF((b)=0, 0, (a)/(b)); rewrite innermost-first
    while "_SAFEDIV(" in f:
        i = f.rindex("_SAFEDIV(")
        j, depth, k, comma = i + 9, 1, i + 9, None
        while depth:
            ch = f[k]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 1:
                comma = k
            k += 1
        a, b = f[j:comma].strip(), f[comma + 1:k - 1].strip()
        f = f[:i] + f"IF(({b})=0,0,({a})/({b}))" + f[k:]
    return f


# ------------------------------------------------------------------------------------------------ input
def read_input(path):
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(tab):
        if tab not in wb.sheetnames:
            raise SystemExit(f"[{MODULE}] input is missing tab {tab}")
        it = wb[tab].iter_rows(values_only=True)
        hdr = [str(h).strip() if h is not None else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and any(v is not None for v in r)]

    setup = {str(r["Key"]).strip(): r["Value"] for r in rows("00_Plan_Setup") if r.get("Key")}
    opening = {str(r["Line"]).strip(): float(r["Value"] or 0) for r in rows("01_Opening_Balance_Sheet") if r.get("Line")}
    fa = {str(r["Class"]).strip(): {"gross": float(r["Gross cost"] or 0), "nbv": float(r["NBV"] or 0),
                                     "wdv": float(r["Tax WDV"] or 0)} for r in rows("02_Fixed_Assets_Opening") if r.get("Class")}
    register = rows("03_Assumptions")
    season = {int(r["Month"]): float(r["Index"]) for r in rows("04_Seasonality")}
    setup["_lender_brief"] = ({str(r["Key"]).strip(): r["Value"] for r in rows("30_Lender_Brief") if r.get("Key")}
                              if "30_Lender_Brief" in wb.sheetnames else None)
    # optional tabs for the bank credit pack (scripts/report/bank_credit_pack.py): passed through, not modelled
    if "31_Audited_History" in wb.sheetnames:
        hist = {}
        for r in rows("31_Audited_History"):
            line = str(r.get("Line") or "").strip()
            if line:
                hist[line] = {str(k).strip(): (v.isoformat()[:10] if hasattr(v, "isoformat") else v)
                              for k, v in r.items() if k not in ("Line", "Notes", "") and v is not None}
        setup["_audited_history"] = hist
    if "32_Bank_Credit" in wb.sheetnames:
        setup["_bank_credit"] = {str(r["Key"]).strip(): (r["Value"].isoformat()[:10] if hasattr(r["Value"], "isoformat")
                                                         else r["Value"]) for r in rows("32_Bank_Credit") if r.get("Key")}
    return setup, opening, fa, register, season


def period_list(start, n):
    y, m = map(int, start.split("-"))
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def in_range(p, frm, to):
    frm = str(frm).strip() if frm not in (None, "") else None
    to = str(to).strip() if to not in (None, "") else None
    return (frm is None or p >= frm[:7]) and (to is None or p <= to[:7])


def tag(v):
    return str(v).strip().upper() if v not in (None, "") else ""


# ------------------------------------------------------------------------------------------------ model
class Model:
    def __init__(self, setup, opening, fa, register, season, pack, as_of):
        self.setup, self.opening_in, self.fa, self.reg_in, self.season = setup, opening, fa, register, season
        self.pack, self.as_of = pack, as_of
        self.periods = period_list(str(setup["start_period"])[:7], int(setup["periods"]))
        self.N = len(self.periods)
        self.ppy = 12
        # Third Schedule class ids used in line names; self.class_src maps back to the tax-table class id
        self.class_src = {c.replace(".", "_"): c for c in pack["capex"]}
        self.classes = list(self.class_src)
        self.problems = []  # (level, message)
        self.drivers_meta = {**pack["drivers"], **CORE_DRIVERS}
        self.settings = self._settings()
        fct = str(setup.get("covenant_first_test") or "").strip()[:7]
        if fct:
            if fct not in self.periods:
                raise SystemExit(f"[{MODULE}] covenant_first_test {fct} is outside the plan periods")
            self.settings["cov_start"] = max(12, self.periods.index(fct) + 1)
        self.register = self._register()
        self.lines = self._lines()
        self.opening = self._opening()
        self._validate_names()

    # settings are scalars (Setup sheet)
    def _settings(self):
        s = self.setup
        self.category = str(s.get("company_category") or DEFAULT_CATEGORY).strip()
        self.tot_category = str(s.get("turnover_tax_category") or DEFAULT_TOT).strip()
        self.cashless = yes(s.get("cashless"))
        fw = str(s.get("framework") or "IFRS").strip()
        st = {
            "ppy": 12, "days_per_period": 365 / 12,
            "tax_method_deferred": 1,
            "exempt_income_share": float(s.get("exempt_income_share") or 0.0),
            "min_cash": float(s["min_cash"]), "revolver_limit": float(s["revolver_limit"]),
            "min_dscr": float(s["min_dscr"]),
            "max_debt_ebitda": float(s.get("max_debt_ebitda") or 0),
            "cov_start": 12,
            "dep_first_year_factor": 1.0,
            "na_ratio_value": 99,          # shown for funded debt / EBITDA when EBITDA is not positive
        }
        if str(s.get("tax_method") or "deferred").lower().startswith("taxes_payable"):
            self.problems.append(("FAIL", "taxes_payable method is not available: IFRS and IFRS for SMEs both require "
                                          "deferred tax"))
        if fw.upper() == "IFRS":
            self.problems.append(("LOW", "Framework IFRS: lease capitalisation (IFRS 16) is not modelled in engine v1.0; "
                                         "rent is expensed (as under IFRS for SMEs, and as the ITA 2023 deducts rent paid). "
                                         "Disclose or adjust."))
        elif fw.upper() not in ("IFRS FOR SMES", "IFRS-SMES", "IFRS_FOR_SMES"):
            self.problems.append(("FAIL", f"framework '{fw}' is not IFRS or IFRS for SMEs"))
        if self.cashless:
            self.problems.append(("LOW", "Cashless reduction claimed: every receipt and payment must go through a bank "
                                         "transfer; confirm with the client before relying on the reduced rate"))
        tbl = tax_tables.load()
        self.tax_entries = set()
        try:
            fy1 = tax_tables.lookup("dep_first_year_rule", "BD", dt.date.today(), tbl)
            st["dep_first_year_factor"] = fy1["value"]["factor"]
            self.tax_entries.add(fy1["id"])
        except LookupError:
            pass
        for c in self.classes:
            src = self.class_src[c]
            e = tax_tables.dep_class(src, tbl)
            st[f"dep_rate_{c}"] = e["value"]["rate"]
            st[f"dep_sl_{c}"] = 1 if e["value"]["method"] == "straight line" else 0
            st[f"book_life_{c}"] = float(self.setup.get(f"book_life_class_{src}") or self.pack["capex"][src]["book_life_years"])
            self.tax_entries.add(e["id"])
            if e.get("source_quality") != "official":
                self.problems.append(("WARN", f"Tax depreciation class {src} rate {e['value']['rate']:.0%} rests on a secondary "
                                              f"source in the tax table ({e['id']}): {e.get('todo') or 'confirm before relying on it'}"))
        self._accelerated(st, tbl)
        # WPPF (Bangladesh Labour Act 2006): the rate from the table when the company is in scope
        self.wppf_on = yes(s.get("wppf_applies"), default=True)
        we = tax_tables.lookup("wppf", "BD", dt.date.today(), tbl)
        self.wppf_value = we["value"]["rate"] if self.wppf_on else 0.0
        self.tax_entries.add(we["id"])
        self.tbl = tbl
        return st

    def _accelerated(self, st, tbl):
        """Accelerated depreciation (tax table accelerated_depreciation): settings acc_<c>, acc_y1, acc_y2, and the
        opening accelerated pools. Eligibility is checked here; an ineligible claim stops the run."""
        s = self.setup
        e = tax_tables.lookup("accelerated_depreciation", "BD", dt.date.today(), tbl)
        val = e["value"]
        st["acc_y1"], st["acc_y2"] = float(val["year1"]), float(val["year2"])
        want = [x.strip() for x in str(s.get("accelerated_depreciation_classes") or "").replace(";", ",").split(",")
                if x.strip()]
        self.acc_opening = {}
        for c in self.classes:
            st[f"acc_{c}"] = 0
        if not want:
            return
        self.tax_entries.add(e["id"])
        und = str(s.get("accelerated_undertaking") or "").strip().lower()
        if und not in val["eligible_undertakings"]:
            self.problems.append(("FAIL", f"Accelerated depreciation needs an industrial undertaking of type "
                                          f"{' / '.join(val['eligible_undertakings'])} (setup accelerated_undertaking; got "
                                          f"'{und or 'blank'}')"))
        if not yes(s.get("outside_dhaka_chattogram")):
            self.problems.append(("FAIL", "Accelerated depreciation applies only to undertakings outside the Dhaka and "
                                          "Chattogram City Corporations (setup outside_dhaka_chattogram must be yes)"))
        by_src = {v: k for k, v in self.class_src.items()}
        fy_start = int(s.get("fiscal_year_start_month") or 7)
        at_fy_start = int(str(s["start_period"])[5:7]) == fy_start
        for src in want:
            if src not in by_src:
                self.problems.append(("FAIL", f"accelerated_depreciation_classes: class {src} is not a capex class of this "
                                              f"pack ({', '.join(self.class_src.values())})"))
                continue
            if src not in val["eligible_classes"]:
                self.problems.append(("FAIL", f"accelerated_depreciation_classes: class {src} is not eligible "
                                              f"(tax table: {', '.join(val['eligible_classes'])}, plant and machinery)"))
                continue
            c = by_src[src]
            st[f"acc_{c}"] = 1
            prior = float(s.get(f"accelerated_prior_year_additions_class_{src}") or 0.0)
            # at the income-year start last year's additions become accprev in month 1 via accytd's opening
            self.acc_opening[c] = (prior, 0.0) if at_fy_start else (0.0, prior)
        if any(st[f"acc_{c}"] for c in self.classes):
            self.problems.append(("MEDIUM", f"Accelerated depreciation ({e['id']}: {val['year1']:.0%} / {val['year2']:.0%}) "
                                            f"modelled for class(es) {', '.join(self.class_src[c] for c in self.classes if st[f'acc_{c}'])}. "
                                            "Confirm the client has applied to NBR within 12 months of the asset's first use; "
                                            "these assets get no normal or initial allowance."))
            if not at_fy_start:
                self.problems.append(("LOW", "Accelerated depreciation with a plan that starts mid income year: "
                                             "accelerated_prior_year_additions_* is treated as last year's additions and "
                                             "claimed in full at 40% over the remaining months; additions earlier this year "
                                             "are not captured. Have the tax specialist check the first year."))
            if e.get("source_quality") != "official":
                self.problems.append(("WARN", f"Accelerated depreciation rates rest on a secondary source ({e['id']}): "
                                              f"{e.get('todo') or 'confirm before relying on it'}"))

    def _calendar_and_tax(self):
        """Engine-generated driver series (same for every scenario)."""
        g = {k: [0.0] * (self.N + 1) for k in list(GEN_DRIVERS) + list(self.pack.get("tax_drivers", {}))}
        fy_start = int(self.setup.get("fiscal_year_start_month") or 7)
        prod = str(self.setup.get("commercial_production_start") or "").strip()[:10]
        prod = dt.date.fromisoformat(prod) if prod else None
        secondary, held, tot_switch = [], [], []
        for t, p in enumerate(self.periods, start=1):
            y, m = map(int, p.split("-"))
            d = dt.date(y, m, 15)
            fy = y if fy_start == 1 else (y + 1 if m >= fy_start else y)   # FY named by the year it ends
            iy_start = dt.date(fy if fy_start == 1 else fy - 1, fy_start, 1)  # first day of the income year
            r = tax_tables.corp_rate(self.category, iy_start, cashless=self.cashless, table=self.tbl, hold_last=True)
            g["corp_rate"][t] = r["rate"]
            self.tax_entries.update(r["entries"])
            if r["source_quality"] != "official":
                secondary.append(p)
            if r["held"]:
                held.append(p)
            cat = self.tot_category
            if cat == "new_manufacturer_first_3_years":
                if prod is None:
                    if t == 1:
                        self.problems.append(("FAIL", "turnover_tax_category new_manufacturer_first_3_years needs "
                                                      "commercial_production_start on 00_Plan_Setup"))
                else:
                    first_iy = prod.year if prod.month < fy_start else prod.year + 1   # FY in which production started
                    if fy > first_iy + 2:
                        cat = "general"
                        tot_switch.append(p)
            te = tax_tables.turnover_rate(cat, iy_start, self.tbl)
            g["tot_rate"][t] = te["value"]["rate"]
            self.tax_entries.add(te["id"])
            g["wppf_rate"][t] = self.wppf_value
            g["exempt_share"][t] = self.settings["exempt_income_share"]
            for name, spec in self.pack.get("tax_drivers", {}).items():
                flag = yes(self.setup.get(spec.get("setup_flag", ""), "yes"), default=True)
                field = spec["field_if_yes"] if flag else spec.get("field_if_no")
                if field is None:  # flag off and no alternative field: the measure does not apply
                    g[name][t] = 0.0
                    continue
                try:
                    e = tax_tables.lookup(spec["item"], spec.get("jurisdiction", "BD"), d, self.tbl, key=spec.get("key"))
                    g[name][t] = e["value"][field]
                    self.tax_entries.add(e["id"])
                except LookupError:
                    g[name][t] = 0.0
            if "tax_exempt_share" in g:  # pack-level exemption from the tax table (e.g. solar power projects)
                g["exempt_share"][t] = max(g["exempt_share"][t], g["tax_exempt_share"][t])
            fm = (m - fy_start) % 12 + 1
            g["is_quarter_end"][t] = 1 if fm % 3 == 0 else 0
            g["is_fy_end"][t] = 1 if fm == 12 else 0
            g["is_fy_start"][t] = 1 if fm == 1 else 0
            g["is_wppf_pay"][t] = 1 if fm == 9 else 0
            g["months_elapsed"][t] = t
            g["fy"][t] = fy
        if secondary:
            self.problems.append(("WARN", f"Corporate tax rates ({self.category}, {secondary[0]} to {secondary[-1]}) rest on "
                                          "a secondary source in the tax table; replace with an official citation before "
                                          "relying on the tax figures"))
        if held:
            self.problems.append(("WARN", f"Corporate tax rate held at the last enacted level for {held[0]} to {held[-1]} "
                                          "(the Finance Act 2026 fixed rates only to the income year ending 30 June 2030)"))
        if tot_switch:
            self.problems.append(("WARN", f"Turnover tax: reduced new-manufacturer rate ends; general rate from {tot_switch[0]}"))
        if self.periods and int(self.periods[0][5:7]) != fy_start:
            self.problems.append(("WARN", "The plan does not start in the first month of the income year: the year-to-date "
                                          "WPPF and turnover-tax comparison for the first income year covers only the "
                                          "planned months"))
        for k in g:
            g[k][0] = g[k][1]
        g["is_fy_start"][0] = 0
        return g

    def _register(self):
        """Validate register rows: source tags, citation rule (uncited BENCHMARK -> PLACEHOLDER)."""
        out = []
        for i, r in enumerate(self.reg_in, start=1):
            src, cit = tag(r.get("Source")), (r.get("Citation") or "")
            conf = tag(r.get("Confidence")) or "MEDIUM"
            note = ""
            if src not in ("CLIENT-DATA", "MANAGEMENT", "BENCHMARK", "PLACEHOLDER"):
                self.problems.append(("FAIL", f"Register row {i} ({r.get('Driver')}): source '{r.get('Source')}' is not "
                                              "CLIENT-DATA / MANAGEMENT / BENCHMARK / PLACEHOLDER"))
            if src == "BENCHMARK" and not str(cit).strip():
                src, conf = "PLACEHOLDER", "LOW"
                note = "Downgraded from BENCHMARK: no citation given"
                self.problems.append(("WARN", f"Register row {i} ({r.get('Driver')}): BENCHMARK without citation -> "
                                              "PLACEHOLDER"))
            if src == "MANAGEMENT" and not str(cit).strip():
                note = (note + "; " if note else "") + "Management source not named"
            if src == "PLACEHOLDER":
                conf = "LOW"
            out.append({"row": i, "driver": str(r.get("Driver")).strip(), "scenario": (r.get("Scenario") or "All").strip(),
                        "from": r.get("From"), "to": r.get("To"), "value": r.get("Value"), "unit": r.get("Unit"),
                        "source": src, "citation": cit, "confidence": conf, "notes": r.get("Notes") or "",
                        "engine_note": note, "module": MODULE, "type": "User input"})
        return out

    def drivers_for(self, scenario):
        """Resolve driver series for one scenario: All/Base rows first, then scenario overrides (later rows win)."""
        D = {}
        names = list(self.drivers_meta)
        for name in names:
            series = [None] * (self.N + 1)
            rows = [r for r in self.register if r["driver"] == name]
            for layer in (("All", "Base"), (scenario,) if scenario != "Base" else ()):
                for r in rows:
                    if r["scenario"] not in layer:
                        continue
                    if str(r["from"]).strip().lower() == "opening":
                        series[0] = float(r["value"])
                        continue
                    for t, p in enumerate(self.periods, start=1):
                        if in_range(p, r["from"], r["to"]):
                            series[t] = float(r["value"])
            if name == "seasonality" and all(v is None for v in series[1:]):
                for t, p in enumerate(self.periods, start=1):
                    series[t] = self.season[int(p[5:7])]
            if "default" in self.drivers_meta[name]:
                series = [self.drivers_meta[name]["default"] if v is None else v for v in series]
            missing = [self.periods[t - 1] for t in range(1, self.N + 1) if series[t] is None]
            if missing:
                raise SystemExit(f"[{MODULE}] FAIL: driver '{name}' has no {scenario} value for {missing[0]}"
                                 f"{' ... ' + missing[-1] if len(missing) > 1 else ''} (03_Assumptions)")
            if series[0] is None:
                series[0] = series[1]
            D[name] = series
        D.update(self.gen)
        return D

    def _lines(self):
        self.gen = self._calendar_and_tax()
        mp = dict({"deferred_base": "revenue", "recv_out": "0", "retention_in": "0", "retention_out": "0", "land_in": "0"},
                  **self.pack["map"])
        mp.setdefault("deferred_rev_expr", "{deferred_base} * deferred_days / days_per_period".format(**mp))
        L = [dict(l, core=False, opening=None) for l in self.pack["lines"]]
        for c0, spec in self.pack["capex"].items():
            c = c0.replace(".", "_")
            L.append({"name": f"capex_expr_{c}", "label": spec["label"], "expr": spec["expr"], "section": "Capex & tax depreciation",
                      "kind": "flow", "fmt": "money", "core": False, "opening": None, "hidden_annual": True})
            L.append({"name": f"assist_expr_{c}", "label": f"Assistance on class {c} (pack)", "expr": spec.get("assistance", "0"),
                      "section": "Capex & tax depreciation", "kind": "flow", "fmt": "money", "core": False, "opening": None,
                      "hidden_annual": True})
        for l in core_lines(self.classes):
            l = dict(l)
            l["expr"] = l["expr"].format(**mp) if "{" in l["expr"] else l["expr"]
            L.append(l)
        for k in self.pack.get("kpis", []):
            L.append(dict(k, section="KPIs", kind="ratio", core=False, opening=None))
        return L

    def _validate_names(self):
        """Every identifier in every line must be a line, driver, engine-generated driver or setting: fail early with the
        line and the name, instead of a traceback mid-run."""
        known = {l["name"] for l in self.lines} | set(self.drivers_meta) | set(self.gen) | set(self.settings)
        bad = []
        for l in self.lines:
            for tk in tokens(l["expr"]):
                if tk[0] in ("id", "sumlast") and tk[1] not in known:
                    bad.append(f"{l['name']}: '{tk[1]}'")
        if bad:
            raise SystemExit(f"[{MODULE}] FAIL: unknown name(s) in pack/engine expressions -- " + "; ".join(bad)
                             + ". Declare the driver in pack.json 'drivers' or fix the expression.")

    def _opening(self):
        o, fa = self.opening_in, self.fa
        op = {}
        for c in self.classes:
            f = fa.get(self.class_src[c], {"gross": 0, "nbv": 0, "wdv": 0})
            op[f"gross_{c}"], op[f"nbv_{c}"], op[f"wdv_{c}"] = f["gross"], f["nbv"], f["wdv"]
            op[f"accytd_{c}"], op[f"accprev_{c}"] = self.acc_opening.get(c, (0.0, 0.0))
            # the unclaimed year-2 share of last year's accelerated additions sits in the WDV but not the normal pool
            op[f"wdvn_{c}"] = f["wdv"] - (op[f"accytd_{c}"] + op[f"accprev_{c}"]) * self.settings["acc_y2"]
            if op[f"wdvn_{c}"] < -0.5:
                self.problems.append(("FAIL", f"Class {self.class_src[c]}: opening tax WDV {f['wdv']:,.0f} is less than the "
                                              f"unclaimed accelerated depreciation on last year's additions"))
        op["ppe_net"] = sum(op[f"nbv_{c}"] for c in self.classes)
        op["wdv_total"] = sum(op[f"wdv_{c}"] for c in self.classes)
        for k in OPENING_KEYS:
            op[k] = float(o.get(k, 0.0))
        op["total_assets"] = (op["cash"] + op["ar"] + op["inventory"] + op["prepaid"] + op["other_recv"] + op["retention"]
                              + op["land"] + op["ppe_net"])
        op["total_liabilities"] = (op["ap"] + op["tax_payable"] + op["wppf_payable"] + op["deferred_rev"]
                                   + op["deferred_tax"] + op["term_loan"] + op["revolver"])
        op["total_equity"] = op["share_capital"] + op["retained_earnings"]
        op["check_bs"] = op["total_assets"] - op["total_liabilities"] - op["total_equity"]
        if abs(op["check_bs"]) > 0.5:
            self.problems.append(("FAIL", f"Opening balance sheet does not balance: assets - liabilities - equity = "
                                          f"{op['check_bs']:,.2f}"))
        return op

    # ------------------------------------------------------------------ evaluate one scenario in Python
    def run(self, scenario, overrides=None):
        D = self.drivers_for(scenario)
        if overrides:
            for k, f in overrides.items():
                D[k] = [v * f for v in D[k]]
        S = self.settings
        V = {}
        for l in self.lines:
            arr = [0.0] * (self.N + 1)
            if l.get("opening"):
                arr[0] = self.opening[l["opening"]]
            V[l["name"]] = arr

        def _v(name, t):
            if t < 0:
                return 0.0  # lag reaches before the opening column
            if name in V:
                return V[name][t]
            if name in D:
                return D[name][t]
            if name in S:
                return S[name]
            raise NameError(f"Unknown name '{name}'")

        def _sumlast(name, t, n):
            return sum(V[name][k] for k in range(max(1, t - n + 1), t + 1))

        env = {"_v": _v, "_sumlast": _sumlast, "_MIN": min, "_MAX": max, "_ABS": abs,
               "_IF": lambda c, a, b: a if c else b, "_SAFEDIV": lambda a, b: a / b if b else 0.0}
        code = [(l["name"], compile(to_python(l["expr"]), l["name"], "eval")) for l in self.lines]
        for t in range(1, self.N + 1):
            env["t"] = t
            for name, c in code:
                V[name][t] = float(eval(c, env))
        return V, D

    # ------------------------------------------------------------------ annual roll-up (Python)
    def annual(self, V, D):
        fys = sorted({int(D["fy"][t]) for t in range(1, self.N + 1)})
        out = {}
        for fy in fys:
            ts = [t for t in range(1, self.N + 1) if int(D["fy"][t]) == fy]
            end = max(ts)
            row = {}
            for l in self.lines:
                if l["kind"] == "flow":
                    row[l["name"]] = sum(V[l["name"]][t] for t in ts)
                elif l["kind"] == "balance":
                    row[l["name"]] = V[l["name"]][end]
            row["_months"] = len(ts)
            out[fy] = row
        for fy, row in out.items():
            for l in self.lines:
                if l["kind"] == "ratio" and l.get("annual", True):
                    expr = to_python(l["expr"])
                    env = {"_v": lambda n, t, r=row: r[n], "_SAFEDIV": lambda a, b: a / b if b else 0.0, "t": 0,
                           "_MIN": min, "_MAX": max, "_ABS": abs, "_IF": lambda c, a, b: a if c else b}
                    row[l["name"]] = float(eval(expr, env))
        return out


# ------------------------------------------------------------------------------------------------ workbook
YELLOW = PatternFill("solid", fgColor="FFF7D6")   # house input style (pale yellow; blue text)
BLUE = Font(color="0000CC")
LAST_SCEN_EXPECT = []
HEAD = PatternFill("solid", fgColor="1F3864")
GREY = PatternFill("solid", fgColor="EEF3F6")
FMT = {"money": '#,##0;(#,##0);"-"', "money2": '#,##0.00;(#,##0.00);"-"', "pct": '0.0%', "count": '#,##0',
       "ratio": '0.00', "year": '0'}


def stamp(setup, as_of):
    fofi = str(setup.get("fofi_type", "projection")).lower()
    fofi_txt = ("Forecast (management's best estimate of the most probable outcome)" if fofi == "forecast"
                else "Projection (based on one or more hypothetical assumptions)")
    return (f"Prepared by: {MODULE} module v{VERSION} · Advisory Suite · {as_of:%d %b %Y} · Engagement "
            f"{setup['engagement_id']} · Framework {setup.get('framework', 'IFRS')} · {fofi_txt}")


def write_workbook(m, results, sens, path, as_of):
    wb = openpyxl.Workbook()
    setup = m.setup
    ccy = setup.get("currency", "BDT")
    P = m.periods
    col = lambda t: get_column_letter(3 + t)  # noqa: E731  opening = C, periods D..

    # ---- Cover
    ws = wb.active
    ws.title = "Cover"
    ws["A1"] = f"{setup['client_name']} — {setup.get('plan_title', 'Financial plan')}"
    ws["A1"].font = Font(size=16, bold=True, color="1F3864")
    lines = [
        stamp(setup, as_of),
        f"Periods: {P[0]} to {P[-1]} (monthly) · Currency: {ccy} · Company category: {m.category}"
        f"{' (cashless)' if m.cashless else ''} · Turnover tax: {m.tot_category} · WPPF: "
        f"{'yes' if m.wppf_on else 'no'} · Tax method: current + deferred (IAS 12 / IFRS for SMEs s.29)",
        f"Industry pack: {m.pack['name']} v{m.pack['version']} · Scenario shown: set Setup!B2 (1 = Base, 2 = Downside, 3 = Upside)",
        "Yellow cells are inputs. Everything else is a formula. Engine checks (balance sheet, cash) are on the Model tab, "
        "section 'Checks', and must read zero.",
        f"Tax rates: config/bangladesh-tax-tables.json, entries {', '.join(sorted(m.tax_entries))}. Planning estimates only; "
        "not a tax provision or filing position.",
    ]
    for i, t in enumerate(lines, start=3):
        ws.cell(i, 1, t).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 150

    # ---- Setup (settings)
    su = wb.create_sheet("Setup")
    su["A1"], su["B1"], su["C1"] = "Setting", "Value", "Notes"
    su["A2"], su["B2"], su["C2"] = "scenario", 1, "1 = Base, 2 = Downside, 3 = Upside"
    su["B2"].fill, su["B2"].font = YELLOW, BLUE
    srow = {"scenario": 2}
    r = 3
    for k, v in m.settings.items():
        su.cell(r, 1, k)
        su.cell(r, 2, v)
        su.cell(r, 2).fill, su.cell(r, 2).font = YELLOW, BLUE
        if k.startswith("dep_rate_"):
            su.cell(r, 3, "From the tax table (Income Tax Act 2023, Third Schedule)")
        if k.startswith("dep_sl_"):
            su.cell(r, 3, "1 = straight-line amortisation class; 0 = reducing balance")
        srow[k] = r
        r += 1
    su.column_dimensions["A"].width, su.column_dimensions["C"].width = 26, 60

    # ---- Assumptions: Live block (rows), then Base / Downside / Upside blocks
    asn = wb.create_sheet("Assumptions")
    names = list(m.drivers_meta) + list(m.gen)
    base_D = results["Base"][1]
    asn["A1"], asn["B1"], asn["C1"] = "LIVE (selected scenario) — do not edit; edit the blocks below", "Driver", "Opening"
    for t, p in enumerate(P, start=1):
        asn.cell(1, 3 + t, p)
    arow = {}
    blocks = {}
    nrows = len(names)
    start = {"Live": 2, "Base": 2 + nrows + 2, "Downside": 2 + 2 * (nrows + 2), "Upside": 2 + 3 * (nrows + 2)}
    for b in ("Base", "Downside", "Upside"):
        asn.cell(start[b] - 1, 1, f"{b.upper()} inputs" + ("" if b == "Base" else " — formulas point to Base unless overridden (yellow)")).font = Font(bold=True)
    for i, name in enumerate(names):
        meta = m.drivers_meta.get(name) or GEN_DRIVERS.get(name) or {"label": name, "fmt": "ratio"}
        fmt = FMT.get(meta.get("fmt", "money"), FMT["money"])
        gen = name in m.gen
        for b in ("Live", "Base", "Downside", "Upside"):
            rr = start[b] + i
            blocks[(b, name)] = rr
            asn.cell(rr, 1, meta["label"])
            asn.cell(rr, 2, name)
        arow[name] = start["Live"] + i
        for t in range(0, m.N + 1):
            c = col(t)
            bv = base_D[name][t]
            cb = asn.cell(start["Base"] + i, 3 + t, bv)
            cb.number_format = fmt
            if not gen:
                cb.fill, cb.font = YELLOW, BLUE
            for b in ("Downside", "Upside"):
                sv = results[b][1][name][t]
                cell = asn.cell(start[b] + i, 3 + t)
                if (not gen) and abs(sv - bv) > 1e-12:
                    cell.value = sv
                    cell.fill, cell.font = YELLOW, BLUE
                else:
                    cell.value = f"={c}{start['Base'] + i}"
                cell.number_format = fmt
            lv = asn.cell(arow[name], 3 + t,
                          f"=CHOOSE(ScenInUse,{c}{start['Base'] + i},{c}{start['Downside'] + i},{c}{start['Upside'] + i})"
                          + ("" if gen else f"*IF($B${arow[name]}=SensName,1+SensShock,1)"))
            lv.number_format = fmt
    asn.column_dimensions["A"].width, asn.column_dimensions["B"].width = 58, 24
    asn.freeze_panes = "D2"

    # ---- Model
    mo = wb.create_sheet("Model")
    mo["A1"], mo["B1"], mo["C1"] = f"Model ({ccy}) — every cell is a formula", "Line", "Opening"
    for t, p in enumerate(P, start=1):
        mo.cell(1, 3 + t, p)
    mrow = {}
    r, section = 2, None
    for l in m.lines:
        if l["section"] != section:
            section = l["section"]
            r += 1
            mo.cell(r, 1, section).font = Font(bold=True, color="FFFFFF")
            mo.cell(r, 1).fill = HEAD
            r += 1
        mrow[l["name"]] = r
        r += 1

    def resolver(t):
        def res(name, lag, kind, n):
            tt = t - (lag or 0)
            if tt < 0:
                return "0"
            if kind == "sumlast":
                lo = max(1, t - n + 1)
                return f"SUM({col(lo)}{mrow[name]}:{col(t)}{mrow[name]})"
            if name in mrow:
                return f"{col(tt)}{mrow[name]}"
            if name in arow:
                return f"Assumptions!{col(tt)}{arow[name]}"
            if name == "scenario":
                return "ScenInUse"
            if name in srow:
                return f"Setup!$B${srow[name]}"
            raise NameError(name)
        return res

    for l in m.lines:
        rr = mrow[l["name"]]
        mo.cell(rr, 1, l["label"]).font = Font(bold=bool(l.get("bold")))
        mo.cell(rr, 2, l["name"])
        fmt = FMT.get(l.get("fmt", "money"), FMT["money"])
        if l.get("opening"):
            c = mo.cell(rr, 3, m.opening[l["opening"]])
            c.number_format = fmt
            c.fill, c.font = YELLOW, BLUE          # opening balance sheet: input
        for t in range(1, m.N + 1):
            c = mo.cell(rr, 3 + t, "=" + to_excel(l["expr"], resolver(t)))
            c.number_format = fmt
            if l["section"] == "Checks":
                c.fill = GREY
    # opening totals as formulas
    for nm, expr in (("ppe_net", " + ".join(f"nbv_{c}" for c in m.classes)),
                     ("wdv_total", " + ".join(f"wdv_{c}" for c in m.classes)),
                     ("total_assets", "cash + ar + inventory + prepaid_bal + other_recv + retention + land + ppe_net"),
                     ("total_liabilities", "ap + tax_payable + wppf_payable + deferred_rev + deferred_tax + term_loan + revolver"),
                     ("total_equity", "share_capital + retained_earnings"),
                     ("check_bs", "total_assets - total_liabilities - total_equity")):
        mo.cell(mrow[nm], 3, "=" + to_excel(expr, lambda n, p, k, x: f"C{mrow[n]}"))
    for c in m.classes:  # normal pool opens at the WDV less the unclaimed year-2 share of accelerated additions
        mo.cell(mrow[f"wdvn_{c}"], 3, f"=C{mrow[f'wdv_{c}']}-(C{mrow[f'accytd_{c}']}+C{mrow[f'accprev_{c}']})"
                                      f"*Setup!$B${srow['acc_y2']}")
    # fiscal-year helper rows used by Annual
    mo.column_dimensions["A"].width, mo.column_dimensions["B"].width = 50, 22
    mo.freeze_panes = "D2"

    # ---- Annual (formulas over Model)
    an = wb.create_sheet("Annual")
    fys = sorted(results["Base"][2].keys())
    an["A1"], an["B1"] = f"Annual summary ({ccy}) — formulas over the Model tab", "Line"
    for j, fy in enumerate(fys):
        an.cell(1, 3 + j, f"FY{fy}")
    first, last = col(1), col(m.N)
    fyr, fer = f"Assumptions!${first}${arow['fy']}:${last}${arow['fy']}", f"Assumptions!${first}${arow['is_fy_end']}:${last}${arow['is_fy_end']}"
    show = [l for l in m.lines if not l.get("hidden_annual") and l["section"] not in ("Checks",)
            and l["name"] not in ("cash_pre", "tax_base_pre") and l["section"] != "WPPF"
            and not re.match(r"^(gross|nbv|wdv|dep|taxdep|capex_expr|addition|assist_expr|assist)_[A-Z0-9]", l["name"])
            and l["kind"] != "point" and not (l["kind"] == "ratio" and l.get("annual", True) is False)]
    arow_an = {}
    r = 2
    for l in show:
        arow_an[l["name"]] = r
        r += 1
    for l in show:
        rr = arow_an[l["name"]]
        an.cell(rr, 1, l["label"]).font = Font(bold=bool(l.get("bold")))
        an.cell(rr, 2, l["name"])
        fmt = FMT.get(l.get("fmt", "money"), FMT["money"])
        for j, fy in enumerate(fys):
            cl = get_column_letter(3 + j)
            rng = f"Model!${first}${mrow[l['name']]}:${last}${mrow[l['name']]}"
            fyv = f"VALUE(MID({cl}$1,3,4))"          # the FY in the header label
            if l["kind"] == "flow":
                f = f"=SUMIFS({rng},{fyr},{fyv})"
            elif l["kind"] == "balance":
                f = f"=SUMIFS({rng},{fyr},{fyv},{fer},1)"
            else:
                f = "=" + to_excel(l["expr"], lambda n, p, k, x, cl=cl: f"{cl}{arow_an[n]}")
            c = an.cell(rr, 3 + j, f)
            c.number_format = fmt
    an.column_dimensions["A"].width, an.column_dimensions["B"].width = 50, 22

    # ---- Scenarios & sensitivity (live: Excel data tables re-run the model)
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.formula import DataTableFormula
    sc = wb.create_sheet("Scenarios")
    sc["A1"] = ("Scenario comparison and sensitivities -- live: Excel data tables re-run the whole model for each scenario "
                "and each driver shock (calculation must be Automatic, including data tables)")
    sc["A1"].font = Font(bold=True)
    ctl = [("Scenario override (the scenario table sets it; leave blank)", None, "0"),
           ("Sensitivity driver number (the sensitivity tables set it; leave blank)", None, "0"),
           ("Sensitivity shock (the sensitivity tables set it; leave blank)", None, "0%"),
           ("Scenario in use by the model", '=IF(B3="",Setup!$B$2,B3)', "0"),
           ("Driver flexed", None, "@"),
           ("Sensitivity step (each driver down and up by)", 0.10, "0%"),
           ("Materiality: share of cumulative EBITDA", float(m.setup.get("sensitivity_materiality_pct_of_ebitda") or 0.05), "0.0%")]
    for i, (lab, v, fmt) in enumerate(ctl, start=3):
        sc.cell(i, 1, lab)
        c = sc.cell(i, 2, v)
        c.number_format = fmt
        if i in (3, 4, 5, 8, 9):
            c.fill, c.font = YELLOW, BLUE
    for nm, ref in (("ScenInUse", "Scenarios!$B$6"), ("SensName", "Scenarios!$B$7"), ("SensShock", "Scenarios!$B$5")):
        wb.defined_names[nm] = DefinedName(nm, attr_text=ref)
    first_c, last_c = col(1), col(m.N)
    mr = lambda nm: f"Model!${first_c}${mrow[nm]}:${last_c}${mrow[nm]}"  # noqa: E731
    key = [("revenue", "Revenue"), ("ebitda", "EBITDA"), ("net_income", "Net income"), ("fcf", "Free cash flow"),
           ("cash", "Cash, year-end"), ("revolver", "Revolver drawn, year-end")]
    # engine room rows (below the visible tables)
    nS = len(sens)
    er = 40 + 2 * max(nS, 1)
    sc.cell(er, 1, "Data tables and helper rows (do not edit below this line)").font = Font(bold=True, color="FFFFFF")
    sc.cell(er, 1).fill = HEAD
    # covenant helper: DSCR at each tested quarter-end (trailing 12 months, debt service in the period)
    hr = er + 2
    sc.cell(hr, 1, "DSCR at tested quarter-ends (helper)")
    for t in range(1, m.N + 1):
        c, lo = col(t), col(max(1, t - 11))
        sc.cell(hr, 2 + t, f"=IF(AND(Assumptions!{c}{arow['is_quarter_end']}=1,Assumptions!{c}{arow['months_elapsed']}"
                           f">=Setup!$B${srow['cov_start']},SUM(Model!{lo}{mrow['debt_service']}:{c}{mrow['debt_service']})>0),"
                           f"Model!{c}{mrow['dscr_ttm']},\"\")").number_format = "0.00"
    hrng = f"$C${hr}:${get_column_letter(2 + m.N)}${hr}"
    # scenario data table: rows = scenario code, columns = (metric, FY) + min DSCR + quarters in breach
    th = hr + 2
    outs = [(nm, fy) for nm, _ in key for fy in fys]
    sc.cell(th, 1, "Scenario code")
    for j, (nm, fy) in enumerate(outs):
        cl = get_column_letter(3 + fys.index(fy))
        sc.cell(th, 2 + j, f"=Annual!{cl}{arow_an[nm]}")
    nO = len(outs)
    sc.cell(th, 2 + nO, f'=IF(COUNT({hrng})=0,"n/a",MIN({hrng}))')
    sc.cell(th, 3 + nO, f'=COUNTIF({mr("covenant_breach")},">=1")')
    for k in range(1, 4):
        sc.cell(th + k, 1, f"=ROW()-ROW($A${th})")
    lastc = get_column_letter(3 + nO)
    sc.cell(th + 1, 2).value = DataTableFormula(ref=f"B{th + 1}:{lastc}{th + 3}", dt2D=False, dtr=False, r1="B3")
    # sensitivity data tables: corner formula, shocks across (row input B5), driver numbers down (column input B4)
    s1 = th + 6
    s2 = s1 + nS + 3

    def sens_table(r0, corner, label):
        sc.cell(r0 - 1, 1, label)
        sc.cell(r0, 1, corner)
        sc.cell(r0, 2, "=-$B$8")
        sc.cell(r0, 3, "=$B$8")
        for k in range(1, nS + 1):
            sc.cell(r0 + k, 1, f"=ROW()-ROW($A${r0})")
        if nS:
            sc.cell(r0 + 1, 2).value = DataTableFormula(ref=f"B{r0 + 1}:C{r0 + nS}", dt2D=True, dtr=True, r1="B5", r2="B4")
    sens_table(s1, f"=SUM({mr('net_income')})", "Cumulative net income by driver (rows) and shock (columns)")
    sens_table(s2, f"=MIN({mr('cash')})", "Minimum cash by driver (rows) and shock (columns)")

    # visible: scenario comparison
    r = 12
    sc.cell(r - 1, 1, "Scenario comparison (live)").font = Font(bold=True)
    sc.cell(r, 1, "Metric")
    for j, fy in enumerate(fys):
        for k, s in enumerate(SCENARIOS):
            sc.cell(r, 2 + j * 3 + k, f"FY{fy} {s}")
    expect = []
    for nm, lab in key:
        r += 1
        sc.cell(r, 1, lab)
        for j, fy in enumerate(fys):
            for k, s in enumerate(SCENARIOS):
                oc = get_column_letter(2 + outs.index((nm, fy)))
                c = sc.cell(r, 2 + j * 3 + k, f"=INDEX({oc}${th + 1}:{oc}${th + 3},ROWS($A$1:$A${k + 1}))")
                c.number_format = FMT["money"]
                expect.append((get_column_letter(2 + j * 3 + k) + str(r), results[s][2][fy][nm]))
    r += 2
    sc.cell(r, 1, "Covenant: minimum trailing-12-month DSCR at quarter-end, and quarters in breach").font = Font(bold=True)
    for k, s in enumerate(SCENARIOS):
        r += 1
        sc.cell(r, 1, s)
        sc.cell(r, 2, f"=INDEX(${get_column_letter(2 + nO)}${th + 1}:${get_column_letter(2 + nO)}${th + 3},ROWS($A$1:$A${k + 1}))").number_format = "0.00"
        sc.cell(r, 3, f"=INDEX(${lastc}${th + 1}:${lastc}${th + 3},ROWS($A$1:$A${k + 1}))").number_format = "0"
        sc.cell(r, 4, "quarter(s) in breach")
        mn = results[s][3]["min_dscr"]
        expect.append((f"B{r}", mn if mn is not None else "n/a"))
        expect.append((f"C{r}", len(results[s][3]["breaches"])))
    # visible: sensitivity
    r += 2
    sc.cell(r, 1, f"Sensitivity: each flagged driver moved by the step (scenario in use). Effect on cumulative net income and "
                  f"minimum cash ({ccy})").font = Font(bold=True)
    r += 1
    for h, cc in zip(("Driver", "Register source / confidence", "NI at -step", "NI at +step", "Min cash at -step",
                      "Min cash at +step", "Material?"), range(1, 8)):
        sc.cell(r, cc, h).font = Font(bold=True)
    r0s = r + 1
    for i, s_ in enumerate(sens):
        r += 1
        sc.cell(r, 1, s_["driver"])
        sc.cell(r, 2, s_["tag"])
        k = i + 1
        for cc, (tr, cl) in enumerate(((s1, "B"), (s1, "C"), (s2, "B"), (s2, "C")), start=3):
            sc.cell(r, cc, f"=INDEX(${cl}${tr + 1}:${cl}${tr + nS},ROWS($A$1:$A${k}))").number_format = FMT["money"]
        sc.cell(r, 7, f'=IF(MAX(ABS(C{r}-SUM({mr("net_income")})),ABS(D{r}-SUM({mr("net_income")})))>$B$9*SUM({mr("ebitda")}),'
                      f'"YES","no")')
        expect += [(f"C{r}", s_["ni_down"]), (f"D{r}", s_["ni_up"]), (f"E{r}", s_["mincash_down"]),
                   (f"F{r}", s_["mincash_up"]), (f"G{r}", "YES" if s_["material"] else "no")]
    wb.defined_names["SensList"] = DefinedName("SensList", attr_text=f"Scenarios!$A${r0s}:$A${max(r0s, r)}")
    sc["B7"] = '=IF(B4="","",INDEX(SensList,B4))'
    sc.column_dimensions["A"].width = 40
    sc.column_dimensions["B"].width = 30
    global LAST_SCEN_EXPECT
    LAST_SCEN_EXPECT = expect

    # ---- Register
    rg = wb.create_sheet("Assumptions Register")
    hdr = ["#", "Driver", "Scenario", "From", "To", "Value", "Unit", "Source", "Citation", "Confidence", "Notes",
           "Engine note", "Module", "Type"]
    for cc, h in enumerate(hdr, start=1):
        c = rg.cell(1, cc, h)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
    r = 2
    for e in m.register:
        for cc, k in enumerate(["row", "driver", "scenario", "from", "to", "value", "unit", "source", "citation",
                                "confidence", "notes", "engine_note", "module", "type"], start=1):
            x = rg.cell(r, cc, e[k] if not isinstance(e[k], (dt.date, dt.datetime)) else str(e[k])[:10])
            if cc in (1, 6) and isinstance(x.value, (int, float)):
                x.fill, x.font = YELLOW, BLUE           # the register as entered in the input file
        r += 1
    for e in m.generated_register:
        for cc, k in enumerate(["row", "driver", "scenario", "from", "to", "value", "unit", "source", "citation",
                                "confidence", "notes", "engine_note", "module", "type"], start=1):
            x = rg.cell(r, cc, e.get(k, ""))
            if cc in (1, 6) and isinstance(x.value, (int, float)):
                x.fill, x.font = YELLOW, BLUE           # the register as entered in the input file
        r += 1
    for cc, w in zip(range(1, 15), (4, 26, 10, 10, 10, 12, 10, 14, 50, 11, 40, 40, 8, 12)):
        rg.column_dimensions[get_column_letter(cc)].width = w

    os.makedirs(os.path.dirname(path), exist_ok=True)
    return brlib.safe_save(wb.save, path), mrow, arow


# ------------------------------------------------------------------------------------------------ main
def covenant(m, V):
    tested = [(m.periods[t - 1], V["dscr_ttm"][t]) for t in range(1, m.N + 1)
              if m.gen["is_quarter_end"][t] and m.gen["months_elapsed"][t] >= m.settings["cov_start"]
              and sum(V["debt_service"][max(1, t - 11):t + 1]) > 0]
    breaches = [p for t, p in enumerate(m.periods, start=1) if V["covenant_breach"][t] >= 1]
    lev = [(m.periods[t - 1], V["debt_ebitda_ttm"][t]) for t in range(1, m.N + 1)
           if m.gen["is_quarter_end"][t] and m.gen["months_elapsed"][t] >= m.settings["cov_start"]]
    return {"tested": tested, "min_dscr": min((d for _, d in tested), default=None), "breaches": breaches,
            "minimum_required": m.settings["min_dscr"],
            "leverage": {"tested": lev, "max": max((x for _, x in lev), default=None),
                         "maximum_allowed": m.settings["max_debt_ebitda"] or None,
                         "breaches": [p for t, p in enumerate(m.periods, start=1) if V["leverage_breach"][t] >= 1]}}


def sensitivity(m, base_V):
    """±10% on every driver that is MEDIUM/LOW/PLACEHOLDER in the register (Base or All rows)."""
    tags = {}
    for e in m.register:
        if e["scenario"] in ("All", "Base") and (e["confidence"] in ("MEDIUM", "LOW") or e["source"] == "PLACEHOLDER"):
            tags.setdefault(e["driver"], set()).add(f"{e['source']}/{e['confidence']}")
    base_ni = sum(base_V["net_income"][1:])
    base_ebitda = sum(base_V["ebitda"][1:])
    mat = abs(float(m.setup.get("sensitivity_materiality_pct_of_ebitda") or 0.05) * base_ebitda)
    out = []
    for d, tg in tags.items():
        if d not in m.drivers_meta:
            continue
        rs = {}
        for f in (0.9, 1.1):
            V, _ = m.run("Base", overrides={d: f})
            rs[f] = (sum(V["net_income"][1:]), min(V["cash"][1:]))
        out.append({"driver": d, "tag": ", ".join(sorted(tg)), "ni_down": rs[0.9][0], "ni_up": rs[1.1][0],
                    "mincash_down": rs[0.9][1], "mincash_up": rs[1.1][1],
                    "material": max(abs(rs[0.9][0] - base_ni), abs(rs[1.1][0] - base_ni)) > mat})
    out.sort(key=lambda s: -max(abs(s["ni_down"] - base_ni), abs(s["ni_up"] - base_ni)))
    return out, mat


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--engagement")
    ap.add_argument("--client", help="Client folder (default: active client / BR_CLIENT)")
    ap.add_argument("--outputs", help="Override the engagement output root (folder that gets 3_Plan/ and _handoff/)")
    ap.add_argument("--as-of", help="Run date (default today)")
    a = ap.parse_args(argv)
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()

    setup, opening, fa, register, season = read_input(a.input)
    for k in ("engagement_id", "client_name", "company_category", "start_period", "periods", "pack", "min_cash",
              "revolver_limit", "min_dscr"):
        if setup.get(k) in (None, ""):
            print(f"[{MODULE}] FAIL: 00_Plan_Setup is missing '{k}'")
            return 2
    if a.engagement:
        setup["engagement_id"] = a.engagement
    pack = json.load(open(os.path.join(ROOT, "packs", str(setup["pack"]).strip(), "pack.json"), encoding="utf-8"))
    m = Model(setup, opening, fa, register, season, pack, as_of)
    if any(p[0] == "FAIL" for p in m.problems):
        for p in m.problems:
            print(f"[{MODULE}] {p[0]}: {p[1]}")
        return 2

    # engine-generated register rows (tax table + calendar), so every number in the model has a source
    m.generated_register = []
    for name in ("corp_rate", "tot_rate", "wppf_rate", "dep_first_year_factor"):
        m.generated_register.append({"row": "", "driver": name, "scenario": "All", "from": m.periods[0], "to": m.periods[-1],
                                     "value": "per period", "unit": "", "source": "TAX-TABLE",
                                     "citation": "config/bangladesh-tax-tables.json: " + ", ".join(sorted(m.tax_entries)),
                                     "confidence": "HIGH", "notes": "", "engine_note": "", "module": MODULE, "type": "⚙ Script"})

    results = {}
    for s in SCENARIOS:
        V, D = m.run(s)
        results[s] = (V, D, m.annual(V, D), covenant(m, V))
    sens, mat = sensitivity(m, results["Base"][0])

    # checks
    checks = []
    for s in SCENARIOS:
        V = results[s][0]
        bs = max(abs(V["check_bs"][t]) for t in range(1, m.N + 1))
        cf = max(abs(V["check_cash"][t]) for t in range(1, m.N + 1))
        capped = [m.periods[t - 1] for t in range(1, m.N + 1) if V["check_revolver_cap"][t] >= 1]
        checks.append({"scenario": s, "check": "Balance sheet balances every month", "result": "PASS" if bs < 0.01 else "FAIL",
                       "detail": f"max abs difference {bs:.4f}"})
        checks.append({"scenario": s, "check": "Cash rolls forward every month", "result": "PASS" if cf < 0.01 else "FAIL",
                       "detail": f"max abs difference {cf:.4f}"})
        checks.append({"scenario": s, "check": "Cash at or above minimum (revolver capacity)",
                       "result": "PASS" if not capped else "WARN",
                       "detail": "always" if not capped else f"below minimum with revolver at limit in {', '.join(capped)}"})
        cov = results[s][3]
        if cov["leverage"]["maximum_allowed"]:
            lv = cov["leverage"]
            checks.append({"scenario": s, "check": f"Funded debt / EBITDA covenant (max {lv['maximum_allowed']:.2f}x, TTM at quarter-end)",
                           "result": "PASS" if not lv["breaches"] else "WARN",
                           "detail": (f"highest {lv['max']:.2f}x" if lv["max"] is not None and lv["max"] < 99 else
                                      "EBITDA not positive in at least one test" if lv["max"] is not None else "not testable")
                                     + ("" if not lv["breaches"] else f"; breach at {', '.join(lv['breaches'])}")})
        checks.append({"scenario": s, "check": f"DSCR covenant (min {cov['minimum_required']:.2f}x, TTM at quarter-end)",
                       "result": "PASS" if not cov["breaches"] else "WARN",
                       "detail": (f"min {cov['min_dscr']:.2f}x" if cov["min_dscr"] is not None
                                  else "not tested (no debt service, or fewer than 12 months)")
                                 + ("" if not cov["breaches"] else f"; breach at {', '.join(cov['breaches'])}")})
    for lvl, msg in m.problems:
        checks.append({"scenario": "All", "check": "Input / register", "result": "FAIL" if lvl == "FAIL" else "WARN",
                       "detail": msg})

    # outputs
    eng = str(setup["engagement_id"])
    ccy = setup.get("currency", "BDT")
    if a.outputs:
        root = a.outputs
    else:
        root = brlib.engagement_dir(eng, client=a.client, create=True)
    plan_dir, handoff = os.path.join(root, "3_Plan"), os.path.join(root, "_handoff")
    os.makedirs(plan_dir, exist_ok=True)
    os.makedirs(handoff, exist_ok=True)
    xlsx = os.path.join(plan_dir, f"{eng}_Plan_Model_{ccy}.xlsx")
    saved, mrow, arow = write_workbook(m, results, sens, xlsx, as_of)

    def ser(V):
        return {k: [round(x, 6) for x in v] for k, v in V.items()}

    projection = {
        "module": MODULE, "version": VERSION, "engagement": eng, "client": setup["client_name"], "currency": ccy,
        "framework": setup.get("framework", "IFRS"), "fofi_type": setup.get("fofi_type", "projection"),
        "pack": f"{pack['id']} v{pack['version']}", "company_category": m.category, "cashless": m.cashless,
        "wppf_rate": m.wppf_value, "exempt_share": m.settings["exempt_income_share"], "periods": m.periods, "generated": str(as_of),
        "entity_code": setup.get("entity_code") or setup["client_name"], "source_history": setup.get("source_history"),
        "lender_brief": setup.get("_lender_brief"),
        "audited_history": setup.get("_audited_history"),
        "bank_credit": setup.get("_bank_credit"),
        "stamp": stamp(setup, as_of), "settings": m.settings, "tax_entries": sorted(m.tax_entries),
        "scenarios": {s: {"monthly": ser(results[s][0]),
                          "annual": {str(fy): {k: round(v, 6) for k, v in row.items()} for fy, row in results[s][2].items()},
                          "covenant": results[s][3]} for s in SCENARIOS},
        "checks": checks, "sensitivity": sens, "sensitivity_materiality": mat,
        "workbook": os.path.basename(saved), "workbook_rows": {"model": mrow, "assumptions": arow},
        "workbook_checks": {"Scenarios": LAST_SCEN_EXPECT},
    }
    assumptions = {"module": MODULE, "engagement": eng, "generated": str(as_of), "register": m.register + m.generated_register,
                   "placeholders": [e for e in m.register if e["source"] == "PLACEHOLDER"],
                   "problems": [{"level": l, "message": x} for l, x in m.problems]}
    for name, obj in (("projection.json", projection), ("assumptions.json", assumptions)):
        brlib.safe_save(lambda p, o=obj: json.dump(o, open(p, "w", encoding="utf-8"), indent=1, default=str),
                        os.path.join(handoff, name))
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "projection_engine",
                                 "inputs": [os.path.basename(a.input), f"packs/{pack['id']}/pack.json",
                                            "config/bangladesh-tax-tables.json"],
                                 "outputs": [os.path.relpath(saved, root), "_handoff/projection.json",
                                             "_handoff/assumptions.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "PASS",
                                 "type": "⚙ Script"})

    print(f"[{MODULE}] Workbook:   {saved}")
    print(f"[{MODULE}] Hand-off:   {handoff}")
    for c in checks:
        print(f"[{MODULE}] {c['result']:4} {c['scenario']:8} {c['check']}: {c['detail']}")
    fy0 = sorted(results["Base"][2])[0]
    b = results["Base"][2][fy0]
    print(f"[{MODULE}] Base FY{fy0}: revenue {b['revenue']:,.0f}, EBITDA {b['ebitda']:,.0f}, net income "
          f"{b['net_income']:,.0f}, year-end cash {b['cash']:,.0f} {ccy}")
    return 1 if any(c["result"] == "FAIL" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
