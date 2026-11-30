"""Capital project appraisal workbook (Plan module, capex tool): factory expansion and other big capital projects.

    python scripts/capex/build_appraisal.py --input <Capex_Input.xlsx> [--client <client>] [--engagement <name>]

Output: <outputs>/<engagement>/3_Plan/<engagement>_Capex_Appraisal_<CCY>.xlsx and _handoff/capex_appraisal.json.

Every calculation cell is a live formula linked to the input tabs (blue on yellow); the only typed numbers are inputs.
The Sensitivity tab is live too: Excel data tables re-run the whole model for each tornado shock, each scenario and a
grid of multipliers per breakeven (interpolated by formula). verify_appraisal.py recalculates in desktop Excel and
compares every figure with the independent Python engine (engine.py).

Method (stated on the Cover tab):
  * incremental cash flows only; year-end convention; NPV discounted to the start of construction
  * project (unlevered) free cash flow: EBITDA - WPPF - tax on unlevered profit - capex - maintenance capex - increase
    in working capital + salvage value and working-capital release in the last year
  * equity cash flow: the same after term-loan draws, interest (incl. interest during construction, paid by the
    sponsors), principal, fees and the cash-credit line
  * tax: Third Schedule depreciation by class (reducing balance or straight line; optional 60% / 40% accelerated
    depreciation on plant), WPPF, corporate rate by company category; group basis (project losses reduce the company's
    tax) or standalone (losses carried forward, turnover-tax floor with excess carried forward)
  * lender metrics: CFADS, DSCR by year, minimum and average, LLCR at the start of operations, break-even capacity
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
import sys

import openpyxl
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (SCRIPTS, os.path.join(SCRIPTS, "model5y"), os.path.join(SCRIPTS, "qa"), os.path.join(SCRIPTS, "report"), HERE):
    sys.path.insert(0, p)
import brlib  # noqa: E402
import engine  # noqa: E402
import inputs as capin  # noqa: E402
from stamp import firm_profile, stamp  # noqa: E402
from xl import (FILL_KPI, FMT, MUTED, NAVY, font, header_band, negative_red, note_block, ok_flag_format,  # noqa: E402
                section as _section, setup_sheet, style_value)

VERSION = "1.0"
FIRST = 5  # column E = period t = 1


def q(title):
    return f"'{title}'" if any(ch in title for ch in " &-()") else title


class Ctx:
    def __init__(self, wb, T, ccy):
        self.wb, self.T, self.ccy = wb, T, ccy
        self.rows, self.sc, self.pending = {}, {}, []
        self.ws, self.r = None, 6

    def sheet(self, title, subtitle, client, color=None):
        ws = self.wb.create_sheet(title)
        widths = {"A": 2, "B": 52, "C": 9, "D": 15, **{get_column_letter(FIRST + i): 13 for i in range(self.T)}}
        setup_sheet(ws, title, subtitle, client, tab_color=color, widths=widths)
        header_band(ws, 5, ["", "Unit", "Total"] + [("Build " if t <= self.nc else "Year ") +
                                                    str(t if t <= self.nc else t - self.nc) for t in range(1, self.T + 1)])
        header_band(ws, 6, ["", "", ""] + [f"FY{self.fy + t - 1}" for t in range(1, self.T + 1)])
        ws.freeze_panes = "E7"
        self.ws, self.r = ws, 7
        return ws

    def section(self, text):
        _section(self.ws, self.r, text, last_col=FIRST + self.T - 1)
        self.r += 1

    def gap(self, n=1):
        self.r += n

    def line(self, key, text, unit, fmt, f, kind="formula", total=True, note=None, indent=1):
        assert key not in self.rows, key
        ws, r = self.ws, self.r
        self.rows[key] = (ws.title, r)
        c = ws.cell(r, 2, text)
        c.font = font(bold=kind in ("total", "grand"))
        c.alignment = Alignment(indent=0 if kind in ("total", "grand") else indent)
        u = ws.cell(r, 3, unit.replace("CCY", self.ccy))
        u.font = font(MUTED, size=9)
        u.alignment = Alignment(horizontal="center")
        if note:
            n = ws.cell(r, FIRST + self.T + 1, note)
            n.font = font(MUTED, size=9, italic=True)
        for t in range(1, self.T + 1):
            self.pending.append((ws, r, FIRST + t - 1, (lambda t=t, f=f: f(t)), fmt, kind))
        if total:
            first, last = get_column_letter(FIRST), get_column_letter(FIRST + self.T - 1)
            self.pending.append((ws, r, 4, (lambda first=first, last=last, r=r: f"SUM({first}{r}:{last}{r})"), fmt, kind))
        self.r += 1
        return r

    def scalar(self, key, text, unit, fmt, f, kind="formula", note=None):
        """A single value in column D of the current sheet."""
        ws, r = self.ws, self.r
        ws.cell(r, 2, text).font = font(bold=kind in ("total", "grand"))
        ws.cell(r, 3, unit.replace("CCY", self.ccy)).font = font(MUTED, size=9)
        if note:
            ws.cell(r, 5, note).font = font(MUTED, size=9, italic=True)
        self.sc[key] = f"{q(ws.title)}!$D${r}"
        self.pending.append((ws, r, 4, f, fmt, kind))
        self.r += 1
        return r

    # references
    def R(self, key, t):
        if t < 1 or t > self.T:
            return "0"
        sheet, row = self.rows[key]
        a = f"{get_column_letter(FIRST + t - 1)}{row}"
        return a if sheet == self.ws_title else f"{q(sheet)}!{a}"

    def P(self, key, t):
        return self.R(key, t - 1)

    def span(self, key, t0=1, t1=None):
        sheet, row = self.rows[key]
        t1 = t1 or self.T
        return f"{q(sheet)}!${get_column_letter(FIRST + t0 - 1)}${row}:${get_column_letter(FIRST + t1 - 1)}${row}"

    def tot(self, key):
        sheet, row = self.rows[key]
        return f"{q(sheet)}!$D${row}"

    def S(self, key):
        return self.sc[key]

    def flush(self):
        for ws, r, col, f, fmt, kind in self.pending:
            self.ws_title = ws.title
            body = f()
            if body is None:
                continue
            c = ws.cell(r, col, "=" + body)
            k = "link" if kind == "formula" and "!" in body else kind
            style_value(c, fmt, k)


def build(input_path, client=None, engagement=None, as_of=None, out_root=None):
    inp = capin.read_input(input_path)
    problems = capin.validate(inp)
    fails = [m for lv, m in problems if lv == "FAIL"]
    if fails:
        raise SystemExit("[Plan] FAIL: capex input problems:\n  - " + "\n  - ".join(fails))
    client = client or inp.get("client") or brlib.active_client()
    eng = engagement or f"Capex-{inp['first_fy']}"
    as_of = as_of or dt.date.today().isoformat()
    nc, N = inp["nc"], inp["N"]
    T = nc + N
    ccy = inp.get("currency") or "BDT"
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    cover = wb.create_sheet("Cover")
    st = stamp("Plan", eng, as_of, ["Capital project appraisal"])
    refs = capin.write_input_tabs(wb, inp, st)
    sens_ws = wb.create_sheet("Sensitivity")
    SC = sens_controls(sens_ws, refs, inp.get("client") or client)
    c = Ctx(wb, T, ccy)
    c.nc, c.fy = nc, inp["first_fy"]
    c.ws_title = None
    I = lambda k: refs[k]  # noqa: E731
    cname = inp.get("client") or client

    # ================================================================== Timeline
    c.sheet("Timeline", "Period flags, escalation indices and the selected scenario's multipliers", cname, "7F7F7F")
    c.section("Period")
    c.line("t", "Period number", "", "count", lambda t: "1" if t == 1 else f"{c.P('t', t)}+1", total=False)
    c.line("constr", "Construction year (1 = yes)", "", "count", lambda t: f"IF({c.R('t', t)}<={I('nc')},1,0)", total=False)
    c.line("op", "Operating year (1 = yes)", "", "count", lambda t: f"1-{c.R('constr', t)}", total=False)
    c.line("oy", "Operating year number", "", "count", lambda t: f"IF({c.R('op', t)}=1,{c.R('t', t)}-{I('nc')},0)", total=False)
    c.line("first_op", "First operating year (1 = yes)", "", "count", lambda t: f"IF({c.R('oy', t)}=1,1,0)", total=False)
    c.line("last", "Last year appraised (1 = yes)", "", "count",
           lambda t: f"IF({c.R('t', t)}={I('nc')}+{I('N')},1,0)", total=False)
    c.section("Escalation indices (1.000 in the first operating year)")
    for key, rate, lab in (("ix_price", "price_esc", "Selling prices"), ("ix_var", "var_esc", "Variable costs"),
                           ("ix_fixed", "fixed_esc", "Fixed costs")):
        c.line(key, lab, "index", "factor",
               lambda t, rate=rate, key=key: f"IF({c.R('op', t)}=1,(1+{I(rate)})^({c.R('oy', t)}-1),0)", total=False)
    c.gap()
    c.section("Selected scenario × sensitivity multiplier (Scenarios tab)")
    for d in engine.DRIVERS:
        rr, rng, sens = refs["scen:" + d]
        c.scalar("m_" + d, capin.DRIVER_LABELS[d], "×", "pct",
                 lambda rng=rng, sens=sens, d=d: f"INDEX({rng},MATCH({SC['scen_in_use']},{refs['scen_hdr']},0))*{sens}"
                                                 f"*{SC['flex:' + d]}")

    # ================================================================== Capex
    c.sheet("Capex", "Capital cost by package and year: amount × (1 + contingency) × (1 + import share × duty) × "
            "phasing × capex multiplier", cname, "2F5597")
    c.section("Capital cost by package")
    cx = refs["_capex"]
    pk_keys = []
    for j, p in enumerate(inp["packages"]):
        r_in = cx["first"] + j
        key = f"pk{j}"
        pk_keys.append(key)

        def f(t, r_in=r_in):
            if t > nc:
                return None
            ph = f"'Capex Inputs'!{get_column_letter(cx['phase_col'] + t - 1)}${r_in}"
            return (f"'Capex Inputs'!$C${r_in}*(1+{I('contingency')})*(1+'Capex Inputs'!$D${r_in}*'Capex Inputs'!$E${r_in})"
                    f"*{ph}*{c.S('m_capex')}")
        c.line(key, p["name"], "CCY", "money", f, note=f"class {p['cls']}")
    c.line("capex", "Total capital cost", "CCY", "money", lambda t: "+".join(c.R(k, t) for k in pk_keys), kind="total")
    c.gap()
    c.line("maint", "Maintenance capex (from operating year 2)", "CCY", "money",
           lambda t: f"IF({c.R('oy', t)}>=2,{I('maint_pct')}*{c.tot('capex')}*{c.R('ix_fixed', t)},0)")

    # ================================================================== Operations
    c.sheet("Operations", "Volumes, revenue, costs, EBITDA, working capital and book depreciation", cname, "2F5597")
    c.section("Volumes and revenue")
    c.line("util", "Capacity utilisation", "%", "pct", lambda t: f"'Annual Inputs'!{get_column_letter(FIRST + t - 1)}${refs['_util']}",
           total=False)
    pr = refs["_products"]
    for j, p in enumerate(inp["products"]):
        rp = pr["first"] + j
        c.line(f"vol{j}", f"{p['name']}: volume", p.get("unit", "units"), "count",
               lambda t, rp=rp: f"Products!$C${rp}*{c.R('util', t)}*{c.S('m_volume')}")
        c.line(f"price{j}", f"{p['name']}: price a unit", "CCY", "money2",
               lambda t, rp=rp: f"Products!$E${rp}*{c.R('ix_price', t)}*{c.S('m_price')}", total=False)
        c.line(f"rev{j}", f"{p['name']}: revenue", "CCY", "money", lambda t, j=j: f"{c.R(f'vol{j}', t)}*{c.R(f'price{j}', t)}")
    np_ = len(inp["products"])
    c.line("rev", "Revenue (excl. VAT)", "CCY", "money", lambda t: "+".join(c.R(f"rev{j}", t) for j in range(np_)), kind="total")
    c.gap()
    c.section("Variable costs")
    for j, p in enumerate(inp["products"]):
        rp = pr["first"] + j
        c.line(f"vcu{j}", f"{p['name']}: variable cost a unit", "CCY", "money2",
               lambda t, rp=rp: f"Products!$F${rp}*{c.R('ix_var', t)}*{c.S('m_var')}", total=False)
        c.line(f"vc{j}", f"{p['name']}: variable cost", "CCY", "money", lambda t, j=j: f"{c.R(f'vol{j}', t)}*{c.R(f'vcu{j}', t)}")
    c.line("varcost", "Total variable cost", "CCY", "money", lambda t: "+".join(c.R(f"vc{j}", t) for j in range(np_)), kind="total")
    c.line("contrib", "Contribution", "CCY", "money", lambda t: f"{c.R('rev', t)}-{c.R('varcost', t)}", kind="total")
    c.line("cm_pct", "Contribution margin", "%", "pct", lambda t: f"IF({c.R('rev', t)}=0,0,{c.R('contrib', t)}/{c.R('rev', t)})",
           total=False)
    c.gap()
    c.section("Fixed cash costs (escalated, × fixed-cost multiplier)")
    fx = [("fx_staff", "Staff", "staff"), ("fx_util", "Fixed utilities", "utilities"), ("fx_admin", "Administration and other", "admin")]
    for key, lab, inkey in fx:
        c.line(key, lab, "CCY", "money", lambda t, inkey=inkey: f"{I(inkey)}*{c.R('ix_fixed', t)}*{c.S('m_fixed')}")
    for key, lab, inkey in (("fx_rm", "Repairs and maintenance", "rm_pct"), ("fx_ins", "Insurance", "ins_pct")):
        c.line(key, lab, "CCY", "money",
               lambda t, inkey=inkey: f"{I(inkey)}*{c.tot('capex')}*{c.R('ix_fixed', t)}*{c.S('m_fixed')}")
    fkeys = [k for k, _, _ in fx] + ["fx_rm", "fx_ins"]
    c.line("fixed", "Total fixed cash costs", "CCY", "money", lambda t: "+".join(c.R(k, t) for k in fkeys), kind="total")
    c.line("ebitda", "EBITDA", "CCY", "money", lambda t: f"{c.R('contrib', t)}-{c.R('fixed', t)}", kind="grand")
    c.line("ebitda_pct", "EBITDA margin", "%", "pct", lambda t: f"IF({c.R('rev', t)}=0,0,{c.R('ebitda', t)}/{c.R('rev', t)})",
           total=False)
    c.gap()
    c.section("Net working capital")
    c.line("ar", "Trade receivables", "CCY", "money", lambda t: f"{c.R('rev', t)}*{I('ar_days')}/{I('days')}", total=False)
    c.line("inv", "Inventories", "CCY", "money", lambda t: f"{c.R('varcost', t)}*{I('inv_days')}/{I('days')}", total=False)
    c.line("ap", "Trade payables", "CCY", "money", lambda t: f"{c.R('varcost', t)}*{I('ap_days')}/{I('days')}", total=False)
    c.line("nwc", "Net working capital, year-end", "CCY", "money",
           lambda t: f"{c.R('ar', t)}+{c.R('inv', t)}-{c.R('ap', t)}", kind="total", total=False)
    c.line("dnwc", "Increase in net working capital", "CCY", "money", lambda t: f"{c.R('nwc', t)}-{c.P('nwc', t)}")
    c.gap()
    c.section("Book depreciation (straight line from the first operating year)")
    for j, p in enumerate(inp["packages"]):
        r_in = cx["first"] + j
        c.line(f"bd{j}", p["name"], "CCY", "money",
               lambda t, j=j, r_in=r_in: (f"IF(AND({c.R('op', t)}=1,{c.R('oy', t)}<='Capex Inputs'!$G${r_in}),"
                                          f"{c.tot(f'pk{j}')}/'Capex Inputs'!$G${r_in},0)"))
    c.line("bdep_pk", "Depreciation of the initial capital cost", "CCY", "money",
           lambda t: "+".join(c.R(f"bd{j}", t) for j in range(len(inp["packages"]))), kind="total")
    c.line("cum_maint", "Maintenance capex to date", "CCY", "money", lambda t: f"{c.P('cum_maint', t)}+{c.R('maint', t)}", total=False)
    c.line("bdep_maint", "Depreciation of maintenance capex", "CCY", "money",
           lambda t: f"IF({c.R('op', t)}=1,{c.R('cum_maint', t)}/{I('maint_life')},0)")
    c.line("ebit_u", "Operating profit (EBIT, before financing)", "CCY", "money",
           lambda t: f"{c.R('ebitda', t)}-{c.R('bdep_pk', t)}-{c.R('bdep_maint', t)}", kind="total")

    # ================================================================== Financing
    c.sheet("Financing", "Term loan drawn with the capital cost; interest during construction and fees paid by the "
            "sponsors and capitalised; equal-principal repayment after the grace period; cash-credit line", cname, "7030A0")
    c.section("Term loan")
    c.line("draw", "Loan drawn", "CCY", "money", lambda t: f"{I('debt_share')}*{c.R('capex', t)}")
    c.line("bal_open", "Balance, start of year", "CCY", "money", lambda t: c.P("bal_close", t), total=False)
    c.line("principal", "Principal repaid", "CCY", "money",
           lambda t: (f"IF(AND({c.R('op', t)}=1,{c.R('oy', t)}>{I('grace')},{c.R('oy', t)}<={I('grace')}+{I('repay_years')}),"
                      f"{c.tot('draw')}/{I('repay_years')},0)"))
    c.line("bal_close", "Balance, year-end", "CCY", "money",
           lambda t: f"{c.R('bal_open', t)}+{c.R('draw', t)}-{c.R('principal', t)}", kind="total", total=False)
    c.line("interest", "Interest: rate × (opening balance + half the year's drawings)", "CCY", "money",
           lambda t: f"{I('tl_rate')}*({c.R('bal_open', t)}+0.5*{c.R('draw', t)})")
    c.line("idc", "of which interest during construction (paid by sponsors, capitalised)", "CCY", "money",
           lambda t: f"IF({c.R('constr', t)}=1,{c.R('interest', t)},0)", indent=2)
    c.line("int_op", "of which interest in operation (charged to profit)", "CCY", "money",
           lambda t: f"IF({c.R('op', t)}=1,{c.R('interest', t)},0)", indent=2)
    c.line("fee", "Upfront and processing fee", "CCY", "money", lambda t: f"IF({c.R('t', t)}=1,{I('fee')}*{c.tot('draw')},0)")
    c.gap()
    c.section("Cash credit (working-capital loan)")
    c.line("cc", "Cash-credit balance, year-end", "CCY", "money",
           lambda t: f"IF({c.R('op', t)}=1,{I('cc_share')}*MAX(0,{c.R('nwc', t)}),0)", total=False)
    c.line("dcc", "Increase in cash credit", "CCY", "money", lambda t: f"{c.R('cc', t)}-{c.P('cc', t)}")
    c.line("cc_int", "Cash-credit interest (on the year-end balance)", "CCY", "money", lambda t: f"{I('cc_rate')}*{c.R('cc', t)}")
    c.line("cc_repay", "Cash credit repaid at the end of the appraisal", "CCY", "money",
           lambda t: f"IF({c.R('last', t)}=1,{c.R('cc', t)},0)")
    c.gap()
    c.section("Sponsors' equity")
    c.line("equity_in", "Equity: capital cost not funded by the loan + interest during construction + fees", "CCY", "money",
           lambda t: f"IF({c.R('constr', t)}=1,{c.R('capex', t)}-{c.R('draw', t)}+{c.R('idc', t)}+{c.R('fee', t)},0)", kind="total")
    c.gap()
    c.section("Capitalised financing cost (interest during construction and fees, IAS 23)")
    c.line("bdep_fin", "Written off over the financing-cost life (book and tax)", "CCY", "money",
           lambda t: (f"IF(AND({c.R('op', t)}=1,{c.R('oy', t)}<={I('fin_life')}),({c.tot('idc')}+{c.tot('fee')})/{I('fin_life')},0)"))

    # ================================================================== Tax Calc
    c.sheet("Tax Calc", "Third Schedule tax depreciation, WPPF and income tax: unlevered (for project cash flow) and "
            "levered (for equity cash flow, CFADS and profit)", cname, "C00000")
    c.section("Tax depreciation by Third Schedule class (assets in use from the first operating year)")
    classes = sorted({p["cls"] for p in inp["packages"]} | {"PM"})
    ncx = len(inp["packages"])
    cls_col = f"'Capex Inputs'!$F${cx['first']}:$F${cx['first'] + ncx - 1}"
    pk_tot_rng = f"Capex!$D${c.rows['pk0'][1]}:$D${c.rows[f'pk{ncx - 1}'][1]}"
    for cl in classes:
        rate, meth = refs["dep:" + cl]
        c.line(f"tadd_{cl}", f"{cl}: assets placed in use", "CCY", "money",
               lambda t, cl=cl: (f"IF({c.R('first_op', t)}=1,SUMPRODUCT(({cls_col}=\"{cl}\")*{pk_tot_rng}),0)"
                                 + (f"+{c.R('maint', t)}" if cl == "PM" else "")))
        c.line(f"tcum_{cl}", f"{cl}: cost to date", "CCY", "money", lambda t, cl=cl: f"{c.P(f'tcum_{cl}', t)}+{c.R(f'tadd_{cl}', t)}",
               total=False, indent=2)

        def dep(t, cl=cl, rate=rate, meth=meth):
            base = f"{c.P(f'twdv_{cl}', t)}+{c.R(f'tadd_{cl}', t)}"
            normal = f"IF({meth}=\"SL\",MIN({rate}*{c.R(f'tcum_{cl}', t)},{base}),{rate}*({base}))"
            if cl == "PM":
                return (f"IF({I('accelerated')}=\"yes\",{I('tax:acc1')}*{c.R('tadd_PM', t)}+{I('tax:acc2')}*{c.P('tadd_PM', t)},"
                        f"{normal})")
            return normal
        c.line(f"tdep_{cl}", f"{cl}: tax depreciation", "CCY", "money", dep, indent=2)
        c.line(f"twdv_{cl}", f"{cl}: written-down value, year-end", "CCY", "money",
               lambda t, cl=cl: f"{c.P(f'twdv_{cl}', t)}+{c.R(f'tadd_{cl}', t)}-{c.R(f'tdep_{cl}', t)}", total=False, indent=2)
    c.line("tdep", "Total tax depreciation", "CCY", "money", lambda t: "+".join(c.R(f"tdep_{cl}", t) for cl in classes), kind="total")
    c.gap()
    c.section("Settings")
    c.line("hol", "Tax-holiday exemption", "%", "pct",
           lambda t: f"'Annual Inputs'!{get_column_letter(FIRST + t - 1)}${refs['_holiday']}", total=False)
    c.scalar("w_eff", "WPPF rate applied", "%", "pct", lambda: f"IF({I('wppf')}=\"yes\",{I('tax:wppf')},0)")

    def tax_block(pre, title, taxable_fn, wppf_base):
        c.section(title)
        c.line(pre + "wppf", "WPPF: rate × profit before WPPF (nil in a loss year)", "CCY", "money",
               lambda t: f"{c.S('w_eff')}*MAX(0,{wppf_base(t)})")
        c.line(pre + "ti", "Taxable income", "CCY", "money", lambda t: f"IF({c.R('op', t)}=1,{taxable_fn(t)},0)", kind="total")
        c.line(pre + "grp", "Group basis: corporate rate × (1 - exemption) × taxable income", "CCY", "money",
               lambda t: f"{I('tax:corp')}*(1-{c.R('hol', t)})*{c.R(pre + 'ti', t)}")
        c.line(pre + "used", "Standalone: losses brought forward used", "CCY", "money",
               lambda t: f"MIN({c.P(pre + 'pool', t)},MAX(0,{c.R(pre + 'ti', t)}))", indent=2)
        c.line(pre + "pool", "Standalone: losses carried forward, year-end", "CCY", "money",
               lambda t: f"{c.P(pre + 'pool', t)}-{c.R(pre + 'used', t)}+MAX(0,-{c.R(pre + 'ti', t)})", total=False, indent=2)
        c.line(pre + "reg", "Standalone: regular tax", "CCY", "money",
               lambda t: f"{I('tax:corp')}*(1-{c.R('hol', t)})*(MAX(0,{c.R(pre + 'ti', t)})-{c.R(pre + 'used', t)})", indent=2)
        c.line(pre + "tt", "Standalone: turnover tax on revenue", "CCY", "money",
               lambda t: f"{I('tax:tt')}*(1-{c.R('hol', t)})*{c.R('rev', t)}", indent=2)
        c.line(pre + "sa", "Standalone: higher of turnover tax and regular tax less credit", "CCY", "money",
               lambda t: f"IF({c.R('op', t)}=1,MAX({c.R(pre + 'tt', t)},{c.R(pre + 'reg', t)}-{c.P(pre + 'credit', t)}),0)", indent=2)
        c.line(pre + "credit", "Standalone: excess turnover tax carried forward, year-end", "CCY", "money",
               lambda t: (f"IF({c.R('op', t)}=1,{c.P(pre + 'credit', t)}-MAX(0,MIN({c.P(pre + 'credit', t)},{c.R(pre + 'reg', t)}-"
                          f"{c.R(pre + 'tt', t)}))+MAX(0,{c.R(pre + 'tt', t)}-{c.R(pre + 'reg', t)}),{c.P(pre + 'credit', t)})"),
               total=False, indent=2)
        c.line(pre + "tax", "Income tax (negative = saving on the group basis)", "CCY", "money",
               lambda t: f"IF({c.R('op', t)}=1,IF({I('tax_mode')}=\"group\",{c.R(pre + 'grp', t)},"
                         f"{c.R(pre + 'sa', t)}),0)", kind="grand")
        c.gap()

    tax_block("u_", "Unlevered tax (project cash flow: no interest deduction)",
              lambda t: f"{c.R('ebitda', t)}-{c.R('u_wppf', t)}-{c.R('tdep', t)}", lambda t: c.R("ebit_u", t))
    c.section("Levered profit")
    c.line("pbw_l", "Profit before WPPF and tax: EBIT - financing-cost write-off - interest", "CCY", "money",
           lambda t: f"{c.R('ebit_u', t)}-{c.R('bdep_fin', t)}-{c.R('int_op', t)}-{c.R('cc_int', t)}", kind="total")
    c.gap()
    tax_block("l_", "Levered tax (equity cash flow, CFADS, profit)",
              lambda t: (f"{c.R('ebitda', t)}-{c.R('l_wppf', t)}-{c.R('tdep', t)}-{c.R('bdep_fin', t)}-{c.R('int_op', t)}"
                         f"-{c.R('cc_int', t)}"), lambda t: c.R("pbw_l", t))
    c.line("pat", "Profit after WPPF and tax", "CCY", "money",
           lambda t: f"{c.R('pbw_l', t)}-{c.R('l_wppf', t)}-{c.R('l_tax', t)}", kind="grand")

    # ================================================================== Cash Flow
    c.sheet("Cash Flow", "Project and equity cash flows, CFADS and debt service cover", cname, "00B050")
    c.section("Project (unlevered) free cash flow")
    c.line("cf_ebitda", "EBITDA", "CCY", "money", lambda t: c.R("ebitda", t))
    c.line("cf_wppf", "WPPF", "CCY", "money", lambda t: f"-{c.R('u_wppf', t)}")
    c.line("cf_tax", "Income tax on unlevered profit", "CCY", "money", lambda t: f"-{c.R('u_tax', t)}")
    c.line("cf_capex", "Capital cost", "CCY", "money", lambda t: f"-{c.R('capex', t)}")
    c.line("cf_maint", "Maintenance capex", "CCY", "money", lambda t: f"-{c.R('maint', t)}")
    c.line("cf_nwc", "Increase in net working capital", "CCY", "money", lambda t: f"-{c.R('dnwc', t)}")
    c.line("salvage", "Salvage value, after tax (last year)", "CCY", "money",
           lambda t: f"IF({c.R('last', t)}=1,{I('salvage_pct')}*{c.tot('capex')},0)")
    c.line("nwc_rel", "Working capital released (last year)", "CCY", "money", lambda t: f"IF({c.R('last', t)}=1,{c.R('nwc', t)},0)")
    c.line("fcf", "Project free cash flow", "CCY", "money",
           lambda t: "+".join(c.R(k, t) for k in ("cf_ebitda", "cf_wppf", "cf_tax", "cf_capex", "cf_maint", "cf_nwc",
                                                   "salvage", "nwc_rel")), kind="grand")
    c.line("df", "Discount factor at the project discount rate", "", "factor", lambda t: f"1/(1+{I('wacc')})^{c.R('t', t)}", total=False)
    c.line("pv", "Present value", "CCY", "money", lambda t: f"{c.R('fcf', t)}*{c.R('df', t)}")
    c.line("cum", "Cumulative free cash flow", "CCY", "money", lambda t: f"{c.P('cum', t)}+{c.R('fcf', t)}", total=False)
    c.line("cum_pv", "Cumulative present value", "CCY", "money", lambda t: f"{c.P('cum_pv', t)}+{c.R('pv', t)}", total=False)
    c.line("pb", "Payback crossing (years from start of construction)", "years", "num2",
           lambda t: (f"IF(AND({c.P('cum', t)}<0,{c.R('cum', t)}>=0),{c.R('t', t)}-1-{c.P('cum', t)}/{c.R('fcf', t)},\"\")"),
           total=False)
    c.line("dpb", "Discounted payback crossing", "years", "num2",
           lambda t: (f"IF(AND({c.P('cum_pv', t)}<0,{c.R('cum_pv', t)}>=0),{c.R('t', t)}-1-{c.P('cum_pv', t)}/{c.R('pv', t)},\"\")"),
           total=False)
    c.gap()
    c.section("Cash flow available for debt service (CFADS) and cover")
    c.line("cfads", "CFADS: EBITDA - WPPF - tax - maintenance capex - working capital + cash credit - its interest", "CCY",
           "money", lambda t: (f"IF({c.R('op', t)}=1,{c.R('ebitda', t)}-{c.R('l_wppf', t)}-{c.R('l_tax', t)}-{c.R('maint', t)}"
                               f"-{c.R('dnwc', t)}+{c.R('dcc', t)}-{c.R('cc_int', t)},0)"), kind="total")
    c.line("ds", "Term-loan debt service: interest + principal", "CCY", "money", lambda t: f"{c.R('int_op', t)}+{c.R('principal', t)}")
    c.line("dscr", "Debt service cover ratio (DSCR)", "×", "ratio",
           lambda t: f"IF({c.R('ds', t)}>0,{c.R('cfads', t)}/{c.R('ds', t)},\"\")", total=False, kind="total")
    c.line("llcr_pv", "CFADS over the loan life, discounted at the loan rate to the start of operations", "CCY", "money",
           lambda t: (f"IF(AND({c.R('op', t)}=1,{c.R('oy', t)}<={I('grace')}+{I('repay_years')}),"
                      f"{c.R('cfads', t)}/(1+{I('tl_rate')})^{c.R('oy', t)},0)"))
    c.gap()
    c.section("Equity free cash flow")
    eq_rows = [("e_ebitda", "EBITDA", lambda t: c.R("ebitda", t)),
               ("e_wppf", "WPPF", lambda t: f"-{c.R('l_wppf', t)}"),
               ("e_tax", "Income tax on levered profit", lambda t: f"-{c.R('l_tax', t)}"),
               ("e_capex", "Capital cost and maintenance capex", lambda t: f"-{c.R('capex', t)}-{c.R('maint', t)}"),
               ("e_nwc", "Increase in net working capital", lambda t: f"-{c.R('dnwc', t)}"),
               ("e_draw", "Term loan drawn", lambda t: c.R("draw", t)),
               ("e_int", "Term-loan interest (incl. during construction)", lambda t: f"-{c.R('interest', t)}"),
               ("e_prin", "Principal repaid", lambda t: f"-{c.R('principal', t)}"),
               ("e_fee", "Fees", lambda t: f"-{c.R('fee', t)}"),
               ("e_cc", "Cash credit drawn, less interest and final repayment",
                lambda t: f"{c.R('dcc', t)}-{c.R('cc_int', t)}-{c.R('cc_repay', t)}"),
               ("e_term", "Salvage value and working capital released", lambda t: f"{c.R('salvage', t)}+{c.R('nwc_rel', t)}")]
    for key, lab, f in eq_rows:
        c.line(key, lab, "CCY", "money", f)
    c.line("fcfe", "Equity free cash flow", "CCY", "money", lambda t: "+".join(c.R(k, t) for k, _, _ in eq_rows), kind="grand")
    c.line("cum_e", "Cumulative equity cash flow", "CCY", "money", lambda t: f"{c.P('cum_e', t)}+{c.R('fcfe', t)}", total=False)
    c.line("ident", "Check: equity flow - project flow - financing flows - tax and WPPF difference (should be 0)", "CCY",
           "money", lambda t: (f"{c.R('fcfe', t)}-{c.R('fcf', t)}-({c.R('draw', t)}-{c.R('interest', t)}-{c.R('principal', t)}"
                               f"-{c.R('fee', t)}+{c.R('dcc', t)}-{c.R('cc_int', t)}-{c.R('cc_repay', t)})"
                               f"-({c.R('u_wppf', t)}-{c.R('l_wppf', t)})-({c.R('u_tax', t)}-{c.R('l_tax', t)})"))

    # ================================================================== Returns
    ws = wb.create_sheet("Returns")
    setup_sheet(ws, "Returns and lender metrics", "Every figure is a formula on the tabs to the left; scenario as "
                "selected on the Scenarios tab", cname, tab_color="00B050",
                widths={"A": 2, "B": 84, "C": 9, "D": 18, "E": 80})
    c.ws, c.r, c.ws_title = ws, 5, "Returns"
    header_band(ws, 4, ["Measure", "Unit", "Value", "How it is calculated"])
    last_c = nc
    fcf_rng, fcfe_rng = c.span("fcf"), c.span("fcfe")
    c.scalar("scen", "Scenario", "", "text", lambda: SC["scen_in_use"])
    _section(ws, c.r, "Project cost and means of finance", last_col=5)
    c.r += 1
    c.scalar("gross", "Capital cost (incl. contingency and import duty)", "CCY", "money", lambda: c.tot("capex"))
    c.scalar("r_idc", "Interest during construction", "CCY", "money", lambda: c.tot("idc"))
    c.scalar("r_fee", "Upfront and processing fee", "CCY", "money", lambda: c.tot("fee"))
    c.scalar("project_cost", "Total project cost", "CCY", "money", lambda: f"{c.S('gross')}+{c.S('r_idc')}+{c.S('r_fee')}",
             kind="total")
    c.scalar("loan", "Term loan", "CCY", "money", lambda: c.tot("draw"))
    c.scalar("equity", "Sponsors' equity", "CCY", "money", lambda: c.tot("equity_in"))
    c.scalar("debt_equity", "Debt : equity (loan / equity)", "×", "ratio", lambda: f"IF({c.S('equity')}=0,0,{c.S('loan')}/{c.S('equity')})")
    c.scalar("debt_pct", "Loan share of total project cost", "%", "pct", lambda: f"{c.S('loan')}/{c.S('project_cost')}")
    c.scalar("peak_equity", "Peak equity at risk (lowest cumulative equity cash flow)", "CCY", "money",
             lambda: f"-MIN(0,MIN({c.span('cum_e')}))")
    c.r += 1
    _section(ws, c.r, "Project returns (unlevered, after tax)", last_col=5)
    c.r += 1
    c.scalar("npv", "Net present value at the project discount rate", "CCY", "money", lambda: f"NPV({I('wacc')},{fcf_rng})",
             kind="grand", note="discounted to the start of construction; year-end cash flows")
    c.scalar("irr", "Internal rate of return (IRR)", "%", "pct2", lambda: f"IFERROR(IRR({fcf_rng}),\"n/a\")", kind="total")
    c.scalar("mirr", "Modified IRR (finance and reinvestment at the discount rate)", "%", "pct2",
             lambda: f"IFERROR(MIRR({fcf_rng},{I('wacc')},{I('wacc')}),\"n/a\")",
             note="avoids IRR's assumption that cash is reinvested at the IRR")
    c.scalar("pi", "Profitability index (1 + NPV / PV of construction outflows)", "×", "ratio",
             lambda: f"1+{c.S('npv')}/-NPV({I('wacc')},{c.span('fcf', 1, last_c)})")
    c.scalar("payback", "Payback (years from the start of construction)", "years", "num2",
             lambda: f"IF(COUNT({c.span('pb')})=0,\"beyond horizon\",MIN({c.span('pb')}))")
    c.scalar("payback_ops", "Payback (years from the start of operations)", "years", "num2",
             lambda: f"IF(ISNUMBER({c.S('payback')}),{c.S('payback')}-{I('nc')},\"beyond horizon\")")
    c.scalar("disc_payback", "Discounted payback (years from the start of construction)", "years", "num2",
             lambda: f"IF(COUNT({c.span('dpb')})=0,\"beyond horizon\",MIN({c.span('dpb')}))")
    c.scalar("hurdle_ok", "Decision: NPV positive and IRR above the discount rate", "", "text",
             lambda: f"IF(AND({c.S('npv')}>0,ISNUMBER({c.S('irr')})),IF({c.S('irr')}>{I('wacc')},\"MEETS HURDLE\",\"BELOW HURDLE\"),\"BELOW HURDLE\")",
             kind="total")
    c.r += 1
    _section(ws, c.r, "Equity returns", last_col=5)
    c.r += 1
    c.scalar("eq_npv", "Equity NPV at the cost of equity", "CCY", "money", lambda: f"NPV({I('ke')},{fcfe_rng})", kind="total")
    c.scalar("eq_irr", "Equity IRR", "%", "pct2", lambda: f"IFERROR(IRR({fcfe_rng}),\"n/a\")", kind="total")
    c.r += 1
    _section(ws, c.r, "Lender metrics", last_col=5)
    c.r += 1
    c.scalar("dscr_min", "Minimum DSCR", "×", "ratio", lambda: f"MIN({c.span('dscr')})", kind="total")
    c.scalar("dscr_avg", "Average DSCR over the repayment years", "×", "ratio", lambda: f"AVERAGE({c.span('dscr')})")
    c.scalar("llcr", "Loan life cover ratio at the start of operations (LLCR)", "×", "ratio",
             lambda: f"SUM({c.span('llcr_pv')})/INDEX({c.span('bal_close')},{I('nc')})",
             note="PV of CFADS over the loan life / loan outstanding when operations start")
    c.scalar("normal_col", "Normal year (first year at peak utilisation)", "op. year", "count",
             lambda: f"MATCH(MAX({c.span('util')}),{c.span('util')},0)-{I('nc')}")
    norm = lambda key: f"INDEX({c.span(key)},{c.S('normal_col')}+{I('nc')})"  # noqa: E731
    c.scalar("bep", "Break-even capacity utilisation, normal year (fixed costs incl. depreciation and interest)", "%", "pct",
             lambda: (f"({norm('fixed')}+{norm('bdep_pk')}+{norm('bdep_maint')}+{norm('bdep_fin')}+{norm('int_op')}"
                      f"+{norm('cc_int')})/{norm('contrib')}*MAX({c.span('util')})"), kind="total",
             note="fixed costs / contribution × utilisation: the capacity at which profit before tax is nil")
    c.scalar("cash_bep", "Cash break-even utilisation, normal year (excl. depreciation)", "%", "pct",
             lambda: f"({norm('fixed')}+{norm('int_op')}+{norm('cc_int')})/{norm('contrib')}*MAX({c.span('util')})")
    c.scalar("roi", "Average return on total project cost (profit after tax)", "%", "pct",
             lambda: f"SUM({c.span('pat', nc + 1)})/{I('N')}/{c.S('project_cost')}")

    # ================================================================== Checks
    ws = wb.create_sheet("Checks")
    setup_sheet(ws, "Checks", "Integrity checks: every one must read OK before the model is used", cname, tab_color="808080",
                widths={"A": 2, "B": 70, "C": 14, "D": 16, "E": 60})
    header_band(ws, 5, ["Check", "Result", "Value", "Note"])
    c.ws, c.ws_title = ws, "Checks"
    checks = []
    rr = 6

    def chk(name, value_f, result_f, note=""):
        nonlocal rr
        ws.cell(rr, 2, name).font = font()
        c.pending.append((ws, rr, 4, value_f, "money2", "formula"))
        c.pending.append((ws, rr, 3, (lambda rr=rr: result_f(f"D{rr}")), "text", "formula"))
        ws.cell(rr, 5, note).font = font(MUTED, size=9, italic=True)
        checks.append(rr)
        rr += 1

    for j, p in enumerate(inp["packages"]):
        r_in = cx["first"] + j
        a, b = get_column_letter(cx["phase_col"]), get_column_letter(cx["phase_col"] + nc - 1)
        chk(f"Phasing of '{p['name']}' totals 100%", lambda r_in=r_in, a=a, b=b: f"SUM('Capex Inputs'!{a}{r_in}:{b}{r_in})",
            lambda v: f"IF(ROUND({v},4)=1,\"OK\",\"CHECK\")")
    chk("Sources = uses during construction (loan + equity = capital cost + interest during construction + fees)",
        lambda: f"{c.S('loan')}+{c.S('equity')}-{c.S('project_cost')}", lambda v: f"IF(ROUND({v},0)=0,\"OK\",\"CHECK\")")
    chk("Term loan fully repaid within the appraisal", lambda: f"INDEX({c.span('bal_close')},{I('nc')}+{I('N')})",
        lambda v: f"IF(ROUND({v},0)=0,\"OK\",\"CHECK\")")
    chk("Loan balance never negative", lambda: f"MIN({c.span('bal_close')})", lambda v: f"IF(ROUND({v},0)>=0,\"OK\",\"CHECK\")")
    chk("Grace + repayment years fit in the operating years", lambda: f"{I('N')}-{I('grace')}-{I('repay_years')}",
        lambda v: f"IF({v}>=0,\"OK\",\"CHECK\")")
    chk("Equity cash flow reconciles to project cash flow (sum of absolute differences)",
        lambda: f"SUMPRODUCT(ABS({c.span('ident')}))", lambda v: f"IF(ROUND({v},0)=0,\"OK\",\"CHECK\")")
    chk("Timeline: construction + operating years = columns built", lambda: f"{I('nc')}+{I('N')}-COUNT({c.span('t')})",
        lambda v: f"IF({v}=0,\"OK\",\"CHECK\")", "change the number of years only by rebuilding the model")
    chk("Sensitivity multipliers at 100% (delivered model)",
        lambda: "+".join(f"ABS({refs['scen:' + d][2]}-1)" for d in engine.DRIVERS), lambda v: f"IF(ROUND({v},6)=0,\"OK\",\"CHECK\")")
    chk("Standalone basis: no losses still unused after the carry-forward limit",
        lambda: f"SUMPRODUCT(({c.span('oy')}>{I('tax:loss_years')})*{c.span('l_pool')})",
        lambda v: f"IF({I('tax_mode')}=\"group\",\"n/a\",IF(ROUND({v},0)=0,\"OK\",\"REVIEW\"))",
        "business losses lapse after the limit, unabsorbed depreciation does not; the model does not expire either: "
        "confirm the split with the tax computation")
    chk("Tax holiday used only with a citation", lambda: f"SUM({c.span('hol')})",
        lambda v: f"IF({v}=0,\"n/a\",IF('Annual Inputs'!{get_column_letter(6 + T)}{refs['_holiday']}<>\"\",\"OK\",\"CHECK\"))")
    ws.cell(rr + 1, 2, "Overall").font = font(bold=True)
    c.pending.append((ws, rr + 1, 3, lambda: (f"IF(COUNTIF(C{checks[0]}:C{checks[-1]},\"CHECK\")>0,\"CHECK\","
                                              f"IF(COUNTIF(C{checks[0]}:C{checks[-1]},\"REVIEW\")>0,\"OK, REVIEW\",\"ALL OK\"))"),
                      "text", "total"))
    ws.cell(rr + 2, 2, "CHECK = the model is wrong and must not be used; REVIEW = a point for the firm to confirm").font =         font(MUTED, size=9, italic=True)
    c.sc["checks_overall"] = f"Checks!$C${rr + 1}"
    ok_flag_format(ws, f"C6:C{rr + 1}")

    # ================================================================== Sensitivity (engine results)
    sens = {s: engine.sensitivities(inp, s) for s in ("Base",)}
    runs = {s: engine.run(inp, s) for s in ("Base", "Downside", "Upside")}
    sens_layout = write_sensitivity(sens_ws, inp, c, SC, ccy)

    # ================================================================== Assumptions Register
    write_register(wb, inp, problems, cname)
    build_cover(cover, inp, c, st, eng, as_of, cname, ccy)

    c.flush()
    for ws in wb.worksheets:
        if ws.title in ("Timeline", "Capex", "Operations", "Financing", "Tax Calc", "Cash Flow"):
            negative_red(ws, f"D7:{get_column_letter(FIRST + T - 1)}{ws.max_row}")
    order = ["Cover", "Returns", "Sensitivity", "Checks", "Project", "Capex Inputs", "Products", "Annual Inputs",
             "Tax Rates", "Scenarios", "Timeline", "Capex", "Operations", "Financing", "Tax Calc", "Cash Flow",
             "Assumptions Register"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True

    root = out_root or brlib.engagement_dir(eng, client=client, create=True)
    out_dir = os.path.join(root, brlib.MODULE_DIRS["Plan"])
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{eng}_Capex_Appraisal_{ccy}.xlsx")
    saved = brlib.safe_save(wb.save, path)
    keys = ["capex", "maint", "rev", "varcost", "ebitda", "nwc", "dnwc", "draw", "interest", "principal", "bal_close",
            "cc", "cc_int", "tdep", "u_tax", "l_tax", "u_wppf", "l_wppf", "pat", "fcf", "fcfe", "cfads", "ds", "dscr"]
    meta = {"module": "Plan", "version": VERSION, "tool": "capex", "workbook": os.path.basename(saved),
            "input": os.path.abspath(input_path), "generated": as_of, "engagement": eng, "client": client,
            "currency": ccy, "first_fy": inp["first_fy"], "nc": nc, "N": N, "project": inp.get("project"),
            "tax_mode": inp["tax_mode"], "scenario_cell": refs["scenario"],
            "sens_cells": {d: refs["scen:" + d][2] for d in engine.DRIVERS}, "sens_layout": sens_layout,
            "rows": {k: list(c.rows[k]) for k in keys}, "scalars": dict(c.sc),
            "metrics": {s: r["metrics"] for s, r in runs.items()},
            "series": {s: {k: r["series"][k] for k in keys} for s, r in runs.items()},
            "sensitivity": sens["Base"], "input_issues": problems,
            "client_name": inp.get("client"), "packages": [
                {"name": p["name"], "cls": p["cls"], "life": p["life"], "import_share": p["import_share"], "duty": p["duty"],
                 "amount": p["amount"], "total": sum(runs["Base"]["series"][f"pk{j}"]), "source": p.get("source")}
                for j, p in enumerate(inp["packages"])],
            "products": inp["products"], "util": inp["util"],
            "terms": {k: inp[k] for k in ("wacc", "ke", "debt_share", "tl_rate", "grace", "repay_years", "fee", "cc_share",
                                          "cc_rate", "contingency", "salvage_pct", "company_category", "accelerated", "wppf")},
            "extra_series": {s: {k: r["series"][k] for k in ("bal_open", "idc", "int_op", "fee", "equity_in", "bdep_pk",
                                                             "bdep_maint", "bdep_fin", "pbw_l", "fixed", "contrib", "dcc",
                                                             "util")} for s, r in runs.items()}}
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(meta, open(os.path.join(hd, "capex_appraisal.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": "Plan", "version": VERSION, "step": "capex_appraisal",
                                 "outputs": [os.path.relpath(saved, root)], "as_of": as_of})
    return saved, root, meta


BE_TESTS = [  # key, driver, target, search from, search to (engine.sensitivities), label, meaning
    ("price_npv0", "price", "npv", 0.3, 1.0, "Selling prices at which NPV = 0",
     "prices can fall this far before the project destroys value"),
    ("volume_npv0", "volume", "npv", 0.05, 1.0, "Sales volumes at which NPV = 0", "volumes can fall this far"),
    ("var_npv0", "var", "npv", 1.0, 3.0, "Variable cost a unit at which NPV = 0", "unit costs can rise this far"),
    ("capex_npv0", "capex", "npv", 1.0, 5.0, "Capital cost at which NPV = 0", "the overrun the project can absorb"),
    ("price_dscr1", "price", "dscr", 0.3, 1.0, "Selling prices at which the minimum DSCR = 1.00x",
     "the fall at which the loan is no longer covered in its worst year"),
    ("volume_dscr1", "volume", "dscr", 0.05, 1.0, "Sales volumes at which the minimum DSCR = 1.00x", "")]
GRID = 40          # breakeven grid intervals (layout; the multipliers come from the search range inputs)
SCEN_MEASURES = [("npv", "Project NPV", "money"), ("irr", "Project IRR", "pct2"), ("eq_irr", "Equity IRR", "pct2"),
                 ("dscr_min", "Minimum DSCR", "ratio"), ("llcr", "LLCR", "ratio"), ("payback", "Payback (years)", "num2"),
                 ("bep", "Break-even utilisation", "pct")]


def sens_controls(ws, refs, client):
    """Control cells that the Sensitivity data tables vary (Excel requires them on the same tab as the tables), and
    the multiplier each driver receives from them. Fixed addresses, so the model can link to them before the tables
    are written."""
    setup_sheet(ws, "Sensitivity, breakevens and scenarios", "Live: Excel data tables re-run the whole model for each "
                "row. Base scenario unless stated. Requires calculation set to Automatic (including data tables).",
                client, tab_color="00B050", widths={"A": 2, "B": 50, "C": 16, "D": 16, "E": 14, "F": 14, "G": 14,
                                                     "H": 14, "I": 16, "J": 10, "K": 14, "L": 16})
    _section(ws, 5, "Controls: leave the blank cells blank (the data tables set them); the delivered model uses 100%",
             last_col=12)
    rows = [("case", "Sensitivity case (tornado table)", None, "count"),
            ("be_id", "Breakeven test (breakeven table)", None, "count"),
            ("be_pos", "Breakeven grid position, 0 = search from, 1 = search to", None, "pct"),
            ("scen_ovr", "Scenario override (scenario table)", None, "text"),
            ("step", "Tornado step (each driver down and up by)", 0.10, "pct")]
    SC = {}
    for i, (k, lab, v, fmt) in enumerate(rows):
        r = 6 + i
        ws.cell(r, 2, lab).font = font()
        c = ws.cell(r, 3, v)
        style_value(c, fmt, "input")
        SC[k] = f"Sensitivity!$C${r}"
    ws.cell(11, 2, "Scenario in use by the model").font = font(bold=True)
    style_value(ws.cell(11, 3, f'=IF($C$9="",{refs["scenario"]},$C$9)'), "text", "link")
    SC["scen_in_use"] = "Sensitivity!$C$11"
    _section(ws, 13, "Multiplier applied to each driver by the tables (100% when the controls are blank)", last_col=12)
    for i, d in enumerate(engine.DRIVERS):
        r = 14 + i
        ws.cell(r, 2, capin.DRIVER_LABELS[d]).font = font()
        f = (f'=IF(ISNUMBER($C$6),IF(INDEX($C$22:$C$31,$C$6)="{d}",INDEX($F$22:$F$31,$C$6),1),1)'
             f'*IF(ISNUMBER($C$7),IF(INDEX($D$35:$D$40,$C$7)="{d}",INDEX($F$35:$F$40,$C$7)+$C$8*'
             f'(INDEX($G$35:$G$40,$C$7)-INDEX($F$35:$F$40,$C$7)),1),1)')
        style_value(ws.cell(r, 3, f), "pct")
        SC["flex:" + d] = f"Sensitivity!$C${r}"
    # tornado cases
    _section(ws, 20, "Tornado cases", last_col=12)
    header_band(ws, 21, ["Case", "Driver", "Side", "Key", "Multiplier"])
    for i, d in enumerate(engine.DRIVERS):
        for j, side in enumerate(("low", "high")):
            r = 22 + 2 * i + j
            style_value(ws.cell(r, 2, "=ROW()-ROW($B$21)"), "count")
            ws.cell(r, 3, d).font = font()
            ws.cell(r, 4, side).font = font()
            style_value(ws.cell(r, 5, f'=C{r}&"|"&D{r}'), "text")
            style_value(ws.cell(r, 6, f'=IF(D{r}="low",1-$C$10,1+$C$10)'), "pct")
    # breakeven tests
    _section(ws, 33, "Breakeven tests: the multiplier on one driver at which NPV = 0 or the minimum DSCR = 1.00x",
             last_col=12)
    header_band(ws, 34, ["Test", "Key", "Driver", "Target", "Search from", "Search to", "Breakeven", "Meaning"])
    for i, (key, d, tgt, lo, hi, lab, mean) in enumerate(BE_TESTS):
        r = 35 + i
        style_value(ws.cell(r, 2, "=ROW()-ROW($B$34)"), "count")
        for col, v in ((3, key), (4, d), (5, tgt), (8, lab), (9, mean)):
            ws.cell(r, col, v).font = font(size=9 if col == 9 else 10)
        style_value(ws.cell(r, 6, lo), "pct", "input")
        style_value(ws.cell(r, 7, hi), "pct", "input")
    return SC


def write_sensitivity(ws, inp, c, SC, ccy):
    """Tornado, breakevens and scenarios as live Excel data tables (no pasted values)."""
    from openpyxl.worksheet.formula import DataTableFormula
    M = c.sc
    nD = len(engine.DRIVERS)
    # ---------------------------------------------------------------- engine room (data tables)
    r0 = 66
    _section(ws, r0, "Data tables: Excel re-runs the whole model for each row (do not edit below this line)", last_col=12)
    # tornado table: input values = case ids, column input = Sensitivity case
    th = r0 + 1
    header_band(ws, th, ["Case", "NPV", "IRR", "Min DSCR"])
    tf = th + 1
    ws.cell(tf, 2, "Model now").font = font(MUTED, size=9)
    for j, k in enumerate(("npv", "irr", "dscr_min")):
        style_value(ws.cell(tf, 3 + j, f"={M[k]}"), ["money", "pct2", "ratio"][j], "link")
    ta, tz = tf + 1, tf + 2 * nD
    for r in range(ta, tz + 1):
        style_value(ws.cell(r, 2, f"=ROW()-ROW($B${tf})"), "count")
        for j, fmt in enumerate(("money", "pct2", "ratio")):
            style_value(ws.cell(r, 3 + j), fmt)
    ws.cell(ta, 3).value = DataTableFormula(ref=f"C{ta}:E{tz}", dt2D=False, dtr=False, r1=SC["case"].split("!")[1].replace("$", ""))
    # per driver
    ph = tz + 2
    header_band(ws, ph, ["Driver", "Code", "Low case", "High case", "NPV low", "NPV high", "IRR low", "IRR high",
                         "DSCR low", "DSCR high", "NPV swing"])
    pa = ph + 1
    for i, d in enumerate(engine.DRIVERS):
        r = pa + i
        ws.cell(r, 2, capin.DRIVER_LABELS[d]).font = font()
        ws.cell(r, 3, d).font = font(MUTED, size=9)
        style_value(ws.cell(r, 4, f'=MATCH(C{r}&"|low",$E$22:$E$31,0)'), "count")
        style_value(ws.cell(r, 5, f'=MATCH(C{r}&"|high",$E$22:$E$31,0)'), "count")
        for j, (col, side) in enumerate((("C", "D"), ("C", "E"), ("D", "D"), ("D", "E"), ("E", "D"), ("E", "E"))):
            style_value(ws.cell(r, 6 + j, f"=INDEX(${col}${ta}:${col}${tz},{side}{r})"),
                        ["money", "money", "pct2", "pct2", "ratio", "ratio"][j])
        style_value(ws.cell(r, 12, f"=ABS(G{r}-F{r})"), "money")
    pz = pa + nD - 1
    # breakeven 2D table: row input = test id, column input = grid position
    bh = pz + 2
    header_band(ws, bh, ["Grid position", "Test 1 .. 6: NPV, or minimum DSCR - 1"])
    bc = bh + 1
    nB = len(BE_TESTS)
    lastc = get_column_letter(2 + nB)
    style_value(ws.cell(bc, 2, f'=IFERROR(IF(INDEX($E$35:$E$40,$C$7)="npv",{M["npv"]},{M["dscr_min"]}-1),"")'), "money")
    for j in range(nB):
        style_value(ws.cell(bc, 3 + j, f"=COLUMN()-COLUMN($B${bc})"), "count")
    ga, gz = bc + 1, bc + 1 + GRID
    for r in range(ga, gz + 1):
        style_value(ws.cell(r, 2, f"=(ROW()-ROW($B${bc})-1)/(ROWS($B${ga}:$B${gz})-1)"), "pct")
        for j in range(nB):
            style_value(ws.cell(r, 3 + j), "money")
    ws.cell(ga, 3).value = DataTableFormula(ref=f"C{ga}:{lastc}{gz}", dt2D=True, dtr=True,
                                            r1=SC["be_id"].split("!")[1].replace("$", ""),
                                            r2=SC["be_pos"].split("!")[1].replace("$", ""))
    # crossings: interval k (1..GRID) where the sign changes
    xh = gz + 2
    header_band(ws, xh, ["Interval", "Sign change in interval (first one used)"])
    xa, xz = xh + 1, xh + GRID
    for r in range(xa, xz + 1):
        k = r - xa
        style_value(ws.cell(r, 2, f"=ROW()-ROW($B${xh})"), "count")
        for j in range(nB):
            cl = get_column_letter(3 + j)
            a, b = f"{cl}{ga + k}", f"{cl}{ga + k + 1}"
            style_value(ws.cell(r, 3 + j, f'=IF(AND(ISNUMBER({a}),ISNUMBER({b})),IF(SIGN({a})*SIGN({b})<=0,$B{r},""),"")'),
                        "count")
    kr, mr = xz + 1, xz + 2
    ws.cell(kr, 2, "First interval with a sign change").font = font(bold=True)
    ws.cell(mr, 2, "Breakeven multiplier (linear between grid points)").font = font(bold=True)
    for j in range(nB):
        cl = get_column_letter(3 + j)
        style_value(ws.cell(kr, 3 + j, f'=IF(COUNT({cl}{xa}:{cl}{xz})=0,"",MIN({cl}{xa}:{cl}{xz}))'), "count")
        tid = f"{cl}${bc}"
        lo, hi = f"INDEX($F$35:$F$40,{tid})", f"INDEX($G$35:$G$40,{tid})"
        fk, fk1 = f"INDEX({cl}${ga}:{cl}${gz},{cl}{kr})", f"INDEX({cl}${ga}:{cl}${gz},{cl}{kr}+1)"
        style_value(ws.cell(mr, 3 + j, f'=IF({cl}{kr}="","none in range",IFERROR({lo}+({cl}{kr}-1+{fk}/({fk}-{fk1}))'
                                        f'/(ROWS({cl}${ga}:{cl}${gz})-1)*({hi}-{lo}),{lo}+({cl}{kr}-1)/(ROWS({cl}${ga}:'
                                        f'{cl}${gz})-1)*({hi}-{lo})))'), "pct")
    # ---------------------------------------------------------------- visible results
    _section(ws, 42, "Tornado: each driver down and up by the step, all else at Base (largest NPV swing first)",
             last_col=12)
    header_band(ws, 43, ["Driver", "NPV low", "NPV high", "IRR low", "IRR high", "Min DSCR low", "Min DSCR high",
                         f"NPV swing ({ccy})", "Row"], height=30)
    for i in range(nD):
        r = 44 + i
        style_value(ws.cell(r, 10, f"=MATCH(LARGE($L${pa}:$L${pz},ROW()-ROW($B$43)),$L${pa}:$L${pz},0)"), "count")
        style_value(ws.cell(r, 2, f"=INDEX($B${pa}:$B${pz},$J{r})"), "text")
        ws.cell(r, 2).alignment = Alignment(horizontal="left")
        for j, (col, fmt) in enumerate((("F", "money"), ("G", "money"), ("H", "pct2"), ("I", "pct2"), ("J", "ratio"),
                                        ("K", "ratio"), ("L", "money"))):
            style_value(ws.cell(r, 3 + j, f"=INDEX(${col}${pa}:${col}${pz},$J{r})"), fmt)
    _section(ws, 50, "Breakevens (change from Base, all else equal)", last_col=12)
    header_band(ws, 51, ["Breakeven", "Multiplier", "Change", "Meaning"])
    for i in range(nB):
        r = 52 + i
        style_value(ws.cell(r, 2, f"=INDEX($H$35:$H$40,ROW()-ROW($B$51))"), "text")
        ws.cell(r, 2).alignment = Alignment(horizontal="left")
        style_value(ws.cell(r, 3, f"=INDEX($C${mr}:${lastc}${mr},ROW()-ROW($B$51))"), "pct")
        style_value(ws.cell(r, 4, f'=IF(ISNUMBER(C{r}),C{r}-1,"")'), "pct")
        style_value(ws.cell(r, 5, f"=INDEX($I$35:$I$40,ROW()-ROW($B$51))"), "text")
        ws.cell(r, 5).alignment = Alignment(horizontal="left")
        ws.cell(r, 5).font = font(MUTED, size=9, italic=True)
        style_value(ws.cell(r, 11, f"=INDEX($C$35:$C$40,ROW()-ROW($B$51))"), "text")
    _section(ws, 59, "Scenarios", last_col=12)
    header_band(ws, 60, ["Scenario"] + [lab for _, lab, _ in SCEN_MEASURES], height=30)
    ws.cell(61, 2, "Model now").font = font(MUTED, size=9)
    for j, (k, _, fmt) in enumerate(SCEN_MEASURES):
        style_value(ws.cell(61, 3 + j, f"={M[k]}"), fmt, "link")
    for i, s in enumerate(("Base", "Downside", "Upside")):
        ws.cell(62 + i, 2, s).font = font(bold=True)
        for j, (_, _, fmt) in enumerate(SCEN_MEASURES):
            style_value(ws.cell(62 + i, 3 + j), fmt)
    ws.cell(62, 3).value = DataTableFormula(ref=f"C62:{get_column_letter(2 + len(SCEN_MEASURES))}64", dt2D=False, dtr=False,
                                            r1=SC["scen_ovr"].split("!")[1].replace("$", ""))
    ws.freeze_panes = "C6"
    return {"tornado_rows": (44, 44 + nD - 1), "breakeven_rows": (52, 52 + nB - 1), "scenario_rows": (62, 64)}


def write_register(wb, inp, problems, client):
    ws = wb.create_sheet("Assumptions Register")
    setup_sheet(ws, "Assumptions Register", "Every input's evidence, and every point the firm must confirm", client,
                tab_color="808080", widths={"A": 2, "B": 6, "C": 10, "D": 22, "E": 10, "F": 90})
    header_band(ws, 5, ["#", "Module", "Area", "Confidence", "Item"])
    rows = [(lv, "Input check", m) for lv, m in problems]
    for k, v in inp["sources"].items():
        if v:
            rows.append(("HIGH" if not str(v).lower().startswith("sample") else "MEDIUM", "Evidence", f"{k}: {v}"))
    for p in inp["packages"]:
        rows.append(("HIGH" if p.get("source") and not str(p["source"]).lower().startswith("sample") else "MEDIUM",
                     "Capital cost", f"{p['name']}: {p.get('source') or 'no evidence'}"))
    rows += [("MEDIUM", "Method", "Tax rates are those of the first operating year, held flat; a later Finance Act change "
                                  "needs a rebuild."),
             ("MEDIUM", "Method", "Salvage value is entered after tax; losses are not expired after the carry-forward limit "
                                  "(the Checks tab flags it)."),
             ("MEDIUM", "Method", "Interest during construction and fees are capitalised and written off over the "
                                  "financing-cost life for book and tax; confirm the tax treatment with the client's tax adviser."),
             ("MEDIUM", "Method", "Turnover tax on the standalone basis uses one category for all years (the 0.2% rate for "
                                  "a new manufacturer's first 3 years is not phased in automatically).")]
    for i, (lv, area, item) in enumerate(rows, start=1):
        for j, v in enumerate(("=ROW()-ROW($B$5)", "Plan", area, lv, item)):
            ws.cell(5 + i, 2 + j, v).font = font(size=9)
        ws.cell(5 + i, 6).alignment = Alignment(wrap_text=True)


def build_cover(ws, inp, c, st, eng, as_of, client, ccy):
    setup_sheet(ws, f"Capital project appraisal: {inp.get('project') or ''}", st, client, tab_color=NAVY,
                widths={"A": 2, "B": 58, "C": 22, "D": 4, "E": 70})
    ws["B4"] = (f"Currency: {ccy}, excluding VAT. Fiscal years 1 July - 30 June (FY{inp['first_fy']} to "
                f"FY{inp['first_fy'] + inp['nc'] + inp['N'] - 1}). Basis: incremental project cash flows, nominal, "
                f"year-end convention; tax per the Income Tax Act 2023 and the firm's tax table; accounting framework "
                f"IFRS as adopted in Bangladesh.")
    ws["B4"].font = font(size=9)
    ws["B4"].alignment = Alignment(wrap_text=True)
    ws.merge_cells("B4:E4")
    ws.row_dimensions[4].height = 30
    header_band(ws, 6, ["Key results (selected scenario)", "Value"])
    items = [("Scenario", "scen", "text"), ("Total project cost", "project_cost", "money"), ("Term loan", "loan", "money"),
             ("Sponsors' equity", "equity", "money"), ("Project NPV", "npv", "money"), ("Project IRR", "irr", "pct2"),
             ("Equity IRR", "eq_irr", "pct2"), ("Payback from start of operations (years)", "payback_ops", "num2"),
             ("Minimum DSCR", "dscr_min", "ratio"), ("LLCR", "llcr", "ratio"), ("Break-even utilisation", "bep", "pct"),
             ("Decision", "hurdle_ok", "text"), ("Model checks", "checks_overall", "text")]
    for i, (lab, key, fmt) in enumerate(items):
        r = 7 + i
        ws.cell(r, 2, lab).font = font()
        c.pending.append((ws, r, 3, (lambda key=key: c.S(key)), fmt, "link"))
        ws.cell(r, 3).fill = FILL_KPI
    r = 7 + len(items) + 1
    fp = firm_profile()
    disc = " ".join(fp["disclaimers"][k] for k in ("fofi_projection", "management_information", "tax_estimates"))
    note_block(ws, r, ["## How to read this model",
                       "Input tabs (yellow tabs): Project, Capex Inputs, Products, Annual Inputs, Tax Rates, Scenarios. "
                       "Blue on yellow = input; black = formula; green = formula linked to another tab.",
                       "Calculation: Timeline, Capex, Operations, Financing, Tax Calc, Cash Flow. Outputs: Returns, "
                       "Sensitivity, Checks. Evidence and open points: Assumptions Register.",
                       "Choose Base / Downside / Upside on the Scenarios tab; every tab follows.",
                       "## Limitations",
                       "The projections are only as good as the assumptions: every input needs evidence (quotation, offer "
                       "letter, contract, history or cited benchmark). The Sensitivity tab shows how far each can move "
                       "before the project fails its hurdle or the loan is no longer covered.",
                       disc], width_cols=4)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--client")
    ap.add_argument("--engagement")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    saved, root, meta = build(a.input, a.client, a.engagement, a.as_of)
    m = meta["metrics"]["Base"]
    print(f"[Plan] Capex appraisal: {saved}")
    print(f"[Plan] Base: project cost {m['project_cost']:,.0f}, NPV {m['npv']:,.0f}, IRR {m['irr']:.2%}, "
          f"equity IRR {m['eq_irr']:.2%}, min DSCR {m['dscr_min']:.2f}x, LLCR {m['llcr']:.2f}x, BEP {m['bep']:.1%}")
    for lv, msg in meta["input_issues"]:
        print(f"[Plan] {lv}: {msg}")
    print(f"[Plan] Next: python scripts/capex/verify_appraisal.py \"{root}\"")


if __name__ == "__main__":
    main()
