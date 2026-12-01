"""
History workbook (Phase 3 / 6), formula-driven, built from model.json -- Kashful Foods Group, FY2026 (BDT, 30 June
income year). Structure follows scripts/reference/meridian_fy2025/build_workbook.py; the content is this cycle's.

The Data tab holds every native-currency amount with an FX-rate lookup formula against the FX table, so translation
is live: change a rate and every statement recalculates. Statements pull from Data with SUMIFS; subtotals, ratios,
variances, the Bangladesh statutory tests (WPPF, minimum tax, VAT arrears, AIT, LC payables FX) and the articulation
/ tie-out checks are formulas. Raw records sit on data tabs (Data, Bookings, Roster, GL Detail, Bank; blue = as
received) and every aggregate is a SUMIFS / COUNTIFS formula over them. Tax rates and thresholds are named, blue
input cells citing their tax-table entry. scripts/qa/xlsx_audit.py must PASS on the result.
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
from datetime import date as _date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common_paths import PROJECT  # noqa: E402

sys.path.insert(0, os.path.join(PROJECT, "scripts"))
import brlib  # noqa: E402

m = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))
META, P, MON, Q = m["meta"], m["periods"], m["mon"], m["quarters"]
ENTS = list(m["entities"])
CCY = {e: v["ccy"] for e, v in m["entities"].items()}
CUR = META["currency"]
FYL = f"FY{META['fy']}"
LAST, FIRST = P[-1], P[0]

FONT = "Arial"
NUM = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
RATE = '0.0000'
F_IN = Font(name=FONT, size=10, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_CALC = Font(name=FONT, size=10, color="000000")
F_KEY = Font(name=FONT, size=8, color="A6A6A6")
F_HDR = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FILL_HDR = PatternFill("solid", fgColor="1F3864")
FILL_SUB = PatternFill("solid", fgColor="D9E1F2")
FILL_CHK = PatternFill("solid", fgColor="E2EFDA")
FILL_RED = PatternFill("solid", fgColor="FFC7CE")
TOP = Border(top=Side(style="thin"))

wb = Workbook()
wb.remove(wb.active)


def sheet(name, title, widths=None):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"] = title
    ws["A1"].font = Font(name=FONT, size=14, bold=True, color="1F3864")
    ws["A2"] = f"{META['company']} | {META['period_text']} | Currency: {CUR} | Basis: {META['basis']}"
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


def q(name):
    return f"'{name}'"


def name_cell(nm, ws, ref):
    wb.defined_names[nm] = DefinedName(nm, attr_text=f"{q(ws.title)}!${ref[0]}${ref[1:]}")


# ======================================================================== FX & Consolidation (rates first)
FXN = "FX & Consolidation"
fxs = sheet(FXN, "FX & Consolidation", [12, 10, 10, 10, 14, 18, 30, 3, 12, 12, 14, 16])
put(fxs, 4, 1, "Translation (BD03 keeps USD books as an EPZ unit): current-rate method. Balance sheet at month-end "
               "spot; income statement and cash flows at the monthly average; share capital and opening retained "
               f"earnings at the historical-rate proxy ({MON[FIRST]}-{FIRST[:4]} spot; no opening balance sheet or 30 Jun "
               f"2025 rate supplied). CTA = net assets at spot less equity at historical / average rates. BD01's USD "
               f"Export Retention Quota account is translated at month-end spot before cash is tied to the bank.",
    wrap=True)
fxs.merge_cells("A4:L4")
fxs.row_dimensions[4].height = 56
header(fxs, 7, ["Period", "From", "To", "Type key", "Rate (BDT)", "Rate type", "Source"])
fx_rows = sorted(m["fx"].items())
for i, (k, v) in enumerate(fx_rows, start=8):
    p, c, kind = k.split("|")
    for j, val in enumerate([p, c, CUR, kind], start=1):
        put(fxs, i, j, val)
    put(fxs, i, 5, v, F_IN, RATE)
    put(fxs, i, 6, "Period-End Spot" if kind == "spot" else "Period-Average")
    put(fxs, i, 7, "06_FX_Rates (" + "; ".join(META["fx_source"]) + ")")
FX_LAST = 8 + len(fx_rows) - 1
FXR = {c: f"{q(FXN)}!${c}$8:${c}${FX_LAST}" for c in "ABDE"}
header(fxs, 7, ["Entity", "Currency", "Historical rate"], start=9)
HIST_ROW = {}
for i, e in enumerate(ENTS, start=8):
    put(fxs, i, 9, e)
    put(fxs, i, 10, CCY[e])
    put(fxs, i, 11, "=1" if CCY[e] == CUR else
        f'=SUMIFS($E$8:$E${FX_LAST},$A$8:$A${FX_LAST},"{FIRST}",$B$8:$B${FX_LAST},J{i},$D$8:$D${FX_LAST},"spot")',
        F_CALC, RATE)
    HIST_ROW[e] = i
HISTR = (f"{q(FXN)}!$I$8:$I${7 + len(ENTS)}", f"{q(FXN)}!$K$8:$K${7 + len(ENTS)}")
ob0 = 9 + len(ENTS) + 2
header(fxs, ob0, [f"Opening bank, 1 {MON[FIRST]} (entity ccy)", "Native", "Historical rate", CUR], start=9)
for k_, e in enumerate(ENTS, start=ob0 + 1):
    put(fxs, k_, 9, e)
    put(fxs, k_, 10, round(m["raw"]["opening_bank"].get(e, 0.0), 2), F_IN, NUM)
    put(fxs, k_, 11, f"=K{HIST_ROW[e]}", F_CALC, RATE)
    put(fxs, k_, 12, f"=J{k_}*K{k_}", F_CALC, NUM)
obt = ob0 + 1 + len(ENTS)
put(fxs, obt, 9, f"Opening cash ({CUR})", bold=True)
put(fxs, obt, 12, f"=SUM(L{ob0 + 1}:L{obt - 1})", F_CALC, NUM, bold=True)
wb.defined_names["OPENCASH"] = DefinedName("OPENCASH", attr_text=f"{q(FXN)}!$L${obt}")
cst0 = obt + 2
header(fxs, cst0, ["Model constants (inputs)", "Value", "Source"], start=9)
for k_, (nm_, lab_, v_, src_) in enumerate((
        ("DaysPerMonth", "Days per month (DSO / DIO / DPO)", 30, "convention"),
        ("MonthsPerYear", "Months in a year", 12, "convention"),
        ("QuartersPerYear", "Quarters in a year", 4, "convention"),
        ("LookbackMonths", "Recurrence look-back for one-time items (months)", 6, "playbook 6.2")),
        start=cst0 + 1):
    put(fxs, k_, 9, lab_)
    put(fxs, k_, 10, v_, F_IN, "0")
    put(fxs, k_, 11, src_)
    wb.defined_names[nm_] = DefinedName(nm_, attr_text=f"{q(FXN)}!$J${k_}")

# ======================================================================== Data (translation engine)
data = sheet("Data", "Data - native amounts and live FX translation", [8, 8, 10, 14, 16, 8, 8, 12, 16, 16, 6, 16, 14])
put(data, 3, 1, "Every amount is in the entity's functional currency (column E, blue = from the trial balance / "
                "budget). Column H looks the rate up in the FX tab; column I = E x H (BDT).")
header(data, 5, ["Stmt", "Entity", "Period", "Line", "Native", "Ccy", "Rate type", "Rate", CUR,
                 "NI contribution (native)", "Side", f"NI contribution ({CUR})", "Base-period average rate"])
INCOME = set(m["income_lines"]) | {"ic"}
rows = []
for key, lines in m["pl_native"].items():
    e, p = key.split("|")
    for ln in m["pl_lines"] + ["ic"]:
        rows.append(("PL", e, p, ln, lines.get(ln, 0.0), "avg", 1 if ln in INCOME else -1, ""))
ASSETS = set(m["asset_lines"])
for key, lines in m["bs_native"].items():
    e, p = key.split("|")
    for ln in m["asset_lines"] + m["liab_lines"]:
        rows.append(("BS", e, p, ln, lines.get(ln, 0.0), "spot", None, "A" if ln in ASSETS else "L"))
    for ln in ("apic", "re"):
        rows.append(("EQ", e, p, ln, lines.get(ln, 0.0), "hist", None, "E"))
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
    put(data, i, 8, f'=IF(F{i}="{CUR}",1,IF(G{i}="hist",INDEX({HISTR[1]},MATCH(B{i},{HISTR[0]},0)),'
                    f'SUMIFS({FXR["E"]},{FXR["A"]},C{i},{FXR["B"]},F{i},{FXR["D"]},G{i})))', F_CALC, RATE)
    put(data, i, 9, f"=E{i}*H{i}", F_CALC, NUM)
    put(data, i, 10, f"=E{i}*{sign}" if sign else None, F_CALC, NUM)
    put(data, i, 11, side)
    put(data, i, 12, f"=J{i}*H{i}" if sign else None, F_CALC, NUM)
    put(data, i, 13, f'=IF(F{i}="{CUR}",1,SUMIFS({FXR["E"]},{FXR["A"]},"{FIRST}",{FXR["B"]},F{i},{FXR["D"]},"avg"))',
        F_CALC, RATE)
DL = 6 + len(rows) - 1
D = {c: f"Data!${c}$6:${c}${DL}" for c in "ABCDEIJKLM"}
data.freeze_panes = "A6"


def rate(e, pref, kind="avg"):
    if CCY[e] == CUR:
        return "1"
    return f'SUMIFS({FXR["E"]},{FXR["A"]},{pref},{FXR["B"]},"{CCY[e]}",{FXR["D"]},"{kind}")'


def nat(stmt, e, pref, line):
    return f'SUMIFS({D["E"]},{D["A"]},"{stmt}",{D["B"]},"{e}",{D["C"]},{pref},{D["D"]},"{line}")'


def sumifs(stmt, line, period_ref, col="I", entity=None):
    s = f'SUMIFS({D[col]},{D["A"]},"{stmt}",{D["D"]},"{line}",{D["C"]},{period_ref}'
    return s + (f',{D["B"]},"{entity}")' if entity else ")")


# ---- raw-record data tabs
RAW = m["raw"]
bkt = sheet("Bookings", f"Bookings (04_Revenue_Bookings, as received, FY2026 rows; {CUR} = native x monthly average)",
            [8, 12, 9, 30, 10, 13, 22, 13, 16, 6, 10, 16])
header(bkt, 5, ["Entity", "Date", "Period", "Customer", "Deal", "Type", "Product", "Region", "Amount (native)", "Ccy",
                "Avg rate", f"Amount ({CUR})"])
for i, b in enumerate(RAW["bookings"], start=6):
    for j, k in enumerate(("entity", "date", "period", "customer", "deal", "type", "product", "region"), start=1):
        put(bkt, i, j, b[k])
    put(bkt, i, 9, round(b["amount_native"], 2), F_IN, NUM)
    put(bkt, i, 10, CCY[b["entity"]])
    put(bkt, i, 11, f'=IF(J{i}="{CUR}",1,SUMIFS({FXR["E"]},{FXR["A"]},C{i},{FXR["B"]},J{i},{FXR["D"]},"avg"))',
        F_CALC, RATE)
    put(bkt, i, 12, f"=I{i}*K{i}", F_CALC, NUM)
BKL = 5 + max(1, len(RAW["bookings"]))
BK = {c: f"Bookings!${c}$6:${c}${BKL}" for c in "ACDFGHIL"}
BK_ROW = {(b["customer"], b["date"], b["type"], round(b["amount_native"], 2)): i for i, b in enumerate(RAW["bookings"], start=6)}
r = BKL + 2
put(bkt, r, 1, "Excluded: dated after 30 Jun 2026 (FY2027 orders in the FY2026 export; playbook 2.12) - not in any total",
    bold=True)
r += 1
for b in m["excluded_bookings"]:
    for j, k in enumerate(("entity", "date", "period", "customer", "deal", "type", "product", "region"), start=1):
        put(bkt, r, j, b[k])
    put(bkt, r, 9, round(b["amount_native"], 2), F_IN, NUM)
    put(bkt, r, 10, CCY[b["entity"]])
    r += 1
bkt.freeze_panes = "A6"
rst = sheet("Roster", "Headcount roster (03_Headcount, as received; BD02 DD/MM proven, BD03 ambiguous -> DD/MM)",
            [8, 12, 14, 12, 12, 8, 14, 10, 6])
header(rst, 5, ["Entity", "Employee", "Department (review)", "Hire date", "Termination date", "FTE",
                "Monthly cost (native)", "Termination type", "Ccy"])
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
gld = sheet("GL Detail", "GL detail: salary & wage accounts and one-time items (01_GL, as received)",
            [8, 9, 10, 44, 16, 8, 8, 8])
header(gld, 5, ["Entity", "Period", "Account", "Name", "Native (debit +)", "People", "One-time", "Eid bonus month"])
for i, x in enumerate(RAW["gl_detail"], start=6):
    for j, k in enumerate(("entity", "period", "account", "name"), start=1):
        put(gld, i, j, x[k])
    put(gld, i, 5, round(x["native"], 2), F_IN, NUM)
    for j, k in enumerate(("people", "one_time", "eid"), start=6):
        put(gld, i, j, bool(x[k]))
GLL = 5 + max(1, len(RAW["gl_detail"]))
GL = {c: f"'GL Detail'!${c}$6:${c}${GLL}" for c in "ABCDEFGH"}
gld.freeze_panes = "A6"
bnk = sheet("Bank", "Bank positions (02_CashBank_Position, as received; foreign-currency accounts at month-end spot)",
            [8, 9, 44, 6, 8, 16, 10, 16, 9, 10, 16])
header(bnk, 5, ["Entity", "Period", "Account", "Ccy", "Entity ccy", "Ending (account ccy)", "Rate to entity ccy",
                "Ending (entity ccy)", "Restricted", f"Rate to {CUR}", f"Ending ({CUR})"])
for i, x in enumerate(RAW["bank"], start=6):
    for j, v in enumerate([x["entity"], x["period"], x["account"], x["ccy"], CCY[x["entity"]]], start=1):
        put(bnk, i, j, v)
    put(bnk, i, 6, round(x["end_native"], 2), F_IN, NUM)
    put(bnk, i, 7, f'=IF(D{i}=E{i},1,SUMIFS({FXR["E"]},{FXR["A"]},B{i},{FXR["B"]},D{i},{FXR["D"]},"spot"))', F_CALC, RATE)
    put(bnk, i, 8, f"=F{i}*G{i}", F_CALC, NUM)
    put(bnk, i, 9, "Y" if x["restricted"] else "N")
    put(bnk, i, 10, f'=IF(E{i}="{CUR}",1,SUMIFS({FXR["E"]},{FXR["A"]},B{i},{FXR["B"]},E{i},{FXR["D"]},"spot"))', F_CALC,
        RATE)
    put(bnk, i, 11, f"=H{i}*J{i}", F_CALC, NUM)
BNL = 5 + len(RAW["bank"])
BN = {c: f"Bank!${c}$6:${c}${BNL}" for c in "ABCDFHIK"}
bnk.freeze_panes = "A6"

# ======================================================================== statement scaffolding
MCOL = {p: 3 + i for i, p in enumerate(P)}   # months in C..N (Jul .. Jun)


def month_header(ws, r, extra=()):
    header(ws, r, ["", "key"] + [f"{MON[p]}-{p[2:4]}" for p in P] + list(extra))
    for p, c in MCOL.items():
        put(ws, r + 1, c, p, F_KEY)
    put(ws, r + 1, 1, "period code (used by formulas)", F_KEY)


IS = "Income Statement"
ist = sheet(IS, f"Income Statement - consolidated ({CUR}; fiscal quarters Q1 = Jul-Sep ... Q4 = Apr-Jun)",
            [48, 10] + [13] * 12 + [14] * 5)
month_header(ist, 4, ["Q1 (Jul-Sep)", "Q2 (Oct-Dec)", "Q3 (Jan-Mar)", "Q4 (Apr-Jun)", FYL])
QCOL = {qn: 15 + i for i, qn in enumerate(Q)}
FYC = 19
R = {}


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
            put(ws, r, c, f"=SUM({a}{r}:{b}{r})" if agg == "sum" else agg(r, a, b, L(c)), F_CALC, fmt, bold, fill,
                border=border)
        put(ws, r, FYC, f"=SUM(C{r}:N{r})" if agg == "sum" else agg(r, "C", "N", L(FYC)), F_CALC, fmt, bold, fill,
            border=border)
    R[(sh, key or label)] = r
    return r + 1


def ratio_agg(num_key, den_key):
    return lambda r, a, b, c: f"=IFERROR({c}{R[(IS, num_key)]}/{c}{R[(IS, den_key)]},0)"


r = 7
put(ist, r, 1, "Revenue", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("rev_dom", "Domestic sales (key accounts, distributors, third-party brands)"),
               ("rev_exp", "Export sales (BD01 Middle East; BD03 EPZ FOB)")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Total revenue", "revenue", lambda p, c: f"={c}{R[(IS, 'rev_dom')]}+{c}{R[(IS, 'rev_exp')]}",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "  Cost of sales (excluding depreciation)", "cogs")
r = line_row(ist, IS, r, "Gross profit (before depreciation)", "gross_profit",
             lambda p, c: f"={c}{R[(IS, 'revenue')]}-{c}{R[(IS, 'cogs')]}", bold=True)
r = line_row(ist, IS, r, "  Gross margin %", "gm_pct",
             lambda p, c: f"=IFERROR({c}{R[(IS, 'gross_profit')]}/{c}{R[(IS, 'revenue')]},0)", PCT,
             agg=ratio_agg("gross_profit", "revenue"))
r += 1
put(ist, r, 1, "Operating expenses", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("sm", "Selling & distribution"), ("rd", "Research & development"), ("ga", "General & administrative"),
               ("da", "Depreciation (plant, office, vehicles)")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Total operating expenses", "opex", lambda p, c: f"=SUM({c}{R[(IS, 'sm')]}:{c}{R[(IS, 'da')]})",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "Operating profit before one-time items", "ebit_pre",
             lambda p, c: f"={c}{R[(IS, 'gross_profit')]}-{c}{R[(IS, 'opex')]}", bold=True)
for k, lbl in (("ot_wd", "Inventory write-down - expired stock (one-time; BD01)"),
               ("ot_vat", "VAT late-payment interest & penalty (one-time; BD01)"),
               ("ot_other", "Other one-time items")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Operating profit (reported, incl. one-time items)", "ebit",
             lambda p, c: f"={c}{R[(IS, 'ebit_pre')]}-SUM({c}{R[(IS, 'ot_wd')]}:{c}{R[(IS, 'ot_other')]})",
             bold=True, border=TOP)
r = line_row(ist, IS, r, "EBITDA (reported)", "ebitda", lambda p, c: f"={c}{R[(IS, 'ebit')]}+{c}{R[(IS, 'da')]}", bold=True)
r = line_row(ist, IS, r, "Adjusted EBITDA (one-time items added back; see Adjustments & Bridge)", "adj_ebitda",
             lambda p, c: f"={c}{R[(IS, 'ebitda')]}+SUM({c}{R[(IS, 'ot_wd')]}:{c}{R[(IS, 'ot_other')]})", bold=True)
r = line_row(ist, IS, r, "  Adjusted EBITDA margin %", "adj_ebitda_pct",
             lambda p, c: f"=IFERROR({c}{R[(IS, 'adj_ebitda')]}/{c}{R[(IS, 'revenue')]},0)", PCT,
             agg=ratio_agg("adj_ebitda", "revenue"))
r += 1
put(ist, r, 1, "Non-operating items", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("int_inc", "Interest income (FDR)"), ("int_exp", "Finance cost (cash credit, term loan, bank charges)"),
               ("fx", "Foreign exchange gain / (loss) - USD LC payables"), ("other_inc", "Other income"),
               ("other_exp", "Other expense"), ("ic", "Intercompany residual after elimination (Jun: goods in transit)")):
    r = line_row(ist, IS, r, "  " + lbl, k)
r = line_row(ist, IS, r, "Profit before WPPF and tax", "pbt_pre_wppf",
             lambda p, c: (f"={c}{R[(IS, 'ebit')]}+{c}{R[(IS, 'int_inc')]}-{c}{R[(IS, 'int_exp')]}+{c}{R[(IS, 'fx')]}"
                           f"+{c}{R[(IS, 'other_inc')]}-{c}{R[(IS, 'other_exp')]}+{c}{R[(IS, 'ic')]}"),
             bold=True, border=TOP)
r = line_row(ist, IS, r, "  Contribution to WPPF (5%; booked by BD02 only - see Statutory & Tax)", "wppf")
r = line_row(ist, IS, r, "Profit before tax", "pretax", lambda p, c: f"={c}{R[(IS, 'pbt_pre_wppf')]}-{c}{R[(IS, 'wppf')]}",
             bold=True)
r = line_row(ist, IS, r, "  Income tax expense (current, as booked)", "tax")
r = line_row(ist, IS, r, "Net profit", "net_income", lambda p, c: f"={c}{R[(IS, 'pretax')]}-{c}{R[(IS, 'tax')]}",
             bold=True, border=TOP, fill=FILL_SUB)
r += 1
put(ist, r, 1, "Memo", bold=True, fill=FILL_SUB); r += 1
put(ist, r, 1, "Intercompany income eliminated (BD01 sales to BD02; BD03 shared-services fee)")
for p in P:
    put(ist, r, MCOL[p], "=" + sumifs("ICG", "ic_revenue", f"{L(MCOL[p])}$5"), F_CALC, NUM)
for qn, c in QCOL.items():
    put(ist, r, c, f"=SUM({L(MCOL[Q[qn][0]])}{r}:{L(MCOL[Q[qn][-1]])}{r})", F_CALC, NUM)
put(ist, r, FYC, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(IS, "ic_elim")] = r
r += 2
put(ist, r, 1, f"{FYL} by entity (translated at monthly average rates, before eliminations)", bold=True, fill=FILL_SUB)
r += 1
header(ist, r, ["Line", ""] + ENTS + ["Eliminations", "Consolidated"])
r += 1
for k, lbl in (("revenue", "Revenue (external + intercompany)"), ("net_income", "Net profit")):
    put(ist, r, 1, lbl)
    for j, e in enumerate(ENTS, start=3):
        if k == "revenue":
            f = "+".join(f'SUMIFS({D["I"]},{D["A"]},"PL",{D["B"]},"{e}",{D["D"]},"{ln}")' for ln in ("rev_dom", "rev_exp"))
            f += f'+SUMIFS({D["I"]},{D["A"]},"ICG",{D["B"]},"{e}")'
        else:
            f = f'SUMIFS({D["L"]},{D["A"]},"PL",{D["B"]},"{e}")'
        put(ist, r, j, "=" + f, F_CALC, NUM)
    put(ist, r, 3 + len(ENTS), f"={L(4 + len(ENTS))}{r}-SUM(C{r}:{L(2 + len(ENTS))}{r})", F_CALC, NUM)
    put(ist, r, 4 + len(ENTS), f"={L(FYC)}{R[(IS, k)]}", F_LINK, NUM)
    R[(IS, f"ent_{k}")] = r
    r += 1
put(ist, r, 1, "Entity figures are post-recharge (transfer prices set entity margins; playbook 8). Net-profit "
               "eliminations are the intercompany residual (goods in transit).", F_KEY)
ist.freeze_panes = "C6"

# ======================================================================== Balance Sheet
BSN = "Balance Sheet"
bs = sheet(BSN, f"Balance Sheet - consolidated (month-end, {CUR})", [56, 10] + [13] * 12)
month_header(bs, 4)
r = 7


def bs_row(r, label, key=None, formula=None, bold=False, fill=None, border=None, fmt=NUM, stmt="BS"):
    return line_row(bs, BSN, r, label, key, formula or (lambda p, c: "=" + sumifs(stmt, key, f"{c}$5")), fmt, bold,
                    fill, agg=None, border=border)


put(bs, r, 1, "Assets", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("cash", "Cash & bank (incl. LC margin and USD ERQ at spot)"), ("ar", "Trade receivables"),
               ("ic_rec", "Intercompany receivable (BD01 from BD02)")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "  Intercompany elimination (against BD02's payable)", "ic_elim_a",
           lambda p, c: "=-" + sumifs("BS", "ic_pay", f"{c}$5"))
for k, lbl in (("inventory", "Inventories"), ("ait", "Advance income tax (AIT / TDS)"),
               ("prepaid", "Advances, deposits & prepayments"), ("ppe", "Property, plant & equipment, net"),
               ("other_assets", "Other assets")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "Total assets", "total_assets", lambda p, c: f"=SUM({c}{R[(BSN, 'cash')]}:{c}{R[(BSN, 'other_assets')]})",
           bold=True, border=TOP)
r = bs_row(r, "  memo: goods in transit (intercompany receivable left after elimination)", "git",
           lambda p, c: f"={c}{R[(BSN, 'ic_rec')]}+{c}{R[(BSN, 'ic_elim_a')]}")
r = bs_row(r, "  memo: restricted cash (LC margin)", "restricted",
           lambda p, c: f'=SUMIFS({BN["K"]},{BN["B"]},{c}$5,{BN["I"]},"Y")')
r = bs_row(r, "  memo: unrestricted cash", "unrestricted", lambda p, c: f"={c}{R[(BSN, 'cash')]}-{c}{R[(BSN, 'restricted')]}")
r += 1
put(bs, r, 1, "Liabilities", bold=True, fill=FILL_SUB); r += 1
for k, lbl in (("ap", "Trade payables"), ("lc", "LC payables - USD usance / back-to-back (at spot)"),
               ("ic_pay", "Intercompany payable (BD02 to BD01)")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "  Intercompany elimination", "ic_elim_l", lambda p, c: f"=-{c}{R[(BSN, 'ic_pay')]}")
for k, lbl in (("accrued", "Accrued expenses"), ("vat", "VAT payable (Mushak 9.1)"), ("tax_prov", "Income tax provision"),
               ("wppf_pay", "WPPF payable"), ("debt_st", "Cash credit (hypothecation) - short-term"),
               ("debt_lt", "Term loan"), ("other_liab", "Other liabilities")):
    r = bs_row(r, "  " + lbl, k)
r = bs_row(r, "Total liabilities", "total_liabilities", lambda p, c: f"=SUM({c}{R[(BSN, 'ap')]}:{c}{R[(BSN, 'other_liab')]})",
           bold=True, border=TOP)
r += 1
put(bs, r, 1, "Equity", bold=True, fill=FILL_SUB); r += 1
r = bs_row(r, "  Share capital (historical rate)", "apic", stmt="EQ")
ni_row = R[(IS, "net_income")]
r = bs_row(r, "  Retained earnings (opening at historical rate + cumulative net profit)", "re",
           lambda p, c: (f'=SUMIFS({D["I"]},{D["A"]},"EQ",{D["D"]},"re",{D["C"]},"{FIRST}")'
                         f"+SUM({q(IS)}!$C${ni_row}:{c}${ni_row})"))
r = bs_row(r, "  Cumulative translation adjustment (CTA, BD03)", "cta",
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
    r = bs_row(r, f"  {e}: assets - liabilities - equity - current-month net profit ({CCY[e]})", f"tie_{e}", tie,
               fill=FILL_CHK)
for e in ENTS:
    def bank_tie(p, c, e=e):
        return (f'=ROUND({nat("BS", e, f"{c}$5", "cash")}-SUMIFS({BN["H"]},{BN["A"]},"{e}",{BN["B"]},{c}$5),0)')
    r = bs_row(r, f"  {e}: GL cash - bank positions ({CCY[e]}, whole units; foreign-currency accounts at spot)",
               f"bank_{e}", bank_tie,
               fill=FILL_CHK)
bs.freeze_panes = "C6"

# ======================================================================== Cash Flow
CFN = "Cash Flow"
cfs = sheet(CFN, f"Cash Flow - consolidated, indirect method ({CUR})", [58, 10] + [13] * 12 + [15])
month_header(cfs, 4, [FYL])
put(cfs, 3, 1, "Movements per entity in native currency from balance-sheet changes, translated at the monthly average "
               "rate. July cannot be analysed by line: no opening balance sheet was supplied. Cash includes the LC "
               "margin (restricted) and the USD ERQ account (IAS 7).", F_KEY)
CF_TERMS = {"d_ar": [(-1, "BS", "ar")], "d_inventory": [(-1, "BS", "inventory")], "d_ait": [(-1, "BS", "ait")],
            "d_prepaid": [(-1, "BS", "prepaid")],
            "d_payables": [(1, "BS", "ap"), (1, "BS", "lc"), (1, "BS", "ic_pay"), (-1, "BS", "ic_rec")],
            "d_accrued": [(1, "BS", "accrued")], "d_vat": [(1, "BS", "vat")], "d_tax": [(1, "BS", "tax_prov")],
            "d_wppf": [(1, "BS", "wppf_pay")], "d_other_liab": [(1, "BS", "other_liab")],
            "capex": [(-1, "BS", "ppe"), (-1, "pl", "da")], "d_other_assets": [(-1, "BS", "other_assets")],
            "d_debt_st": [(1, "BS", "debt_st")], "d_debt_lt": [(1, "BS", "debt_lt")], "d_equity": [(1, "EQ", "apic")]}


def cf_formula(key, c, pc):
    parts = []
    for e in ENTS:
        t = []
        for sg, st, ln in CF_TERMS[key]:
            x = nat("PL", e, f"{c}$5", ln) if st == "pl" else f"({nat(st, e, f'{c}$5', ln)}-{nat(st, e, f'{pc}$5', ln)})"
            t.append(("+" if sg > 0 else "-") + x)
        parts.append(f"({''.join(t)})*{rate(e, f'{c}$5')}")
    return "=" + "+".join(parts)


def cf_line(r, key, label):
    put(cfs, r, 1, label)
    put(cfs, r, 2, key, F_KEY)
    for i, p in enumerate(P):
        c = MCOL[p]
        if i == 0:
            continue
        if key in ("net_income", "da"):
            put(cfs, r, c, f"={q(IS)}!{L(c)}{R[(IS, key)]}", F_LINK, NUM)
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


r = 7
put(cfs, r, 1, "Operating activities", bold=True, fill=FILL_SUB); r += 1
for key, lbl in (("net_income", "Net profit"), ("da", "Depreciation"), ("d_ar", "(Increase)/decrease in receivables"),
                 ("d_inventory", "(Increase)/decrease in inventories"), ("d_ait", "(Increase)/decrease in advance income tax"),
                 ("d_prepaid", "(Increase)/decrease in advances & prepayments"),
                 ("d_payables", "Increase/(decrease) in payables incl. LC (net of intercompany)"),
                 ("d_accrued", "Increase/(decrease) in accrued expenses"), ("d_vat", "Increase/(decrease) in VAT payable"),
                 ("d_tax", "Increase/(decrease) in income tax provision"), ("d_wppf", "Increase/(decrease) in WPPF payable"),
                 ("d_other_liab", "Increase/(decrease) in other liabilities")):
    r = cf_line(r, key, "  " + lbl)
r = cf_calc(r, "operating", "Net cash from operating activities",
            lambda p, c: f"=SUM({c}{R[(CFN, 'net_income')]}:{c}{R[(CFN, 'd_other_liab')]})", bold=True)
put(cfs, r, 1, "Investing activities", bold=True, fill=FILL_SUB); r += 1
r = cf_line(r, "capex", "  Capital expenditure (change in PP&E + depreciation)")
r = cf_line(r, "d_other_assets", "  Other long-term assets")
r = cf_calc(r, "investing", "Net cash from investing activities",
            lambda p, c: f"={c}{R[(CFN, 'capex')]}+{c}{R[(CFN, 'd_other_assets')]}", bold=True)
put(cfs, r, 1, "Financing activities", bold=True, fill=FILL_SUB); r += 1
r = cf_line(r, "d_debt_st", "  Cash credit drawn / (repaid)")
r = cf_line(r, "d_debt_lt", "  Term loan repaid")
r = cf_line(r, "d_equity", "  Share capital issued")
r = cf_calc(r, "financing", "Net cash from financing activities",
            lambda p, c: f"=SUM({c}{R[(CFN, 'd_debt_st')]}:{c}{R[(CFN, 'd_equity')]})", bold=True)
r += 1
put(cfs, r, 1, "Effect of exchange-rate changes on cash (BD03)")
for p in P[1:]:
    c, pc = L(MCOL[p]), L(MCOL[p] - 1)
    put(cfs, r, MCOL[p], "=" + "+".join(
        f"({nat('BS', e, f'{c}$5', 'cash')}*{rate(e, f'{c}$5', 'spot')}-{nat('BS', e, f'{pc}$5', 'cash')}*"
        f"{rate(e, f'{pc}$5', 'spot')}-({nat('BS', e, f'{c}$5', 'cash')}-{nat('BS', e, f'{pc}$5', 'cash')})*"
        f"{rate(e, f'{c}$5')})" for e in ENTS if CCY[e] != CUR), F_CALC, NUM)
put(cfs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(CFN, "fx")] = r; r += 1
put(cfs, r, 1, "July movement (no opening balance sheet; not analysed by line)")
put(cfs, r, 3, f"={q(BSN)}!C{R[(BSN, 'cash')]}-OPENCASH", F_CALC, NUM)
put(cfs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
R[(CFN, "first")] = r; r += 1
r = cf_calc(r, "net_change", "Net change in cash",
            lambda p, c: (f"={c}{R[(CFN, 'operating')]}+{c}{R[(CFN, 'investing')]}+{c}{R[(CFN, 'financing')]}"
                          f"+{c}{R[(CFN, 'fx')]}+{c}{R[(CFN, 'first')]}"), bold=True)
put(cfs, r, 1, "Beginning cash")
put(cfs, r, 3, "=OPENCASH", F_CALC, NUM)
for p in P[1:]:
    c = MCOL[p]
    put(cfs, r, c, f"={L(c - 1)}{r + 1}", F_CALC, NUM)
put(cfs, r, 15, f"=C{r}", F_CALC, NUM)
R[(CFN, "begin")] = r; r += 1
r = cf_calc(r, "end_calc", "Ending cash (computed)", lambda p, c: f"={c}{R[(CFN, 'begin')]}+{c}{R[(CFN, 'net_change')]}",
            bold=True, fy=lambda rr: f"=O{R[(CFN, 'begin')]}+O{R[(CFN, 'net_change')]}")
r = cf_calc(r, "end_bs", "Ending cash per Balance Sheet", lambda p, c: f"={q(BSN)}!{c}{R[(BSN, 'cash')]}",
            fy=lambda rr: f"=N{rr}")
for p in P:
    cfs.cell(row=r - 1, column=MCOL[p]).font = F_LINK
r = cf_calc(r, "tie", "Tie-out variance (computed - Balance Sheet)",
            lambda p, c: f"=ROUND({c}{R[(CFN, 'end_calc')]}-{c}{R[(CFN, 'end_bs')]},2)", bold=True, fill=FILL_CHK,
            fy=lambda rr: f"=ROUND(O{R[(CFN, 'end_calc')]}-O{R[(CFN, 'end_bs')]},2)")
r += 1
r = cf_calc(r, "fcf", "Free cash flow (operating + investing)",
            lambda p, c: f"={c}{R[(CFN, 'operating')]}+{c}{R[(CFN, 'investing')]}", bold=True)
cfs.freeze_panes = "C6"

# IC table on the FX tab
r = FX_LAST + 3
put(fxs, r, 1, f"Intercompany eliminations ({CUR})", bold=True, fill=FILL_SUB); r += 1
header(fxs, r, ["Period", "IC income eliminated", "IC P&L residual", "IC payable eliminated", "Goods in transit left"])
r += 1
for p in P:
    c = L(MCOL[p])
    put(fxs, r, 1, p)
    put(fxs, r, 2, f"={q(IS)}!{c}{R[(IS, 'ic_elim')]}", F_LINK, NUM)
    put(fxs, r, 3, f"={q(IS)}!{c}{R[(IS, 'ic')]}", F_LINK, NUM)
    put(fxs, r, 4, f"={q(BSN)}!{c}{R[(BSN, 'ic_pay')]}", F_LINK, NUM)
    put(fxs, r, 5, f"={q(BSN)}!{c}{R[(BSN, 'git')]}", F_LINK, NUM)
    r += 1
put(fxs, r, 1, "Pairs eliminated: BD01 'Sales - Intercompany (BD02 Distribution)' <-> BD02 'Purchases - Intercompany "
               "(BD01)'; BD01 'Intercompany Shared Services Income (BD03)' <-> BD03 'Intercompany Shared Services Fee "
               "(BD01)'. Balance: BD01's receivable eliminated against the payable BD02 booked; in June BD02 had not "
               "booked goods BD01 had invoiced (goods in transit): the difference is left in assets and as a P&L "
               "residual, offset by BD02's higher cost of sales because its stock count excludes the same goods "
               "(disclosed; see Judgment Log).", wrap=True)
fxs.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
fxs.row_dimensions[r].height = 66

# ======================================================================== Statutory & Tax (Bangladesh)
ST = "Statutory & Tax (BD)"
stt = sheet(ST, f"Statutory & Tax (Bangladesh) - WPPF, minimum tax, VAT, AIT, FX ({FYL}, income year "
                f"{META['income_year']}, assessment year {META['assessment_year']})", [62, 16, 16, 16, 60])
r = 4
put(stt, r, 1, "Rates and thresholds (inputs from config/bangladesh-tax-tables.json, verified "
               f"{META['tax_table_verified']}; review estimates - not a tax provision or filing position)", bold=True,
    fill=FILL_SUB); r += 1
header(stt, r, ["Input", "Value", "", "", "Source"]); r += 1
TR = m["tax_rates"]
st01 = m["statutory"]
inputs = [("WPPFRate", "WPPF rate (share of net profit)", TR["wppf"], PCT, f"{TR['wppf_id']} (Labour Act 2006 s.234)"),
          ("WPPFCapital", "WPPF applies if paid-up capital at least (BDT)", None, NUM, f"{TR['wppf_id']} (s.232(1))"),
          ("WPPFFixed", "... or fixed assets at least (BDT)", None, NUM, f"{TR['wppf_id']} (s.232(1))"),
          ("CorpRate", "Corporate tax rate, non-listed company (not cashless)", TR["corp"], PCT, ", ".join(TR["corp_ids"])),
          ("TurnoverRate", "Minimum (turnover) tax, share of gross receipts", TR["turnover"], PCT,
           f"{TR['turnover_id']} (ITA 2023 s.163)"),
          ("VatArrearsTrigger", "VAT arrears flag: balance above this multiple of the Jul-Dec average", 2, "0.0",
           "review threshold (about two months of net VAT outstanding)"),
          ("StressLow", "Taka stress: USD up by", 0.05, PCT, "scripts/treasury/fx_exposure.py convention (5% / 10%)"),
          ("StressHigh", "Taka stress: USD up by", 0.10, PCT, "scripts/treasury/fx_exposure.py convention (5% / 10%)"),
          ("RepatMonths", "Export proceeds to be repatriated within (months)", m["repatriation_months"], "0",
           "config/bd-fx-rules.json export_repatriation (FEPD-1 Circular No. 26)")]
tt = json.load(open(os.path.join(PROJECT, "config", "bangladesh-tax-tables.json"), encoding="utf-8"))
wv = next(e_ for e_ in tt["entries"] if e_["id"] == TR["wppf_id"])["value"]
for nm_, lab_, v_, fmt_, src_ in inputs:
    if nm_ == "WPPFCapital":
        v_ = wv["applies_if_paid_up_capital_at_least"]
    if nm_ == "WPPFFixed":
        v_ = wv["applies_if_fixed_assets_at_least"]
    put(stt, r, 1, lab_)
    put(stt, r, 2, v_, F_IN, fmt_)
    put(stt, r, 5, src_, wrap=True)
    name_cell(nm_, stt, f"B{r}")
    r += 1
r += 1
put(stt, r, 1, f"WPPF and income tax by entity ({FYL}, entity currency)", bold=True, fill=FILL_SUB); r += 1
TESTED = [e for e in ENTS if st01[e]["tested"]]
header(stt, r, ["Test"] + TESTED + [""] * (3 - len(TESTED)) + ["How"]); r += 1
SR = {}


def fy_pl(e, line, col="E"):
    return f'SUMIFS({D[col]},{D["A"]},"PL",{D["B"]},"{e}",{D["D"]},"{line}")'


def st_row(key, label, f, fmt=NUM, how=""):
    global r
    put(stt, r, 1, label)
    for j, e in enumerate(TESTED, start=2):
        put(stt, r, j, f(e, L(j)), F_CALC, fmt)
    put(stt, r, 5, how, wrap=True)
    SR[key] = r
    r += 1


st_row("cap", "Paid-up capital, 30 Jun", lambda e, c: f'=SUMIFS({D["E"]},{D["A"]},"EQ",{D["B"]},"{e}",{D["C"]},"{LAST}",'
                                                       f'{D["D"]},"apic")', how="Share capital per ledger")
st_row("fixed", "Fixed assets (PP&E net), 30 Jun", lambda e, c: "=" + nat("BS", e, f'"{LAST}"', "ppe"))
st_row("applies", "WPPF applies?", lambda e, c: f'=IF(OR({c}{SR["cap"]}>=WPPFCapital,{c}{SR["fixed"]}>=WPPFFixed),"Yes","No")',
       None, "Either threshold is enough")
st_row("pbt", "Profit before WPPF and tax", lambda e, c: (f'=SUMIFS({D["J"]},{D["A"]},"PL",{D["B"]},"{e}")+{fy_pl(e, "tax")}'
                                                         f'+{fy_pl(e, "wppf")}'), how="Net profit + tax + WPPF booked")
st_row("wppf_exp", "WPPF at 5% of profit", lambda e, c: f'=IF({c}{SR["applies"]}="Yes",MAX(0,{c}{SR["pbt"]})*WPPFRate,0)')
st_row("wppf_bk", "WPPF booked", lambda e, c: "=" + fy_pl(e, "wppf"))
st_row("wppf_sf", "WPPF not provided (shortfall)", lambda e, c: f'={c}{SR["wppf_exp"]}-{c}{SR["wppf_bk"]}',
       how="Positive = provision missing")
st_row("gross", "Gross receipts (sales incl. intercompany, plus other income)",
       lambda e, c: (f'={fy_pl(e, "rev_dom")}+{fy_pl(e, "rev_exp")}+{fy_pl(e, "int_inc")}+{fy_pl(e, "other_inc")}'
                     f'+SUMIFS({D["E"]},{D["A"]},"ICG",{D["B"]},"{e}")'), how="Planning estimate of s.163 gross receipts")
st_row("taxable", "Profit after WPPF (estimate of taxable profit)",
       lambda e, c: f'={c}{SR["pbt"]}-MAX({c}{SR["wppf_exp"]},{c}{SR["wppf_bk"]})',
       how="No disallowances or tax depreciation adjustments (review estimate)")
st_row("regular", "Regular tax at the corporate rate", lambda e, c: f'=MAX(0,{c}{SR["taxable"]})*CorpRate')
st_row("minimum", "Minimum (turnover) tax", lambda e, c: f'={c}{SR["gross"]}*TurnoverRate')
st_row("due", "Tax due (higher of the two)", lambda e, c: f'=MAX({c}{SR["regular"]},{c}{SR["minimum"]})')
st_row("tax_bk", "Income tax booked", lambda e, c: "=" + fy_pl(e, "tax"))
st_row("tax_sf", "Tax shortfall / (over-provision)", lambda e, c: f'={c}{SR["due"]}-{c}{SR["tax_bk"]}',
       how="Positive = under-provided; BD01's small over-provision is the tax effect of the missing WPPF")
st_row("etr", "Effective rate booked (tax / profit before WPPF and tax)",
       lambda e, c: f'=IFERROR({c}{SR["tax_bk"]}/{c}{SR["pbt"]},0)', PCT)
st_row("adj", "Effect on net profit if booked (-WPPF shortfall - tax shortfall)",
       lambda e, c: f'=-{c}{SR["wppf_sf"]}-{c}{SR["tax_sf"]}', how="Pro forma only: the review does not book it")
for e in ENTS:
    if not st01[e]["tested"]:
        put(stt, r, 1, f"{e}: not tested")
        put(stt, r, 5, st01[e]["why"], wrap=True)
        stt.row_dimensions[r].height = 44
        r += 1
put(stt, r, 1, "Group: reported net profit", bold=True)
put(stt, r, 2, f"={q(IS)}!{L(FYC)}{R[(IS, 'net_income')]}", F_LINK, NUM)
SR["ni"] = r; r += 1
put(stt, r, 1, "Group: pro forma net profit after the statutory adjustments (not booked)", bold=True)
put(stt, r, 2, f'=B{SR["ni"]}+SUM(B{SR["adj"]}:{L(1 + len(TESTED))}{SR["adj"]})', F_CALC, NUM, True)
SR["ni_pf"] = r; r += 2
put(stt, r, 1, "VAT payable - BD01 (Mushak 9.1 net VAT), month-end", bold=True, fill=FILL_SUB); r += 1
header(stt, r, ["Month", "VAT payable", "x Jul-Dec average", "", "Note"]); r += 1
v0 = r
for p in P:
    put(stt, r, 1, p)
    put(stt, r, 2, "=" + nat("BS", "BD01", f"A{r}", "vat"), F_CALC, NUM)
    r += 1
v1 = r - 1
for rr in range(v0, v1 + 1):
    put(stt, rr, 3, f"=B{rr}/AVERAGE($B${v0}:$B${v0 + 5})", F_CALC, '0.0"x"')
put(stt, v1, 5, "Arrears building from January: returns filed without paying the net VAT (company note); "
                "late-payment interest at 1% a month (VAT Act s.127, cited in the tax table)", wrap=True)
put(stt, r, 1, "VAT arrears flag (June multiple above the trigger)")
put(stt, r, 2, f'=IF(C{v1}>VatArrearsTrigger,"FLAG","ok")', F_CALC)
SR["vat_flag"] = r; SR["vat_jun"] = v1; r += 2
put(stt, r, 1, "Advance income tax (AIT) - BD01", bold=True, fill=FILL_SUB); r += 1
put(stt, r, 1, "AIT and TDS receivable, 30 Jun")
put(stt, r, 2, "=" + nat("BS", "BD01", f'"{LAST}"', "ait"), F_CALC, NUM); SR["ait"] = r; r += 1
put(stt, r, 1, f"{FYL} income tax booked")
put(stt, r, 2, "=" + fy_pl("BD01", "tax"), F_CALC, NUM); SR["ait_tax"] = r; r += 1
put(stt, r, 1, "AIT in excess of the year's tax (cash tied up until assessment / refund)", bold=True)
put(stt, r, 2, f"=B{SR['ait']}-B{SR['ait_tax']}", F_CALC, NUM, True); SR["ait_excess"] = r; r += 2
put(stt, r, 1, "USD exposure - BD01 LC payables and ERQ", bold=True, fill=FILL_SUB); r += 1
put(stt, r, 1, "LC payables, 30 Jun (BDT at spot)")
put(stt, r, 2, "=" + nat("BS", "BD01", f'"{LAST}"', "lc"), F_CALC, NUM); SR["lc"] = r; r += 1
put(stt, r, 1, "LC payables, 30 Jun (USD equivalent)")
put(stt, r, 2, f'=B{SR["lc"]}/SUMIFS({FXR["E"]},{FXR["A"]},"{LAST}",{FXR["B"]},"USD",{FXR["D"]},"spot")', F_CALC, NUM)
SR["lc_usd"] = r; r += 1
put(stt, r, 1, f"FX loss booked on LC payables, {FYL}")
put(stt, r, 2, "=-" + fy_pl("BD01", "fx"), F_CALC, NUM); SR["fx_loss"] = r; r += 1
for nm_ in ("StressLow", "StressHigh"):
    put(stt, r, 1, "Further loss if the US dollar rises by the stress % (on the 30 Jun LC payables)")
    put(stt, r, 2, f"=B{SR['lc']}*{nm_}", F_CALC, NUM)
    put(stt, r, 5, f"={nm_}", F_LINK, PCT)
    r += 1
erq = m["erq"]
if erq.get("account"):
    put(stt, r, 1, f"ERQ account ({erq['account']}), 30 Jun - USD")
    put(stt, r, 2, f'=SUMIFS({BN["F"]},{BN["C"]},"{erq["account"]}",{BN["B"]},"{LAST}")', F_CALC, NUM); r += 1
    put(stt, r, 1, "ERQ account, 30 Jun - BDT at spot (in cash; unrestricted)")
    put(stt, r, 2, f'=SUMIFS({BN["H"]},{BN["C"]},"{erq["account"]}",{BN["B"]},"{LAST}")', F_CALC, NUM)
    put(stt, r, 5, "Legitimate Export Retention Quota account (FEPD-1 Circular No. 26): explained, not an error", wrap=True)
    r += 2
put(stt, r, 1, "BD03 export receivable days vs the repatriation limit", bold=True, fill=FILL_SUB); r += 1
put(stt, r, 1, "BD03 export receivables, 30 Jun (USD) / June export sales x days per month")
put(stt, r, 2, f'={nat("BS", "BD03", chr(34) + LAST + chr(34), "ar")}/{nat("PL", "BD03", chr(34) + LAST + chr(34), "rev_exp")}'
               f"*DaysPerMonth", F_CALC, "0")
SR["bd03_dso"] = r; r += 1
put(stt, r, 1, "Repatriation limit (days)")
put(stt, r, 2, "=RepatMonths*DaysPerMonth", F_CALC, "0"); r += 1
put(stt, r, 1, "Within the limit?")
put(stt, r, 2, f'=IF(B{SR["bd03_dso"]}<=B{r - 1},"Yes","No")', F_CALC)
stt.freeze_panes = "A4"

# ======================================================================== Budget vs Actual (LFL)
BVA = "Budget vs Actual"
bva = sheet(BVA, "Budget vs Actual - like-for-like (BD01 + BD02 budgeted accounts, entity level; Original Budget)",
            [36, 10] + [13] * 12 + [15, 15, 15, 10])
month_header(bva, 4, ["FY actual", "FY budget", "FY variance", "Var %"])
put(bva, 3, 1, "Entity-level budgets (before eliminations), translated at actual average rates. BD03 has no budget; "
               "intercompany sales, below-operating lines and one-time items are unbudgeted.", F_KEY)
r = 7
CATS = [("revenue", "Revenue"), ("cogs", "Cost of sales (incl. intercompany purchases, plant depreciation)"),
        ("sm", "Selling & distribution"), ("ga", "General & administrative (incl. depreciation)")]
for cat, lbl in CATS:
    put(bva, r, 1, lbl, bold=True, fill=FILL_SUB); r += 1
    for kind, stmt in (("Actual", "BUDA"), ("Budget", "BUDB")):
        put(bva, r, 1, f"  {kind}")
        for p in P:
            put(bva, r, MCOL[p], "=" + sumifs(stmt, cat, f"{L(MCOL[p])}$5"), F_CALC, NUM)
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
        put(bva, r, 1, f"{e} {lbl.split(' (')[0]}")
        for j, stmt in ((3, "BUDA"), (4, "BUDB")):
            put(bva, r, j, f'=SUMIFS({D["I"]},{D["A"]},"{stmt}",{D["D"]},"{cat}",{D["B"]},"{e}")', F_CALC, NUM)
        put(bva, r, 5, f"=C{r}-D{r}", F_CALC, NUM)
        put(bva, r, 6, f"=IFERROR(C{r}/D{r}-1,0)", F_CALC, PCT)
        R[(BVA, f"{e}_{cat}")] = r
        r += 1
put(bva, r, 1, "BD02 revenue Feb-Jun 2026 (after Meghna Trade Links left)")
for j, stmt in ((3, "BUDA"), (4, "BUDB")):
    put(bva, r, j, "=" + "+".join(f'SUMIFS({D["I"]},{D["A"]},"{stmt}",{D["D"]},"revenue",{D["B"]},"BD02",{D["C"]},"{p}")'
                                  for p in m["h2"][1:]), F_CALC, NUM)
put(bva, r, 5, f"=C{r}-D{r}", F_CALC, NUM)
put(bva, r, 6, f"=IFERROR(C{r}/D{r}-1,0)", F_CALC, PCT)
R[(BVA, "bd02_feb_jun")] = r
r += 2
put(bva, r, 1, "Unbudgeted scope (actuals outside the comparison):", bold=True); r += 1
for e in m["no_budget_entities"]:
    put(bva, r, 1, f"{e}: no budget rows at all (cross-category gap)"); r += 1
for u in m["unbudgeted"]:
    put(bva, r, 1, u); r += 1
bva.freeze_panes = "C6"

# ======================================================================== Adjustments & Bridge
ADJ = "Adjustments & Bridge"
adj = sheet(ADJ, "Adjustments & Non-GAAP Bridge - reported net profit to Adjusted EBITDA", [60, 10] + [13] * 12 + [15])
month_header(adj, 4, [FYL])
r = 7
BRIDGE = [("net_income", "Net profit (reported)", 1), ("tax", "+ Income tax", 1), ("wppf", "+ WPPF", 1),
          ("int_exp", "+ Finance cost", 1), ("int_inc", "- Interest income", -1), ("fx", "- FX gain / + FX loss", -1),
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


r = adj_calc(r, "Equals: Operating profit (reported, incl. one-time items)", lambda c: f"=SUM({c}{first}:{c}{r - 1})", "ebit_b")
put(adj, r, 1, "  check vs Income Statement operating profit (must be 0)", fill=FILL_CHK)
for p in P:
    c = L(MCOL[p])
    put(adj, r, MCOL[p], f"=ROUND({c}{r - 1}-{q(IS)}!{c}{R[(IS, 'ebit')]},2)", F_CALC, NUM, fill=FILL_CHK)
r += 1
put(adj, r, 1, "+ Depreciation")
for p in P:
    c = L(MCOL[p])
    put(adj, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, 'da')]}", F_LINK, NUM)
put(adj, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
r = adj_calc(r, "Equals: EBITDA (reported)", lambda c: f"={c}{R[(ADJ, 'ebit_b')]}+{c}{r - 1}", "ebitda_b")
addb = r
for key, lbl in (("ot_wd", "+ Inventory write-down - expired stock (GL BD01 7210, One-Time = Y)"),
                 ("ot_vat", "+ VAT late-payment interest & penalty (GL BD01 7220, One-Time = Y)"),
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
header(adj, r, ["Item", "Entity", "Period", f"Amount ({CUR})", "Source / note", "Times in last 6 periods"]); r += 1
reg0, reg1 = r, r + len(m["one_time_items"]) - 1
for it in m["one_time_items"]:
    for j, v in enumerate([it["name"], it["entity"], it["period"]], start=1):
        put(adj, r, j, v)
    put(adj, r, 4, f'=SUMIFS({GL["E"]},{GL["A"]},B{r},{GL["B"]},C{r},{GL["C"]},"{it["account"]}")*' + rate(it["entity"], f"C{r}"),
        F_CALC, NUM)
    put(adj, r, 5, f"GL {it['entity']} {it['account']}, One-Time Item = Y: {it['note']}", wrap=True)
    put(adj, r, 6, f'=COUNTIFS($A${reg0}:$A${reg1},A{r},$B${reg0}:$B${reg1},B{r},$C${reg0}:$C${reg1},">="&TEXT(EDATE('
                   f'DATEVALUE(C{r}&"-01"),-LookbackMonths+1),"yyyy-mm"),$C${reg0}:$C${reg1},"<="&C{r})', F_CALC, NUM)
    adj.row_dimensions[r].height = 30
    r += 1
r += 1
put(adj, r, 1, "Not added back: the FX loss on LC payables is a recurring cost of importing on usance terms while the "
               "taka weakens, and the missing WPPF / minimum-tax amounts are statutory items (Statutory & Tax tab).",
    wrap=True)
adj.merge_cells(start_row=r, start_column=1, end_row=r, end_column=10)
adj.row_dimensions[r].height = 30
adj.freeze_panes = "C6"

# ======================================================================== Liquidity, Debt & Covenants
LIQ = "Liquidity & Covenants"
lq = sheet(LIQ, "Liquidity, Debt & Covenants", [62, 18, 16, 16, 48])
r = 4
put(lq, r, 1, "Facility register", bold=True, fill=FILL_SUB); r += 1
header(lq, r, ["Facility", f"Drawn, 30 Jun ({CUR})", "Limit", "Expiry / maturity", "Notes"]); r += 1
lc_ = L(MCOL[LAST])
put(lq, r, 1, "BD01 cash credit (hypothecation of stock) - Shimul Bank PLC")
put(lq, r, 2, f"={q(BSN)}!{lc_}{R[(BSN, 'debt_st')]}", F_LINK, NUM)
put(lq, r, 3, "Not supplied")
put(lq, r, 4, "Not supplied")
put(lq, r, 5, f"First drawn {MON[m['debt_draws'][0][0]]} {m['debt_draws'][0][0][:4]}; treated as repayable within 12 months",
    wrap=True)
fac = r; r += 1
put(lq, r, 1, "BD01 term loan - Bakul Commercial Bank PLC")
put(lq, r, 2, f"={q(BSN)}!{lc_}{R[(BSN, 'debt_lt')]}", F_LINK, NUM)
put(lq, r, 3, "Not supplied")
put(lq, r, 4, "Not supplied")
put(lq, r, 5, "Amortising monthly per the ledger", wrap=True)
r += 2
put(lq, r, 1, "Covenant tests", bold=True, fill=FILL_SUB); r += 1
put(lq, r, 1, "No covenant definitions, limits or compliance certificates were supplied (no 08_Debt_Covenants tab): "
              "headroom not testable. Provide the sanction letters next cycle.", wrap=True)
lq.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5); lq.row_dimensions[r].height = 30; r += 2
put(lq, r, 1, f"Liquidity ({CUR})", bold=True, fill=FILL_SUB); r += 1
cfr = lambda k: R[(CFN, k)]  # noqa: E731
items = [("Cash & bank, 30 Jun", f"={q(BSN)}!{lc_}{R[(BSN, 'cash')]}"),
         ("less restricted cash (LC margin)", f"=-{q(BSN)}!{lc_}{R[(BSN, 'restricted')]}"),
         ("Unrestricted cash, 30 Jun", "SUM2"),
         ("Undrawn committed facilities", "Not supplied"),
         ("Operating cash flow, Jan-Jun 2026", f"=SUM({q(CFN)}!I{cfr('operating')}:N{cfr('operating')})"),
         ("Financing inflows, Jan-Jun 2026", f"=SUM({q(CFN)}!I{cfr('financing')}:N{cfr('financing')})"),
         ("Change in cash, Jan-Jun 2026", f"={q(BSN)}!N{R[(BSN, 'cash')]}-{q(BSN)}!H{R[(BSN, 'cash')]}"),
         ("Free cash flow, Q4 (Apr-Jun) monthly average", f"=AVERAGE({q(CFN)}!L{cfr('fcf')}:N{cfr('fcf')})"),
         ("Free cash flow, Aug-Jun total", f"=SUM({q(CFN)}!D{cfr('fcf')}:N{cfr('fcf')})")]
for lbl, f in items:
    put(lq, r, 1, lbl)
    if f == "SUM2":
        f = f"=B{r - 2}+B{r - 1}"
    put(lq, r, 2, f, F_LINK if f and str(f).startswith("='") else F_CALC, NUM)
    R[(LIQ, lbl)] = r
    r += 1
put(lq, r, 1, "Runway (months) on Q4 average free cash flow", bold=True)
put(lq, r, 2, f'=IF(B{R[(LIQ, "Free cash flow, Q4 (Apr-Jun) monthly average")]}<0,B{R[(LIQ, "Unrestricted cash, 30 Jun")]}/'
              f'-B{R[(LIQ, "Free cash flow, Q4 (Apr-Jun) monthly average")]},"Not cash-consuming")', F_CALC, '0.0', True)
r += 2
put(lq, r, 1, "Going-concern indicators (factual; no conclusion is drawn)", bold=True, fill=FILL_SUB); r += 1
header(lq, r, ["Indicator", "Present?", "", "", "Evidence"]); r += 1
for name, present, ev in m["gc_indicators"]:
    put(lq, r, 1, name, wrap=True)
    put(lq, r, 2, "Not testable" if present is None else ("YES" if present else "No"))
    if present:
        lq.cell(row=r, column=2).fill = FILL_RED
    put(lq, r, 5, ev, wrap=True)
    lq.row_dimensions[r].height = 30
    r += 1

# ======================================================================== Constant Currency
CCN = "Constant Currency"
ccs = sheet(CCN, f"Constant Currency - {FYL} at {MON[FIRST]}-{FIRST[:4]} average rates", [44, 10] + [13] * 12 + [15])
month_header(ccs, 4, [FYL])
put(ccs, 3, 1, f"Constant = each entity's result translated at its {MON[FIRST]}-{FIRST[:4]} average rate (only BD03 is in "
               f"USD). No prior year was supplied, so growth is measured within the year. Largest monthly USD spot move: "
               f"{m['max_fx_move']:.1%} (no step change).", F_KEY)
r = 7
REVL, COSTE, COSTA = '{"rev_dom","rev_exp"}', '{"cogs","sm","rd","ga","ot_wd","ot_vat","ot_other"}', '{"cogs","sm","rd","ga"}'
for met, lbl in (("revenue", "Revenue"), ("ebitda", "EBITDA (reported)"), ("adj_ebitda", "Adjusted EBITDA"),
                 ("net_income", "Net profit")):
    put(ccs, r, 1, lbl, bold=True, fill=FILL_SUB); r += 1
    put(ccs, r, 1, "  Reported")
    for p in P:
        c = L(MCOL[p])
        put(ccs, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, met)]}", F_LINK, NUM)
    put(ccs, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM); r += 1
    put(ccs, r, 1, "  At constant currency")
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
put(ccs, r, 1, "Revenue growth Q4 (Apr-Jun) vs Q1 (Jul-Sep) - reported")
rr = R[(CCN, "revenue")]
put(ccs, r, 3, f"=SUM(L{rr}:N{rr})/SUM(C{rr}:E{rr})-1", F_CALC, PCT); r += 1
put(ccs, r, 1, "Revenue growth Q4 vs Q1 - constant currency")
put(ccs, r, 3, f"=SUM(L{rr + 1}:N{rr + 1})/SUM(C{rr + 1}:E{rr + 1})-1", F_CALC, PCT)
ccs.freeze_panes = "C6"

# ======================================================================== Revenue Drivers
RVN = "Revenue Drivers"
rv = sheet(RVN, "Revenue Drivers - streams, bookings bridge, concentration", [44, 10] + [13] * 12 + [15])
month_header(rv, 4, [FYL])
r = 7
put(rv, r, 1, "Recognised revenue by stream (from Income Statement)", bold=True, fill=FILL_SUB); r += 1
for k in ("rev_dom", "rev_exp", "revenue"):
    put(rv, r, 1, ist.cell(row=R[(IS, k)], column=1).value.strip(), bold=k == "revenue")
    for p in P:
        c = L(MCOL[p])
        put(rv, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, k)]}", F_LINK, NUM)
    put(rv, r, 15, f"=SUM(C{r}:N{r})", F_CALC, NUM)
    R[(RVN, k)] = r; r += 1
put(rv, r, 1, "  Export share of revenue")
for p in P + [None]:
    c = L(MCOL[p]) if p else "O"
    put(rv, r, MCOL[p] if p else 15, f"=IFERROR({c}{R[(RVN, 'rev_exp')]}/{c}{R[(RVN, 'revenue')]},0)", F_CALC, PCT)
R[(RVN, "exp_pct")] = r; r += 2
put(rv, r, 1, f"Bookings bridge (contract value, 04_Revenue_Bookings, {CUR} at monthly average; driver evidence - does "
              "not tie to recognised revenue)", bold=True, fill=FILL_SUB); r += 1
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
header(rv, r, ["Customer", "Entity", "Gross bookings", "Share"]); r += 1
tot = r + len(m["top_customers"])
put(rv, tot, 1, "Total FY gross bookings (all customers)")
put(rv, tot, 3, f'=SUMIF({BK["L"]},">0")', F_CALC, NUM)
for name, v in m["top_customers"]:
    put(rv, r, 1, name)
    put(rv, r, 2, m["cust_entity"][name])
    put(rv, r, 3, f'=SUMIFS({BK["L"]},{BK["D"]},A{r},{BK["L"]},">0")', F_CALC, NUM)
    put(rv, r, 4, f"=C{r}/$C${tot}", F_CALC, PCT)
    R[(RVN, f"top_{name}")] = r
    r += 1
R[(RVN, "top_first")] = tot - len(m["top_customers"])
r = tot + 1
put(rv, r, 1, "Top-5 share")
put(rv, r, 4, f"=SUM(D{tot - len(m['top_customers'])}:D{tot - 1})", F_CALC, PCT)
r += 2
put(rv, r, 1, "Churn and contraction events", bold=True, fill=FILL_SUB); r += 1
header(rv, r, ["Customer", "Entity", "Date", "Product", "Type", f"Amount ({CUR})"]); r += 1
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
hcs = sheet(HCN, "Headcount & Opex Detail (month-end, from 03_Headcount; cost from the GL)", [50, 10] + [13] * 12 + [15])
month_header(hcs, 4)
r = 7


def hc_f(p, key, e=None, dept=None):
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
    R[(HCN, f"heads_{e}")] = r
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
for key, lbl in (("hires", "Hires"), ("vol", "Voluntary departures"), ("invol", "Involuntary departures")):
    put(hcs, r, 1, f"  {lbl}")
    for p in P:
        put(hcs, r, MCOL[p], hc_f(p, key), F_CALC, NUM)
    R[(HCN, key)] = r
    r += 1
put(hcs, r, 1, "  FTE (month-end)")
for p in P:
    put(hcs, r, MCOL[p], hc_f(p, "fte"), F_CALC, '#,##0.0')
R[(HCN, "fte")] = r; r += 2
put(hcs, r, 1, f"People cost ({CUR}) - GL salary & wage accounts", bold=True, fill=FILL_SUB); r += 1
first = r
for e in ENTS:
    put(hcs, r, 1, f"  {e} GL salary & wage accounts")
    for p in P:
        c = f"{L(MCOL[p])}$5"
        put(hcs, r, MCOL[p], f'=SUMIFS({GL["E"]},{GL["A"]},"{e}",{GL["B"]},{c},{GL["F"]},TRUE)*{rate(e, c)}', F_CALC, NUM)
    r += 1
put(hcs, r, 1, "GL people cost", bold=True)
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=SUM({c}{first}:{c}{r - 1})", F_CALC, NUM, True, border=TOP)
gl_r = r; R[(HCN, "gl_people")] = r; r += 1
put(hcs, r, 1, "  of which in an Eid festival-bonus month (company note on the salary accounts)")
for p in P:
    c = f"{L(MCOL[p])}$5"
    put(hcs, r, MCOL[p], "=" + "+".join(f'SUMIFS({GL["E"]},{GL["A"]},"{e}",{GL["B"]},{c},{GL["F"]},TRUE,{GL["H"]},TRUE)*'
                                        f"{rate(e, c)}" for e in ENTS), F_CALC, NUM)
r += 1
put(hcs, r, 1, "Cost per FTE per month (GL people cost / roster FTE)", bold=True)
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=IFERROR({c}{gl_r}/{c}{R[(HCN, 'fte')]},0)", F_CALC, NUM, True)
R[(HCN, "cph")] = r; r += 1
put(hcs, r, 1, "  Roster fully-loaded cost (03_Headcount, for comparison)")
for p in P:
    put(hcs, r, MCOL[p], hc_f(p, "roster_cost"), F_CALC, NUM)
r += 1
put(hcs, r, 1, "  Roster / GL ratio (1.00 in normal months; lower in Eid months = festival bonus, explained)")
for p in P:
    c = L(MCOL[p])
    put(hcs, r, MCOL[p], f"=IFERROR({c}{r - 1}/{c}{gl_r},0)", F_CALC, '0.00"x"')
r += 2
put(hcs, r, 1, "Opex by function (from Income Statement)", bold=True, fill=FILL_SUB); r += 1
for k in ("sm", "ga", "da", "opex"):
    put(hcs, r, 1, ist.cell(row=R[(IS, k)], column=1).value.strip(), bold=k == "opex")
    for p in P:
        c = L(MCOL[p])
        put(hcs, r, MCOL[p], f"={q(IS)}!{c}{R[(IS, k)]}", F_LINK, NUM)
    r += 1
hcs.freeze_panes = "C6"

# ======================================================================== KPI Dashboard
KP = "KPI Dashboard"
kp = sheet(KP, "KPI Dashboard (all formulas)", [50, 10] + [13] * 12)
month_header(kp, 4)
r = 7
ISr = lambda k: R[(IS, k)]  # noqa: E731
BSr = lambda k: R[(BSN, k)]  # noqa: E731
rows_kpi = [
    (f"Revenue ({CUR})", lambda c, pc: f"={q(IS)}!{c}{ISr('revenue')}", NUM),
    ("Revenue growth MoM", lambda c, pc: f"={q(IS)}!{c}{ISr('revenue')}/{q(IS)}!{pc}{ISr('revenue')}-1" if pc else None, PCT),
    ("Revenue vs budget (LFL, BD01 + BD02)", lambda c, pc: f"={q(BVA)}!{c}{R[(BVA, 'revenue_var')]}", PCT),
    ("Gross margin % (before depreciation)", lambda c, pc: f"={q(IS)}!{c}{ISr('gm_pct')}", PCT),
    ("Adjusted EBITDA margin %", lambda c, pc: f"={q(IS)}!{c}{ISr('adj_ebitda_pct')}", PCT),
    ("Operating margin % (reported)", lambda c, pc: f"={q(IS)}!{c}{ISr('ebit')}/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("Selling & distribution % of revenue", lambda c, pc: f"={q(IS)}!{c}{ISr('sm')}/{q(IS)}!{c}{ISr('revenue')}", PCT),
    ("G&A % of revenue (incl. depreciation)",
     lambda c, pc: f"=({q(IS)}!{c}{ISr('ga')}+{q(IS)}!{c}{ISr('da')})/{q(IS)}!{c}{ISr('revenue')}", PCT),
    (f"Net profit ({CUR})", lambda c, pc: f"={q(IS)}!{c}{ISr('net_income')}", NUM),
    ("Headcount (month-end)", lambda c, pc: f"={q(HCN)}!{c}{R[(HCN, 'heads')]}", NUM),
    (f"Cost per FTE per month ({CUR})", lambda c, pc: f"={q(HCN)}!{c}{R[(HCN, 'cph')]}", NUM),
    (f"Cash ({CUR})", lambda c, pc: f"={q(BSN)}!{c}{BSr('cash')}", NUM),
    (f"Unrestricted cash ({CUR})", lambda c, pc: f"={q(BSN)}!{c}{BSr('unrestricted')}", NUM),
    (f"Borrowings: cash credit + term loan ({CUR})", lambda c, pc: f"={q(BSN)}!{c}{BSr('debt_st')}+{q(BSN)}!{c}{BSr('debt_lt')}", NUM),
    (f"Operating cash flow ({CUR})", lambda c, pc: f"={q(CFN)}!{c}{R[(CFN, 'operating')]}" if pc else None, NUM),
    (f"Free cash flow ({CUR})", lambda c, pc: f"={q(CFN)}!{c}{R[(CFN, 'fcf')]}" if pc else None, NUM),
    ("DSO (days, receivables / monthly revenue x days per month)",
     lambda c, pc: f"={q(BSN)}!{c}{BSr('ar')}/{q(IS)}!{c}{ISr('revenue')}*DaysPerMonth", '0.0'),
    ("DIO (days, inventories incl. goods in transit / monthly cost of sales)",
     lambda c, pc: f"=({q(BSN)}!{c}{BSr('inventory')}+{q(BSN)}!{c}{BSr('git')})/{q(IS)}!{c}{ISr('cogs')}*DaysPerMonth", '0.0'),
    ("DPO (days, trade + LC payables / monthly cost of sales)",
     lambda c, pc: f"=({q(BSN)}!{c}{BSr('ap')}+{q(BSN)}!{c}{BSr('lc')})/{q(IS)}!{c}{ISr('cogs')}*DaysPerMonth", '0.0'),
    (f"VAT payable, BD01 ({CUR})", lambda c, pc: f"={q(BSN)}!{c}{BSr('vat')}", NUM),
]
for lbl, f, fmt in rows_kpi:
    R[(KP, lbl)] = r
    put(kp, r, 1, lbl)
    for i, p in enumerate(P):
        c = L(MCOL[p])
        v = f(c, L(MCOL[P[i - 1]]) if i else None)
        put(kp, r, MCOL[p], v, F_CALC, fmt)
    r += 1
put(kp, r, 1, "Cash conversion cycle (days, DSO + DIO - DPO)")
for p in P:
    c = L(MCOL[p])
    put(kp, r, MCOL[p], f"={c}{r - 4}+{c}{r - 3}-{c}{r - 2}", F_CALC, '0.0')
R[(KP, "ccc")] = r
kp.freeze_panes = "C6"

# ======================================================================== Industry KPIs (manufacturing / distribution)
IK = "Industry KPIs"
ik = sheet(IK, "Industry KPIs - manufacturing / distribution pack", [54, 14, 14, 14, 14, 48])
r = 4
header(ik, r, ["KPI", "Q1 (Jul-Sep)", "Q2 (Oct-Dec)", "Q3 (Jan-Mar)", "Q4 (Apr-Jun)", "Definition / availability"]); r += 1
qc = {qn: L(QCOL[qn]) for qn in Q}
qe = {qn: L(MCOL[Q[qn][-1]]) for qn in Q}
qs = list(Q)
for lbl, fn, fmt, note in [
    ("Gross margin % (before depreciation)", lambda qn, pq: f"={q(IS)}!{qc[qn]}{ISr('gm_pct')}", PCT, ""),
    ("DIO at quarter-end (days)", lambda qn, pq: f"={q(KP)}!{qe[qn]}{R[(KP, 'DIO (days, inventories incl. goods in transit / monthly cost of sales)')]}",
     '0.0', "Inventories incl. goods in transit / month's cost of sales"),
    ("DSO at quarter-end (days)", lambda qn, pq: f"={q(KP)}!{qe[qn]}{R[(KP, 'DSO (days, receivables / monthly revenue x days per month)')]}",
     '0.0', ""),
    ("DPO at quarter-end (days)", lambda qn, pq: f"={q(KP)}!{qe[qn]}{R[(KP, 'DPO (days, trade + LC payables / monthly cost of sales)')]}",
     '0.0', ""),
    ("Cash conversion cycle at quarter-end (days)", lambda qn, pq: f"={q(KP)}!{qe[qn]}{R[(KP, 'ccc')]}", '0.0',
     "Red flag: lengthening > 10 days"),
    ("Inventory growth QoQ", lambda qn, pq: (f"={q(BSN)}!{qe[qn]}{BSr('inventory')}/{q(BSN)}!{qe[pq]}{BSr('inventory')}-1"
                                             if pq else None), PCT, "Red flag: faster than cost of sales for 2+ periods"),
    ("Cost of sales growth QoQ", lambda qn, pq: (f"={q(IS)}!{qc[qn]}{ISr('cogs')}/{q(IS)}!{qc[pq]}{ISr('cogs')}-1"
                                                 if pq else None), PCT, ""),
]:
    put(ik, r, 1, lbl)
    for j, qn in enumerate(qs):
        v = fn(qn, qs[j - 1] if j else None)
        put(ik, r, 2 + j, v, F_LINK if v else F_CALC, fmt)
    put(ik, r, 6, note, wrap=True)
    r += 1
for lbl, note in (("Capacity utilisation", "Not available - needs 09_Operational_KPIs (installed vs produced tonnes)"),
                  ("Scrap / yield", "Not available - needs production yield data"),
                  ("Price vs volume vs mix", "Not available - needs units by SKU"),
                  ("Input-cost pass-through", "Not available - needs raw-material price index; FX on imports shown on "
                                              "Statutory & Tax")):
    put(ik, r, 1, lbl)
    put(ik, r, 6, note, wrap=True)
    r += 1
put(ik, r, 1, "Customer churn events in FY (bookings)")
put(ik, r, 2, f'=COUNTIF({CHURN_TYPES},"Churn")', F_CALC, NUM)

# ======================================================================== Red Flags
RF = "Red Flags & Variance Log"
rf = sheet(RF, "Red Flags & Variance Log", [10, 18, 40, 24, 26, 18, 12, 12, 64])
S = m["storylines"]
ORDER = ["S1", "S2", "S3", "S4", "S5", "S6"]
COUNT_CELLS = []
r = 4
put(rf, r, 1, "Storylines (priority order: liquidity, statutory and data-integrity items ahead of performance - "
              "playbook section 10)", bold=True, fill=FILL_SUB); r += 1
header(rf, r, ["Rank", "Storyline", "Title", "", "", "", "Flags", "", "Headline"]); r += 1
for i, s in enumerate(ORDER, start=1):
    put(rf, r, 1, f"=ROW()-ROW($A${r - i})" if s != "S6" else "Appendix")
    put(rf, r, 2, f"{s} - {S[s]['kind']}")
    put(rf, r, 3, S[s]["title"], wrap=True)
    COUNT_CELLS.append((r, s))
    put(rf, r, 9, S[s]["headline"], wrap=True)
    rf.row_dimensions[r].height = 54
    r += 1
r += 1
header(rf, r, ["Period", "Scope", "Metric", "Value", "Threshold", "Trigger", "Storyline", "Status", "Note"]); r += 1
FL0 = r
for f in sorted(m["flags"], key=lambda f: (ORDER.index(f["storyline"]), f["period"])):
    for j, v in enumerate([f["period"], f["scope"], f["metric"], f["value"], f["threshold"], f["trigger"],
                           f["storyline"], "New (first cycle)", f["why"]], start=1):
        put(rf, r, j, v, wrap=j in (3, 9))
    r += 1
for rr_, s_ in COUNT_CELLS:
    put(rf, rr_, 7, f'=COUNTIF($G${FL0}:$G${max(FL0, r - 1)},"{s_}")', F_CALC, NUM)
r += 1
put(rf, r, 1, "Explained - NOT red flags (seasonal or legitimate; kept here so a reviewer sees why they were not flagged)",
    bold=True, fill=FILL_SUB); r += 1
header(rf, r, ["Period", "Scope", "Metric", "Value", "Threshold", "Trigger", "", "Status", "Why it is not a red flag"])
r += 1
for f in m["explained"]:
    for j, v in enumerate([f["period"], f["scope"], f["metric"], f["value"], f["threshold"], f["trigger"], "",
                           "Explained", f["why"]], start=1):
        put(rf, r, j, v, wrap=j in (3, 9))
    r += 1
put(rf, r, 1, "-")
put(rf, r, 2, "BD01")
put(rf, r, 3, "USD account in BD01's bank tab (profiler: mixed currencies)", wrap=True)
put(rf, r, 8, "Explained")
put(rf, r, 9, f"{m['erq']['account']}: Export Retention Quota account, legitimately held in USD; translated at month-end "
              "spot it ties to the GL every month (Bank tab, Balance Sheet tie-out rows).", wrap=True)
rf.freeze_panes = "A6"

# ======================================================================== Config, File log, Judgment log, Taxonomy
CF0 = "Config & Setup"
c0 = sheet(CF0, f"Config & Setup (Phase 0 - first confirmed {_date.fromisoformat(META['generated']):%d %b %Y}, first "
                "cycle)", [40, 96])
r = 4
for k, v in [("Reporting currency", f"{CUR} (ISO 4217; 'Tk' in prose), international digit grouping (12,500,000); "
                                    "crore shown only as a reading aid"),
             ("Fiscal year", f"July - June, the Bangladesh income year (Fiscal Year Start Month = "
                             f"{META['fy_start_month']}): {META['period_text']}; assessment year "
                             f"{META['assessment_year']}. Fiscal quarters: Q1 Jul-Sep, Q2 Oct-Dec, Q3 Jan-Mar, Q4 Apr-Jun"),
             ("Cadence", META["cadence"]),
             ("Accounting framework", "; ".join(f"{e}: {x['std']}" for e, x in m["entities"].items())
              + " (Financial Reporting Council; references/bangladesh/frameworks.md)"),
             ("Functional currencies", "; ".join(f"{e}: {x['ccy']}" for e, x in m["entities"].items())
              + " (BD03 is an EPZ unit keeping USD books)"),
             ("Consolidation method", "All entities 100% owned, full consolidation; current-rate translation for "
                                      "BD03; intercompany eliminated (BD01 -> BD02 goods; BD03 -> BD01 shared services). "
                                      "No NCI, equity-method, acquired or disposed entities."),
             ("KPI pack", "Manufacturing / distribution (Industry KPIs tab)"),
             ("Thresholds", "Defaults per red-flag-thresholds.md: revenue vs budget 10%, opex category 15%, GM 2 pts "
                            "MoM / 3 pts QoQ, headcount 5% MoM / 10% dept QoQ, runway 12 months, DSO 15% / DIO 20% vs "
                            "trailing 3 months, concentration top-1 15% / top-5 40%, statistical 2 SD (12 backfilled "
                            "months; Eid months treated as seasonal)"),
             ("Bangladesh statutory tests", "WPPF 5% (Labour Act thresholds), corporate rate and minimum (turnover) "
                                            "tax, VAT arrears, AIT, LC payables FX: rates from "
                                            "config/bangladesh-tax-tables.json entries " + ", ".join(META["tax_entries"])
              + f" (verified {META['tax_table_verified']}); review estimates, not a tax provision or filing position"),
             ("Number & date format", "1,234,567 with negatives in parentheses; dates as 30 Jun 2026 in narrative"),
             ("Translation inputs", "06_FX_Rates (" + "; ".join(META["fx_source"]) + "): spot for balances, average for "
                                    f"P&L and cash flows; equity at {MON[FIRST]}-{FIRST[:4]} spot (historical-rate proxy)"),
             ("Liquidity definition", "Unrestricted cash excludes bank accounts flagged Restricted (LC margin); the USD "
                                      "ERQ account is unrestricted"),
             ("Presentation", "One-time items (One-Time Item = Y) inside reported operating profit as separate captions; "
                              "Adjusted EBITDA adds them back. WPPF shown above tax"),
             ("Debt & covenant register", "BD01 cash credit and term loan: limits, expiry and covenants not supplied "
                                          "(08_Debt_Covenants absent) - cash credit treated as repayable within 12 months"),
             ("Structural changes logged", "None (first cycle)")]:
    put(c0, r, 1, k, bold=True)
    put(c0, r, 2, v, wrap=True)
    c0.row_dimensions[r].height = 32
    r += 1

FL = "File Log & Lineage"
fl = sheet(FL, "File Log & Lineage", [56, 24, 12, 8, 64, 10])
header(fl, 4, ["Source", "Classified as", "Confidence", "Rows", "Fate", "Module"])
r = 5
for f in m["file_log"]:
    for j, v in enumerate([f["source"], f["category"], f["confidence"], f["rows"], f["fate"], "Intake"], start=1):
        put(fl, r, j, v, F_IN if j == 4 else F_CALC, wrap=j == 5)
    r += 1
r += 1
for line in [f"Inputs folder: {META['inputs_dir']}",
             "Input file(s): " + ", ".join(META["input_files"]) + " (one multi-tab workbook; never modified).",
             "Not provided (optional): 08_Debt_Covenants, 09_Operational_KPIs, 10_Adjustments_Events.",
             "Gaps: BD03 has no budget rows (genuine gap; listed as unbudgeted scope).",
             "Profiler checks: BD03 headcount dates ambiguous (parsed DD/MM, MEDIUM); BD01 bank tab mixes BDT and USD "
             "(ERQ account - explained); 3 bookings dated Jul-Aug 2026 (excluded); TB debits = credits PASS.",
             "Checkpoint: Data Validation Report written and presented; go-ahead per the engagement brief (see Judgment Log).",
             f"Data Validation Report: {META['period_label']}_Intake_Data_Validation_Report.xlsx (1_Validation folder).",
             f"Native-currency structural checks: {m['checks_summary']['total'] - len(m['checks_summary']['failed'])}"
             f"/{m['checks_summary']['total']} pass."]:
    put(fl, r, 1, line)
    r += 1

JL = "Assumptions & Judgment Log"
jl = sheet(JL, "Assumptions & Judgment Log", [10, 16, 44, 96, 34, 14])
header(jl, 4, ["Tier", "Area", "Item", "Treatment", "Status", "Module"])
INTAKE_AREAS = {"Triage", "Structural", "Locale", "Source conflict"}
r = 5
for j in m["jlog"]:
    mod = "Intake" if j["area"] in INTAKE_AREAS else ("Orchestrator" if j["area"] == "Process" else "Review")
    for k, v in enumerate([j["tier"], j["area"], j["item"], j["treatment"], j["status"], mod], start=1):
        put(jl, r, k, v, wrap=True)
    jl.row_dimensions[r].height = max(30, 15 * (len(j["treatment"]) // 90 + 1))
    r += 1

TX = "Taxonomy Map"
tx = sheet(TX, "Taxonomy Map - source accounts to review lines", [8, 8, 50, 14, 14, 14, 30, 10, 10])
header(tx, 4, ["Entity", "Account", "Account name", "Account type", "Department", "Review line", "Framework",
               "One-time", "Budgeted"])
r = 5
for a in m["acct_map"]:
    for k, v in enumerate([a["entity"], a["code"], a["name"], a["type"], a["dept"], a["line"], a["std"],
                           "Y" if a["one_time"] else "", "Y" if a["budgeted"] else ""], start=1):
        put(tx, r, k, v)
    r += 1

order = [CF0, FL, JL, TX, IS, BSN, CFN, FXN, ST, RVN, HCN, KP, RF, ADJ, LIQ, CCN, IK, BVA, "Data", "Bookings", "Roster",
         "GL Detail", "Bank"]
assert set(order) == set(wb.sheetnames), sorted(set(wb.sheetnames) ^ set(order))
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
