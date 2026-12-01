"""Phase 6c: board deck (.pptx), annual cadence. Every figure comes from model.json via common.py; charts are native
PowerPoint charts. Layout and branding come from the shared Reporting library (scripts/report/pptx_kit.py,
config/firm-profile.json)."""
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

from common import (BS, CF, CUR, END_TEXT, ENG_ROOT, FIRST, FYL, FYN, HEADLINES, IY, KPI, LAST, META, MON, ORDER, P,
                    PL, PROFILE, Q, REPORT_STAMP, REVIEW_DIR, START_TEXT, WORKBOOK, brlib, cr, lfl, m, mon_year, n, pct,
                    qsum, tk)
from pptx_kit import Deck  # noqa: E402  (path set by common)

D = Deck(PROFILE, f"{META['company']}  |  {FYL} (income year {IY}, {START_TEXT} - {END_TEXT})  |  {CUR}  |  IFRS as "
                  "adopted in Bangladesh")
prs = D.prs
tb, bullets, rect, new_slide, stat, chart, table = D.tb, D.bullets, D.rect, D.new_slide, D.stat, D.chart, D.table
NAVY, TEAL, AMBER, INK, MUTED, TINT, WHITE = D.NAVY, D.TEAL, D.AMBER, D.INK, D.MUTED, D.TINT, D.WHITE
HEAD, BODY = D.HEAD, D.BODY
PALE_AMBER = RGBColor(0xFD, 0xF0, 0xDC)
S = m["storylines"]
last_bs = BS[LAST]
st = m["statutory"]
s01, s02 = st["BD01"], st["BD02"]
vat, ait, lc = m["vat"], m["ait"], m["lc"]
wd = next(i for i in m["one_time_items"] if "write-down" in i["name"].lower())
vp = next(i for i in m["one_time_items"] if "vat" in i["name"].lower())
churn = m["churn_rows"][0]
H1, H2 = m["h1"], m["h2"]
mon = [MON[p] for p in P]
QN = {"Q1": "Q1 Jul-Sep", "Q2": "Q2 Oct-Dec", "Q3": "Q3 Jan-Mar", "Q4": "Q4 Apr-Jun"}
pro_forma_adj = -(s01["wppf_shortfall"] + s01["tax_shortfall"]) - (s02["wppf_shortfall"] + s02["tax_shortfall"])
gc_present = [g for g in m["gc_indicators"] if g[1] is True]

# 1 ------------------------------------------------------------------ title / executive summary
s = new_slide(None, dark=True, notes=(
    f"{FYL} revenue {tk(FYN['revenue'])}, Adjusted EBITDA {tk(FYN['adj_ebitda'])}, net profit {tk(FYN['net_income'])}. "
    f"Cash rose because of the cash credit; operating cash flow Jan-Jun was {tk(FYN['op_cf_h2'])}. "
    f"{len(gc_present)} going-concern indicators present (listed, no conclusion)."))
tb(s, 0.6, 0.6, 12, 0.6, META["company"].upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9), BODY)
tb(s, 0.6, 1.1, 12, 1.0, f"{FYL} Annual Business Review", 40, True, WHITE, HEAD)
tb(s, 0.6, 2.05, 12, 0.9, f"Income year {IY}: {START_TEXT} - {END_TEXT}  |  Reporting currency {CUR} (taka)  |  Basis: "
                          "IFRS as adopted in Bangladesh; BD03's USD books translated to BDT", 14,
   color=RGBColor(0xCA, 0xDC, 0xE8))
for i, (v, lbl) in enumerate([(HEADLINES["Revenue"], f"Revenue ({CUR}), {cr(FYN['revenue'])}"),
                              (HEADLINES["Adjusted EBITDA"], f"Adjusted EBITDA ({CUR}), {pct(FYN['adj_ebitda_pct'])} margin"),
                              (HEADLINES["Net profit"], f"Net profit ({CUR}), before unbooked WPPF / minimum tax"),
                              (HEADLINES["Closing cash"], f"Cash, {END_TEXT} ({CUR}), incl. {n(last_bs['debt_st'])} cash credit")]):
    stat(s, 0.6 + i * 3.1, 3.35, 2.9, 1.7, v, lbl, fill=RGBColor(0x16, 0x42, 0x6B), vcolor=WHITE,
         lcolor=RGBColor(0xCA, 0xDC, 0xE8), vsize=24)
