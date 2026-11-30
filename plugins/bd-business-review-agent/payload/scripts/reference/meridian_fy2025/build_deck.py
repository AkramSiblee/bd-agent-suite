"""Phase 6c: board deck (.pptx), annual cadence (~15 slides). Every figure comes from model.json via common.py;
charts are native PowerPoint charts. Layout and branding come from the shared Reporting library
(scripts/report/pptx_kit.py, config/firm-profile.json)."""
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

from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Pt

from common import (BS, CF, CUR, DEC, ENG_ROOT, FYL, FYN, HEADLINES, JAN, KPI, META, MON, ORDER, P, PL, PROFILE, Q,
                    REPORT_STAMP, REVIEW_DIR, WORKBOOK, brlib, gm_ex_hw, lfl, m, n, pct, qsum, usd)
from pptx_kit import Deck  # noqa: E402  (path set by common)

D = Deck(PROFILE, f"{META['company']}  |  {FYL} (1 Jan - 31 Dec {META['fy']})  |  {CUR}  |  US GAAP / IFRS / Ind AS "
                  f"entities, translated to {CUR}")
prs = D.prs
tb, bullets, rect, new_slide, stat, chart, table = D.tb, D.bullets, D.rect, D.new_slide, D.stat, D.chart, D.table
NAVY, TEAL, AMBER, INK, MUTED, TINT, WHITE = D.NAVY, D.TEAL, D.AMBER, D.INK, D.MUTED, D.TINT, D.WHITE
HEAD, BODY = D.HEAD, D.BODY
S = m["storylines"]
dec_bs = BS[DEC]

mon = [f"{MON[p]}" for p in P]
draw_p, draw_amt = m["debt_draws"][0]
restr = next(i for i in m["one_time_items"] if "restructuring" in i["name"].lower())
wdown = next(i for i in m["one_time_items"] if "write-down" in i["name"].lower())
gm_h1 = sum(PL[p]["gross_profit"] for p in P[:6]) / sum(PL[p]["revenue"] for p in P[:6])
gm_q4 = qsum("gross_profit", "Q4") / qsum("revenue", "Q4")
mix_pts = (gm_q4 - gm_h1) - (gm_ex_hw(Q["Q4"]) - gm_ex_hw(P[:6]))
churn = m["churn_rows"][0]
hc_e = {e: (sum(v["heads"] for v in m["hc"][e][JAN].values()), sum(v["heads"] for v in m["hc"][e][DEC].values()))
        for e in m["entities"]}
rif_total = sum(x[3] for x in m["rif"])
rif_hw = sum(x[3] for x in m["rif"] if "hardware" in x[2].lower())

# 1 ------------------------------------------------------------------ title / executive summary
s = new_slide(None, dark=True, notes=(
    f"{FYL} closed with revenue of {usd(FYN['revenue'])} and Adjusted EBITDA of {usd(FYN['adj_ebitda'])}. The net loss "
    f"of {usd(FYN['net_income'])} is the cost of exiting hardware. Year-end cash includes the revolver draw."))
tb(s, 0.6, 0.6, 12, 0.6, META["company"].upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9), BODY)
tb(s, 0.6, 1.1, 12, 1.0, f"{FYL} Annual Business Review", 40, True, WHITE, HEAD)
tb(s, 0.6, 2.05, 12, 0.9, f"Fiscal period 1 Jan - 31 Dec {META['fy']}  |  Reporting currency {CUR}  |  "
                          f"Basis: US GAAP (US01), IFRS (UK01), Ind AS (IN01), translated and consolidated, not "
                          f"restated to one standard", 14, color=RGBColor(0xCA, 0xDC, 0xE8))
for i, (v, lbl) in enumerate([(HEADLINES["Revenue"], f"Revenue ({CUR})"),
                              (HEADLINES["Adjusted EBITDA"], f"Adjusted EBITDA ({CUR}), {pct(FYN['adj_ebitda_pct'])} margin"),
                              (HEADLINES["Net income"], f"Net income ({CUR}), after {n(FYN['one_time'])} one-time"),
                              (HEADLINES["Ending cash"], f"Cash, 31 Dec ({CUR}), incl. {n(draw_amt)} revolver")]):
    stat(s, 0.6 + i * 3.1, 3.35, 2.9, 1.7, v, lbl, fill=RGBColor(0x16, 0x42, 0x6B), vcolor=WHITE,
         lcolor=RGBColor(0xCA, 0xDC, 0xE8), vsize=26)
