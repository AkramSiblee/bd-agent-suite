"""Capital project appraisal: the input workbook (Plan module, capex tool).

One file per project, filled by the firm: <client>/Input/Capex/<project>_Capex_Input.xlsx
    python scripts/capex/inputs.py --make-template <path> --first-fy 2027 [--construction-years 2] [--operating-years 10]
        [--company-category non_listed_company] [--cashless] [--sample]

Tabs (the same tabs become the model's input tabs, so the model shows exactly what the firm typed):
  Project        scalars: timeline, cost of capital, operating costs, working capital, financing, tax settings
  Capex Inputs   one row per capital package: amount, import share, import duty, tax class, book life, phasing
  Products       one row per product: capacity, price and variable cost in the first operating year
  Annual Inputs  per operating year: capacity utilisation, tax-holiday exemption
  Tax Rates      corporate, turnover, WPPF and Third Schedule rates, filled from the firm's tax table (with IDs)
  Scenarios      Base / Downside / Upside factors and the selected scenario
Every input has a Source / evidence column: a quotation, contract, history or benchmark (blank = flagged LOW).
Column A on Project / Tax Rates holds the machine key (hidden).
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
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "model5y"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qa"))
import tax_tables  # noqa: E402
from xl import FILL_INPUT, F_INPUT, FMT, MUTED, NAVY, font, header_band, setup_sheet  # noqa: E402

# key, label, unit, format, default, note
PROJECT = [
    ("## Project", None, None, None, None, None),
    ("client", "Client", "", "text", "", ""),
    ("project", "Project", "", "text", "", "e.g. New PET preform line, Gazipur"),
    ("currency", "Currency", "", "text", "BDT", "all amounts in this currency, excluding VAT"),
    ("first_fy", "First construction year (fiscal year ending 30 June)", "FY", "year", None, "FY2027 = 1 Jul 2026 - 30 Jun 2027"),
    ("nc", "Construction years", "years", "count", 2, "1 to 3: the model's timeline is fixed when it is built"),
    ("N", "Operating years appraised", "years", "count", 10, "up to 15; the salvage value closes the last year"),
    ("days", "Days in a year (working-capital days)", "days", "count", 365, ""),
    ("## Cost of capital", None, None, None, None, None),
    ("wacc", "Project discount rate (after-tax WACC)", "%", "pct2", 0.13, "the hurdle rate for project NPV"),
    ("ke", "Cost of equity", "%", "pct2", 0.16, "the hurdle rate for equity NPV"),
    ("## Capital cost", None, None, None, None, None),
    ("contingency", "Physical and price contingency on every package", "%", "pct", 0.05, "typically 5-10%"),
    ("salvage_pct", "Salvage value at the end, after tax (% of capital cost)", "%", "pct", 0.10, ""),
    ("maint_pct", "Maintenance capex from operating year 2 (% of capital cost)", "%", "pct", 0.015, "Third Schedule class PM"),
    ("maint_life", "Book life of maintenance capex", "years", "count", 10, ""),
    ("## Operations", None, None, None, None, None),
    ("price_esc", "Selling-price escalation a year", "%", "pct", 0.03, ""),
    ("var_esc", "Variable-cost escalation a year", "%", "pct", 0.035, ""),
    ("fixed_esc", "Fixed-cost escalation a year", "%", "pct", 0.06, "wages and utilities"),
    ("staff", "Staff costs, first operating year", "CCY", "money", 0, "incremental headcount x cost"),
    ("utilities", "Fixed utilities (power demand charge, gas, water), first year", "CCY", "money", 0, ""),
    ("admin", "Administration, selling and other fixed costs, first year", "CCY", "money", 0, ""),
    ("rm_pct", "Repairs and maintenance (% of capital cost a year)", "%", "pct", 0.02, ""),
    ("ins_pct", "Insurance (% of capital cost a year)", "%", "pct", 0.005, "banks require the financed assets insured"),
    ("## Working capital", None, None, None, None, None),
    ("ar_days", "Receivable days (on revenue)", "days", "count", 45, ""),
    ("inv_days", "Inventory days (on variable cost)", "days", "count", 60, "raw materials, WIP and finished goods"),
    ("ap_days", "Payable days (on variable cost)", "days", "count", 30, ""),
    ("## Financing", None, None, None, None, None),
    ("debt_share", "Term loan share of the capital cost", "%", "pct", 0.60, "the rest, interest during construction and fees are equity"),
    ("tl_rate", "Term-loan interest rate", "%", "pct2", 0.125, "the bank's indicative offer"),
    ("grace", "Grace period after operations start (interest only)", "years", "count", 1, ""),
    ("repay_years", "Repayment period after the grace period (equal principal)", "years", "count", 6, ""),
    ("fee", "Upfront and processing fee (% of the loan)", "%", "pct2", 0.005, "paid at signing (year 1)"),
    ("fin_life", "Years over which interest during construction and fees are written off", "years", "count", 10, "capitalised (IAS 23)"),
    ("cc_share", "Cash-credit (working-capital loan) share of net working capital", "%", "pct", 0.50, ""),
    ("cc_rate", "Cash-credit interest rate", "%", "pct2", 0.13, ""),
    ("## Tax", None, None, None, None, None),
    ("company_category", "Company category (tax table)", "", "text", "non_listed_company", ""),
    ("cashless", "Cashless-conditions reduction applies (yes / no)", "", "text", "no", ""),
    ("tax_mode", "Tax basis: group (project losses reduce the company's tax) or standalone", "", "text", "group",
     "group for an expansion inside a tax-paying company"),
    ("turnover_category", "Turnover-tax category (standalone basis only)", "", "text", "general", ""),
    ("wppf", "WPPF applies (yes / no)", "", "text", "yes", "Labour Act 2006 s.234: 5% of net profit"),
    ("accelerated", "Accelerated depreciation on plant (yes / no)", "", "text", "no",
     "60% / 40%: industrial undertaking outside Dhaka and Chattogram City Corporations"),
]
CAPEX_COLS = ["Package", "Amount excl. VAT and duty", "Import share", "Import duty and non-recoverable taxes",
              "Third Schedule class", "Book life (years)"]
PRODUCT_COLS = ["Product", "Capacity (units a year)", "Unit", "Price a unit, first operating year (excl. VAT)",
                "Variable cost a unit, first operating year", "Source / evidence"]
DRIVER_LABELS = {"price": "Selling prices", "volume": "Sales volumes", "var": "Variable cost a unit",
                 "capex": "Capital cost", "fixed": "Fixed costs"}
DEFAULT_SCEN = {"Base": dict(price=1, volume=1, var=1, capex=1, fixed=1),
                "Downside": dict(price=0.95, volume=0.90, var=1.05, capex=1.10, fixed=1.05),
                "Upside": dict(price=1.03, volume=1.05, var=0.98, capex=1.0, fixed=1.0)}


def _inp(cell, fmt):
    cell.font = font(F_INPUT)
    cell.fill = FILL_INPUT
    cell.number_format = FMT.get(fmt, fmt)
    cell.alignment = Alignment(horizontal="right" if fmt != "text" else "left")


def tax_rates(category, cashless, turnover_category, first_fy, classes, tbl=None):
    """Rates from the firm's tax table, as at the first operating year (held at the last enacted rate)."""
    tbl = tbl or tax_tables.load()
    on = dt.date(first_fy, 7, 1)
    cr = tax_tables.corp_rate(category, on, cashless=cashless, table=tbl, hold_last=True)
    tt = tax_tables.lookup("turnover_tax_rate", "BD", on, tbl, key=turnover_category, hold_last=True)
    wp = tax_tables.lookup("wppf", "BD", on, tbl, hold_last=True)
    acc = tax_tables.lookup("accelerated_depreciation", "BD", on, tbl, hold_last=True)
    lcf = tax_tables.lookup("loss_carry_forward", "BD", on, tbl, hold_last=True)
    rows = [("corp", "Corporate income tax rate", cr["rate"], ", ".join(cr["entries"])),
            ("tt", "Turnover (minimum) tax rate on gross receipts", tt["value"]["rate"], tt["id"]),
            ("wppf", "WPPF rate on net profit", wp["value"]["rate"], wp["id"]),
            ("acc1", "Accelerated depreciation, first year of use", acc["value"]["year1"], acc["id"]),
            ("acc2", "Accelerated depreciation, second year of use", acc["value"]["year2"], acc["id"]),
            ("loss_years", "Business losses carried forward (years)", lcf["value"]["business_loss_years"], lcf["id"])]
    dep = []
    for c in sorted(set(classes) | {"PM"}):
        e = tax_tables.dep_class(c, tbl)
        dep.append((c, e["value"]["description"], e["value"]["rate"],
                    "SL" if e["value"]["method"].startswith("straight") else "RB", e["id"]))
    return rows, dep


