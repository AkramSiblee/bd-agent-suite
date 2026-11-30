"""Plan module (3): pre-fill a Plan input workbook from the Review module's history hand-off.

Review (2) writes <outputs>/<review engagement>/_handoff/history.json. This script turns it into the standard Plan
input workbook (tabs 00-04) for the budget-general pack (or any pack with a "history_map"):
  * opening balance sheet = the review's closing balance sheet (pre-close TB already closed by the export);
  * last year's same-month figures -> the *_py drivers (CLIENT-DATA, cited to the history);
  * ratios the ledger supports (cost of sales %, working-capital days, capex run-rate, term-loan amortization)
    -> CLIENT-DATA, MEDIUM where derived;
  * everything management must decide (growth, interest rates, dividends) -> PLACEHOLDER with value 0, for the
    Plan checkpoint. Apply the answers with --answers (each answer carries its own source and citation).

    python scripts/plan/plan_from_history.py --history <review engagement root> --engagement 2026-Budget
        --start 2026-01 --periods 12 --min-cash 250000 --revolver-limit 2000000 --min-dscr 1.25
        [--pack budget-general] [--client X] [--answers answers.json] [--out <file.xlsx>]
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
import json
import os
import sys

import openpyxl
from openpyxl.styles import Font, PatternFill

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402

MODULE = "Plan"
DAYS = 365 / 12


def periods_from(start, n):
    y, m = map(int, start.split("-"))
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--history", required=True, help="Review engagement root holding _handoff/history.json")
    ap.add_argument("--engagement", required=True)
    ap.add_argument("--start", help="First plan month (default: month after the history)")
    ap.add_argument("--periods", type=int, default=12)
    ap.add_argument("--pack", default="budget-general")
    ap.add_argument("--client")
    ap.add_argument("--min-cash", type=float, required=True)
    ap.add_argument("--revolver-limit", type=float, required=True)
    ap.add_argument("--min-dscr", type=float, required=True)
    ap.add_argument("--fofi-type", default="forecast", choices=("forecast", "projection"))
    ap.add_argument("--answers", help="JSON list of {driver, value, source, citation, confidence, notes[, scenario, from, to]}")
    ap.add_argument("--out")
    a = ap.parse_args(argv)

    h = json.load(open(os.path.join(a.history, "_handoff", "history.json"), encoding="utf-8"))
    pack = json.load(open(os.path.join(ROOT, "packs", a.pack, "pack.json"), encoding="utf-8"))
    client_dir = os.path.dirname(os.path.dirname(os.path.normpath(a.history)))
    prof_path = os.path.join(client_dir, "Client-Profile.json")
    prof = json.load(open(prof_path, encoding="utf-8")) if os.path.exists(prof_path) else {}
    if not prof:
        print(f"[{MODULE}] WARN: no Client-Profile.json at {client_dir}; company category, cashless status and WPPF "
              "must be set in 00_Plan_Setup before the engine runs")
    hist_src = f"Review history {h['engagement']} ({h['source']})"
    last = h["periods"][-1]
    start = a.start or periods_from(last, 2)[1]
    P = periods_from(start, a.periods)
    by_month = {}
    for m in h["monthly"][-12:]:
        by_month[int(m["period"][5:7])] = m
    if len(by_month) < 12:
        print(f"[{MODULE}] WARN: history covers {len(by_month)} calendar months; months without history get "
              "PLACEHOLDER *_py values")
    M = h["monthly"]
    bs = h["monthly_balance_sheet"]
    cb = h["closing_balance_sheet"]
    rev3 = sum(x["revenue"] for x in M[-3:]) / len(M[-3:])
    cogs3 = sum(x["cogs"] for x in M[-3:]) / len(M[-3:])
    rev12 = sum(x["revenue"] for x in M[-12:])
    cogs12 = sum(x["cogs"] for x in M[-12:])
    n = len(bs)
    capex_m = ((bs[-1]["ppe_net"] - bs[0]["ppe_net"]) + sum(x["da"] for x in M[1:])) / max(1, n - 1)
    amort_m = max(0.0, (bs[0]["term_loan"] - bs[-1]["term_loan"]) / max(1, n - 1))

    R = []  # register rows

    def row(driver, value, source, citation="", confidence="HIGH", notes="", scenario="All", frm=None, to=None):
        R.append([driver, scenario, frm, to, value, None, source, citation, confidence, notes])

    for drv, line in pack.get("history_map", {}).items():
        if drv.startswith("_"):
            continue
        for p in P:
            hm = by_month.get(int(p[5:7]))
            if hm is None:
                row(drv, 0, "PLACEHOLDER", "", "LOW", "No history for this calendar month", frm=p, to=p)
            else:
                row(drv, round(hm[line], 2), "CLIENT-DATA", f"{hist_src}, {hm['period']}", "HIGH", frm=p, to=p)
    row("cogs_pct", round(cogs12 / rev12, 6), "CLIENT-DATA", f"{hist_src}: cost of sales / revenue, last 12 months", "HIGH")
    for g in ("revenue_growth", "sm_growth", "rd_growth", "ga_growth"):
        row(g, 0, "PLACEHOLDER", "", "LOW", "Management to set at the Plan checkpoint")
    row("maintenance_capex", round(capex_m, 2), "CLIENT-DATA", f"{hist_src}: change in net PP&E plus depreciation, monthly average",
        "MEDIUM", "Derived; split by tax-depreciation class not available in the ledger")
    row("it_capex", 0, "CLIENT-DATA", f"{hist_src}: no separate computer-hardware accounts", "MEDIUM")
    row("dso_days", round(cb["ar"] / rev3 * DAYS, 2) if rev3 else 0, "CLIENT-DATA",
        f"{hist_src}: closing receivables / last-3-month revenue", "MEDIUM")
    row("dio_days", round(cb["inventory"] / cogs3 * DAYS, 2) if cogs3 else 0, "CLIENT-DATA",
        f"{hist_src}: closing inventory / last-3-month cost of sales", "MEDIUM")
    row("dpo_days", round(cb["ap"] / cogs3 * DAYS, 2) if cogs3 else 0, "CLIENT-DATA",
        f"{hist_src}: closing payables and accruals / last-3-month cost of sales", "MEDIUM", "Includes accruals")
    row("prepaid", round(cb["prepaid"], 2), "CLIENT-DATA", f"{hist_src}: closing prepaid expenses", "HIGH", "Held flat")
    row("term_amort", round(amort_m, 2), "CLIENT-DATA", f"{hist_src}: average monthly reduction in the term loan", "MEDIUM")
    for d, note in (("term_rate", "Rate from the loan agreement"), ("revolver_rate", "Rate from the revolver agreement"),
                    ("cash_rate", "Rate earned on deposits"), ("dividends", "Planned dividends"),
                    ("equity_issued", "Planned share issues")):
        row(d, 0, "PLACEHOLDER", "", "LOW", note)

    applied = []
    if a.answers:
        for ans in json.load(open(a.answers, encoding="utf-8")):
            scen = ans.get("scenario", "All")
            if scen in ("All", "Base") and not ans.get("from"):
                R[:] = [r for r in R if not (r[0] == ans["driver"] and r[6] == "PLACEHOLDER")]
            R.append([ans["driver"], scen, ans.get("from"), ans.get("to"), ans["value"], ans.get("unit"),
                      ans.get("source", "MANAGEMENT"), ans.get("citation", ""), ans.get("confidence", "MEDIUM"),
                      ans.get("notes", "Answered at the Plan checkpoint")])
            applied.append(ans["driver"])

    setup = [("engagement_id", a.engagement), ("client_name", h["entity_name"]), ("entity_code", h["entity"]),
             ("plan_title", f"Budget {P[0][:4]}" if a.periods == 12 else f"Plan {P[0]} to {P[-1]}"),
             ("pack", a.pack), ("company_category", prof.get("company_category", "non_listed_company")),
             ("cashless", "yes" if prof.get("cashless") else "no"),
             ("turnover_tax_category", prof.get("turnover_tax_category", "general")),
             ("commercial_production_start", prof.get("commercial_production_start") or None),
             ("exempt_income_share", prof.get("exempt_income_share", 0.0)),
             ("wppf_applies", "yes" if prof.get("wppf_applies", True) else "no"),
             ("framework", prof.get("framework") or h["framework"]),
             ("tax_method", prof.get("income_tax_method", "deferred")),
             ("currency", h["currency"]), ("fiscal_year_start_month", int(prof.get("income_year_start_month", 7))), ("start_period", P[0]), ("periods", a.periods),
             ("fofi_type", a.fofi_type), ("min_cash", a.min_cash), ("revolver_limit", a.revolver_limit),
             ("min_dscr", a.min_dscr), ("sensitivity_materiality_pct_of_ebitda", 0.05),
             ("source_history", f"{h['engagement']} history.json ({h['source']})")]
    opening = [(k, round(cb.get(k, 0.0), 2)) for k in ("cash", "ar", "inventory", "prepaid", "ap", "tax_payable", "term_loan",
                                                      "revolver", "share_capital", "retained_earnings")]
    opening += [("wppf_payable", 0), ("deferred_tax", 0), ("loss_pool", 0), ("tot_credit", 0)]
    fixed = [("PM", round(cb["ppe_cost"], 2), round(cb["ppe_net"], 2), round(cb["ppe_net"], 2),
              "Tax WDV set equal to NBV as a PLACEHOLDER: replace with the closing written-down value from the "
              "last tax return's depreciation schedule"),
             ("COMP", 0, 0, 0, "No computer-hardware class in the ledger")]

    wb = openpyxl.Workbook()
    hdr = PatternFill("solid", fgColor="D9E1F2")

    def sheet(name, header, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = name
        ws.append(header)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), hdr
        for r in rows:
            ws.append(list(r))
        return ws

    sheet("00_Plan_Setup", ["Key", "Value", "Notes"], [(k, v, "") for k, v in setup], first=True)
    sheet("01_Opening_Balance_Sheet", ["Line", "Value"], opening)
    sheet("02_Fixed_Assets_Opening", ["Class", "Gross cost", "NBV", "Tax WDV", "Notes"], fixed)
    sheet("03_Assumptions", ["Driver", "Scenario", "From", "To", "Value", "Unit", "Source", "Citation", "Confidence", "Notes"], R)
    sheet("04_Seasonality", ["Month", "Index"], [(m, 1.0) for m in range(1, 13)])
    if not a.out:
        ins, _, _ = brlib.resolve_paths(create=True) if not a.client else (os.path.join(client_dir, "Input"), None, None)
        a.out = os.path.join(ins, f"{a.engagement}_Plan_Input.xlsx")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    written = brlib.safe_save(wb.save, a.out)
    ph = sorted({r[0] for r in R if r[6] == "PLACEHOLDER"})
    print(f"[{MODULE}] Plan input from history {h['engagement']}: {written}")
    print(f"[{MODULE}] {len(R)} assumption rows; answers applied: {', '.join(applied) or 'none'}")
    print(f"[{MODULE}] Still PLACEHOLDER (ask management at the checkpoint): {', '.join(ph) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