tb(s, 0.6, 5.4, 12.1, 1.3, f"Profitable, but cash rose only because of borrowing: operating cash flow Jan-Jun was "
                           f"{n(FYN['op_cf_h2'])} {CUR}. VAT arrears, an unprovided WPPF and a minimum-tax shortfall "
                           "need action before the accounts are signed.", 17, False, WHITE, BODY, italic=True)

# 2 ------------------------------------------------------------------ storylines
s = new_slide("Five things the board should know", "Ranked: liquidity, statutory and data-integrity items ahead of "
              "performance", notes="Each storyline groups related red flags; the full list is in the workbook's Red Flags tab.")
for i, k in enumerate(ORDER):
    y = 1.75 + i * 1.02
    c = rect(s, 0.6, y, 0.75, 0.8, AMBER if i < 2 else TEAL, MSO_SHAPE.OVAL)
    c.text_frame.text = str(i + 1)
    pa = c.text_frame.paragraphs[0]
    pa.alignment = PP_ALIGN.CENTER
    pa.runs[0].font.size, pa.runs[0].font.bold, pa.runs[0].font.color.rgb = Pt(20), True, WHITE
    tb(s, 1.6, y - 0.05, 11.1, 0.4, S[k]["title"], 16, True, NAVY, BODY)
    tb(s, 1.6, y + 0.33, 11.1, 0.6, S[k]["headline"], 11, False, INK, BODY)

# 3 ------------------------------------------------------------------ liquidity (2+ going-concern indicators present)
s = new_slide("Cash credit draws mask negative operating cash flow",
              f"Cash, cash credit and operating cash flow by month, {CUR}",
              notes=S["S1"]["headline"] + " " + " ".join(S["S1"]["points"]))
chart(s, XL_CHART_TYPE.LINE_MARKERS, mon,
      [("Cash (incl. LC margin)", [BS[p]["cash"] for p in P]), ("Cash credit drawn", [BS[p]["debt_st"] for p in P]),
       ("Operating cash flow", [CF[p]["operating"] if p != FIRST else 0 for p in P])], 0.6, 1.75, 7.6, 5.0)
stat(s, 8.6, 1.9, 4.1, 1.45, n(FYN["op_cf_h2"]), f"Operating cash flow, Jan-Jun 2026 ({CUR})", fill=PALE_AMBER, vcolor=AMBER)
stat(s, 8.6, 3.55, 4.1, 1.45, n(last_bs["debt_st"]), f"Cash credit, {END_TEXT} ({CUR}); terms not supplied",
     fill=PALE_AMBER, vcolor=AMBER)
stat(s, 8.6, 5.2, 4.1, 1.45, f"{KPI[H1[-1]]['dso']:.0f} -> {KPI[LAST]['dso']:.0f}", "Receivable days, Dec to Jun (group)")

# 4 ------------------------------------------------------------------ statutory
s = new_slide("VAT arrears, missing WPPF, minimum-tax shortfall",
              f"Bangladesh statutory items, {FYL}, {CUR} (rates from the firm's tax table; review estimates)",
              notes=S["S2"]["headline"] + " " + " ".join(S["S2"]["points"]))
ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, mon, [("BD01 VAT payable (Mushak 9.1)", [vat["series"][p] for p in P])],
           0.6, 1.75, 6.4, 5.0, legend=False)
ch.value_axis.tick_labels.number_format = '#,##0.0,,"m"'
rows = [["Item", f"{CUR}"],
        ["BD01 VAT payable, 30 Jun", n(vat["series"][LAST])],
        [f"  {vat['months']:.1f}x the Jul-Dec average; charge booked", n(vp["amount"])],
        ["BD01 WPPF not provided (5%)", n(s01["wppf_shortfall"])],
        ["BD02 tax below 1% minimum tax", n(s02["tax_shortfall"])],
        ["BD01 AIT above the year's tax", n(ait["excess_over_fy_tax"])],
        ["Net profit if WPPF / minimum tax booked", n(FYN["net_income"] + pro_forma_adj)]]
table(s, 7.3, 1.75, 5.4, rows, [3.7, 1.7], size=12, row_h=0.5, bold_rows=(6,))
tb(s, 7.3, 5.6, 5.4, 1.2, "BD03 (EPZ) tax and workers' fund not tested: EPZ incentives are not in the tax table.", 11,
   color=MUTED, italic=True)