_prof = all(PL[p]["net_income"] + PL[p]["one_time"] > 0 for p in P)
_grow = all(qsum("revenue", a) < qsum("revenue", b) for a, b in zip(list(Q), list(Q)[1:]))
tb(s, 0.6, 5.4, 12.1, 1.3, "; ".join(t for t, ok in [
    ("Profitable every month before one-time hardware-exit costs", _prof),
    ("revenue grew every quarter", _grow),
    ("year-end cash is flattered by borrowing", draw_amt > 0)] if ok) + ".", 18, False, WHITE, BODY, italic=True)

# 2 ------------------------------------------------------------------ storylines
s = new_slide("Five things the board should know", "Ranked: liquidity and structural items ahead of performance",
              notes="Each storyline groups related red flags; the full list is in the workbook's Red Flags tab.")
for i, k in enumerate(ORDER):
    y = 1.75 + i * 1.02
    c = rect(s, 0.6, y, 0.75, 0.8, AMBER if i == 0 else TEAL, MSO_SHAPE.OVAL)
    c.text_frame.text = str(i + 1)
    para = c.text_frame.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    para.runs[0].font.size, para.runs[0].font.bold, para.runs[0].font.color.rgb = Pt(20), True, WHITE
    tb(s, 1.6, y - 0.05, 11.1, 0.4, S[k]["title"], 16, True, NAVY, BODY)
    tb(s, 1.6, y + 0.33, 11.1, 0.6, S[k]["headline"], 12, False, INK, BODY)

# 3 ------------------------------------------------------------------ KPI dashboard
s = new_slide("KPI dashboard", f"Quarterly scorecard, {CUR}", notes="All KPIs are formulas in the workbook's KPI "
                                                                     "Dashboard tab.")
qe = {qn: Q[qn][-1] for qn in Q}
rows = [["KPI"] + list(Q) + [FYL],
        ["Revenue"] + [n(qsum("revenue", qn)) for qn in Q] + [HEADLINES["Revenue"]],
        ["Gross margin"] + [pct(qsum("gross_profit", qn) / qsum("revenue", qn)) for qn in Q] + [pct(FYN["gm_pct"])],
        ["Adjusted EBITDA"] + [n(qsum("adj_ebitda", qn)) for qn in Q] + [HEADLINES["Adjusted EBITDA"]],
        ["Net income"] + [n(qsum("net_income", qn)) for qn in Q] + [HEADLINES["Net income"]],
        ["Subscription % of revenue"] + [pct(qsum("rev_sub", qn) / qsum("revenue", qn)) for qn in Q] +
        [pct(FYN["rev_sub"] / FYN["revenue"])],
        ["Free cash flow"] + [n(sum(CF[p]["fcf"] for p in Q[qn][1 if qn == "Q1" else 0:])) for qn in Q] +
        [n(FYN["fcf_feb_dec"])],
        ["Cash, period end"] + [n(BS[qe[qn]]["cash"]) for qn in Q] + [HEADLINES["Ending cash"]],
        ["Unrestricted cash, period end"] + [n(BS[qe[qn]]["unrestricted_cash"]) for qn in Q] +
        [HEADLINES["Unrestricted cash"]],
        ["Headcount, period end"] + [n(KPI[qe[qn]]["headcount"]) for qn in Q] + [n(KPI[DEC]["headcount"])],
        ["DSO (days), period end"] + [f"{KPI[qe[qn]]['dso']:.0f}" for qn in Q] + [f"{KPI[DEC]['dso']:.0f}"]]
table(s, 0.6, 1.75, 12.1, rows, [3.6, 1.7, 1.7, 1.7, 1.7, 1.7], size=13, row_h=0.42, bold_rows=(1, 3))
tb(s, 0.6, 6.5, 12.1, 0.4, "Q1 free cash flow covers Feb-Mar only: January cannot be analysed by line (no opening "
                           "balance sheet).", 11, color=MUTED, italic=True)

