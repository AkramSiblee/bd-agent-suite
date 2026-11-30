"""Reporting module (5): memo and deck for a Plan module engagement.

Reads only the Plan hand-off (_handoff/projection.json, assumptions.json). It calculates nothing new: every figure
is read from the hand-off and formatted. Writes into the Plan folder (design spec 4.1):
  <engagement>/3_Plan/<engagement>_Plan_Memo_<CCY>.docx
  <engagement>/3_Plan/<engagement>_Plan_Deck_<CCY>.pptx

    python scripts/report/plan_report.py <engagement_root>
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

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import json  # noqa: E402

import brlib  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

SC = ("Base", "Downside", "Upside")
LABELS = {}
FORMATS = {}   # driver -> {"unit", "fmt"} from the pack / the engine's core drivers


def label(driver):
    """Client-facing name for a driver: the pack's label (or the engine's core-driver label)."""
    return LABELS.get(driver, driver.replace("_", " "))


def _load_labels(pj):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "plan"))
    from projection_engine import CORE_DRIVERS
    root = os.path.dirname(os.path.dirname(HERE))
    pack = json.load(open(os.path.join(root, "packs", pj["pack"].split(" v")[0], "pack.json"), encoding="utf-8"))
    for k, v in {**pack["drivers"], **CORE_DRIVERS}.items():
        LABELS[k] = v["label"].split(" (")[0]
        FORMATS[k] = {"unit": v.get("unit"), "fmt": v.get("fmt")}


def driver_value(driver, value, unit, ccy):
    """An assumption value as a reader expects it: 18% not 0.18, Tk 45,000,000 not 45000000, 45 days."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value if value is not None else "")
    meta = FORMATS.get(driver, {})
    fmt, unit = meta.get("fmt"), (unit or meta.get("unit") or "")
    if fmt == "pct" or unit == "rate":
        s = f"{value * 100:,.2f}".rstrip("0").rstrip(".")
        return f"{s}%"
    if fmt in ("money", "money2") or unit in ("CCY", ccy, "BDT"):
        dec = 2 if fmt == "money2" and value != int(value) else 0
        amt = f"{abs(value):,.{dec}f}"
        cur = "Tk" if ccy == "BDT" else ccy
        return f"({cur} {amt})" if value < 0 else f"{cur} {amt}"
    s = f"{value:,.2f}".rstrip("0").rstrip(".")
    return f"{s} {unit}" if unit and unit not in ("rate", "CCY") else s
MON = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def n(v):
    return f"{v:,.0f}"


def pct(v):
    return f"{v * 100:.1f}%"


def _d(iso):
    import datetime as _dt
    x = _dt.date.fromisoformat(str(iso)[:10])
    return f"{x.day} {x:%b %Y}"


def mlabel(p):
    return f"{MON[int(p[5:7])]} {p[:4]}"


def load(root):
    pj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
    aj = json.load(open(os.path.join(root, "_handoff", "assumptions.json"), encoding="utf-8"))
    return pj, aj


def findings(pj, aj):
    """Plain-language findings, ranked liquidity/covenant first (design spec 6; SKILL step 6). Text only."""
    S, ccy = pj["scenarios"], pj["currency"]
    lim = pj["settings"]["revolver_limit"]
    out = []
    capped = {c["scenario"]: c for c in pj["checks"] if c["check"].startswith("Cash at or above")}
    b = S["Base"]
    bpk = max(b["monthly"]["revolver"][1:])
    if capped["Base"]["result"] != "PASS":
        months = capped["Base"]["detail"].split(" in ")[-1].split(", ")
        low = min(b["monthly"]["cash"][1:])
        out.append(("Funding", f"In the Base case the revolver reaches its {n(lim)} {ccy} limit and cash falls below the "
                               f"{n(pj['settings']['min_cash'])} {ccy} minimum in {', '.join(mlabel(m) for m in months)} "
                               f"(low point {n(low)} {ccy}). The plan is not fully funded as structured."))
    else:
        out.append(("Funding", f"Base case peak revolver {n(bpk)} {ccy} of a {n(lim)} {ccy} facility "
                               f"({bpk / lim:.0%}); cash stays at or above the minimum."))
    for s in SC:
        cov = S[s]["covenant"]
        if cov["breaches"]:
            out.append(("Covenant", f"{s}: DSCR below the {cov['minimum_required']:.2f}x covenant at "
                                    f"{len(cov['breaches'])} quarter-end(s), first at {mlabel(cov['breaches'][0])} "
                                    f"(lowest {cov['min_dscr']:.2f}x)."))
    if not S["Base"]["covenant"]["breaches"] and S["Base"]["covenant"]["min_dscr"] is not None:
        out.append(("Covenant", f"Base: DSCR covenant met at every quarter-end tested (lowest "
                                f"{S['Base']['covenant']['min_dscr']:.2f}x vs {S['Base']['covenant']['minimum_required']:.2f}x)."))
    mat = [x for x in pj["sensitivity"] if x["material"]]
    if mat:
        out.append(("Sensitivity", "Most material assumptions (±10% moves cumulative net income by more than "
                                   f"{n(pj['sensitivity_materiality'])} {ccy}): " + "; ".join(label(x["driver"]) for x in mat[:5]) + "."))
    ph = sorted({p["driver"] for p in aj["placeholders"]})
    if ph:
        out.append(("Evidence", "Assumptions with no supporting evidence yet (PLACEHOLDER): " + "; ".join(label(p) for p in ph)
                                + ". They should be replaced with client data or cited benchmarks before the plan is relied on."))
    return out