# 5 ------------------------------------------------------------------ KPI dashboard
s = new_slide("KPI dashboard", f"Fiscal-quarter scorecard, {CUR} (Q1 = Jul-Sep)", notes="All KPIs are formulas in the "
                                                                                       "workbook's KPI Dashboard tab.")
qe = {qn: Q[qn][-1] for qn in Q}
rows = [["KPI"] + [QN[qn] for qn in Q] + [FYL],
        ["Revenue"] + [n(qsum("revenue", qn)) for qn in Q] + [HEADLINES["Revenue"]],
        ["Gross margin (before depreciation)"] + [pct(qsum("gross_profit", qn) / qsum("revenue", qn)) for qn in Q] +
        [pct(FYN["gm_pct"])],
        ["Adjusted EBITDA"] + [n(qsum("adj_ebitda", qn)) for qn in Q] + [HEADLINES["Adjusted EBITDA"]],
        ["Net profit"] + [n(qsum("net_income", qn)) for qn in Q] + [HEADLINES["Net profit"]],
        ["Operating cash flow"] + [n(sum(CF[p]["operating"] for p in Q[qn][1 if qn == "Q1" else 0:])) for qn in Q] +
        [n(FYN["op_cf_aug_jun"])],
        ["Cash, quarter-end"] + [n(BS[qe[qn]]["cash"]) for qn in Q] + [HEADLINES["Closing cash"]],
        ["Unrestricted cash, quarter-end"] + [n(BS[qe[qn]]["unrestricted_cash"]) for qn in Q] +
        [HEADLINES["Unrestricted cash"]],
        ["Cash credit, quarter-end"] + [n(BS[qe[qn]]["debt_st"]) for qn in Q] + [n(last_bs["debt_st"])],
        ["Receivable days (DSO)"] + [f"{KPI[qe[qn]]['dso']:.0f}" for qn in Q] + [f"{KPI[LAST]['dso']:.0f}"],
        ["Inventory days (DIO)"] + [f"{KPI[qe[qn]]['dio']:.0f}" for qn in Q] + [f"{KPI[LAST]['dio']:.0f}"],
        ["Headcount, quarter-end"] + [n(KPI[qe[qn]]["headcount"]) for qn in Q] + [n(KPI[LAST]["headcount"])]]
table(s, 0.6, 1.7, 12.1, rows, [3.6, 1.7, 1.7, 1.7, 1.7, 1.7], size=12, row_h=0.39, bold_rows=(1, 3))
tb(s, 0.6, 6.55, 12.1, 0.4, "Q1 operating cash flow covers Aug-Sep only: July cannot be analysed by line (no opening "
                           "balance sheet).", 11, color=MUTED, italic=True)

# 6 ------------------------------------------------------------------ P&L / seasonality
s = new_slide("Revenue peaks before each Eid", f"Monthly revenue and Adjusted EBITDA, {CUR}; Eid-month spikes are "
              "seasonal, not anomalies", notes="Salaries carry the Eid festival bonus in Mar and May 2026; demand rises "
                                             "before each Eid. These months are listed as explained, not as red flags.")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, mon, [("Revenue", [PL[p]["revenue"] for p in P]),
                                               ("Adjusted EBITDA", [PL[p]["adj_ebitda"] for p in P])], 0.6, 1.75, 7.6, 5.0)
rect(s, 8.6, 1.85, 4.1, 4.8, TINT)
bullets(s, 8.85, 2.05, 3.7, 4.5, [
    ("Eid", f"{', '.join(f'{mon_year(p)} ({v})' for p, v in sorted(m['eid_months'].items()))}: festival bonus and "
            "pre-Eid demand."),
    ("Exports", f"{pct(FYN['rev_exp'] / FYN['revenue'])} of revenue (BD01 Middle East, BD03 EPZ)."),
    ("Operating profit", f"{n(FYN['ebit_pre'])} {CUR} before one-time items; {n(FYN['ebit'])} {CUR} as reported."),
], size=13)

