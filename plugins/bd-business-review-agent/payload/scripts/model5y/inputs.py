"""Input tabs of the 5-year model: Company, Opening BS, Assumptions, Tax, Valuation Inputs.

The same renderer draws them in the client's input file and inside the model, so the model's input tabs look
exactly like the file the client filled in. Hidden column A holds a key on every input row; read_inputs() reads the
file back by those keys (labels can be reworded freely).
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

import datetime as dt
import os
import sys

import openpyxl
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from core import write_years_header
from xl import (FILL_INPUT, FMT, LABEL_COL, MUTED, NAVY, NOTE_COL, NYEARS, OPEN_COL, Border, HAIR, dropdown, font,
                header_band, label, note_block, ok_flag_format, section, setup_sheet, style_value)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qa"))
import tax_tables  # noqa: E402

CATEGORIES = tax_tables.categories("corp_rate")
TOT_CATEGORIES = tax_tables.categories("turnover_tax_rate")
TAB_INPUT = "F2B705"

COMPANY = [
    ("engagement_id", "Engagement ID (output folder name)", "text", None, ""),
    ("client_name", "Company name", "text", None, ""),
    ("industry", "Industry model", "text", None, "Set by the template; do not change"),
    ("company_category", "Company category (sets the corporate tax rate)", "text", CATEGORIES,
     "Private limited company = non_listed_company. The Tax tab was pre-filled for this category: if you change it, "
     "ask the firm to refresh the Tax tab"),
    ("cashless", "All receipts and payments through bank transfers?", "text", ["Yes", "No"],
     "Yes = 2.5% lower corporate rate (general companies); needs evidence, otherwise No"),
    ("turnover_category", "Turnover tax category", "text", TOT_CATEGORIES,
     "Tax is the higher of regular tax and turnover tax on gross receipts; 'general' for most businesses"),
    ("wppf_applies", "Workers' Profit Participation Fund (WPPF) applies?", "text", ["Yes", "No"],
     "Bangladesh Labour Act 2006: 5% of net profit when paid-up capital or fixed assets exceed the thresholds"),
    ("currency", "Reporting currency", "text", ["BDT", "USD"], ""),
    ("framework", "Accounting framework", "text", ["IFRS", "IFRS for SMEs"], "IFRS as adopted by the FRC is the default"),
    ("first_fy", "First projected fiscal year (FY1)", "year", None,
     "Year in which FY1 ends: FY2028 = income year 1 July 2027 to 30 June 2028"),
    ("fy_end", "Fiscal year-end", "text", None, ""),
    ("fofi_type", "Forecast or projection", "text", ["Forecast", "Projection"],
     "Projection = includes hypothetical assumptions (e.g. stores not yet leased)"),
    ("scenario", "Scenario shown in the model", "text", ["Base", "Downside", "Upside"], "Switch here; the whole model follows"),
    ("days_in_year", "Days in a year (for working-capital days)", "count", None, ""),
    ("min_cash", "Minimum operating cash", "money", None, "The revolver is drawn to keep cash at this level"),
    ("revolver_limit", "Revolving credit facility limit", "money", None, ""),
    ("min_dscr", "Lender covenant: minimum debt service coverage", "ratio", None, "From the facility agreement"),
    ("max_debt_ebitda", "Lender covenant: maximum funded debt / EBITDA", "ratio", None, "From the facility agreement"),
    ("prepared_by", "Prepared by", "text", None, ""),
]

OPENING = [
    ("Assets", [("cash", "Cash"), ("ar", "Accounts receivable"), ("inventory", "Inventory"), ("prepaid", "Prepaid expenses")]),
    ("Liabilities", [("ap", "Accounts payable and accrued liabilities"), ("tax_payable", "Income taxes payable"),
                     ("wppf_payable", "Workers' Profit Participation Fund payable"),
                     ("deferred_tax", "Deferred tax liability (negative = asset)"),
                     ("term_loan", "Term loan"), ("revolver", "Revolving credit facility")]),
    ("Equity", [("share_capital", "Share capital"), ("retained_earnings", "Retained earnings")]),
]

COMMON_SECTIONS = [
    ("Working capital", [
        dict(key="dso_days", label="Receivable days (on revenue)", unit="days", fmt="num2"),
        dict(key="dio_days", label="Inventory days (on product cost), at year-end", unit="days", fmt="num2"),
        dict(key="dpo_days", label="Payable days (on product cost)", unit="days", fmt="num2"),
        dict(key="prepaid", label="Prepaid expenses at year-end", unit="CCY", fmt="money"),
        dict(key="tax_unpaid_pct", label="Share of the year's income tax still unpaid at year-end", unit="%", fmt="pct"),
    ]),
    ("Financing and distributions", [
        dict(key="term_draw", label="New term-loan borrowing", unit="CCY", fmt="money"),
        dict(key="term_repayment", label="Scheduled term-loan repayment", unit="CCY", fmt="money"),
        dict(key="term_rate", label="Term-loan interest rate", unit="%", fmt="pct2"),
        dict(key="revolver_rate", label="Revolver interest rate", unit="%", fmt="pct2"),
        dict(key="cash_rate", label="Interest earned on cash", unit="%", fmt="pct2"),
        dict(key="dividends", label="Dividends paid", unit="CCY", fmt="money"),
        dict(key="equity_issued", label="New shares issued", unit="CCY", fmt="money"),
    ]),
]

TAX_ROWS = [
    ("corp_rate", "Corporate income-tax rate (company category, after any cashless reduction)", "pct2"),
    ("tot_rate", "Turnover tax rate on gross receipts (tax is the higher of regular and turnover tax)", "pct2"),
    ("wppf_rate", "Workers' Profit Participation Fund rate (0 if not applicable)", "pct2"),
    ("exempt_share", "Share of income exempt from tax (relieves regular and turnover tax alike)", "pct"),
    ("first_year_factor", "Tax depreciation in the first year of use (1.00 = full Third Schedule rate)", "num2"),
]

VALUATION = [
    ("WACC build-up (CAPM)", [
        ("risk_free", "Risk-free rate (10-year Bangladesh Government Treasury Bond)", "pct2"),
        ("equity_risk_premium", "Equity risk premium", "pct2"),
        ("beta", "Beta (relative risk vs market)", "num2"),
        ("size_premium", "Size premium", "pct2"),
        ("csrp", "Company-specific risk premium", "pct2"),
        ("kd_pretax", "Pre-tax cost of debt", "pct2"),
        ("debt_weight", "Debt weight in capital structure", "pct"),
    ]),
    ("Valuation settings", [
        ("valuation_date", "Valuation date (= opening balance sheet date)", "date"),
        ("terminal_growth", "Long-term growth rate (terminal)", "pct2"),
        ("wacc_step", "Range: WACC plus / minus", "pct2"),
        ("mid_year", "Mid-year discounting?", "text"),
        ("sustaining_capex", "Sustaining capex per year (maintainable business)", "money"),
        ("sustaining_class", "Third Schedule class of sustaining capex", "text"),
        ("private_discount", "Private-company discount on public multiples", "pct"),
        ("redundant_assets", "Redundant (non-operating) assets", "money"),
        ("weight_dcf", "Weight: discounted cash flow", "pct"),
        ("weight_ccf", "Weight: capitalized cash flow", "pct"),
        ("weight_market", "Weight: market multiples", "pct"),
        ("report_level", "Scope of work the valuer intends (IVS 101)", "text"),
    ]),
]
N_COMPS = 8


def common_sections(spec):
    """Working-capital and financing drivers; inventory only for industries that hold stock."""
    wc = [dv for dv in COMMON_SECTIONS[0][1] if dv["key"] != "dio_days" or getattr(spec, "HAS_INVENTORY", True)]
    labels = {"dso_days": f"Receivable days (on {getattr(spec, 'AR_LABEL', 'revenue')})",
              "dio_days": f"Inventory days (on {getattr(spec, 'INV_LABEL', 'product cost')}), at year-end",
              "dpo_days": f"Payable days (on {getattr(spec, 'AP_LABEL', 'product cost')})"}
    wc = [dict(dv, label=labels.get(dv["key"], dv["label"])) for dv in wc]
    return [(COMMON_SECTIONS[0][0], wc), COMMON_SECTIONS[1]]


def opening_items(spec):
    out = []
    for sec, items in OPENING:
        items = [it for it in items if it[0] != "inventory" or getattr(spec, "HAS_INVENTORY", True)]
        if sec == "Assets" and getattr(spec, "HAS_LAND", False):
            items = items + [("land", "Land (at cost, not depreciated)")]
        if sec == "Assets" and getattr(spec, "HAS_ASSIST", False):
            items = items + [("other_recv", "Government grants receivable")]
        for key, label, side in getattr(spec, "OPENING_EXTRA", []):
            if (side == "asset" and sec == "Assets") or (side == "liability" and sec == "Liabilities"):
                items = items[:1] + [(key, label)] + items[1:] if side == "liability" else items + [(key, label)]
        out.append((sec, items))
    return out


def valuation_items(spec):
    methods = getattr(spec, "METHODS", ("dcf", "ccf", "market"))
    out = []
    for sec, items in VALUATION:
        keep = [it for it in items if not (it[0] == "weight_ccf" and "ccf" not in methods)
                and not (it[0] == "sustaining_class" and "ccf" not in methods)]
        if sec == "Valuation settings":
            keep = keep[:2] + list(getattr(spec, "VALUATION_EXTRA", [])) + keep[2:]
        out.append((sec, keep))
    return out


def keycell(ws, row, key):
    c = ws.cell(row, 1, key)
    c.font = font(MUTED, size=7)


def input_cell(ws, row, col, value, fmt):
    c = ws.cell(row, col, value)
    style_value(c, fmt, "input")
    if fmt in ("text", "date"):
        c.alignment = Alignment(horizontal="left")
    return c


def hide_keys(ws):
    ws.column_dimensions["A"].hidden = True


def unit_text(u, ccy):
    return u.replace("CCY", ccy) if u else u


# ---------------------------------------------------------------------------------------------- tabs
def render_company(ctx, wb, v, spec):
    ws = wb.create_sheet("Company")
    setup_sheet(ws, "Company and model settings", "Inputs. Blue cells on yellow are the only typed values in the model.",
                v["company"].get("client_name", ""), TAB_INPUT,
                widths={"B": 52, "C": 6, "D": 22, "E": 8, "F": 8, "G": 8, "H": 8, "I": 8, "J": 2, "K": 70})
    header_band(ws, 5, ["Setting", "", "Value"])
    header_band(ws, 5, ["Notes"], first_col=NOTE_COL)
    r = 6
    for key, text, fmt, options, note in list(COMPANY) + list(getattr(spec, "COMPANY_EXTRA", [])):
        keycell(ws, r, key)
        label(ws, r, text, "", note=note)
        val = v["company"].get(key)
        if key == "industry":
            val = spec.NAME
        input_cell(ws, r, OPEN_COL, val, fmt)
        if options:
            dropdown(ws, f"D{r}", options)
        ctx.set_scalar(key, ws, r, OPEN_COL)
        r += 1
    r += 1
    ws.cell(r, LABEL_COL, "Fiscal years in the model").font = font(MUTED, size=9)
    for i in range(1, NYEARS + 1):
        ctx.cell_formula(ws, r, OPEN_COL + i, (lambda: ctx.s("first_fy")) if i == 1 else
                         (lambda i=i, r=r: f"{get_column_letter(OPEN_COL + i - 1)}{r}+1"), "year")
        ctx.set_scalar(f"fy{i}", ws, r, OPEN_COL + i)
    r += 1
    ws.cell(r, LABEL_COL, "Scenario number used by the formulas").font = font(MUTED, size=9)
    ctx.cell_formula(ws, r, OPEN_COL, lambda: f'MATCH({ctx.s("scenario")},{{"Base","Downside","Upside"}},0)', "count")
    ctx.set_scalar("scenario_no", ws, r, OPEN_COL)
    hide_keys(ws)
    ws.freeze_panes = "B6"
    return ws


def render_opening(ctx, wb, v, spec):
    ws = wb.create_sheet("Opening BS")
    ccy = v["company"].get("currency", "BDT")
    setup_sheet(ws, "Opening balance sheet", "Inputs: closing balance sheet at the valuation date (start of FY1), from the "
                "client's financial statements.", v["company"].get("client_name", ""), TAB_INPUT,
                widths={"B": 46, "C": 11, "D": 15, "E": 15, "F": 15, "G": 15, "H": 4, "I": 4, "J": 2, "K": 48})
    header_band(ws, 5, ["Line", "Unit", "Amount"])
    r = 6
    first_row = {}
    for sec, items in opening_items(spec):
        section(ws, r, sec, last_col=OPEN_COL)
        r += 1
        first_row[sec] = r
        for key, text in items:
            keycell(ws, r, "open:" + key)
            label(ws, r, text, ccy)
            input_cell(ws, r, OPEN_COL, v["opening"].get(key, None), "money")
            ctx.set_scalar("open:" + key, ws, r, OPEN_COL)
            r += 1
        if sec == "Assets":
            label(ws, r, "Property, plant and equipment (net book value, from the table below)", ccy)
            ctx.set_scalar("open:ppe", ws, r, OPEN_COL)
            ppe_row = r
            r += 1
        tot = r
        label(ws, r, f"Total {sec.lower()}", ccy, bold=True)
        ctx.set_scalar("open:total_" + sec.lower(), ws, r, OPEN_COL)
        ctx.cell_formula(ws, r, OPEN_COL, lambda a=first_row[sec], b=r - 1: f"SUM(D{a}:D{b})", "money", "total")
        r += 2
    label(ws, r, "Check: assets − liabilities − equity (must be zero)", ccy, bold=True)
    ctx.cell_formula(ws, r, OPEN_COL, lambda: f'{ctx.s("open:total_assets")}-{ctx.s("open:total_liabilities")}'
                     f'-{ctx.s("open:total_equity")}', "money")
    ctx.set_scalar("open:check", ws, r, OPEN_COL)
    ctx.cell_formula(ws, r, OPEN_COL + 1, lambda: f'IF(ABS({ctx.s("open:check")})<1,"OK","DOES NOT BALANCE")', "text")
    ok_flag_format(ws, f"E{r}")
    r += 2
    label(ws, r, "Business losses carried forward (tax; only losses of the last six income years)", ccy)
    keycell(ws, r, "open:loss_pool")
    input_cell(ws, r, OPEN_COL, v["opening"].get("loss_pool", 0), "money")
    ctx.set_scalar("open:loss_pool", ws, r, OPEN_COL)
    r += 1
    label(ws, r, "Excess turnover tax carried forward (set against future regular tax)", ccy)
    keycell(ws, r, "open:tot_credit")
    input_cell(ws, r, OPEN_COL, v["opening"].get("tot_credit", 0), "money")
    ctx.set_scalar("open:tot_credit", ws, r, OPEN_COL)
    r += 2
    section(ws, r, "Fixed assets by Third Schedule class", last_col=7)
    r += 1
    header_band(ws, r, ["Description", "Class", "Gross cost", "Net book value", "Tax WDV", "Book life (years)"])
    r += 1
    fa0 = r
    for cls, desc in spec.CLASSES:
        g, n, u, life = v["fa"].get(cls, (None, None, None, None))
        keycell(ws, r, "fa:" + cls)
        ws.cell(r, LABEL_COL, desc).font = font()
        cc = ws.cell(r, 3, cls)
        cc.font, cc.alignment = font(MUTED), Alignment(horizontal="center")
        for j, (val, fmt) in enumerate(((g, "money"), (n, "money"), (u, "money"), (life, "num2"))):
            input_cell(ws, r, OPEN_COL + j, val, fmt)
        for j, nm in enumerate(("gross", "nbv", "wdv", "life")):
            ctx.set_scalar(f"fa_{nm}:{cls}", ws, r, OPEN_COL + j)
        r += 1
    ctx.cell_formula(ws, ppe_row, OPEN_COL, lambda a=fa0, b=r - 1: f"SUM(E{a}:E{b})", "money")
    hide_keys(ws)
    return ws


def render_assumptions(ctx, wb, v, spec):
    ws = wb.create_sheet("Assumptions")
    ccy = v["company"].get("currency", "BDT")
    setup_sheet(ws, "Operating and financing assumptions",
                "Inputs, one value per year. Base case: fill every cell. Downside / Upside: fill only what differs; "
                "a blank cell uses the Base value.", v["company"].get("client_name", ""), TAB_INPUT,
                widths={"B": 50, "C": 10, "D": 12, "E": 13, "F": 13, "G": 13, "H": 13, "I": 13, "J": 2, "K": 13,
                        "L": 64, "M": 12})
    sections = list(spec.SECTIONS) + common_sections(spec)
    r = 5
    for block, title in (("base", "BASE CASE — management's plan (fill every cell)"),
                         ("down", "DOWNSIDE — fill only the drivers that change (blank = Base)"),
                         ("up", "UPSIDE — fill only the drivers that change (blank = Base)")):
        ws.cell(r, LABEL_COL, title).font = font(NAVY, bold=True, size=12)
        r += 1
        write_years_header(ctx, ws, r, opening_label="Opening" if block == "base" else "")
        if block == "base":
            header_band(ws, r, ["Source", "Citation / basis", "Confidence"], first_col=NOTE_COL)
        else:
            header_band(ws, r, ["Why it changes"], first_col=NOTE_COL)
        r += 1
        for sec, drivers in sections:
            section(ws, r, sec)
            r += 1
            for dv in drivers:
                k = dv["key"]
                keycell(ws, r, f"{block}:{k}")
                label(ws, r, dv["label"], unit_text(dv["unit"], ccy))
                ctx.rows[f"in_{block}:{k}"] = (ws.title, r)
                if block == "base":
                    e = v["base"].get(k, {})
                    ys = e.get("y", [None] * NYEARS)
                    if dv.get("opening"):
                        input_cell(ws, r, OPEN_COL, e.get("open"), dv["fmt"])
                    for i in range(NYEARS):
                        input_cell(ws, r, OPEN_COL + 1 + i, ys[i], dv["fmt"])
                    for j, fld in enumerate(("source", "citation", "confidence")):
                        c = ws.cell(r, NOTE_COL + j, e.get(fld))
                        c.font = font(size=9)
                        c.fill = FILL_INPUT
                    dropdown(ws, f"K{r}", ["CLIENT-DATA", "MANAGEMENT", "BENCHMARK", "PLACEHOLDER"])
                    dropdown(ws, f"M{r}", ["HIGH", "MEDIUM", "LOW"])
                else:
                    ys = v[block].get(k, [None] * NYEARS)
                    for i in range(NYEARS):
                        input_cell(ws, r, OPEN_COL + 1 + i, ys[i], dv["fmt"])
                    c = ws.cell(r, NOTE_COL, v.get("scen_notes", {}).get(f"{block}:{k}"))
                    c.font = font(size=9)
                r += 1
            r += 1
        r += 1
    hide_keys(ws)
    ws.freeze_panes = "D5"
    return ws


def render_tax(ctx, wb, v, spec=None):
    ws = wb.create_sheet("Tax")
    setup_sheet(ws, "Corporate tax, turnover tax, WPPF and tax depreciation",
                "Inputs pre-filled from the firm's dated Bangladesh tax table (config/bangladesh-tax-tables.json). Planning "
                "estimates, not a tax provision or filing position.", v["company"].get("client_name", ""), TAB_INPUT,
                widths={"B": 58, "C": 8, "D": 6, "E": 12, "F": 12, "G": 12, "H": 12, "I": 12, "J": 2, "K": 22, "L": 60,
                        "M": 11})
    r = 5
    write_years_header(ctx, ws, r, opening_label="", note_label=None)
    header_band(ws, r, ["Tax-table entry", "Source", "Quality"], first_col=NOTE_COL)
    r += 1
    section(ws, r, f"Rates in force (company category {v['company'].get('company_category', '')})")
    r += 1
    extra = [(k, e.get("label", k), e.get("fmt", "pct")) for k, e in v["tax"].items() if k not in dict((t[0], 1) for t in TAX_ROWS)]
    for key, text, fmt in list(TAX_ROWS) + extra:
        e = v["tax"].get(key, {})
        keycell(ws, r, "tax:" + key)
        label(ws, r, text, "")
        ctx.rows["tax:" + key] = (ws.title, r)
        for i in range(NYEARS):
            input_cell(ws, r, OPEN_COL + 1 + i, (e.get("y") or [None] * NYEARS)[i], fmt)
        for j, fld in enumerate(("entry", "source", "quality")):
            ws.cell(r, NOTE_COL + j, e.get(fld)).font = font(size=9)
        ctx.rows[f"taxq:{key}"] = (ws.title, r)
        r += 1
    r += 1
    section(ws, r, "Tax depreciation by Third Schedule class (Income Tax Act 2023)")
    r += 1
    header_band(ws, r, ["Class", "", "", "Rate", "Method", "Accelerated?", "Last year's accelerated additions"])
    header_band(ws, r, ["Tax-table entry", "Source", "Quality"], first_col=NOTE_COL)
    r += 1
    first = r
    acc_classes = set(acc_rates(v)["eligible"])
    for cls, e in v["dep"].items():
        keycell(ws, r, "dep:" + cls)
        ws.cell(r, LABEL_COL, f"Class {cls} — {e.get('desc', '')}").font = font()
        ws.cell(r, 3, cls).font = font(MUTED)
        input_cell(ws, r, OPEN_COL + 1, e.get("rate"), "pct")
        input_cell(ws, r, OPEN_COL + 2, "Straight line" if e.get("sl") else "Reducing balance", "text")
        dropdown(ws, f"{get_column_letter(OPEN_COL + 2)}{r}", ["Reducing balance", "Straight line"])
        ctx.set_scalar("dep_rate:" + cls, ws, r, OPEN_COL + 1)
        ctx.set_scalar("dep_method:" + cls, ws, r, OPEN_COL + 2)
        # accelerated depreciation (60% / 40%): only eligible plant and machinery classes get the input cells
        if cls in acc_classes:
            input_cell(ws, r, OPEN_COL + 3, e.get("acc") or "No", "text")
            dropdown(ws, f"{get_column_letter(OPEN_COL + 3)}{r}", ["No", "Yes"])
            input_cell(ws, r, OPEN_COL + 4, e.get("acc_prior") or 0, "money")
        else:
            ws.cell(r, OPEN_COL + 3, "n/a").font = font(MUTED)
            ws.cell(r, OPEN_COL + 4, 0).font = font(MUTED)
        ctx.set_scalar("acc:" + cls, ws, r, OPEN_COL + 3)
        ctx.set_scalar("acc_prior:" + cls, ws, r, OPEN_COL + 4)
        for j, fld in enumerate(("entry", "source", "quality")):
            ws.cell(r, NOTE_COL + j, e.get(fld)).font = font(size=9)
        r += 1
    ctx.scalars["dep_class_range"] = (ws.title, f"$C${first}:$C${r - 1}")
    ctx.scalars["dep_rate_range"] = (ws.title, f"$E${first}:$E${r - 1}")
    a = acc_rates(v)
    keycell(ws, r, "accrate:" + a["entry"])
    ws.cell(r, LABEL_COL, "Accelerated depreciation: year 1 / year 2 share of cost (plant and machinery of a "
                          "manufacturing, tourism or sports undertaking outside Dhaka and Chattogram City Corporations, "
                          "NBR approval; no normal allowance)").font = font(size=9)
    ws.cell(r, LABEL_COL).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[r].height = 36
    input_cell(ws, r, OPEN_COL + 1, a["y1"], "pct")
    input_cell(ws, r, OPEN_COL + 2, a["y2"], "pct")
    ctx.set_scalar("acc_y1", ws, r, OPEN_COL + 1)
    ctx.set_scalar("acc_y2", ws, r, OPEN_COL + 2)
    for j, fld in enumerate(("entry", "source", "quality")):
        ws.cell(r, NOTE_COL + j, a.get(fld)).font = font(size=9)
    r += 1
    ctx.scalars["tax_quality_range"] = (ws.title, f"$M$7:$M${r - 1}")
    hide_keys(ws)
    return ws


def acc_rates(v):
    """Accelerated-depreciation shares: from the input file when it has them, else from the tax table. The eligible
    classes always come from the tax table."""
    tbl = tax_tables.load()
    e = tax_tables.lookup("accelerated_depreciation", "BD", dt.date.today(), tbl)
    s = tbl["_meta"]["sources"].get(e["source"], {})
    out = {"y1": e["value"]["year1"], "y2": e["value"]["year2"], "eligible": list(e["value"]["eligible_classes"]),
           "entry": e["id"], "source": f"{s.get('publisher', '')}: {s.get('title', '')} {s.get('url', '')}".strip(),
           "quality": e["source_quality"]}
    out.update({k: x for k, x in (v.get("acc") or {}).items() if x is not None})
    return out


def render_valuation_inputs(ctx, wb, v, spec=None):
    ws = wb.create_sheet("Valuation Inputs")
    setup_sheet(ws, "Valuation inputs",
                "Inputs for the Value module's valuation-support analysis. Every market input needs a source and date.",
                v["company"].get("client_name", ""), TAB_INPUT,
                widths={"B": 50, "C": 6, "D": 16, "E": 4, "F": 4, "G": 4, "H": 4, "I": 4, "J": 2, "K": 14, "L": 70})
    r = 5
    for sec, items in valuation_items(spec):
        header_band(ws, r, [sec, "", "Value"])
        header_band(ws, r, ["Source", "Citation"], first_col=NOTE_COL)
        r += 1
        for key, text, fmt in items:
            val, src, cit = v["val"].get(key, (None, None, None))
            keycell(ws, r, "val:" + key)
            label(ws, r, text, "")
            input_cell(ws, r, OPEN_COL, val, fmt)
            if key == "mid_year":
                dropdown(ws, f"D{r}", ["Yes", "No"])
            if key == "report_level":
                dropdown(ws, f"D{r}", ["Calculation", "Limited scope", "Full scope"])
            ws.cell(r, NOTE_COL, src).font = font(size=9)
            ws.cell(r, NOTE_COL + 1, cit).font = font(size=9)
            ctx.set_scalar("val:" + key, ws, r, OPEN_COL)
            r += 1
        r += 1
    header_band(ws, r, ["Comparable companies (public)", "", "EV / revenue" if getattr(spec, "MARKET_BASIS", "ebitda") == "revenue" else "EV / EBITDA"])
    header_band(ws, r, ["Source", "Citation (required to be used)", "As of"], first_col=NOTE_COL)
    ws.column_dimensions["M"].width = 12
    r += 1
    first = r
    comps = v.get("comps", [])
    for j in range(N_COMPS):
        name, mult, src, cit, asof = comps[j] if j < len(comps) else (None, None, None, None, None)
        keycell(ws, r, f"comp:{j + 1}")
        c = ws.cell(r, LABEL_COL, name)
        c.font, c.fill = font("0000CC"), FILL_INPUT
        input_cell(ws, r, OPEN_COL, mult, "ratio")
        for jj, val in enumerate((src, cit, asof)):
            cc = ws.cell(r, NOTE_COL + jj, val)
            cc.font, cc.fill = font(size=9), FILL_INPUT
        r += 1
    ctx.scalars["comp_mult_range"] = (ws.title, f"$D${first}:$D${r - 1}")
    ctx.scalars["comp_cit_range"] = (ws.title, f"$L${first}:$L${r - 1}")
    ctx.rows["comp_first"] = (ws.title, first)
    hide_keys(ws)
    return ws


def render_all(ctx, wb, v, spec):
    return [render_company(ctx, wb, v, spec), render_opening(ctx, wb, v, spec), render_assumptions(ctx, wb, v, spec),
            render_tax(ctx, wb, v, spec), render_valuation_inputs(ctx, wb, v, spec)]


# ---------------------------------------------------------------------------------------------- read back
def read_inputs(path, spec):
    wb = openpyxl.load_workbook(path, data_only=False)
    v = {"company": {}, "opening": {}, "fa": {}, "base": {}, "down": {}, "up": {}, "scen_notes": {}, "tax": {},
         "dep": {}, "val": {}, "comps": []}

    def rows(name):
        ws = wb[name]
        for row in ws.iter_rows(min_row=1):
            k = row[0].value
            if isinstance(k, str) and k:
                yield k, [c.value for c in row]

    for k, r in rows("Company"):
        v["company"][k] = r[OPEN_COL - 1]
    for k, r in rows("Opening BS"):
        if k.startswith("open:"):
            v["opening"][k[5:]] = r[OPEN_COL - 1]
        elif k.startswith("fa:"):
            v["fa"][k[3:]] = tuple(r[OPEN_COL - 1:OPEN_COL + 3])
    for k, r in rows("Assumptions"):
        block, key = k.split(":", 1)
        ys = r[OPEN_COL:OPEN_COL + NYEARS]
        if block == "base":
            v["base"][key] = {"open": r[OPEN_COL - 1], "y": ys, "source": r[NOTE_COL - 1], "citation": r[NOTE_COL],
                              "confidence": r[NOTE_COL + 1]}
        else:
            v[block][key] = ys
            if r[NOTE_COL - 1]:
                v["scen_notes"][k] = r[NOTE_COL - 1]
    for k, r in rows("Tax"):
        kind, key = k.split(":", 1)
        if kind == "tax":
            v["tax"][key] = {"y": r[OPEN_COL:OPEN_COL + NYEARS], "entry": r[NOTE_COL - 1], "source": r[NOTE_COL],
                             "label": r[LABEL_COL - 1], "fmt": "pct",
                             "quality": r[NOTE_COL + 1]}
        elif kind == "accrate":
            v["acc"] = {"y1": r[OPEN_COL], "y2": r[OPEN_COL + 1], "entry": r[NOTE_COL - 1] or key,
                        "source": r[NOTE_COL], "quality": r[NOTE_COL + 1]}
        else:
            desc = str(r[LABEL_COL - 1] or "").split("— ", 1)[-1]
            acc = str(r[OPEN_COL + 2] or "No").strip()
            v["dep"][key] = {"rate": r[OPEN_COL], "sl": 1 if str(r[OPEN_COL + 1] or "").lower().startswith("straight") else 0,
                             "desc": desc, "entry": r[NOTE_COL - 1], "source": r[NOTE_COL], "quality": r[NOTE_COL + 1],
                             "acc": "Yes" if acc.lower() == "yes" else "No",
                             "acc_prior": r[OPEN_COL + 3] if isinstance(r[OPEN_COL + 3], (int, float)) else 0}
    for k, r in rows("Valuation Inputs"):
        if k.startswith("val:"):
            val = r[OPEN_COL - 1]
            if isinstance(val, dt.datetime):
                val = val.date()
            v["val"][k[4:]] = (val, r[NOTE_COL - 1], r[NOTE_COL])
        elif k.startswith("comp:"):
            if r[LABEL_COL - 1] or r[OPEN_COL - 1] is not None:
                asof = r[NOTE_COL + 1]
                v["comps"].append((r[LABEL_COL - 1], r[OPEN_COL - 1], r[NOTE_COL - 1], r[NOTE_COL],
                                   asof.date().isoformat() if isinstance(asof, dt.datetime) else asof))
    return v


def all_drivers(spec):
    return [dv for _, ds in list(spec.SECTIONS) + common_sections(spec) for dv in ds]
