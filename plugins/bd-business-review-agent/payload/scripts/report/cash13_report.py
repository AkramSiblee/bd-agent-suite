"""Reporting module (5): 13-week cash flow report (memo + short deck) from _handoff/cash13.json.

One-page landscape memo (findings, weekly summary table, VAT timing) and a 3-slide deck. Calculates nothing
new: every figure is read from the Plan module's hand-off. Writes into 3_Plan/:
  <engagement>_Cash13_Report_<CCY>.docx, <engagement>_Cash13_Deck_<CCY>.pptx

    python scripts/report/cash13_report.py <engagement_root>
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
from docx.enum.section import WD_ORIENT  # noqa: E402
from docx.shared import Cm  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402


def n(v):
    return f"{v:,.0f}"


def dd(iso):
    x = dt.date.fromisoformat(str(iso)[:10])
    return f"{x.day} {x:%b %Y}"


def wk(iso):
    x = dt.date.fromisoformat(str(iso)[:10])
    return f"{x.day} {x:%b}"


def vat_due_text(st):
    """The due-date rule the engine used (cash13.json sales_tax, from the tax table's vat_filing_rules entry)."""
    days = st.get("due_days_after_period_end")
    if st.get("filing") == "quarterly":
        return f"return and net VAT within {days or 15} days after the quarter-end"
    if days:
        d = int(days)
        suffix = "th" if 10 <= d % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(d % 10, "th")
        return f"Mushak 9.1 return and net VAT by the {d}{suffix} of the following month"
    return "by the end of the following month"


def findings(c):
    ccy, B, S = c["currency"], c["scenarios"]["Base"]["summary"], c["scenarios"]["Stress"]["summary"]
    st = c["settings"]
    lim = float(st["revolver_limit"])
    W = c["weeks"]
    out = [("Liquidity", f"Lowest cash {n(B['lowest_cash'])} {ccy} in the week of {wk(B['lowest_week_start'])} (minimum "
                         f"{n(float(st['min_cash']))}); peak revolver {n(B['peak_revolver'])} of {n(lim)} {ccy}, lowest "
                         f"headroom {n(B['min_headroom'])} {ccy}.")]
    rv = c["scenarios"]["Base"]["weekly"]["revolver"]
    draws = [i for i in range(1, len(rv)) if rv[i] > rv[i - 1] + 0.5]
    if draws:
        out.append(("Borrowing", "Revolver drawn in the week(s) of " + ", ".join(wk(W[i - 1]) for i in draws) + "."))
    tax = [p for p in c["sales_tax"]["periods"] if p["week"]]
    if tax:
        out.append((c["sales_tax"]["type"], "; ".join(f"{p['period']} return {n(p['net'])} {ccy} due {dd(p['due'])} "
                                                      f"(week {p['week']})" for p in tax) + "."))
    if S["gap_weeks"]:
        pct = float(st.get("stress_receipts_pct") or 0)
        out.append(("Stress", f"If receipts from new sales are {abs(pct):.0%} {'lower' if pct < 0 else 'higher'}, cash falls "
                              f"below the minimum with the revolver fully drawn in the week(s) of "
                              + ", ".join(wk(W[w - 1]) for w in S["gap_weeks"]) + f" (low point {n(S['lowest_cash'])} {ccy})."))
    else:
        out.append(("Stress", f"The stress case stays within the facility (peak revolver {n(S['peak_revolver'])} {ccy})."))
    for ch in c["checks"]:
        if ch["scenario"] == "All" and "Receivable" in ch["detail"]:
            out.append(("Receivables", ch["detail"] + "."))
    return out


def build(root):
    c = json.load(open(os.path.join(root, "_handoff", "cash13.json"), encoding="utf-8"))
    prof = firm_profile()
    eng, ccy, client = c["engagement"], c["currency"], c["client"]
    st = reporting_stamp("Plan", eng, c["generated"])
    F = findings(c)
    W = c["weeks"]
    span = f"{dd(c['start'])} to {dd(c['end'])}"
    out_dir = os.path.join(root, "3_Plan")
    base = c["scenarios"]["Base"]["weekly"]

    M = MemoDoc(prof)
    sec = M.doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    sec.left_margin = sec.right_margin = Cm(1.6)
    M.cover(client, f"13-week cash flow forecast, {span}", [
        ("Reporting currency", f"{ccy}"), ("Framework", f"{c['framework']} (Bangladesh)"), ("Prepared", dd(c["generated"])),
        ("Basis", prof["disclaimers"]["fofi_forecast"] + " " + prof["disclaimers"]["tax_estimates"])])
    M.doc.add_heading("What the next 13 weeks show", 1)
    for lead, text in F:
        M.bullet(" " + text, lead + ":")
    rows_def = [("Receipts", "receipts"), ("Disbursements", "disbursements"), ("Net cash flow", "net"),
                ("Closing cash", "closing"), ("Revolver balance", "revolver"), ("Revolver headroom", "headroom")]
    for lo, hi in ((1, 7), (8, len(W))):
        hdr = [f"Week ({ccy})"] + [f"{i} · {wk(W[i - 1])}" for i in range(lo, hi + 1)]
        M.table(hdr, [[lab] + [n(base[k][i]) for i in range(lo, hi + 1)] for lab, k in rows_def],
                widths=[3.6] + [2.6] * (hi - lo + 1), bold_rows=(3,))
    M.para(f"Detail: every receipt and payment, with its source, is on the Schedule tab of {c['workbook']}; "
           f"{c['sales_tax']['type']} returns are filed {c['sales_tax']['filing']} and paid on the VAT Act due date ("
           + vat_due_text(c['sales_tax'])
           + "; a Friday-Saturday due date moves to the next working day).", italic=True)
    M.footer([f"{client} | 13-week cash flow {span} | {ccy} | {c['framework']} | Forecast", st])
    memo = M.save(os.path.join(out_dir, f"{eng}_Cash13_Report_{ccy}.docx"))

    D = Deck(prof, f"{client}  |  13-week cash flow {span}  |  {ccy}  |  {c['framework']}  |  Forecast")
    s = D.new_slide(None, dark=True)
    D.tb(s, 0.6, 0.6, 12, 0.6, client.upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9))
    D.tb(s, 0.6, 1.1, 12, 1.0, "13-week cash flow", 40, True, D.WHITE, D.HEAD)
    D.tb(s, 0.6, 2.05, 12, 0.6, f"{span}  |  {ccy}  |  weekly, direct method", 14, color=D.DARK_TEXT)
    B, S2 = c["scenarios"]["Base"]["summary"], c["scenarios"]["Stress"]["summary"]
    for i, (v, lab) in enumerate([(n(B["lowest_cash"]), f"Lowest cash, week of {wk(B['lowest_week_start'])} ({ccy})"),
                                  (n(B["peak_revolver"]), f"Peak revolver ({ccy})"),
                                  (n(B["min_headroom"]), f"Lowest headroom ({ccy})"),
                                  (str(len(S2["gap_weeks"])), "Funding-gap weeks, stress case")]):
        D.stat(s, 0.6 + i * 3.1, 3.2, 2.9, 1.7, v, lab, fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=26)
    D.tb(s, 0.6, 5.3, 12.1, 1.2, F[0][1], 15, False, D.WHITE, italic=True)
    D.stamp_note(s, st, dark=True)
    s = D.new_slide("Cash and revolver by week", f"Base vs stress; minimum cash {n(float(c['settings']['min_cash']))} {ccy}")
    cats = [f"{i} {wk(W[i - 1])}" for i in range(1, len(W) + 1)]
    D.chart(s, XL_CHART_TYPE.LINE_MARKERS, cats,
            [("Closing cash, Base", base["closing"][1:]), ("Closing cash, Stress", c["scenarios"]["Stress"]["weekly"]["closing"][1:]),
             ("Revolver, Base", base["revolver"][1:]), ("Minimum cash", [float(c["settings"]["min_cash"])] * len(W))],
            0.6, 1.75, 12.1, 5.0)
    s = D.new_slide("What to act on", "Findings from the 13-week forecast")
    D.bullets(s, 0.6, 1.75, 12.1, 4.8, [(f"{lead}:", text) for lead, text in F], size=15, space=10)
    D.stamp_note(s, st)
    deck = D.save(os.path.join(out_dir, f"{eng}_Cash13_Deck_{ccy}.pptx"))
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "cash13_report",
                                 "inputs": ["_handoff/cash13.json"], "outputs": [os.path.relpath(memo, root), os.path.relpath(deck, root)],
                                 "result": "BUILT", "type": "⚙ Script"})
    print("13-week report:", memo)
    print("13-week deck:", deck)


if __name__ == "__main__":
    build(sys.argv[1])