# 7 ------------------------------------------------------------------ revenue drivers / churn
bk = {t: sum(m["bookings"][p][t] for p in P) for t in ("New Business", "Expansion", "Renewal", "Contraction", "Churn")}
s = new_slide("Losing Meghna Trade Links; export-buyer concentration",
              f"Bookings by type, {FYL}, contract value in {CUR} (explains movements; does not tie to revenue)",
              notes=S["S4"]["headline"])
ch = chart(s, XL_CHART_TYPE.BAR_CLUSTERED, list(bk), [("Bookings, BDT million", list(bk.values()))], 0.6, 1.75, 7.4,
           5.0, legend=False, labels=True, fmt='#,##0,,"m"')
ch.value_axis.maximum_scale = max(bk.values()) * 1.25          # room for the largest label
ch.value_axis.minimum_scale = min(min(bk.values()) * 5, 0)   # room for the churn label left of its bar
ch.value_axis.major_unit = 500_000_000
stat(s, 8.4, 1.9, 4.3, 1.5, n(-churn["amount"]), f"{churn['customer']} contract value lost, {mon_year(churn['period'])} "
                                                 f"({CUR})", fill=PALE_AMBER, vcolor=AMBER)
bullets(s, 8.4, 3.65, 4.3, 3.0, [f"BD02 revenue Feb-Jun {pct(m['bud02_feb_jun'][0] / m['bud02_feb_jun'][1] - 1)} vs budget.",
                                 f"{m['top_customers'][0][0]}: {pct(m['top1'])} of gross bookings; top 5: {pct(m['top5'])}."],
        size=13)

# 8 ------------------------------------------------------------------ earnings quality
s = new_slide("From reported net profit to Adjusted EBITDA",
              f"{FYL}, {CUR}. Reported figure first; the only add-backs are the two tagged one-time items",
              notes="The FX loss on LC payables recurs while the taka weakens, so it is not added back.")
bridge = [["Step", f"{FYL} ({CUR})"], ["Net profit (reported)", HEADLINES["Net profit"]],
          ["+ Income tax and WPPF", n(FYN["tax"] + FYN["wppf"])],
          ["+ Finance cost, FX loss and other", n(FYN["int_exp"] - FYN["int_inc"] - FYN["fx"] + FYN["other_exp"]
                                                 - FYN["other_inc"] - FYN["ic"])],
          ["Operating profit (reported)", n(FYN["ebit"])], ["+ Depreciation", n(FYN["da"])],
          ["EBITDA (reported)", n(FYN["ebitda"])], [f"+ Expired-stock write-down ({mon_year(wd['period'])})", n(wd["amount"])],
          [f"+ VAT late-payment charge ({mon_year(vp['period'])})", n(vp["amount"])],
          ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]]]
table(s, 0.6, 1.75, 7.4, bridge, [5.2, 2.2], size=14, row_h=0.5, bold_rows=(1, 4, 6, 9))
rect(s, 8.4, 1.85, 4.3, 4.5, TINT)
bullets(s, 8.65, 2.05, 3.9, 4.2, [
    ("FX loss:", f"{n(lc['fx_loss_fy'])} {CUR} on USD LC payables (USD {lc['usd']:,.0f} at 30 Jun); a further 5% "
                 f"dollar rise costs about {n(0.05 * lc['bdt'])} {CUR}."),
    ("Not booked:", f"WPPF and minimum tax would reduce net profit by about {n(-pro_forma_adj)} {CUR}."),
], size=13)

# 9 ------------------------------------------------------------------ data integrity / intercompany
s = new_slide("Intercompany goods in transit and data gaps", "Items to fix in the next export",
              notes=S["S3"]["headline"] + " " + " ".join(S["S3"]["points"]))
cards = [("Goods in transit", f"{mon_year(LAST)}: BD01 invoiced {n(m['ic_residual'][LAST])} {CUR} that BD02 had not "
                              "booked; offset in BD02's cost of sales, disclosed."),
         ("No BD03 budget", "The EPZ unit has no budget rows; it is outside the budget comparison."),
         ("Bookings after year-end", f"{len(m['excluded_bookings'])} rows dated Jul-Aug 2026 excluded from {FYL}."),
         ("BD03 dates", "No day above 12 in any BD03 date: read as DD/MM (Bangladesh convention). Confirm."),
         ("USD ERQ account", "BD01 holds an Export Retention Quota account in USD: legitimate, translated at spot, ties "
                             "to the ledger. Not an error."),
         ("Facility terms", "Cash credit limit, expiry and covenants not supplied: headroom not testable.")]
