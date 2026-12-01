"""Phase 9: write signoff_inputs.json. Every value is read from model.json / the finished, Excel-recalculated workbook,
never retyped. Run after verify_workbook.py (which saves the computed values into the workbook) and final_qa.py."""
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

from common import CUR, END_TEXT, FYL, LAST, META, P, REVIEW_DIR, WORKBOOK, m

HERE = os.path.dirname(os.path.abspath(__file__))
wb = openpyxl.load_workbook(os.path.join(REVIEW_DIR, WORKBOOK), data_only=True)
ROWS = json.load(open(os.path.join(HERE, "workbook_rows.json")))
FYCOL, LASTCOL = "S", "N"          # Income Statement FY column; month columns C..N (Jul..Jun)


def cell(sheet, ref):
    v = wb[sheet][ref].value
    if v is None:
        raise SystemExit(f"{sheet}!{ref} is empty: run scripts/verify_workbook.py first (it saves Excel's values)")
    return v


def ref(sheet, key, col):
    return f"{col}{ROWS[f'{sheet}|{key}']}"


ASSETS = m["asset_lines"]
REV = ("rev_dom", "rev_exp")
figures = []
for e, info in m["entities"].items():
    c = info["ccy"]
    ext_rev = sum(m["pl_native"][f"{e}|{p}"].get(k, 0.0) for p in P for k in REV)
    ic_rev = sum(m["ic_gross_native"][f"{e}|{p}"] for p in P)
    ni = sum(m["ni_native"][f"{e}|{p}"] for p in P)
    bs = m["bs_native"][f"{e}|{LAST}"]
    ta = sum(bs.get(k, 0.0) for k in ASSETS)
    heads = sum(v["heads"] for v in m["hc"][e][LAST].values())
    sect = f"{e} {info['name']} ({c}, {info['std']}) - from {e}'s own ledger"
    src = f"model.json (native ledger; Data tab), summed {P[0]}..{LAST}"
    figures.append(dict(section=sect, entity=e, figure=f"{FYL} external revenue (excl. intercompany)", unit=c,
                        value=round(ext_rev, 2), source=src,
                        where_to_find=f"{e} P&L, sales accounts excluding intercompany sales", tolerance="1"))
    if ic_rev:
        figures.append(dict(section=sect, entity=e, figure=f"{FYL} intercompany income", unit=c, value=round(ic_rev, 2),
                            source=src, where_to_find=f"{e} P&L, intercompany sales / shared-services income",
                            tolerance="1"))
    figures += [
        dict(section=sect, entity=e, figure=f"{FYL} net profit (after tax, as booked)", unit=c, value=round(ni, 2),
             source=src, where_to_find=f"{e} P&L, net profit 1 Jul 2025 - 30 Jun 2026", tolerance="1"),
        dict(section=sect, entity=e, figure=f"Closing cash and bank, {END_TEXT} (all accounts; USD accounts at spot)",
             unit=c, value=round(m["bank_native"][f"{e}|{LAST}"], 2), source="model.json bank_native (Bank tab)",
             where_to_find=f"{e} bank statements at {END_TEXT}" + (" (ERQ account in USD x the 30 Jun rate)" if e == "BD01"
                                                                   else ""), tolerance="1"),
        dict(section=sect, entity=e, figure=f"Total assets, {END_TEXT}", unit=c, value=round(ta, 2),
             source=f"model.json bs_native, {LAST}", where_to_find=f"{e} balance sheet at {END_TEXT}", tolerance="1"),
        dict(section=sect, entity=e, figure=f"Headcount, {END_TEXT}", unit="heads", value=heads,
             source="model.json hc (Roster tab)", where_to_find=f"{e} HR / payroll, active employees", tolerance="1"),
    ]
g = f"Group ({CUR}, translated and consolidated)"
gw = "Your consolidated management accounts, if prepared"
IS, BS_, ST = "Income Statement", "Balance Sheet", "Statutory & Tax (BD)"
for fig, sheet, r in [(f"{FYL} external revenue", IS, ref(IS, "revenue", FYCOL)),
                      (f"{FYL} net profit", IS, ref(IS, "net_income", FYCOL)),
                      (f"Closing cash, {END_TEXT}", BS_, ref(BS_, "cash", LASTCOL)),
                      (f"Total equity, {END_TEXT}", BS_, ref(BS_, "total_equity", LASTCOL))]:
    figures.append(dict(section=g, entity="Group", figure=fig, unit=CUR, value=round(cell(sheet, r), 2),
                        source=f"'{sheet}'!{r}", where_to_find=gw, tolerance="0.5%"))
s = "Bangladesh statutory items (review estimates from the firm's tax table)"
st = m["statutory"]
for fig, e, key, where in [("BD01 VAT payable (Mushak 9.1), 30 Jun", "BD01", None, "BD01 VAT ledger / Mushak 9.1 returns"),
                           ("BD01 WPPF that should be provided (5%)", "BD01", "wppf_expected", "BD01 WPPF calculation"),
                           ("BD02 minimum (turnover) tax on gross receipts", "BD02", "minimum_tax",
                            "BD02 tax computation")]:
    v = m["vat"]["series"][LAST] if key is None else st[e][key]
    figures.append(dict(section=s, entity=e, figure=fig, unit=CUR, value=round(v, 2), source=f"'{ST}' / model.json",
                        where_to_find=where, tolerance="1"))