def write_input_tabs(wb, inp, stamp_text=None):
    """Write the six input tabs into wb from the inp dict. Returns {key: absolute ref} and table layouts."""
    refs = {}
    nc, N = inp["nc"], inp["N"]
    client = inp.get("client") or ""
    # ---------------------------------------------------------------- Project
    ws = wb.create_sheet("Project")
    setup_sheet(ws, "Project inputs", "Blue on yellow = input. Each input needs a source in column E (quotation, bank "
                "offer, contract, history, cited benchmark).", client,
                tab_color="FFC000", widths={"A": 2, "B": 62, "C": 18, "D": 9, "E": 60, "F": 50})
    if stamp_text:
        ws["E1"] = stamp_text
        ws["E1"].font = font(MUTED, size=8)
    r = 5
    header_band(ws, r, ["Input", "Value", "Unit", "Source / evidence", "Guidance"])
    r += 1
    for key, lab, unit, fmt, default, note in PROJECT:
        if key.startswith("##"):
            ws.cell(r, 2, key[3:]).font = Font(name="Arial", bold=True, color=NAVY)
            r += 1
            continue
        ws.cell(r, 1, key).font = font(MUTED, size=7)
        ws.cell(r, 2, lab).font = font()
        val = inp.get(key, default)
        if key in ("cashless", "wppf", "accelerated") and isinstance(val, bool):
            val = "yes" if val else "no"
        c = ws.cell(r, 3, val)
        _inp(c, fmt)
        ws.cell(r, 4, unit.replace("CCY", inp.get("currency", "BDT")) if unit else "").font = font(MUTED, size=9)
        _inp(ws.cell(r, 5, (inp.get("sources") or {}).get(key) or None), "text")
        ws.cell(r, 6, note).font = font(MUTED, size=9, italic=True)
        refs[key] = f"Project!$C${r}"
        r += 1
    ws.column_dimensions["A"].hidden = True
    # ---------------------------------------------------------------- Capex Inputs
    ws = wb.create_sheet("Capex Inputs")
    phase_cols = [f"Phasing C{k} (FY{inp['first_fy'] + k - 1})" for k in range(1, nc + 1)]
    setup_sheet(ws, "Capital cost by package", "Amounts excluding VAT (recoverable) and customs duty; duty is added at "
                "the import share. Phasing across the construction years must total 100%.", client, tab_color="FFC000",
                widths={"A": 2, "B": 40, "C": 18, "D": 11, "E": 14, "F": 12, "G": 10,
                        **{get_column_letter(8 + k): 13 for k in range(nc)}, get_column_letter(8 + nc): 60})
    header_band(ws, 5, CAPEX_COLS + phase_cols + ["Source / evidence (quotation, proforma invoice, BoQ)"], height=44)
    first = 6
    for j, p in enumerate(inp["packages"]):
        rr = first + j
        ws.cell(rr, 2, p["name"]).font = font()
        for col, val, fmt in ((3, p["amount"], "money"), (4, p["import_share"], "pct"), (5, p["duty"], "pct"),
                              (6, p["cls"], "text"), (7, p["life"], "count")):
            _inp(ws.cell(rr, col, val), fmt)
        for k in range(nc):
            _inp(ws.cell(rr, 8 + k, p["phase"][k]), "pct")
        ws.cell(rr, 8 + nc, p.get("source", "")).font = font(MUTED, size=9)
    refs["_capex"] = {"first": first, "n": len(inp["packages"]), "phase_col": 8}
    # ---------------------------------------------------------------- Products
    ws = wb.create_sheet("Products")
    setup_sheet(ws, "Products", "Prices and variable costs in the first operating year (escalated on the Project tab). "
                "Variable cost = raw materials, packing, power per unit, freight out.", client, tab_color="FFC000",
                widths={"A": 2, "B": 34, "C": 16, "D": 14, "E": 18, "F": 18, "G": 60})
    header_band(ws, 5, PRODUCT_COLS, height=44)
    for j, p in enumerate(inp["products"]):
        rr = 6 + j
        ws.cell(rr, 2, p["name"]).font = font()
        _inp(ws.cell(rr, 3, p["capacity"]), "count")
        _inp(ws.cell(rr, 4, p.get("unit", "unit")), "text")
        _inp(ws.cell(rr, 5, p["price"]), "money2")
        _inp(ws.cell(rr, 6, p["var"]), "money2")
        ws.cell(rr, 7, p.get("source", "")).font = font(MUTED, size=9)
    refs["_products"] = {"first": 6, "n": len(inp["products"])}
    # ---------------------------------------------------------------- Annual Inputs (aligned to the model timeline)
    ws = wb.create_sheet("Annual Inputs")
    T = nc + N
    setup_sheet(ws, "Annual inputs", "One column per fiscal year, aligned with every calculation tab (construction "
                "years are grey).", client, tab_color="FFC000",
                widths={"A": 2, "B": 50, "C": 8, "D": 4, **{get_column_letter(5 + i): 10 for i in range(T)},
                        get_column_letter(6 + T): 50})
    header_band(ws, 5, ["", "Unit", ""] + [("Build " if t <= nc else "Year ") + str(t if t <= nc else t - nc)
                                          for t in range(1, T + 1)])
    header_band(ws, 6, ["", "", ""] + [f"FY{inp['first_fy'] + t - 1}" for t in range(1, T + 1)])
    for rr, key, lab, fmt in ((7, "util", "Capacity utilisation", "pct"),
                              (8, "holiday", "Tax-holiday exemption (share of income exempt)", "pct")):
        ws.cell(rr, 2, lab).font = font()
        ws.cell(rr, 3, "%").font = font(MUTED, size=9)
        for t in range(1, T + 1):
            c = ws.cell(rr, 4 + t)
            if t > nc:
                c.value = inp[key][t - nc - 1]
                _inp(c, fmt)
            else:
                c.fill = openpyxl.styles.PatternFill("solid", fgColor="E5E7EB")
        refs["_" + key] = rr
    header_band(ws, 6, ["Source / evidence"], first_col=6 + T)
    header_band(ws, 6, ["Guidance"], first_col=7 + T)
    ws.column_dimensions[get_column_letter(7 + T)].width = 50
    for rr, key, g in ((7, "util", "market study, order book or the client's ramp-up history"),
                       (8, "holiday", "only with a cited exemption (ITA 2023 Sixth Schedule / SRO)")):
        _inp(ws.cell(rr, 6 + T, (inp.get("sources") or {}).get(key) or None), "text")
        ws.cell(rr, 7 + T, g).font = font(MUTED, size=9, italic=True)
    # ---------------------------------------------------------------- Tax Rates
    ws = wb.create_sheet("Tax Rates")
    setup_sheet(ws, "Tax rates", "Filled from the firm's tax table (config/bangladesh-tax-tables.json) for the first "
                "operating year; the entry ID is in column E. Change a rate only with a citation.", client,
                tab_color="FFC000", widths={"A": 8, "B": 56, "C": 12, "D": 8, "E": 40})
    header_band(ws, 5, ["Rate", "Value", "", "Tax-table entry"])
    rr = 6
    for key, lab, val, src in inp["tax_rows"]:
        ws.cell(rr, 1, key).font = font(MUTED, size=7)
        ws.cell(rr, 2, lab).font = font()
        _inp(ws.cell(rr, 3, val), "count" if key == "loss_years" else "pct2")
        ws.cell(rr, 5, src).font = font(MUTED, size=9)
        refs["tax:" + key] = f"'Tax Rates'!$C${rr}"
        rr += 1
    rr += 1
    header_band(ws, rr, ["Class", "Third Schedule description", "Rate", "Method", "Tax-table entry"], first_col=1)
    rr += 1
    for c, desc, rate, meth, src in inp["dep_rows"]:
        ws.cell(rr, 1, c).font = font(bold=True)
        ws.cell(rr, 2, desc).font = font()
        _inp(ws.cell(rr, 3, rate), "pct")
        _inp(ws.cell(rr, 4, meth), "text")
        ws.cell(rr, 5, src).font = font(MUTED, size=9)
        refs["dep:" + c] = (f"'Tax Rates'!$C${rr}", f"'Tax Rates'!$D${rr}")
        rr += 1
    ws.column_dimensions["A"].hidden = False
    # ---------------------------------------------------------------- Scenarios
    ws = wb.create_sheet("Scenarios")
    setup_sheet(ws, "Scenarios and sensitivity", "Each factor multiplies the input it names. The sensitivity "
                "multipliers (column G) are for what-if runs and are reset to 100% in a delivered model.", client,
                tab_color="FFC000", widths={"A": 2, "B": 30, "C": 12, "D": 12, "E": 12, "F": 3, "G": 16, "H": 50})
    ws["B5"], ws["C5"] = "Selected scenario", inp.get("scenario", "Base")
    ws["B5"].font = font(bold=True)
    _inp(ws["C5"], "text")
    from xl import dropdown
    dropdown(ws, "C5", ["Base", "Downside", "Upside"])
    refs["scenario"] = "Scenarios!$C$5"
    header_band(ws, 7, ["Driver", "Base", "Downside", "Upside", "", "Sensitivity multiplier", "Downside rationale"])
    for k, d in enumerate(("price", "volume", "var", "capex", "fixed")):
        rr = 8 + k
        ws.cell(rr, 2, DRIVER_LABELS[d]).font = font()
        for j, s in enumerate(("Base", "Downside", "Upside")):
            _inp(ws.cell(rr, 3 + j, inp["scenarios"][s][d]), "pct")
        _inp(ws.cell(rr, 7, 1.0), "pct")
        ws.cell(rr, 8, (inp.get("scenario_notes") or {}).get(d, "")).font = font(MUTED, size=9)
        refs["scen:" + d] = (rr, f"Scenarios!$C${rr}:$E${rr}", f"Scenarios!$G${rr}")
    refs["scen_hdr"] = "Scenarios!$C$7:$E$7"
    return refs