for i, (h, t) in enumerate(cards):
    x, y = 0.6 + (i % 3) * 4.1, 1.8 + (i // 3) * 2.55
    rect(s, x, y, 3.85, 2.3, TINT)
    tb(s, x + 0.25, y + 0.2, 3.4, 0.5, h, 17, True, TEAL)
    tb(s, x + 0.25, y + 0.8, 3.4, 1.4, t, 13, False, INK)

# 10 ----------------------------------------------------------------- budget vs actual
cats = [("revenue", "Revenue"), ("cogs", "Cost of sales"), ("sm", "Selling & distribution"), ("ga", "G&A")]
s = new_slide("BD02 fell short of budget after losing its largest distributor",
              "Like-for-like FY variance vs Original Budget (BD01 + BD02 budgeted accounts, entity level)",
              notes="BD03 has no budget and is outside the comparison.")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [c[1] for c in cats], [("Variance vs budget", [lfl(c[0])[2] for c in cats])],
      0.6, 1.75, 7.4, 5.0, legend=False, labels=True, fmt='0.0%')
stat(s, 8.4, 1.9, 4.3, 1.5, pct(m["bud02_feb_jun"][0] / m["bud02_feb_jun"][1] - 1), "BD02 revenue vs budget, Feb-Jun 2026",
     fill=PALE_AMBER, vcolor=AMBER)
bullets(s, 8.4, 3.65, 4.3, 3.0, ["BD01 campaign spend in Feb and May ran over the advertising budget.",
                                 "Bring BD03 (EPZ) into the FY2027 budget."], size=13)

# 11 ----------------------------------------------------------------- headcount
s = new_slide("Headcount steady; Eid bonus explains the salary spikes",
              f"Month-end headcount by entity: {KPI[FIRST]['headcount']} in {mon_year(FIRST)} to {KPI[LAST]['headcount']} "
              f"in {mon_year(LAST)}", notes="Roster cost equals ledger salaries in normal months; Eid months add the bonus.")
chart(s, XL_CHART_TYPE.COLUMN_STACKED, mon,
      [(e, [sum(v["heads"] for v in m["hc"][e][p].values()) for p in P]) for e in m["entities"]], 0.6, 1.75, 7.6, 5.0)
rect(s, 8.6, 1.85, 4.1, 4.8, TINT)
bullets(s, 8.85, 2.05, 3.7, 4.5, [
    ("Cost per FTE", f"{n(KPI[LAST]['cost_per_head'])} {CUR}/month ({mon_year(LAST)}, ledger basis)."),
    ("Eid months", "Ledger salaries exceed the roster by the festival bonus; seasonal, not a red flag."),
    ("Data", "BD03 hire / leave dates read as DD/MM (unproven)."),
], size=13)

# 12 ----------------------------------------------------------------- risks & red flags
s = new_slide("Risks and red flags", f"{len(m['flags'])} thresholds tripped, grouped into storylines; "
              f"{len(m['explained'])} Eid-month spikes explained, not flagged",
              notes="Full list with values and thresholds: workbook Red Flags & Variance Log tab, memo Appendix A.")
rows = [["#", "Storyline", "Flags", "Main triggers"]]
for i, k in enumerate(ORDER + ["S6"], start=1):
    fl = [f for f in m["flags"] if f["storyline"] == k]
    trig = sorted({f["metric"].split(":")[0] for f in fl})
    rows.append([str(i) if k != "S6" else "-", S[k]["title"].split(" (")[0], str(len(fl)), ", ".join(trig)])
table(s, 0.6, 1.75, 12.1, rows, [0.5, 4.0, 0.8, 6.8], size=10, row_h=0.62, left_cols=(0, 1, 3))

# 13 ----------------------------------------------------------------- multi-year trend
s = new_slide("Multi-year trend: first year of history",
              f"No FY2025 figures were supplied; {FYL} months were backfilled in one batch. Year-on-year starts in FY2027",
              notes="Quarterly trend for the one year available.")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [QN[qn] for qn in Q],
      [("Revenue", [qsum("revenue", qn) for qn in Q]), ("Adjusted EBITDA", [qsum("adj_ebitda", qn) for qn in Q])],
      0.6, 1.75, 12.1, 5.0)