def build(root, as_of=None):
    pj, aj = load(root)
    _load_labels(pj)
    prof = firm_profile()
    eng, ccy, client = pj["engagement"], pj["currency"], pj["client"]
    A = {s: pj["scenarios"][s]["annual"] for s in SC}
    fys = sorted(A["Base"])
    tfys = fys if len(fys) <= 8 else sorted(set(fys[:3] + fys[3::5] + fys[-1:]))  # long horizons: sample years in tables
    fy_txt = f"FY{fys[0]}-FY{fys[-1]}"
    fofi = "fofi_projection" if pj["fofi_type"] == "projection" else "fofi_forecast"
    st = reporting_stamp("Plan", eng, as_of or pj["generated"])
    F = findings(pj, aj)
    plan_dir = os.path.join(root, "3_Plan")
    period_text = f"{fy_txt} ({pj['periods'][0]} to {pj['periods'][-1]}, monthly)"

    # ----------------------------------------------------------------- memo
    M = MemoDoc(prof)
    para, bullet, table = M.para, M.bullet, M.table
    M.cover(client, f"Financial plan — {fy_txt}", [
        ("Period", period_text), ("Reporting currency", f"{ccy} (all figures in {ccy})"),
        ("Accounting framework", f"{pj['framework']} (Bangladesh)"),
        ("Type", "Projection" if pj["fofi_type"] == "projection" else "Forecast"),
        ("Prepared", f"{_d(pj['generated'])}, from the Plan model {pj['workbook']}"),
        ("Basis of preparation", prof["disclaimers"][fofi])])
    M.doc.add_heading("1. Summary", 1)
    rows = []
    for lab, k in (("Revenue", "revenue"), ("Gross margin", None), ("EBITDA", "ebitda"), ("Net income", "net_income"),
                   ("Free cash flow", "fcf"), ("Cash, year-end", "cash"), ("Revolver drawn, year-end", "revolver"),
                   ("Term loan, year-end", "term_loan")):
        if k is None:
            rows.append([lab] + [pct(A["Base"][y]["gross_profit"] / A["Base"][y]["revenue"]) if A["Base"][y]["revenue"] else "n/a"
                                 for y in tfys])
        else:
            rows.append([lab] + [n(A["Base"][y][k]) for y in tfys])
    table([f"Base case ({ccy})"] + [f"FY{y}" for y in tfys], rows, widths=[6] + [3] * len(tfys), bold_rows=(0, 3))
    if tfys != fys:
        para(f"Selected years shown; every year is in the Plan model's Annual tab.", italic=True)
    para("What to focus on, in priority order:", bold=True)
    for lead, text in F:
        bullet(" " + text, lead + ":")
    M.doc.add_heading("2. Scenarios", 1)
    ly = fys[-1]
    srows = []
    for s in SC:
        cov = pj["scenarios"][s]["covenant"]
        mo = pj["scenarios"][s]["monthly"]
        srows.append([s, n(sum(A[s][y]["revenue"] for y in fys)), n(sum(A[s][y]["ebitda"] for y in fys)),
                      n(sum(A[s][y]["net_income"] for y in fys)), n(min(mo["cash"][1:])), n(max(mo["revolver"][1:])),
                      f"{cov['min_dscr']:.2f}x" if cov["min_dscr"] is not None else "n/a", str(len(cov["breaches"]))])
    table([f"{fy_txt} ({ccy})", "Revenue", "EBITDA", "Net income", "Lowest cash", "Peak revolver", "Lowest DSCR",
           "Covenant breaches"], srows, widths=[2.2, 2.2, 2, 2, 2, 2, 1.8, 1.8])
    para("Downside and Upside change only the assumptions listed in the model's Assumptions tab (yellow overrides). "
         f"The covenant is tested on the trailing 12 months at quarter-ends from month 12; minimum "
         f"{pj['settings']['min_dscr']:.2f}x.", italic=True)
    M.doc.add_heading("3. Key assumptions and their evidence", 1)
    reg = [r for r in aj["register"] if r.get("type") == "User input"]
    by = {}
    for r in reg:
        by[r["source"]] = by.get(r["source"], 0) + 1
    para("Every driver in the plan carries a source tag. Count of assumption rows by source: "
         + ", ".join(f"{k} {v}" for k, v in sorted(by.items())) + ".")
    keyrows = [[label(r["driver"]), r["scenario"], str(r["from"] or "all")[:7],
                driver_value(r["driver"], r["value"], r.get("unit"), ccy), r["source"], r["confidence"],
                (r["citation"] or r["engine_note"] or "")[:60]]
               for r in reg if r["source"] in ("MANAGEMENT", "PLACEHOLDER") and r["scenario"] in ("All", "Base")]
    table(["Driver", "Scenario", "From", "Value", "Source", "Confidence", "Citation / note"], keyrows,
          widths=[3.2, 1.6, 1.6, 1.8, 2.4, 1.8, 5])
    M.doc.add_heading("4. Sensitivity", 1)
    table(["Driver (±10%)", "Source / confidence", "Net income at -10%", "Net income at +10%", "Lowest cash at -10%",
           "Material"], [[label(x["driver"]), x["tag"], n(x["ni_down"]), n(x["ni_up"]), n(x["mincash_down"]),
                          "YES" if x["material"] else "no"] for x in pj["sensitivity"][:8]],
          widths=[3.4, 3.4, 2.6, 2.6, 2.6, 1.6])
    M.doc.add_heading("5. Tax and checks", 1)
    bullet(f" corporate rate for a {pj.get('company_category', 'company')}"
           f"{' (cashless reduction)' if pj.get('cashless') else ''}; tax payable is the higher of regular tax and turnover "
           f"tax for each income year; WPPF {'at ' + format(pj.get('wppf_rate') or 0, '.0%') if pj.get('wppf_rate') else 'not applicable'}; "
           f"Third Schedule tax depreciation, all from the firm's dated tax table "
           f"(entries {', '.join(pj['tax_entries'])}). {prof['disclaimers']['tax_estimates']}", "Tax:")
    for c in pj["checks"]:
        if c["scenario"] in ("Base", "All"):
            bullet(f" {c['check']}: {c['result']} ({c['detail']})", f"{c['scenario']}:")
    M.footer([f"{client} | {fy_txt} plan | {ccy} | {pj['framework']} | "
              f"{'Projection' if pj['fofi_type'] == 'projection' else 'Forecast'} - restricted distribution", st])
    memo = M.save(os.path.join(plan_dir, f"{eng}_Plan_Memo_{ccy}.docx"))

    # ----------------------------------------------------------------- deck
    D = Deck(prof, f"{client}  |  {fy_txt}  |  {ccy}  |  {pj['framework']}  |  "
                   f"{'Projection' if pj['fofi_type'] == 'projection' else 'Forecast'}")
    tb, bullets, rect, new_slide, stat, chart, table_ = D.tb, D.bullets, D.rect, D.new_slide, D.stat, D.chart, D.table
    s = new_slide(None, dark=True, notes="Plan module output, presented by the Reporting module.")
    tb(s, 0.6, 0.6, 12, 0.6, client.upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9))
    tb(s, 0.6, 1.1, 12, 1.0, f"Financial plan {fy_txt}", 40, True, D.WHITE, D.HEAD)
    tb(s, 0.6, 2.05, 12, 0.9, f"Monthly {pj['periods'][0]} to {pj['periods'][-1]}  |  Reporting currency {ccy}  |  "
                              f"Framework {pj['framework']}  |  {'Projection (hypothetical assumptions)' if pj['fofi_type'] == 'projection' else 'Forecast'}",
       14, color=D.DARK_TEXT)
    b0 = A["Base"][fys[0]]
    for i, (v, lab) in enumerate([(n(b0["revenue"]), f"Revenue FY{fys[0]} ({ccy})"), (n(b0["ebitda"]), f"EBITDA FY{fys[0]} ({ccy})"),
                                  (n(A["Base"][ly]["revenue"]), f"Revenue FY{ly} ({ccy})"),
                                  (n(max(pj["scenarios"]["Base"]["monthly"]["revolver"][1:])), f"Peak revolver, Base ({ccy})")]):
        stat(s, 0.6 + i * 3.1, 3.35, 2.9, 1.7, v, lab, fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=26)
    tb(s, 0.6, 5.4, 12.1, 1.2, F[0][1], 16, False, D.WHITE, italic=True)
    D.stamp_note(s, st, dark=True)

    s = new_slide("What the plan shows", "Ranked: funding and covenant first", notes="Findings from the Plan hand-off.")
    bullets(s, 0.6, 1.75, 12.1, 5.0, [(f"{lead}:", text) for lead, text in F], size=15, space=10)

    s = new_slide("Revenue and EBITDA by year, by scenario", f"{ccy}; Base, Downside and Upside")
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [f"FY{y}" for y in fys],
          [(f"Revenue {sc}", [A[sc][y]["revenue"] for y in fys]) for sc in SC], 0.6, 1.75, 6.0, 5.0)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [f"FY{y}" for y in fys],
          [(f"EBITDA {sc}", [A[sc][y]["ebitda"] for y in fys]) for sc in SC], 6.8, 1.75, 6.0, 5.0)

    mb = pj["scenarios"]["Base"]["monthly"]
    s = new_slide("Cash and revolver by month (Base)",
                  f"Revolver limit {n(pj['settings']['revolver_limit'])} {ccy}; minimum cash {n(pj['settings']['min_cash'])} {ccy}")
    cats = [mlabel(p) for p in pj["periods"]]
    chart(s, XL_CHART_TYPE.LINE, cats, [("Cash", mb["cash"][1:]), ("Revolver drawn", mb["revolver"][1:]),
                                        ("Revolver limit", [pj["settings"]["revolver_limit"]] * len(cats))],
          0.6, 1.75, 12.1, 5.0)

    s = new_slide("Scenarios and the lender covenant", f"{fy_txt} totals and lowest points ({ccy})")
    table_(s, 0.6, 1.75, 12.1, [["Scenario", "Revenue", "EBITDA", "Net income", "Lowest cash", "Peak revolver",
                                 "Lowest DSCR", "Breaches"]] + srows, [1.7, 1.6, 1.5, 1.5, 1.6, 1.6, 1.3, 1.3], size=13,
           row_h=0.55)

    s = new_slide("Which assumptions matter most", "Effect of ±10% on cumulative net income (Base)")
    top = pj["sensitivity"][:6]
    base_ni = sum(A["Base"][y]["net_income"] for y in fys)
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [label(x["driver"]) for x in top],
          [("-10%", [x["ni_down"] - base_ni for x in top]), ("+10%", [x["ni_up"] - base_ni for x in top])],
          0.6, 1.75, 8.0, 5.0)
    bullets(s, 8.9, 1.9, 3.9, 4.8, [("Evidence:", f"{n(len(aj['placeholders']))} assumption row(s) are PLACEHOLDER: "
                                    + ("; ".join(sorted({label(p['driver']) for p in aj['placeholders']})) or "none")),
                                   ("Sources:", ", ".join(f"{k} {v}" for k, v in sorted(by.items())))], size=13)

    s = new_slide("Basis of preparation", None)
    bullets(s, 0.6, 1.4, 12.1, 5.0, [("Type:", prof["disclaimers"][fofi]),
                                     ("Tax:", prof["disclaimers"]["tax_estimates"]),
                                     ("Source:", f"Plan model {pj['workbook']} (formula-driven; Excel recalculation verified "
                                                 "against the engine)."),
                                     ("Pack:", pj["pack"])], size=14)
    D.stamp_note(s, st)
    deck = D.save(os.path.join(plan_dir, f"{eng}_Plan_Deck_{ccy}.pptx"))
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "plan_report",
                                 "inputs": ["_handoff/projection.json", "_handoff/assumptions.json"],
                                 "outputs": [os.path.relpath(memo, root), os.path.relpath(deck, root)],
                                 "result": "BUILT", "type": "⚙ Script"})
    print("Plan memo:", memo)
    print("Plan deck:", deck)
    return memo, deck


if __name__ == "__main__":
    build(sys.argv[1])