# ---------------------------------------------------------------------------------------------- reading
def _yes(v):
    return str(v).strip().lower() in ("yes", "y", "true", "1")


def read_input(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    inp = {"sources": {}}
    ws = wb["Project"]
    for row in ws.iter_rows(min_row=6):
        key = row[0].value
        if not key:
            continue
        inp[key] = row[2].value
        if row[4].value:
            inp["sources"][key] = row[4].value
    for k in ("nc", "N", "first_fy", "days", "grace", "repay_years", "maint_life", "fin_life"):
        inp[k] = int(inp[k])
    for k in ("cashless", "wppf", "accelerated"):
        inp[k] = _yes(inp[k])
    inp["tax_mode"] = str(inp["tax_mode"]).strip().lower()
    nc, N = inp["nc"], inp["N"]
    ws = wb["Capex Inputs"]
    inp["packages"] = []
    for row in ws.iter_rows(min_row=6, values_only=True):
        if not row[1] or row[2] in (None, ""):
            continue
        inp["packages"].append({"name": row[1], "amount": float(row[2]), "import_share": float(row[3] or 0),
                                "duty": float(row[4] or 0), "cls": str(row[5]).strip().upper(), "life": int(row[6]),
                                "phase": [float(row[7 + k] or 0) for k in range(nc)], "source": row[7 + nc] or ""})
    ws = wb["Products"]
    inp["products"] = []
    for row in ws.iter_rows(min_row=6, values_only=True):
        if not row[1] or row[2] in (None, ""):
            continue
        inp["products"].append({"name": row[1], "capacity": float(row[2]), "unit": row[3] or "unit",
                                "price": float(row[4]), "var": float(row[5]), "source": row[6] or ""})
    ws = wb["Annual Inputs"]
    inp["util"] = [float(ws.cell(7, 4 + t).value or 0) for t in range(nc + 1, nc + N + 1)]
    inp["holiday"] = [float(ws.cell(8, 4 + t).value or 0) for t in range(nc + 1, nc + N + 1)]
    inp["sources"]["util"] = ws.cell(7, 6 + nc + N).value
    inp["sources"]["holiday"] = ws.cell(8, 6 + nc + N).value
    ws = wb["Tax Rates"]
    inp["tax_rows"], inp["dep_rows"], inp["tax"] = [], [], {"dep": {}}
    in_dep = False
    for row in ws.iter_rows(min_row=6, values_only=True):
        if row[0] == "Class":
            in_dep = True
            continue
        if not row[0]:
            continue
        if in_dep:
            inp["dep_rows"].append((row[0], row[1], float(row[2]), str(row[3]).upper(), row[4]))
            inp["tax"]["dep"][row[0]] = (float(row[2]), str(row[3]).upper())
        else:
            inp["tax_rows"].append((row[0], row[1], float(row[2]), row[4]))
            inp["tax"][row[0]] = float(row[2])
    inp["tax"]["loss_years"] = int(inp["tax"]["loss_years"])
    ws = wb["Scenarios"]
    inp["scenario"] = ws["C5"].value or "Base"
    inp["scenarios"] = {s: {} for s in ("Base", "Downside", "Upside")}
    inp["scenario_notes"] = {}
    for k, d in enumerate(("price", "volume", "var", "capex", "fixed")):
        for j, s in enumerate(("Base", "Downside", "Upside")):
            inp["scenarios"][s][d] = float(ws.cell(8 + k, 3 + j).value)
        if ws.cell(8 + k, 8).value:
            inp["scenario_notes"][d] = ws.cell(8 + k, 8).value
    return inp


def validate(inp):
    """Input problems: list of (level, message); level FAIL stops the build."""
    out = []
    nc, N = inp["nc"], inp["N"]
    if not 1 <= nc <= 3:
        out.append(("FAIL", f"construction years {nc}: use 1 to 3"))
    if not 1 <= N <= 15:
        out.append(("FAIL", f"operating years {N}: use 1 to 15"))
    if inp["grace"] + inp["repay_years"] > N:
        out.append(("FAIL", f"grace {inp['grace']} + repayment {inp['repay_years']} years exceed the {N} operating years"))
    if inp["tax_mode"] not in ("group", "standalone"):
        out.append(("FAIL", f"tax basis '{inp['tax_mode']}': use group or standalone"))
    if not inp["packages"]:
        out.append(("FAIL", "no capital packages"))
    if not inp["products"]:
        out.append(("FAIL", "no products"))
    for p in inp["packages"]:
        if abs(sum(p["phase"]) - 1) > 1e-6:
            out.append(("FAIL", f"package '{p['name']}': phasing totals {sum(p['phase']):.0%}, not 100%"))
        if p["cls"] not in inp["tax"]["dep"]:
            out.append(("FAIL", f"package '{p['name']}': class {p['cls']} is not on the Tax Rates tab"))
        if not p.get("source"):
            out.append(("LOW", f"package '{p['name']}': no quotation or other evidence"))
    for p in inp["products"]:
        if not p.get("source"):
            out.append(("LOW", f"product '{p['name']}': no evidence for price / cost"))
        if p["var"] >= p["price"]:
            out.append(("FAIL", f"product '{p['name']}': variable cost is not below price"))
    if any(not 0 <= u <= 1 for u in inp["util"]):
        out.append(("FAIL", "capacity utilisation outside 0-100%"))
    if any(h > 0 for h in inp["holiday"]) and not inp["sources"].get("holiday"):
        out.append(("FAIL", "tax holiday used without a citation"))
    if inp["accelerated"] and not inp["sources"].get("accelerated"):
        out.append(("MEDIUM", "accelerated depreciation assumed: record the location test (outside Dhaka / Chattogram "
                              "City Corporations) as the source"))
    for k in ("wacc", "ke", "tl_rate"):
        if not inp["sources"].get(k):
            out.append(("MEDIUM", f"{k}: no source recorded (cost-of-capital build-up / bank offer letter)"))
    return out


def make_template(path, first_fy, nc=2, N=10, category="non_listed_company", cashless=False, sample=None):
    inp = sample or {
        "client": "", "project": "", "currency": "BDT", "first_fy": first_fy, "nc": nc, "N": N,
        "company_category": category, "cashless": cashless,
        "packages": [{"name": n, "amount": None, "import_share": 0, "duty": 0, "cls": c, "life": l, "phase": [None] * nc}
                     for n, c, l in (("Land development and civil works (factory building)", "FBLDG", 25),
                                     ("Plant and machinery", "PM", 15), ("Utilities and electrical", "PM", 15),
                                     ("Office equipment and IT", "COMP", 5), ("Pre-operating costs", "PRECOM", 5))],
        "products": [{"name": "", "capacity": None, "price": None, "var": None}],
        "util": [None] * N, "holiday": [0] * N, "scenarios": DEFAULT_SCEN}
    inp.setdefault("scenarios", DEFAULT_SCEN)
    classes = {p["cls"] for p in inp["packages"]} | {"PM", "FBLDG", "BLDG", "COMP", "PRECOM", "MOULD", "FURN", "MV", "OFFEQ"}
    inp["tax_rows"], inp["dep_rows"] = tax_rates(inp.get("company_category", category), bool(inp.get("cashless")),
                                                 inp.get("turnover_category", "general"), inp["first_fy"] + inp["nc"], classes)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    write_input_tabs(wb, inp)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-template", required=True)
    ap.add_argument("--first-fy", type=int, required=True)
    ap.add_argument("--construction-years", type=int, default=2)
    ap.add_argument("--operating-years", type=int, default=10)
    ap.add_argument("--company-category", default="non_listed_company")
    ap.add_argument("--cashless", action="store_true")
    a = ap.parse_args(argv)
    p = make_template(a.make_template, a.first_fy, a.construction_years, a.operating_years, a.company_category, a.cashless)
    print(f"[Plan] Capex input template: {p}")


if __name__ == "__main__":
    main()
