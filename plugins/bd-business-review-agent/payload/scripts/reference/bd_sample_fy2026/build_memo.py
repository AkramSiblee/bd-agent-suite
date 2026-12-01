"""Phase 6b: board / CFO executive memo (.docx), annual cadence. Every figure comes from model.json via common.py
(the workbook computed the same figures from the same records; final_qa.py checks the headline strings match).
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

from docx.shared import Pt

from common import (BS, CF, CUR, END_TEXT, ENG_ROOT, FIRST, FYL, FYN, HEADLINES, IY, KPI, LAST, META, MON, ORDER, P,
                    PL, PROFILE, Q, REPORT_STAMP, REVIEW_DIR, START_TEXT, WORKBOOK, brlib, cr, lfl, m, mon_year, n,
                    pct, qsum, result_phrase, tk)
from docx_kit import MemoDoc  # noqa: E402  (path set by common)

M = MemoDoc(PROFILE)
doc, para, bullet, table, NAVY = M.doc, M.para, M.bullet, M.table, M.NAVY

S = m["storylines"]
last_bs = BS[LAST]
st = m["statutory"]
s01, s02 = st["BD01"], st["BD02"]
wd = next(i for i in m["one_time_items"] if "write-down" in i["name"].lower())
vp = next(i for i in m["one_time_items"] if "vat" in i["name"].lower())
draw_p = m["debt_draws"][0][0]
churn = m["churn_rows"][0]
H1, H2 = m["h1"], m["h2"]
hc_e = {e: (sum(v["heads"] for v in m["hc"][e][FIRST].values()), sum(v["heads"] for v in m["hc"][e][LAST].values()))
        for e in m["entities"]}
gc_present = [g for g in m["gc_indicators"] if g[1] is True]
gc_untestable = [g for g in m["gc_indicators"] if g[1] is None]
gc_absent = [g for g in m["gc_indicators"] if g[1] is False]
vat, ait, lc = m["vat"], m["ait"], m["lc"]
spot0, spot1 = m["fx"][f"{FIRST}|USD|spot"], m["fx"][f"{LAST}|USD|spot"]
pro_forma_adj = -(s01["wppf_shortfall"] + s01["tax_shortfall"]) - (s02["wppf_shortfall"] + s02["tax_shortfall"])
_y, _mo, _d = META["generated"].split("-")
PREPARED = f"{int(_d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(_mo) - 1]} {_y}"
eid = m["eid_months"]
QN = {"Q1": "Q1 Jul-Sep", "Q2": "Q2 Oct-Dec", "Q3": "Q3 Jan-Mar", "Q4": "Q4 Apr-Jun"}

# ------------------------------------------------------------------ cover
para(META["company"], bold=True, size=18, after=0).runs[0].font.color.rgb = NAVY
para(f"Annual Business Review - Executive Memo, {FYL} (income year {IY})", bold=True, size=13, after=8)
for k, v in [("Fiscal period", f"{FYL}: {START_TEXT} - {END_TEXT} (Bangladesh income year {IY}; assessment year "
                                f"{META['assessment_year']})"),
             ("Reporting currency", f"{CUR} (Bangladeshi taka; all figures in {CUR} unless stated; 1 crore = 10,000,000)"),
             ("Accounting basis", META["basis"]), ("Cadence", META["cadence"]),
             ("Prepared", PREPARED + ", from the consolidated workbook " + WORKBOOK),
             ("Status", "Draft for the Managing Director and the board. Data validated at the Phase 2.5 checkpoint; items "
                        "awaiting management confirmation run on documented defaults (section 12)."),
             ("Basis of preparation", PROFILE["disclaimers"][PROFILE["engagement_types"]["review"]]),
             ("Tax figures", PROFILE["disclaimers"]["tax_estimates"])]:
    p = para(after=1)
    p.add_run(f"{k}: ").bold = True
    p.add_run(v)

# ------------------------------------------------------------------ 1 executive summary
doc.add_heading("1. Executive summary", 1)
para(f"{FYL} revenue was {tk(FYN['revenue'])} ({cr(FYN['revenue'])}) with a gross margin of {pct(FYN['gm_pct'])} before "
     f"depreciation and Adjusted EBITDA of {tk(FYN['adj_ebitda'])}. The group made a {result_phrase(FYN['net_income'])} "
     f"after {tk(FYN['one_time'])} of one-time costs. Cash at {END_TEXT} was {tk(last_bs['cash'])}, but it rose only "
     f"because BD01 drew {tk(last_bs['debt_st'])} on its cash credit: operating cash flow from January to June was "
     f"{tk(FYN['op_cf_h2'])}. Three Bangladesh statutory items need action before the accounts are finalised: VAT "
     f"arrears, an unprovided WPPF and a minimum-tax shortfall. Booking them would reduce net profit by about "
     f"{tk(-pro_forma_adj)}.")
table([f"Headline ({CUR})", FYL],
      [["Revenue", HEADLINES["Revenue"]], ["Gross margin (before depreciation)", pct(FYN["gm_pct"])],
       ["Operating profit (reported)", n(FYN["ebit"])], ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]],
       ["Adjusted EBITDA margin", pct(FYN["adj_ebitda_pct"])], ["One-time items", n(FYN["one_time"])],
       ["Net profit", HEADLINES["Net profit"]], ["Operating cash flow, Jan-Jun 2026", n(FYN["op_cf_h2"])],
       [f"Cash, {END_TEXT}", HEADLINES["Closing cash"]], [f"Unrestricted cash, {END_TEXT}", HEADLINES["Unrestricted cash"]],
       [f"Cash credit drawn, {END_TEXT}", n(last_bs["debt_st"])], [f"Headcount, {END_TEXT}", n(KPI[LAST]["headcount"])]],
      widths=[9, 5])
para("What the board should focus on, in priority order (liquidity, statutory and data-integrity items ahead of "
     "performance):", bold=True)
for s in ORDER:
    p = doc.add_paragraph(style="List Number")
    p.add_run(S[s]["title"] + ". ").bold = True
    p.add_run(S[s]["headline"])
    p.paragraph_format.space_after = Pt(3)

# ------------------------------------------------------------------ 2 liquidity & going concern (conditional)
doc.add_heading("2. Liquidity and going-concern indicators", 1)
para("A factual list, not a going-concern conclusion (that is management's and the auditor's call).", italic=True)
for g in gc_present:
    bullet(f" {g[2]}.", f"Present - {g[0]}:")
for g in gc_untestable:
    bullet(f" {g[2]}.", f"Not testable - {g[0]}:")
bullet(" " + "; ".join(f"{g[0].lower()} ({g[2]})" for g in gc_absent) + ".", "Not present:")
for pt in [S["S1"]["headline"]] + S["S1"]["points"]:
    bullet(" " + pt)

# ------------------------------------------------------------------ 3 financial performance
doc.add_heading("3. Financial performance", 1)
rows = []
for lbl, k in (("Revenue", "revenue"), ("Gross profit", "gross_profit"), ("Operating expenses", "opex"),
               ("Operating profit before one-time items", "ebit_pre"), ("One-time items", "one_time"),
               ("Operating profit (reported)", "ebit"), ("Adjusted EBITDA", "adj_ebitda"), ("Net profit", "net_income")):
    sign = -1 if k == "one_time" else 1
    rows.append([lbl] + [n(sign * qsum(k, qn)) for qn in Q] + [n(sign * FYN[k])])
rows.insert(2, ["Gross margin %"] + [pct(qsum("gross_profit", qn) / qsum("revenue", qn)) for qn in Q] + [pct(FYN["gm_pct"])])
table([CUR] + [QN[qn] for qn in Q] + [FYL], rows, widths=[5, 2.4, 2.4, 2.4, 2.4, 2.6], bold_rows=(0, 6, 7, 8))
best = max(Q, key=lambda qn: qsum("revenue", qn))
para(f"Revenue peaked in {QN[best]} ({n(qsum('revenue', best))} {CUR}), the quarter with Eid-ul-Fitr: FMCG demand "
     f"rises before each Eid, and salaries carry the festival bonus in {', '.join(mon_year(p) for p in sorted(eid))}. "
     f"Those monthly spikes are seasonal and are listed as explained items, not red flags. Export sales were "
     f"{pct(FYN['rev_exp'] / FYN['revenue'])} of revenue (BD01's Middle East sales and BD03's EPZ shipments).")
para(f"Presentation: the ledger codes the expired-stock write-down ({tk(wd['amount'])}) and the VAT late-payment "
     f"charge ({tk(vp['amount'])}) below operating profit. This review shows both inside reported operating profit as "
     f"separate one-time captions, so operating profit reads {tk(FYN['ebit'])} ({tk(FYN['ebit_pre'])} before them). "
     "Gross profit is before plant depreciation, which is shown with depreciation.", italic=True)

# ------------------------------------------------------------------ 4 earnings quality
doc.add_heading("4. Earnings quality: reported to Adjusted EBITDA", 1)
table([f"{FYL} ({CUR})", "Amount"],
      [["Net profit (reported)", HEADLINES["Net profit"]], ["+ Income tax", n(FYN["tax"])], ["+ WPPF", n(FYN["wppf"])],
       ["+ Finance cost, net", n(FYN["int_exp"] - FYN["int_inc"])], ["+ FX loss (LC payables)", n(-FYN["fx"])],
       ["- Other items and intercompany residual", n(FYN["other_exp"] - FYN["other_inc"] - FYN["ic"])],
       ["Operating profit (reported)", n(FYN["ebit"])], ["+ Depreciation", n(FYN["da"])],
       ["EBITDA (reported)", n(FYN["ebitda"])], [f"+ {wd['name']} ({mon_year(wd['period'])})", n(wd["amount"])],
       [f"+ {vp['name']} ({mon_year(vp['period'])})", n(vp["amount"])], ["Adjusted EBITDA", HEADLINES["Adjusted EBITDA"]]],
      widths=[9, 5], bold_rows=(0, 6, 8, 11))
bullet(f" both items are tagged one-time in the ledger and appear once this year. The write-down is expired juices "
       f"and snacks destroyed in {mon_year(wd['period'])}; the VAT charge follows the unpaid returns (section 6).",
       "One-time items:")
bullet(f" the FX loss on USD LC payables ({tk(lc['fx_loss_fy'])}) is a recurring cost of importing raw materials on "
       f"usance terms while the taka weakens (USD {spot0:.2f} to {spot1:.2f} BDT), so it is not added back.",
       "Not added back:")

# ------------------------------------------------------------------ 5 balance sheet & cash
doc.add_heading("5. Balance sheet and cash position", 1)
table([f"{END_TEXT} ({CUR})", "Amount"],
      [["Cash & bank", HEADLINES["Closing cash"]], ["  of which LC margin (restricted)", n(last_bs["restricted_cash"])],
       ["  Unrestricted cash (incl. the USD ERQ account at spot)", HEADLINES["Unrestricted cash"]],
       ["Trade receivables", n(last_bs["ar"])], ["Inventories (incl. goods in transit)", n(last_bs["inventory"] + m["git"][LAST])],
       ["Advance income tax", n(last_bs["ait"])], ["LC payables (USD usance, at spot)", n(last_bs["lc"])],
       ["VAT payable", n(last_bs["vat"])], ["Cash credit", n(last_bs["debt_st"])], ["Term loan", n(last_bs["debt_lt"])],
       ["Total assets", n(last_bs["total_assets"])], ["Total equity", n(last_bs["total_equity"])],
       ["  of which cumulative translation adjustment (BD03)", n(last_bs["cta"])]],
      widths=[9, 5], bold_rows=(0, 10, 11))
h2_cf = {k: sum(CF[p][k] for p in H2) for k in ("operating", "investing", "financing", "fx_effect")}
table([f"Cash flow ({CUR})", "Aug-Dec 2025", "Jan-Jun 2026"],
      [["Operating cash flow", n(FYN["op_cf_aug_jun"] - FYN["op_cf_h2"]), n(h2_cf["operating"])],
       ["Investing cash flow", n(sum(CF[p]["investing"] for p in H1[1:])), n(h2_cf["investing"])],
       ["Financing (cash credit drawn, term loan repaid)", n(sum(CF[p]["financing"] for p in H1[1:])), n(h2_cf["financing"])],
       ["FX effect on cash (BD03)", n(sum(CF[p]["fx_effect"] for p in H1[1:])), n(h2_cf["fx_effect"])]],
      widths=[7, 3.5, 3.5])
para(f"July is shown as one movement ({tk(CF[FIRST]['unanalysed_first'])}): no opening balance sheet at 30 Jun 2025 was "
     "supplied.", italic=True)
bullet(f" BD01's receivable days rose from {KPI[H1[-1]]['dso']:.0f} at December to {KPI[LAST]['dso']:.0f} at June and "
       f"inventory days from {KPI[H1[-1]]['dio']:.0f} to {KPI[LAST]['dio']:.0f} (group figures), as key accounts paid "
       "more slowly and raw materials were stock-piled.", "Working capital:")

# ------------------------------------------------------------------ 6 Bangladesh statutory and tax position
doc.add_heading("6. Bangladesh statutory and tax position", 1)
para(f"Rates come from the firm's tax table (verified {META['tax_table_verified']}): WPPF {pct(m['tax_rates']['wppf'], 0)} "
     f"of profit, corporate tax {pct(m['tax_rates']['corp'])} for a non-listed company that is not cashless, minimum "
     f"(turnover) tax {pct(m['tax_rates']['turnover'], 0)} of gross receipts. The figures are review estimates for "
     "management, not a tax provision or filing position.", italic=True)
table([f"{FYL} ({CUR})", "BD01 Kashful Foods", "BD02 Distribution"],
      [["Profit before WPPF and tax", n(s01["pbt_pre_wppf"]), n(s02["pbt_pre_wppf"])],
       ["WPPF at 5% (thresholds met)", n(s01["wppf_expected"]), n(s02["wppf_expected"])],
       ["WPPF booked", n(s01["wppf_booked"]), n(s02["wppf_booked"])],
       ["WPPF not provided", n(s01["wppf_shortfall"]), n(s02["wppf_shortfall"])],
       ["Regular tax (after WPPF)", n(s01["regular_tax"]), n(s02["regular_tax"])],
       ["Minimum tax (1% of gross receipts)", n(s01["minimum_tax"]), n(s02["minimum_tax"])],
       ["Income tax booked", n(s01["tax_booked"]), n(s02["tax_booked"])],
       ["Tax shortfall / (over-provision)", n(s01["tax_shortfall"]), n(s02["tax_shortfall"])]],
      widths=[7, 3.5, 3.5], bold_rows=(3, 7))
bullet(f" BD01 has no WPPF charge although its paid-up capital ({tk(s01['paid_up_capital'])}) and fixed assets exceed "
       f"the Labour Act thresholds. 5% of profit is {tk(s01['wppf_expected'])}, payable to the funds within nine months "
       "of the year-end. BD02 provides it correctly.", "WPPF:")
bullet(f" BD02's regular tax ({tk(s02['regular_tax'])}) is below the minimum tax on its gross receipts "
       f"({tk(s02['minimum_tax'])}), so tax is under-provided by {tk(s02['tax_shortfall'])}. A thin-margin "
       "distributor will usually pay the minimum tax.", "Minimum tax:")
bullet(f" BD01's VAT payable rose from {tk(vat['series'][H1[-1]])} at December to {tk(vat['series'][LAST])} at June "
       f"({vat['months']:.1f} times its July-December average): the Mushak 9.1 returns from January were filed without "
       f"paying the net VAT, and a {tk(vp['amount'])} late-payment charge was booked in {mon_year(vp['period'])}. "
       "Interest keeps running at 1% a month (VAT Act s.127) until it is paid.", "VAT arrears:")
bullet(f" BD01's advance income tax (deducted at the import stage and at source) is {tk(ait['balance'])}, "
       f"{tk(ait['excess_over_fy_tax'])} more than its {FYL} tax charge: cash tied up until assessment or refund.",
       "Advance income tax:")
bullet(f" LC payables were USD {lc['usd']:,.0f} ({tk(lc['bdt'])}) at {END_TEXT}. The FX loss for the year was "
       f"{tk(lc['fx_loss_fy'])}; a further 5% rise in the dollar would cost about {tk(0.05 * lc['bdt'])} more.",
       "USD exposure:")
bullet(f" {st['BD03']['why']}.", "BD03 (EPZ):")
para(f"Booking the WPPF and the minimum tax would move group net profit from {tk(FYN['net_income'])} to "
     f"{tk(FYN['net_income'] + pro_forma_adj)} (the BD01 tax figure falls slightly because WPPF is deductible).")

# ------------------------------------------------------------------ 7 revenue drivers
doc.add_heading("7. Revenue and growth drivers", 1)
table([f"{FYL} revenue ({CUR})", "Amount", "Share"],
      [["Domestic sales", n(FYN["rev_dom"]), pct(FYN["rev_dom"] / FYN["revenue"])],
       ["Export sales", n(FYN["rev_exp"]), pct(FYN["rev_exp"] / FYN["revenue"])],
       ["Total", HEADLINES["Revenue"], "100.0%"]], widths=[8, 4, 3], bold_rows=(2,))
bk = {t: sum(m["bookings"][p][t] for p in P) for t in ("New Business", "Expansion", "Renewal", "Contraction", "Churn")}
table([f"Bookings, contract value ({CUR})", FYL], [[t, n(v)] for t, v in bk.items()], widths=[9, 5])
para(f"Bookings are contract value and explain movements; they do not tie to recognised revenue. "
     f"{len(m['excluded_bookings'])} bookings dated July-August 2026 (next year's orders) were excluded.", italic=True)
for pt in [S["S4"]["headline"]] + S["S4"]["points"]:
    bullet(" " + pt)

# ------------------------------------------------------------------ 8 headcount
doc.add_heading("8. Headcount and organisation", 1)
table(["Month-end headcount", mon_year(FIRST), mon_year(LAST), "Change"],
      [[e, hc_e[e][0], hc_e[e][1], f"{hc_e[e][1] - hc_e[e][0]:+d}"] for e in hc_e] +
      [["Group", KPI[FIRST]["headcount"], KPI[LAST]["headcount"], f"{KPI[LAST]['headcount'] - KPI[FIRST]['headcount']:+d}"]],
      widths=[6, 3, 3, 3], bold_rows=(3,))
bullet(f" ledger people cost per FTE was {tk(KPI[FIRST]['cost_per_head'])} a month in {mon_year(FIRST)} and "
       f"{tk(KPI[LAST]['cost_per_head'])} in {mon_year(LAST)}. The HR roster agrees with the ledger in every normal month; "
       "in the two Eid months the ledger is higher by the festival bonus (one month's basic pay).", "Cost per head:")
bullet(" BD03's roster dates have no day above 12, so the day/month order could not be proven; they were read as "
       "DD/MM (the Bangladesh convention, which BD02's file proves). Please confirm.", "Data note:")

# ------------------------------------------------------------------ 9 budget
doc.add_heading("9. Budget vs actual (like-for-like)", 1)
names = {"revenue": "Revenue", "cogs": "Cost of sales", "sm": "Selling & distribution", "ga": "General & administrative"}
table([f"BD01 + BD02 budgeted accounts ({CUR})", "Actual", "Budget", "Variance"],
      [[names[c], n(lfl(c)[0]), n(lfl(c)[1]), pct(lfl(c)[2])] for c in names], widths=[7, 3, 3, 2.5])
para("Entity-level budgets (before eliminations). BD03 has no budget and is outside the comparison; intercompany "
     "sales, finance cost, tax and one-time items are unbudgeted.", italic=True)
a_, b_ = m["bud02_feb_jun"]
bullet(f" BD02 revenue February-June was {tk(a_)} against a budget of {tk(b_)} ({pct(a_ / b_ - 1)}): the budget "
       f"assumed {churn['customer']} would stay all year.", "BD02:")

# ------------------------------------------------------------------ 10 risks
doc.add_heading("10. Risks and watch items", 1)
para(f"{len(m['flags'])} thresholds were tripped this cycle. They are grouped into the storylines above; the full list "
     "is in Appendix A and the workbook's Red Flags & Variance Log tab.")
for s in ORDER + ["S6"]:
    fl = [f for f in m["flags"] if f["storyline"] == s]
    bullet(f" {len(fl)} flag(s): " + "; ".join(sorted({f['metric'] for f in fl})), S[s]["title"] + ".")
bullet(f" {len(m['explained'])} Eid-month spikes (festival bonus and pre-Eid demand) and BD01's USD Export Retention "
       "Quota account were reviewed and are explained, not red flags (listed on the Red Flags tab).", "Explained, not flagged:")
fx_rev = FYN["fx_impact_revenue"]
bullet(f" at {mon_year(FIRST)} rates, translating BD03 added {tk(fx_rev)} to revenue "
       f"({pct(fx_rev / FYN['revenue'])}), below the 2% trigger for a separate FX section.", "FX translation:")

# ------------------------------------------------------------------ 11 scope & judgment calls
doc.add_heading("11. Scope, comparability and judgment calls", 1)
for lead, text in [
    ("Framework.", " All three entities report under IFRS as adopted in Bangladesh; no restatement between "
                   "frameworks was needed."),
    ("Translation.", f" BD03 keeps USD books as an EPZ unit; it is translated at month-end spot (balance sheet) and "
                     f"monthly average (P&L). No 30 Jun 2025 rate or opening balance sheet was supplied, so "
                     f"{mon_year(FIRST)} spot is the historical rate for equity."),
    ("Intercompany.", f" {tk(FYN['ic_eliminated'])} of intercompany income (BD01 sales to BD02; BD03's shared-services "
                      f"fee) was eliminated. In {mon_year(LAST)} BD01 invoiced {tk(m['ic_residual'][LAST])} of goods "
                      "BD02 had not booked (goods in transit). It shows as an intercompany residual, offset by BD02's "
                      "higher cost of sales (its stock count excludes the same goods), so group profit is unaffected."),
    ("USD bank account.", " BD01's Export Retention Quota account is held in USD, as Bangladesh Bank rules allow "
                          "exporters; it is translated at month-end spot and ties to the ledger."),
    ("Run on defaults, awaiting confirmation.", " BD03 dates read DD/MM; cash credit treated as repayable within 12 "
                                                "months (terms not supplied); goods-in-transit treatment; the WPPF and "
                                                "minimum-tax amounts shown but not booked; BD03's EPZ tax position "
                                                "untested. Each is an open item on the sign-off file."),
    ("History.", f" First cycle: all twelve months of {FYL} were loaded in one batch, so trends are a backfilled "
                 "history, not months reviewed as they occurred."),
]:
    bullet(text, lead)
para(f"Every judgment call is listed with its confidence tier in the workbook's Assumptions & Judgment Log "
     f"({len(m['jlog'])} entries).")

# ------------------------------------------------------------------ 12-13 annual sections
doc.add_heading("12. Multi-year trend", 1)
para(f"Not available this cycle: {FYL} is the first year in the history workbook and no FY2025 figures were supplied. "
     "Year-on-year comparisons begin with FY2027.")
doc.add_heading("13. Strategic narrative and FY2027 budget inputs", 1)
for lead, text in [
    ("Fund working capital deliberately.", f" Agree a cash credit limit and covenants with the bank and set targets for "
                                           f"receivable days (now {KPI[LAST]['dso']:.0f}) and raw-material cover, "
                                           "instead of drawing to fill the gap."),
    ("Clear the statutory items first.", f" Pay the VAT arrears ({tk(vat['series'][LAST])}), provide BD01's WPPF "
                                         f"({tk(s01['wppf_expected'])}) and BD02's minimum tax; budget minimum tax for BD02."),
    ("Re-base BD02.", f" Budget BD02 without {churn['customer']}; the replacement distributor covers part of the gap."),
    ("Budget BD03.", " Bring the EPZ unit into the FY2027 budget so the comparison covers the whole group."),
    ("Manage the dollar.", " Plan LC payments with the taka at a weaker rate; consider shorter usance or forward cover "
                           "through the AD bank."),
    ("Close the data gaps.", " Supply the facility sanction letters (tab 08_Debt_Covenants), BD03's EPZ tax status and "
                             "an opening balance sheet at 30 Jun 2026 for next year."),
]:
    bullet(text, lead)

# ------------------------------------------------------------------ 14 outlook
doc.add_heading("14. Outlook and next-period focus", 1)
for t in ["Pay or schedule the VAT arrears and stop further late-payment interest.",
          "Report receivable days and raw-material cover monthly against targets.",
          "Confirm the June goods in transit with BD02 and book it.",
          "Provide the cash credit terms so covenant headroom can be tested next cycle."]:
    bullet(" " + t)

# ------------------------------------------------------------------ appendix
doc.add_page_break()
doc.add_heading("Appendix A. All tripped thresholds", 1)
table(["Period", "Scope", "Metric", "Value", "Trigger", "Story"],
      [[f["period"], f["scope"], f["metric"], f["value"], f["trigger"], f["storyline"]]
       for f in sorted(m["flags"], key=lambda f: (f["storyline"], f["period"]))],
      widths=[1.8, 2.6, 5.6, 3.6, 2.6, 1.2])
doc.add_heading("Appendix B. Source workbook", 1)
para(f"All figures are taken from {WORKBOOK} (same folder), which recalculates from the ledgers with live USD/BDT "
     "rates. Tab names referenced in this memo are the workbook's tab names.")

M.footer([f"{META['company']} | {FYL} Business Review | {CUR} | IFRS as adopted in Bangladesh | Draft - confidential",
          REPORT_STAMP])
out = os.path.join(REVIEW_DIR, f"{META['period_label']}_Review_Memo_{CUR}.docx")
written = M.save(out)
brlib.append_manifest(ENG_ROOT, {"module": "Reporting", "version": "1.0", "step": "build_memo (Review)",
                                 "inputs": [WORKBOOK, "_work/model.json"], "outputs": [os.path.relpath(written, ENG_ROOT)],
                                 "result": "BUILT", "type": "⚙ Script"})
print("Memo:", written)
