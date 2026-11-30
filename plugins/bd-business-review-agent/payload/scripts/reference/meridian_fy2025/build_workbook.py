"""
History workbook (Phase 3 build, re-run 18 Nov 2026), formula-driven, built from model.json.
Adapted from the 29 Oct 2026 run of this cycle (backup in _prior_run_20261029/). Changes this run: one-time items
inside reported operating income with an Adjusted EBITDA line; restatement memo rows; exchange-controlled cash
excluded from runway liquidity; Config/File Log/Judgment Log texts for this run.

The Data tab holds every native-currency amount with an FX-rate lookup formula against the FX table, so
translation is live: change a rate and every statement recalculates. Statements pull from Data with SUMIFS;
subtotals, ratios, variances and the articulation / tie-out checks are formulas. Firm rule: every number is an
input or a formula. Raw records sit on data tabs (Data, Bookings, Roster, GL Detail; blue = as received) and every
aggregate -- cash-flow movements, FX effect on cash, constant currency, bookings, headcount, people cost, one-time
items -- is a SUMIFS / COUNTIFS formula over them. scripts/qa/xlsx_audit.py must PASS on the result.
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

import json
import os
import sys

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # scripts/
import brlib  # noqa: E402

m = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))
META, P, MON, Q = m["meta"], m["periods"], m["mon"], m["quarters"]
ENTS = list(m["entities"])
CCY = {e: v["ccy"] for e, v in m["entities"].items()}
YY = META["fy"][2:]

FONT = "Arial"
NUM = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
RATE = '0.000000'
F_IN = Font(name=FONT, size=10, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_CALC = Font(name=FONT, size=10, color="000000")
F_BOLD = Font(name=FONT, size=10, bold=True)
F_KEY = Font(name=FONT, size=8, color="A6A6A6")
F_HDR = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FILL_HDR = PatternFill("solid", fgColor="1F3864")
FILL_SUB = PatternFill("solid", fgColor="D9E1F2")
FILL_CHK = PatternFill("solid", fgColor="E2EFDA")
TOP = Border(top=Side(style="thin"))

wb = Workbook()
wb.remove(wb.active)


def sheet(name, title, widths=None):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"] = title
    ws["A1"].font = Font(name=FONT, size=14, bold=True, color="1F3864")
    ws["A2"] = (f"{META['company']} | {META['period_text']} | Currency: {META['currency']} | "
                f"Basis: {META['basis']}")
    ws["A2"].font = Font(name=FONT, size=8, italic=True)
    for i, w in enumerate(widths or [], start=1):
        ws.column_dimensions[L(i)].width = w
    return ws


def put(ws, r, c, v, font=F_CALC, fmt=None, bold=False, fill=None, wrap=False, border=None):
    cell = ws.cell(row=r, column=c, value=v)
    cell.font = Font(name=FONT, size=10, bold=bold, color=font.color) if bold else font
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if border:
        cell.border = border
    cell.alignment = Alignment(wrap_text=wrap, vertical="top")
    return cell


def header(ws, r, labels, start=1):
    for i, h in enumerate(labels, start=start):
        put(ws, r, i, h, F_HDR, fill=FILL_HDR, wrap=True)


def q(sheet_name):
    return f"'{sheet_name}'"


# ======================================================================== FX & Consolidation (rates first)
FXN = "FX & Consolidation"
fxs = sheet(FXN, "FX & Consolidation", [12, 10, 10, 10, 14, 18, 24, 3, 10, 10, 14, 60])
put(fxs, 4, 1, "Translation method: current-rate. Balance sheet at period-end spot; income statement and cash "
               "flows at period average; equity (APIC, opening retained earnings) at the historical-rate proxy "
               "(Jan-2025 spot, no opening balance sheet supplied). CTA = net assets at spot less equity at "
               "historical/average rates.", wrap=True)
fxs.merge_cells("A4:L4")
fxs.row_dimensions[4].height = 42
header(fxs, 7, ["Period", "From", "To", "Type key", "Rate", "Rate type", "Source"])
fx_rows = sorted(m["fx"].items())
for i, (k, v) in enumerate(fx_rows, start=8):
    p, c, kind = k.split("|")
    for j, val in enumerate([p, c, META["currency"], kind], start=1):
        put(fxs, i, j, val)
    put(fxs, i, 5, v, F_IN, RATE)
    put(fxs, i, 6, "Period-End Spot" if kind == "spot" else "Period-Average")
    put(fxs, i, 7, "06_FX_Rates (Company Treasury Rate)")
FX_LAST = 8 + len(fx_rows) - 1
FXR = {c: f"{q(FXN)}!${c}$8:${c}${FX_LAST}" for c in "ABDE"}
header(fxs, 7, ["Entity", "Currency", "Historical rate"], start=9)
HIST_ROW = {}
for i, e in enumerate(ENTS, start=8):
    put(fxs, i, 9, e)
    put(fxs, i, 10, CCY[e])
    put(fxs, i, 11, "=1" if CCY[e] == META["currency"] else
        f'=SUMIFS($E$8:$E${FX_LAST},$A$8:$A${FX_LAST},"{P[0]}",$B$8:$B${FX_LAST},J{i},$D$8:$D${FX_LAST},"spot")',
        F_CALC, RATE)
    HIST_ROW[e] = i
put(fxs, 12, 9, "Historical rate = Jan-2025 spot (proxy; see Judgment Log).", wrap=False)
HISTR = (f"{q(FXN)}!$I$8:$I${7 + len(ENTS)}", f"{q(FXN)}!$K$8:$K${7 + len(ENTS)}")
from openpyxl.workbook.defined_name import DefinedName  # noqa: E402
ob0 = 9 + len(ENTS) + 4
header(fxs, ob0, ["Opening bank, 1 Jan (native)", "Native", "Historical rate", "USD"], start=9)
for k_, e in enumerate(ENTS, start=ob0 + 1):
    put(fxs, k_, 9, e)
    put(fxs, k_, 10, round(m["raw"]["opening_bank"].get(e, 0.0), 2), F_IN, NUM)
    put(fxs, k_, 11, f"=K{HIST_ROW[e]}", F_CALC, RATE)
    put(fxs, k_, 12, f"=J{k_}*K{k_}", F_CALC, NUM)
obt = ob0 + 1 + len(ENTS)
put(fxs, obt, 9, "Opening cash (USD)", bold=True)
put(fxs, obt, 12, f"=SUM(L{ob0 + 1}:L{obt - 1})", F_CALC, NUM, bold=True)
wb.defined_names["OPENCASH"] = DefinedName("OPENCASH", attr_text=f"{q(FXN)}!$L${obt}")
cst0 = obt + 2
header(fxs, cst0, ["Model constants (inputs)", "Value"], start=9)
for k_, (nm_, lab_, v_) in enumerate((("DaysPerMonth", "Days per month (DSO)", 30),
                                      ("MonthsPerYear", "Months in a year", 12),
                                      ("QuartersPerYear", "Quarters in a year", 4),
                                      ("LookbackMonths", "Recurrence look-back for one-time items (months)", 6)),
                                     start=cst0 + 1):
    put(fxs, k_, 9, lab_)
    put(fxs, k_, 10, v_, F_IN, "0")
    wb.defined_names[nm_] = DefinedName(nm_, attr_text=f"{q(FXN)}!$J${k_}")

# ======================================================================== Data (translation engine)
data = sheet("Data", "Data - native amounts and live FX translation",
             [8, 8, 10, 14, 16, 8, 8, 12, 16, 16, 6])
put(data, 3, 1, "Every amount is in the entity's functional currency (column E, blue = from the trial balance / "
                "budget / bank positions). Column H looks the rate up in the FX tab; column I = E x H.")
header(data, 5, ["Stmt", "Entity", "Period", "Line", "Native", "Ccy", "Rate type", "Rate", "USD",
                 "NI contribution (native)", "Side", "NI contribution (USD)", "Base-period average rate"])
data.column_dimensions["L"].width = 16
INCOME = set(m["income_lines"]) | {"ic"}
rows = []
for key, lines in m["pl_native"].items():
    e, p = key.split("|")
    for ln in m["pl_lines"] + ["ic"]:
        rows.append(("PL", e, p, ln, lines.get(ln, 0.0), "avg", 1 if ln in INCOME else -1, ""))
ASSETS = set(m["bs_lines"][:8])
for key, lines in m["bs_native"].items():
    e, p = key.split("|")
    for ln in m["bs_lines"]:
        rows.append(("BS", e, p, ln, lines.get(ln, 0.0), "spot", None, "A" if ln in ASSETS else "L"))
    for ln in ("apic", "re"):
        rows.append(("EQ", e, p, ln, lines.get(ln, 0.0), "hist", None, "E"))
for key, v in m["restricted_native"].items():
    e, p = key.split("|")
    rows.append(("CASH", e, p, "restricted", v, "spot", None, ""))
for key, v in m["bank_native"].items():
    e, p = key.split("|")
    rows.append(("CASH", e, p, "bank_total", v, "spot", None, ""))
for key, v in m["ic_gross_native"].items():
    e, p = key.split("|")
    rows.append(("ICG", e, p, "ic_revenue", v, "avg", None, ""))
for key, v in m["budget_native"].items():
    e, p, cat = key.split("|")
    rows.append(("BUDA", e, p, cat, v["actual"], "avg", None, ""))
    rows.append(("BUDB", e, p, cat, v["budget"], "avg", None, ""))
for i, (st, e, p, ln, v, rt, sign, side) in enumerate(rows, start=6):
    for j, val in enumerate([st, e, p, ln], start=1):
        put(data, i, j, val)
    put(data, i, 5, round(v, 2), F_IN, NUM)
    put(data, i, 6, CCY[e])
    put(data, i, 7, rt)
    put(data, i, 8, f'=IF(F{i}="{META["currency"]}",1,IF(G{i}="hist",INDEX({HISTR[1]},MATCH(B{i},{HISTR[0]},0)),'
                    f'SUMIFS({FXR["E"]},{FXR["A"]},C{i},{FXR["B"]},F{i},{FXR["D"]},G{i})))', F_CALC, RATE)
    put(data, i, 9, f"=E{i}*H{i}", F_CALC, NUM)
    put(data, i, 10, f"=E{i}*{sign}" if sign else None, F_CALC, NUM)
    put(data, i, 11, side)
    put(data, i, 12, f"=J{i}*H{i}" if sign else None, F_CALC, NUM)
    put(data, i, 13, f'=IF(F{i}="{META["currency"]}",1,SUMIFS({FXR["E"]},{FXR["A"]},"{P[0]}",{FXR["B"]},F{i},'
                     f'{FXR["D"]},"avg"))', F_CALC, RATE)
DL = 6 + len(rows) - 1
D = {c: f"Data!${c}$6:${c}${DL}" for c in "ABCDEIJKLM"}


def rate(e, pref, kind="avg"):
    """Rate formula for entity e's currency in the period whose code is in cell pref."""
    if CCY[e] == META["currency"]:
        return "1"
    return f'SUMIFS({FXR["E"]},{FXR["A"]},{pref},{FXR["B"]},"{CCY[e]}",{FXR["D"]},"{kind}")'


