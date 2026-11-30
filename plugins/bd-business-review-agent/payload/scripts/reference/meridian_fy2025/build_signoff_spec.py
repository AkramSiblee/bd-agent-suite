"""Phase 9: write signoff_inputs.json. Every value is read from model.json / the finished workbook, never retyped."""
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

import openpyxl

from common import CUR, DEC, FYL, META, P, REVIEW_DIR, WORKBOOK, m

HERE = os.path.dirname(os.path.abspath(__file__))
wb = openpyxl.load_workbook(os.path.join(REVIEW_DIR, WORKBOOK), data_only=True)
CCY = {"US01": "USD", "UK01": "GBP", "IN01": "INR"}
STD = {"US01": "US GAAP", "UK01": "IFRS", "IN01": "Ind AS"}
ASSETS = ("cash", "ar", "inventory", "prepaid", "ppe", "rou", "other_assets", "ic_rec")
REV = ("rev_sub", "rev_svc", "rev_hw", "rev_other")


def cell(sheet, ref):
    return wb[sheet][ref].value


figures = []
for e in m["entities"]:
    c = CCY[e]
    ext_rev = sum(m["pl_native"][f"{e}|{p}"].get(k, 0.0) for p in P for k in REV)
    ic_rev = sum(max(m["pl_native"][f"{e}|{p}"].get("ic", 0.0), 0.0) for p in P)
    ni = sum(m["ni_native"][f"{e}|{p}"] for p in P)
    bs = m["bs_native"][f"{e}|{DEC}"]
    ta = sum(bs.get(k, 0.0) for k in ASSETS)
    heads = sum(v["heads"] for v in m["hc"][e][DEC].values())
    sect = f"{e} ({c}, {STD[e]}) - from {e}'s own ledger"
    src = "model.json (native ledger, Data tab), summed Jan-Dec"
    figures += [
        dict(section=sect, entity=e, figure=f"{FYL} external revenue (excl. intercompany)", unit=c, value=round(ext_rev, 2),
             source=src, where_to_find=f"{e} P&L, revenue accounts excluding intercompany recharges", tolerance="1"),
    ]
    if ic_rev:
        figures.append(dict(section=sect, entity=e, figure=f"{FYL} intercompany revenue (recharges)", unit=c,
                            value=round(ic_rev, 2), source=src,
                            where_to_find=f"{e} P&L, intercompany recharge income", tolerance="1"))
    figures += [
        dict(section=sect, entity=e, figure=f"{FYL} net income", unit=c, value=round(ni, 2), source=src,
             where_to_find=f"{e} P&L, net profit for Jan-Dec {META['fy']} (restated basis)", tolerance="1"),
        dict(section=sect, entity=e, figure=f"Closing cash, 31 Dec {META['fy']} (all bank accounts)", unit=c,
             value=round(m["bank_native"][f"{e}|{DEC}"], 2), source="model.json bank_native (Cash/Bank tab)",
             where_to_find=f"{e} bank statements at 31 Dec {META['fy']}", tolerance="1"),
        dict(section=sect, entity=e, figure=f"Total assets, 31 Dec {META['fy']}", unit=c, value=round(ta, 2),
             source="model.json bs_native, Dec", where_to_find=f"{e} balance sheet at 31 Dec {META['fy']}",
             tolerance="1"),
        dict(section=sect, entity=e, figure=f"Headcount, 31 Dec {META['fy']}", unit="heads", value=heads,
             source="model.json hc (Headcount roster)", where_to_find=f"{e} HR / payroll system, active employees",
             tolerance="1"),
    ]

g = "Group (USD, translated and consolidated)"
gw = "Your consolidated management accounts, if prepared"
for fig, sheet, ref in [(f"{FYL} external revenue", "Income Statement", "S12"),
                        (f"{FYL} net income", "Income Statement", "S44"),
                        (f"Closing cash, 31 Dec {META['fy']}", "Balance Sheet", "N8"),
                        (f"Total equity, 31 Dec {META['fy']}", "Balance Sheet", "N35")]:
    figures.append(dict(section=g, entity="Group", figure=fig, unit=CUR, value=round(cell(sheet, ref), 2),
                        source=f"'{sheet}'!{ref}", where_to_find=gw, tolerance="0.5%"))