# 4 ------------------------------------------------------------------ P&L performance
s = new_slide("Revenue grew every quarter as hardware ran off",
              f"Revenue by stream, {CUR}: Q1 {n(qsum('revenue', 'Q1'))} to Q4 {n(qsum('revenue', 'Q4'))} "
              f"({pct(qsum('revenue', 'Q4') / qsum('revenue', 'Q1') - 1)})",
              notes="Subscription drives the growth; hardware fell to a small run-off from September.")
chart(s, XL_CHART_TYPE.COLUMN_STACKED, list(Q),
      [("Subscription", [qsum("rev_sub", qn) for qn in Q]), ("Professional services", [qsum("rev_svc", qn) for qn in Q]),
       ("Legacy hardware", [qsum("rev_hw", qn) for qn in Q]), ("Other", [qsum("rev_other", qn) for qn in Q])],
      0.6, 1.75, 7.6, 5.0)
rect(s, 8.6, 1.85, 4.1, 4.8, TINT)
bullets(s, 8.85, 2.05, 3.7, 4.5, [
    ("Subscription", f"{pct(FYN['rev_sub'] / FYN['revenue'])} of {FYL} revenue."),
    ("Hardware", f"{n(FYN['rev_hw'])} {CUR} in {FYL}; a 5,000 {CUR}/month run-off from Sep."),
    ("Operating income", f"{n(FYN['ebit_pre'])} {CUR} before one-time items; {n(FYN['ebit'])} {CUR} as "
                         f"reported, after {n(FYN['one_time'])} {CUR} of hardware-exit costs."),
], size=14)

# 5 ------------------------------------------------------------------ margin
s = new_slide("Most of the margin gain is mix, not efficiency",
              f"Gross margin {pct(gm_h1)} in H1 to {pct(gm_q4)} in Q4; excluding hardware, "
              f"{pct(gm_ex_hw(P[:6]))} to {pct(gm_ex_hw(Q['Q4']))}",
              notes=f"About {mix_pts * 100:.1f} points of the gross-margin gain comes from dropping low-margin hardware.")
gm = [PL[p]["gross_profit"] / PL[p]["revenue"] for p in P]
gmx = [(PL[p]["gross_profit"] - PL[p]["rev_hw"] + PL[p]["cogs_hw"]) / (PL[p]["revenue"] - PL[p]["rev_hw"]) for p in P]
ch = chart(s, XL_CHART_TYPE.LINE_MARKERS, mon, [("Gross margin, reported", gm), ("Gross margin, excluding hardware", gmx)],
           0.6, 1.75, 8.2, 5.0, fmt='0%')
ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0.66, 0.76
stat(s, 9.2, 1.9, 3.5, 1.5, f"+{(gm_q4 - gm_h1) * 100:.1f} pts", "Gross margin, H1 to Q4")
stat(s, 9.2, 3.6, 3.5, 1.5, f"{mix_pts * 100:.1f} pts", "of that from hardware mix", fill=RGBColor(0xFD, 0xF0, 0xDC),
     vcolor=AMBER)
tb(s, 9.2, 5.3, 3.5, 1.3, "Plan FY2026 margin from the ex-hardware run-rate.", 14, True, NAVY)

# 6 ------------------------------------------------------------------ revenue drivers
bk = {t: sum(m["bookings"][p][t] for p in P) for t in ("New Business", "Expansion", "Renewal", "Contraction", "Churn")}
s = new_slide("One churned account was most of the year's lost contract value",
              f"Bookings by type, {FYL}, contract value in {CUR} (explains movements; does not tie to revenue)",
              notes=S["S3"]["headline"])
ch = chart(s, XL_CHART_TYPE.BAR_CLUSTERED, list(bk), [("Bookings", list(bk.values()))], 0.6, 1.75, 7.4, 5.0,
           legend=False, labels=True)
ch.value_axis.minimum_scale = round(min(bk.values()) * 2, -6)  # room for the churn label left of its bar
ch.value_axis.major_unit = 1_000_000
ch.value_axis.tick_labels.number_format = '#,##0.0,,"m"'
stat(s, 8.4, 1.9, 4.3, 1.5, n(churn["amount"]), f"{churn['customer']} churn, {MON[churn['period']]} ({CUR})",
     fill=RGBColor(0xFD, 0xF0, 0xDC), vcolor=AMBER)