def nat(stmt, e, pref, line):
    return f'SUMIFS({D["E"]},{D["A"]},"{stmt}",{D["B"]},"{e}",{D["C"]},{pref},{D["D"]},"{line}")'


# ---- raw-record data tabs (blue = as received; every aggregate in the workbook is a formula over them)
RAW = m["raw"]
bkt = sheet("Bookings", "Bookings (04_Revenue_Bookings, as received; USD = native x monthly average rate)",
            [8, 12, 9, 26, 14, 14, 16, 12, 14, 6, 10, 14])
header(bkt, 5, ["Entity", "Date", "Period", "Customer", "Deal", "Type", "Product", "Region", "Amount (native)", "Ccy",
                "Avg rate", "Amount (USD)"])
for i, b in enumerate(RAW["bookings"], start=6):
    for j, k in enumerate(("entity", "date", "period", "customer", "deal", "type", "product", "region"), start=1):
        put(bkt, i, j, b[k])
    put(bkt, i, 9, round(b["amount_native"], 2), F_IN, NUM)
    put(bkt, i, 10, CCY[b["entity"]])
    put(bkt, i, 11, f'=IF(J{i}="{META["currency"]}",1,SUMIFS({FXR["E"]},{FXR["A"]},C{i},{FXR["B"]},J{i},{FXR["D"]},"avg"))',
        F_CALC, RATE)
    put(bkt, i, 12, f"=I{i}*K{i}", F_CALC, NUM)
BKL = 5 + max(1, len(RAW["bookings"]))
BK = {c: f"Bookings!${c}$6:${c}${BKL}" for c in "ACDFGHIL"}
BK_ROW = {(b["customer"], b["date"], b["type"], round(b["amount_native"], 2)): i for i, b in enumerate(RAW["bookings"], start=6)}
bkt.freeze_panes = "A6"
rst = sheet("Roster", "Headcount roster (03_Headcount, as received; dates normalised per entity, DD/MM proven)",
            [8, 12, 22, 12, 12, 8, 14, 10, 6])
header(rst, 5, ["Entity", "Employee", "Department", "Hire date", "Termination date", "FTE", "Monthly cost (native)",
                "Termination type", "Ccy"])
from datetime import date as _date  # noqa: E402
for i, x in enumerate(RAW["roster"], start=6):
    put(rst, i, 1, x["entity"])
    put(rst, i, 2, x["employee"])
    put(rst, i, 3, x["dept"])
    for j, k in ((4, "hire"), (5, "term")):
        if x[k]:
            put(rst, i, j, _date.fromisoformat(x[k]), F_IN, "dd mmm yyyy")
    put(rst, i, 6, x["fte"], F_IN, "0.00")
    put(rst, i, 7, round(x["cost_native"], 2), F_IN, NUM)
    put(rst, i, 8, x["term_type"] or None)
    put(rst, i, 9, CCY[x["entity"]])
RSL = 5 + max(1, len(RAW["roster"]))
RS = {c: f"Roster!${c}$6:${c}${RSL}" for c in "ACDEFGH"}
rst.freeze_panes = "A6"
gld = sheet("GL Detail", "GL detail for people-cost, one-time and restructuring-related accounts (01_GL, as received)",
            [8, 9, 10, 40, 14, 8, 8, 8, 8])
header(gld, 5, ["Entity", "Period", "Account", "Name", "Native (debit +)", "People", "One-time", "Legal note",
                "Noted period"])
for i, x in enumerate(RAW["gl_detail"], start=6):
    for j, k in enumerate(("entity", "period", "account", "name"), start=1):
        put(gld, i, j, x[k])
    put(gld, i, 5, round(x["native"], 2), F_IN, NUM)
    for j, k in enumerate(("people", "one_time", "legal", "noted"), start=6):
        put(gld, i, j, bool(x[k]))
GLL = 5 + max(1, len(RAW["gl_detail"]))
GL = {c: f"'GL Detail'!${c}${6}:${c}${GLL}" for c in "ABCDEFGHI"}
gld.freeze_panes = "A6"
data.freeze_panes = "A6"


def sumifs(stmt, line, period_ref, col="I", entity=None):
    s = f'SUMIFS({D[col]},{D["A"]},"{stmt}",{D["D"]},"{line}",{D["C"]},{period_ref}'
    return s + (f',{D["B"]},"{entity}")' if entity else ")")


# ======================================================================== statement scaffolding
MCOL = {p: 3 + i for i, p in enumerate(P)}  # months in C..N


def month_header(ws, r, extra=()):
    header(ws, r, ["", "key"] + [f"{MON[p]}-{YY}" for p in P] + list(extra))
    for p, c in MCOL.items():
        put(ws, r + 1, c, p, F_KEY)
    put(ws, r + 1, 1, "period code (used by formulas)", F_KEY)


IS = "Income Statement"
ist = sheet(IS, "Income Statement - consolidated", [44, 10] + [12] * 12 + [13] * 5)
month_header(ist, 4, ["Q1", "Q2", "Q3", "Q4", f"FY{META['fy']}"])
QCOL = {qn: 15 + i for i, qn in enumerate(Q)}
FYC = 19
R = {}  # (sheet, key) -> row


def line_row(ws, sh, r, label, key=None, formula=None, fmt=NUM, bold=False, fill=None, agg="sum", border=None,
             months=P, link=False):
    put(ws, r, 1, label, bold=bold, fill=fill)
    if key:
        put(ws, r, 2, key, F_KEY)
    for p in months:
        c = MCOL[p]
        cl = L(c)
        f = formula(p, cl) if formula else "=" + sumifs("PL", key, f"{cl}$5")
        put(ws, r, c, f, F_LINK if link else F_CALC, fmt, bold, fill, border=border)
    if agg and ws is ist:
        for qn, c in QCOL.items():
            a, b = L(MCOL[Q[qn][0]]), L(MCOL[Q[qn][-1]])
            put(ws, r, c, f"=SUM({a}{r}:{b}{r})" if agg == "sum" else agg(r, a, b, L(c)), F_CALC, fmt, bold,
                fill, border=border)
        put(ws, r, FYC, f"=SUM(C{r}:N{r})" if agg == "sum" else agg(r, "C", "N", L(FYC)), F_CALC, fmt, bold,
            fill, border=border)
    R[(sh, key or label)] = r
    return r + 1


def ratio_agg(num_key, den_key):
    return lambda r, a, b, c: f"=IFERROR({c}{R[(IS, num_key)]}/{c}{R[(IS, den_key)]},0)"


