"""Phase 6b: CFO / board executive memo (.docx). Every figure comes from model.json via common.py.
Layout and branding come from the shared Reporting library (scripts/report/docx_kit.py, config/firm-profile.json)."""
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

from docx.shared import Pt  # noqa: F401

from common import (BS, CF, CUR, DEC, ENG_ROOT, FYL, FYN, HEADLINES, JAN, KPI, META, MON, ORDER, P, PL, PROFILE, Q,
                    REPORT_STAMP, REVIEW_DIR, WORKBOOK, brlib, gm_ex_hw, lfl, m, n, pct, qsum, usd)
from docx_kit import MemoDoc  # noqa: E402  (path set by common)

M = MemoDoc(PROFILE)
doc, para, bullet, table, NAVY = M.doc, M.para, M.bullet, M.table, M.NAVY

S = m["storylines"]
dec_bs = BS[DEC]
gm_h1 = sum(PL[p]["gross_profit"] for p in P[:6]) / sum(PL[p]["revenue"] for p in P[:6])
gm_q4 = qsum("gross_profit", "Q4") / qsum("revenue", "Q4")
mix_pts = (gm_q4 - gm_h1) - (gm_ex_hw(Q["Q4"]) - gm_ex_hw(P[:6]))
restr = next(i for i in m["one_time_items"] if "restructuring" in i["name"].lower())
wdown = next(i for i in m["one_time_items"] if "write-down" in i["name"].lower())
draw_p, draw_amt = m["debt_draws"][0]
rs = m["restatement"]
hc_e = {e: (sum(v["heads"] for v in m["hc"][e][JAN].values()), sum(v["heads"] for v in m["hc"][e][DEC].values()))
        for e in m["entities"]}
rif_total = sum(x[3] for x in m["rif"])
rif_hw = sum(x[3] for x in m["rif"] if "hardware" in x[2].lower())
cc = m["const_ccy"]
fx_rev = sum(cc[p]["revenue"]["reported"] - cc[p]["revenue"]["constant"] for p in P)
fx_ebitda = sum(cc[p]["adj_ebitda"]["reported"] - cc[p]["adj_ebitda"]["constant"] for p in P)
churn = m["churn_rows"][0]
uk_churn_aug = [b for b in m["churn_rows"] if b["entity"] == "UK01" and b["period"] == "2025-08"]
fcf_feb_dec = FYN["fcf_feb_dec"]
monthly_pre_one_time_ni = [PL[p]["net_income"] + PL[p]["one_time"] for p in P]
_y, _mo, _d = META["generated"].split("-")
PREPARED = f"{int(_d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(_mo) - 1]} {_y}"
gc_present = [g for g in m["gc_indicators"] if g[1] is True]
gc_untestable = [g for g in m["gc_indicators"] if g[1] is None]
gc_absent = [g for g in m["gc_indicators"] if g[1] is False]

# ------------------------------------------------------------------ cover
para(META["company"], bold=True, size=18, after=0).runs[0].font.color.rgb = NAVY
para(f"Annual Business Review - Executive Memo, {FYL}", bold=True, size=13, after=8)
for k, v in [("Fiscal period", META["period_text"]),
             ("Reporting currency", f"{CUR} (all figures in {CUR} unless stated)"),
             ("Accounting basis", META["basis"]), ("Cadence", META["cadence"]),
             ("Prepared", PREPARED + ", from the consolidated workbook " + WORKBOOK),
             ("Status", "Draft for CFO review. Data validated at the Phase 2.5 checkpoint; items still awaiting "
                        "management confirmation are run on documented defaults (see section 9)."),
             ("Basis of preparation", PROFILE["disclaimers"][PROFILE["engagement_types"]["review"]])]:
    p = para(after=1)
    p.add_run(f"{k}: ").bold = True
    p.add_run(v)

# ------------------------------------------------------------------ 1 executive summary
doc.add_heading("1. Executive summary", 1)
before = ("before those items the group made a profit every month"
          if all(v > 0 for v in monthly_pre_one_time_ni) else "")
para(f"{FYL} revenue was {usd(FYN['revenue'])} with a gross margin of {pct(FYN['gm_pct'])} and Adjusted EBITDA of "
     f"{usd(FYN['adj_ebitda'])} (reported EBITDA {usd(FYN['ebitda'])}). The year closed with a net loss of {usd(FYN['net_income'])}, driven by "
     f"{usd(FYN['one_time'])} of one-time costs from exiting the Legacy Hardware line"
     + (f"; {before}." if before else ".") +
     f" Year-end cash of {usd(dec_bs['cash'])} includes a {usd(draw_amt)} revolver draw and "
     f"{usd(dec_bs['restricted_cash'])} of restricted cash, so underlying liquidity is better described by "
     f"unrestricted cash of {usd(dec_bs['unrestricted_cash'])} and Feb-Dec free cash flow of {usd(fcf_feb_dec)}.")