bullets(s, 8.4, 3.65, 4.3, 3.0, [S["S3"]["points"][0], f"UK01 August revenue {pct(m['budget']['UK01']['2025-08']['revenue']['actual'] / m['budget']['UK01']['2025-08']['revenue']['budget'] - 1)} vs budget; treated as a genuine shortfall."], size=13)

# 7 ------------------------------------------------------------------ opex & headcount
s = new_slide("Headcount grew in India while the US exited hardware",
              f"Month-end headcount by entity: {KPI[JAN]['headcount']} in Jan to {KPI[DEC]['headcount']} in Dec",
              notes="Cost per head uses GL people cost; the HR roster's cost figures do not reconcile to the ledger.")
chart(s, XL_CHART_TYPE.COLUMN_STACKED, mon,
      [(e, [sum(v["heads"] for v in m["hc"][e][p].values()) for p in P]) for e in m["entities"]],
      0.6, 1.75, 7.6, 5.0)
rect(s, 8.6, 1.85, 4.1, 4.8, TINT)
bullets(s, 8.85, 2.05, 3.7, 4.5, [
    ("RIF", f"{rif_total} involuntary departures, {rif_hw} in US Hardware Mfg Support."),
    ("India", f"IN01 {hc_e['IN01'][0]} to {hc_e['IN01'][1]}, mostly engineering."),
    ("Cost per FTE", f"{n(KPI[DEC]['cost_per_head'])} {CUR}/month (Dec, GL basis)."),
    ("Data gap", "Roster cost is " + ", ".join(f"{e} {v:.1f}x" for e, v in m["roster_ratio"].items()) +
     " the ledger; reconcile before FY2026 planning."),
], size=13)

# 8 ------------------------------------------------------------------ balance sheet & cash
s = new_slide("Year-end cash is flattered by borrowing",
              f"{n(draw_amt)} of the {n(dec_bs['cash'])} {CUR} year-end cash is the {MON[draw_p]} revolver draw; "
              f"underlying free cash flow stayed positive",
              notes=S["S1"]["headline"] + " " + " ".join(S["S1"]["points"]))
chart(s, XL_CHART_TYPE.LINE_MARKERS, mon,
      [("Cash (incl. restricted)", [BS[p]["cash"] for p in P]), ("Unrestricted cash", [BS[p]["unrestricted_cash"] for p in P]),
       ("Revolver drawn", [BS[p]["debt"] for p in P])], 0.6, 1.75, 7.6, 5.0)
stat(s, 8.6, 1.9, 4.1, 1.45, HEADLINES["Unrestricted cash"], f"Unrestricted cash, 31 Dec ({CUR})")
stat(s, 8.6, 3.55, 4.1, 1.45, n(FYN["fcf_feb_dec"]), f"Free cash flow Feb-Dec ({CUR}); not cash-consuming")
stat(s, 8.6, 5.2, 4.1, 1.45, n(dec_bs["debt"]), f"Revolver ({CUR}); terms not supplied, treated as due < 12 months",
     fill=RGBColor(0xFD, 0xF0, 0xDC), vcolor=AMBER)

# 9 ------------------------------------------------------------------ earnings quality bridge
s = new_slide("From reported net loss to Adjusted EBITDA",
              f"{FYL}, {CUR}. Reported figure first; the only add-backs are the two tagged one-time items",
              notes="Untagged restructuring-related legal fees are disclosed but not added back.")
bridge = [["Step", f"{FYL} ({CUR})"], ["Net income (reported)", HEADLINES["Net income"]], ["+ Income tax", n(FYN["tax"])],
          ["+ Net interest, FX and other", n(FYN["int_exp"] - FYN["int_inc"] - FYN["fx"] + FYN["other_exp"] - FYN["other_inc"])],
          ["Operating income (reported)", n(FYN["ebit"])], ["+ Depreciation & amortization", n(FYN["da"])],
          ["EBITDA (reported)", n(FYN["ebitda"])],
          [f"+ {restr['name']} ({MON[restr['period']]})", n(restr["amount"])],
          [f"+ {wdown['name']} ({MON[wdown['period']]})", n(wdown["amount"])],
          ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]]]