r = 7
put(ist, r, 1, "Revenue", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("rev_sub", "Subscription revenue"), ("rev_svc", "Professional services revenue"),
               ("rev_hw", "Legacy hardware revenue (line exited Sep)"), ("rev_other", "Other revenue")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Total revenue", "revenue", lambda p, c: f"=SUM({c}{R[(IS, 'rev_sub')]}:{c}{R[(IS, 'rev_other')]})",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "  Cost of revenue", "cogs")
r = line_row(ist, IS, r, "  Legacy hardware COGS", "cogs_hw")
r = line_row(ist, IS, r, "Total cost of revenue", "cogs_total", lambda p, c: f"={c}{r - 2}+{c}{r - 1}", bold=True,
             border=TOP)
r = line_row(ist, IS, r, "Gross profit", "gross_profit", lambda p, c: f"={c}{R[(IS, 'revenue')]}-{c}{R[(IS, 'cogs_total')]}",
             bold=True)
r = line_row(ist, IS, r, "  Gross margin %", "gm_pct",
             lambda p, c: f"=IFERROR({c}{R[(IS, 'gross_profit')]}/{c}{R[(IS, 'revenue')]},0)", PCT,
             agg=ratio_agg("gross_profit", "revenue"))
r += 1
put(ist, r, 1, "Operating expenses", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("sm", "Sales & marketing"), ("rd", "Research & development"), ("ga", "General & administrative"),
               ("da", "Depreciation & amortization")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Total operating expenses", "opex", lambda p, c: f"=SUM({c}{R[(IS, 'sm')]}:{c}{R[(IS, 'da')]})",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "Operating income before one-time items", "ebit_pre",
             lambda p, c: f"={c}{R[(IS, 'gross_profit')]}-{c}{R[(IS, 'opex')]}", bold=True)
for k, lbl in (("ot_restr", "Restructuring charge (one-time; US01 hardware exit)"),
               ("ot_wd", "Inventory write-down to NRV (one-time; US01 hardware exit)"),
               ("ot_other", "Other one-time items")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Operating income (reported, incl. one-time items)", "ebit",
             lambda p, c: f"={c}{R[(IS, 'ebit_pre')]}-SUM({c}{R[(IS, 'ot_restr')]}:{c}{R[(IS, 'ot_other')]})",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "EBITDA (reported)", "ebitda", lambda p, c: f"={c}{R[(IS, 'ebit')]}+{c}{R[(IS, 'da')]}", bold=True)
r = line_row(ist, IS, r, "  EBITDA margin %", "ebitda_pct",
             lambda p, c: f"=IFERROR({c}{R[(IS, 'ebitda')]}/{c}{R[(IS, 'revenue')]},0)", PCT,
             agg=ratio_agg("ebitda", "revenue"))
r = line_row(ist, IS, r, "Adjusted EBITDA (one-time items added back; see Adjustments & Bridge)", "adj_ebitda",
             lambda p, c: f"={c}{R[(IS, 'ebitda')]}+SUM({c}{R[(IS, 'ot_restr')]}:{c}{R[(IS, 'ot_other')]})", bold=True)
r = line_row(ist, IS, r, "  Adjusted EBITDA margin %", "adj_ebitda_pct",
             lambda p, c: f"=IFERROR({c}{R[(IS, 'adj_ebitda')]}/{c}{R[(IS, 'revenue')]},0)", PCT,
             agg=ratio_agg("adj_ebitda", "revenue"))
r += 1
put(ist, r, 1, "Non-operating items", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("int_inc", "Interest income"), ("int_exp", "Interest expense"), ("fx", "FX gain / (loss)"),
               ("other_inc", "Other income"), ("other_exp", "Other expense"),
               ("ic", "Intercompany (net after elimination; must be ~0)")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Income before tax", "pretax",
             lambda p, c: (f"={c}{R[(IS, 'ebit')]}+{c}{R[(IS, 'int_inc')]}-{c}{R[(IS, 'int_exp')]}+{c}{R[(IS, 'fx')]}"
                           f"+{c}{R[(IS, 'other_inc')]}-{c}{R[(IS, 'other_exp')]}+{c}{R[(IS, 'ic')]}"),
             bold=True, border=TOP)
r = line_row(ist, IS, r, "  Income tax", "tax")
r = line_row(ist, IS, r, "Net income", "net_income", lambda p, c: f"={c}{R[(IS, 'pretax')]}-{c}{R[(IS, 'tax')]}",
             bold=True, border=TOP, fill=FILL_SUB)
r += 1
put(ist, r, 1, "Memo", bold=True, fill=FILL_SUB); r += 1
rs0 = m["restatement"]
put(ist, r, 1, f"{rs0['entity']} external revenue - as restated (included above)")
put(ist, r, MCOL[rs0["period"]], round(rs0["as_restated"], 2), F_IN, NUM)
R[(IS, "restated")] = r; r += 1
put(ist, r, 1, f"{rs0['entity']} external revenue - as previously reported (restatement, see Adjustments & Bridge)")
put(ist, r, MCOL[rs0["period"]], round(rs0["as_restated"] + rs0["amount"], 2), F_IN, NUM)
R[(IS, "prev_reported")] = r; r += 1
put(ist, r, 1, "  Restatement difference (previously reported - restated)")
put(ist, r, MCOL[rs0["period"]], f"={L(MCOL[rs0['period']])}{r - 1}-{L(MCOL[rs0['period']])}{r - 2}", F_CALC, NUM)
r += 1
put(ist, r, 1, "Intercompany revenue eliminated (gross)")
for p in P:
    put(ist, r, MCOL[p], "=" + sumifs("ICG", "ic_revenue", f"{L(MCOL[p])}$5"), F_CALC, NUM)
for qn, c in QCOL.items():
    put(ist, r, c, f"=SUM({L(MCOL[Q[qn][0]])}{r}:{L(MCOL[Q[qn][-1]])}{r})", F_CALC, NUM)
put(ist, r, FYC, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(IS, "ic_elim")] = r
r += 2
put(ist, r, 1, f"FY{META['fy']} by entity (translated at monthly average rates, before eliminations)", bold=True,
    fill=FILL_SUB)
r += 1
header(ist, r, ["Line"] + [""] + ENTS + ["Eliminations", "Consolidated"])
r += 1
for k, lbl in (("revenue", "Revenue (external + intercompany)"), ("net_income", "Net income")):
    put(ist, r, 1, lbl)
    for j, e in enumerate(ENTS, start=3):
        if k == "revenue":
            f = "+".join(f'SUMPRODUCT(({D["A"]}="PL")*({D["B"]}="{e}")*({D["D"]}="{ln}")*{D["I"]})'
                         for ln in ("rev_sub", "rev_svc", "rev_hw", "rev_other"))
            f += f'+SUMIFS({D["I"]},{D["A"]},"ICG",{D["B"]},"{e}")'
        else:
            f = f'SUMIFS({D["L"]},{D["A"]},"PL",{D["B"]},"{e}")'
        put(ist, r, j, "=" + f, F_CALC, NUM)
    put(ist, r, 3 + len(ENTS), f"={L(4 + len(ENTS))}{r}-SUM(C{r}:{L(2 + len(ENTS))}{r})", F_CALC, NUM)
    put(ist, r, 4 + len(ENTS), f"={L(FYC)}{R[(IS, k)]}", F_LINK, NUM)
    r += 1
put(ist, r, 1, "Entity net income uses NI contribution x rate; eliminations column is the intercompany revenue/"
               "expense removed on consolidation (net income eliminations net to ~0).", F_KEY)
ist.freeze_panes = "C6"

# ======================================================================== Balance Sheet
BSN = "Balance Sheet"
bs = sheet(BSN, "Balance Sheet - consolidated (period-end)", [52, 10] + [12] * 12)
month_header(bs, 4)
r = 7


def bs_row(r, label, key=None, formula=None, bold=False, fill=None, border=None, fmt=NUM, stmt="BS"):
    return line_row(bs, BSN, r, label, key, formula or (lambda p, c: "=" + sumifs(stmt, key, f"{c}$5")), fmt, bold,
                    fill, agg=None, border=border)


put(bs, r, 1, "Assets", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("cash", "Cash & equivalents (incl. restricted)"), ("ar", "Accounts receivable, net"),
               ("inventory", "Inventory"), ("prepaid", "Prepaid expenses"), ("ppe", "Property, plant & equipment, net"),
               ("rou", "Right-of-use assets"), ("other_assets", "Other assets (incl. capitalized software)"),
               ("ic_rec", "Intercompany receivable (IN01 from US01)")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "  Intercompany elimination", "ic_elim_a", lambda p, c: f"=-{c}{R[(BSN, 'ic_rec')]}")
r = bs_row(r, "Total assets", "total_assets", lambda p, c: f"=SUM({c}{R[(BSN, 'cash')]}:{c}{R[(BSN, 'ic_elim_a')]})",
           bold=True, border=TOP)
r = bs_row(r, "  memo: restricted cash (lease security deposit)", "restricted", stmt="CASH")
r = bs_row(r, "  memo: unrestricted cash", "unrestricted",
           lambda p, c: f"={c}{R[(BSN, 'cash')]}-{c}{R[(BSN, 'restricted')]}")
r += 1
put(bs, r, 1, "Liabilities", bold=True, fill=FILL_SUB); r += 1
r = bs_row(r, "  Accounts payable", "ap")
r = bs_row(r, "  Intercompany elimination (against US01 Accounts Payable)", "ic_elim_l",
           lambda p, c: f"=-{c}{R[(BSN, 'ic_rec')]}")
for k, lbl in (("accrued", "Accrued liabilities"), ("defrev", "Deferred revenue"), ("lease", "Lease liabilities"),
               ("debt", "Short-term debt (revolver)"), ("other_liab", "Other liabilities")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "Total liabilities", "total_liabilities", lambda p, c: f"=SUM({c}{R[(BSN, 'ap')]}:{c}{R[(BSN, 'other_liab')]})",
           bold=True, border=TOP)
r += 1
put(bs, r, 1, "Equity", bold=True, fill=FILL_SUB); r += 1
r = bs_row(r, "  Common stock & APIC (historical rate)", "apic", stmt="EQ")
ni_row = R[(IS, "net_income")]
r = bs_row(r, "  Retained earnings (opening at historical rate + cumulative net income)", "re",
           lambda p, c: (f'=SUMIFS({D["I"]},{D["A"]},"EQ",{D["D"]},"re",{D["C"]},"{P[0]}")'
                         f"+SUM({q(IS)}!$C${ni_row}:{c}${ni_row})"))
r = bs_row(r, "  Cumulative translation adjustment (CTA)", "cta",
           lambda p, c: (f"={c}{R[(BSN, 'total_assets')]}-{c}{R[(BSN, 'total_liabilities')]}"
                         f"-{c}{R[(BSN, 'apic')]}-{c}{R[(BSN, 're')]}"))
r = bs_row(r, "Total equity", "total_equity", lambda p, c: f"=SUM({c}{R[(BSN, 'apic')]}:{c}{R[(BSN, 'cta')]})",
           bold=True, border=TOP)
r = bs_row(r, "Total liabilities & equity", "tle",
           lambda p, c: f"={c}{R[(BSN, 'total_liabilities')]}+{c}{R[(BSN, 'total_equity')]}", bold=True)
r += 1
r = bs_row(r, "Articulation check (Assets - Liabilities - Equity)", "articulation",
           lambda p, c: f"=ROUND({c}{R[(BSN, 'total_assets')]}-{c}{R[(BSN, 'tle')]},2)", bold=True, fill=FILL_CHK)
put(bs, r, 1, "Entity tie-outs in native currency (genuine tests; must read 0):", bold=True); r += 1
for e in ENTS:
    def tie(p, c, e=e):
        crit = f'{D["B"]},"{e}",{D["C"]},{c}$5'
        return (f'=ROUND(SUMIFS({D["E"]},{D["A"]},"BS",{D["K"]},"A",{crit})-SUMIFS({D["E"]},{D["A"]},"BS",'
                f'{D["K"]},"L",{crit})-SUMIFS({D["E"]},{D["A"]},"EQ",{crit})-SUMIFS({D["J"]},{D["A"]},"PL",{crit}),2)')
    r = bs_row(r, f"  {e}: assets - liabilities - equity - current-period net income ({CCY[e]})", f"tie_{e}", tie,
               fill=FILL_CHK)
for e in ENTS:
    def bank(p, c, e=e):
        crit = f'{D["B"]},"{e}",{D["C"]},{c}$5'
        return (f'=ROUND(SUMIFS({D["E"]},{D["A"]},"BS",{D["D"]},"cash",{crit})-SUMIFS({D["E"]},{D["A"]},"CASH",'
                f'{D["D"]},"bank_total",{crit}),2)')
    r = bs_row(r, f"  {e}: GL cash - bank positions ({CCY[e]})", f"bank_{e}", bank, fill=FILL_CHK)
bs.freeze_panes = "C6"

# ======================================================================== Cash Flow
CFN = "Cash Flow"
cfs = sheet(CFN, "Cash Flow - consolidated, indirect method", [56, 10] + [12] * 12 + [14])
month_header(cfs, 4, [f"FY{META['fy']}"])
put(cfs, 3, 1, "Movements computed per entity in native currency from balance-sheet changes and translated at "
               "monthly average rates (blue = analysis inputs from the model). January cannot be analysed by line: "
               "no opening balance sheet was supplied. Cash includes restricted cash (ASC 230 / IAS 7).", F_KEY)
cf = m["cf"]
r = 7
CF_ITEMS = [("Operating activities", None), ("net_income", "Net income"), ("da", "Depreciation & amortization"),
            ("d_ar", "(Increase)/decrease in receivables"), ("d_inventory", "(Increase)/decrease in inventory"),
            ("d_prepaid", "(Increase)/decrease in prepaid expenses"),
            ("d_ap_ic", "Increase/(decrease) in payables (net of intercompany)"),
            ("d_accrued", "Increase/(decrease) in accrued liabilities"),
            ("d_defrev", "Increase/(decrease) in deferred revenue"), ("d_lease", "Lease liabilities net of ROU assets"),
            ("d_other_liab", "Increase/(decrease) in other liabilities")]


CF_TERMS = {  # movement in native balances (current - prior), signed; "pl:" = this period's P&L line
    "d_ar": [(-1, "BS", "ar")], "d_inventory": [(-1, "BS", "inventory")], "d_prepaid": [(-1, "BS", "prepaid")],
    "d_ap_ic": [(1, "BS", "ap"), (-1, "BS", "ic_rec")], "d_accrued": [(1, "BS", "accrued")],
    "d_defrev": [(1, "BS", "defrev")], "d_lease": [(1, "BS", "lease"), (-1, "BS", "rou")],
    "d_other_liab": [(1, "BS", "other_liab")], "capex": [(-1, "BS", "ppe"), (-1, "pl", "da")],
    "d_other_assets": [(-1, "BS", "other_assets")], "d_debt": [(1, "BS", "debt")], "d_equity": [(1, "EQ", "apic")]}


def cf_formula(key, c, pc):
    """Sum over entities of the native movement x the period's average rate (as build_model.py)."""
    parts = []
    for e in ENTS:
        t = []
        for sg, st, ln in CF_TERMS[key]:
            if st == "pl":
                x = nat("PL", e, f"{c}$5", ln)
            else:
                x = f"({nat(st, e, f'{c}$5', ln)}-{nat(st, e, f'{pc}$5', ln)})"
            t.append(("+" if sg > 0 else "-") + x)
        parts.append(f"({''.join(t)})*{rate(e, f'{c}$5')}")
    return "=" + "+".join(parts)


def cf_line(r, key, label, bold=False):
    put(cfs, r, 1, label, bold=bold)
    put(cfs, r, 2, key, F_KEY)
    for i, p in enumerate(P):
        c = MCOL[p]
        if i == 0:
            continue
        if key == "net_income":
            put(cfs, r, c, f"={q(IS)}!{L(c)}{R[(IS, 'net_income')]}", F_LINK, NUM)
        elif key == "da":
            put(cfs, r, c, f"={q(IS)}!{L(c)}{R[(IS, 'da')]}", F_LINK, NUM)
        else:
            put(cfs, r, c, cf_formula(key, L(c), L(c - 1)), F_CALC, NUM)
    put(cfs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
    R[(CFN, key)] = r
    return r + 1


def cf_calc(r, key, label, formula, bold=False, fill=None, fy="sum"):
    put(cfs, r, 1, label, bold=bold, fill=fill)
    for p in P:
        c = MCOL[p]
        put(cfs, r, c, formula(p, L(c)), F_CALC, NUM, bold, fill)
    put(cfs, r, 15, f"=SUM(C{r}:N{r})" if fy == "sum" else fy(r), F_CALC, NUM, bold, fill)
    R[(CFN, key)] = r
    return r + 1


put(cfs, r, 1, "Operating activities", bold=True, fill=FILL_SUB); r += 1
for key, lbl in CF_ITEMS[1:]:
    r = cf_line(r, key, "  " + lbl)
r = cf_calc(r, "operating", "Net cash from operating activities",
            lambda p, c: f"=SUM({c}{R[(CFN, 'net_income')]}:{c}{R[(CFN, 'd_other_liab')]})", bold=True)
put(cfs, r, 1, "Investing activities", bold=True, fill=FILL_SUB); r += 1
r = cf_line(r, "capex", "  Capital expenditure (change in PP&E + depreciation)")
r = cf_line(r, "d_other_assets", "  Capitalized software & other long-term assets")
r = cf_calc(r, "investing", "Net cash from investing activities",
            lambda p, c: f"={c}{R[(CFN, 'capex')]}+{c}{R[(CFN, 'd_other_assets')]}", bold=True)
put(cfs, r, 1, "Financing activities", bold=True, fill=FILL_SUB); r += 1
r = cf_line(r, "d_debt", "  Borrowings / (repayments) - revolver")
r = cf_line(r, "d_equity", "  Equity issued")
r = cf_calc(r, "financing", "Net cash from financing activities",
            lambda p, c: f"={c}{R[(CFN, 'd_debt')]}+{c}{R[(CFN, 'd_equity')]}", bold=True)
r += 1
put(cfs, r, 1, "Effect of exchange-rate changes on cash")
for p in P[1:]:
    c, pc = L(MCOL[p]), L(MCOL[p] - 1)
    put(cfs, r, MCOL[p], "=" + "+".join(
        f"({nat('BS', e, f'{c}$5', 'cash')}*{rate(e, f'{c}$5', 'spot')}-{nat('BS', e, f'{pc}$5', 'cash')}*"
        f"{rate(e, f'{pc}$5', 'spot')}-({nat('BS', e, f'{c}$5', 'cash')}-{nat('BS', e, f'{pc}$5', 'cash')})*"
        f"{rate(e, f'{c}$5')})" for e in ENTS), F_CALC, NUM)
put(cfs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(CFN, "fx")] = r; r += 1
put(cfs, r, 1, "January movement (no opening balance sheet; not analysed by line)")
put(cfs, r, 3, f"={q(BSN)}!C{R[(BSN, 'cash')]}-OPENCASH", F_CALC, NUM)
put(cfs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(CFN, "jan")] = r; r += 1
r = cf_calc(r, "net_change", "Net change in cash",
            lambda p, c: (f"={c}{R[(CFN, 'operating')]}+{c}{R[(CFN, 'investing')]}+{c}{R[(CFN, 'financing')]}"
                          f"+{c}{R[(CFN, 'fx')]}+{c}{R[(CFN, 'jan')]}"), bold=True)
put(cfs, r, 1, "Beginning cash")
put(cfs, r, 3, "=OPENCASH", F_CALC, NUM)
cfs.cell(row=r, column=3).comment = Comment("Bank beginning balances 1 Jan 2025 (02_CashBank_Position) at Jan-2025 "
                                            "spot (historical-rate proxy).", "Claude")
for p in P[1:]:
    c = MCOL[p]
    put(cfs, r, c, f"={L(c - 1)}{r + 1}", F_CALC, NUM)  # prior month's computed ending: cumulative tie-out
put(cfs, r, 15, f"=C{r}", F_CALC, NUM)
R[(CFN, "begin")] = r; r += 1
r = cf_calc(r, "end_calc", "Ending cash (computed)",
            lambda p, c: f"={c}{R[(CFN, 'begin')]}+{c}{R[(CFN, 'net_change')]}", bold=True,
            fy=lambda rr: f"=O{R[(CFN, 'begin')]}+O{R[(CFN, 'net_change')]}")
r = cf_calc(r, "end_bs", "Ending cash per Balance Sheet",
            lambda p, c: f"={q(BSN)}!{c}{R[(BSN, 'cash')]}", fy=lambda rr: f"=N{rr}")
for p in P:
    cfs.cell(row=r - 1, column=MCOL[p]).font = F_LINK
r = cf_calc(r, "tie", "Tie-out variance (computed - Balance Sheet)",
            lambda p, c: f"=ROUND({c}{R[(CFN, 'end_calc')]}-{c}{R[(CFN, 'end_bs')]},2)", bold=True, fill=FILL_CHK,
            fy=lambda rr: f"=ROUND(O{R[(CFN, 'end_calc')]}-O{R[(CFN, 'end_bs')]},2)")
r += 1
r = cf_calc(r, "fcf", "Free cash flow (operating + investing)",
            lambda p, c: f"={c}{R[(CFN, 'operating')]}+{c}{R[(CFN, 'investing')]}", bold=True)
cfs.freeze_panes = "C6"

# fill IC rows on FX tab (below the rates table) now that statement rows exist
r = FX_LAST + 3
put(fxs, r, 1, "Intercompany eliminations (USD)", bold=True, fill=FILL_SUB); r += 1
header(fxs, r, ["Period", "IC revenue eliminated", "IC P&L residual (must be 0)", "IC balance eliminated"]); r += 1
for p in P:
    c = L(MCOL[p])
    put(fxs, r, 1, p)
    put(fxs, r, 2, f"={q(IS)}!{c}{R[(IS, 'ic_elim')]}", F_LINK, NUM)
    put(fxs, r, 3, f"={q(IS)}!{c}{R[(IS, 'ic')]}", F_LINK, NUM)
    put(fxs, r, 4, f"={q(BSN)}!{c}{R[(BSN, 'ic_rec')]}", F_LINK, NUM)
    r += 1
put(fxs, r, 1, "Pairs eliminated: IN01 Intercompany Services Revenue <-> US01 Intercompany R&D Recharge; US01 "
               "Intercompany Management Fee Income <-> UK01 Intercompany Management Fee. Balance: IN01 receivable "
               "from US01 eliminated against US01 Accounts Payable (no separate US01 payable account; default "
               "confirmed at checkpoint).", wrap=True)
fxs.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
fxs.row_dimensions[r].height = 54

# ======================================================================== Budget vs Actual (LFL)
BVA = "Budget vs Actual"
bva = sheet(BVA, "Budget vs Actual - like-for-like (US01 + UK01 budgeted accounts; Original Budget)",
            [34, 10] + [12] * 12 + [14, 14, 14, 10])
month_header(bva, 4, ["FY actual", "FY budget", "FY variance", "Var %"])
put(bva, 3, 1, "Actual and budget both translated at actual monthly average rates (FX-neutral). IN01 has no "
               "budget; intercompany and below-EBIT lines are unbudgeted (listed at the bottom).", F_KEY)
r = 7
CATS = [("revenue", "Revenue"), ("cogs", "Cost of revenue"), ("sm", "Sales & marketing"),
        ("rd", "Research & development"), ("ga", "General & administrative (incl. D&A)")]
for cat, lbl in CATS:
    put(bva, r, 1, lbl, bold=True, fill=FILL_SUB); r += 1
    for kind, stmt in (("Actual", "BUDA"), ("Budget", "BUDB")):
        put(bva, r, 1, f"  {kind}")
        for p in P:
            c = L(MCOL[p])
            put(bva, r, MCOL[p], "=" + sumifs(stmt, cat, f"{c}$5"), F_CALC, NUM)
        R[(BVA, f"{cat}_{kind}")] = r
        r += 1
    put(bva, r, 1, "  Variance %")
    a, b = R[(BVA, f"{cat}_Actual")], R[(BVA, f"{cat}_Budget")]
    for p in P:
        c = L(MCOL[p])
        put(bva, r, MCOL[p], f"=IFERROR({c}{a}/{c}{b}-1,0)", F_CALC, PCT)
    put(bva, a, 15, f"=SUM(C{a}:N{a})", F_CALC, NUM)
    put(bva, a, 16, f"=SUM(C{b}:N{b})", F_CALC, NUM)
    put(bva, a, 17, f"=O{a}-P{a}", F_CALC, NUM)
    put(bva, a, 18, f"=IFERROR(O{a}/P{a}-1,0)", F_CALC, PCT)
    R[(BVA, f"{cat}_var")] = r
    r += 2
put(bva, r, 1, "FY by entity", bold=True, fill=FILL_SUB); r += 1
header(bva, r, ["Entity / line", "", "Actual", "Budget", "Variance", "Var %"]); r += 1
for e in sorted({k.split('|')[0] for k in m["budget_native"]}):
    for cat, lbl in CATS:
        put(bva, r, 1, f"{e} {lbl}")
        for j, stmt in ((3, "BUDA"), (4, "BUDB")):
            put(bva, r, j, f'=SUMIFS({D["I"]},{D["A"]},"{stmt}",{D["D"]},"{cat}",{D["B"]},"{e}")', F_CALC, NUM)
        put(bva, r, 5, f"=C{r}-D{r}", F_CALC, NUM)
        put(bva, r, 6, f"=IFERROR(C{r}/D{r}-1,0)", F_CALC, PCT)
        r += 1
r += 1
put(bva, r, 1, "Unbudgeted scope (actuals outside the comparison):", bold=True); r += 1
for u in m["unbudgeted"]:
    put(bva, r, 1, u); r += 1
bva.freeze_panes = "C6"

# ======================================================================== Adjustments & Non-GAAP Bridge
ADJ = "Adjustments & Bridge"
adj = sheet(ADJ, "Adjustments & Non-GAAP Bridge - reported net income to Adjusted EBITDA", [58, 10] + [12] * 12 + [14])
month_header(adj, 4, [f"FY{META['fy']}"])
r = 7
BRIDGE = [("net_income", "Net income (reported)", 1), ("tax", "+ Income tax", 1), ("int_exp", "+ Interest expense", 1),
          ("int_inc", "- Interest income", -1), ("fx", "- FX gain / + FX loss", -1),
          ("other_inc", "- Other income", -1), ("other_exp", "+ Other expense", 1), ("ic", "- Intercompany residual", -1)]
first = r
for key, lbl, sign in BRIDGE:
    put(adj, r, 1, lbl, bold=key == "net_income")
    for p in P:
        c = L(MCOL[p])
        put(adj, r, MCOL[p], f"={'-' if sign < 0 else ''}{q(IS)}!{c}{R[(IS, key)]}", F_LINK, NUM)
    put(adj, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
    r += 1


def adj_calc(r, lbl, f, key, bold=True, fill=None):
    put(adj, r, 1, lbl, bold=bold, fill=fill)
    for p in P:
        put(adj, r, MCOL[p], f(L(MCOL[p])), F_CALC, NUM, bold, fill, border=TOP)
    put(adj, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM, bold, fill)
    R[(ADJ, key)] = r
    return r + 1


r = adj_calc(r, "Equals: Operating income (reported, incl. one-time items)", lambda c: f"=SUM({c}{first}:{c}{r - 1})", "ebit_b")
put(adj, r, 1, "  check vs Income Statement operating income (must be 0)", fill=FILL_CHK)
for p in P:
    c = L(MCOL[p])
    put(adj, r, MCOL[p], f"=ROUND({c}{r - 1}-{q(IS)}!{c}{R[(IS, 'ebit')]},2)", F_CALC, NUM, fill=FILL_CHK)
r += 1
put(adj, r, 1, "+ Depreciation & amortization")
for p in P:
    c = L(MCOL[p])
    put(adj, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, 'da')]}", F_LINK, NUM)
put(adj, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
r = adj_calc(r, "Equals: EBITDA (reported)", lambda c: f"={c}{R[(ADJ, 'ebit_b')]}+{c}{r - 1}", "ebitda_b")
addb = r
for key, lbl in (("ot_restr", "+ Restructuring charge (GL US01 7900, One-Time = Y)"),
                 ("ot_wd", "+ Inventory write-down (GL US01 7910, One-Time = Y)"),
                 ("ot_other", "+ Other one-time items")):
    put(adj, r, 1, lbl)
    for p in P:
        c = L(MCOL[p])
        put(adj, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, key)]}", F_LINK, NUM)
    put(adj, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
r = adj_calc(r, "Equals: Adjusted EBITDA (no other add-backs applied)",
             lambda c: f"={c}{R[(ADJ, 'ebitda_b')]}+SUM({c}{addb}:{c}{r - 1})", "adj_ebitda", fill=FILL_SUB)
put(adj, r, 1, "  check vs Income Statement Adjusted EBITDA (must be 0)", fill=FILL_CHK)
for p in P:
    c = L(MCOL[p])
    put(adj, r, MCOL[p], f"=ROUND({c}{r - 1}-{q(IS)}!{c}{R[(IS, 'adj_ebitda')]},2)", F_CALC, NUM, fill=FILL_CHK)
r += 2
put(adj, r, 1, "One-time items register", bold=True, fill=FILL_SUB); r += 1
header(adj, r, ["Item", "Entity", "Period", "Amount (USD)", "Source / note", "Times in last 6 periods"]); r += 1
reg0 = r
reg1 = r + len(m["one_time_items"]) - 1
for it in m["one_time_items"]:
    for j, v in enumerate([it["name"], it["entity"], it["period"]], start=1):
        put(adj, r, j, v)
    put(adj, r, 4, f'=SUMIFS({GL["E"]},{GL["A"]},B{r},{GL["B"]},C{r},{GL["C"]},"{it["account"]}")*'
                   + rate(it["entity"], f"C{r}"), F_CALC, NUM)
    put(adj, r, 5, f"GL {it['entity']} {it['account']}, One-Time Item = Y: {it['note']}", wrap=True)
    put(adj, r, 6, f'=COUNTIFS($A${reg0}:$A${reg1},A{r},$B${reg0}:$B${reg1},B{r},$C${reg0}:$C${reg1},">="&TEXT(EDATE('
                   f'DATEVALUE(C{r}&"-01"),-LookbackMonths+1),"yyyy-mm"),$C${reg0}:$C${reg1},"<="&C{r})', F_CALC, NUM)
    adj.row_dimensions[r].height = 30
    r += 1
r += 1
put(adj, r, 1, "Potential further add-backs - NOT applied (untagged in source):", bold=True); r += 1
LEG = {}
lx0 = r + len(m["legal_excess"]) + 2
for k_, (e, code) in enumerate(sorted({(x["entity"], x["account"]) for x in m["legal_excess"]})):
    rr = lx0 + 3 * k_
    put(adj, rr, 1, f"{e} {code} monthly (USD)", F_KEY)
    put(adj, rr + 1, 1, f"{e} {code} excluding noted months", F_KEY)
    for p in P:
        c = MCOL[p]
        put(adj, rr, c, f'=SUMIFS({GL["E"]},{GL["A"]},"{e}",{GL["B"]},"{p}",{GL["C"]},"{code}")*'
                        + rate(e, f'"{p}"'), F_CALC, NUM)
        put(adj, rr + 1, c, f'=IF(COUNTIFS({GL["A"]},"{e}",{GL["B"]},"{p}",{GL["C"]},"{code}",{GL["I"]},TRUE)>0,"",'
                            f'{L(c)}{rr})',
            F_CALC, NUM)
    put(adj, rr + 1, 15, f"=MEDIAN(C{rr + 1}:N{rr + 1})", F_CALC, NUM)
    LEG[(e, code)] = rr
for x in m["legal_excess"]:
    rr = LEG[(x["entity"], x["account"])]
    c = L(MCOL[x["period"]])
    put(adj, r, 1, f"{x['entity']} {x['name']} above run-rate, {x['period']}")
    put(adj, r, 4, f"={c}{rr}-$O${rr + 1}", F_CALC, NUM)
    put(adj, r, 5, f"Run-rate = median of the months without the GL note (row {rr + 1}, column O); GL note: "
                   "restructuring-related fees")
    r += 1
r = lx0 + 3 * len(LEG)
r += 1
rs = m["restatement"]
put(adj, r, 1, "Restatement disclosed in source", bold=True, fill=FILL_SUB); r += 1
for lbl, v in ((f"{rs['entity']} {rs['period']} revenue - as restated (in this workbook)", rs["as_restated"]),
               (f"{rs['entity']} {rs['period']} revenue - as previously reported", rs["as_restated"] + rs["amount"])):
    put(adj, r, 1, lbl)
    put(adj, r, 4, round(v, 2), F_IN, NUM)
    r += 1
put(adj, r, 1, f"Source note: {rs['note']}", wrap=True)
adj.merge_cells(start_row=r, start_column=1, end_row=r, end_column=10)
adj.row_dimensions[r].height = 30
adj.freeze_panes = "C6"

# ======================================================================== Liquidity, Debt & Covenants
LIQ = "Liquidity & Covenants"
lq = sheet(LIQ, "Liquidity, Debt & Covenants", [56, 16, 16, 16, 40])
r = 4
put(lq, r, 1, "Facility register", bold=True, fill=FILL_SUB); r += 1
header(lq, r, ["Facility", "Drawn (Dec, USD)", "Limit", "Maturity", "Notes"]); r += 1
dec_c = L(MCOL[P[-1]])
put(lq, r, 1, "US01 revolving credit facility")
put(lq, r, 2, f"={q(BSN)}!{dec_c}{R[(BSN, 'debt')]}", F_LINK, NUM)
put(lq, r, 3, "Not supplied")
put(lq, r, 4, "Not supplied")
put(lq, r, 5, "Drawn Sep 2025 per GL note; classified short-term", wrap=True)
fac = r; r += 1
put(lq, r, 1, "Implied annualized interest rate (Dec interest expense x 12 / drawn)")
put(lq, r, 2, f"=IFERROR({q(IS)}!{dec_c}{R[(IS, 'int_exp')]}*MonthsPerYear/B{fac},0)", F_CALC, PCT); r += 2
put(lq, r, 1, "Covenant tests", bold=True, fill=FILL_SUB); r += 1
put(lq, r, 1, "No covenant definitions, thresholds or compliance certificates were supplied: headroom not testable. "
              "Provide an 08_Debt_Covenants tab next cycle.", wrap=True)
lq.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5); lq.row_dimensions[r].height = 30; r += 2
put(lq, r, 1, "Liquidity (USD)", bold=True, fill=FILL_SUB); r += 1
items = [("Cash & equivalents (Dec)", f"={q(BSN)}!{dec_c}{R[(BSN, 'cash')]}"),
         ("less restricted cash", f"=-{q(BSN)}!{dec_c}{R[(BSN, 'restricted')]}"),
         ("Unrestricted cash (Dec)", None),
         ("less exchange-controlled cash (" + ", ".join(META["controlled"]) + "; playbook 4.5)",
          "=-(" + "+".join(f'SUMIFS({D["I"]},{D["A"]},"BS",{D["B"]},"{e}",{D["C"]},"{P[-1]}",{D["D"]},"cash")'
                           f'-SUMIFS({D["I"]},{D["A"]},"CASH",{D["B"]},"{e}",{D["C"]},"{P[-1]}",{D["D"]},"restricted")'
                           for e in META["controlled"]) + ")"),
         ("Liquidity for runway (Dec)", None),
         ("Undrawn committed facilities", "Not supplied"),
         ("Free cash flow, Q4 monthly average", f"=AVERAGE({q(CFN)}!L{R[(CFN, 'fcf')]}:N{R[(CFN, 'fcf')]})"),
         ("Free cash flow, H2 monthly average", f"=AVERAGE({q(CFN)}!I{R[(CFN, 'fcf')]}:N{R[(CFN, 'fcf')]})"),
         ("Free cash flow, Feb-Dec total", f"=SUM({q(CFN)}!D{R[(CFN, 'fcf')]}:N{R[(CFN, 'fcf')]})"),
         ("Financing inflows, Feb-Dec total", f"=SUM({q(CFN)}!D{R[(CFN, 'financing')]}:N{R[(CFN, 'financing')]})")]