table([f"Headline ({CUR})", FYL],
      [["Revenue", HEADLINES["Revenue"]], ["Gross margin", pct(FYN["gm_pct"])],
       ["Operating income (reported)", n(FYN["ebit"])],
       ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]], ["Adjusted EBITDA margin", pct(FYN["adj_ebitda_pct"])],
       ["One-time items", n(FYN["one_time"])], ["Net income", HEADLINES["Net income"]],
       ["Free cash flow (Feb-Dec)", n(fcf_feb_dec)], [f"Ending cash, 31 Dec {META['fy']}", HEADLINES["Ending cash"]],
       [f"Unrestricted cash, 31 Dec {META['fy']}", HEADLINES["Unrestricted cash"]],
       [f"Revolver drawn, 31 Dec {META['fy']}", n(dec_bs["debt"])],
       [f"Headcount, 31 Dec {META['fy']}", n(KPI[DEC]["headcount"])]], widths=[9, 5])
para("What the board should focus on, in priority order (liquidity and structural items ahead of performance):",
     bold=True)
for s in ORDER:
    p = doc.add_paragraph(style="List Number")
    p.add_run(S[s]["title"] + ". ").bold = True
    p.add_run(S[s]["headline"])
    p.paragraph_format.space_after = Pt(3)

# ------------------------------------------------------------------ 2 financial performance
doc.add_heading("2. Financial performance", 1)
rows = []
for lbl, k in (("Revenue", "revenue"), ("Gross profit", "gross_profit"), ("Operating expenses", "opex"),
               ("Operating income before one-time items", "ebit_pre"), ("One-time items", "one_time"),
               ("Operating income (reported)", "ebit"), ("Adjusted EBITDA", "adj_ebitda"),
               ("Net income", "net_income")):
    sign = -1 if k == "one_time" else 1
    rows.append([lbl] + [n(sign * qsum(k, qn)) for qn in Q] + [n(sign * FYN[k])])
rows.insert(2, ["Gross margin %"] + [pct(qsum("gross_profit", qn) / qsum("revenue", qn)) for qn in Q] +
            [pct(FYN["gm_pct"])])
table([CUR] + list(Q) + [FYL], rows, widths=[5, 2.4, 2.4, 2.4, 2.4, 2.6], bold_rows=(0, 6, 7, 8))
para(f"Revenue grew every quarter, from {n(qsum('revenue', 'Q1'))} in Q1 to {n(qsum('revenue', 'Q4'))} in Q4 "
     f"({pct(qsum('revenue', 'Q4') / qsum('revenue', 'Q1') - 1)}), even as hardware revenue ran off. Subscription "
     f"revenue was {pct(FYN['rev_sub'] / FYN['revenue'])} of the total.")
para("Margin bridge", bold=True, after=0)
para(f"Gross margin rose from {pct(gm_h1)} in H1 to {pct(gm_q4)} in Q4, a change of "
     f"{(gm_q4 - gm_h1) * 100:+.1f} points. Excluding hardware, margin moved only from {pct(gm_ex_hw(P[:6]))} to "
     f"{pct(gm_ex_hw(Q['Q4']))}: about {mix_pts * 100:.1f} points of the improvement is the mix effect of dropping "
     f"a low-margin line, not an operating improvement. The FY2026 plan should start from the ex-hardware margin.")
para(f"Presentation note: the source ledger codes the {usd(restr['amount'])} restructuring charge and the "
     f"{usd(wdown['amount'])} inventory write-down below operating income. This review presents both within "
     f"reported operating income as separate one-time captions, so operating income reads {usd(FYN['ebit'])} "
     f"({usd(FYN['ebit_pre'])} before those items). Both are added back only in Adjusted EBITDA.", italic=True)

# ------------------------------------------------------------------ 3 earnings quality
doc.add_heading("3. Earnings quality: reported to Adjusted EBITDA", 1)
table([f"{FYL} ({CUR})", "Amount"],
      [["Net income (reported)", HEADLINES["Net income"]], ["+ Income tax", n(FYN["tax"])],
       ["+ Net interest and FX", n(FYN["int_exp"] - FYN["int_inc"] - FYN["fx"])],
       ["+ Other income / expense, net", n(FYN["other_exp"] - FYN["other_inc"])],
       ["Operating income (reported)", n(FYN["ebit"])],
       ["+ Depreciation & amortization", n(FYN["da"])], ["EBITDA (reported)", n(FYN["ebitda"])],
       [f"+ {restr['name']} ({MON[restr['period']]})", n(restr["amount"])],
       [f"+ {wdown['name']} ({MON[wdown['period']]})", n(wdown["amount"])],
       ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]]],
      widths=[9, 5], bold_rows=(0, 4, 6, 9))