table(s, 0.6, 1.75, 7.4, bridge, [5.2, 2.2], size=14, row_h=0.5, bold_rows=(1, 4, 6, 9))
rect(s, 8.4, 1.85, 4.3, 4.5, TINT)
bullets(s, 8.65, 2.05, 3.9, 4.2, [
    ("Not added back:", "US01 legal fees above run-rate, " + ", ".join(
        f"{MON[x['period']]} {n(x['excess'])}" for x in m["legal_excess"]) + f" {CUR}."),
    ("Restatement:", f"US01 Mar revenue restated down by {n(m['restatement']['amount'])} {CUR} (cutoff error); "
                     "both values kept."),
    ("Presentation:", "one-time items are shown within reported operating income as separate captions, and "
                      "added back only in Adjusted EBITDA."),
], size=13)

# 10 ----------------------------------------------------------------- budget vs actual
cats = [("revenue", "Revenue"), ("cogs", "Cost of revenue"), ("sm", "Sales & marketing"), ("rd", "R&D"),
        ("ga", "G&A")]
s = new_slide("Close to plan for the year; Q3 sales & marketing overspend",
              f"Like-for-like FY variance vs Original Budget (US01 + UK01 budgeted accounts; FX-neutral)",
              notes=S["S5"]["headline"] + " India has no budget and is outside the comparison.")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [c[1] for c in cats], [("Variance vs budget", [lfl(c[0])[2] for c in cats])],
      0.6, 1.75, 7.4, 5.0, legend=False, labels=True, fmt='0.0%')
stat(s, 8.4, 1.9, 4.3, 1.5, pct(m["bud_fy"]["US01"]["sm"][0] and (
    sum(m["budget"]["US01"][p]["sm"]["actual"] for p in Q["Q3"]) /
    sum(m["budget"]["US01"][p]["sm"]["budget"] for p in Q["Q3"]) - 1)), "US01 S&M vs budget in Q3",
     fill=RGBColor(0xFD, 0xF0, 0xDC), vcolor=AMBER)
bullets(s, 8.4, 3.65, 4.3, 3.0, ["UK G&A ran over budget in March (statutory audit fee).",
                                 "India (IN01) costs are unbudgeted; include them in the FY2026 budget."], size=13)

# 11 ----------------------------------------------------------------- risks & red flags
s = new_slide("Risks and red flags", f"{len(m['flags'])} thresholds tripped this cycle, grouped into storylines",
              notes="Full list with values and thresholds: workbook Red Flags & Variance Log tab, memo Appendix A.")
rows = [["#", "Storyline", "Flags", "Main triggers"]]
for i, k in enumerate(ORDER + ["S6"], start=1):
    fl = [f for f in m["flags"] if f["storyline"] == k]
    trig = sorted({f["metric"].split(":")[0] for f in fl})
    rows.append([str(i) if k != "S6" else "-", S[k]["title"].split(":")[0].split(" (")[0], str(len(fl)),
                 ", ".join(trig)])
table(s, 0.6, 1.75, 12.1, rows, [0.5, 4.2, 0.8, 6.6], size=12, row_h=0.62, left_cols=(0, 1, 3))

# 12 ----------------------------------------------------------------- multi-year trend
s = new_slide("Multi-year trend: first year of history",
              f"No prior-year data was supplied; {FYL} months were backfilled in one batch. YoY starts in FY2026",
              notes="Monthly trend for the one year available.")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, mon, [("Revenue", [PL[p]["revenue"] for p in P]),
                                               ("Adjusted EBITDA", [PL[p]["adj_ebitda"] for p in P])],
      0.6, 1.75, 12.1, 5.0)

# 13 ----------------------------------------------------------------- strategic narrative / FY2026
q4rev = qsum("revenue", "Q4")
s = new_slide("FY2026 planning inputs", "Where this year's actuals should change next year's budget",
              notes="These are inputs for the FY2026 budget, not a forecast.")
