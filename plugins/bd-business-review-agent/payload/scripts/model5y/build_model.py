"""Plan module (3) + Value module (4): 5-year integrated financial model, built from one formatted input file.

    python scripts/model5y/build_model.py --input <input.xlsx> [--client CLIENT] [--as-of YYYY-MM-DD]

Every number the client typed sits on the five input tabs (Company, Opening BS, Assumptions, Tax, Valuation Inputs).
Every other cell is a formula that traces back to them: scenario drivers -> operations -> fixed assets and tax ->
debt -> income statement -> balance sheet -> cash flow -> ratios and covenants -> valuation -> checks -> dashboard.
Output: <outputs>/<engagement>/3_Plan/<engagement>_5Y_Model_<CCY>.xlsx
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
import importlib
import json
import os
import sys

import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment
from openpyxl.worksheet.hyperlink import Hyperlink  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "industries"))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "report"))
import brlib  # noqa: E402
from core import Ctx, finalize_headers, q, write_years_header  # noqa: E402
from inputs import all_drivers, common_sections, read_inputs, render_all  # noqa: E402
from xl import (FILL_KPI, FMT, LABEL_COL, MUTED, NAVY, NOTE_COL, NYEARS, OPEN_COL, TEAL, font, header_band, label,  # noqa: E402
                note_block, ok_flag_format, section, setup_sheet, style_value, ycol)

MODULE, VERSION = "Plan", "1.0"
INDUSTRIES = {"retail-ecommerce": "retail_ecommerce", "Retail / e-commerce": "retail_ecommerce",
              "solar-pv": "solar_pv", "Solar PV / renewable power producer": "solar_pv",
              "oil-gas": "oil_gas", "Oil and gas exploration and production": "oil_gas",
              "utility-electric": "utility_electric", "Regulated electricity distribution utility": "utility_electric",
              "manufacturing": "manufacturing", "Manufacturing": "manufacturing",
              "construction": "construction", "Construction / contractors": "construction",
              "real-estate": "real_estate", "Real estate / income-producing property": "real_estate",
              "restaurants": "restaurants", "Restaurants / hospitality": "restaurants",
              "healthcare-dental": "healthcare_dental", "Healthcare / dental practice": "healthcare_dental",
              "professional-services": "professional_services", "Professional services": "professional_services",
              "saas": "saas", "SaaS / subscription software": "saas"}
TAB_CALC, TAB_OUT, TAB_VALUE, TAB_INFO = "4472C4", "2E7D32", "14808C", "7F7F7F"


def gm_label(gp):
    """'Gross profit' -> 'Gross margin'; 'Plant margin' -> 'Plant margin %'; 'Operating netback' -> 'Operating netback margin'."""
    if "profit" in gp:
        return gp.replace("profit", "margin")
    return gp + (" %" if "margin" in gp.lower() else " margin")


def load_firm():
    return json.load(open(os.path.join(ROOT, "config", "firm-profile.json"), encoding="utf-8"))


def calc_sheet(wb, title, subtitle, client, tab=TAB_CALC, note_label="Notes", opening_label="Opening"):
    ws = wb.create_sheet(title)
    setup_sheet(ws, title, subtitle, client, tab)
    return ws


# ---------------------------------------------------------------------------------------------- calc tabs
def build_drivers(c, wb, v, spec, client):
    ws = calc_sheet(wb, "Scenario Drivers", "Formulas: the selected scenario's value of every driver (Downside / Upside "
                    "fall back to Base where left blank). Do not type here; change the Assumptions tab.", client)
    ws["B4"] = "Scenario shown:"
    ws["B4"].font = font(NAVY, bold=True)
    c.cell_formula(ws, 4, OPEN_COL, lambda: c.s("scenario"), "text")
    write_years_header(c, ws, 6)
    c.use(ws, 7)
    ccy = v["company"]["currency"]
    for sec, ds in list(spec.SECTIONS) + common_sections(spec):
        c.section(sec)
        for dv in ds:
            k = dv["key"]

            def f(i, k=k):
                b, dn, up = c.ref("in_base:" + k, i), c.ref("in_down:" + k, i), c.ref("in_up:" + k, i)
                return f"CHOOSE({c.s('scenario_no')},{b},IF(ISBLANK({dn}),{b},{dn}),IF(ISBLANK({up}),{b},{up}))"
            op = (lambda k=k: c.ref("in_base:" + k, 0)) if dv.get("opening") else None
            c.line("drv:" + k, dv["label"], ccy if dv["unit"] == "CCY" else dv["unit"], dv["fmt"], f, opening=op)
        c.gap()
    ws.freeze_panes = "D7"
    return ws


def build_operations(c, wb, spec, client):
    ws = calc_sheet(wb, "Operations", f"Formulas: {spec.NAME} operating build — revenue, costs and capex from the "
                    "scenario drivers.", client)
    write_years_header(c, ws, 5)
    c.use(ws, 6)
    ops = spec.build_operations(c)
    ws.freeze_panes = "D6"
    return ws, ops


def build_fixed_assets_tax(c, wb, spec, ops, client):
    ws = calc_sheet(wb, "Fixed Assets & Tax", "Formulas: book depreciation (straight-line, half-year on additions), tax "
                    "depreciation by Third Schedule class (rates from the Tax tab), WPPF, and income tax: the higher of "
                    "regular tax and turnover tax, with excess turnover tax carried forward.", client)
    write_years_header(c, ws, 5)
    c.use(ws, 6)
    classes = [cl for cl, _ in spec.CLASSES]
    for cl, desc in spec.CLASSES:
        cap = ops["capex"][cl]
        ast = ops.get("assist", {}).get(cl)
        c.section(f"Class {cl} — {desc}")
        if ast:
            c.line(f"capex:{cl}", "Capital expenditure", "CCY", "money", lambda i, cap=cap: c.ref(cap, i))
            c.line(f"itc:{cl}", "Less: government grant (reduces cost)", "CCY", "money", lambda i, ast=ast: f"-{c.ref(ast, i)}")
            c.line(f"add:{cl}", "Net additions", "CCY", "money", lambda i, cl=cl: f"{c.ref('capex:' + cl, i)}+{c.ref('itc:' + cl, i)}",
                   kind="total")
        else:
            c.line(f"add:{cl}", "Additions (capex)", "CCY", "money", lambda i, cap=cap: c.ref(cap, i))
        c.line(f"gross:{cl}", "Gross cost, year-end", "CCY", "money",
               lambda i, cl=cl: f"{c.prev('gross:' + cl, i)}+{c.ref('add:' + cl, i)}", opening=lambda cl=cl: c.s(f"fa_gross:{cl}"))
        c.line(f"dep:{cl}", "Book depreciation", "CCY", "money",
               lambda i, cl=cl: f"MIN({c.prev('nbv:' + cl, i)}+{c.ref('add:' + cl, i)},({c.prev('gross:' + cl, i)}"
                                f"+{c.ref('add:' + cl, i)}/2)/{c.s(f'fa_life:{cl}')})")
        c.line(f"nbv:{cl}", "Net book value, year-end", "CCY", "money",
               lambda i, cl=cl: f"{c.prev('nbv:' + cl, i)}+{c.ref('add:' + cl, i)}-{c.ref('dep:' + cl, i)}",
               opening=lambda cl=cl: c.s(f"fa_nbv:{cl}"), kind="total")

        def taxdep_f(i, cl=cl):
            w, a, rt = c.prev('wdv:' + cl, i), c.ref('add:' + cl, i), c.s('dep_rate:' + cl)
            fy = c.ref('tax:first_year_factor', i)
            rb = f"MIN({w}+{a},{w}*{rt}+{a}*{rt}*{fy})"                  # reducing balance on the written-down value
            sl = f"MIN({w}+{a},({c.prev('gross:' + cl, i)}+{a})*{rt})"   # straight-line amortisation on cost
            # accelerated: year1 share of this year's additions + year2 share of last year's, plus the normal rate on
            # the pool of older assets (WDV less the unclaimed year-2 share); additions never enter the normal pool
            p = c.s("acc_prior:" + cl) if i == 1 else c.ref("add:" + cl, i - 1)
            y1, y2 = c.s("acc_y1"), c.s("acc_y2")
            ac = f"MIN({w}+{a},({w}-{y2}*{p})*{rt}+{y1}*{a}+{y2}*{p})"
            return f'IF({c.s("acc:" + cl)}="Yes",{ac},IF({c.s("dep_method:" + cl)}="Straight line",{sl},{rb}))'
        c.line(f"taxdep:{cl}", "Tax depreciation claimed (Third Schedule)", "CCY", "money", taxdep_f)
        c.line(f"wdv:{cl}", "Tax written-down value (WDV), year-end", "CCY", "money",
               lambda i, cl=cl: f"{c.prev('wdv:' + cl, i)}+{c.ref('add:' + cl, i)}-{c.ref('taxdep:' + cl, i)}",
               opening=lambda cl=cl: c.s(f"fa_wdv:{cl}"), kind="total")
        c.gap()
    c.section("All classes")
    plus = lambda pre, i: "+".join(c.ref(f"{pre}:{cl}", i) for cl in classes)  # noqa: E731
    has_itc = bool(ops.get("assist"))
    c.line("capex_all", "Total capital expenditure", "CCY", "money",
           lambda i: "+".join(c.ref(f"{'capex' if ops.get('assist', {}).get(cl) else 'add'}:{cl}", i) for cl in classes))
    if has_itc:
        c.line("itc_all", "Government grants earned", "CCY", "money",
               lambda i: "+".join(c.ref(ops["assist"][cl], i) for cl in classes if ops["assist"].get(cl)))
    c.line("add_all", "Net additions to PP&E", "CCY", "money", lambda i: plus("add", i))
    c.line("dep_total", "Total book depreciation", "CCY", "money", lambda i: plus("dep", i))
    c.line("nbv_total", "Property, plant and equipment (net)", "CCY", "money", lambda i: plus("nbv", i),
           opening=lambda: plus("nbv", 0), kind="total")
    c.line("taxdep_total", "Total tax depreciation", "CCY", "money", lambda i: plus("taxdep", i))
    c.line("wdv_total", "Total tax written-down value", "CCY", "money", lambda i: plus("wdv", i), opening=lambda: plus("wdv", 0),
           kind="total")
    c.gap()
    exempt = (lambda i: f'IF({c.s(spec.EXEMPTION_SWITCH)}="Yes",{c.ref("tax:exempt_share", i)},0)') \
        if getattr(spec, "EXEMPTION_SWITCH", None) else (lambda i: c.ref("tax:exempt_share", i))
    c.section("Workers' Profit Participation Fund (Bangladesh Labour Act 2006)")
    c.line("wppf_base", "Profit before WPPF and income tax (Income Statement)", "CCY", "money", lambda i: c.ref("pbw", i))
    c.line("wppf", "WPPF: rate × profit (nil in a loss year)", "CCY", "money",
           lambda i: f"{c.ref('tax:wppf_rate', i)}*MAX(0,{c.ref('wppf_base', i)})", kind="total")
    c.gap()
    c.section("Corporate income tax (Income Tax Act 2023)")
    c.line("tx_ebt", "Income before tax (Income Statement)", "CCY", "money", lambda i: c.ref("ebt", i))
    c.line("tx_dep", "Add back: book depreciation", "CCY", "money", lambda i: c.ref("dep_total", i))
    c.line("tx_taxdep", "Less: tax depreciation", "CCY", "money", lambda i: f"-{c.ref('taxdep_total', i)}")
    c.line("tx_before_loss", "Taxable income before losses brought forward", "CCY", "money",
           lambda i: f"SUM({c.ref('tx_ebt', i)}:{c.ref('tx_taxdep', i)})", kind="total")
    c.line("loss_used", "Business losses brought forward, applied", "CCY", "money",
           lambda i: f"-MIN({c.prev('loss_pool', i)},MAX(0,{c.ref('tx_before_loss', i)}))")
    c.line("taxable", "Taxable income", "CCY", "money",
           lambda i: f"MAX(0,{c.ref('tx_before_loss', i)})+{c.ref('loss_used', i)}", kind="total")
    c.line("loss_pool", "Business losses carried forward, year-end (6-year limit)", "CCY", "money",
           lambda i: f"{c.prev('loss_pool', i)}+{c.ref('loss_used', i)}+MAX(0,-{c.ref('tx_before_loss', i)})",
           opening=lambda: c.s("open:loss_pool"))
    c.line("tx_exempt", "Share of income exempt from tax", "%", "pct", exempt)
    c.line("tx_regular", "Regular tax: taxable income × corporate rate", "CCY", "money",
           lambda i: f"{c.ref('taxable', i)}*{c.ref('tax:corp_rate', i)}*(1-{c.ref('tx_exempt', i)})")
    c.line("tx_turnover", "Turnover tax: gross receipts (revenue) × turnover rate", "CCY", "money",
           lambda i: f"{c.ref('is_revenue', i)}*{c.ref('tax:tot_rate', i)}*(1-{c.ref('tx_exempt', i)})")
    c.line("tot_credit", "Excess turnover tax carried forward, year-end", "CCY", "money",
           lambda i: (f"{c.prev('tot_credit', i)}-MAX(0,MIN({c.prev('tot_credit', i)},{c.ref('tx_regular', i)}-"
                      f"{c.ref('tx_turnover', i)}))+MAX(0,{c.ref('tx_turnover', i)}-{c.ref('tx_regular', i)})"),
           opening=lambda: c.s("open:tot_credit"))
    c.line("tax_current", "Current income tax: higher of turnover tax and regular tax less credit", "CCY", "money",
           lambda i: f"MAX({c.ref('tx_turnover', i)},{c.ref('tx_regular', i)}-{c.prev('tot_credit', i)})", kind="grand")
    c.line("tax_turnover_binds", "Turnover tax is the binding tax (1 = yes)", "", "count",
           lambda i: f"IF({c.ref('tx_turnover', i)}>{c.ref('tx_regular', i)}-{c.prev('tot_credit', i)},1,0)")
    c.gap()
    c.section("Deferred tax (IAS 12 / IFRS for SMEs section 29)")
    c.line("dt_close", "Deferred tax liability: corporate rate × (book NBV − tax WDV)", "CCY", "money",
           lambda i: f"{c.ref('tax:corp_rate', i)}*(1-{c.ref('tx_exempt', i)})*({c.ref('nbv_total', i)}-{c.ref('wdv_total', i)})",
           opening=lambda: c.s("open:deferred_tax"), kind="total")
    c.line("tax_deferred", "Deferred tax expense / (credit)", "CCY", "money",
           lambda i: f"{c.ref('dt_close', i)}-{c.prev('dt_close', i)}")
    c.line("tax_effective", "Effective rate on income before tax (current + deferred)", "%", "pct",
           lambda i: f"IF({c.ref('tx_ebt', i)}<=0,0,({c.ref('tax_current', i)}+{c.ref('tax_deferred', i)})/{c.ref('tx_ebt', i)})")
    ws.freeze_panes = "D6"
    return ws


def build_debt(c, wb, client):
    ws = calc_sheet(wb, "Debt", "Formulas: term loan, revolving credit facility (drawn automatically to keep cash at "
                    "the minimum) and interest. Revolver and cash interest use opening balances, so the model has no "
                    "circular references.", client)
    write_years_header(c, ws, 5)
    c.use(ws, 6)
    c.section("Term loan")
    c.line("term_draw", "New borrowing", "CCY", "money", lambda i: c.d("term_draw", i))
    c.line("term_repay", "Scheduled repayment", "CCY", "money",
           lambda i: f"MIN({c.prev('term_close', i)}+{c.ref('term_draw', i)},{c.d('term_repayment', i)})")
    c.line("term_close", "Balance, year-end", "CCY", "money",
           lambda i: f"{c.prev('term_close', i)}+{c.ref('term_draw', i)}-{c.ref('term_repay', i)}",
           opening=lambda: c.s("open:term_loan"), kind="total")
    c.line("term_interest", "Interest (on average balance)", "CCY", "money",
           lambda i: f"AVERAGE({c.prev('term_close', i)},{c.ref('term_close', i)})*{c.d('term_rate', i)}")
    c.gap()
    c.section("Revolving credit facility")
    c.line("rev_limit", "Facility limit", "CCY", "money", lambda i: c.s("revolver_limit"))
    c.line("rev_cash_pre", "Cash before revolver (Cash Flow)", "CCY", "money", lambda i: c.ref("cash_pre", i))
    c.line("rev_close", "Balance, year-end", "CCY", "money",
           lambda i: f"MIN({c.ref('rev_limit', i)},MAX(0,{c.prev('rev_close', i)}+{c.s('min_cash')}-{c.ref('rev_cash_pre', i)}))",
           opening=lambda: c.s("open:revolver"), kind="total")
    c.line("rev_change", "Draw / (repayment)", "CCY", "money", lambda i: f"{c.ref('rev_close', i)}-{c.prev('rev_close', i)}")
    c.line("rev_headroom", "Undrawn headroom", "CCY", "money", lambda i: f"{c.ref('rev_limit', i)}-{c.ref('rev_close', i)}")
    c.line("rev_interest", "Interest (on opening balance)", "CCY", "money",
           lambda i: f"{c.prev('rev_close', i)}*{c.d('revolver_rate', i)}")
    c.gap()
    c.section("Cash")
    c.line("cash_interest", "Interest earned on cash (on opening balance)", "CCY", "money",
           lambda i: f"MAX(0,{c.prev('bs_cash', i)})*{c.d('cash_rate', i)}")
    c.line("debt_total", "Funded debt, year-end", "CCY", "money",
           lambda i: f"{c.ref('term_close', i)}+{c.ref('rev_close', i)}",
           opening=lambda: f"{c.ref('term_close', 0)}+{c.ref('rev_close', 0)}", kind="total")
    ws.freeze_panes = "D6"
    return ws


def build_income_statement(c, wb, ops, client):
    ws = calc_sheet(wb, "Income Statement", "Formulas: statement of income for the selected scenario.", client, TAB_OUT)
    write_years_header(c, ws, 5, opening_label="")
    c.use(ws, 6)
    r = lambda k, i: c.ref(k, i)  # noqa: E731
    c.line("is_revenue", "Revenue", "CCY", "money", lambda i: r(ops["revenue"], i), kind="total")
    c.line("is_growth", "Growth", "%", "pct", lambda i: f"IF(OR(ISBLANK({c.prev('is_revenue', i)}),{c.prev('is_revenue', i)}=0),0,"
           f"{r('is_revenue', i)}/{c.prev('is_revenue', i)}-1)" if i > 1 else '""')
    c.gap()
    for k, text in ops["cogs_lines"]:
        c.line("is_" + k, text, "CCY", "money", lambda i, k=k: r(k, i))
    first, last = "is_" + ops["cogs_lines"][0][0], "is_" + ops["cogs_lines"][-1][0]
    c.line("is_cogs", ops.get("cogs_label", "Cost of sales"), "CCY", "money", lambda i, a=first, b=last: f"SUM({r(a, i)}:{r(b, i)})", kind="total")
    c.line("is_gross_profit", ops.get("gp_label", "Gross profit"), "CCY", "money", lambda i: f"{r('is_revenue', i)}-{r('is_cogs', i)}", kind="total")
    c.line("is_gm", gm_label(ops.get("gp_label", "Gross profit")), "%", "pct", lambda i: f"IF({r('is_revenue', i)}=0,0,{r('is_gross_profit', i)}/{r('is_revenue', i)})")
    c.gap()
    for k, text in ops["opex_lines"]:
        c.line("is_" + k, text, "CCY", "money", lambda i, k=k: r(k, i))
    first, last = "is_" + ops["opex_lines"][0][0], "is_" + ops["opex_lines"][-1][0]
    c.line("is_opex", ops.get("opex_label", "Operating expenses"), "CCY", "money", lambda i, a=first, b=last: f"SUM({r(a, i)}:{r(b, i)})", kind="total")
    c.gap()
    c.line("ebitda", "EBITDA", "CCY", "money", lambda i: f"{r('is_gross_profit', i)}-{r('is_opex', i)}", kind="grand")
    c.line("is_ebitda_margin", "EBITDA margin", "%", "pct", lambda i: f"IF({r('is_revenue', i)}=0,0,{r('ebitda', i)}/{r('is_revenue', i)})")
    c.line("is_dep", "Depreciation", "CCY", "money", lambda i: r("dep_total", i))
    c.line("ebit", "Operating income (EBIT)", "CCY", "money", lambda i: f"{r('ebitda', i)}-{r('is_dep', i)}", kind="total")
    c.line("is_int_term", "Interest on term loan", "CCY", "money", lambda i: r("term_interest", i))
    c.line("is_int_rev", "Interest on revolver", "CCY", "money", lambda i: r("rev_interest", i))
    c.line("is_int_income", "Interest income", "CCY", "money", lambda i: r("cash_interest", i))
    c.line("pbw", "Profit before WPPF and income taxes", "CCY", "money",
           lambda i: f"{r('ebit', i)}-{r('is_int_term', i)}-{r('is_int_rev', i)}+{r('is_int_income', i)}", kind="total")
    c.line("is_wppf", "Workers' Profit Participation Fund", "CCY", "money", lambda i: r("wppf", i))
    c.line("ebt", "Income before income taxes", "CCY", "money", lambda i: f"{r('pbw', i)}-{r('is_wppf', i)}", kind="total")
    c.line("is_tax", "Current income taxes", "CCY", "money", lambda i: r("tax_current", i))
    c.line("is_tax_def", "Deferred income taxes", "CCY", "money", lambda i: r("tax_deferred", i))
    c.line("net_income", "Net income", "CCY", "money", lambda i: f"{r('ebt', i)}-{r('is_tax', i)}-{r('is_tax_def', i)}",
           kind="grand")
    c.line("is_net_margin", "Net margin", "%", "pct", lambda i: f"IF({r('is_revenue', i)}=0,0,{r('net_income', i)}/{r('is_revenue', i)})")
    ws.freeze_panes = "D6"
    return ws


def build_balance_sheet(c, wb, ops, client):
    ws = calc_sheet(wb, "Balance Sheet", "Formulas: statement of financial position at each year-end. Opening column = the "
                    "Opening BS tab.", client, TAB_OUT)
    write_years_header(c, ws, 5)
    c.use(ws, 6)
    r, p, d = c.ref, c.prev, c.d
    days = lambda: c.s("days_in_year")  # noqa: E731
    o = lambda k: (lambda: c.s("open:" + k))  # noqa: E731
    c.section("Assets")
    c.line("bs_cash", "Cash", "CCY", "money", lambda i: r("cf_cash_close", i), opening=o("cash"))
    c.line("bs_ar", "Accounts receivable", "CCY", "money", lambda i: f"{r(ops['ar_base'], i)}*{d('dso_days', i)}/{days()}", opening=o("ar"))
    if ops.get("inventory_base"):
        c.line("bs_inv", "Inventory", "CCY", "money", lambda i: f"{r(ops['inventory_base'], i)}*{d('dio_days', i)}/{days()}", opening=o("inventory"))
    c.line("bs_prepaid", "Prepaid expenses", "CCY", "money", lambda i: d("prepaid", i), opening=o("prepaid"))
    lastca = "bs_prepaid"
    if ops.get("assist"):
        c.line("bs_itc_recv", "Government grants receivable", "CCY", "money", lambda i: r("itc_all", i), opening=o("other_recv"),
               note="Grant earned this year, received the next year")
        lastca = "bs_itc_recv"
    for key, label, side in ops.get("extra_bs", []):
        if side == "asset":
            c.line("bs_x:" + key, label, "CCY", "money", lambda i, key=key: r(key, i), opening=o(key))
            lastca = "bs_x:" + key
    c.line("bs_current_assets", "Total current assets", "CCY", "money", lambda i: f"SUM({r('bs_cash', i)}:{r(lastca, i)})",
           opening=lambda: f"SUM({r('bs_cash', 0)}:{r(lastca, 0)})", kind="total")
    c.line("bs_ppe", "Property, plant and equipment (net)", "CCY", "money", lambda i: r("nbv_total", i), opening=o("ppe"))
    land = ops.get("land_in")
    if land:
        c.line("bs_land", "Land (at cost, not depreciated)", "CCY", "money", lambda i: f"{p('bs_land', i)}+{r(land, i)}", opening=o("land"))
    c.line("bs_assets", "Total assets", "CCY", "money",
           lambda i: f"{r('bs_current_assets', i)}+{r('bs_ppe', i)}" + (f"+{r('bs_land', i)}" if land else ""),
           opening=lambda: f"{r('bs_current_assets', 0)}+{r('bs_ppe', 0)}" + (f"+{r('bs_land', 0)}" if land else ""), kind="grand")
    c.gap()
    c.section("Liabilities")
    c.line("bs_ap", "Accounts payable and accrued liabilities", "CCY", "money",
           lambda i: f"{r(ops['ap_base'], i)}*{d('dpo_days', i)}/{days()}", opening=o("ap"))
    for key, label, side in ops.get("extra_bs", []):
        if side == "liability":
            c.line("bs_x:" + key, label, "CCY", "money", lambda i, key=key: r(key, i), opening=o(key))
    c.line("bs_tax_payable", "Income taxes payable", "CCY", "money", lambda i: f"{r('is_tax', i)}*{d('tax_unpaid_pct', i)}",
           opening=o("tax_payable"))
    c.line("bs_wppf", "Workers' Profit Participation Fund payable", "CCY", "money", lambda i: r("is_wppf", i),
           opening=o("wppf_payable"), note="The year's WPPF, paid within nine months of the year-end")
    c.line("bs_deferred_tax", "Deferred tax liability (negative = asset)", "CCY", "money", lambda i: r("dt_close", i),
           opening=o("deferred_tax"))
    c.line("bs_revolver", "Revolving credit facility", "CCY", "money", lambda i: r("rev_close", i), opening=o("revolver"))
    c.line("bs_term", "Term loan", "CCY", "money", lambda i: r("term_close", i), opening=o("term_loan"))
    c.line("bs_liabilities", "Total liabilities", "CCY", "money", lambda i: f"SUM({r('bs_ap', i)}:{r('bs_term', i)})",
           opening=lambda: f"SUM({r('bs_ap', 0)}:{r('bs_term', 0)})", kind="total")
    c.gap()
    c.section("Shareholders' equity")
    c.line("bs_share_capital", "Share capital", "CCY", "money", lambda i: f"{p('bs_share_capital', i)}+{d('equity_issued', i)}",
           opening=o("share_capital"))
    c.line("bs_re", "Retained earnings", "CCY", "money", lambda i: f"{p('bs_re', i)}+{r('net_income', i)}-{d('dividends', i)}",
           opening=o("retained_earnings"))
    c.line("bs_equity", "Total equity", "CCY", "money", lambda i: f"{r('bs_share_capital', i)}+{r('bs_re', i)}",
           opening=lambda: f"{r('bs_share_capital', 0)}+{r('bs_re', 0)}", kind="total")
    c.line("bs_le", "Total liabilities and equity", "CCY", "money", lambda i: f"{r('bs_liabilities', i)}+{r('bs_equity', i)}",
           opening=lambda: f"{r('bs_liabilities', 0)}+{r('bs_equity', 0)}", kind="grand")
    c.gap()
    c.line("bs_check", "Check: assets − liabilities − equity (must be zero)", "CCY", "money",
           lambda i: f"ROUND({r('bs_assets', i)}-{r('bs_le', i)},2)", opening=lambda: f"ROUND({r('bs_assets', 0)}-{r('bs_le', 0)},2)")
    ws.freeze_panes = "D6"
    return ws


def build_cash_flow(c, wb, ops, client):
    ws = calc_sheet(wb, "Cash Flow", "Formulas: statement of cash flows (indirect method).", client, TAB_OUT)
    write_years_header(c, ws, 5, opening_label="")
    c.use(ws, 6)
    r, p = c.ref, c.prev
    c.section("Operating activities")
    c.line("cf_ni", "Net income", "CCY", "money", lambda i: r("net_income", i))
    c.line("cf_dep", "Depreciation", "CCY", "money", lambda i: r("is_dep", i))
    c.line("cf_ar", "(Increase) / decrease in receivables", "CCY", "money", lambda i: f"{p('bs_ar', i)}-{r('bs_ar', i)}")
    if ops.get("inventory_base"):
        c.line("cf_inv", "(Increase) / decrease in inventory", "CCY", "money", lambda i: f"{p('bs_inv', i)}-{r('bs_inv', i)}")
    c.line("cf_prepaid", "(Increase) / decrease in prepaid expenses", "CCY", "money", lambda i: f"{p('bs_prepaid', i)}-{r('bs_prepaid', i)}")
    c.line("cf_ap", "Increase / (decrease) in payables", "CCY", "money", lambda i: f"{r('bs_ap', i)}-{p('bs_ap', i)}")
    for key, label, side in ops.get("extra_bs", []):
        k = "bs_x:" + key
        if side == "asset":
            c.line("cf_x:" + key, f"(Increase) / decrease in {label.lower()}", "CCY", "money", lambda i, k=k: f"{p(k, i)}-{r(k, i)}")
        else:
            c.line("cf_x:" + key, f"Increase / (decrease) in {label.lower()}", "CCY", "money", lambda i, k=k: f"{r(k, i)}-{p(k, i)}")
    c.line("cf_tax", "Increase / (decrease) in income taxes payable", "CCY", "money",
           lambda i: f"{r('bs_tax_payable', i)}-{p('bs_tax_payable', i)}")
    c.line("cf_wppf", "Increase / (decrease) in WPPF payable", "CCY", "money",
           lambda i: f"{r('bs_wppf', i)}-{p('bs_wppf', i)}")
    c.line("cf_deftax", "Deferred income taxes (non-cash)", "CCY", "money", lambda i: r("is_tax_def", i))
    c.line("cfo", "Cash from operating activities", "CCY", "money", lambda i: f"SUM({r('cf_ni', i)}:{r('cf_deftax', i)})", kind="total")
    c.gap()
    c.section("Investing activities")
    if ops.get("assist") or ops.get("land_in"):
        inv_keys = ["cf_capex"]
        c.line("cf_capex", "Purchase of property, plant and equipment", "CCY", "money", lambda i: f"-{r('capex_all', i)}")
        if ops.get("land_in"):
            c.line("cf_land", "Purchase of land", "CCY", "money", lambda i: f"-{r(ops['land_in'], i)}")
            inv_keys.append("cf_land")
        if ops.get("assist"):
            c.line("cf_itc", "Government grants received", "CCY", "money", lambda i: p("bs_itc_recv", i))
            inv_keys.append("cf_itc")
        c.line("cfi", "Cash used in investing activities", "CCY", "money", lambda i: "+".join(r(k, i) for k in inv_keys), kind="total")
    else:
        c.line("cfi", "Purchase of property, plant and equipment", "CCY", "money", lambda i: f"-{r('capex_all', i)}", kind="total")
    c.gap()
    c.section("Financing activities")
    c.line("cf_term_draw", "Term-loan borrowing", "CCY", "money", lambda i: r("term_draw", i))
    c.line("cf_term_repay", "Term-loan repayment", "CCY", "money", lambda i: f"-{r('term_repay', i)}")
    c.line("cf_dividends", "Dividends paid", "CCY", "money", lambda i: f"-{c.d('dividends', i)}")
    c.line("cf_equity", "Shares issued", "CCY", "money", lambda i: c.d("equity_issued", i))
    c.line("cash_pre", "Memo: cash before revolver", "CCY", "money",
           lambda i: f"{p('bs_cash', i)}+{r('cfo', i)}+{r('cfi', i)}+SUM({r('cf_term_draw', i)}:{r('cf_equity', i)})",
           note="Used by the Debt tab to size the revolver")
    c.line("cf_revolver", "Revolver draw / (repayment)", "CCY", "money", lambda i: r("rev_change", i))
    c.line("cff", "Cash from financing activities", "CCY", "money",
           lambda i: f"SUM({r('cf_term_draw', i)}:{r('cf_equity', i)})+{r('cf_revolver', i)}", kind="total")
    c.gap()
    c.line("cf_net", "Net change in cash", "CCY", "money", lambda i: f"{r('cfo', i)}+{r('cfi', i)}+{r('cff', i)}", kind="total")
    c.line("cf_cash_open", "Cash, beginning of year", "CCY", "money", lambda i: p("bs_cash", i))
    c.line("cf_cash_close", "Cash, end of year", "CCY", "money", lambda i: f"{r('cf_cash_open', i)}+{r('cf_net', i)}", kind="grand")
    c.gap()
    c.line("fcf", "Free cash flow (operating less investing cash flows)", "CCY", "money", lambda i: f"{r('cfo', i)}+{r('cfi', i)}")
    ws.freeze_panes = "D6"
    return ws


def build_ratios(c, wb, ops, client):
    ws = calc_sheet(wb, "Ratios & Covenants", "Formulas: key ratios and lender covenant tests on fiscal-year figures.",
                    client, TAB_OUT)
    write_years_header(c, ws, 5, opening_label="")
    c.use(ws, 6)
    r, p = c.ref, c.prev
    c.section("Growth and profitability")
    c.line("rt_growth", "Revenue growth", "%", "pct", lambda i: r("is_growth", i))
    c.line("rt_gm", "Gross margin", "%", "pct", lambda i: r("is_gm", i))
    c.line("rt_ebitda_m", "EBITDA margin", "%", "pct", lambda i: r("is_ebitda_margin", i))
    c.line("rt_net_m", "Net margin", "%", "pct", lambda i: r("is_net_margin", i))
    c.line("rt_roe", "Return on average equity", "%", "pct",
           lambda i: f"IF(AVERAGE({p('bs_equity', i)},{r('bs_equity', i)})<=0,0,{r('net_income', i)}/AVERAGE({p('bs_equity', i)},{r('bs_equity', i)}))")
    for k, text, fmt in ops.get("kpis", []):
        c.line("rt_" + k, text, "", fmt, lambda i, k=k: r(k, i))
    c.gap()
    c.section("Liquidity and working capital")
    c.line("rt_current", "Current ratio", "x", "ratio",
           lambda i: f"IF(({r('bs_ap', i)}+{r('bs_tax_payable', i)}+{r('bs_wppf', i)}+{r('bs_revolver', i)})=0,0,"
                     f"{r('bs_current_assets', i)}/({r('bs_ap', i)}+{r('bs_tax_payable', i)}+{r('bs_wppf', i)}+{r('bs_revolver', i)}))")
    inv = ops.get("inventory_base")
    xs = ops.get("extra_bs", [])

    def xadj(i):
        return "".join(("+" if sd == "asset" else "-") + r("bs_x:" + k, i) for k, _, sd in xs)
    c.line("rt_nwc", "Net working capital (receivables + inventory + prepaids − payables)" if inv else
           "Net working capital (receivables + prepaids − payables)", "CCY", "money",
           lambda i: f"{r('bs_ar', i)}+{r('bs_inv', i) + '+' if inv else ''}{r('bs_prepaid', i)}-{r('bs_ap', i)}{xadj(i)}",
           opening=lambda: f"{r('bs_ar', 0)}+{r('bs_inv', 0) + '+' if inv else ''}{r('bs_prepaid', 0)}-{r('bs_ap', 0)}{xadj(0)}")
    c.line("rt_min_cash", "Cash vs minimum", "", "text", lambda i: f'IF({r("bs_cash", i)}>={c.s("min_cash")}-1,"OK","SHORTFALL")')
    c.gap()
    c.section("Lender covenants")
    c.line("rt_cash_tax", "Cash taxes paid", "CCY", "money", lambda i: f"{p('bs_tax_payable', i)}+{r('is_tax', i)}-{r('bs_tax_payable', i)}")
    c.line("rt_debt_service", "Debt service (interest + scheduled principal)", "CCY", "money",
           lambda i: f"{r('is_int_term', i)}+{r('is_int_rev', i)}+{r('term_repay', i)}")
    c.line("rt_dscr", "Debt service coverage (EBITDA − cash taxes) ÷ debt service", "x", "ratio",
           lambda i: f"IF({r('rt_debt_service', i)}=0,0,({r('ebitda', i)}-{r('rt_cash_tax', i)})/{r('rt_debt_service', i)})")
    c.line("rt_dscr_test", "DSCR covenant test", "", "text",
           lambda i: f'IF({r("rt_debt_service", i)}=0,"n/a",IF({r("rt_dscr", i)}>={c.s("min_dscr")},"OK","BREACH"))')
    c.line("rt_lev", "Funded debt ÷ EBITDA", "x", "ratio",
           lambda i: f"IF({r('ebitda', i)}<=0,0,{r('debt_total', i)}/{r('ebitda', i)})")
    c.line("rt_lev_test", "Leverage covenant test", "", "text",
           lambda i: f'IF({r("debt_total", i)}=0,"n/a",IF({r("ebitda", i)}<=0,"BREACH",IF({r("rt_lev", i)}<={c.s("max_debt_ebitda")},"OK","BREACH")))')
    c.line("rt_headroom", "Revolver headroom", "CCY", "money", lambda i: r("rev_headroom", i))
    for k in ("rt_min_cash", "rt_dscr_test", "rt_lev_test"):
        row = c.rows[k][1]
        ok_flag_format(ws, f"E{row}:I{row}")
        for col in "EFGHI":
            ws[f"{col}{row}"].alignment = Alignment(horizontal="center")
    ws.freeze_panes = "D6"
    return ws


# ---------------------------------------------------------------------------------------------- valuation
def build_valuation(c, wb, spec, ops, client, firm, eng, as_of):
    methods = getattr(spec, "METHODS", ("dcf", "ccf", "market"))
    finite = getattr(spec, "TERMINAL", "perpetuity") == "finite"
    names = {"dcf": "DCF" + (" (finite asset life)" if finite else ""), "ccf": "capitalized cash flow (tax-depreciation shield)",
             "market": "market multiples"}
    ws = calc_sheet(wb, "Valuation", "Formulas: valuation-support analysis on the selected scenario — "
                    + ", ".join(names[m] for m in methods) + ".", client, TAB_VALUE)
    ws["B4"] = (f"Prepared by: Value module v1.0 · Advisory Suite · {as_of} · Engagement {eng} · "
                + firm["disclaimers"]["valuation_support"])
    ws["B4"].font = font(MUTED, italic=True, size=9)
    r0 = 6
    header_band(ws, r0, ["1. Discount rate (weighted average cost of capital)", "", "Value"])
    header_band(ws, r0, ["How it is built"], first_col=NOTE_COL)
    row = r0 + 1
    scal = []

    def scalar(key, text, fmt, f, note="", kind="formula"):
        nonlocal row
        label(ws, row, text, "", note=note, bold=kind in ("total", "grand"))
        c.cell_formula(ws, row, OPEN_COL, f, fmt, kind)
        c.set_scalar(key, ws, row, OPEN_COL)
        scal.append(row)
        row += 1
    v = lambda k: c.s("val:" + k)  # noqa: E731
    scalar("ke", "Cost of equity", "pct2", lambda: f"{v('risk_free')}+{v('beta')}*{v('equity_risk_premium')}+{v('size_premium')}+{v('csrp')}",
           "Risk-free + beta × equity risk premium + size premium + company-specific premium")
    scalar("t_val", "Tax rate for valuation (corporate rate, FY1)", "pct2",
           lambda: f"{c.ref('tax:corp_rate', 1)}*(1-{c.ref('tx_exempt', 1)})",
           "The company category rate on the Tax tab (after any exemption); turnover tax is a floor not modelled here")
    scalar("wppf_val", "WPPF rate for valuation (FY1)", "pct2", lambda: c.ref("tax:wppf_rate", 1),
           "Workers' Profit Participation Fund on operating profit; deductible for tax")
    scalar("kd_at", "After-tax cost of debt", "pct2", lambda: f"{v('kd_pretax')}*(1-{c.s('t_val')})")
    scalar("wacc", "WACC", "pct2", lambda: f"(1-{v('debt_weight')})*{c.s('ke')}+{v('debt_weight')}*{c.s('kd_at')}",
           "Equity weight × cost of equity + debt weight × after-tax cost of debt", kind="total")
    scalar("g", "Long-term growth", "pct2", lambda: v("terminal_growth"))
    scalar("net_debt", "Net debt at valuation date (term loan + revolver − cash)", "money",
           lambda: f"{c.s('open:term_loan')}+{c.s('open:revolver')}-{c.s('open:cash')}", "From the Opening BS tab")
    row += 1

    # ---- DCF
    write_years_header(c, ws, row, opening_label="")
    ws.cell(row, LABEL_COL, "2. Discounted cash flow (unlevered)").font = font("FFFFFF", bold=True)
    c.use(ws, row + 1)
    r, p = c.ref, c.prev
    c.line("v_ebit", "Operating income (EBIT)", "CCY", "money", lambda i: r("ebit", i))
    c.line("v_wppf", "Less: WPPF on operating profit", "CCY", "money",
           lambda i: f"-{c.ref('tax:wppf_rate', i)}*MAX(0,{r('v_ebit', i)})")
    c.line("v_tax", "Less: tax on EBIT after WPPF", "CCY", "money", lambda i: f"-({r('v_ebit', i)}+{r('v_wppf', i)})*{c.s('t_val')}")
    c.line("v_nopat", "Net operating profit after WPPF and tax", "CCY", "money",
           lambda i: f"{r('v_ebit', i)}+{r('v_wppf', i)}+{r('v_tax', i)}", kind="total")
    c.line("v_dep", "Add: depreciation", "CCY", "money", lambda i: r("is_dep", i))
    c.line("v_capex", "Less: capital expenditure", "CCY", "money", lambda i: f"-{r('capex_all', i)}")
    if ops.get("land_in"):
        c.line("v_land", "Less: land purchases", "CCY", "money", lambda i: f"-{r(ops['land_in'], i)}")
    if ops.get("assist"):
        c.line("v_itc", "Add: government grants received", "CCY", "money", lambda i: r("cf_itc", i))
    c.line("v_nwc", "Less: increase in net working capital", "CCY", "money", lambda i: f"{p('rt_nwc', i)}-{r('rt_nwc', i)}")
    c.line("v_fcf", "Unlevered free cash flow", "CCY", "money", lambda i: f"SUM({r('v_nopat', i)}:{r('v_nwc', i)})", kind="grand")
    c.line("v_year", "Year number", "", "num2", lambda i: f"{p('v_year', i)}+1", opening=lambda: "0")
    c.line("v_period", "Discount period (mid-year if selected)", "", "num2",
           lambda i: f'{r("v_year", i)}-IF({v("mid_year")}="Yes",0.5,0)')
    c.line("v_df", "Discount factor", "", "factor", lambda i: f"1/(1+{c.s('wacc')})^{r('v_period', i)}")
    c.line("v_pv", "Present value", "CCY", "money", lambda i: f"{r('v_fcf', i)}*{r('v_df', i)}", kind="total")
    row = c.r + 1
    last = NYEARS
    fcf_rng, per_rng = c.rng("v_fcf"), c.rng("v_period")

    def tfcf(g):
        return (f"({r('v_nopat', last)}+{r('v_dep', last)}-{v('sustaining_capex')})*(1+{g})-{r('rt_nwc', last)}*{g}")

    def tv_factor(w, g):
        """Perpetuity: 1 / (w - g). Finite life: growing annuity over the remaining life after FY5."""
        if finite:
            return f"(1-((1+{g})/(1+{w}))^{v('remaining_life')})/({w}-{g})"
        return f"1/({w}-{g})"

    def dcf_equity(w, g):
        return (f"SUMPRODUCT({fcf_rng},1/(1+{w})^{per_rng})+({tfcf(g)})*{tv_factor(w, g)}/(1+{w})^{r('v_year', last)}"
                f"-{c.s('net_debt')}+{v('redundant_assets')}")

    header_band(ws, row, ["Terminal value and equity value (DCF)", "", "Value"])
    header_band(ws, row, ["How it is built"], first_col=NOTE_COL)
    row += 1
    scalar("tfcf", "Normalized terminal cash flow (year after FY5)", "money", lambda: tfcf(c.s("g")),
           "(NOPAT + depreciation − sustaining capex) × (1 + g) − working-capital growth")
    scalar("tv", "Terminal value at end of FY5", "money", lambda: f"{c.s('tfcf')}*{tv_factor(c.s('wacc'), c.s('g'))}",
           "Growing annuity over the assets' remaining life after FY5" if finite else "Gordon growth: cash flow ÷ (WACC − g)")
    scalar("pv_tv", "Present value of terminal value", "money", lambda: f"{c.s('tv')}/(1+{c.s('wacc')})^{r('v_year', last)}")
    scalar("pv_fcf", "Present value of FY1-FY5 cash flows", "money", lambda: f"SUM({c.rng('v_pv')})")
    scalar("ev_dcf", "Enterprise value (DCF)", "money", lambda: f"{c.s('pv_fcf')}+{c.s('pv_tv')}", kind="total")
    scalar("tv_share", "Terminal value share of enterprise value", "pct", lambda: f"IF({c.s('ev_dcf')}=0,0,{c.s('pv_tv')}/{c.s('ev_dcf')})",
           "Above about 75% means the value rests mostly on the long term")
    scalar("eq_dcf", "Equity value (DCF)", "money",
           lambda: f"{c.s('ev_dcf')}-{c.s('net_debt')}+{v('redundant_assets')}", "Enterprise value − net debt + redundant assets", kind="grand")
    row += 1

    # ---- CCF (perpetuity method; not used for finite-life assets)
    if "ccf" in methods:
        header_band(ws, row, ["3. Capitalized cash flow (tax-depreciation shield)", "", "Value"])
        header_band(ws, row, ["How it is built"], first_col=NOTE_COL)
        row += 1
        k, g, t = c.s("wacc"), c.s("g"), c.s("t_val")
        scalar("m_ebitda", "Maintainable EBITDA (average FY1-FY3)", "money", lambda: f"AVERAGE({c.ref('ebitda', 1)}:{c.ref('ebitda', 3)})",
               "Adjust here only through the Assumptions; one-time items should be normalized first")
        scalar("m_wppf", "Less: WPPF (rate × maintainable EBITDA less sustaining capex)", "money",
               lambda: f"-{c.s('wppf_val')}*MAX(0,{c.s('m_ebitda')}-{v('sustaining_capex')})",
               "Sustaining capex stands in for depreciation in the WPPF base")
        scalar("m_tax", "Less: income tax", "money", lambda: f"-({c.s('m_ebitda')}+{c.s('m_wppf')})*{c.s('t_val')}")
        scalar("m_capex", "Less: sustaining capex", "money", lambda: f"-{v('sustaining_capex')}")
        scalar("d_sust", "Tax depreciation rate of sustaining capex", "pct",
               lambda: f"INDEX({c.s('dep_rate_range')},MATCH({v('sustaining_class')},{c.s('dep_class_range')},0))")
        scalar("m_shield", "Add: tax shield on sustaining capex", "money",
               lambda: f"{v('sustaining_capex')}*{c.s('t_val')}*{c.s('d_sust')}/({c.s('wacc')}+{c.s('d_sust')})",
               "C × t × d ÷ (k + d): reducing balance, full rate in the first year of use")
        scalar("m_cf", "Maintainable after-tax cash flow", "money",
               lambda: f"{c.s('m_ebitda')}+{c.s('m_wppf')}+{c.s('m_tax')}+{c.s('m_capex')}+{c.s('m_shield')}", kind="total")
        scalar("cap_rate", "Capitalization rate (WACC − g)", "pct2", lambda: f"{c.s('wacc')}-{c.s('g')}")
        scalar("ccf_cap", "Capitalized value", "money", lambda: f"{c.s('m_cf')}/{c.s('cap_rate')}")
        classes = [cl for cl, _ in spec.CLASSES]
        scalar("wdv_shield", "Add: PV of tax shield on the existing tax WDV", "money",
               lambda: "+".join(f"{c.s('fa_wdv:' + cl)}*{c.s('t_val')}*{c.s('dep_rate:' + cl)}/({c.s('wacc')}+{c.s('dep_rate:' + cl)})"
                                for cl in classes), "WDV × t × d ÷ (k + d), by class")
        scalar("ev_ccf", "Enterprise value (CCF)", "money", lambda: f"{c.s('ccf_cap')}+{c.s('wdv_shield')}", kind="total")
        scalar("eq_ccf", "Equity value (CCF)", "money", lambda: f"{c.s('ev_ccf')}-{c.s('net_debt')}+{v('redundant_assets')}", kind="grand")

        def ccf_equity(w):
            mcf = (f"(({c.s('m_ebitda')}+{c.s('m_wppf')})*(1-{t})-{v('sustaining_capex')}"
                   f"+{v('sustaining_capex')}*{t}*{c.s('d_sust')}/({w}+{c.s('d_sust')}))")
            sh = "+".join(f"{c.s('fa_wdv:' + cl)}*{t}*{c.s('dep_rate:' + cl)}/({w}+{c.s('dep_rate:' + cl)})" for cl in classes)
            return f"{mcf}/({w}-{g})+{sh}-{c.s('net_debt')}+{v('redundant_assets')}"
        row += 1


    else:
        scalar("m_ebitda", "Maintainable EBITDA (average FY1-FY3)", "money", lambda: f"AVERAGE({c.ref('ebitda', 1)}:{c.ref('ebitda', 3)})")
        k, g, t = c.s("wacc"), c.s("g"), c.s("t_val")
        row += 1
    # ---- Market
    rev_basis = getattr(spec, "MARKET_BASIS", "ebitda") == "revenue"
    mname = "EV / revenue" if rev_basis else "EV / EBITDA"
    header_band(ws, row, ["4. Market multiples (public comparables)", "", mname.replace(" ", ""), "Used?", "Multiple used"])
    header_band(ws, row, ["Rule"], first_col=NOTE_COL)
    row += 1
    sheet_in, first_in = c.rows["comp_first"]
    from inputs import N_COMPS
    m0 = row
    for j in range(N_COMPS):
        rr = first_in + j
        c.cell_formula(ws, row, LABEL_COL, lambda rr=rr: f"IF({q(sheet_in)}!B{rr}=\"\",\"\",{q(sheet_in)}!B{rr})", "text")
        c.cell_formula(ws, row, OPEN_COL, lambda rr=rr: f"IF({q(sheet_in)}!D{rr}=\"\",\"\",{q(sheet_in)}!D{rr})", "ratio")
        c.cell_formula(ws, row, OPEN_COL + 1, lambda rr=rr: f"IF({q(sheet_in)}!D{rr}=\"\",\"\",IF({q(sheet_in)}!L{rr}=\"\",\"No\",\"Yes\"))", "text")
        c.cell_formula(ws, row, OPEN_COL + 2, lambda rr=rr, row=row: f'IF(E{row}="Yes",D{row},"")', "ratio")
        if j == 0:
            ws.cell(row, NOTE_COL, "A comparable without a citation is excluded").font = font(MUTED, size=9, italic=True)
        row += 1
    used = f"$F${m0}:$F${row - 1}"
    scalar("mk_n", "Comparables used", "count", lambda: f"COUNT({used})")
    scalar("mk_median", f"Median {mname}", "ratio", lambda: f"IF({c.s('mk_n')}=0,0,MEDIAN({used}))")
    scalar("mk_low", "Lower quartile", "ratio", lambda: f"IF({c.s('mk_n')}=0,0,QUARTILE({used},1))")
    scalar("mk_high", "Upper quartile", "ratio", lambda: f"IF({c.s('mk_n')}=0,0,QUARTILE({used},3))")
    scalar("mk_mult", "Multiple applied (median less private-company discount)", "ratio",
           lambda: f"{c.s('mk_median')}*(1-{v('private_discount')})")
    if rev_basis:
        scalar("m_basis", "Forward revenue (FY1)", "money", lambda: c.ref("is_revenue", 1),
               "Growth companies with low or negative EBITDA are priced on revenue")
    else:
        c.scalars["m_basis"] = c.scalars["m_ebitda"]
    scalar("ev_mkt", "Enterprise value (market)", "money", lambda: f"{c.s('mk_mult')}*{c.s('m_basis')}",
           "Multiple × forward revenue" if rev_basis else "Multiple × maintainable EBITDA", kind="total")
    scalar("eq_mkt", "Equity value (market)", "money", lambda: f"{c.s('ev_mkt')}-{c.s('net_debt')}+{v('redundant_assets')}", kind="grand")
    row += 1

    # ---- Conclusion
    header_band(ws, row, ["5. Indicated range of equity value", "", "Low", "Mid", "High", "Weight", "Weighted mid"])
    row += 1
    ws_ = c.s("wacc")
    step = v("wacc_step")
    methods_rows_all = [("Discounted cash flow", lambda: dcf_equity(f"({ws_}+{step})", c.s("g")), lambda: c.s("eq_dcf"),
                lambda: dcf_equity(f"({ws_}-{step})", c.s("g")), "weight_dcf"),
               ("Capitalized cash flow", lambda: ccf_equity(f"({ws_}+{step})"), lambda: c.s("eq_ccf"),
                lambda: ccf_equity(f"({ws_}-{step})"), "weight_ccf"),
               ("Market multiples", lambda: f"{c.s('mk_low')}*(1-{v('private_discount')})*{c.s('m_basis')}-{c.s('net_debt')}+{v('redundant_assets')}",
                lambda: c.s("eq_mkt"),
                lambda: f"{c.s('mk_high')}*(1-{v('private_discount')})*{c.s('m_basis')}-{c.s('net_debt')}+{v('redundant_assets')}",
                "weight_market")]
    c0 = row
    methods_rows = [m for m in methods_rows_all if m[4] != "weight_ccf" or "ccf" in methods]
    for name, lo, mid, hi, wkey in methods_rows:
        label(ws, row, name, "")
        c.cell_formula(ws, row, OPEN_COL, lo, "money")
        c.cell_formula(ws, row, OPEN_COL + 1, mid, "money")
        c.cell_formula(ws, row, OPEN_COL + 2, hi, "money")
        c.cell_formula(ws, row, OPEN_COL + 3, lambda wkey=wkey: v(wkey), "pct")
        c.cell_formula(ws, row, OPEN_COL + 4, lambda row=row: f"E{row}*G{row}", "money")
        row += 1
    label(ws, row, "Weighted indicated equity value", "", bold=True)
    for j, col in enumerate("DEF"):
        c.cell_formula(ws, row, OPEN_COL + j, lambda col=col, e=row - 1: f"SUMPRODUCT({col}{c0}:{col}{e},$G${c0}:$G${e})", "money", "grand")
    c.cell_formula(ws, row, OPEN_COL + 3, lambda e=row - 1: f"SUM(G{c0}:G{e})", "pct", "grand")
    c.cell_formula(ws, row, OPEN_COL + 4, lambda e=row - 1: f"SUM(H{c0}:H{e})", "money", "grand")
    c.set_scalar("eq_low", ws, row, OPEN_COL)
    c.set_scalar("eq_mid", ws, row, OPEN_COL + 1)
    c.set_scalar("eq_high", ws, row, OPEN_COL + 2)
    c.set_scalar("weights_sum", ws, row, OPEN_COL + 3)
    ws.cell(row + 1, LABEL_COL, "Low and high: WACC plus / minus the step for DCF and CCF; lower / upper quartile multiple "
            "for the market approach. Weights from the Valuation Inputs tab.").font = font(MUTED, size=9, italic=True)
    row += 3

    # ---- Sensitivity
    header_band(ws, row, ["6. DCF equity value sensitivity", "WACC ↓  g →", "", "", "", "", ""])
    row += 1
    gcols = [-2, -1, 0, 1, 2]
    for j, gk in enumerate(gcols):
        c.cell_formula(ws, row, OPEN_COL + 1 + j, lambda gk=gk: f"{c.s('g')}+({gk})*{step}/2", "pct2", "total")
    grow = row
    row += 1
    for wk in (-2, -1, 0, 1, 2):
        c.cell_formula(ws, row, OPEN_COL, lambda wk=wk: f"{c.s('wacc')}+({wk})*{step}", "pct2", "total")
        for j in range(5):
            col = ycol(1 + j)
            c.cell_formula(ws, row, OPEN_COL + 1 + j, lambda col=col, row=row: dcf_equity(f"$D{row}", f"{col}${grow}"), "money")
        if wk == 0:
            c.__dict__.setdefault("_hl", []).append((ws, row, OPEN_COL + 3))
        row += 1
    ws.cell(row, LABEL_COL, "Growth steps are half the WACC step. Every cell recomputes the DCF in full.").font = font(MUTED, size=9, italic=True)
    ws.column_dimensions["C"].width = 13
    return ws


# ---------------------------------------------------------------------------------------------- checks
def build_checks(c, wb, client, spec):
    ws = calc_sheet(wb, "Checks", "Formulas: integrity checks. Every line must read OK before the model is used.", client, "C00000")
    ws.column_dimensions["K"].width = 70
    header_band(ws, 5, ["Check", "Status", "Detail"])
    header_band(ws, 5, ["What it tests"], first_col=NOTE_COL)
    r = 6
    rows = []

    def check(text, status, detail, what, fmt="money"):
        nonlocal r
        label(ws, r, text, "")
        c.cell_formula(ws, r, 3, status, "text")
        if detail:
            c.cell_formula(ws, r, OPEN_COL, detail, fmt)
        ws.cell(r, NOTE_COL, what).font = font(MUTED, size=9)
        rows.append(r)
        r += 1
    rg = lambda k: c.rng(k, 1, NYEARS)  # noqa: E731
    check("Opening balance sheet balances", lambda: f'IF(ABS({c.s("open:check")})<1,"OK","ERROR")', lambda: c.s("open:check"),
          "Opening BS: assets = liabilities + equity")
    check("Balance sheet balances every year", lambda: f'IF(SUMPRODUCT(ABS({rg("bs_check")}))<1,"OK","ERROR")',
          lambda: f"SUMPRODUCT(ABS({rg('bs_check')}))", "Sum of absolute differences FY1-FY5")
    check("Cash flow ties to balance sheet cash", lambda: f'IF(SUMPRODUCT(ABS({rg("cf_cash_close")}-{rg("bs_cash")}))<1,"OK","ERROR")',
          lambda: f"SUMPRODUCT(ABS({rg('cf_cash_close')}-{rg('bs_cash')}))", "Closing cash on the cash flow = cash on the balance sheet")
    check("Retained earnings roll forward", lambda: f'IF(ABS({c.ref("bs_re", NYEARS)}-{c.ref("bs_re", 0)}-SUM({rg("net_income")})'
          f'+SUM({c.rng("drv:dividends")}))<1,"OK","ERROR")', None, "Closing RE = opening RE + net income − dividends")
    check("PP&E roll forward", lambda: f'IF(ABS({c.ref("nbv_total", NYEARS)}-{c.ref("nbv_total", 0)}-SUM({rg("add_all")})'
          f'+SUM({rg("dep_total")}))<1,"OK","ERROR")', None, "Closing PP&E = opening + net additions − depreciation")
    check("Revolver within its limit", lambda: f'IF(MAX({rg("rev_close")})<={c.s("revolver_limit")}+1,"OK","ERROR")',
          lambda: f"MAX({rg('rev_close')})", "Largest revolver balance vs facility limit")
    check("Cash at or above the minimum", lambda: f'IF(COUNTIF({rg("rt_min_cash")},"OK")=COLUMNS({rg("rt_min_cash")}),"OK","SHORTFALL")',
          lambda: f"MIN({rg('bs_cash')})", "A shortfall means the revolver is full: the plan needs more funding")
    check("Every Base assumption filled in", lambda: f'IF({blank_count(c, spec)}=0,"OK","MISSING")',
          lambda: blank_count(c, spec), "Blank Base cells on the Assumptions tab", "count")
    check("Benchmarks have a citation", lambda: f'IF(SUMPRODUCT(({src_range(c, spec, "K")}="BENCHMARK")*({src_range(c, spec, "L")}=""))=0,"OK","REVIEW")',
          lambda: f'SUMPRODUCT(({src_range(c, spec, "K")}="BENCHMARK")*({src_range(c, spec, "L")}=""))',
          "A benchmark without a source is a placeholder: cite it or replace it", "count")
    check("Tax rates from official sources", lambda: f'IF(COUNTIF({c.s("tax_quality_range")},"secondary")=0,"OK","REVIEW")',
          lambda: f'COUNTIF({c.s("tax_quality_range")},"secondary")', "Tax-table entries marked secondary need an official citation", "count")
    check("Accounting framework supported", lambda: f'IF({c.s("framework")}="IFRS","REVIEW","OK")', None,
          "Deferred tax is modelled; under IFRS, leases (IFRS 16) are not: rent is expensed (as under IFRS for SMEs)")
    check("Valuation weights add to 100%", lambda: f'IF(ROUND({c.s("weights_sum")},4)=1,"OK","ERROR")', lambda: c.s("weights_sum"),
          "DCF + CCF + market weights", "pct")
    check("WACC above long-term growth", lambda: f'IF({c.s("wacc")}>{c.s("g")},"OK","ERROR")', lambda: f"{c.s('wacc')}-{c.s('g')}",
          "Required for the terminal value", "pct2")
    r += 1
    label(ws, r, "Overall", "", bold=True)
    c.cell_formula(ws, r, 3, lambda: f'IF(COUNTIF(C{rows[0]}:C{rows[-1]},"OK")=ROWS(C{rows[0]}:C{rows[-1]}),"ALL OK","ATTENTION")', "text")
    c.set_scalar("checks_overall", ws, r, 3)
    ok_flag_format(ws, f"C{rows[0]}:C{rows[-1]}")
    from openpyxl.formatting.rule import CellIsRule
    from xl import FILL_BAD, FILL_OK, Font, FONT
    ws.conditional_formatting.add(f"C{r}", CellIsRule(operator="equal", formula=['"ALL OK"'], fill=FILL_OK, font=Font(name=FONT, bold=True, color="0F5132")))
    ws.conditional_formatting.add(f"C{r}", CellIsRule(operator="notEqual", formula=['"ALL OK"'], fill=FILL_BAD, font=Font(name=FONT, bold=True, color="842029")))
    ws.column_dimensions["C"].width = 14
    for rr in rows + [r]:
        ws.cell(rr, 3).alignment = Alignment(horizontal="center")
    return ws


def blank_count(c, spec):
    parts = []
    for dv in all_drivers(spec):
        sheet, r = c.rows["in_base:" + dv["key"]]
        parts.append(f"COUNTBLANK({q(sheet)}!${'D' if dv.get('opening') else 'E'}${r}:$I${r})")
    return "+".join(parts)


def src_range(c, spec, col):
    keys = [dv["key"] for dv in all_drivers(spec)]
    sheet, first = c.rows["in_base:" + keys[0]]
    _, last = c.rows["in_base:" + keys[-1]]
    return f"{q(sheet)}!${col}${first}:${col}${last}"


# ---------------------------------------------------------------------------------------------- front tabs
def build_cover(c, ws, v, spec, firm, eng, as_of, sheets):
    co = v["company"]
    setup_sheet(ws, f"{co['client_name']}", "5-year integrated financial model and valuation support", firm["firm_name"],
                NAVY, widths={"B": 34, "C": 90, "D": 4, "E": 4, "F": 4, "G": 4, "H": 4, "I": 4, "J": 2, "K": 4}, landscape=False)
    ws["B2"].font = font(NAVY, bold=True, size=20)
    ws.row_dimensions[2].height = 30
    info = [
        ("Industry model", spec.NAME),
        ("Prepared by", f"Prepared by: Plan module v{VERSION} (projection) and Value module v1.0 (valuation support) · "
                        f"Advisory Suite · {as_of} · Engagement {eng}"),
        ("Firm", firm["firm_name"]),
        ("Currency / framework", f"{co['currency']} · {co['framework']} · fiscal year-end {co.get('fy_end') or ''}"),
        ("Type of plan", f"{co.get('fofi_type')}: " + firm["disclaimers"]["fofi_" + str(co.get("fofi_type", "projection")).lower()]),
        ("Tax", firm["disclaimers"]["tax_estimates"]),
        ("Use", firm["disclaimers"]["management_information"]),
    ]
    r = 5
    for k, t in info:
        lb = ws.cell(r, LABEL_COL, k)
        lb.font, lb.alignment = font(MUTED, bold=True), Alignment(vertical="top")
        cc = ws.cell(r, 3, t)
        cc.font, cc.alignment = font(), Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 15 * max(1, len(t) // 95 + 1)
        r += 1
    r += 1
    for k, f, fmt in (("Scenario shown", lambda: c.s("scenario"), "text"), ("Model checks", lambda: c.s("checks_overall"), "text")):
        ws.cell(r, LABEL_COL, k).font = font(NAVY, bold=True)
        c.cell_formula(ws, r, 3, f, fmt)
        if k == "Model checks":
            from openpyxl.formatting.rule import CellIsRule
            from xl import FILL_BAD, FILL_OK, Font, FONT
            ws.conditional_formatting.add(f"C{r}", CellIsRule(operator="equal", formula=['"ALL OK"'], fill=FILL_OK, font=Font(name=FONT, bold=True, color="0F5132")))
            ws.conditional_formatting.add(f"C{r}", CellIsRule(operator="notEqual", formula=['"ALL OK"'], fill=FILL_BAD, font=Font(name=FONT, bold=True, color="842029")))
        r += 1
    r += 1
    header_band(ws, r, ["Colour code", ""])
    r += 1
    for sample, text, kind in (("1,250", "Input: typed by the client or the firm (input tabs only)", "input"),
                               ("1,250", "Formula on the same tab", "formula"),
                               ("1,250", "Formula linked from another tab", "link")):
        cc = ws.cell(r, LABEL_COL, sample)
        style_value(cc, "text", kind)
        cc.alignment = Alignment(horizontal="center")
        ws.cell(r, 3, text).font = font()
        r += 1
    r += 1
    header_band(ws, r, ["Contents", "What it holds"])
    r += 1
    for name, desc, group in sheets:
        cc = ws.cell(r, LABEL_COL, name)
        cc.hyperlink = f"#'{name}'!A1"
        from xl import Font, FONT
        cc.font = Font(name=FONT, size=10, color="1F4E79", underline="single")
        ws.cell(r, 3, f"{group} — {desc}").font = font()
        r += 1


def build_industry(ws, spec, client, c):
    setup_sheet(ws, f"Industry: {spec.NAME}", "How this business makes money, the drivers that matter, and how the model "
                "is built", client, TAB_INFO, widths={"B": 14, "C": 14, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14,
                                                       "I": 14, "J": 14, "K": 14}, landscape=False)
    r = note_block(ws, 5, spec.OVERVIEW, width_cols=10)
    r += 1
    r = note_block(ws, r, [
        "## How the model flows",
        "Assumptions (inputs, by scenario) → Scenario Drivers (selected scenario) → Operations (revenue, costs, capex) → "
        "Fixed Assets & Tax (depreciation, tax depreciation, WPPF, income tax) → Debt (term loan, revolver, interest) → Income Statement → "
        "Balance Sheet → Cash Flow → Ratios & Covenants → Valuation → Checks → Dashboard.",
        "Change the scenario on the Company tab and every statement, covenant test and valuation follows.",
    ], width_cols=10)


def build_dashboard(c, ws, ops, client, ccy):
    setup_sheet(ws, "Dashboard", "Formulas: headline results for the selected scenario", client, TAB_OUT,
                widths={"B": 34, "C": 11, "D": 13, "E": 13, "F": 13, "G": 13, "H": 13, "I": 13, "J": 2, "K": 30})
    c.cell_formula(ws, 3, LABEL_COL, lambda: f'"Scenario: "&{c.s("scenario")}&"   ·   Checks: "&{c.s("checks_overall")}&"   ·   {ccy}"', "text")
    tiles = [
        ("Revenue FY5", lambda: c.ref("is_revenue", NYEARS), "money"),
        ("Revenue growth p.a. (FY1-FY5)", lambda: f"IF({c.ref('is_revenue', 1)}<=0,0,({c.ref('is_revenue', NYEARS)}/{c.ref('is_revenue', 1)})^(1/({c.ref('v_year', NYEARS)}-1))-1)", "pct"),
        ("EBITDA FY5", lambda: c.ref("ebitda", NYEARS), "money"),
        ("EBITDA margin FY5", lambda: c.ref("is_ebitda_margin", NYEARS), "pct"),
        ("Cumulative free cash flow", lambda: f"SUM({c.rng('fcf')})", "money"),
        ("Lowest year-end cash", lambda: f"MIN({c.rng('bs_cash')})", "money"),
        ("Peak revolver", lambda: f"MAX({c.rng('rev_close')})", "money"),
        ("Equity value (weighted mid)", lambda: c.s("eq_mid"), "money"),
    ]
    r = 5
    for j, (t, f, fmt) in enumerate(tiles):
        col = 2 + (j % 4) * 2
        rr = r + (j // 4) * 3
        ws.merge_cells(start_row=rr, start_column=col, end_row=rr, end_column=col + 1)
        ws.merge_cells(start_row=rr + 1, start_column=col, end_row=rr + 1, end_column=col + 1)
        h = ws.cell(rr, col, t)
        h.font, h.fill, h.alignment = font(MUTED, size=9, bold=True), FILL_KPI, Alignment(horizontal="center")
        ws.cell(rr, col + 1).fill = FILL_KPI
        c.cell_formula(ws, rr + 1, col, f, fmt)
        ws.cell(rr + 1, col + 1).fill = FILL_KPI
        ws.row_dimensions[rr + 1].height = 26
        ws.cell(rr + 1, col).fill = FILL_KPI
        c.__dict__.setdefault("_tiles", []).append((ws, rr + 1, col))
    r = 12
    write_years_header(c, ws, r, opening_label="")
    ws.cell(r, LABEL_COL, "Summary").font = font("FFFFFF", bold=True)
    c.use(ws, r + 1)
    gp = ops.get("gp_label", "Gross profit")
    summary = [("db_rev", "Revenue", "is_revenue", "money"), ("db_gp", gp, "is_gross_profit", "money"),
               ("db_ebitda", "EBITDA", "ebitda", "money"), ("db_ni", "Net income", "net_income", "money"),
               ("db_fcf", "Free cash flow", "fcf", "money"), ("db_cash", "Cash, year-end", "bs_cash", "money"),
               ("db_rev_bal", "Revolver, year-end", "rev_close", "money"), ("db_debt", "Funded debt, year-end", "debt_total", "money"),
               ("db_gm", gm_label(gp), "is_gm", "pct"), ("db_em", "EBITDA margin", "is_ebitda_margin", "pct"),
               ("db_dscr", "DSCR covenant", "rt_dscr_test", "text"), ("db_lev", "Leverage covenant", "rt_lev_test", "text")]
    for key, text, src, fmt in summary:
        c.line(key, text, "" if fmt == "text" else ("%" if fmt == "pct" else ccy), fmt, lambda i, src=src: c.ref(src, i),
               kind="total" if key in ("db_rev", "db_ebitda") else "formula")
    for k in ("db_dscr", "db_lev"):
        rr = c.rows[k][1]
        ok_flag_format(ws, f"E{rr}:I{rr}")
        for col in "EFGHI":
            ws[f"{col}{rr}"].alignment = Alignment(horizontal="center")
    # charts reference the summary rows
    cats = Reference(ws, min_col=OPEN_COL + 1, max_col=OPEN_COL + NYEARS, min_row=r)
    ch = BarChart()
    ch.type, ch.grouping, ch.title = "col", "clustered", f"Revenue and EBITDA ({ccy})"
    for k in ("db_rev", "db_ebitda"):
        rr = c.rows[k][1]
        ch.add_data(Reference(ws, min_col=OPEN_COL + 1, max_col=OPEN_COL + NYEARS, min_row=rr), from_rows=True, titles_from_data=False)
    ch.set_categories(cats)
    _style_chart(ch, ["Revenue", "EBITDA"], ["1F3864", "14808C"])
    ws.add_chart(ch, f"B{c.r + 1}")
    ch2 = LineChart()
    ch2.title = f"Cash and revolver, year-end ({ccy})"
    for k in ("db_cash", "db_rev_bal"):
        rr = c.rows[k][1]
        ch2.add_data(Reference(ws, min_col=OPEN_COL + 1, max_col=OPEN_COL + NYEARS, min_row=rr), from_rows=True, titles_from_data=False)
    ch2.set_categories(cats)
    _style_chart(ch2, ["Cash", "Revolver"], ["14808C", "E08E1B"])
    ws.add_chart(ch2, f"F{c.r + 1}")
    ws.page_setup.fitToHeight = 1
    ws.print_area = f"A1:K{c.r + 17}"
    return ws


def _style_chart(ch, names, colors):
    from openpyxl.chart.series import SeriesLabel
    for s, n, col in zip(ch.series, names, colors):
        s.tx = SeriesLabel(v=n)
        s.graphicalProperties.line.solidFill = col
        try:
            s.graphicalProperties.solidFill = col
        except Exception:  # noqa: BLE001
            pass
    ch.height, ch.width = 7.0, 12.8
    ch.legend.position = "r"
    ch.legend.overlay = False
    for s in ch.series:
        if hasattr(s, "smooth"):
            s.smooth = False
        if isinstance(ch, BarChart):
            s.invertIfNegative = False
    ch.x_axis.tickLblPos = "low"
    ch.y_axis.numFmt = "#,##0"
    ch.y_axis.majorGridlines = None
    ch.x_axis.delete = False
    ch.y_axis.delete = False


def style_tiles(c):
    for ws, row, col in getattr(c, "_hl", []):
        cell = ws.cell(row, col)
        cell.font = font(NAVY, bold=True)
        cell.fill = FILL_KPI
    for ws, row, col in getattr(c, "_tiles", []):
        cell = ws.cell(row, col)
        cell.font = font(NAVY, bold=True, size=16)
        cell.alignment = Alignment(horizontal="center", vertical="center")


# ---------------------------------------------------------------------------------------------- main
def build(input_path, client=None, as_of=None, out_root=None):
    as_of = as_of or dt.date.today().isoformat()
    probe = openpyxl.load_workbook(input_path, read_only=True)
    ind = None
    for row in probe["Company"].iter_rows(values_only=True):
        if row and row[0] == "industry":
            ind = row[OPEN_COL - 1]
    spec = importlib.import_module(INDUSTRIES[ind])
    v = read_inputs(input_path, spec)
    co = v["company"]
    eng, ccy, cname = co["engagement_id"], co["currency"], co["client_name"]
    firm = load_firm()
    tax_tab_category_check(v)

    wb = openpyxl.Workbook()
    cover = wb.active
    cover.title = "Cover"
    industry = wb.create_sheet("Industry")
    dash = wb.create_sheet("Dashboard")
    c = Ctx(wb)
    c.ccy = ccy
    render_all(c, wb, v, spec)
    build_drivers(c, wb, v, spec, cname)
    _, ops = build_operations(c, wb, spec, cname)
    build_fixed_assets_tax(c, wb, spec, ops, cname)
    build_debt(c, wb, cname)
    build_income_statement(c, wb, ops, cname)
    build_balance_sheet(c, wb, ops, cname)
    build_cash_flow(c, wb, ops, cname)
    build_ratios(c, wb, ops, cname)
    build_valuation(c, wb, spec, ops, cname, firm, eng, as_of)
    build_checks(c, wb, cname, spec)
    build_dashboard(c, dash, ops, cname, ccy)
    c.__dict__["_spec"] = spec
    build_industry(industry, spec, cname, c)
    sheets = [("Industry", "the business, its key drivers, how the model flows", "Read first"),
              ("Dashboard", "headline results and charts", "Output"),
              ("Company", "company, tax status, scenario switch, lender terms", "Input"),
              ("Opening BS", "opening balance sheet and fixed assets by Third Schedule class", "Input"),
              ("Assumptions", "operating and financing drivers by year, Base / Downside / Upside", "Input"),
              ("Tax", "corporate, turnover-tax, WPPF and tax-depreciation rates from the firm's tax table", "Input"),
              ("Valuation Inputs", "cost of capital, valuation settings, comparables", "Input"),
              ("Scenario Drivers", "the selected scenario's drivers", "Calculation"),
              ("Operations", "revenue, costs and capex build", "Calculation"),
              ("Fixed Assets & Tax", "depreciation, tax depreciation, WPPF, income and deferred tax", "Calculation"),
              ("Debt", "term loan, revolver, interest", "Calculation"),
              ("Income Statement", "5-year statement of income", "Output"),
              ("Balance Sheet", "5-year statement of financial position", "Output"),
              ("Cash Flow", "5-year statement of cash flows", "Output"),
              ("Ratios & Covenants", "ratios and lender covenant tests", "Output"),
              ("Valuation", "DCF, capitalized cash flow, market multiples, range, sensitivity", "Value module"),
              ("Checks", "integrity checks", "Control")]
    build_cover(c, cover, v, spec, firm, eng, as_of, sheets)
    c.flush()
    finalize_headers(c)
    style_tiles(c)
    order = ["Cover", "Industry", "Dashboard", "Company", "Opening BS", "Assumptions", "Tax", "Valuation Inputs",
             "Scenario Drivers", "Operations", "Fixed Assets & Tax", "Debt", "Income Statement", "Balance Sheet",
             "Cash Flow", "Ratios & Covenants", "Valuation", "Checks"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True

    if out_root is None:
        root = brlib.engagement_dir(eng, client=client, create=True)
    else:
        root = out_root
    out_dir = os.path.join(root, brlib.MODULE_DIRS["Plan"])
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{eng}_5Y_Model_{ccy}.xlsx")
    saved = brlib.safe_save(wb.save, path)
    meta = {"module": "Plan", "version": VERSION, "tool": "model5y", "industry": spec.ID, "workbook": os.path.basename(saved),
            "input": os.path.abspath(input_path), "generated": as_of,
            "rows": {k: [s, r] for k, (s, r) in c.rows.items() if not k.startswith(("in_", "tax:", "taxq:"))},
            "scalars": {k: list(vv) for k, vv in c.scalars.items()},
            "kpis": [list(k) for k in ops.get("kpis", [])],
            "labels": {"cogs": ops.get("cogs_label", "Cost of sales"), "gp": ops.get("gp_label", "Gross profit"),
                       "opex": ops.get("opex_label", "Operating expenses")},
            "methods": list(getattr(spec, "METHODS", ("dcf", "ccf", "market"))),
            "market_basis": getattr(spec, "MARKET_BASIS", "ebitda"), "terminal": getattr(spec, "TERMINAL", "perpetuity")}
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(meta, open(os.path.join(hd, "model5y.json"), "w", encoding="utf-8"), indent=1)
    brlib.append_manifest(root, {"module": "Plan", "version": VERSION, "step": "model5y",
                                 "outputs": [os.path.relpath(saved, root)], "as_of": as_of})
    return saved, root


def tax_tab_category_check(v):
    """WARN when the Company tab's tax status no longer matches the rates pre-filled on the Tax tab (the Tax tab is
    static: it was filled from the tax table for the category chosen when the input file was made)."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qa"))
    import tax_tables
    from make_input import income_year_start
    co, tax = v["company"], v["tax"]
    try:
        fy1 = int(co["first_fy"])
        r = tax_tables.corp_rate(co.get("company_category") or "non_listed_company", income_year_start(fy1),
                                 cashless=str(co.get("cashless") or "No").lower() == "yes", hold_last=True)
        tv = (tax.get("tax:corp_rate") or tax.get("corp_rate") or {}).get("y", [None])[0]
        if tv is not None and abs(float(tv) - r["rate"]) > 1e-9:
            print(f"[Plan] WARN: Tax tab corporate rate FY{fy1} is {float(tv):.2%} but the Company tab "
                  f"({co.get('company_category')}, cashless {co.get('cashless')}) gives {r['rate']:.2%} in the tax table. "
                  "Refresh the Tax tab (make_input.py) or record why the rate differs.")
    except (LookupError, KeyError, ValueError, TypeError) as ex:
        print(f"[Plan] WARN: could not cross-check the Tax tab against the company category: {ex}")
    acc = [cl for cl, e in v["dep"].items() if e.get("acc") == "Yes"]
    if acc:
        print(f"[Plan] MEDIUM: accelerated depreciation (60% / 40%) modelled for class {', '.join(acc)}. Confirm the "
              "undertaking is manufacturing, tourism or sports, outside the Dhaka and Chattogram City Corporations, and "
              "that the client applied to NBR within 12 months; these assets get no normal allowance.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    if a.client:
        os.environ["BR_CLIENT"] = a.client
    saved, root = build(a.input, a.client, a.as_of)
    print(f"[Plan] 5-year model: {saved}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