bullet(f" {restr['name']} {usd(restr['amount'])} ({MON[restr['period']]}) and {wdown['name']} "
       f"{usd(wdown['amount'])} ({MON[wdown['period']]}) are both tagged one-time in the ledger and tied to the "
       f"hardware sunset. Each appears once this year.", "One-time items:")
bullet(" " + "; ".join(f"{MON[x['period']]} {usd(x['excess'])} above the {usd(x['run_rate'])} monthly run-rate"
                       for x in m["legal_excess"]) +
       " in US01 professional fees, noted as restructuring-related but not tagged one-time. They are not added "
       "back; Adjusted EBITDA would rise by their sum if management chooses to treat them as one-time.",
       "Not added back:")
bullet(f" the file carries restated figures for {rs['entity']} {MON[rs['period']]} revenue "
       f"({usd(rs['as_restated'])}; previously reported {usd(rs['as_restated'] + rs['amount'])}, "
       f"a {usd(rs['amount'])} cutoff error). Both values are kept in the workbook.", "Restatement:")

# ------------------------------------------------------------------ 4 balance sheet & cash
doc.add_heading("4. Balance sheet and cash position", 1)
table([f"31 Dec {META['fy']} ({CUR})", "Amount"],
      [["Cash & equivalents", HEADLINES["Ending cash"]],
       ["  of which restricted (lease security deposit)", n(dec_bs["restricted_cash"])],
       ["  Unrestricted cash", HEADLINES["Unrestricted cash"]], ["Accounts receivable, net", n(dec_bs["ar"])],
       ["Deferred revenue", n(dec_bs["defrev"])], ["Short-term debt (revolver)", n(dec_bs["debt"])],
       ["Total assets", n(dec_bs["total_assets"])], ["Total equity", n(dec_bs["total_equity"])],
       ["  of which cumulative translation adjustment", n(dec_bs["cta"])]], widths=[9, 5], bold_rows=(0, 6, 7))
table([f"Cash flow, Feb-Dec ({CUR})", "Amount"],
      [["Operating cash flow", n(FYN["op_cf_feb_dec"])],
       ["Investing cash flow", n(sum(CF[p]["investing"] for p in P[1:]))],
       ["Free cash flow", n(fcf_feb_dec)], ["Financing (revolver draw)", n(FYN["financing_feb_dec"])],
       ["FX effect on cash", n(sum(CF[p]["fx_effect"] for p in P[1:]))],
       ["January movement (not analysable by line)", n(CF[JAN]["unanalysed_jan"])]], widths=[9, 5],
      bold_rows=(2,))
for pt in [S["S1"]["headline"]] + S["S1"]["points"]:
    bullet(" " + pt)
para("Going-concern indicators (a factual list, not a going-concern conclusion):", bold=True, after=1)
for g in gc_present:
    bullet(f" {g[2]}.", f"Present - {g[0]}:")
for g in gc_untestable:
    bullet(f" {g[2]}.", f"Not testable - {g[0]}:")
bullet(" " + "; ".join(f"{g[0].lower()} ({g[2]})" for g in gc_absent) + ".", "Not present:")

# ------------------------------------------------------------------ 5 revenue drivers
doc.add_heading("5. Revenue and growth drivers", 1)
table([f"{FYL} revenue ({CUR})", "Amount", "Share"],
      [[lbl, n(FYN[k]), pct(FYN[k] / FYN["revenue"])] for lbl, k in
       (("Subscription", "rev_sub"), ("Professional services", "rev_svc"), ("Legacy hardware (exited)", "rev_hw"),
        ("Other", "rev_other"))] + [["Total", HEADLINES["Revenue"], "100.0%"]], widths=[8, 4, 3], bold_rows=(4,))
bk = {t: sum(m["bookings"][p][t] for p in P) for t in ("New Business", "Expansion", "Renewal", "Contraction", "Churn")}
table([f"Bookings, contract value ({CUR})", FYL], [[t, n(v)] for t, v in bk.items()], widths=[9, 5])
para("Bookings are contract value and are used to explain movements; they do not tie to recognized revenue.",
     italic=True)
for pt in [S["S3"]["headline"]] + S["S3"]["points"]:
    bullet(" " + pt)