cards = [("Post-exit run-rate", f"Q4 revenue annualizes to {n(q4rev * 4)} {CUR}; plan without hardware."),
         ("Margin base", f"Start from the ex-hardware gross margin of {pct(gm_ex_hw(Q['Q4']))}."),
         ("Budget India", "IN01 engineering has no budget; bring it into the plan."),
         ("Re-base S&M", f"S&M ran {pct(lfl('sm')[2])} over budget for the year, mostly in Q3."),
         ("Protect key accounts", f"One churn cost {n(-churn['amount'])} {CUR} of contract value."),
         ("Close data gaps", "Facility terms, US01 IC payable, opening balance sheet, roster-to-payroll.")]
for i, (h, t) in enumerate(cards):
    x, y = 0.6 + (i % 3) * 4.1, 1.8 + (i // 3) * 2.55
    rect(s, x, y, 3.85, 2.3, TINT)
    tb(s, x + 0.25, y + 0.2, 3.4, 0.5, h, 17, True, TEAL)
    tb(s, x + 0.25, y + 0.8, 3.4, 1.4, t, 14, False, INK)

# 14 ----------------------------------------------------------------- outlook
s = new_slide("Outlook and next-quarter focus", None, dark=True,
              notes="Items to report back on at the next review.")
for i, t in enumerate(["Confirm whether the UK August shortfall was a one-off",
                       "Track hardware run-off to zero; confirm no further restructuring cost",
                       "Monitor sales & marketing against budget monthly",
                       "Supply facility terms so covenant headroom can be tested"]):
    y = 1.6 + i * 1.25
    c = rect(s, 0.6, y, 0.7, 0.7, TEAL, MSO_SHAPE.OVAL)
    c.text_frame.text = str(i + 1)
    c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    c.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
    c.text_frame.paragraphs[0].runs[0].font.bold = True
    tb(s, 1.55, y + 0.08, 11, 0.6, t, 20, False, WHITE, BODY)

# 15 ----------------------------------------------------------------- appendix
s = new_slide("Appendix: methodology and data lineage", None,
              notes=f"Source workbook {WORKBOOK}; judgment log has {len(m['jlog'])} entries.")
bullets(s, 0.6, 1.4, 12.1, 5.4, [
    ("Source:", f"one input workbook (8 category tabs) for {META['company']}, {FYL}; all figures from {WORKBOOK}."),
    ("Consolidation:", "3 wholly owned entities, current-rate translation (BS at spot, P&L at average); "
                       f"{n(FYN['ic_eliminated'])} {CUR} intercompany revenue eliminated; IN01 receivable eliminated "
                       "against US01 Accounts Payable."),
    ("Standards:", "US GAAP (US01), IFRS (UK01), Ind AS (IN01) as reported; not restated to one standard (leases "
                   "are the main difference)."),
    ("Opening position:", "no opening balance sheet or Dec-2024 rates; Jan-2025 spot used as the historical rate; "
                          "January cash flow shown as one movement."),
    ("Checks:", f"{m['checks_summary']['total']} native-currency structural checks pass; workbook articulation and "
                "cash-flow tie-out read zero."),
    ("Confirmed at the checkpoint:", "GL authoritative for people cost (roster for counts only)."),
    ("Defaults awaiting confirmation:", "revolver due < 12 months; UK August dip genuine; budget as supplied; "
                                        "US01 reserve excluded from liquidity."),
    ("Bookings:", "contract value used as driver evidence; one 2024-dated row excluded."),
], size=13, space=6)

for sl in (prs.slides[0], prs.slides[len(prs.slides) - 1]):
    D.stamp_note(sl, REPORT_STAMP, dark=sl is prs.slides[0])
out = os.path.join(REVIEW_DIR, f"{META['period_label']}_Review_Deck_{CUR}.pptx")
written = D.save(out)
brlib.append_manifest(ENG_ROOT, {"module": "Reporting", "version": "1.0", "step": "build_deck (Review)",
                                 "inputs": [WORKBOOK, "_work/model.json"], "outputs": [os.path.relpath(written, ENG_ROOT)],
                                 "result": "BUILT", "type": "⚙ Script"})
print("Deck:", written, "| slides:", len(prs.slides))