for lbl, f in items:
    put(lq, r, 1, lbl)
    if lbl.startswith("Unrestricted"):
        f = f"=B{r - 2}+B{r - 1}"
    if lbl.startswith("Liquidity for runway"):
        f = f"=B{r - 2}+B{r - 1}"
    put(lq, r, 2, f, F_LINK if f and str(f).startswith("='") else F_CALC, NUM)
    R[(LIQ, lbl)] = r
    r += 1
put(lq, r, 1, "Runway (months) on Q4 average free cash flow", bold=True)
put(lq, r, 2, f'=IF(B{R[(LIQ, "Free cash flow, Q4 monthly average")]}<0,B{R[(LIQ, "Liquidity for runway (Dec)")]}/'
              f'-B{R[(LIQ, "Free cash flow, Q4 monthly average")]},"Not cash-consuming")', F_CALC, '0.0', True)
r += 2
put(lq, r, 1, "Going-concern indicators (factual; no conclusion is drawn)", bold=True, fill=FILL_SUB); r += 1
header(lq, r, ["Indicator", "Present?", "", "", "Evidence"]); r += 1
for name, present, ev in m["gc_indicators"]:
    put(lq, r, 1, name, wrap=True)
    put(lq, r, 2, "Not testable" if present is None else ("YES" if present else "No"))
    if present:
        lq.cell(row=r, column=2).fill = PatternFill("solid", fgColor="FFC7CE")
    put(lq, r, 5, ev, wrap=True)
    lq.row_dimensions[r].height = 30
    r += 1

