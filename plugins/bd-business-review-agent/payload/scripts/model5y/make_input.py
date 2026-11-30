"""Create the client input file for the 5-year model (one formatted workbook per engagement).

    python scripts/model5y/make_input.py --industry retail-ecommerce --first-fy 2028 --out <file.xlsx>
        [--company-category non_listed_company] [--cashless] [--turnover-category general] [--no-wppf]

FY2028 = the income year 1 July 2027 to 30 June 2028. Corporate, turnover-tax, WPPF and tax-depreciation rates are
pre-filled from the firm's dated Bangladesh tax table for the company category and years; everything else is left
blank for the client (or the firm) to fill in.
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
import os
import sys

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "industries"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qa"))
sys.path.insert(0, os.path.dirname(HERE))
import tax_tables  # noqa: E402
from core import Ctx, finalize_headers  # noqa: E402
from inputs import render_all  # noqa: E402
from xl import NYEARS, note_block, setup_sheet  # noqa: E402

INDUSTRIES = {"retail-ecommerce": "retail_ecommerce", "solar-pv": "solar_pv", "oil-gas": "oil_gas", "utility-electric": "utility_electric", "manufacturing": "manufacturing", "construction": "construction", "real-estate": "real_estate", "restaurants": "restaurants", "healthcare-dental": "healthcare_dental", "professional-services": "professional_services", "saas": "saas"}


def income_year_start(fy, start_month=7):
    """First day of the income year that ends in calendar year `fy` (Bangladesh: 1 July of the previous year)."""
    return dt.date(fy - 1, start_month, 1) if start_month > 1 else dt.date(fy, 1, 1)


def tax_prefill(company, first_fy, classes, tbl=None, extras=(), exemption_key=None):
    """Rates by fiscal year from the tax table, for the company's category and status.

    company: dict with company_category, cashless (Yes/No), turnover_category, wppf_applies (Yes/No).
    extras: (key, label, fmt, fn(tbl, date) -> (value, entry)) from the industry.
    exemption_key: an income_exemption category (e.g. solar_power_project) that pre-fills the exempt share."""
    tbl = tbl or tax_tables.load()
    src = tbl["_meta"]["sources"]
    cat = company.get("company_category") or "non_listed_company"
    cashless = str(company.get("cashless") or "No").strip().lower() in ("yes", "true", "1")
    tcat = company.get("turnover_category") or "general"
    wppf_on = str(company.get("wppf_applies") or "Yes").strip().lower() in ("yes", "true", "1")
    keys = ["corp_rate", "tot_rate", "wppf_rate", "exempt_share", "first_year_factor"] + [x[0] for x in extras]
    rows = {k: {"y": [], "entry": set(), "source": set(), "quality": set()} for k in keys}
    meta = {x[0]: (x[1], x[2]) for x in extras}
    held = []

    def put(k, val, e, note=""):
        rows[k]["y"].append(val)
        rows[k]["entry"].add(e["id"] + note)
        s = src.get(e["source"], {})
        rows[k]["source"].add(f"{s.get('publisher', '')}: {s.get('title', '')} {s.get('url', '')}".strip())
        rows[k]["quality"].add(e["source_quality"])
    for y in range(first_fy, first_fy + NYEARS):
        d = income_year_start(y)  # rates are set per income year (assessment year), not prorated
        r = tax_tables.corp_rate(cat, d, cashless=cashless, table=tbl, hold_last=True)
        base = next(e for e in tbl["entries"] if e["id"] == r["entries"][0])
        put("corp_rate", r["rate"], base, " (held)" if r["held"] else "")
        if r["held"]:
            held.append(y)
        for extra_id in r["entries"][1:]:
            rows["corp_rate"]["entry"].add(extra_id)
        te = tax_tables.turnover_rate(tcat, d, tbl)
        put("tot_rate", te["value"]["rate"], te)
        we = tax_tables.lookup("wppf", "BD", d, tbl)
        put("wppf_rate", we["value"]["rate"] if wppf_on else 0.0, we)
        ex = None
        if exemption_key:
            try:
                ex = tax_tables.lookup("income_exemption", "BD", d, tbl, key=exemption_key)
            except LookupError:
                ex = None
        if ex:
            put("exempt_share", ex["value"]["exempt_share"], ex)
        else:
            rows["exempt_share"]["y"].append(0.0)
            rows["exempt_share"]["source"].add("Input: share of taxable income exempt (0 = none; cite the SRO if not 0)")
            rows["exempt_share"]["quality"].add("input")
        for key, _lbl, _fmt, fn in extras:
            val, e = fn(tbl, d)
            put(key, val, e)
        fy1 = tax_tables.lookup("dep_first_year_rule", "BD", d, tbl)
        put("first_year_factor", fy1["value"]["factor"], fy1)
    tax = {k: dict({"y": r["y"], "entry": ", ".join(sorted(r["entry"])), "source": " | ".join(sorted(r["source"])),
                    "quality": "secondary" if "secondary" in r["quality"] else
                    ("input" if r["quality"] == {"input"} else "official")},
                   **({"label": meta[k][0], "fmt": meta[k][1]} if k in meta else {})) for k, r in rows.items()}
    if held:
        tax["corp_rate"]["source"] += (f" | Rate held at the last enacted level for FY{held[0]}-FY{held[-1]} "
                                       "(Finance Act 2026 fixed rates to the income year ending 30 June 2030)")
    dep = {}
    for cls, desc in classes:
        e = tax_tables.dep_class(cls, tbl)
        s = src.get(e["source"], {})
        dep[cls] = {"rate": e["value"]["rate"], "sl": 1 if e["value"]["method"] == "straight line" else 0,
                    "desc": desc, "entry": e["id"],
                    "source": f"{s.get('publisher', '')}: {s.get('title', '')} {s.get('url', '')}".strip(),
                    "quality": e["source_quality"]}
    return tax, dep


INSTRUCTIONS = [
    "## How to fill in this file",
    "1. Company: name, company category and tax status, first projected year, lender terms. Pick the scenario to show.",
    "2. Opening BS: the balance sheet at the start of FY1 (the last 30 June), and fixed assets by Third Schedule class "
    "(gross cost, net book value, tax written-down value from the last income tax return, book life).",
    "3. Assumptions: one value per year for every driver in the Base case, with its source (CLIENT-DATA, MANAGEMENT, "
    "BENCHMARK) and a citation. For Downside and Upside, fill only what changes; blank cells use the Base value.",
    "4. Tax: pre-filled from the firm's dated tax table. Change only with the tax specialist's agreement and a citation.",
    "5. Valuation Inputs: cost of capital, valuation settings and public comparables. A comparable without a "
    "citation is excluded automatically.",
    "## Conventions",
    "Blue text on pale yellow = a value to type. Grey/black cells are formulas (year labels, totals, checks): leave them.",
    "Percentages as percentages (8% = 8%). Money in the reporting currency (BDT), excluding VAT. Annual amounts unless "
    "the label says otherwise.",
    "## What happens next",
    "The firm runs the Plan module on this file. It builds a 5-year integrated model (income statement, balance sheet, "
    "cash flow, debt, tax, ratios, covenants and valuation support) in which every cell traces back to this file.",
]


def write_input(spec, v, path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Instructions"
    setup_sheet(ws, f"Input file — {spec.NAME} 5-year model", "Fill in the five tabs that follow, then return the file "
                "to the firm.", v["company"].get("client_name") or "", "7F7F7F",
                widths={c: 14 for c in "BCDEFGHIJK"}, landscape=False)
    r = note_block(ws, 5, INSTRUCTIONS, width_cols=10)
    note_block(ws, r + 1, spec.OVERVIEW, width_cols=10)
    c = Ctx(wb)
    c.ccy = v["company"].get("currency") or "BDT"
    render_all(c, wb, v, spec)
    c.flush()
    finalize_headers(c)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def blank_values(spec, first_fy, currency="BDT", company_category="non_listed_company", cashless="No",
                 turnover_category="general", wppf_applies="Yes"):
    co = {"company_category": company_category, "cashless": cashless, "turnover_category": turnover_category,
          "wppf_applies": wppf_applies}
    tax, dep = tax_prefill(co, first_fy, spec.CLASSES, extras=getattr(spec, "TAX_EXTRA", ()),
                           exemption_key=getattr(spec, "EXEMPTION_KEY", None))
    return {"company": dict(co, first_fy=first_fy, currency=currency, framework="IFRS", fy_end="June 30",
                            scenario="Base", days_in_year=365, fofi_type="Forecast"),
            "opening": {}, "fa": {}, "base": {}, "down": {}, "up": {}, "scen_notes": {}, "tax": tax, "dep": dep,
            "val": {"mid_year": ("Yes", None, None), "report_level": ("Limited scope", None, None)}, "comps": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--industry", required=True, choices=sorted(INDUSTRIES))
    ap.add_argument("--first-fy", type=int, required=True, help="Year in which FY1 ends (FY2028 = Jul 2027 - Jun 2028)")
    ap.add_argument("--company-category", default="non_listed_company",
                    help="Tax-table company category (python scripts/qa/tax_tables.py --categories)")
    ap.add_argument("--cashless", action="store_true", help="All receipts and payments through banks (2.5%% reduction)")
    ap.add_argument("--turnover-category", default="general")
    ap.add_argument("--no-wppf", action="store_true", help="The company is outside the WPPF thresholds")
    ap.add_argument("--out", required=True)
    ap.add_argument("--force", action="store_true", help="replace an existing file (it may hold the firm's inputs)")
    a = ap.parse_args(argv)
    if os.path.exists(a.out) and not a.force:
        print(f"[Plan] STOP: {a.out} already exists and may hold the firm's inputs. Choose another name, or use --force.")
        return 2
    spec = importlib.import_module(INDUSTRIES[a.industry])
    v = blank_values(spec, a.first_fy, company_category=a.company_category, cashless="Yes" if a.cashless else "No",
                     turnover_category=a.turnover_category, wppf_applies="No" if a.no_wppf else "Yes")
    print("[Plan] input file:", write_input(spec, v, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