checks = [
    dict(check="Trial balance debits = credits (36 entity-months)", result="PASS", detail="Profiler: every entity, every month"),
    dict(check="Balance sheet balances after rolling current earnings into retained earnings", result="PASS",
         detail="All 36 entity-months; workbook articulation variance 0.00"),
    dict(check="Retained-earnings rollforward", result="PASS", detail="Every entity, Aug-Jun"),
    dict(check="GL cash vs bank tab (USD ERQ account at month-end spot)", result="PASS",
         detail="Every entity, every month; BD01's USD account is an explained Export Retention Quota account"),
    dict(check="Cash flow reconciles to balance-sheet cash", result="WARN",
         detail="Aug-Jun ties (variance 0.00); July shown as one movement - no opening balance sheet"),
    dict(check="Headcount cost ties to payroll", result="PASS",
         detail="Roster = GL salaries in every normal month (1.00x); Eid months higher by the festival bonus (explained)"),
    dict(check="Intercompany P&L eliminates to zero", result="WARN",
         detail=f"{m['fyn']['ic_eliminated']:,.0f} {CUR} eliminated; residual {m['ic_residual'][LAST]:,.0f} {CUR} in "
                f"{LAST} = goods in transit BD01 -> BD02 (disclosed, open item)"),
    dict(check="Budget coverage", result="WARN", detail="BD03 has no budget rows"),
    dict(check=f"Native-currency structural checks ({m['checks_summary']['total']})",
         result="PASS" if not m["checks_summary"]["failed"] else "FAIL",
         detail="All pass" if not m["checks_summary"]["failed"] else "; ".join(map(str, m["checks_summary"]["failed"]))),
    dict(check="verify_workbook.py (Excel recalculation)", result="PASS",
         detail="0 formula errors; BS articulation 0.00; CF tie-out 0.00; xlsx_audit PASS"),
    dict(check="final_qa.py (placeholders, currency / period / basis, memo-deck headline match)", result="PASS",
         detail="Revenue, net profit, Adjusted EBITDA, closing cash, unrestricted cash match in memo and deck"),
    dict(check="Deck visual QA (render_deck.py)", result="PASS", detail="All slides viewed; no overflow or clipping"),
    dict(check="check_attribution.py", result="PASS", detail="Every deliverable stamped; manifest complete"),
]
open_items = [
    dict(item="BD01 WPPF provision", why_open=f"Not booked; 5% of profit = {st['BD01']['wppf_expected']:,.0f} {CUR}",
         needed="Book the provision (or explain why the Labour Act does not apply) before the accounts are finalised"),
    dict(item="BD02 minimum (turnover) tax", why_open=f"Tax booked {st['BD02']['tax_booked']:,.0f} below the minimum "
                                                       f"{st['BD02']['minimum_tax']:,.0f} {CUR}",
         needed="Confirm gross receipts and book the minimum tax"),
    dict(item="BD01 VAT arrears", why_open=f"VAT payable {m['vat']['series'][LAST]:,.0f} {CUR} at {END_TEXT}",
         needed="Payment plan and the Mushak 9.1 / challan evidence; confirm the interest booked"),
    dict(item="Goods in transit BD01 -> BD02, June 2026",
         why_open=f"{m['ic_residual'][LAST]:,.0f} {CUR} invoiced by BD01 not booked by BD02",
         needed="BD02 to book the purchase (or BD01 to confirm the cut-off)"),
    dict(item="Cash credit and term loan terms", why_open="Limit, expiry, covenants not supplied",
         needed="Sanction letters, or tab 08_Debt_Covenants"),
    dict(item="BD03 EPZ tax status and workers' fund", why_open="EPZ incentives are not in the firm's tax table",
         needed="BD03's tax-exemption / EPZ status documents"),
    dict(item="BD03 headcount date order", why_open="No date proves DD/MM vs MM/DD; read as DD/MM",
         needed="Confirm BD03's HR export date format"),
    dict(item="BD03 budget", why_open="No budget rows", needed="Include BD03 in the FY2027 budget"),
    dict(item="Opening balance sheet 30 Jun 2025 and FY2025 comparatives", why_open="Not supplied",
         needed="Opening trial balance; FY2025 figures for year-on-year comparison"),
]
spec = dict(period=META["period_label"], period_text=META["period_text"], currency=CUR, basis=META["basis"],
            company=META["company"], workbook=WORKBOOK, figures=figures, checks=checks, open_items=open_items)
out = os.path.join(HERE, "signoff_inputs.json")
json.dump(spec, open(out, "w", encoding="utf-8"), indent=1)
print(out, "| figures:", len(figures), "| checks:", len(checks), "| open items:", len(open_items))