# ======================================================================== Constant Currency
CCN = "Constant Currency"
ccs = sheet(CCN, "Constant Currency - FY2025 at Jan-2025 average rates", [44, 10] + [12] * 12 + [14])
month_header(ccs, 4, [f"FY{META['fy']}"])
put(ccs, 3, 1, f"Constant = each entity's result translated at its Jan-{META['fy']} average rate (blue, from the "
               f"model). No prior year exists, so growth is measured within the year. Largest monthly spot move "
               f"in any currency: {m['max_fx_move']:.1%}.", F_KEY)
r = 7
for met, lbl in (("revenue", "Revenue"), ("ebitda", "EBITDA (reported)"), ("adj_ebitda", "Adjusted EBITDA"),
                 ("net_income", "Net income")):
    put(ccs, r, 1, lbl, bold=True, fill=FILL_SUB); r += 1
    put(ccs, r, 1, "  Reported")
    for p in P:
        c = L(MCOL[p])
        put(ccs, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, met)]}", F_LINK, NUM)
    put(ccs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
    put(ccs, r, 1, "  At constant currency")
    REVL = '{"rev_sub","rev_svc","rev_hw","rev_other"}'
    COSTE = '{"cogs","cogs_hw","sm","rd","ga","ot_restr","ot_wd","ot_other"}'
    COSTA = '{"cogs","cogs_hw","sm","rd","ga"}'
    for p in P:
        c = L(MCOL[p])
        sp_ = lambda lines: (f'SUMPRODUCT(({D["A"]}="PL")*({D["C"]}={c}$5)*ISNUMBER(MATCH({D["D"]},{lines},0))'  # noqa: E731
                             f'*{D["E"]}*{D["M"]})')
        f = {"revenue": sp_(REVL), "ebitda": f"{sp_(REVL)}-{sp_(COSTE)}", "adj_ebitda": f"{sp_(REVL)}-{sp_(COSTA)}",
             "net_income": f'SUMPRODUCT(({D["A"]}="PL")*({D["C"]}={c}$5)*{D["J"]}*{D["M"]})'}[met]
        put(ccs, r, MCOL[p], "=" + f, F_CALC, NUM)
    put(ccs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
    put(ccs, r, 1, "  FX translation impact")
    for p in P + [None]:
        c = L(MCOL[p]) if p else "O"
        put(ccs, r, MCOL[p] if p else 15, f"={c}{r - 2}-{c}{r - 1}", F_CALC, NUM)
    R[(CCN, met)] = r - 2
    r += 2
put(ccs, r, 1, "Revenue growth Q4 vs Q1 - reported")
rr = R[(CCN, "revenue")]
put(ccs, r, 3, f"=SUM(L{rr}:N{rr})/SUM(C{rr}:E{rr})-1", F_CALC, PCT); r += 1
put(ccs, r, 1, "Revenue growth Q4 vs Q1 - constant currency")
put(ccs, r, 3, f"=SUM(L{rr + 1}:N{rr + 1})/SUM(C{rr + 1}:E{rr + 1})-1", F_CALC, PCT)
ccs.freeze_panes = "C6"

# ======================================================================== Revenue Drivers
RVN = "Revenue Drivers"
rv = sheet(RVN, "Revenue Drivers - streams, bookings bridge, concentration", [44, 10] + [12] * 12 + [14])
month_header(rv, 4, [f"FY{META['fy']}"])
r = 7
put(rv, r, 1, "Recognized revenue by stream (from Income Statement)", bold=True, fill=FILL_SUB); r += 1
for k in ("rev_sub", "rev_svc", "rev_hw", "rev_other", "revenue"):
    put(rv, r, 1, ist.cell(row=R[(IS, k)], column=1).value.strip(), bold=k == "revenue")
    for p in P:
        c = L(MCOL[p])
        put(rv, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, k)]}", F_LINK, NUM)
    put(rv, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
    R[(RVN, k)] = r; r += 1
put(rv, r, 1, "  Subscription share of revenue")
for p in P + [None]:
    c = L(MCOL[p]) if p else "O"
    put(rv, r, MCOL[p] if p else 15, f"=IFERROR({c}{R[(RVN, 'rev_sub')]}/{c}{R[(RVN, 'revenue')]},0)", F_CALC, PCT)
R[(RVN, "sub_pct")] = r; r += 2
put(rv, r, 1, "Bookings bridge (contract value, 04_Revenue_Bookings, USD at monthly average; driver evidence - "
              "does not tie to recognized revenue)", bold=True, fill=FILL_SUB); r += 1
first = r
for t in ("New Business", "Expansion", "Renewal", "Contraction", "Churn"):
    put(rv, r, 1, f"  {t}")
    for p in P:
        put(rv, r, MCOL[p], f'=SUMIFS({BK["L"]},{BK["F"]},"{t}",{BK["C"]},{L(MCOL[p])}$5)', F_CALC, NUM)
    put(rv, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
    R[(RVN, t)] = r; r += 1
put(rv, r, 1, "Net new contract value (new + expansion + contraction + churn)", bold=True)
for p in P + [None]:
    c = L(MCOL[p]) if p else "O"
    put(rv, r, MCOL[p] if p else 15, f"={c}{first}+{c}{first + 1}+{c}{first + 3}+{c}{first + 4}", F_CALC, NUM, True)
r += 2
put(rv, r, 1, "Customer concentration (share of FY gross bookings)", bold=True, fill=FILL_SUB); r += 1
header(rv, r, ["Customer", "", "Gross bookings", "Share"]); r += 1
put(rv, r + len(m["top_customers"]), 1, "Total FY gross bookings (all customers)")
put(rv, r + len(m["top_customers"]), 3, f'=SUMIF({BK["L"]},">0")', F_CALC, NUM)
tot = r + len(m["top_customers"])
for name, v in m["top_customers"]:
    put(rv, r, 1, name)
    put(rv, r, 3, f'=SUMIFS({BK["L"]},{BK["D"]},A{r},{BK["L"]},">0")', F_CALC, NUM)
    put(rv, r, 4, f"=C{r}/$C${tot}", F_CALC, PCT)
    r += 1
r += 2
put(rv, r, 1, "Churn and contraction events", bold=True, fill=FILL_SUB); r += 1
header(rv, r, ["Customer", "Entity", "Date", "Product", "Type", "Amount (USD)"]); r += 1
CH0 = r
for b in m["churn_rows"]:
    for j, v in enumerate([b["customer"], b["entity"], b["date"], b["product"], b["type"]], start=1):
        put(rv, r, j, v)
    put(rv, r, 6, f"=Bookings!L{BK_ROW[(b['customer'], b['date'], b['type'], round(b['amount_native'], 2))]}", F_LINK, NUM)
    r += 1
CHURN_TYPES = f"{q(RVN)}!$E${CH0}:$E${max(CH0, r - 1)}"
rv.column_dimensions["E"].width = 14
rv.freeze_panes = "C6"

# ======================================================================== Headcount & Opex
HCN = "Headcount & Opex"
hcs = sheet(HCN, "Headcount & Opex Detail (month-end, from 03_Headcount; cost from GL)", [46, 10] + [12] * 12 + [14])
month_header(hcs, 4)
hc = m["hc"]
r = 7


def hc_val(e_list, p, key, dept=None):
    return sum(v[key] for e in e_list for d, v in hc[e][p].items() if dept in (None, d))


def hc_f(p, key, e=None, dept=None):
    """Roster formula for month p: heads / FTE / cost on the roster at the month-end; hires and leavers in the month."""
    c = f"{L(MCOL[p])}$5"
    eom, som = f'EOMONTH(DATEVALUE({c}&"-01"),0)', f'DATEVALUE({c}&"-01")'
    crit = (f',{RS["A"]},"{e}"' if e else "") + (f',{RS["C"]},"{dept}"' if dept else "")
    on = [f',{RS["D"]},"<="&{eom},{RS["E"]},""', f',{RS["D"]},"<="&{eom},{RS["E"]},">"&{eom}']
    if key == "heads":
        return "=" + "+".join(f"COUNTIFS({crit[1:]}{o})" if crit else f"COUNTIFS({o[1:]})" for o in on)
    if key == "fte":
        return "=" + "+".join(f'SUMIFS({RS["F"]}{crit}{o})' for o in on)
    if key == "hires":
        return f'=COUNTIFS({RS["D"]},">="&{som},{RS["D"]},"<="&{eom}{crit})'
    if key in ("vol", "invol"):
        return f'=COUNTIFS({RS["E"]},">="&{som},{RS["E"]},"<="&{eom},{RS["H"]},"{key}"{crit})'
    if key == "roster_cost":
        terms = []
        for x in ENTS:
            cost = "+".join(f'SUMIFS({RS["G"]},{RS["A"]},"{x}"{o})' for o in on)
            terms.append(f"({cost})*{rate(x, c)}")
        return "=" + "+".join(terms)
    raise KeyError(key)


put(hcs, r, 1, "Month-end headcount by entity", bold=True, fill=FILL_SUB); r += 1
first = r
for e in ENTS:
    put(hcs, r, 1, f"  {e}")
    for p in P:
        put(hcs, r, MCOL[p], hc_f(p, "heads", e=e), F_CALC, NUM)
    r += 1
put(hcs, r, 1, "Total headcount", bold=True)
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=SUM({c}{first}:{c}{r - 1})", F_CALC, NUM, True, border=TOP)
R[(HCN, "heads")] = r; r += 2
put(hcs, r, 1, "Month-end headcount by department (all entities)", bold=True, fill=FILL_SUB); r += 1
for dpt in m["depts"]:
    put(hcs, r, 1, f"  {dpt}")
    for p in P:
        put(hcs, r, MCOL[p], hc_f(p, "heads", dept=dpt), F_CALC, NUM)
    r += 1
r += 1
put(hcs, r, 1, "Movements (all entities)", bold=True, fill=FILL_SUB); r += 1
for key, lbl in (("hires", "Hires"), ("vol", "Voluntary departures"), ("invol", "Involuntary departures (RIF)")):
    put(hcs, r, 1, f"  {lbl}")
    for p in P:
        put(hcs, r, MCOL[p], hc_f(p, key), F_CALC, NUM)
    r += 1
put(hcs, r, 1, "  FTE (month-end)")
for p in P:
    put(hcs, r, MCOL[p], hc_f(p, "fte"), F_CALC, '#,##0.0')
R[(HCN, "fte")] = r; r += 2
put(hcs, r, 1, "People cost (USD) - GL is authoritative (checkpoint default)", bold=True, fill=FILL_SUB); r += 1
first = r
for e in ENTS:
    put(hcs, r, 1, f"  {e} GL salary & payroll accounts")
    for p in P:
        c = f"{L(MCOL[p])}$5"
        put(hcs, r, MCOL[p], f'=SUMIFS({GL["E"]},{GL["A"]},"{e}",{GL["B"]},{c},{GL["F"]},TRUE)*{rate(e, c)}', F_CALC, NUM)
    r += 1
put(hcs, r, 1, "GL people cost", bold=True)
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=SUM({c}{first}:{c}{r - 1})", F_CALC, NUM, True, border=TOP)
gl_r = r; r += 1
put(hcs, r, 1, "Cost per FTE per month (GL people cost / roster FTE)", bold=True)
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=IFERROR({c}{gl_r}/{c}{R[(HCN, 'fte')]},0)", F_CALC, NUM, True)
R[(HCN, "cph")] = r; r += 1
put(hcs, r, 1, "  Roster fully-loaded cost (03_Headcount, for comparison)")
for p in P:
    put(hcs, r, MCOL[p], hc_f(p, "roster_cost"), F_CALC, NUM)
r += 1
put(hcs, r, 1, "  Roster / GL ratio (disclosed mismatch; >1.1x not reconciled)")
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=IFERROR({c}{r - 1}/{c}{gl_r},0)", F_CALC, '0.00"x"')
r += 2
put(hcs, r, 1, "Opex by function (from Income Statement)", bold=True, fill=FILL_SUB); r += 1
for k in ("sm", "rd", "ga", "da", "opex"):
    put(hcs, r, 1, ist.cell(row=R[(IS, k)], column=1).value.strip(), bold=k == "opex")
    for p in P:
        c = L(MCOL[p])
        put(hcs, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, k)]}", F_LINK, NUM)
    r += 1
