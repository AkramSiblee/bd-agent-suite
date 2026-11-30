"""Capital-raising suite, family 2: private equity / strategic investment.

From the verified 5-year model (scripts/model5y), the equity story (_work/capital_equity_narrative.json, drafted by the
agent: every figure a model token or cited) and the deal facts:
  * Investment Teaser (Word + PDF): 2 pages, anonymous (project codename; QA fails it if the company is named);
  * Confidential Information Memorandum (Word + PDF): 16 checklist sections incl. the assumption register, the
    valuation perspective (Value-module figures framed as supporting analysis) and the regulatory screen for
    investors (route screen: private offer, preference shares, foreign direct investment);
  * Indicative Term Sheet (Word + PDF) and the Management Presentation (PowerPoint + PDF).
Output: <engagement>/7_Capital/. English only.

    python scripts/capital/private_equity.py <engagement root> --facts <Deal_Facts.xlsx> [--as-of YYYY-MM-DD] [--no-pdf]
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
import os
import sys

from pptx.util import Inches

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import Context, clean_rule, company_charts, kicker, money, num, pctv, report, split_lead  # noqa: E402
from design import CapitalDoc  # noqa: E402
from pptx_kit import Deck  # noqa: E402

FAMILY = "private_equity"
STD_RIGHTS = [
    ("Board", "One investor director; the investor's consent needed to change the board size"),
    ("Reserved matters", "Annual budget and business plan; new share issues; borrowing above an agreed limit; related-party "
                         "transactions; acquisitions and disposals; dividends; change of auditor or business"),
    ("Information", "Monthly management accounts within 20 days; audited statements within 120 days of year-end"),
    ("Anti-dilution", "Broad-based weighted average on a down-round issue (proposed)"),
    ("Pre-emption and transfer", "Pre-emption on new shares; right of first refusal; tag-along; drag-along above an agreed "
                                 "price after the exit window"),
    ("Exit", "Best efforts to list on the main board within the agreed period; otherwise a sale process"),
]


class PE(Context):
    def __init__(self, root, facts_path, as_of):
        super().__init__(root, facts_path, as_of, FAMILY, "Plan", need="model5y")
        fb, F = self.fb, self.F
        self.nar = fb.equity_nar or {}
        self.codename = F.get("Offer_PE", "codename", "Project Alpha")
        self.hist = F.table("Historical_Financials")
        self.charts = company_charts(fb, self.hist, self.chart_dir)
        self.period = f"{fb.co_years[0]}-{fb.co_years[-1]}"
        self.amount = num((F.raw("Offer_PE", "amount") or {}).get("value"))

    def sec(self, sid):
        return (self.nar.get("sections") or {}).get(sid) or {}

    def km(self, sid):
        return self.fb.nar_text(self.sec(sid).get("key_message", ""))

    def paras(self, D, sid):
        for p in self.sec(sid).get("paragraphs") or []:
            D.body(self.fb.nar_text(p))
        for b in self.sec(sid).get("bullets") or []:
            t = self.fb.nar_text(b)
            if ": " in t:
                lead, rest = split_lead(t)
                D.bullet(rest, lead + ":")
            else:
                D.bullet(t)

    def amount_txt(self, short=False):
        if not self.amount:
            return "to be confirmed"
        return self.fb.fig("offer.amount" + (".short" if short else ""), self.amount, "short" if short else "tkm",
                           "deal facts: Offer_PE.amount")

    def deal_terms(self):
        fb, F = self.fb, self.F
        pre = num((F.raw("Offer_PE", "pre_money") or {}).get("value"))
        stake = num((F.raw("Offer_PE", "stake") or {}).get("value"))
        rows = [("Issuer", self.company), ("Amount sought", self.amount_txt()),
                ("Instrument", F.get("Offer_PE", "instrument")),
                ("Primary / secondary", F.get("Offer_PE", "primary_secondary")),
                ("Stake offered", pctv(fb, stake) if stake is not None else "to be confirmed")]
        if pre and self.amount:
            post = pre + self.amount
            rows += [("Indicative pre-money valuation", fb.fig("offer.pre_money", pre, "tkm", "deal facts: Offer_PE.pre_money")),
                     ("Implied post-money valuation", fb.fig("offer.post_money", post, "tkm", "pre-money + amount (deal facts)")),
                     ("Implied stake at that price", fb.fig("offer.implied_stake", self.amount / post, "pct1",
                                                            "amount / post-money (deal facts)"))]
            sh = num((F.raw("Company", "shares_outstanding") or {}).get("value"))
            if sh:
                rows.append(("Implied price per share", fb.fig("offer.price_share", pre / sh, "tk",
                                                               "pre-money / shares outstanding (deal facts)")))
        rows += [("Use of funds", "; ".join(f"{r.get('Item')}: {money(fb, r.get('Amount (Tk)'))}" for r in
                                            F.table("Use_of_Proceeds")) or "to be confirmed"),
                 ("Investor rights offered", F.get("Offer_PE", "governance_rights")),
                 ("Exit", F.get("Offer_PE", "exit"))]
        for _, v in rows:
            fb.allow_text(v)
        return rows

    def snapshot_rows(self):
        fb = self.fb
        rev, eb, ni = fb.line("is_revenue"), fb.line("ebitda"), fb.line("net_income")
        return [["Revenue"] + fb.line_row("is_revenue", label="revenue"),
                ["EBITDA"] + fb.line_row("ebitda", label="EBITDA"),
                ["EBITDA margin"] + [fb.fig(f"Base.ebitda_m[{i}]", eb[i] / rev[i], "pct1", f"verified 5-year model: EBITDA / "
                                            f"revenue, {fb.co_years[i - 1]}") for i in range(1, 6)],
                ["Profit after tax"] + fb.line_row("net_income", label="net income")]


# ====================================================================== teaser
def teaser(C):
    fb, F = C.fb, C.F
    D = CapitalDoc(C.prof, FAMILY, "teaser", fb)
    D.cover_page(C.codename, "Investment Teaser", "Growth equity opportunity",
                 tiles=[(fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]} (plan)"),
                        (fb.tok("rev_cagr"), "revenue growth a year (plan)"),
                        (fb.tok("ebitda_m_fy5"), f"EBITDA margin {fb.tv['last_year'][1]}"),
                        (C.amount_txt(short=True), "equity sought")],
                 fields=[("Sector", F.get("Company", "sector")), ("Location", "Bangladesh"),
                         ("Contact", C.prof.get("firm_name", "") + " (financial adviser)")],
                 status=f"{D.cfg['confidentiality']}  |  No-names teaser", prepared_by=C.st)
    D.confidential_header(C.codename, "Investment Teaser")
    D.section("t_opportunity")
    D.callout(fb.nar_text(C.sec("teaser").get("key_message", "")), "The opportunity")
    for p in C.sec("teaser").get("paragraphs") or []:
        D.body(fb.nar_text(p))
    D.section("t_highlights")
    items = []
    for b in C.sec("thesis").get("bullets") or []:
        t = fb.nar_text(b)
        items.append(split_lead(t))
    D.highlights(items[:4])
    D.section("t_financials")
    D.grid(["Tk million"] + fb.co_years, C.snapshot_rows(), left=(0,), size=8.5,
           caption="Plan figures, Base case (verified 5-year model)")
    D.section("t_transaction")
    D.term_sheet([("Amount", C.amount_txt()), ("Instrument", F.get("Offer_PE", "instrument")),
                  ("Use of funds", "; ".join(r.get("Item") for r in F.table("Use_of_Proceeds")) or "to be confirmed"),
                  ("Target investors", F.get("Offer_PE", "investor_type"))], caption=None)
    D.section("t_next")
    D.body(fb.allow_text("Interested investors are invited to sign a non-disclosure agreement to receive the confidential "
                         f"information memorandum. Timetable: {F.get('Offer_PE', 'timetable')}"))
    D.disclaimers(["capital_general", "pe_cim", "fofi_projection"])
    D.signoff(("Prepared by (firm)", "Approved by the Company (director)"))
    return C.path("PE_Teaser"), D


# ====================================================================== CIM
def cim(C):
    fb, F, co = C.fb, C.F, C.fb.co
    D = CapitalDoc(C.prof, FAMILY, "cim", fb)
    title = D.spec["title"]
    D.cover_page(C.company, title, C.nar.get("title") or "Growth equity",
                 tiles=[(C.amount_txt(short=True), "equity sought"),
                        (fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]}"),
                        (fb.tok("ebitda_m_fy5"), "EBITDA margin (plan end)"), (fb.tok("roe_fy5"), "return on equity (plan end)")],
                 fields=[("Plan", f"{C.period}, fiscal years ending {co['company'].get('fy_end', '30 June')}; {C.ccy}; "
                                  f"{co['company'].get('fofi_type', 'projection').lower()}"),
                         ("Model", "5-year integrated model, verified (Excel recalculation)"),
                         ("Adviser", C.prof.get("firm_name", "")), ("Date", f"{C.as_of:%d %B %Y}")],
                 status=f"{D.cfg['confidentiality']}  |  Under NDA only", prepared_by=C.st)
    D.toc()
    D.disclaimers(C.fam["disclaimers"])
    D.confidential_header(C.short, title)

    D.section("exec_summary", new_page=True)
    D.callout(fb.nar_text(C.nar.get("headline")), "In one sentence")
    D.kpi_tiles([(fb.tok("rev_cagr"), "revenue growth a year"), (fb.tok("ebitda_m_fy5"), "EBITDA margin, plan end"),
                 (fb.tok("dscr_min"), "minimum DSCR (Base)"), (C.amount_txt(short=True), "equity sought")])
    C.paras(D, "exec_summary")
    D.term_sheet(C.deal_terms()[:6], caption="The transaction at a glance")

    D.section("thesis")
    items = []
    for b in C.sec("thesis").get("bullets") or []:
        t = fb.nar_text(b)
        items.append(split_lead(t))
    D.callout(C.km("thesis"), "Why invest")
    D.highlights(items)

    D.section("business")
    D.callout(C.km("business"), "The company")
    C.paras(D, "business")
    D.term_sheet([(lab, F.get("Company", k)) for k, lab in (
        ("legal_form", "Legal form"), ("incorporation", "Incorporation"), ("commencement", "Commercial operation"),
        ("registered_office", "Registered office"), ("factory", "Plant"), ("employees", "Employees"),
        ("paid_up_capital", "Paid-up capital (Tk)"), ("credit_rating", "Credit rating"), ("auditor", "Auditor"),
        ("certifications", "Certifications"), ("history", "Milestones"))], caption="Company profile (deal facts)")
    sh = F.table("Shareholders")
    if sh:
        D.grid(["Shareholder", "Type", "Shares", "Holding"],
               [[r.get("Name"), r.get("Type"), money(fb, r.get("Shares")), pctv(fb, r.get("Holding %"), 1)] for r in sh],
               widths=[6.5, 4, 3.3, 3.2], left=(0, 1), caption="Shareholding before the transaction")

    D.section("operations")
    D.callout(C.km("operations"), "Operations")
    C.paras(D, "operations")
    D.term_sheet([("Products", F.get("Company", "products")), ("Capacity", F.get("Company", "capacity"))], caption=None)
    cs = F.table("Customers_Suppliers")
    if cs:
        D.grid(["Name", "Type", "Share", "Years", "Notes"],
               [[r.get("Name"), r.get("Type"), pctv(fb, r.get("Share %")), r.get("Years of relationship"), r.get("Notes")]
                for r in cs], widths=[5, 2.4, 1.8, 1.6, 6.2], left=(0, 1, 4), caption="Main customers and suppliers")
    pr = F.table("Property")
    if pr:
        D.grid(["Asset", "Location", "Size", "Ownership", "Encumbrance"],
               [[r.get("Asset"), r.get("Location"), r.get("Area / size"), r.get("Ownership"), r.get("Encumbrance")] for r in pr],
               widths=[3.6, 3.6, 3.2, 3, 3.6], left=(0, 1, 2, 3, 4), caption="Property")

    D.section("market")
    D.callout(C.km("market"), "Market")
    C.paras(D, "market")

    D.section("strategy")
    D.callout(C.km("strategy"), "Strategy")
    C.paras(D, "strategy")

    D.section("management")
    D.callout(C.km("management"), "Leadership")
    C.paras(D, "management")
    for sheet, cols, keys, w in (("Directors", ["Director", "Position", "Experience"], ["Name", "Position", "Experience"],
                                  [5, 4.5, 7.5]),
                                 ("Management", ["Name", "Role", "Years", "Background"],
                                  ["Name", "Role", "Years of experience", "Background"], [4, 3.8, 1.6, 7.6])):
        rows = F.table(sheet)
        if rows:
            D.grid(cols, [[r.get(k) for k in keys] for r in rows], widths=w, left=tuple(range(len(cols))),
                   caption="Board of directors" if sheet == "Directors" else "Management team")

    D.section("esg")
    D.callout(C.km("esg"), "ESG")
    C.paras(D, "esg")
    D.body(fb.allow_text(f"Environment and compliance (deal facts): {F.get('Company', 'esg')}."))

    D.section("historicals")
    if C.hist:
        cols = ["Revenue (Tk)", "Gross profit (Tk)", "EBITDA (Tk)", "Profit after tax (Tk)", "Total assets (Tk)",
                "Total equity (Tk)", "Total debt (Tk)", "Operating cash flow (Tk)"]
        D.grid(["Tk million"] + [str(r.get("Year")) for r in C.hist],
               [[c.replace(" (Tk)", "")] + [fb.allow_text(f"{(num(r.get(c)) or 0) / 1e6:,.1f}") for r in C.hist] for c in cols],
               left=(0,), size=8.5, caption="Audited results (deal facts: audited statements with ICAB DVC)")
        D.body(fb.allow_text(f"Auditor: {C.hist[-1].get('Audited by / DVC') or 'to be confirmed'}."), size=9)
    else:
        D.body("Audited history: to be confirmed (Historical_Financials sheet is empty).")
    D.figure(C.charts["growth"], "Revenue and EBITDA: audited history and plan", "audited statements; verified 5-year model")

    D.section("projections")
    D.callout(C.km("projections"), "The plan")
    C.paras(D, "projections")
    rows = C.snapshot_rows() + [["Operating cash flow"] + fb.line_row("cfo", label="operating cash flow"),
                                ["Capital expenditure"] + fb.line_row("capex_all", label="capital expenditure"),
                                ["Free cash flow"] + fb.line_row("fcf", label="free cash flow"),
                                ["Total debt (year-end)"] + fb.line_row("debt_total", label="total debt"),
                                ["Equity (year-end)"] + fb.line_row("bs_equity", label="equity"),
                                ["DSCR (x)"] + fb.line_row("rt_dscr", fmt="x", label="DSCR")]
    D.grid(["Tk million"] + fb.co_years, rows, left=(0,), size=8, caption="Projected results, Base case")
    D.figure(C.charts["margins"], "Margins", "verified 5-year model")
    D.figure(C.charts["balance"], "Equity and debt", "verified 5-year model")
    D.grid(["Scenario", f"Revenue {fb.tv['last_year'][1]}", f"Net profit {fb.tv['last_year'][1]}", "Minimum DSCR"],
           [[s, fb.fig(f"{s}.rev5", fb.line("is_revenue", s)[5], "m", f"verified 5-year model: {s} revenue"),
             fb.fig(f"{s}.ni5", fb.line("net_income", s)[5], "m", f"verified 5-year model: {s} net income"),
             fb.fig(f"{s}.dscrmin", min(x for x in fb.line("rt_dscr", s)[1:] if x is not None), "x",
                    f"verified 5-year model: {s} minimum DSCR")] for s in ("Base", "Downside", "Upside")],
           widths=[4.4, 4.2, 4.2, 4.2], caption="Scenarios (Tk million)")
    D.sub("Key assumptions")
    base = co["inputs"].get("base") or {}
    arows = []
    for k, e in list(base.items())[:14]:
        if not isinstance(e, dict) or not isinstance(e.get("y"), list):
            continue
        vals = e["y"]
        arows.append([k.replace("_", " "), fb.fig(f"drv.{k}.first", vals[0], "int" if abs(vals[0] or 0) >= 100 else "str",
                                                   f"model input {k}: {e.get('citation', '')}") if vals[0] is not None else "-",
                      fb.fig(f"drv.{k}.last", vals[-1], "int" if abs(vals[-1] or 0) >= 100 else "str",
                             f"model input {k}: {e.get('citation', '')}") if vals[-1] is not None else "-",
                      e.get("source", ""), fb.allow_text(e.get("citation", ""))])
    if arows:
        D.grid(["Driver", fb.co_years[0], fb.co_years[-1], "Source", "Evidence"], arows, widths=[3.4, 2.2, 2.2, 2.4, 6.8],
               left=(0, 3, 4), size=7.5, caption="Main plan drivers and their evidence (model input register)")

    D.section("valuation")
    D.callout(C.km("valuation"), "Supporting analysis")
    C.paras(D, "valuation")
    S = fb.co_scalar
    D.grid(["Method", "Equity value (Tk m)"],
           [["Discounted cash flow", fb.fig("val.dcf", S("eq_dcf"), "m")], ["Capitalised cash flow", fb.fig("val.ccf", S("eq_ccf"), "m")],
            ["Market multiples", fb.fig("val.mkt", S("eq_mkt"), "m")],
            ["Indicated range: low", fb.fig("val.low", S("eq_low"), "m")], ["Indicated range: mid", fb.fig("val.mid", S("eq_mid"), "m")],
            ["Indicated range: high", fb.fig("val.high", S("eq_high"), "m")]],
           widths=[10, 6], total_rows=(4,), caption="Equity value by method (Value-module supporting analysis)")
    D.figure(C.charts["valuation"], "Equity value by method", "verified 5-year model; Value module")
    D.body(C.prof["disclaimers"]["valuation_support"], italic=True, size=9)

    D.section("transaction")
    D.callout(C.km("transaction"), "The transaction")
    D.term_sheet(C.deal_terms(), caption="Proposed terms (indicative)")
    up = F.table("Use_of_Proceeds")
    if up:
        tot = sum(num(r.get("Amount (Tk)")) or 0 for r in up)
        D.grid(["Use", "Tk", "Timing"], [[r.get("Item"), money(fb, r.get("Amount (Tk)")), r.get("Timing")] for r in up] +
               [["Total", fb.fig("uop.total", tot, "int", "deal facts: Use_of_Proceeds total"), ""]],
               widths=[9.5, 3.5, 4], left=(0, 2), total_rows=(len(up),), caption="Use of funds")

    D.section("regulatory")
    D.body("The firm screened the investment routes open to this company against the primary legal texts (BSEC rules, "
           "Bangladesh Bank foreign-exchange rules, the Companies Act and the Invest Bangladesh Act). The result for each "
           "route, and the main conditions an investor should know:")
    label = {"ELIGIBLE": "Open", "ELIGIBLE, SUBJECT TO CONFIRMATIONS": "Open, subject to confirmations",
             "CHECK DATA": "More information needed", "NOT ELIGIBLE": "Not open"}
    rr = []
    for rid in C.fam["route_ids"]:
        r = C.routes.get(rid)
        if not r:
            continue
        if r["status"] == "NOT ELIGIBLE":
            why = "; ".join(clean_rule(c["text"], 110) for c in r["conditions"] if c["result"] == "FAIL" and not c.get("case"))
        elif r["status"] == "CHECK DATA":
            why = "; ".join(clean_rule(c["text"], 110) for c in r["conditions"] if c["result"] == "MISSING")
        else:
            why = "Open; the conditions below are confirmed in due diligence" if r["confirm"] else "Open"
        rr.append([r["name"][:80], label.get(r["status"], r["status"]), fb.allow_text(why[:260])])
    D.grid(["Route", "Result", "Comment"], rr, widths=[6.4, 3.6, 7.0], left=(0, 1, 2), size=8,
           caption="Investment routes for this company (fund-raising route screen)")
    for rid, title in (("private_offer_unlisted", "Investing by private offer"), ("fdi_equity", "If the investor is non-resident")):
        r = C.routes.get(rid)
        if r and r["status"] != "NOT ELIGIBLE":
            D.sub(title)
            for c in [c for c in r["conditions"] if c.get("kind") in ("eligibility", "approval")][:5]:
                D.bullet(fb.allow_text(clean_rule(c["text"])))
            D.body(fb.allow_text("Sources: " + "; ".join(sorted({c["cite"].split(";")[0] for c in r["conditions"][:5]
                                                                   if c.get("cite")}))), size=8, italic=True)

    D.section("risks")
    D.risk_matrix([{k: fb.nar_text(v) if isinstance(v, str) else v for k, v in r.items()} for r in C.nar.get("risks") or []])

    D.section("process")
    D.callout(C.km("process"), "Process")
    D.term_sheet([("Timetable", F.get("Offer_PE", "timetable")), ("Target investors", F.get("Offer_PE", "investor_type")),
                  ("Advisers", "; ".join(f"{r.get('Role')}: {r.get('Name')}" for r in F.table("Advisers")) or "to be confirmed"),
                  ("Contact", C.prof.get("firm_name", ""))], caption=None)
    D.signoff()
    D.section("annex_figures", new_page=True)
    D.figure_register(fb)
    return C.path("PE_Information_Memorandum"), D


def term_sheet(C):
    D = CapitalDoc(C.prof, FAMILY, "pe_term_sheet", C.fb)
    D.cover_page(C.company, "Indicative Term Sheet", "Equity investment",
                 fields=[("Status", "Indicative and non-binding, except confidentiality and exclusivity once agreed"),
                         ("Date", f"{C.as_of:%d %B %Y}")], status=D.cfg["confidentiality"], prepared_by=C.st)
    D.confidential_header(C.short, "Indicative Term Sheet (Equity)")
    D.section("terms")
    for _, v in STD_RIGHTS:
        C.fb.allow_text(v)          # the firm's standard term-sheet wording
    rows = C.deal_terms() + STD_RIGHTS + [
        ("Conditions precedent", "Satisfactory due diligence; board and shareholder approvals; BSEC consent or exemption for "
                                 "the private offer where required; FEID reporting within 14 days if the investor is "
                                 "non-resident"),
        ("Costs", "Each party bears its own costs"), ("Governing law", "Laws of Bangladesh")]
    D.term_sheet(rows, caption=None)
    D.disclaimers(["capital_general", "pe_cim"])
    D.signoff(("Company (authorised director)", "Investor (authorised signatory)", "Prepared by (firm)"))
    return C.path("PE_Term_Sheet"), D


def deck(C):
    from pptx.enum.shapes import MSO_SHAPE
    fb, F = C.fb, C.F
    D = Deck(C.prof, f"{C.short}  |  Management presentation  |  {C.ccy}, {C.period}  |  {C.cfg['confidentiality']}")

    def pic(s, key, x, y, w):
        s.shapes.add_picture(C.charts[key], Inches(x), Inches(y), width=Inches(w))

    def card(s, x, y, w, h, title, body):
        D.rect(s, x, y, w, h, D.TINT, shape=MSO_SHAPE.RECTANGLE)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.08), Inches(h))
        bar.fill.solid()
        bar.fill.fore_color.rgb = D.TEAL
        bar.line.fill.background()
        D.tb(s, x + 0.25, y + 0.12, w - 0.4, 0.45, title, 15, True, D.NAVY, D.HEAD)
        D.tb(s, x + 0.25, y + 0.62, w - 0.4, h - 0.7, body, 12, color=D.INK)

    s = D.new_slide(None, dark=True)
    D.tb(s, 0.8, 1.2, 11.5, 0.5, C.company.upper(), 14, True, D.DARK_TEXT)
    D.tb(s, 0.8, 1.75, 11.8, 1.3, "Management presentation", 40, True, D.WHITE, D.HEAD)
    D.tb(s, 0.8, 2.9, 11.8, 0.6, C.nar.get("title", ""), 20, color=D.DARK_TEXT)
    D.tb(s, 0.8, 3.9, 11.6, 1.6, fb.nar_text(C.nar.get("headline")), 15, color=D.WHITE, italic=True)
    D.stamp_note(s, C.st, dark=True)

    s = D.new_slide("At a glance", kicker(C.km("exec_summary")))
    for i, (v, lab) in enumerate(((fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]}"), (fb.tok("rev_cagr"), "growth a year"),
                                  (fb.tok("ebitda_m_fy5"), "EBITDA margin, plan end"), (C.amount_txt(short=True), "equity sought"))):
        D.stat(s, 0.6 + i * 3.05, 1.7, 2.95, 1.3, v, lab, vsize=26)
    pic(s, "growth", 0.6, 3.2, 7.6)
    D.tb(s, 8.5, 3.3, 4.2, 3.4, fb.allow_text(F.get("Company", "business")), 13)

    s = D.new_slide("Why invest", kicker(C.km("thesis")))
    items = [fb.nar_text(b) for b in C.sec("thesis").get("bullets") or []]
    for i, t in enumerate(items[:6]):
        title, body = split_lead(t)
        card(s, 0.6 + (i % 3) * 4.1, 1.7 + (i // 3) * 2.6, 3.9, 2.4, title, body)

    s = D.new_slide("The business", kicker(C.km("operations")))
    D.table(s, 0.6, 1.7, 6.2, [["Fact", ""], ["Products", F.get("Company", "products")],
                                ["Capacity", F.get("Company", "capacity")], ["Employees", F.get("Company", "employees")],
                                ["Certifications", F.get("Company", "certifications")],
                                ["Rating", F.get("Company", "credit_rating")]], [1.8, 4.4], size=11, row_h=0.6, left_cols=(0, 1))
    cs = F.table("Customers_Suppliers")
    if cs:
        D.table(s, 7.1, 1.7, 5.6, [["Customer / supplier", "Share"]] + [[r.get("Name"), pctv(fb, r.get("Share %"))] for r in cs],
                [4.3, 1.3], size=11, row_h=0.5, left_cols=(0, 1))

    s = D.new_slide("Market and strategy", kicker(C.km("market")))
    D.tb(s, 0.6, 1.7, 5.8, 0.4, "The market", 16, True, D.NAVY, D.HEAD)
    D.tb(s, 0.6, 2.2, 5.8, 4.4, "\n\n".join(fb.nar_text(p) for p in C.sec("market").get("paragraphs") or []), 12)
    D.tb(s, 6.9, 1.7, 5.8, 0.4, "Our strategy", 16, True, D.NAVY, D.HEAD)
    D.bullets(s, 6.9, 2.2, 5.8, 4.4, [fb.nar_text(b) for b in C.sec("strategy").get("bullets") or []], size=13, space=10)

    s = D.new_slide("Financial plan", kicker(C.km("projections")))
    pic(s, "margins", 0.5, 1.6, 6.3)
    pic(s, "balance", 6.9, 1.6, 5.9)
    D.table(s, 0.6, 4.6, 12.1, [["Tk million"] + fb.co_years] + C.snapshot_rows(), [2.6] + [1.9] * 5, size=11, row_h=0.4)

    s = D.new_slide("Valuation perspective", "Supporting analysis for the investor's own work, not a valuation conclusion")
    pic(s, "valuation", 0.6, 1.6, 7.4)
    D.bullets(s, 8.3, 1.8, 4.4, 4.5, [("Cost of capital:", fb.tok("wacc")), ("Long-term growth:", fb.tok("growth_tv")),
                                       ("Peer EV / EBITDA:", fb.tok("mk_median")),
                                       ("Range:", f"{fb.tok('eq_low')} to {fb.tok('eq_high')}")], size=14, space=10)

    s = D.new_slide("The transaction", kicker(C.km("transaction")))
    keep = ("Amount sought", "Instrument", "Stake offered", "Indicative pre-money valuation", "Implied post-money valuation",
            "Implied price per share", "Investor rights offered", "Exit")
    D.table(s, 0.6, 1.7, 7.4, [["Term", "Proposed"]] + [[k, str(v)] for k, v in C.deal_terms() if k in keep],
            [2.9, 4.5], size=11, row_h=0.5, left_cols=(0, 1))
    up = F.table("Use_of_Proceeds")
    if up:
        D.tb(s, 8.4, 1.7, 4.3, 0.4, "Use of funds", 15, True, D.NAVY, D.HEAD)
        for i, r in enumerate(up[:4]):
            D.stat(s, 8.4, 2.2 + i * 1.15, 4.3, 1.0, fb.fig(f"uop.{i}.short", num(r.get("Amount (Tk)")), "short",
                                                          "deal facts: Use_of_Proceeds"), r.get("Item"), vsize=20)

    s = D.new_slide("Key risks and mitigants", "What could go wrong, and what the company does about it")
    risks = C.nar.get("risks") or []
    D.table(s, 0.6, 1.5, 12.1, [["Risk", "Rating", "Mitigant"]] + [[fb.nar_text(r["risk"]), r.get("rating", ""),
                                                                   fb.nar_text(r.get("mitigant", ""))] for r in risks[:6]],
            [3.6, 1.3, 7.2], size=12, row_h=0.6, left_cols=(0, 1, 2))

    s = D.new_slide("Next steps", None, dark=True)
    steps = [x.strip() for x in str(F.get("Offer_PE", "timetable")).split(";") if x.strip()]
    w = 12.0 / max(len(steps), 1)
    for i, st_ in enumerate(steps):
        what, when = st_.rsplit(": ", 1) if ": " in st_ else (st_, str(i + 1))
        D.stat(s, 0.7 + i * w, 2.4, w - 0.15, 1.9, fb.allow_text(when), what[:1].upper() + what[1:],
               fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=18)
    D.tb(s, 0.8, 5.0, 11.6, 0.8, f"Contact: {C.prof.get('firm_name', '')}, financial adviser to the company", 14,
         color=D.DARK_TEXT)
    D.stamp_note(s, C.st, dark=True)
    return D.save(C.path("PE_Management_Presentation", "pptx"))


def build(root, facts_path, as_of=None, pdf=True):
    C = PE(root, facts_path, as_of)
    docs = []
    for name, fn in (("teaser", teaser), ("cim", cim), ("pe_term_sheet", term_sheet)):
        path, D = fn(C)
        docs.append((name, D.save(path), D))
    dk = deck(C)
    forbid = [x for x in (C.company, C.short, (C.F.raw("Company", "legal_name") or {}).get("value")) if x]
    return C.finish(docs, [dk], narrative="equity", forbid_for={"teaser": forbid}, pdf=pdf)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    return report(build(a.root, a.facts, a.as_of, not a.no_pdf))


if __name__ == "__main__":
    sys.exit(main())