bullet(f" {S['S4']['headline']} {S['S4']['points'][0]}" +
       (" No UK churn or contraction was booked in August." if not uk_churn_aug else ""), "UK, August:")

# ------------------------------------------------------------------ 6 headcount
doc.add_heading("6. Headcount and organization", 1)
table(["Month-end headcount", f"Jan {META['fy']}", f"Dec {META['fy']}", "Change"],
      [[e, hc_e[e][0], hc_e[e][1], f"{hc_e[e][1] - hc_e[e][0]:+d}"] for e in hc_e] +
      [["Group", KPI[JAN]["headcount"], KPI[DEC]["headcount"], f"{KPI[DEC]['headcount'] - KPI[JAN]['headcount']:+d}"]],
      widths=[6, 3, 3, 3], bold_rows=(3,))
bullet(f" {rif_total} involuntary departures in the year, {rif_hw} of them in US Hardware Mfg Support, in line "
       f"with the hardware exit.", "Reduction in force:")
bullet(f" IN01 grew from {hc_e['IN01'][0]} to {hc_e['IN01'][1]}, mainly engineering, which drives several "
       f"headcount-growth flags (appendix).", "Growth in India:")
bullet(f" GL people cost per FTE was {usd(KPI[JAN]['cost_per_head'])} a month in January and "
       f"{usd(KPI[DEC]['cost_per_head'])} in December. The HR roster's fully-loaded cost does not agree with the "
       "ledger (roster / GL: " + ", ".join(f"{e} {v:.2f}x" for e, v in m["roster_ratio"].items()) +
       "); the ledger is used for all cost and the roster for counts only. This needs reconciling before FY2026 "
       "workforce planning.", "Cost per head:")

# ------------------------------------------------------------------ 7 budget
doc.add_heading("7. Budget vs actual (like-for-like)", 1)
names = {"revenue": "Revenue", "cogs": "Cost of revenue", "sm": "Sales & marketing", "rd": "Research & development",
         "ga": "General & administrative"}
table([f"US01 + UK01 budgeted accounts ({CUR})", "Actual", "Budget", "Variance"],
      [[names[c], n(lfl(c)[0]), n(lfl(c)[1]), pct(lfl(c)[2])] for c in names], widths=[7, 3, 3, 2.5])
para("Both sides are translated at actual average rates, so the comparison is FX-neutral. India has no budget and "
     "is excluded, as are intercompany and below-EBIT lines.", italic=True)
bullet(" " + S["S5"]["headline"] + " " + S["S5"]["points"][0])

# ------------------------------------------------------------------ 8 risks
doc.add_heading("8. Risks and watch items", 1)
para(f"{len(m['flags'])} thresholds were tripped this cycle. They are grouped into the storylines above; the full "
     "list, with values and thresholds, is in Appendix A and the workbook's Red Flags & Variance Log tab.")
for s in ORDER + ["S6"]:
    fl = [f for f in m["flags"] if f["storyline"] == s]
    bullet(f" {len(fl)} flag(s): " + "; ".join(sorted({f['metric'] for f in fl})), S[s]["title"] + ".")
direction = "added" if fx_ebitda >= 0 else "reduced"
fx_share = abs(fx_ebitda) / FYN["adj_ebitda"]
bullet(f" against Jan-{META['fy']} rates, translation {'added' if fx_rev >= 0 else 'reduced'} revenue by "
       f"{usd(abs(fx_rev))} and {direction} Adjusted EBITDA by {usd(abs(fx_ebitda))} ({pct(fx_share)} of Adjusted "
       f"EBITDA, {'below' if fx_share < 0.02 else 'above'} the 2% materiality trigger).", "FX:")

# ------------------------------------------------------------------ 9 scope & comparability
doc.add_heading("9. Scope, comparability and judgment calls", 1)
for lead, text in [
    ("Accounting standards.", " US01 reports under US GAAP, UK01 under IFRS and IN01 under Ind AS. Figures are "
                              "translated and combined, not restated to one standard. Leases are the main "
                              "divergence (ASC 842 vs IFRS 16; IN01 has no lease accounts)."),
    ("Translation.", " No opening balance sheet or Dec-2024 rates were supplied; opening equity and cash use "
                     "Jan-2025 spot as the historical rate, and the CTA shown is the FY movement from that base."),
    ("Intercompany.", f" {usd(FYN['ic_eliminated'])} of intercompany revenue (India R&D recharge, UK management "
                      f"fee) was eliminated, netting to zero. India's receivable from US01 "
                      f"({usd(m['ic_balance'][DEC])} at year-end) was eliminated against US01 Accounts Payable, "
                      f"because US01 has no separate intercompany account."),
    ("Confirmed at the checkpoint.", " The ledger is authoritative for all people cost; the HR roster is used "
                                     "for head counts, hires and leavers only."),
    ("Run on defaults, awaiting management confirmation.", " The revolver is treated as due within 12 months "
                                                           "(terms not supplied); the UK August dip is treated as a "
                                                           "genuine shortfall; the budget is used as supplied "
                                                           "(original plan); the US01 reserve account is excluded "
                                                           "from liquidity. Each is an open item on the sign-off "
                                                           "file."),
    ("History.", f" This is the first cycle: all twelve months of {FYL} were loaded in one batch, so trends are "
                 "a backfilled history rather than periods reviewed as they occurred."),
]:
    bullet(text, lead)
