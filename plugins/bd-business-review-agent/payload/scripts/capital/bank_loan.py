"""Capital-raising suite, family 1: bank loan (bilateral or syndicated).

Builds, from the verified capex appraisal, the business-case narrative and the deal facts:
  * Credit Memorandum and Loan Application (Word + PDF): the 13 checklist sections of config/capital-docs.json;
  * Indicative Term Sheet (Word + PDF);
  * Credit Committee Presentation (PowerPoint + PDF);
  * a QA workbook per document (scripts/capital/qa.py) and the hand-off _handoff/capital_bank_loan.json.
Output: <engagement>/7_Capital/. English only.

    python scripts/capital/bank_loan.py <engagement root> --facts <Deal_Facts.xlsx> [--routes <fundraising_routes.json>]
        [--as-of YYYY-MM-DD] [--no-pdf]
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

from pptx.util import Inches

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "report"), os.path.join(SCRIPTS, "bizcase"), os.path.join(SCRIPTS, "model5y")):
    if p not in sys.path:
        sys.path.insert(0, p)
import brlib  # noqa: E402
import charts  # noqa: E402
import qa  # noqa: E402
from bank_project_proposal import run_checks  # noqa: E402
from deal_facts import Facts, read  # noqa: E402
from design import CapitalDoc, config  # noqa: E402
from factbase import FactBase  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

FAMILY = "bank_loan"
RULES_PATH = os.path.join(ROOT, "config", "bd-bank-rules.json")
STD_DEFAULTS = ("Non-payment; breach of covenant not cured within 30 days; misrepresentation; cross-default; insolvency; "
                "material adverse change; loan classified under Bangladesh Bank rules; change of control without consent.")


def _money(fb, v):
    """Client figure in whole taka, or '-' when blank; registered as an allowed client number."""
    n = _num(v)
    return fb.allow_text(f"{n:,.0f}") if n is not None else "-"


def _num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


class Context:
    """Everything the three documents share."""

    def __init__(self, root, facts_path, as_of, routes):
        self.root, self.routes = root, routes
        self.F = Facts(read(facts_path))
        self.fb = fb = FactBase(root, self.F)
        if not fb.meta:
            raise SystemExit("[Capital] no capex appraisal hand-off in this engagement: build and verify the model first")
        if not fb.verified:
            raise SystemExit("[Capital] the capex appraisal has not passed verify_appraisal.py: no figure is used before the "
                             "Excel verification passes")
        self.meta, self.nar = fb.meta, fb.nar or {}
        self.as_of = dt.date.fromisoformat(as_of) if as_of else dt.date.today()
        self.prof = firm_profile()
        self.eng, self.ccy = self.meta["engagement"], self.meta["currency"]
        F = self.F
        self.company = (F.raw("Company", "legal_name") or {}).get("value") or self.nar.get("company") or \
            self.meta.get("client_name") or self.meta["client"]
        self.short = (F.raw("Company", "short_name") or {}).get("value") or self.company
        self.project = self.meta.get("project") or self.nar.get("title") or "the project"
        info = {}
        for sheet in ("Company", "Bank_Environment", "Offer_BankLoan"):
            for k, e in (F.d["kv"].get(sheet) or {}).items():
                info[k] = e["value"]
        self.info = info
        self.rules = json.load(open(RULES_PATH, encoding="utf-8"))
        self.checks = run_checks(self.meta, info, self.rules, self.as_of)
        for c in self.checks:
            fb.allow_text(c["detail"])
        self.st = reporting_stamp("Plan", self.eng, self.as_of.isoformat(), ["Capital raising: bank loan"])
        self.out_dir = os.path.join(root, "7_Capital")
        os.makedirs(self.out_dir, exist_ok=True)
        self.charts = charts.all_charts(self.meta, self.nar, os.path.join(root, "_work", "charts"))
        fy0, nc, N = self.meta["first_fy"], self.meta["nc"], self.meta["N"]
        self.period = f"FY{fy0}-FY{fy0 + nc + N - 1}"
        self.ops = list(range(nc, nc + N))

    # -------------------------------------------------------------- shared terms
    def loan_short(self):
        a = _num((self.F.raw("Offer_BankLoan", "amount") or {}).get("value"))
        return self.fb.fig("offer.amount.short", a, "short", "deal facts: Offer_BankLoan.amount") if a else self.fb.short("loan")

    def loan_amount(self):
        fb, F = self.fb, self.F
        a = _num((F.raw("Offer_BankLoan", "amount") or {}).get("value"))
        if a:
            return fb.fig("offer.amount", a, "tkm", "deal facts: Offer_BankLoan.amount")
        return fb.tok("loan")

    def security_cover(self):
        rows = self.F.table("Security")
        fsv = sum(_num(r.get("Forced sale value (Tk)")) or 0 for r in rows)
        mv = sum(_num(r.get("Market value (Tk)")) or 0 for r in rows)
        loan = self.fb.metric("loan")
        if not fsv:
            return None, None, None
        fb = self.fb
        return (fb.fig("security.fsv_total", fsv, "tkm", "deal facts: Security, sum of forced sale values"),
                fb.fig("security.mv_total", mv, "tkm", "deal facts: Security, sum of market values"),
                fb.fig("security.fsv_cover", fsv / loan, "pct0", "forced sale value / term loan (verified model)"))

    def terms(self):
        fb, F = self.fb, self.F
        g = lambda k, d=None: F.get("Offer_BankLoan", k, d)  # noqa: E731
        tenor = fb.raw("repay_years") + fb.raw("grace")
        rows = [
            ("Borrower", self.company),
            ("Lender / arranger", g("lender")),
            ("Facility", g("facility")),
            ("Amount", self.loan_amount()),
            ("Purpose", g("purpose", f"Part-finance {self.project}")),
            ("Tenor", g("tenor", fb.fig("terms.tenor", tenor, "int", "verified appraisal terms: grace + repayment years")
                         + " years including grace")),
            ("Grace period", g("grace", fb.tok("grace") + " year(s)")),
            ("Repayment", g("repayment", f"Equal instalments over {fb.tok('repay_years')} years after the grace period")),
            ("Pricing", g("pricing", f"{fb.tok('tl_rate')} p.a. (model assumption)")),
            ("Fees", g("fees")),
            ("Working capital", g("wc_facility")),
            ("Security", "; ".join(f"{r.get('Charge')}: {r.get('Asset')}" for r in F.table("Security")) or Facts.TBC),
            ("Covenants", g("covenants")),
            ("Conditions precedent", g("conditions")),
            ("Events of default", STD_DEFAULTS),
            ("Governing law", "Laws of Bangladesh; Artha Rin Adalat Ain 2003 for recovery"),
        ]
        if F.has("Offer_BankLoan", "syndicate"):
            rows.insert(3, ("Syndicate", g("syndicate")))
        for _, v in rows:
            fb.allow_text(v)
        return rows


# ====================================================================== credit memorandum
def credit_memo(C):
    fb, F, meta, nar = C.fb, C.F, C.meta, C.nar
    D = CapitalDoc(C.prof, FAMILY, "credit_memorandum", fb)
    title = D.spec["title"]
    D.cover_page(C.company, title, C.project,
                 tiles=[(C.loan_short(), "term loan requested"), (fb.short("project_cost"), "total project cost"),
                        (fb.tok("dscr_min"), "minimum DSCR (Base)"), (fb.tok("llcr"), "loan-life cover")],
                 fields=[("Lender", F.get("Offer_BankLoan", "lender")),
                         ("Period and basis", f"{C.period}, fiscal years 1 July - 30 June; {C.ccy}; projection"),
                         ("Model", "Capex appraisal workbook, verified (Excel recalculation = Python engine)"),
                         ("Date", f"{C.as_of:%d %B %Y}")],
                 status=f"Draft for the bank's credit committee  |  {D.cfg['confidentiality']}",
                 prepared_by=C.st)
    D.toc()
    D.disclaimers(D.cfg["families"][FAMILY]["disclaimers"])
    D.confidential_header(C.short, title)

    # 1 summary
    D.section("summary", new_page=True)
    D.callout(fb.nar_text(nar.get("headline")) or f"{C.company} requests a term loan of {C.loan_amount()} to part-finance "
              f"{C.project}.", "The request")
    D.term_sheet(C.terms()[:9], caption="The request at a glance")
    D.kpi_tiles([(fb.tok("debt_share"), "debt share of project cost"), (fb.tok("dscr_avg"), "average DSCR"),
                 (fb.tok("irr"), "project IRR"), (fb.tok("payback"), "payback")])
    for p in C.fb.section("summary").get("paragraphs") or []:
        D.body(fb.nar_text(p))

    # 2 highlights
    D.section("highlights")
    cover = C.security_cover()
    items = [("Repayment capacity", f"Cash flow covers debt service at least {fb.tok('dscr_min')} in every Base year "
                                    f"(average {fb.tok('dscr_avg')}); loan-life cover {fb.tok('llcr')}."),
             ("Sponsor commitment", f"Sponsors fund {fb.tok('equity')} of the {fb.tok('project_cost')} project cost."),
             ]
    if fb.raw("down_dscr_min") >= 1.0:
        items.append(("Downside resilience", f"Even in the Downside case the minimum DSCR is {fb.tok('down_dscr_min')}."))
    if cover[0]:
        items.append(("Security", f"Collateral at forced sale value of {cover[0]} covers {cover[2]} of the term loan."))
    for sid, lab in (("opportunity", "Demand already there"), ("company", "Established borrower"),
                     ("competition", "Competitive position")):
        km = fb.section(sid).get("key_message")
        if km:
            items.append((lab, fb.nar_text(km)))
    D.highlights(items[:6])
    if fb.raw("down_dscr_min") < 1.0:
        D.callout(f"The Downside case does not cover debt service (minimum DSCR {fb.tok('down_dscr_min')}): cover reaches "
                  f"1.00x if selling prices fall {fb.tok('be_price_dscr')} or volumes {fb.tok('be_volume_dscr')}. The "
                  "mitigants are set out under key risks and in the conditions precedent.", "What the bank must weigh")

    # 3 borrower
    D.section("borrower")
    D.body(fb.allow_text(F.get("Company", "business")))
    prof_rows = [(lab, F.get("Company", k)) for k, lab in (
        ("legal_form", "Legal form"), ("incorporation", "Incorporation"), ("commencement", "Commercial operation"),
        ("registered_office", "Registered office"), ("factory", "Factory"), ("tin_bin", "e-TIN / BIN"),
        ("paid_up_capital", "Paid-up capital"), ("employees", "Employees"), ("credit_rating", "Credit rating"),
        ("auditor", "Auditor"), ("audited_years", "Audited years (DVC)"), ("bankers", "Principal bankers"),
        ("group", "Group concerns"))]
    D.term_sheet(prof_rows, caption="Borrower profile (deal facts)")
    for p in fb.section("company").get("paragraphs") or []:
        D.body(fb.nar_text(p))
    sh = F.table("Shareholders")
    if sh:
        D.grid(["Shareholder", "Type", "Shares", "Holding"],
               [[r.get("Name"), r.get("Type"), _money(fb, r.get('Shares')),
                 fb.allow_text(f"{(_num(r.get('Holding %')) or 0) * 100:.1f}%")] for r in sh],
               widths=[6.5, 4, 3.3, 3.2], left=(0, 1), caption="Shareholding")
    dr = F.table("Directors")
    if dr:
        D.grid(["Director", "Position", "Experience"], [[r.get("Name"), r.get("Position"), r.get("Experience")] for r in dr],
               widths=[5, 4.5, 7.5], left=(0, 1, 2), caption="Board of directors")
    mg = F.table("Management")
    if mg:
        D.grid(["Name", "Role", "Years", "Background"],
               [[r.get("Name"), r.get("Role"), r.get("Years of experience"), r.get("Background")] for r in mg],
               widths=[4, 3.8, 1.6, 7.6], left=(0, 1, 3), caption="Management team")
    ed = F.table("Existing_Debt")
    D.sub("Existing borrowings and CIB status")
    if ed:
        D.grid(["Lender", "Facility", "Limit (Tk)", "Outstanding (Tk)", "Maturity", "CIB"],
               [[r.get("Lender"), r.get("Facility"), _money(fb, r.get('Limit (Tk)')),
                 _money(fb, r.get('Outstanding (Tk)')), r.get("Maturity"), r.get("CIB status")] for r in ed],
               widths=[3.6, 3.2, 2.8, 2.9, 2.3, 2.2], left=(0, 1, 4, 5), caption="Existing liabilities with banks and FIs")
    D.body(f"CIB status of the company, sponsors and directors: {F.get('Bank_Environment', 'cib_status')}.")

    # 4 project
    D.section("project")
    for sid in ("opportunity", "project", "operations"):
        sec = fb.section(sid)
        if sec.get("key_message"):
            D.callout(fb.nar_text(sec["key_message"]), {"opportunity": "Why now", "project": "The project",
                                                       "operations": "Operations"}[sid])
        for p in sec.get("paragraphs") or []:
            D.body(fb.nar_text(p))
    pk = meta["packages"]
    D.grid(["Package", "Tax class", "Base cost (Tk m)", "Incl. duty and contingency (Tk m)"],
           [[p["name"], p["cls"], fb.fig(f"pkg.{i}.amount", p["amount"], "m", f"verified appraisal: package {p['name']}"),
             fb.fig(f"pkg.{i}.total", p["total"], "m", f"verified appraisal: package {p['name']} incl. duty")]
            for i, p in enumerate(pk)], widths=[7, 2.2, 3.6, 4.2], left=(0, 1), caption="Capital cost by package")
    D.figure(C.charts["capex"], "Capital cost by package", "verified capex appraisal")
    ms = nar.get("milestones") or []
    if ms:
        D.grid(["Milestone", "Date", "Owner"], [[fb.nar_text(m.get("milestone")), fb.nar_text(str(m.get("date") or "")), fb.nar_text(str(m.get("owner") or ""))] for m in ms],
               widths=[9, 4, 4], left=(0, 1, 2), caption="Implementation schedule")
    ap = F.table("Approvals")
    if ap:
        D.grid(["Approval / licence", "Authority", "Status", "Date"],
               [[r.get("Approval / licence"), r.get("Authority"), r.get("Status"), r.get("Date")] for r in ap],
               widths=[6, 4.5, 3.5, 3], left=(0, 1, 2, 3), caption="Approvals and licences")

    # 5 market
    D.section("market")
    for sid in ("market", "competition", "commercial"):
        sec = fb.section(sid)
        if sec.get("key_message"):
            D.callout(fb.nar_text(sec["key_message"]), {"market": "Market", "competition": "Competitive position",
                                                       "commercial": "Sales plan"}[sid])
        for p in sec.get("paragraphs") or []:
            D.body(fb.nar_text(p))
    if C.charts.get("market"):
        D.figure(C.charts["market"], "Market trend", "business-case sources " + ", ".join(C.charts.get("market_source", [])))
    cs = F.table("Customers_Suppliers")
    if cs:
        D.grid(["Name", "Type", "Share", "Years", "Notes"],
               [[r.get("Name"), r.get("Type"), fb.allow_text(f"{(_num(r.get('Share %')) or 0) * 100:.0f}%"), r.get("Years of relationship"),
                 r.get("Notes")] for r in cs], widths=[5, 2.4, 1.8, 1.6, 6.2], left=(0, 1, 4),
               caption="Main customers and suppliers")

    # 6 cost and funding
    D.section("cost_funding")
    B = meta["metrics"]["Base"]
    D.grid(["Item", "Tk million", "Share"],
           [["Capital cost incl. duty and contingency", fb.fig("cf.capex", B["gross_capex"], "m"),
             fb.fig("cf.capex_s", B["gross_capex"] / B["project_cost"], "pct1", "gross capex / project cost")],
            ["Interest during construction", fb.fig("cf.idc", B["idc"], "m"),
             fb.fig("cf.idc_s", B["idc"] / B["project_cost"], "pct1", "IDC / project cost")],
            ["Loan fees", fb.fig("cf.fee", B["fee"], "m"), fb.fig("cf.fee_s", B["fee"] / B["project_cost"], "pct1", "fee / project cost")],
            ["Total project cost", fb.fig("cf.pc", B["project_cost"], "m"), "100.0%"],
            ["Term loan", fb.fig("cf.loan", B["loan"], "m"), fb.fig("cf.loan_s", B["loan"] / B["project_cost"], "pct1", "loan / project cost")],
            ["Sponsors' equity", fb.fig("cf.eq", B["equity"], "m"),
             fb.fig("cf.eq_s", B["equity"] / B["project_cost"], "pct1", "equity / project cost")]],
           widths=[9, 4, 4], total_rows=(3,), caption="Project cost and means of finance (Base)")
    fb.allow_text("100.0%")
    D.figure(C.charts["funding"], "Means of finance", "verified capex appraisal")
    D.body(f"Debt to equity is {fb.tok('debt_equity')} (model). The bank's minimum sponsor equity share is "
           f"{F.get('Bank_Environment', 'min_equity_share')} (bank credit policy).")

    # 7 financials
    D.section("financials")
    D.body(f"Audited statements available: {F.get('Company', 'audited_years')}. The lender's ICRRS rating uses the "
           "audited statements with their ICAB document verification codes; the projections below are the project's "
           "own cash flows from the verified appraisal.")
    for p in fb.section("financials").get("paragraphs") or []:
        D.body(fb.nar_text(p))
    yrs = [C.fb.years[i] for i in C.ops]
    rows = [["Revenue"] + fb.series_row("rev", "rev", idx=C.ops), ["EBITDA"] + fb.series_row("ebitda", "ebitda", idx=C.ops),
            ["Profit after tax"] + fb.series_row("pat", "pat", idx=C.ops),
            ["Cash flow available for debt service"] + fb.series_row("cfads", "cfads", idx=C.ops)]
    show = C.ops[:6]
    cut = len(show)
    D.grid(["Tk million"] + yrs[:cut], [r[:cut + 1] for r in rows], left=(0,), size=8,
           caption=f"Projected results, first {cut} operating years (Base)")
    D.figure(C.charts["rev_ebitda"], "Revenue and EBITDA", "verified capex appraisal")

    # 8 repayment
    D.section("repayment")
    rows = [["Interest"] + fb.series_row("interest", "interest", idx=C.ops),
            ["Principal"] + fb.series_row("principal", "principal", idx=C.ops),
            ["Debt service"] + fb.series_row("ds", "ds", idx=C.ops),
            ["DSCR (x)"] + [fb.fig(f"Base.dscr[{i}]", fb.series("dscr")[i], "x", f"verified appraisal: DSCR {fb.years[i]}")
                            if fb.series("dscr")[i] else "-" for i in C.ops],
            ["Loan balance, year-end"] + fb.series_row("bal", "bal_close", idx=C.ops)]
    D.grid(["Tk million"] + yrs, rows, left=(0,), size=7.5, caption="Debt service and cover (Base)")
    D.figure(C.charts["dscr"], "Debt service cover by year", "verified capex appraisal")
    M = meta["metrics"]
    D.grid(["Scenario", "NPV (Tk m)", "Project IRR", "Equity IRR", "Minimum DSCR"],
           [[s, fb.fig(f"{s}.npv", M[s]["npv"], "m"), fb.fig(f"{s}.irr", M[s]["irr"], "pct1"),
             fb.fig(f"{s}.eq_irr", M[s]["eq_irr"], "pct1"), fb.fig(f"{s}.dscr_min", M[s]["dscr_min"], "x")]
            for s in ("Base", "Downside", "Upside")], widths=[4, 3.3, 3.2, 3.2, 3.3], caption="Scenarios")
    D.body(f"Break-even: debt service cover falls to 1.00x if selling prices fall {fb.tok('be_price_dscr')} or volumes "
           f"fall {fb.tok('be_volume_dscr')} from the Base case.")
    D.figure(C.charts["tornado"], "What moves the result (NPV sensitivity)", "verified capex appraisal")

    # 9 security
    D.section("security")
    sec = F.table("Security")
    if sec:
        D.grid(["Asset", "Charge", "Market value (Tk)", "Forced sale value (Tk)", "Valuer", "Ranking"],
               [[r.get("Asset"), r.get("Charge"), _money(fb, r.get('Market value (Tk)')),
                 _money(fb, r.get('Forced sale value (Tk)')), r.get("Valuer and date"), r.get("Ranking")] for r in sec],
               widths=[4.2, 2.8, 2.6, 2.6, 3, 1.8], left=(0, 1, 4, 5), caption="Security package (deal facts)")
        fsv, mv, cov = cover
        D.body(f"Collateral at forced sale value totals {fsv} (market value {mv}), {cov} of the term loan. Banks apply "
               "forced sale value when scoring collateral cover under ICRRS.")
    else:
        D.body("Security package: to be confirmed (Security sheet of the deal facts is empty).")
    D.body(f"Insurance of the financed assets with the bank as loss payee: {F.get('Bank_Environment', 'insurance')}.")

    # 10 regulatory
    D.section("regulatory")
    D.body("The checks below apply Bangladesh Bank's rules (config/bd-bank-rules.json) to this request. FAIL or WARN items "
           "must be resolved or explained before submission.")
    D.grid(["Area", "Check", "Result", "Detail"], [[c["area"], c["check"], c["result"], c["detail"]] for c in C.checks],
           widths=[2.2, 5.6, 1.4, 7.8], left=(0, 1, 2, 3), size=7.5, caption="Bangladesh Bank and environmental compliance")
    for sid in ("esg",):
        for p in fb.section(sid).get("paragraphs") or []:
            D.body(fb.nar_text(p))

    # 11 risks
    D.section("risks")
    risks = [{k: fb.nar_text(v) if isinstance(v, str) else v for k, v in r.items()} for r in nar.get("risks") or []]
    if risks:
        D.risk_matrix(risks)
    lm = F.table("Legal_Matters")
    if lm:
        D.grid(["Matter", "Type", "Amount (Tk)", "Status", "Assessment"],
               [[r.get("Matter"), r.get("Type"), _money(fb, r.get('Amount (Tk)')), r.get("Status"),
                 r.get("Assessment")] for r in lm], widths=[4.5, 2.4, 2.6, 2.8, 4.7], left=(0, 1, 3, 4),
               caption="Legal and regulatory matters")

    # 12 term sheet
    D.section("term_sheet")
    D.term_sheet(C.terms(), caption="Indicative term sheet (subject to the bank's sanction)")
    ask = (nar.get("asks") or {}).get("bank")
    if ask:
        D.callout(fb.nar_text(ask), "The ask")
    D.signoff()

    # 13 annex
    D.section("annex_figures", new_page=True)
    D.figure_register(fb)
    path = D.save(os.path.join(C.out_dir, f"{C.eng}_Credit_Memorandum_{C.ccy}.docx"))
    return path, D


def term_sheet_doc(C):
    fb = C.fb
    D = CapitalDoc(C.prof, FAMILY, "term_sheet", fb)
    D.cover_page(C.company, "Indicative Term Sheet", f"Term loan for {C.project}",
                 fields=[("Status", "Indicative, non-binding; subject to the bank's credit approval and documentation"),
                         ("Date", f"{C.as_of:%d %B %Y}")],
                 status=D.cfg["confidentiality"], prepared_by=C.st)
    D.confidential_header(C.short, "Indicative Term Sheet")
    D.section("terms")
    D.term_sheet(C.terms(), caption=None)
    D.disclaimers(["capital_general", "credit_memo"])
    D.signoff(("Borrower (authorised director)", "Lender (authorised officer)", "Prepared by (firm)"))
    return D.save(os.path.join(C.out_dir, f"{C.eng}_Term_Sheet_{C.ccy}.docx")), D


def _first_sentence(t, limit=175):
    t = (t or "").strip()
    cut = t.find(". ")
    t = t[:cut + 1] if 0 < cut < limit else t
    return t if len(t) <= limit else t[:limit - 1].rsplit(" ", 1)[0] + "..."


def credit_deck(C):
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR
    fb, nar = C.fb, C.nar
    D = Deck(C.prof, f"{C.short}  |  Credit committee presentation  |  {C.ccy}, {C.period}  |  "
                     f"{config()['confidentiality']}")
    GREEN, AMBER, RED = RGBColor(0xD9, 0xF2, 0xE3), RGBColor(0xFF, 0xF1, 0xD6), RGBColor(0xF8, 0xD7, 0xDA)
    km = lambda sid: _first_sentence(fb.nar_text(fb.section(sid).get("key_message", "")))  # noqa: E731

    def pic(s, key, x, y, w):
        if C.charts.get(key):
            s.shapes.add_picture(C.charts[key], Inches(x), Inches(y), width=Inches(w))

    def card(s, x, y, w, h, title, body, accent=None):
        D.rect(s, x, y, w, h, D.TINT, shape=MSO_SHAPE.RECTANGLE)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.08), Inches(h))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent or D.TEAL
        bar.line.fill.background()
        D.tb(s, x + 0.25, y + 0.12, w - 0.4, 0.45, title, 15, True, D.NAVY, D.HEAD)
        D.tb(s, x + 0.25, y + 0.62, w - 0.4, h - 0.7, body, 12, color=D.INK)

    def strip(s, stats, y=5.55):
        w = 12.1 / len(stats)
        for i, (v, lab) in enumerate(stats):
            D.stat(s, 0.6 + i * w + 0.05, y, w - 0.1, 1.2, v, lab, vsize=22)

    # 1 title
    s = D.new_slide(None, dark=True)
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(5.9), D.prs.slide_width, Inches(0.08))
    band.fill.solid()
    band.fill.fore_color.rgb = D.TEAL
    band.line.fill.background()
    D.tb(s, 0.8, 1.2, 11.5, 0.5, C.company.upper(), 14, True, D.DARK_TEXT)
    D.tb(s, 0.8, 1.75, 11.8, 1.5, "Term loan request", 40, True, D.WHITE, D.HEAD)
    D.tb(s, 0.8, 2.85, 11.8, 0.6, C.project, 20, color=D.DARK_TEXT)
    D.tb(s, 0.8, 3.8, 11.6, 1.6, fb.nar_text(nar.get("headline")), 15, color=D.WHITE, italic=True)
    D.tb(s, 0.8, 6.15, 11.6, 0.4, f"{config()['confidentiality']}  |  Draft for the credit committee  |  {C.as_of:%d %B %Y}",
         11, True, D.DARK_TEXT)
    D.stamp_note(s, C.st, dark=True)

    # 2 the request
    s = D.new_slide("The request", "Transaction summary")
    for i, (v, lab) in enumerate(((C.loan_short(), "term loan"), (fb.short("project_cost"), "total project cost"),
                                  (fb.tok("dscr_min"), "minimum DSCR (Base)"), (fb.tok("llcr"), "loan-life cover"))):
        D.stat(s, 0.6 + i * 3.05, 1.65, 2.95, 1.25, v, lab, vsize=26)
    rows = [[k, str(v)] for k, v in C.terms() if k in ("Lender / arranger", "Facility", "Purpose", "Tenor", "Repayment",
                                                         "Pricing", "Security")]
    D.table(s, 0.6, 3.15, 12.1, [["Term", "Proposed"]] + rows, [2.6, 9.5], size=11, row_h=0.42, left_cols=(0, 1))

    # 3 credit strengths (cards)
    s = D.new_slide("Why the bank can lend", "Key credit strengths")
    cards = [("Repayment capacity", f"Minimum DSCR {fb.tok('dscr_min')}, average {fb.tok('dscr_avg')}; loan-life cover "
                                    f"{fb.tok('llcr')}."),
             ("Sponsor commitment", f"Equity of {fb.short('equity')}; debt is {fb.tok('debt_share')} of project cost."),
             ("Demand already there", km("opportunity")),
             ("Established borrower", km("company")),
             ("Competitive position", km("competition"))]
    cov = C.security_cover()
    if cov[0]:
        cards.append(("Security", f"Collateral at forced sale value {cov[0]}: {cov[2]} of the loan."))
    for i, (t, b) in enumerate(cards[:6]):
        card(s, 0.6 + (i % 3) * 4.1, 1.65 + (i // 3) * 2.6, 3.9, 2.4, t, b)

    # 4 cost and funding
    s = D.new_slide("Project cost and funding", km("project"))
    pic(s, "capex", 0.5, 1.6, 6.3)
    pic(s, "funding", 6.9, 1.6, 5.9)
    strip(s, [(fb.short("gross_capex"), "capital cost incl. duty"), (fb.short("idc"), "interest during construction"),
              (fb.short("loan"), "term loan"), (fb.short("equity"), "sponsors' equity")])

    # 5 results
    s = D.new_slide("Projected results", km("financials"))
    pic(s, "rev_ebitda", 0.5, 1.6, 6.3)
    pic(s, "loan", 6.9, 1.6, 5.9)
    strip(s, [(fb.short("year1_revenue"), "first-year revenue"), (fb.short("peak_revenue"), "peak revenue"),
              (fb.short("peak_ebitda"), "peak EBITDA"), (fb.tok("irr"), "project IRR")])

    # 6 repayment capacity
    s = D.new_slide("Repayment capacity", f"Base case: debt service covered at least {fb.tok('dscr_min')} every year")
    pic(s, "dscr", 0.5, 1.6, 6.3)
    pic(s, "tornado", 6.9, 1.6, 5.9)
    down = fb.tok("down_dscr_min")
    strip(s, [(fb.tok("dscr_avg"), "average DSCR"), (down, "minimum DSCR, Downside"),
              (fb.tok("be_price_dscr"), "price fall to 1.00x cover"), (fb.tok("be_volume_dscr"), "volume fall to 1.00x cover")])

    # 7 compliance (colour-coded results)
    s = D.new_slide("Bangladesh Bank compliance", "Rule checks applied to this request")
    rows = [["Area", "Check", "Result"]] + [[c["area"], c["check"], c["result"]] for c in C.checks[:11]]
    t = D.table(s, 0.6, 1.6, 12.1, rows, [1.6, 9.3, 1.2], size=10, row_h=0.42, left_cols=(0, 1, 2))
    for i, c in enumerate(C.checks[:11]):
        cell = t.cell(i + 1, 2)
        cell.fill.solid()
        cell.fill.fore_color.rgb = {"PASS": GREEN, "WARN": AMBER, "FAIL": RED}.get(c["result"], D.WHITE)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE

    # 8 risks
    risks = nar.get("risks") or []
    if risks:
        s = D.new_slide("Key risks and mitigants", km("risks"))
        rows = [["Risk", "Rating", "Mitigant"]] + [[fb.nar_text(r["risk"]), r.get("rating", ""),
                                                    fb.nar_text(r.get("mitigant", ""))] for r in risks[:6]]
        t = D.table(s, 0.6, 1.7, 12.1, rows, [3.6, 1.3, 7.2], size=12, row_h=0.62, left_cols=(0, 1, 2))
        for i, r in enumerate(risks[:6]):
            cell = t.cell(i + 1, 1)
            cell.fill.solid()
            cell.fill.fore_color.rgb = {"High": RED, "Medium": AMBER, "Low": GREEN}.get(str(r.get("rating")).title(), D.WHITE)

    # 9 the ask
    s = D.new_slide("The ask", None, dark=True)
    D.tb(s, 0.8, 1.6, 11.6, 1.6, fb.nar_text((nar.get("asks") or {}).get("bank", "")), 22, color=D.WHITE)
    for i, (v, lab) in enumerate(((C.loan_short(), "term loan"), (fb.tok("tl_rate"), "pricing assumed in the model"),
                                  (fb.tok("repay_years") + " years", "repayment after grace"),
                                  (fb.tok("dscr_min"), "minimum DSCR"))):
        D.stat(s, 0.8 + i * 3.0, 4.0, 2.85, 1.3, v, lab, fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=24)
    D.stamp_note(s, C.st, dark=True)
    return D.save(os.path.join(C.out_dir, f"{C.eng}_Credit_Committee_Deck_{C.ccy}.pptx"))


def build(root, facts_path, as_of=None, routes=None, pdf=True):
    C = Context(root, facts_path, as_of, routes)
    fam = config()["families"][FAMILY]
    memo, Dm = credit_memo(C)
    ts, Dt = term_sheet_doc(C)
    deck = credit_deck(C)
    results = {}
    for name, path, D in (("credit_memorandum", memo, Dm), ("term_sheet", ts, Dt)):
        checks = qa.run(path, D, C.fb, C.F, routes, fam["route_ids"])
        res, f, r = qa.summary(checks)
        results[name] = {"document": os.path.basename(path), "result": res, "fail": f, "review": r, "checks": checks}
        qa.write_xlsx(os.path.join(C.out_dir, f"{C.eng}_QA_{name}.xlsx"), f"QA: {os.path.basename(path)}", checks)
    C.fb.save_register(os.path.join(root, "_work", "capital_bank_loan_figures.json"))
    paths = [memo, ts, deck]
    pdfs = {}
    if pdf:
        from build_business_case import export_pdfs
        pdfs = export_pdfs(paths)
    out = {"module": "Reporting", "source_module": "Plan", "family": FAMILY, "engagement": C.eng,
           "as_of": C.as_of.isoformat(), "outputs": [os.path.basename(p) for p in paths],
           "pdf": [os.path.basename(p) for p in pdfs.values()], "qa": results, "figures": len(C.fb.register)}
    json.dump(out, open(os.path.join(root, "_handoff", "capital_bank_loan.json"), "w", encoding="utf-8"), indent=1)
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "capital_bank_loan",
                                 "inputs": ["_handoff/capex_appraisal.json", "_work/business_case_narrative.json",
                                            os.path.basename(facts_path)],
                                 "outputs": [os.path.relpath(p, root) for p in paths + list(pdfs.values())],
                                 "result": "PASS" if all(v["fail"] == 0 for v in results.values()) else "FAIL",
                                 "type": "⚙ Script"})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--routes")
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    out = build(a.root, a.facts, a.as_of, a.routes, not a.no_pdf)
    for k, v in out["qa"].items():
        print(f"[Capital] {v['document']}: QA {v['result']} ({v['fail']} FAIL, {v['review']} REVIEW)")
        for c in v["checks"]:
            if c["result"] in ("FAIL", "REVIEW"):
                print(f"   {c['result']:6} {c['check']}: {c['detail'][:160]}")
    print(f"[Capital] outputs in {os.path.join(a.root, '7_Capital')}: {', '.join(out['outputs'])}")
    return 1 if any(v["fail"] for v in out["qa"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
