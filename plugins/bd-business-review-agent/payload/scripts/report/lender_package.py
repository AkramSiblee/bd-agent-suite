"""Reporting module (5): lender package (credit application support) from a Plan engagement.

Reads only hand-offs: <engagement>/_handoff/projection.json and assumptions.json (Plan), the review history the plan
was built from if any (history.json), and the client's latest 13-week cash flow if one exists (any engagement with
_handoff/cash13.json). Calculates nothing new. Writes <engagement>/3_Plan/<engagement>_Lender_Package_<CCY>.docx.

Sections: request, business, historical results (or what to attach), projections, balance sheet, debt service and
covenants by scenario (DSCR and funded debt / EBITDA at every test date), liquidity (facility use, funding gaps,
13-week outlook), sensitivities, key assumptions and evidence, basis of preparation.

    python scripts/report/lender_package.py <engagement_root>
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
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from plan_report import _load_labels, label  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

SC = ("Base", "Downside", "Upside")
MON = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def n(v):
    return f"{v:,.0f}"


def x(v):
    return "n/m" if v is None or v >= 99 else f"{v:.2f}x"


def ml(p):
    return f"{MON[int(p[5:7])]} {p[:4]}"


def dd(iso):
    d = dt.date.fromisoformat(str(iso)[:10])
    return f"{d.day} {d:%b %Y}"


def build(root):
    pj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
    aj = json.load(open(os.path.join(root, "_handoff", "assumptions.json"), encoding="utf-8"))
    _load_labels(pj)
    prof = firm_profile()
    eng, ccy, client = pj["engagement"], pj["currency"], pj["client"]
    brief = pj.get("lender_brief") or {}
    A = {s: pj["scenarios"][s]["annual"] for s in SC}
    fys = sorted(A["Base"])
    tfys = fys if len(fys) <= 8 else sorted(set(fys[:3] + fys[3::5] + fys[-1:]))  # long horizons: sample years in tables
    st_ = pj["settings"]
    stamp = reporting_stamp("Plan", eng, pj["generated"], ["Lender package"])
    fofi = "fofi_projection" if pj["fofi_type"] == "projection" else "fofi_forecast"
    outputs = os.path.dirname(os.path.normpath(root))

    M = MemoDoc(prof)
    para, bullet, table, H = M.para, M.bullet, M.table, M.doc.add_heading
    M.cover(client, "Credit application support: financial projections", [
        ("Request", brief.get("amount_requested") or "not stated (30_Lender_Brief)"),
        ("Projection period", f"FY{fys[0]}-FY{fys[-1]} ({pj['periods'][0]} to {pj['periods'][-1]}, monthly)"),
        ("Reporting currency", ccy), ("Accounting framework", f"{pj['framework']} (Bangladesh)"),
        ("Type", ("Projection: based on hypothetical assumptions; restricted distribution" if pj["fofi_type"] == "projection"
                  else "Forecast")),
        ("Prepared", f"{dd(pj['generated'])} by {prof['firm_name']} from information provided by management")])

    H("1. The request", 1)
    rows = [[k.replace("_", " ").capitalize(), str(brief.get(k) or "not stated")] for k in
            ("amount_requested", "facility_type", "purpose", "use_of_proceeds", "repayment_source", "security_offered")]
    table(["Item", "Detail"], rows, widths=[4, 12])
    H("2. The business", 1)
    para(str(brief.get("business_overview") or "Business overview not supplied (30_Lender_Brief)."))
    if brief.get("management"):
        bullet(" " + str(brief["management"]), "Management:")

    H("3. Historical results", 1)
    hist = None
    if pj.get("source_history"):
        hp = os.path.join(outputs, str(pj["source_history"]).split(" ")[0], "_handoff", "history.json")
        if os.path.exists(hp):
            hist = json.load(open(hp, encoding="utf-8"))
    if hist:
        Mh = hist["monthly"]
        rev, ni = sum(m["revenue"] for m in Mh), sum(m["net_income"] for m in Mh)
        para(f"From the firm's review of {hist['engagement']} ({hist['periods'][0]} to {hist['periods'][-1]}): revenue "
             f"{n(rev)} {ccy}, net income {n(ni)} {ccy}. Closing cash {n(hist['closing_balance_sheet']['cash'])}, term loan "
             f"{n(hist['closing_balance_sheet']['term_loan'])}, revolver {n(hist['closing_balance_sheet']['revolver'])} {ccy}.")
    else:
        para("The projections start from the opening balance sheet supplied by management. Attach the most recent annual "
             "financial statements (compiled, reviewed or audited) to this package; this module does not produce them.",
             italic=True)

    H("4. Projected results (Base case)", 1)
    rows = []
    for lab, k in (("Revenue", "revenue"), ("Gross margin", None), ("EBITDA", "ebitda"), ("Net income", "net_income"),
                   ("Free cash flow", "fcf"), ("Capital expenditures", "capex_total")):
        rows.append([lab] + ([f"{A['Base'][y]['gross_profit'] / A['Base'][y]['revenue'] * 100:.1f}%" if A['Base'][y]['revenue']
                              else "n/a" for y in tfys] if k is None else [n(A["Base"][y][k]) for y in tfys]))
    table([ccy] + [f"FY{y}" for y in tfys], rows, widths=[5] + [3] * len(tfys), bold_rows=(0, 2))
    H("5. Projected balance sheet (Base case, year-end)", 1)
    rows = [[lab] + [n(A["Base"][y][k]) for y in tfys] for lab, k in (
        ("Cash", "cash"), ("Accounts receivable", "ar"), ("Inventory", "inventory"), ("Property and equipment, net", "ppe_net"),
        ("Total assets", "total_assets"), ("Accounts payable", "ap"), ("Term loan", "term_loan"), ("Revolver", "revolver"),
        ("Total equity", "total_equity"))]
    table([ccy] + [f"FY{y}" for y in tfys], rows, widths=[5] + [3] * len(tfys), bold_rows=(4, 8))

    H("6. Debt service and covenants", 1)
    cov_b = pj["scenarios"]["Base"]["covenant"]
    lev_max = cov_b["leverage"]["maximum_allowed"]
    para(f"Covenants tested on the trailing 12 months at each quarter-end from month 12: debt service coverage (EBITDA less "
         f"cash taxes, over interest plus scheduled principal) of at least {cov_b['minimum_required']:.2f}x"
         + (f", and funded debt (term loan plus revolver) to EBITDA of at most {lev_max:.2f}x." if lev_max else "."))
    srows = []
    for s in SC:
        c = pj["scenarios"][s]["covenant"]
        srows.append([s, x(c["min_dscr"]), ", ".join(ml(p) for p in c["breaches"]) or "none",
                      x(c["leverage"]["max"]), ", ".join(ml(p) for p in c["leverage"]["breaches"]) or "none"])
    table(["Scenario", "Lowest DSCR", "DSCR breaches", "Highest debt / EBITDA", "Leverage breaches"], srows,
          widths=[2.4, 2.4, 5, 2.8, 5])
    tests = {p: d for p, d in cov_b["tested"]}
    levs = {p: v for p, v in cov_b["leverage"]["tested"]}
    table(["Base case test date", "DSCR", "Funded debt / EBITDA"], [[ml(p), x(tests[p]), x(levs.get(p))] for p in tests],
          widths=[5, 3, 4])

    H("7. Liquidity", 1)
    lim = st_["revolver_limit"]
    for s in SC:
        mo = pj["scenarios"][s]["monthly"]
        cap = [c for c in pj["checks"] if c["scenario"] == s and c["check"].startswith("Cash at or above")][0]
        bullet(f" peak revolver {n(max(mo['revolver'][1:]))} of {n(lim)} {ccy}; lowest cash {n(min(mo['cash'][1:]))} {ccy}; "
               + ("no funding gap." if cap["result"] == "PASS" else cap["detail"] + "."), f"{s}:")
    c13 = sorted(glob.glob(os.path.join(outputs, "*", "_handoff", "cash13.json")))
    if c13:
        c = json.load(open(c13[-1], encoding="utf-8"))
        b, sx = c["scenarios"]["Base"]["summary"], c["scenarios"]["Stress"]["summary"]
        para(f"Near-term outlook (13-week cash flow {c['engagement']}, {dd(c['start'])} to {dd(c['end'])}): lowest cash "
             f"{n(b['lowest_cash'])} {ccy}, peak revolver {n(b['peak_revolver'])} {ccy} on the current "
             f"{n(float(c['settings']['revolver_limit']))} {ccy} line; under the stress case "
             + (f"funding gap in {len(sx['gap_weeks'])} week(s)." if sx["gap_weeks"] else "no funding gap."))

    H("8. Sensitivities", 1)
    base_ni = sum(A["Base"][y]["net_income"] for y in fys)
    table(["Assumption (±10%)", "Cumulative net income at -10%", "at +10%", "Lowest cash at -10%"],
          [[label(s["driver"]), n(s["ni_down"]), n(s["ni_up"]), n(s["mincash_down"])] for s in pj["sensitivity"][:6]],
          widths=[6, 3.5, 3, 3.5])
    para(f"Base cumulative net income {n(base_ni)} {ccy}.", italic=True)

    H("9. Key assumptions and their evidence", 1)
    reg = [r for r in aj["register"] if r.get("type") == "User input" and r["scenario"] in ("All", "Base")]
    key = [r for r in reg if r["source"] in ("MANAGEMENT", "PLACEHOLDER")]
    table(["Assumption", "From", "Value", "Source", "Citation"],
          [[label(r["driver"]), str(r["from"] or "all")[:7], str(r["value"]), r["source"], (r["citation"] or r["engine_note"])[:55]]
           for r in key], widths=[5, 1.8, 2, 2.6, 5.5])
    ph = sorted({label(p["driver"]) for p in aj["placeholders"]})
    if ph:
        para("Assumptions without supporting evidence yet (PLACEHOLDER): " + "; ".join(ph) + ".", bold=True)

    bcp = os.path.join(root, "_handoff", "bank_credit.json")
    bk = json.load(open(bcp, encoding="utf-8")) if os.path.exists(bcp) else None
    H("10. Bangladesh Bank requirements (ICRRS and loan classification)", 1)
    if not bk:
        para("Not prepared: run scripts/report/bank_credit_pack.py on this engagement (needs the 31_Audited_History and "
             "32_Bank_Credit tabs) to add the ICRRS data, repayment and classification tests.", italic=True)
    else:
        para(f"Supporting data for the bank's Internal Credit Risk Rating (BRPD Circular 16/2018 as amended), sector "
             f"template '{bk['bank'].get('sector')}'. The bank rates the borrower: the quantitative score needs Bangladesh "
             f"Bank's sector benchmarks, which banks hold. Workbook: {bk['workbook']}.")
        lab = bk["labels"]
        show = [i for i, k in enumerate(bk["kinds"]) if k == "Audited"][-3:] + \
            [i for i, k in enumerate(bk["kinds"]) if k != "Audited"][:3]
        fmt = {"x": lambda v: f"{v:.2f}x", "pct": lambda v: f"{v * 100:.1f}%", "days": lambda v: f"{v:.0f}"}
        from bank_credit_pack import RATIOS
        rows = []
        for rid, name, _, w, _, _, _, f in RATIOS:
            rows.append([f"{name} ({rid}, {w})"] + [("n/m" if bk["ratios"][rid][i] is None else fmt[f](bk["ratios"][rid][i]))
                                                    + ("" if bk["flags"][rid][i] in ("OK", "n/m") else f" {bk['flags'][rid][i]}")
                                                    for i in show])
        table(["Indicator (weight)"] + [f"{lab[i]} {bk['kinds'][i][:4].lower()}." for i in show], rows,
              widths=[5.5] + [1.9] * len(show))
        para("Flags (Watch / Weak) use the firm's screening levels, not the bank's benchmarks. ICRRS para 1.10 c: for each "
             "flagged indicator the bank's relationship manager must explain how the risk is mitigated -- the engagement "
             "team should give that explanation with this package.", italic=True)
        para(f"Qualitative scorecard (indicative, pre-filled from facts the firm holds): {bk['qualitative_points']:g} of "
             f"{bk['qualitative_assessed_max']:g} points on the items assessed (40 in full); the bank scores it.")
        if bk.get("term_schedule"):
            s = bk["term_schedule"]
            tot_i = sum(r["interest"] for r in s["rows"])
            para(f"Term facility {n(s['amount'])} {ccy} at {s['rate'] * 100:.2f}%: {s['tenor_months']} months including "
                 f"{s['grace_months']} months' grace, {'equal instalments' if s['method'] == 'emi' else 'equal principal'}, "
                 f"{'quarterly' if s['freq_months'] == 3 else 'monthly'}; first payment {s['rows'][0]['period']}, last "
                 f"{s['rows'][-1]['period']}; total interest {n(tot_i)} {ccy}.")
        if bk.get("drawing_power"):
            d = bk["drawing_power"]
            para(f"Cash-credit drawing power (limit {n(d['limit'])} {ccy}; margins {d['margin_stock']:.0%} on stock, "
                 f"{d['margin_receivables']:.0%} on receivables): peak use {n(d['peak_use'])} {ccy}, lowest headroom "
                 f"{n(d['min_headroom'])} {ccy}; "
                 + ("use within drawing power every month." if not d["months_over"] else
                    f"use above drawing power in {', '.join(d['months_over'][:6])}."))
        table(["Check the bank will apply", "Result", "Detail"],
              [[c["check"], c["result"], c["detail"][:160]] for c in bk["checks"]], widths=[5, 1.8, 9.2])

    H("11. Basis of preparation", 1)
    for k in (fofi, "management_information", "tax_estimates"):
        bullet(" " + prof["disclaimers"][k])
    bullet(f" Figures from the Plan model {pj['workbook']} (formula-driven; Excel recalculation verified against the engine). "
           f"Industry pack {pj['pack']}; tax table entries {', '.join(pj['tax_entries'])}.")
    M.footer([f"{client} | Credit application support | FY{fys[0]}-FY{fys[-1]} | {ccy} | {pj['framework']} | "
              + ("Projection - restricted distribution" if pj["fofi_type"] == "projection" else "Forecast"), stamp])
    path = M.save(os.path.join(root, "3_Plan", f"{eng}_Lender_Package_{ccy}.docx"))
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "lender_package",
                                 "inputs": ["_handoff/projection.json", "_handoff/assumptions.json"]
                                 + (["13-week cash13.json"] if c13 else []), "outputs": [os.path.relpath(path, root)],
                                 "result": "BUILT", "type": "⚙ Script"})
    print("Lender package:", path)
    return path


if __name__ == "__main__":
    build(sys.argv[1])