# 14 ----------------------------------------------------------------- FY2027 budget inputs
s = new_slide("FY2027 budget inputs", "Where this year's actuals should change next year's budget",
              notes="Inputs for the FY2027 budget (income year 2026-27), not a forecast.")
cards = [("Working capital", f"Targets for receivable days (now {KPI[LAST]['dso']:.0f}) and raw-material cover."),
         ("Statutory first", "Pay VAT arrears; provide WPPF; budget BD02 at the minimum tax."),
         ("Re-base BD02", f"Budget without {churn['customer']}."),
         ("Budget BD03", "Bring the EPZ unit into the group budget."),
         ("USD cost", "Plan LC payments at a weaker taka; review usance and cover."),
         ("Data gaps", "Facility terms, BD03 EPZ tax status, opening balance sheet.")]
for i, (h, t) in enumerate(cards):
    x, y = 0.6 + (i % 3) * 4.1, 1.8 + (i // 3) * 2.55
    rect(s, x, y, 3.85, 2.3, TINT)
    tb(s, x + 0.25, y + 0.2, 3.4, 0.5, h, 17, True, TEAL)
    tb(s, x + 0.25, y + 0.8, 3.4, 1.4, t, 14, False, INK)

# 15 ----------------------------------------------------------------- outlook
s = new_slide("Outlook and next-period focus", None, dark=True, notes="Items to report back on at the next review.")
for i, t in enumerate(["Pay or schedule the VAT arrears; stop the late-payment interest",
                       "Report receivable days and raw-material cover monthly",
                       "Book the June goods in transit in BD02",
                       "Supply the cash credit terms so headroom can be tested"]):
    y = 1.6 + i * 1.25
    c = rect(s, 0.6, y, 0.7, 0.7, TEAL, MSO_SHAPE.OVAL)
    c.text_frame.text = str(i + 1)
    c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    c.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
    c.text_frame.paragraphs[0].runs[0].font.bold = True
    tb(s, 1.55, y + 0.08, 11, 0.6, t, 20, False, WHITE, BODY)

# 16 ----------------------------------------------------------------- appendix
s = new_slide("Appendix: methodology and data lineage", None,
              notes=f"Source workbook {WORKBOOK}; judgment log has {len(m['jlog'])} entries.")
bullets(s, 0.6, 1.4, 12.1, 5.4, [
    ("Source:", f"one input workbook (8 category tabs) for {META['company']}, {FYL}; all figures from {WORKBOOK}."),
    ("Consolidation:", f"3 wholly owned entities; BD03 (EPZ, USD books) translated at spot / average; "
                       f"{n(FYN['ic_eliminated'])} {CUR} intercompany income eliminated."),
    ("Framework:", "IFRS as adopted in Bangladesh for all entities; income year 1 Jul - 30 Jun."),
    ("Tax rates:", f"from the firm's tax table ({', '.join(META['tax_entries'])}, verified {META['tax_table_verified']}); "
                   "review estimates, not a tax provision."),
    ("Opening position:", "no opening balance sheet or 30 Jun 2025 rate; Jul-2025 spot used as the historical rate; July "
                          "cash flow shown as one movement."),
    ("Checks:", f"{m['checks_summary']['total']} native-currency structural checks pass; workbook articulation and "
                "cash-flow tie-out read zero."),
    ("Defaults awaiting confirmation:", "BD03 dates DD/MM; cash credit due < 12 months; goods in transit; WPPF and "
                                        "minimum tax shown, not booked; BD03 EPZ tax untested."),
], size=13, space=6)

for sl in (prs.slides[0], prs.slides[len(prs.slides) - 1]):
    D.stamp_note(sl, REPORT_STAMP, dark=sl is prs.slides[0])
out = os.path.join(REVIEW_DIR, f"{META['period_label']}_Review_Deck_{CUR}.pptx")
written = D.save(out)
brlib.append_manifest(ENG_ROOT, {"module": "Reporting", "version": "1.0", "step": "build_deck (Review)",
                                 "inputs": [WORKBOOK, "_work/model.json"], "outputs": [os.path.relpath(written, ENG_ROOT)],
                                 "result": "BUILT", "type": "⚙ Script"})
print("Deck:", written, "| slides:", len(prs.slides))
