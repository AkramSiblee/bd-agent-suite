"""Reporting module (5): memo and deck for a Value module engagement.

Reads only _handoff/valuation.json (and projection.json for labels). Calculates nothing new. Writes into the Value
folder (design spec 4.1):
  <engagement>/4_Value/<engagement>_Value_Memo_<CCY>.docx
  <engagement>/4_Value/<engagement>_Value_Deck_<CCY>.pptx

    python scripts/report/value_report.py <engagement_root>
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
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

METHODS = (("dcf", "Discounted cash flow"), ("ccf", "Capitalized cash flow"), ("market", "Market (EV / EBITDA)"))


def n(v):
    return f"{v:,.0f}"


def pct(v, dp=2):
    return f"{v * 100:.{dp}f}%"


def d(iso):
    x = dt.date.fromisoformat(str(iso)[:10])
    return f"{x.day} {x:%b %Y}"


def build_project(root, v, pj, prof, as_of=None):
    """Project-finance approach (solar and other project packs): returns, LCOE, scorecard."""
    eng, ccy, client = v["engagement"], v["currency"], v["client"]
    st = reporting_stamp("Value", eng, as_of or v["generated"])
    R, W, H = v["results"], v["wacc"], v["hurdles"]
    rows = v["annual"]
    span = f"FY{rows[0]['year']}-FY{rows[-1]['year']}"
    failed = [x for x in v["scorecard"] if x["result"] == "NOT MET"]
    out_dir = os.path.join(root, "4_Value")
    M = MemoDoc(prof)
    para, bullet, table = M.para, M.bullet, M.table
    M.cover(client, "Project returns and evaluation", [
        ("Project life", f"{span} ({pj['periods'][0]} to {pj['periods'][-1]}, monthly)"), ("Reporting currency", ccy),
        ("Accounting framework", f"{pj['framework']} (Bangladesh)"),
        ("Source projection", f"Plan module, {v['scenario']} scenario ({pj['fofi_type']})"),
        ("Prepared", f"{d(v['generated'])}, from the Value model {v['workbook']}"),
        ("Professional framing", v["framing"]), ("Independence screen", v["independence"])])
    M.doc.add_heading("1. Summary", 1)
    table(["Measure", "Result", "Hurdle / basis"], [
        ["Project IRR (unlevered, after tax)", pct(R["irr_project"]), f"hurdle {pct(H['project_irr'])}"],
        ["Project NPV at WACC", f"{n(R['npv_project'])} {ccy}", f"WACC {pct(W['wacc'])}"],
        ["Equity IRR", pct(R["irr_equity"]), f"hurdle {pct(H['equity_irr'])}"],
        ["Equity NPV at cost of equity", f"{n(R['npv_equity'])} {ccy}", f"cost of equity {pct(W['ke'])}"],
        ["Levelized cost of energy", f"{R['lcoe']:,.2f} {ccy}/MWh", "nominal, pre-tax, at WACC"],
        ["Equity payback year", str(R.get("payback_year") or "not reached"), ""]], widths=[7, 4, 5])
    para(f"Evaluation: {v['verdict']}. {v['verdict_text']}", bold=True)
    for x in failed:
        bullet(f" {x['criterion']} ({x['detail']}). What would fix it: {x['fix']}.", f"{x['id']} ({x['type']}):")
    M.doc.add_heading("2. Cash flows (selected years)", 1)
    sel = rows if len(rows) <= 8 else [rows[i] for i in sorted(set(list(range(3)) + list(range(3, len(rows), 5)) + [len(rows) - 1]))]
    table([ccy] + [f"FY{x['year']}" for x in sel],
          [["Generation (MWh)"] + [n(x["mwh"]) for x in sel], ["Project cash flow"] + [n(x["pcf"]) for x in sel],
           ["Equity cash flow"] + [n(x["ecf"]) for x in sel], ["Capex"] + [n(x["capex"]) for x in sel],
           ["Grants collected"] + [n(x["itc"]) for x in sel]], widths=[4] + [2.2] * len(sel))
    M.doc.add_heading("3. Method and limits", 1)
    for t in ("Project cash flow = cash from operations + interest paid - interest received + cash from investing (capex less "
              "investment tax credits collected). Taxes are those of the financed project, so the interest tax shield is "
              "included (a small overstatement of unlevered value).",
              "Equity cash flow = cash from operations + cash from investing + net debt drawn; opening cash is treated as equity "
              "contributed at the start. Distributions are measured as cash available, not as declared.",
              "No terminal value: the project ends with its useful life. Decommissioning costs and salvage are not modelled.",
              "LCOE = present value of capex net of grants plus operating costs, divided by the present value of generation."):
        bullet(" " + t)
    M.footer([f"{client} | Project returns {span} | {ccy} | {pj['framework']} | Not a valuation report", st])
    memo = M.save(os.path.join(out_dir, f"{eng}_Value_Memo_{ccy}.docx"))
    D = Deck(prof, f"{client}  |  Project returns {span}  |  {ccy}  |  {pj['framework']}  |  Not a valuation report")
    s = D.new_slide(None, dark=True)
    D.tb(s, 0.6, 0.6, 12, 0.6, client.upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9))
    D.tb(s, 0.6, 1.1, 12, 1.0, "Project returns and evaluation", 38, True, D.WHITE, D.HEAD)
    for i, (val, lab) in enumerate([(pct(R["irr_project"]), f"Project IRR (hurdle {pct(H['project_irr'])})"),
                                    (pct(R["irr_equity"]), f"Equity IRR (hurdle {pct(H['equity_irr'])})"),
                                    (f"{R['lcoe']:,.0f}", f"LCOE ({ccy}/MWh)"), (v["verdict"], "Evaluation")]):
        D.stat(s, 0.6 + i * 3.1, 3.2, 2.9, 1.7, val, lab, fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT,
               vsize=22 if i < 3 else 15)
    D.tb(s, 0.6, 5.3, 12.1, 1.2, v["framing"], 13, False, D.WHITE, italic=True)
    D.stamp_note(s, st, dark=True)
    s = D.new_slide("Cash flows over the project life", f"{ccy}; project (unlevered) and equity")
    D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [f"{x['year']}" for x in rows],
            [("Project cash flow", [x["pcf"] for x in rows]), ("Equity cash flow", [x["ecf"] for x in rows])],
            0.6, 1.75, 12.1, 5.0)
    s = D.new_slide(f"Evaluation: {v['verdict']}", v["verdict_text"])
    D.table(s, 0.6, 1.9, 12.1, [["#", "Criterion", "Result", "What would fix it"]] +
            [[x["id"], x["criterion"], x["result"], x["fix"] or "-"] for x in v["scorecard"]],
            [0.5, 5.0, 1.3, 5.3], size=11, row_h=0.6, left_cols=(0, 1, 2, 3))
    D.stamp_note(s, st)
    deck = D.save(os.path.join(out_dir, f"{eng}_Value_Deck_{ccy}.pptx"))
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "value_report (project)",
                                 "inputs": ["_handoff/valuation.json", "_handoff/projection.json"],
                                 "outputs": [os.path.relpath(memo, root), os.path.relpath(deck, root)],
                                 "result": "BUILT", "type": "⚙ Script"})
    print("Value memo:", memo)
    print("Value deck:", deck)
    return memo, deck


def build(root, as_of=None):
    v = json.load(open(os.path.join(root, "_handoff", "valuation.json"), encoding="utf-8"))
    pj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
    prof = firm_profile()
    if v.get("approach") == "project":
        return build_project(root, v, pj, prof, as_of)
    eng, ccy, client = v["engagement"], v["currency"], v["client"]
    st = reporting_stamp("Value", eng, as_of or v["generated"])
    vd = d(v["valuation_date"])
    fys = [x["year"] for x in v["fcff"]]
    fy_txt = f"FY{fys[0]}-FY{fys[-1]}"
    ev, eq, W = v["enterprise_value"], v["equity_value"], v["wacc"]
    rng = lambda x: f"{n(x['low'])} to {n(x['high'])} {ccy} (mid {n(x['mid'])})"  # noqa: E731
    failed = [x for x in v["scorecard"] if x["result"] == "NOT MET"]
    excluded = [r["item"].split(": ", 1)[1] for r in v["register"]
                if r["item"].startswith("comparable: ") and r["source"] == "PLACEHOLDER"]
    out_dir = os.path.join(root, "4_Value")

    # ----------------------------------------------------------------- memo
    M = MemoDoc(prof)
    para, bullet, table = M.para, M.bullet, M.table
    M.cover(client, "Valuation-support analysis and plan evaluation", [
        ("Valuation date", vd), ("Reporting currency", f"{ccy} (all figures in {ccy})"),
        ("Accounting framework", f"{pj['framework']} (Bangladesh)"),
        ("Source projection", f"Plan module, {v['scenario']} scenario, {fy_txt} ({pj['fofi_type']})"),
        ("Prepared", f"{d(v['generated'])}, from the Value model {v['workbook']}"),
        ("Professional framing", v["framing"]), ("Independence screen", v["independence"])])
    M.doc.add_heading("1. Summary", 1)
    para(f"Indicated enterprise value {rng(ev)}; after net debt of {n(v['net_debt'])} {ccy}, indicated equity value "
         f"{rng(eq)}. These are ranges from supporting analysis, not a valuation conclusion.")
    para(f"Plan evaluation: {v['verdict']}. {v['verdict_text']}", bold=True)
    for x in failed:
        bullet(f" {x['criterion']} ({x['detail']}). What would fix it: {x['fix']}.", f"{x['id']} ({x['type']}):")
    M.doc.add_heading("2. Indicated range by method", 1)
    rows = [[lab, n(v["methods"][k]["low"]), n(v["methods"][k]["mid"]), n(v["methods"][k]["high"]),
             pct(v["methods"][k]["weight"], 0) if v["methods"][k]["included"] else "excluded"] for k, lab in METHODS]
    rows += [["Indicated enterprise value", n(ev["low"]), n(ev["mid"]), n(ev["high"]), "100%"],
             ["Less: net debt", n(-v["net_debt"]), n(-v["net_debt"]), n(-v["net_debt"]), ""],
             ["Indicated equity value", n(eq["low"]), n(eq["mid"]), n(eq["high"]), ""]]
    table([f"{ccy}", "Low", "Mid", "High", "Weight"], rows, widths=[6, 2.6, 2.6, 2.6, 2], bold_rows=(3, 5))
    para(f"Implied EV / maintainable EBITDA (mid): {v['implied_multiple']:.2f}x on maintainable EBITDA of "
         f"{n(v['maintainable_ebitda'])} {ccy}.", italic=True)
    M.doc.add_heading("3. Cost of capital", 1)
    table(["Component", "Value"], [["Risk-free rate", pct(W["risk_free"])], ["Equity risk premium x beta",
                                    f"{pct(W['equity_risk_premium'])} x {W['beta']:.2f}"],
                                   ["Size premium", pct(W["size_premium"])], ["Company-specific premium", pct(W["company_specific_premium"])],
                                   ["Cost of equity", pct(W["ke"])], ["After-tax cost of debt", pct(W["kd_at"])],
                                   ["Debt weight", pct(W["debt_weight"], 0)], ["WACC", pct(W["wacc"])],
                                   ["Terminal growth", pct(W["g"])], ["Tax rate (combined general)", pct(W["t"], 1)]],
          widths=[8, 4], bold_rows=(4, 7))
    srcs = {r["item"]: r for r in v["register"]}
    names = {"risk_free": "risk-free rate", "equity_risk_premium": "equity risk premium", "size_premium": "size premium"}
    fx = [names[k] for k in names if k in srcs and "FIXTURE" in str(srcs[k]["citation"]).upper()]
    if fx:
        para("Note: " + ", ".join(fx) + " are TEST FIXTURES in this engagement, not market data; a real engagement "
             "must cite the source and retrieval date.", italic=True)
    M.doc.add_heading("4. Method notes", 1)
    bullet(f" terminal value is {v['tv_share']:.0%} of the DCF value because the plan covers {len(fys)} years. The terminal "
           "year is normalized: WPPF deducted, sustaining capex net of its tax-depreciation shield, working capital growing with the business, "
           "no expansion capex.", "DCF:")
    bullet(f" maintainable EBITDA {n(v['maintainable_ebitda'])} {ccy} (plan-year average plus normalization), capitalized at "
           "WACC less growth, plus the present value of the tax shield on the opening tax written-down values.", "Capitalized cash flow:")
    bullet(" comparables supplied and cited by the firm, less a private-company discount"
           + (f"; excluded for lack of a source: {', '.join(excluded)}" if excluded else "") + ".", "Market:")
    bullet(" " + "; ".join(f"{s}: {n(x)} {ccy}" for s, x in v["scenario_dcf"].items()) + ".", "DCF by Plan scenario:")
    M.doc.add_heading("5. Plan evaluation scorecard", 1)
    table(["#", "Type", "Criterion", "Result", "Detail"], [[x["id"], x["type"], x["criterion"], x["result"], x["detail"][:70]]
                                                         for x in v["scorecard"]], widths=[0.8, 1.4, 6, 1.8, 6])
    M.doc.add_heading("6. Inputs and their sources", 1)
    table(["Input", "Value", "Source", "Confidence"], [[r["item"], (pct(r["value"]) if isinstance(r["value"], float) and abs(r["value"]) < 1
                                                                    else n(r["value"]) if isinstance(r["value"], (int, float)) else str(r["value"])),
                                                        r["source"], r["confidence"]] for r in v["register"]],
          widths=[7, 3, 3, 2.4])
    M.footer([f"{client} | Valuation-support analysis at {vd} | {ccy} | {pj['framework']} | "
              "Not a valuation report", st])
    memo = M.save(os.path.join(out_dir, f"{eng}_Value_Memo_{ccy}.docx"))

    # ----------------------------------------------------------------- deck
    D = Deck(prof, f"{client}  |  Valuation-support analysis at {vd}  |  {ccy}  |  {pj['framework']}  |  Not a valuation report")
    s = D.new_slide(None, dark=True)
    D.tb(s, 0.6, 0.6, 12, 0.6, client.upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9))
    D.tb(s, 0.6, 1.1, 12, 1.0, "Valuation support and plan evaluation", 38, True, D.WHITE, D.HEAD)
    D.tb(s, 0.6, 2.05, 12, 0.9, f"Valuation date {vd}  |  {ccy}  |  Plan {v['scenario']} scenario {fy_txt}", 14, color=D.DARK_TEXT)
    for i, (val, lab) in enumerate([(f"{n(ev['low'])} - {n(ev['high'])}", f"Enterprise value range ({ccy})"),
                                    (f"{n(eq['low'])} - {n(eq['high'])}", f"Equity value range ({ccy})"),
                                    (v["verdict"], "Plan evaluation")]):
        D.stat(s, 0.6 + i * 4.1, 3.3, 3.9, 1.8, val, lab, fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=22)
    D.tb(s, 0.6, 5.4, 12.1, 1.2, v["framing"], 13, False, D.WHITE, italic=True)
    D.stamp_note(s, st, dark=True)

    s = D.new_slide("Indicated range by method", f"{ccy}; low / mid / high; weights as set by the firm")
    D.chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [lab for k, lab in METHODS if v["methods"][k]["included"]] + ["Weighted EV"],
            [(b.capitalize(), [v["methods"][k][b] for k, _ in METHODS if v["methods"][k]["included"]] + [ev[b]])
             for b in ("low", "mid", "high")], 0.6, 1.75, 8.0, 5.0, fmt='#,##0,"k"')
    D.bullets(s, 8.9, 1.9, 3.9, 4.8, [("Equity:", rng(eq)), ("Net debt:", f"{n(v['net_debt'])} {ccy}"),
                                       ("Implied:", f"{v['implied_multiple']:.2f}x maintainable EBITDA"),
                                       ("DCF:", f"terminal value is {v['tv_share']:.0%} of DCF value")], size=13)

    s = D.new_slide(f"Plan evaluation: {v['verdict']}", v["verdict_text"])
    D.table(s, 0.6, 1.9, 12.1, [["#", "Criterion", "Result", "What would fix it"]] +
            [[x["id"], x["criterion"], x["result"], x["fix"] or "-"] for x in v["scorecard"]],
            [0.5, 5.0, 1.3, 5.3], size=11, row_h=0.6, left_cols=(0, 1, 2, 3))

    s = D.new_slide("Cost of capital", f"WACC {pct(W['wacc'])}; terminal growth {pct(W['g'])}")
    D.table(s, 0.6, 1.75, 7.0, [["Component", "Value"], ["Risk-free rate", pct(W["risk_free"])],
                                ["Equity risk premium x beta", f"{pct(W['equity_risk_premium'])} x {W['beta']:.2f}"],
                                ["Size + company-specific", f"{pct(W['size_premium'])} + {pct(W['company_specific_premium'])}"],
                                ["Cost of equity", pct(W["ke"])], ["After-tax cost of debt", pct(W["kd_at"])],
                                ["Debt weight", pct(W["debt_weight"], 0)], ["WACC", pct(W["wacc"])]],
            [4.4, 2.6], size=14, row_h=0.5, bold_rows=(4, 7))
    D.bullets(s, 8.0, 1.9, 4.8, 4.5, [("Sources:", "every input is in the register with its source tag and citation.")]
              + ([("Note:", ", ".join(fx) + " are test fixtures, not market data.")] if fx else []), size=13)

    s = D.new_slide("Basis of preparation", None)
    D.bullets(s, 0.6, 1.4, 12.1, 5.0, [("Framing:", v["framing"]), ("Independence:", v["independence"]),
                                       ("Source:", f"Value model {v['workbook']} (formula-driven; Excel recalculation verified "
                                                   "against the engine); Plan model for the projection.")], size=14)
    D.stamp_note(s, st)
    deck = D.save(os.path.join(out_dir, f"{eng}_Value_Deck_{ccy}.pptx"))
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "value_report",
                                 "inputs": ["_handoff/valuation.json", "_handoff/projection.json"],
                                 "outputs": [os.path.relpath(memo, root), os.path.relpath(deck, root)],
                                 "result": "BUILT", "type": "⚙ Script"})
    print("Value memo:", memo)
    print("Value deck:", deck)
    return memo, deck


if __name__ == "__main__":
    build(sys.argv[1])