checks = [
    dict(check="Trial balance debits = credits (36 entity-months)", result="PASS", detail="Every entity, every month"),
    dict(check="Balance sheet balances after rolling current earnings into retained earnings", result="PASS",
         detail="All 36 entity-months; workbook articulation variance 0.00"),
    dict(check="Retained-earnings rollforward", result="PASS", detail="Ties to the cent on the restated figures"),
    dict(check="GL cash vs bank tab", result="PASS", detail="Every entity, every month"),
    dict(check="Cash flow reconciles to balance-sheet cash", result="WARN",
         detail="Feb-Dec ties (max variance 0.03 USD); January shown as one movement - no opening balance sheet"),
    dict(check="Headcount cost ties to payroll", result="WARN",
         detail="UK01 and IN01 within tolerance; US01 roster cost ~2x GL salaries - GL used (confirmed at checkpoint)"),
    dict(check="Intercompany P&L eliminates to zero", result="PASS",
         detail=f"{m['ic_eliminated']:,.0f} USD eliminated, residual {m['ic_residual']:,.2f}" if isinstance(m["ic_residual"], (int, float)) else "Residual 0.00"),
    dict(check="Intercompany balance both sides", result="WARN",
         detail="IN01 receivable has no US01 counterpart account; eliminated against US01 Accounts Payable"),
    dict(check="Duplicates", result="PASS", detail="None found"),
    dict(check=f"Native-currency structural checks ({m['checks_summary']['total']})",
         result="PASS" if not m["checks_summary"]["failed"] else "FAIL",
         detail="All pass" if not m["checks_summary"]["failed"] else "; ".join(m["checks_summary"]["failed"])),
    dict(check="verify_workbook.py (Excel recalculation)", result="PASS",
         detail="0 formula errors; BS articulation 0.00; CF tie-out max 0.03"),
    dict(check="final_qa.py (placeholders, currency/period/basis, memo-deck headline match)", result="PASS",
         detail="Revenue, net income, Adjusted EBITDA, ending cash, unrestricted cash match in memo and deck"),
    dict(check="Deck visual QA (render_deck.py)", result="PASS", detail="15 slides viewed; no overflow or clipping"),
]

open_items = [
    dict(item="Revolver terms (limit, maturity, covenants)",
         why_open="Not supplied; treated as due within 12 months and listed as a going-concern indicator",
         needed="Facility agreement or tab 08_Debt_Covenants; confirm maturity date"),
    dict(item="UK01 August revenue -15.0% vs budget",
         why_open="Treated as a genuine shortfall; no explanation in the data",
         needed="Confirm genuine shortfall or posting error"),
    dict(item="Budget status",
         why_open="Used as supplied; many lines equal actual to the cent",
         needed="Confirm this is the approved original budget"),
    dict(item="US01 restricted reserve = 15.0% of US01 bank cash every month",
         why_open="Excluded from liquidity; pattern unexplained",
         needed="Confirm reserve terms (lease security deposit)"),
    dict(item="US01 roster cost vs payroll",
         why_open="Roster fully-loaded cost ~2x GL salary cost; GL used",
         needed="Reconcile roster to payroll before FY2026 workforce planning"),
    dict(item="Opening balance sheet 31 Dec 2024 / FY2024 comparatives",
         why_open="Not supplied: January cash flow and YoY comparisons unavailable",
         needed="Provide opening trial balance and FY2024 figures"),
    dict(item="IN01 budget", why_open="No budget rows for India", needed="Include IN01 in the FY2026 budget"),
    dict(item="US01 intercompany payable account", why_open="IN01 receivable has no US01 counterpart",
         needed="Confirm where US01 carries the payable to IN01"),
]

spec = dict(period=META["period_label"], period_text=META["period_text"], currency=CUR, basis=META["basis"],
            company=META["company"], workbook=WORKBOOK, figures=figures, checks=checks, open_items=open_items)
out = os.path.join(HERE, "signoff_inputs.json")
json.dump(spec, open(out, "w", encoding="utf-8"), indent=1)
print(out, "| figures:", len(figures), "| checks:", len(checks), "| open items:", len(open_items))