para(f"Every judgment call is listed with its confidence tier in the workbook's Assumptions & Judgment Log "
     f"({len(m['jlog'])} entries).")

# ------------------------------------------------------------------ 10-11 annual sections
doc.add_heading("10. Multi-year trend", 1)
para(f"Not available this cycle: {FYL} is the first year in the history workbook and no prior-year data was "
     "supplied. Year-on-year comparisons begin with FY2026.")
doc.add_heading("11. Strategic narrative and FY2026 planning inputs", 1)
q4 = {k: qsum(k, "Q4") for k in ("revenue", "rev_hw")}
for lead, text in [
    ("Start from the post-exit run-rate.", f" Q4 revenue annualizes to {usd(q4['revenue'] * 4)}, of which hardware "
                                           f"is only {usd(q4['rev_hw'] * 4)}. Plan without the "
                                           f"{usd(FYN['rev_hw'])} of {FYL} hardware revenue, and set margin from the "
                                           f"ex-hardware {pct(gm_ex_hw(Q['Q4']))}."),
    ("Budget India.", " IN01 carries a growing engineering team with no budget; include it so the FY2026 "
                      "comparison covers the whole group."),
    ("Re-base sales & marketing.", f" S&M ran {pct(lfl('sm')[2])} over budget for the year, concentrated in Q3. "
                                   "Either the plan was too low or spend needs a control point."),
    ("Protect the largest accounts.", f" One churn ({churn['customer']}) cost {usd(-churn['amount'])} of contract "
                                      f"value, most of the year's losses; put renewal risk reviews on the top "
                                      f"accounts. Concentration itself is within thresholds (top customer "
                                      f"{pct(m['top1'])} of gross bookings)."),
    ("Close the data gaps.", " Supply the revolver's limit, maturity and covenants (tab 08_Debt_Covenants), a US01 "
                             "intercompany payable account, an opening balance sheet, and a reconciliation of "
                             "roster cost to payroll."),
]:
    bullet(text, lead)

# ------------------------------------------------------------------ 12 outlook
doc.add_heading("12. Outlook and next-period focus", 1)
for t in ["Confirm whether the UK August shortfall was a one-off; watch UK monthly revenue against budget.",
          "Track hardware run-off revenue to zero and confirm no further restructuring cost.",
          "Monitor S&M against budget monthly in H1 FY2026.",
          "Provide the facility terms so covenant headroom can be tested next cycle."]:
    bullet(" " + t)

# ------------------------------------------------------------------ appendix
doc.add_page_break()
doc.add_heading("Appendix A. All tripped thresholds", 1)
table(["Period", "Scope", "Metric", "Value", "Trigger", "Story"],
      [[f["period"], f["scope"], f["metric"], f["value"], f["trigger"], f["storyline"]]
       for f in sorted(m["flags"], key=lambda f: (f["storyline"], f["period"]))],
      widths=[1.8, 3.4, 5.2, 3.2, 2.6, 1.4])
doc.add_heading("Appendix B. Source workbook", 1)
para(f"All figures are taken from {WORKBOOK} (same folder), which recalculates from the ledger with live FX rates. "
     "Tab names referenced in this memo are the workbook's tab names.")

M.footer([f"{META['company']} | {FYL} Business Review | {CUR} | US GAAP / IFRS / Ind AS, translated | "
          "Draft - confidential", REPORT_STAMP])

out = os.path.join(REVIEW_DIR, f"{META['period_label']}_Review_Memo_{CUR}.docx")
written = M.save(out)
brlib.append_manifest(ENG_ROOT, {"module": "Reporting", "version": "1.0", "step": "build_memo (Review)",
                                 "inputs": [WORKBOOK, "_work/model.json"], "outputs": [os.path.relpath(written, ENG_ROOT)],
                                 "result": "BUILT", "type": "⚙ Script"})
print("Memo:", written)
