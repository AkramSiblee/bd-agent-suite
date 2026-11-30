"""Value module (4) -- project-finance approach (packs whose valuation.json has "approach": "project", e.g. solar-pv).

From the Plan hand-off (annual roll-up of the verified monthly projection):
  project cash flow  = cash from operations + interest paid - interest received + cash from investing   (unlevered)
  equity cash flow   = cash from operations + cash from investing + change in term loan + change in revolver
                       (year 0 = -opening cash, treated as equity already contributed)
  project IRR / NPV at WACC; equity IRR / NPV at the cost of equity; payback;
  LCOE = PV(capex - grants collected + operating costs) / PV(MWh) at WACC (nominal, pre-tax, BDT/MWh).
No terminal value: the project ends with its useful life (decommissioning and salvage not modelled -- disclosed).
Writes <engagement>/4_Value/<engagement>_Value_Model_<CCY>.xlsx and _handoff/valuation.json (same cell-map
contract as valuation_engine.py, so scripts/value/verify_value.py verifies it).

    python scripts/value/project_valuation.py --input <input.xlsx> --engagement-root <root> [--as-of 2026-11-19]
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
import json
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, HERE)
import brlib  # noqa: E402
from valuation_engine import FRAMING, Valuation, tag  # noqa: E402

MODULE, VERSION = "Value", "1.0"
GREY, YELLOW, HEAD = (PatternFill("solid", fgColor="EDEDED"), PatternFill("solid", fgColor="FFF2CC"),
                      PatternFill("solid", fgColor="1F3864"))
MONEY, PCT = '#,##0;(#,##0);"-"', "0.00%"


def npv(rate, cfs):
    return sum(c / (1 + rate) ** t for t, c in enumerate(cfs))


def irr(cfs, lo=-0.95, hi=1.0):
    f_lo, f_hi = npv(lo, cfs), npv(hi, cfs)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f = npv(mid, cfs)
        if f_lo * f <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f
    return (lo + hi) / 2


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--engagement-root", required=True)
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
    v = Valuation(a.engagement_root, a.input, as_of)
    ok, ind = v.independence()
    if not ok:
        print(f"[{MODULE}] {ind}")
        brlib.append_manifest(a.engagement_root, {"module": MODULE, "version": VERSION, "step": "independence_screen",
                                                  "result": "STOPPED", "detail": ind, "type": "⚙ Script"})
        return 2
    s, r, pj = v.setup, v.rate_in, v.proj
    for k in ("risk_free", "equity_risk_premium", "beta", "size_premium", "company_specific_premium", "pre_tax_cost_of_debt",
              "debt_weight"):
        v.reg(k, float(r[k]["Value"]), r[k].get("Source"), r[k].get("Citation"), r[k].get("Confidence"), r[k].get("Notes"))
    R = {k: float(r[k]["Value"]) for k in r}
    from tax_tables import corp_rate
    rates = corp_rate(pj.get("company_category") or "non_listed_company", dt.date.fromisoformat(pj["periods"][0] + "-15"),
                      cashless=bool(pj.get("cashless")), hold_last=True)
    t = rates["rate"]   # used for the after-tax cost of debt; project cash flows already carry the Plan's tax
    ke = R["risk_free"] + R["beta"] * R["equity_risk_premium"] + R["size_premium"] + R["company_specific_premium"]
    wacc = (1 - R["debt_weight"]) * ke + R["debt_weight"] * R["pre_tax_cost_of_debt"] * (1 - t)
    hp = v.reg("hurdle_project_irr", float(s["hurdle_project_irr"]), s.get("hurdle_source", "MANAGEMENT"),
               s.get("hurdle_citation"), "MEDIUM")
    he = v.reg("hurdle_equity_irr", float(s["hurdle_equity_irr"]), s.get("hurdle_source", "MANAGEMENT"),
               s.get("hurdle_citation"), "MEDIUM")
    hp, he = float(s["hurdle_project_irr"]), float(s["hurdle_equity_irr"])
    scen = v.scen
    A, M = pj["scenarios"][scen]["annual"], pj["scenarios"][scen]["monthly"]
    ys = sorted(A)
    g = lambda y, k: A[y].get(k, 0.0)  # noqa: E731
    term0, rev0, cash0 = M["term_loan"][0], M["revolver"][0], M["cash"][0]
    rows = []
    pt, pr = term0, rev0
    for y in ys:
        pcf = g(y, "cfo") + g(y, "interest_exp") - g(y, "interest_inc") + g(y, "cfi")
        ecf = g(y, "cfo") + g(y, "cfi") + (g(y, "term_loan") - pt) + (g(y, "revolver") - pr)
        rows.append({"year": y, "mwh": g(y, "generation_mwh"), "cfo": g(y, "cfo"), "int_exp": g(y, "interest_exp"),
                     "int_inc": g(y, "interest_inc"), "cfi": g(y, "cfi"), "term": g(y, "term_loan"), "rev": g(y, "revolver"),
                     "pcf": pcf, "ecf": ecf, "capex": g(y, "capex_total"), "itc": g(y, "recv_collected"),
                     "cost": g(y, "cogs") + g(y, "opex")})
        pt, pr = g(y, "term_loan"), g(y, "revolver")
    pcfs = [0.0] + [x["pcf"] for x in rows]
    ecfs = [-cash0] + [x["ecf"] for x in rows]
    V = {"wacc": wacc, "ke": ke, "t": t}
    V["npv_project"], V["irr_project"] = npv(wacc, pcfs), irr(pcfs)
    V["npv_equity"], V["irr_equity"] = npv(ke, ecfs), irr(ecfs)
    num = sum((x["capex"] - x["itc"] + x["cost"]) / (1 + wacc) ** i for i, x in enumerate(rows, start=1))
    den = sum(x["mwh"] / (1 + wacc) ** i for i, x in enumerate(rows, start=1))
    V["lcoe"] = num / den if den else None
    cum, payback = 0.0, None
    for i, c in enumerate(ecfs):
        cum += c
        if cum >= 0 and i > 0 and payback is None:
            payback = ys[i - 1]
    V["payback_year"] = payback
    # scorecard
    base, down = pj["scenarios"]["Base"]["covenant"], pj["scenarios"]["Downside"]["covenant"]
    capped = [c for c in pj["checks"] if c["scenario"] == "Base" and c["check"].startswith("Cash at or above")][0]
    mat_ph = [x["driver"] for x in pj.get("sensitivity", []) if x["material"] and "PLACEHOLDER" in x["tag"]]
    exempt_doc = str(s.get("tax_exemption_documented") or "no").lower() in ("yes", "true", "1")
    res = {"base_covenant_ok": (not base["breaches"], f"min DSCR {base['min_dscr']:.2f}x vs {base['minimum_required']:.2f}x"),
           "base_no_funding_gap": (capped["result"] == "PASS", capped["detail"]),
           "project_irr_hurdle": ((V["irr_project"] or -1) >= hp, f"project IRR {V['irr_project']:.2%} vs hurdle {hp:.2%}"),
           "equity_irr_hurdle": ((V["irr_equity"] or -1) >= he, f"equity IRR {V['irr_equity']:.2%} vs hurdle {he:.2%}"),
           "downside_dscr_1x": ((down["min_dscr"] or 0) >= 1.0, f"Downside min DSCR {down['min_dscr']:.2f}x"),
           "no_material_placeholders": (not mat_ph, ", ".join(mat_ph) or "none"),
           "tax_exemption_documented": (exempt_doc, "documented" if exempt_doc else "not documented")}
    card = []
    for c in v.vpack["scorecard"]:
        okc, det = res[c["test"]]
        card.append({"id": c["id"], "type": c["type"], "criterion": c["text"], "result": "MET" if okc else "NOT MET",
                     "detail": det, "fix": "" if okc else c["fix"]})
    verdict = ("NO-GO AS STRUCTURED" if any(x["type"] == "must" and x["result"] == "NOT MET" for x in card)
               else "GO WITH CONDITIONS" if any(x["result"] == "NOT MET" for x in card) else "GO")

    # ---------------------------------------------------------------- workbook
    eng, ccy = pj["engagement"], pj["currency"]
    wb = openpyxl.Workbook()
    INP, BLUE = PatternFill("solid", fgColor="FFF7D6"), Font(color="0000CC")   # input / carried data (house style)
    cmap = {}
    level = str(s.get("report_level") or "Calculation")
    stamp = (f"Prepared by: {MODULE} module v{VERSION} · Advisory Suite · {as_of.day} {as_of:%b %Y} · Engagement {eng} · "
             f"Framework {pj['framework']}")
    ws = wb.active
    ws.title = "Cover"
    for i, line in enumerate([f"{pj['client']} — project returns and LCOE ({ccy})", stamp, FRAMING.format(level=level),
                              f"Source: Plan module {pj['workbook']}, scenario {scen}, {pj['periods'][0]} to {pj['periods'][-1]}. "
                              "No terminal value; decommissioning and salvage are not modelled.",
                              f"Independence screen: {ind}"], start=1):
        ws.cell(i, 1, line).alignment = Alignment(wrap_text=True)
    ws["A1"].font = Font(size=15, bold=True, color="1F3864")
    ws.column_dimensions["A"].width = 140
    inp = wb.create_sheet("Inputs")
    keys = [("risk_free", "Risk-free rate"), ("equity_risk_premium", "Equity risk premium"), ("beta", "Beta"),
            ("size_premium", "Size premium"), ("company_specific_premium", "Company-specific premium"),
            ("pre_tax_cost_of_debt", "Pre-tax cost of debt"), ("debt_weight", "Debt weight")]
    ref = {}
    for i, (k, lab) in enumerate(keys, start=1):
        inp.cell(i, 1, lab)
        c = inp.cell(i, 2, R[k])
        c.fill, c.font, c.number_format = INP, BLUE, PCT if k != "beta" else "0.00"
        ref[k] = f"Inputs!$B${i}"
    n0 = len(keys)
    inp.cell(n0 + 1, 1, "Tax rate (combined general, tax table)")
    inp.cell(n0 + 1, 2, t).fill = INP
    inp.cell(n0 + 1, 2).font = BLUE
    ref["t"] = f"Inputs!$B${n0 + 1}"
    inp.cell(n0 + 2, 1, "Cost of equity").font = Font(bold=True)
    inp.cell(n0 + 2, 2, f"={ref['risk_free']}+{ref['beta']}*{ref['equity_risk_premium']}+{ref['size_premium']}+{ref['company_specific_premium']}").number_format = PCT
    ref["ke"] = f"Inputs!$B${n0 + 2}"
    cmap["ke"] = ref["ke"]
    inp.cell(n0 + 3, 1, "WACC").font = Font(bold=True)
    inp.cell(n0 + 3, 2, f"=(1-{ref['debt_weight']})*{ref['ke']}+{ref['debt_weight']}*{ref['pre_tax_cost_of_debt']}*(1-{ref['t']})").number_format = PCT
    ref["wacc"] = f"Inputs!$B${n0 + 3}"
    cmap["wacc"] = ref["wacc"]
    inp.column_dimensions["A"].width = 40

    cf = wb.create_sheet("Cash Flows")
    N = len(rows)
    col = lambda i: get_column_letter(2 + i)  # noqa: E731   year 0 = column B
    cf["A1"] = f"Annual cash flows ({ccy}) from the Plan module; blue on yellow = carried from the Plan, white = formulas"
    labels = ["Year", "t", "Generation (MWh)", "Cash from operations", "Interest paid", "Interest received",
              "Cash from investing", "Project cash flow (unlevered)", "Term loan, year-end", "Revolver, year-end",
              "Equity cash flow", "Discount factor at WACC", "Discount factor at cost of equity", "Capex",
              "Grants collected", "Operating costs (O&M + site)", "LCOE cost stream (capex - grants + operating costs)"]
    for i, lab in enumerate(labels, start=2):
        cf.cell(i, 1, lab)
    cf.cell(2, 2, "Opening")
    cf.cell(3, 2, "=COLUMN()-COLUMN($B$3)")
    cf.cell(9, 2, "=0")
    for rr_, v_ in ((10, term0), (11, rev0)):
        cf.cell(rr_, 2, v_).fill = INP
        cf.cell(rr_, 2).font = BLUE
    cf.cell(20, 1, "Opening cash at the valuation date (Plan)")
    cf.cell(20, 2, cash0).fill = INP
    cf.cell(20, 2).font = BLUE
    cf.cell(12, 2, "=-B20")
    for i, x in enumerate(rows, start=1):
        c = col(i)
        p = col(i - 1)
        vals = {2: f"FY{x['year']}", 3: "=COLUMN()-COLUMN($B$3)", 4: x["mwh"], 5: x["cfo"], 6: x["int_exp"],
                7: x["int_inc"], 8: x["cfi"], 10: x["term"], 11: x["rev"], 15: x["capex"], 16: x["itc"], 17: x["cost"]}
        for rr, val in vals.items():
            cell = cf.cell(rr, 2 + i, val)
            if rr >= 4:
                cell.fill, cell.font, cell.number_format = INP, BLUE, MONEY
        cf.cell(9, 2 + i, f"={c}5+{c}6-{c}7+{c}8").number_format = MONEY
        cf.cell(12, 2 + i, f"={c}5+{c}8+({c}10-{p}10)+({c}11-{p}11)").number_format = MONEY
        cf.cell(18, 2 + i, f"={c}15-{c}16+{c}17").number_format = MONEY
    for i in range(0, N + 1):
        c = col(i)
        cf.cell(13, 2 + i, f"=1/(1+{ref['wacc']})^{c}3").number_format = "0.0000"
        cf.cell(14, 2 + i, f"=1/(1+{ref['ke']})^{c}3").number_format = "0.0000"
    last = col(N)
    out_rows = [("Project NPV at WACC", "npv_project", f"=SUMPRODUCT(B9:{last}9,B13:{last}13)", MONEY),
                ("Project IRR", "irr_project", f"=IRR(B9:{last}9)", PCT),
                ("Equity NPV at cost of equity", "npv_equity", f"=SUMPRODUCT(B12:{last}12,B14:{last}14)", MONEY),
                ("Equity IRR", "irr_equity", f"=IRR(B12:{last}12)", PCT),
                ("LCOE, BDT per MWh (nominal, pre-tax, at WACC)", "lcoe",
                 f"=SUMPRODUCT(C18:{last}18,C13:{last}13)/SUMPRODUCT(C4:{last}4,C13:{last}13)", "0.00")]
    for j, (lab, key, f, fmt) in enumerate(out_rows, start=21):
        cf.cell(j, 1, lab).font = Font(bold=True)
        cc = cf.cell(j, 2, f)
        cc.number_format, cc.font = fmt, Font(bold=True)
        cmap[key] = f"'Cash Flows'!$B${j}"
    cf.column_dimensions["A"].width = 52
    cf.freeze_panes = "B3"

    sc = wb.create_sheet("Scorecard")
    sc["A1"] = f"Project evaluation: {verdict}"
    sc["A1"].font = Font(size=13, bold=True, color="C00000" if verdict != "GO" else "00703C")
    sc.append([])
    sc.append(["#", "Type", "Criterion", "Result", "Detail", "What would fix it"])
    for x in card:
        sc.append([x["id"], x["type"], x["criterion"], x["result"], x["detail"], x["fix"]])
    for c_, w in zip("ABCDEF", (5, 8, 50, 11, 45, 60)):
        sc.column_dimensions[c_].width = w
    rg = wb.create_sheet("Assumptions Register")
    keys_r = ["item", "value", "source", "citation", "confidence", "notes", "engine_note", "module", "type"]
    rg.append([k.replace("_", " ").title() for k in keys_r])
    for c_ in rg[1]:
        c_.font, c_.fill = Font(bold=True, color="FFFFFF"), HEAD
    for e in v.register:
        rg.append([("=" + ref[e["item"]]) if k == "value" and e["item"] in ref else e[k] for k in keys_r])
        vc = rg.cell(rg.max_row, 2)
        if isinstance(vc.value, (int, float)):
            vc.fill, vc.font = INP, BLUE
    path = os.path.join(a.engagement_root, "4_Value", f"{eng}_Value_Model_{ccy}.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    out = {"module": MODULE, "version": VERSION, "approach": "project", "engagement": eng, "client": pj["client"],
           "currency": ccy, "valuation_date": str(s.get("valuation_date"))[:10], "scenario": scen, "generated": str(as_of),
           "stamp": stamp, "framing": FRAMING.format(level=level), "report_level": level, "independence": ind,
           "wacc": {"ke": ke, "wacc": wacc, "t": t, **R}, "results": V, "hurdles": {"project_irr": hp, "equity_irr": he},
           "annual": rows, "scorecard": card, "verdict": verdict, "verdict_text": v.vpack["verdicts"][verdict],
           "register": v.register, "checks": [{"check": "Project IRR found", "result": "PASS" if V["irr_project"] is not None else "FAIL"},
                                              {"check": "Equity IRR found", "result": "PASS" if V["irr_equity"] is not None else "WARN"}],
           "workbook": os.path.basename(saved), "cell_map": cmap,
           "cell_values": {k: V[k] for k in ("npv_project", "irr_project", "npv_equity", "irr_equity", "lcoe")} | {"wacc": wacc, "ke": ke}}
    brlib.safe_save(lambda p: json.dump(out, open(p, "w", encoding="utf-8"), indent=1, default=str),
                    os.path.join(a.engagement_root, "_handoff", "valuation.json"))
    brlib.append_manifest(a.engagement_root, {"module": MODULE, "version": VERSION, "step": "project_valuation",
                                              "inputs": ["_handoff/projection.json", os.path.basename(a.input)],
                                              "outputs": [os.path.relpath(saved, a.engagement_root), "_handoff/valuation.json"],
                                              "result": "PASS", "type": "⚙ Script"})
    print(f"[{MODULE}] Workbook: {saved}")
    print(f"[{MODULE}] WACC {wacc:.2%}, cost of equity {ke:.2%}")
    print(f"[{MODULE}] Project IRR {V['irr_project']:.2%}, NPV {V['npv_project']:,.0f}; equity IRR {V['irr_equity']:.2%}, "
          f"NPV {V['npv_equity']:,.0f}; LCOE {V['lcoe']:,.2f} {ccy}/MWh; equity payback {payback}")
    print(f"[{MODULE}] Verdict: {verdict}")
    for x in card:
        print(f"[{MODULE}]   {x['id']} {x['type']:6} {x['result']:7} {x['criterion']} -- {x['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