hcs.freeze_panes = "C6"

# ======================================================================== KPI Dashboard
KP = "KPI Dashboard"
kp = sheet(KP, "KPI Dashboard (all formulas)", [44, 10] + [12] * 12)
month_header(kp, 4)
r = 7


def kpi_row(r, lbl, f, fmt=NUM):
    put(kp, r, 1, lbl)
    for p in P:
        c = L(MCOL[p])
        i = P.index(p)
        v = f(c, L(MCOL[P[i - 1]]) if i else None)
        put(kp, r, MCOL[p], v if v is not None else None, F_CALC, fmt)
    return r + 1


ISr = lambda k: R[(IS, k)]  # noqa: E731
BSr = lambda k: R[(BSN, k)]  # noqa: E731
rows_kpi = [
    ("Revenue (USD)", lambda c, pc: f"={q(IS)}!{c}{ISr('revenue')}", NUM),
    ("Revenue growth MoM", lambda c, pc: f"={q(IS)}!{c}{ISr('revenue')}/{q(IS)}!{pc}{ISr('revenue')}-1" if pc else None, PCT),
    ("Revenue vs budget (LFL)", lambda c, pc: f"={q(BVA)}!{c}{R[(BVA, 'revenue_var')]}", PCT),
    ("Gross margin %", lambda c, pc: f"={q(IS)}!{c}{ISr('gm_pct')}", PCT),
    ("EBITDA margin % (reported)", lambda c, pc: f"={q(IS)}!{c}{ISr('ebitda_pct')}", PCT),
    ("Adjusted EBITDA margin %", lambda c, pc: f"={q(IS)}!{c}{ISr('adj_ebitda_pct')}", PCT),
    ("Operating margin % (reported, incl. one-time)", lambda c, pc: f"={q(IS)}!{c}{ISr('ebit')}/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("S&M % of revenue", lambda c, pc: f"={q(IS)}!{c}{ISr('sm')}/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("R&D % of revenue", lambda c, pc: f"={q(IS)}!{c}{ISr('rd')}/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("G&A % of revenue (incl. D&A)",
     lambda c, pc: f"=({q(IS)}!{c}{ISr('ga')}+{q(IS)}!{c}{ISr('da')})/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("Net income (USD)", lambda c, pc: f"={q(IS)}!{c}{ISr('net_income')}", NUM),
    ("Headcount (month-end)", lambda c, pc: f"={q(HCN)}!{c}{R[(HCN, 'heads')]}", NUM),
    ("Cost per FTE per month (USD)", lambda c, pc: f"={q(HCN)}!{c}{R[(HCN, 'cph')]}", NUM),
    ("Cash (USD)", lambda c, pc: f"={q(BSN)}!{c}{BSr('cash')}", NUM),
    ("Unrestricted cash (USD)", lambda c, pc: f"={q(BSN)}!{c}{BSr('unrestricted')}", NUM),
    ("Debt (USD)", lambda c, pc: f"={q(BSN)}!{c}{BSr('debt')}", NUM),
    ("Free cash flow (USD)", lambda c, pc: f"={q(CFN)}!{c}{R[(CFN, 'fcf')]}" if pc else None, NUM),
    ("DSO (days, AR / monthly revenue x days per month)",
     lambda c, pc: f"={q(BSN)}!{c}{BSr('ar')}/{q(IS)}!{c}{ISr('revenue')}*DaysPerMonth", '0.0'),
    ("Deferred revenue (USD)", lambda c, pc: f"={q(BSN)}!{c}{BSr('defrev')}", NUM),
    ("Recurring (subscription) % of revenue", lambda c, pc: f"={q(RVN)}!{c}{R[(RVN, 'sub_pct')]}", PCT),
]
for lbl, f, fmt in rows_kpi:
    R[(KP, lbl)] = r
    r = kpi_row(r, lbl, f, fmt)
kp.freeze_panes = "C6"

# ======================================================================== Industry KPIs (SaaS pack)
IK = "Industry KPIs"
ik = sheet(IK, "Industry KPIs - SaaS / subscription pack", [50, 14, 14, 14, 14, 44])
r = 4
header(ik, r, ["KPI", "Q1", "Q2", "Q3", "Q4", "Definition / availability"]); r += 1
qc = {qn: L(QCOL[qn]) for qn in Q}
for lbl, fn, fmt, note in [
    ("Subscription revenue (USD)", lambda qn, pq: f"={q(IS)}!{qc[qn]}{ISr('rev_sub')}", NUM, "GL subscription accounts"),
    ("Subscription revenue growth QoQ",
     lambda qn, pq: f"={q(IS)}!{qc[qn]}{ISr('rev_sub')}/{q(IS)}!{qc[pq]}{ISr('rev_sub')}-1" if pq else None, PCT, ""),
    ("Recurring % of revenue", lambda qn, pq: f"={q(IS)}!{qc[qn]}{ISr('rev_sub')}/{q(IS)}!{qc[qn]}{ISr('revenue')}",
     PCT, ""),
    ("Gross margin %", lambda qn, pq: f"={q(IS)}!{qc[qn]}{ISr('gm_pct')}", PCT, ""),
    ("Magic number", lambda qn, pq: (f"=({q(IS)}!{qc[qn]}{ISr('rev_sub')}-{q(IS)}!{qc[pq]}{ISr('rev_sub')})*QuartersPerYear/"
                                     f"{q(IS)}!{qc[pq]}{ISr('sm')}") if pq else None, '0.00',
     "Annualized QoQ subscription revenue change / prior-quarter S&M"),
    ("Deferred revenue (quarter-end, USD)",
     lambda qn, pq: f"={q(BSN)}!{L(MCOL[Q[qn][-1]])}{BSr('defrev')}", NUM, "Leading indicator; falling = churn risk"),
]:
    put(ik, r, 1, lbl)
    qs = list(Q)
    for j, qn in enumerate(qs):
        v = fn(qn, qs[j - 1] if j else None)
        put(ik, r, 2 + j, v, F_LINK if v else F_CALC, fmt)
    put(ik, r, 6, note, wrap=True)
    r += 1
for lbl, note in (("Net revenue retention (NRR)", "Not available - needs customer-level ARR at period start"),
                  ("Gross revenue retention (GRR)", "Not available - needs customer-level ARR at period start"),
                  ("CAC payback", "Not available - bookings are contract value, not new ARR; no CAC attribution"),
                  ("Rule of 40", "Not available - needs prior-year revenue (first cycle)")):
    put(ik, r, 1, lbl)
    put(ik, r, 6, note, wrap=True)
    r += 1
put(ik, r, 1, "Logo churn events in FY (bookings)")
put(ik, r, 2, f'=COUNTIF({CHURN_TYPES},"Churn")', F_CALC, NUM)

# ======================================================================== Red Flags
RF = "Red Flags & Variance Log"
rf = sheet(RF, "Red Flags & Variance Log", [10, 18, 36, 22, 26, 20, 12, 10, 60])
S = m["storylines"]
ORDER = ["S1", "S2", "S3", "S4", "S5", "S6"]
COUNT_CELLS = []
r = 4
put(rf, r, 1, "Storylines (priority order; liquidity/structural ahead of performance - playbook section 10)",
    bold=True, fill=FILL_SUB); r += 1
header(rf, r, ["Rank", "Storyline", "Title", "", "", "", "Flags", "", "Headline"]); r += 1
for i, s in enumerate(ORDER, start=1):
    put(rf, r, 1, f"=ROW()-ROW($A${r - i})" if s != "S6" else "Appendix")
    put(rf, r, 2, f"{s} - {S[s]['kind']}")
    put(rf, r, 3, S[s]["title"], wrap=True)
    COUNT_CELLS.append((r, s))
    put(rf, r, 9, S[s]["headline"], wrap=True)
    rf.row_dimensions[r].height = 42
    r += 1
r += 1
header(rf, r, ["Period", "Scope", "Metric", "Value", "Threshold", "Trigger", "Storyline", "Status", "Note"]); r += 1
for f in sorted(m["flags"], key=lambda f: (ORDER.index(f["storyline"]), f["period"])):
    for j, v in enumerate([f["period"], f["scope"], f["metric"], f["value"], f["threshold"], f["trigger"],
                           f["storyline"], "New (first cycle)", f["why"]], start=1):
        put(rf, r, j, v, wrap=j in (3, 9))
    r += 1
FL0 = r - len(m["flags"])
for rr_, s_ in COUNT_CELLS:
    put(rf, rr_, 7, f'=COUNTIF($G${FL0}:$G${max(FL0, r - 1)},"{s_}")', F_CALC, NUM)
rf.freeze_panes = "A6"

# ======================================================================== Config, File log, Judgment log, Taxonomy
CF0 = "Config & Setup"
c0 = sheet(CF0, "Config & Setup (Phase 0 - first confirmed 29 Oct 2026; re-confirmed 18 Nov 2026, fast path, no "
                "structural change)", [40, 70])
r = 4
for k, v in [("Reporting currency", f"{META['currency']} (ISO 4217)"),
             ("Fiscal year", "January - December (all entities)"),
             ("Cadence", META["cadence"]),
             ("Accounting standards", "; ".join(f"{e}: {x['std']}" for e, x in m["entities"].items())),
             ("Functional currencies", "; ".join(f"{e}: {x['ccy']}" for e, x in m["entities"].items())),
             ("Consolidation method", "All entities 100% owned, full consolidation; current-rate translation; "
                                      "intercompany eliminated. No NCI, equity-method, acquired or disposed entities "
                                      "- the Ownership & Scope tab is not required."),
             ("KPI pack", "SaaS / subscription (Industry KPIs tab); hardware segment exited Sep 2025"),
             ("Thresholds", "Defaults per red-flag-thresholds.md: revenue vs budget 10%, opex category 15%, GM 2 pts "
                            "MoM / 3 pts QoQ, headcount 5% MoM / 10% dept QoQ, runway 12 months, DSO/DPO 15%, "
                            "concentration top-1 15% / top-5 40%, statistical 2 SD (12 backfilled months)"),
             ("Number & date format", "1,234,567 with negatives in parentheses; dates as 31 Dec 2025 in narrative"),
             ("Translation inputs", "06_FX_Rates (Company Treasury Rate): spot for balance sheet, period average "
                                    "for P&L and cash flows; equity at Jan-2025 spot (historical-rate proxy)"),
             ("Liquidity definition", "Unrestricted cash excludes bank accounts flagged Restricted; runway liquidity "
                                      "also excludes exchange-controlled cash (" + ", ".join(META["controlled"]) + ")"),
             ("Presentation", "One-time items (One-Time Item = Y) inside reported operating income as separate "
                              "captions; Adjusted EBITDA adds them back (confirmed at checkpoint 18 Nov 2026)"),
             ("Debt & covenant register", "US01 revolver: limit, maturity and covenants not supplied (08_Debt_Covenants "
                                          "absent) - treated as due within 12 months"),
             ("Date first confirmed", "29 Oct 2026 (first cycle); re-confirmed 18 Nov 2026"),
             ("Structural changes logged", "None (presentation of one-time items within operating income is a "
                                           "checkpoint judgment, logged in the Judgment Log, not a taxonomy change)")]:
    put(c0, r, 1, k, bold=True)
    put(c0, r, 2, v, wrap=True)
    c0.row_dimensions[r].height = 30
    r += 1

FL = "File Log & Lineage"
fl = sheet(FL, "File Log & Lineage", [52, 24, 12, 8, 50, 10])
header(fl, 4, ["Source", "Classified as", "Confidence", "Rows", "Fate", "Module"])
r = 5
for f in m["file_log"]:
    for j, v in enumerate([f["source"], f["category"], f["confidence"], f["rows"], f["fate"], "Intake"], start=1):
        put(fl, r, j, v, F_IN if j == 4 else F_CALC)
    r += 1
r += 1
for line in [f"Inputs folder: {META['inputs_dir']}",
             "Input file(s): " + ", ".join(META["input_files"]) + " (one multi-tab workbook; never modified).",
             "Not provided (optional): 08_Debt_Covenants, 09_Operational_KPIs, 10_Adjustments_Events.",
             "Gaps: IN01 has no budget rows (genuine gap); IN01 has no bookings rows (expected - captive R&D centre).",
             "Flags: roster cost vs GL (US01) - resolved by user default; restricted-cash pattern; one-sided IC balance; "
             "budget equals actual on many lines; UK01 Aug revenue dip; revolver terms missing (see Judgment Log).",
             "Checkpoint: Data Validation Report reviewed; user go-ahead 18 Nov 2026 with all defaults accepted.",
             f"Data Validation Report: {META['period_label']}_Intake_Data_Validation_Report.xlsx (1_Validation folder).",
             f"Native-currency structural checks: {m['checks_summary']['total'] - len(m['checks_summary']['failed'])}"
             f"/{m['checks_summary']['total']} pass."]:
    put(fl, r, 1, line)
    r += 1

JL = "Assumptions & Judgment Log"
jl = sheet(JL, "Assumptions & Judgment Log", [10, 16, 44, 90, 34, 14])
header(jl, 4, ["Tier", "Area", "Item", "Treatment", "Status", "Module"])
INTAKE_AREAS = {"Triage", "Structural", "Locale", "Source conflict"}  # Phase 1-2.5 calls (Intake module)
r = 5
for j in m["jlog"]:
    mod = "Intake" if j["area"] in INTAKE_AREAS else ("Orchestrator" if j["area"] == "Process" else "Review")
    for k, v in enumerate([j["tier"], j["area"], j["item"], j["treatment"], j["status"], mod], start=1):
        put(jl, r, k, v, wrap=True)
    jl.row_dimensions[r].height = max(30, 15 * (len(j["treatment"]) // 85 + 1))
    r += 1

TX = "Taxonomy Map"
tx = sheet(TX, "Taxonomy Map - source accounts to review lines", [8, 8, 50, 14, 14, 14, 18, 10, 10])
header(tx, 4, ["Entity", "Account", "Account name", "Account type", "Department", "Review line", "Standard",
               "One-time", "Budgeted"])
r = 5
for a in m["acct_map"]:
    for k, v in enumerate([a["entity"], a["code"], a["name"], a["type"], a["dept"], a["line"], a["std"],
                           "Y" if a["one_time"] else "", "Y" if a["budgeted"] else ""], start=1):
        put(tx, r, k, v)
    r += 1

# tab order per deliverable-templates.md
order = [CF0, FL, JL, TX, IS, BSN, CFN, FXN, RVN, HCN, KP, RF, ADJ, LIQ, CCN, IK, BVA, "Data", "Bookings", "Roster", "GL Detail"]
assert set(order) == set(wb.sheetnames), sorted(set(wb.sheetnames) - set(order))  # never drop a tab
wb._sheets = [wb[n] for n in order]
wb.active = 4

from common import ENG_ROOT, REVIEW_DIR, REVIEW_STAMP, WORKBOOK  # noqa: E402
wb[CF0]["A3"] = REVIEW_STAMP
wb[CF0]["A3"].font = Font(name=FONT, size=8, italic=True)
out = os.path.join(REVIEW_DIR, WORKBOOK)
written = brlib.safe_save(wb.save, out)
brlib.append_manifest(ENG_ROOT, {"module": "Review", "version": "1.0", "step": "build_workbook",
                                 "inputs": ["_work/model.json"], "outputs": [os.path.relpath(written, ENG_ROOT)],
                                 "result": "BUILT", "type": "⚙ Script"})
with open(os.path.join(HERE, "workbook_rows.json"), "w") as f:
    json.dump({f"{k[0]}|{k[1]}": v for k, v in R.items()}, f, indent=1)
print("Workbook:", written, "| Data rows:", len(rows))
