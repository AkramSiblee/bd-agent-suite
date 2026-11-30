"""Capital-raising suite, family 4: public issue of equity (IPO / QIO).

From the verified 5-year model, the equity story (_work/capital_equity_narrative.json), the Value-module figures, the
deal facts and the route screen (POES 2025 / QIO 2022 tests in config/bd-fundraising-rules.json):
  * IPO Readiness Assessment (Word + PDF): verdict per board and method, every eligibility test with its result,
    the gaps with dated actions (incl. the paid-up capital gap measured against retained earnings in the plan);
  * Draft Prospectus (Word + PDF): a WORKING DRAFT for the issue manager in the order of the 33 items of Annexure-H of
    the BSEC (Public Offer of Equity Securities) Rules 2025, filled from verified figures and evidenced facts; every
    item the issuer or issue manager must supply is marked '[To be completed ...]' with what Annexure-H requires;
  * Roadshow Presentation (PowerPoint + PDF).
Output: <engagement>/7_Capital/. English only. The prospectus figures must be replaced by audited figures before filing.

    python scripts/capital/public_issue.py <engagement root> --facts <Deal_Facts.xlsx> [--as-of YYYY-MM-DD] [--no-pdf]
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
from design import CapitalDoc, MUTED  # noqa: E402
from pptx_kit import Deck  # noqa: E402

FAMILY = "public_issue"
BOARDS = [("ipo_fixed_price", "Main board, fixed price"), ("ipo_book_building", "Main board, book building"),
          ("qio_sme_platform", "SME platform (QIO)")]
ACTIONS = {
    "company_type": "Convert to a public limited company (special resolution, amended articles, RJSC filing) before the "
                    "application.",
    "paid_up_capital_bdt": "Raise pre-IPO paid-up capital to the minimum: a bonus issue from retained earnings and / or a "
                           "pre-IPO placement within the POES 2025 limits.",
    "offer_size_bdt": "Size the QIO at no less than the minimum (10% of paid-up capital incl. the offer, or the floor amount).",
    "post_issue_paid_up_bdt": "Set the offer size so that post-issue paid-up capital meets the board's minimum (and maximum).",
    "offer_pct_of_post_issue_capital": "Size the offer at no less than the minimum share of post-issue paid-up capital.",
    "panel_auditor": "Appoint a BSEC panel auditor for the base-year audit used in the prospectus.",
    "credit_rating": "Obtain or upgrade the entity rating from a BSEC-registered rating company before filing.",
    "audited_years": "Complete the audited statements required (last 3 / 5 years) with ICAB DVC.",
    "profitable_years": "Show profit from core business in the required years (no accumulated loss).",
    "years_in_operation": "Wait until the company has the required years of commercial operation.",
    "sponsor_holding_pct": "Keep sponsors' and directors' holding at no less than 30% after the issue.",
    "cib_clean": "Clear any CIB classification of the company, directors and 5% shareholders.",
    "shariah_compliant": "Only for a Shariah-based issuer: disclose the Shariah Supervisory Board.",
    "pie_size_tests_met": "Confirm the FRC public-interest-entity size tests (staff, assets, liabilities).",
}
TBC = "[To be completed by the issuer / issue manager: {}]"
# rules that apply only after listing (margin financing, exchange category): not pre-IPO gaps
POST_LISTING = {"listing_category", "trailing_pe", "eps_ttm_bdt"}


def relevant(c):
    """Core listing tests, plus company-law rules only when they fail."""
    field = (c.get("test") or "").split(" ")[0]
    if field in POST_LISTING or c.get("case"):
        return False
    if str(c.get("id", "")).startswith("law:"):
        return c["result"] == "FAIL"
    return c.get("kind", "eligibility") == "eligibility"


class IPO(Context):
    def __init__(self, root, facts_path, as_of):
        super().__init__(root, facts_path, as_of, FAMILY, "Plan", need="model5y")
        fb, F = self.fb, self.F
        self.nar = fb.equity_nar or {}
        self.hist = F.table("Historical_Financials")
        self.charts = company_charts(fb, self.hist, self.chart_dir)
        self.period = f"{fb.co_years[0]}-{fb.co_years[-1]}"
        self.shares = num((F.raw("Company", "shares_outstanding") or {}).get("value"))
        self.paid_up = num((F.raw("Company", "paid_up_capital") or {}).get("value"))
        self.board_status = {rid: self.routes.get(rid, {}).get("status", "not screened") for rid, _ in BOARDS}
        self.ready = any(s.startswith("ELIGIBLE") for s in self.board_status.values())

    def sec(self, sid):
        return (self.nar.get("sections") or {}).get(sid) or {}

    def paras(self, D, sid):
        for p in self.sec(sid).get("paragraphs") or []:
            D.body(self.fb.nar_text(p))
        for b in self.sec(sid).get("bullets") or []:
            lead, rest = split_lead(self.fb.nar_text(b))
            D.bullet(rest, lead + ":" if lead != "Highlight" else None)

    def tbc(self, D, what):
        D.body(TBC.format(what), italic=True, color=MUTED, size=9.5)

    def gaps(self):
        """[(test field, condition text, value shown, action, cite)] across the main-board fixed-price route."""
        out, seen = [], set()
        for rid, _ in BOARDS[:1] + BOARDS[2:]:
            r = self.routes.get(rid)
            if not r:
                continue
            for c in r["conditions"]:
                if c["result"] in ("FAIL", "MISSING") and relevant(c):
                    field = (c.get("test") or "").split(" ")[0]
                    action = ACTIONS.get(field, "Resolve before filing: " + clean_rule(c["text"], 120))
                    if action in seen:
                        continue
                    seen.add(action)
                    out.append((rid, field, clean_rule(c["text"], 160), c.get("value"), action, c.get("cite", "")))
        # gaps the rule base cannot test from the profile alone
        if self.profile.get("panel_auditor") is False:
            out.append(("ipo_fixed_price", "panel_auditor", "Latest financial statements audited by a BSEC panel auditor.",
                        "no", ACTIONS["panel_auditor"], "POES2025 r.4(1)(k)"))
        dirs = self.F.table("Directors")
        if dirs:
            ind = sum(1 for d in dirs if str(d.get("Independent (Y/N)") or "").upper().startswith("Y"))
            need = max(2, -(-len(dirs) // 5))
            if ind < need:
                out.append(("ipo_fixed_price", "independent_directors",
                            "Corporate Governance Code: at least 2 independent directors or one-fifth of the board, whichever "
                            "is higher, incl. at least one woman.", f"{ind} of {len(dirs)}",
                            "Appoint independent directors (BSEC consent on NRC recommendation) and form the audit and "
                            "nomination and remuneration committees.", "CGC2018 cond.1(2)"))
        return out

    def capital_gap(self):
        """Paid-up capital gap to the main-board minimum, against retained earnings in the plan (illustrative)."""
        fb = self.fb
        need = 300000000
        if not self.paid_up:
            return None
        gap = need - self.paid_up
        eq = fb.line("bs_equity")
        re_ = [e - self.paid_up for e in eq]
        yrs = [fb.co_open] + fb.co_years
        first = next((yrs[i] for i, r in enumerate(re_) if r >= gap), None)
        return {"need": fb.fig("ipo.need", need, "tkm", "POES 2025 r.4: pre-IPO paid-up capital at least Tk 30 crore"),
                "have": fb.fig("ipo.paid_up", self.paid_up, "tkm", "deal facts: Company.paid_up_capital"),
                "gap": fb.fig("ipo.gap", gap, "tkm", "minimum less current paid-up capital"),
                "re_open": fb.fig("ipo.re_open", re_[0], "tkm", "verified 5-year model: opening equity less paid-up capital"),
                "first": first}


# ====================================================================== readiness assessment
def readiness(C):
    fb, F = C.fb, C.F
    D = CapitalDoc(C.prof, FAMILY, "readiness", fb)
    D.cover_page(C.company, "IPO Readiness Assessment", "Can the company list, on which board, and what must change first?",
                 tiles=[(fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]} (plan)"),
                        (fb.short("ni_fy5"), f"profit {fb.tv['last_year'][1]} (plan)"),
                        ("Ready" if C.ready else "Not yet", "status today"),
                        (str(len(C.gaps())), "gaps to close")],
                 fields=[("Rules", "BSEC (Public Offer of Equity Securities) Rules 2025; QIO Rules 2022; Companies Act 1994"),
                         ("Basis", "Route screen on the company's profile (deal facts) and the verified 5-year model"),
                         ("Date", f"{C.as_of:%d %B %Y}")], status=D.cfg["confidentiality"], prepared_by=C.st)
    fb.allow_text(str(len(C.gaps())))
    D.toc()
    D.confidential_header(C.short, "IPO Readiness Assessment")
    D.section("r_summary")
    label = {"ELIGIBLE": "Ready", "ELIGIBLE, SUBJECT TO CONFIRMATIONS": "Ready, subject to confirmations",
             "CHECK DATA": "More information needed", "NOT ELIGIBLE": "Not yet eligible"}
    D.callout(("The company meets the tests for at least one board today." if C.ready else
               "The company does not yet meet the listing tests. Every gap below is curable, most of them within one to two "
               "financial years; the list of actions shows how."), "Verdict")
    D.grid(["Board and method", "Result today"], [[name, label.get(C.board_status[rid], C.board_status[rid])]
                                                  for rid, name in BOARDS], widths=[9, 8], left=(0, 1),
           caption="Result by board (fund-raising route screen)")
    cg = C.capital_gap()
    if cg:
        D.body(f"The largest gap is paid-up capital: the main board needs {cg['need']} before the IPO and the company has "
               f"{cg['have']}, a gap of {cg['gap']}. Retained earnings were {cg['re_open']} at the start of the plan"
               + (f"; on the plan's profits they would cover a bonus issue of that size from {cg['first']}"
                  if cg["first"] else "; they do not cover the gap within the plan, so new capital is needed")
               + " (illustrative: the actual route also depends on the share premium and any pre-IPO placement).")
    D.section("r_routes")
    D.body("Three listing routes are open in principle to a company like this one. The main board suits a company of its "
           "size once the capital and governance gaps are closed; the SME platform (QIO) is smaller and has its own caps.")
    rows = []
    for rid, name in BOARDS:
        r = C.routes.get(rid)
        if r:
            rows.append([name, label.get(r["status"], r["status"]), fb.allow_text(clean_rule(r.get("summary", ""), 200))])
    D.grid(["Route", "Result", "What it is"], rows, widths=[4, 3.6, 9.4], left=(0, 1, 2), size=8.5)
    D.section("r_tests")
    for rid, name in BOARDS:
        r = C.routes.get(rid)
        if not r:
            continue
        D.sub(name)
        rows = [[clean_rule(c["text"], 150), c["result"], fb.allow_text(str(c.get("value") or "")), c.get("cite", "")[:40]]
                for c in r["conditions"] if relevant(c)]
        for row in rows:
            fb.allow_text(row[0])
        t = D.grid(["Test", "Result", "Company", "Rule"], rows[:24], widths=[9, 1.8, 2.4, 3.8], left=(0, 1, 2, 3), size=7.5)
        from design import RATING_FILL, shade
        for i, row in enumerate(rows[:24]):
            fill = {"PASS": RATING_FILL["Low"], "FAIL": RATING_FILL["High"], "MISSING": RATING_FILL["Medium"],
                    "CONFIRM": "EEF3F6"}.get(row[1])
            if fill:
                shade(t.rows[i + 1].cells[1], fill)
    D.section("r_gaps")
    gl = C.gaps()
    D.grid(["#", "Gap", "Action", "Rule"], [[str(i + 1), g[2], g[4], g[5][:40]] for i, g in enumerate(gl)],
           widths=[0.8, 6.6, 6.6, 3.0], left=(0, 1, 2, 3), size=8, caption="Gaps and actions")
    for g in gl:
        fb.allow_text(g[2] + g[4])
    D.section("r_plan")
    D.term_sheet([("Company's timetable", F.get("Offer_IPO", "timetable")), ("Method considered", F.get("Offer_IPO", "method")),
                  ("Issue manager", F.get("Offer_IPO", "issue_manager")), ("Auditor", F.get("Offer_IPO", "auditor_ipo")),
                  ("Dividend policy", F.get("Offer_IPO", "dividend_policy"))], caption=None)
    for step in ("Board resolution approving the IPO, the offer size and method", "Appoint the issue manager, panel auditor, "
                 "registrar and underwriters", "Close the gaps above (conversion, capital, governance)",
                 "Base-year audit and valuation report", "Prepare and file the prospectus and the filing documents (Annexures "
                 "A, D, E, F)", "BSEC consent; publication of the prospectus; subscription", "Allotment and listing"):
        D.bullet(step)
    D.disclaimers(["capital_general", "ipo_draft"])
    D.signoff(("Prepared by (firm)", "Reviewed by (engagement partner)", "Company (director)"))
    return C.path("IPO_Readiness_Assessment"), D


# ====================================================================== draft prospectus
def prospectus(C):
    fb, F = C.fb, C.F
    D = CapitalDoc(C.prof, FAMILY, "draft_prospectus", fb)
    co = fb.co["company"]
    D.cover_page(C.company, "Draft Prospectus", "Initial public offering of ordinary shares",
                 tiles=[(fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]} (plan)"), (fb.tok("rev_cagr"), "growth a year"),
                        (fb.tok("ebitda_m_fy5"), "EBITDA margin, plan end"), (fb.tok("roe_fy5"), "return on equity")],
                 fields=[("Status", "WORKING DRAFT for the issue manager and auditors; not a prospectus; not for distribution"),
                         ("Method", F.get("Offer_IPO", "method")), ("Issue manager", F.get("Offer_IPO", "issue_manager")),
                         ("Rules", "BSEC (Public Offer of Equity Securities) Rules 2025, Annexure-H"),
                         ("Date", f"{C.as_of:%d %B %Y}")],
                 status="WORKING DRAFT  |  NOT FOR DISTRIBUTION", prepared_by=C.st)
    D.body("[BSEC-prescribed cover-page statements, the consent box and the risk statements in Bangla and English to be "
           "inserted by the issue manager.]", italic=True, color=MUTED, size=9)
    D.toc()
    D.disclaimers(C.fam["disclaimers"])
    D.confidential_header(C.short, "Draft Prospectus (working draft)")
    S = fb.co_scalar

    # (1)
    D.section("p01", new_page=True)
    D.callout(fb.nar_text(C.nar.get("headline")), "Summary")
    C.paras(D, "exec_summary")
    D.grid(["Tk million"] + fb.co_years, [["Revenue"] + fb.line_row("is_revenue", label="revenue"),
                                          ["EBITDA"] + fb.line_row("ebitda", label="EBITDA"),
                                          ["Profit after tax"] + fb.line_row("net_income", label="net income")],
           left=(0,), size=8.5, caption="Financial highlights (projection, Base case; audited history in item 31)")
    # (2) (3)
    D.section("p02")
    C.tbc(D, "the conditions of BSEC's consent letter, verbatim, once received")
    D.section("p03")
    C.tbc(D, "declarations of the directors (Annexure-D), the issue manager's due diligence certificate (Annexure-E) and the "
             "underwriters' certificates (Annexure-F)")
    # (4) (5) (6)
    D.section("p04")
    D.term_sheet([(lab, F.get("Company", k)) for k, lab in (
        ("legal_name", "Name"), ("legal_form", "Legal form"), ("incorporation", "Incorporation"),
        ("commencement", "Commercial operation"), ("registered_office", "Registered office"), ("factory", "Factory"),
        ("tin_bin", "e-TIN / BIN"), ("website", "Website"), ("auditor", "Auditor"), ("bankers", "Bankers"))], caption=None)
    D.section("p05")
    D.term_sheet([("Registered office", F.get("Company", "registered_office")), ("Plant", F.get("Company", "factory"))] +
                 [(r.get("Role"), r.get("Name")) for r in F.table("Advisers")], caption=None)
    D.section("p06")
    D.term_sheet([("Issue manager", F.get("Offer_IPO", "issue_manager")), ("Underwriters", F.get("Offer_IPO", "underwriters")),
                  ("Registrar to the issue", F.get("Offer_IPO", "registrar")), ("Auditor", F.get("Offer_IPO", "auditor_ipo")),
                  ("Valuer", F.get("Offer_IPO", "valuer"))], caption=None)
    # (7) (8)
    D.section("p07")
    D.body(fb.allow_text(f"Entity rating: {F.get('Company', 'credit_rating')}. The rating must be current at filing; a "
                         "premium issue under the fixed-price method needs at least single A."))
    D.section("p08")
    uw = next((c for c in C.routes.get("ipo_fixed_price", {}).get("conditions", []) if "underwrit" in c["text"].lower()), None)
    D.body(fb.allow_text(clean_rule(uw["text"]) if uw else "Underwriting per POES 2025."))
    C.tbc(D, "underwriters, amounts underwritten and the principal terms of the underwriting agreements")
    # (9)
    D.section("p09")
    D.term_sheet([("Authorised capital (Tk)", F.get("Company", "authorised_capital")),
                  ("Paid-up capital before the issue (Tk)", F.get("Company", "paid_up_capital")),
                  ("Face value per share (Tk)", F.get("Company", "face_value")),
                  ("Shares outstanding", F.get("Company", "shares_outstanding")),
                  ("Shares offered", F.get("Offer_IPO", "shares_offered")),
                  ("Post-issue paid-up capital (Tk)", F.get("Offer_IPO", "post_issue_capital"))], caption="Capital structure")
    sh = F.table("Shareholders")
    if sh:
        D.grid(["Shareholder", "Type", "Shares", "Holding"], [[r.get("Name"), r.get("Type"), money(fb, r.get("Shares")),
                                                               pctv(fb, r.get("Holding %"), 1)] for r in sh],
               widths=[6.5, 4, 3.3, 3.2], left=(0, 1), caption="Shareholding before the issue")
    ch_ = F.table("Capital_History")
    if ch_:
        D.grid(["Date", "Shares allotted", "Form", "Paid-up after (Tk)"],
               [[r.get("Date"), money(fb, r.get("Shares allotted")), r.get("Form"), money(fb, r.get("Paid-up after allotment (Tk)"))]
                for r in ch_], widths=[4, 4, 4, 5], left=(0, 2), caption="History of paid-up capital")
    # (10) (11)
    D.section("p10")
    for sid in ("business", "operations", "market"):
        if C.sec(sid).get("key_message"):
            D.callout(fb.nar_text(C.sec(sid)["key_message"]), sid.capitalize())
        C.paras(D, sid)
    D.term_sheet([("Products", F.get("Company", "products")), ("Capacity", F.get("Company", "capacity")),
                  ("Employees", F.get("Company", "employees")), ("Certifications", F.get("Company", "certifications"))],
                 caption=None)
    cs = F.table("Customers_Suppliers")
    if cs:
        D.grid(["Name", "Type", "Share", "Years"], [[r.get("Name"), r.get("Type"), pctv(fb, r.get("Share %")),
                                                     r.get("Years of relationship")] for r in cs],
               widths=[8, 3, 3, 3], left=(0, 1), caption="Customers and suppliers with a share of 10% or more")
    D.section("p11")
    pr = F.table("Property")
    if pr:
        D.grid(["Asset", "Location", "Size", "Ownership", "Encumbrance"],
               [[r.get("Asset"), r.get("Location"), r.get("Area / size"), r.get("Ownership"), r.get("Encumbrance")] for r in pr],
               widths=[3.6, 3.6, 3.2, 3, 3.6], left=(0, 1, 2, 3, 4))
    C.tbc(D, "title deeds, mutation and the plant and machinery schedule with ages and written-down values")
    # (12) (13)
    D.section("p12")
    if C.sec("strategy").get("key_message"):
        D.callout(fb.nar_text(C.sec("strategy")["key_message"]), "Plan of operation")
    C.paras(D, "strategy")
    D.grid(["Tk million"] + fb.co_years, [["Revenue"] + fb.line_row("is_revenue", label="revenue"),
                                          ["Operating cash flow"] + fb.line_row("cfo", label="operating cash flow"),
                                          ["Capital expenditure"] + fb.line_row("capex_all", label="capital expenditure"),
                                          ["Total debt"] + fb.line_row("debt_total", label="total debt")],
           left=(0,), size=8.5, caption="Plan of operation: projection (Base case)")
    D.section("p13")
    if C.sec("mdna").get("key_message"):
        D.callout(fb.nar_text(C.sec("mdna")["key_message"]), "Management's discussion")
    C.paras(D, "mdna")
    if C.hist:
        cols = ["Revenue (Tk)", "Gross profit (Tk)", "EBITDA (Tk)", "Profit after tax (Tk)", "Operating cash flow (Tk)"]
        D.grid(["Tk million"] + [str(r.get("Year")) for r in C.hist],
               [[c.replace(" (Tk)", "")] + [fb.allow_text(f"{(num(r.get(c)) or 0) / 1e6:,.1f}") for r in C.hist] for c in cols],
               left=(0,), size=8.5, caption="Results of operations: audited years (deal facts)")
    rev, eb, ni, eq, debt = (fb.line(n) for n in ("is_revenue", "ebitda", "net_income", "bs_equity", "debt_total"))
    D.grid(["Ratio"] + fb.co_years, [
        ["EBITDA margin"] + [fb.fig(f"r.ebm[{i}]", eb[i] / rev[i], "pct1", "verified 5-year model: EBITDA / revenue") for i in range(1, 6)],
        ["Net margin"] + [fb.fig(f"r.nm[{i}]", ni[i] / rev[i], "pct1", "verified 5-year model: net income / revenue") for i in range(1, 6)],
        ["Debt / equity (x)"] + [fb.fig(f"r.de[{i}]", debt[i] / eq[i], "x", "verified 5-year model: debt / equity") for i in range(1, 6)],
        ["DSCR (x)"] + fb.line_row("rt_dscr", fmt="x", label="DSCR")],
        left=(0,), size=8.5, caption="Key ratios, projection (Annexure-D ratios for the audited years to be added)")
    D.figure(C.charts["growth"], "Revenue and EBITDA: audited and projected", "audited statements; verified 5-year model")
    # (14)-(20)
    D.section("p14")
    for sheet, cols, keys, w in (("Directors", ["Director", "Position", "Experience", "Other directorships"],
                                  ["Name", "Position", "Experience", "Other directorships"], [4.4, 4, 5, 3.6]),
                                 ("Management", ["Officer", "Role", "Years", "Background"],
                                  ["Name", "Role", "Years of experience", "Background"], [4, 3.8, 1.6, 7.6])):
        rows = F.table(sheet)
        if rows:
            D.grid(cols, [[r.get(k) for k in keys] for r in rows], widths=w, left=tuple(range(len(cols))))
    C.tbc(D, "date of first appointment, term, education and the declaration that no director is a loan defaulter")
    D.section("p15")
    rp = F.table("Related_Parties")
    if rp:
        D.grid(["Party", "Relationship", "Transaction", "Amount (Tk)", "Year"],
               [[r.get("Party"), r.get("Relationship"), r.get("Transaction"), money(fb, r.get("Amount (Tk)")), r.get("Year")]
                for r in rp], widths=[4.4, 3.2, 3.6, 3, 2.8], left=(0, 1, 2, 4))
    else:
        C.tbc(D, "related-party transactions of the last five years")
    D.section("p16")
    ec = F.table("Exec_Compensation")
    if ec:
        D.grid(["Name and role", "Year", "Remuneration (Tk)", "Benefits"],
               [[r.get("Name and role"), r.get("Year"), money(fb, r.get("Remuneration (Tk)")), r.get("Benefits")] for r in ec],
               widths=[5.5, 2.5, 4, 5], left=(0, 1, 3))
    else:
        C.tbc(D, "remuneration of the top five officers and the directors")
    D.section("p17")
    C.tbc(D, "options granted to directors, officers and employees (state 'none' if none)")
    D.section("p18")
    C.tbc(D, "benefits, assets transferred or other transactions with directors and subscribers to the memorandum in the "
             "last five years")
    D.section("p19")
    lock = next((c for c in C.routes.get("ipo_fixed_price", {}).get("lock_in", [])), None)
    D.body(fb.allow_text("Lock-in: " + clean_rule(lock if isinstance(lock, str) else (lock or {}).get("text", "") or
                                                  "per POES 2025 (sponsors, directors and 10%+ holders)")))
    C.tbc(D, "the shareholding of each director and 5%+ holder before and after the issue, with lock-in periods")
    D.section("p20")
    if C.sec("management").get("key_message"):
        D.callout(fb.nar_text(C.sec("management")["key_message"]), "Governance")
    C.paras(D, "management")
    C.tbc(D, "the compliance report on the BSEC Corporate Governance Code and the auditor's certificate on it")
    # (21) valuation
    D.section("p21")
    D.body("The issue manager's valuation report and price justification under Annexure-H item 21 will set the offer price. "
           "The firm's supporting analysis, which the issue manager may use as one input, gives:")
    rows = [["Discounted cash flow", fb.fig("val.dcf", S("eq_dcf"), "m")], ["Capitalised cash flow", fb.fig("val.ccf", S("eq_ccf"), "m")],
            ["Market multiples (peer median EV / EBITDA " + fb.tok("mk_median") + ")", fb.fig("val.mkt", S("eq_mkt"), "m")],
            ["Indicated range (low - high)", f"{fb.fig('val.low', S('eq_low'), 'm')} - {fb.fig('val.high', S('eq_high'), 'm')}"]]
    if C.shares:
        nav = fb.line("bs_equity")[0] / C.shares
        rows.append([f"Net asset value per share before the issue ({fb.co_open}, Tk)",
                     fb.fig("ipo.nav_share", nav, "tk", "verified 5-year model: opening equity / shares outstanding")])
        if C.hist:
            pat = num(C.hist[-1].get("Profit after tax (Tk)"))
            if pat:
                rows.append([f"Earnings per share, {C.hist[-1].get('Year')} (Tk)",
                             fb.fig("ipo.eps", pat / C.shares, "tk", "deal facts: audited profit / shares outstanding")])
    D.grid(["Basis", "Tk million (unless stated)"], rows, widths=[11, 6], caption="Supporting analysis (Value module)")
    D.figure(C.charts["valuation"], "Equity value by method", "verified 5-year model; Value module")
    D.body(C.prof["disclaimers"]["valuation_support"], italic=True, size=9)
    D.section("p22")
    pr_ = next((r for r in C.routes.get("ipo_fixed_price", {}).get("conditions", []) if "expert" in r["text"].lower()), None)
    D.body(fb.allow_text(clean_rule(pr_["text"], 400) if pr_ else "Each party is responsible for its own certificates and "
                         "reports under POES 2025 r.5(4)."))
    D.section("p23")
    mc = F.table("Material_Contracts")
    if mc:
        D.grid(["Contract", "Counterparty", "Date", "Key terms"], [[r.get("Contract"), r.get("Counterparty"), r.get("Date"),
                                                                   r.get("Key terms")] for r in mc],
               widths=[4.4, 4, 2.4, 6.2], left=(0, 1, 2, 3))
    D.section("p24")
    lm = F.table("Legal_Matters")
    if lm:
        D.grid(["Matter", "Type", "Amount (Tk)", "Status", "Assessment"],
               [[r.get("Matter"), r.get("Type"), money(fb, r.get("Amount (Tk)")), r.get("Status"), r.get("Assessment")]
                for r in lm], widths=[4.5, 2.4, 2.6, 2.8, 4.7], left=(0, 1, 3, 4))
    C.tbc(D, "a statement on any case, fine or penalty against the company or its directors (including under the "
             "securities laws) in the last five years")
    # (25) risks
    D.section("p25")
    D.body("Annexure-H item 25 requires each risk with management's view. Risks identified in the equity story:")
    D.risk_matrix([{k: fb.nar_text(v) if isinstance(v, str) else v for k, v in r.items()} for r in C.nar.get("risks") or []],
                  caption="Risk factors and management's perception")
    C.tbc(D, "the remaining standard risk categories (interest rate, exchange rate, industry, market and technology, "
             "potential changes in government policy, history of non-operation, operational) with management's view")
    # (26)-(30)
    D.section("p26")
    D.term_sheet([("Method", F.get("Offer_IPO", "method")), ("Board", F.get("Offer_IPO", "board")),
                  ("Shares offered", F.get("Offer_IPO", "shares_offered")), ("Offer price", F.get("Offer_IPO", "offer_price")),
                  ("Amount", F.get("Offer_IPO", "amount")), ("Lock-in", F.get("Offer_IPO", "lock_in"))], caption=None)
    D.section("p27")
    up = F.table("Use_of_Proceeds")
    if up:
        D.grid(["Use", "Tk", "Timing"], [[r.get("Item"), money(fb, r.get("Amount (Tk)")), r.get("Timing")] for r in up],
               widths=[10, 3.5, 3.5], left=(0, 2), caption="Proposed use of proceeds (from the growth plan)")
    C.tbc(D, "the IPO use-of-proceeds schedule with the implementation timetable, as approved by the board")
    D.section("p28")
    ed = F.table("Existing_Debt")
    if ed:
        D.grid(["Lender", "Facility", "Outstanding (Tk)", "Rate", "Maturity"],
               [[r.get("Lender"), r.get("Facility"), money(fb, r.get("Outstanding (Tk)")), r.get("Rate"), r.get("Maturity")]
                for r in ed], widths=[4.6, 3, 3.4, 2.4, 3.6], left=(0, 1, 3, 4))
    D.body("Preference shares and debt securities outstanding: none (deal facts); to be confirmed by the issuer.")
    D.section("p29")
    D.body("The shares will be listed on the Dhaka Stock Exchange and the Chittagong Stock Exchange (main board) after "
           "BSEC consent and the exchanges' approval. [Exchange approvals to be added by the issue manager.]")
    D.section("p30")
    D.term_sheet([("Shares outstanding", F.get("Company", "shares_outstanding")), ("Face value (Tk)", F.get("Company", "face_value")),
                  ("Rights", "One vote per share; equal rights to dividends and to assets on winding up"),
                  ("Dividend policy", F.get("Offer_IPO", "dividend_policy"))], caption=None)
    # (31)-(33)
    D.section("p31")
    if C.hist:
        cols = ["Revenue (Tk)", "Profit after tax (Tk)", "Total assets (Tk)", "Total equity (Tk)", "Total debt (Tk)"]
        D.grid(["Tk million"] + [str(r.get("Year")) for r in C.hist],
               [[c.replace(" (Tk)", "")] + [fb.allow_text(f"{(num(r.get(c)) or 0) / 1e6:,.1f}") for r in C.hist] for c in cols],
               left=(0,), size=8.5, caption="Summary of audited statements (deal facts)")
    C.tbc(D, "the full audited financial statements (SE Rules 2020, IFRS as adopted), the auditor's report under Companies Act "
             "s.135(1) / Schedule III para 24(1), the CEO / CFO declaration, the comparative statements for five years and the "
             "Annexure-D ratios")
    D.section("p32")
    C.tbc(D, "the full credit rating report of the BSEC-registered rating company")
    D.section("p33")
    C.tbc(D, "the application procedure, investor categories, quotas and the subscription timetable per POES 2025")
    D.signoff(("Issuer (directors)", "Issue manager", "Prepared by (firm)"))
    D.section("annex_figures", new_page=True)
    D.figure_register(fb)
    return C.path("Draft_Prospectus"), D


def deck(C):
    from pptx.enum.shapes import MSO_SHAPE
    fb, F = C.fb, C.F
    D = Deck(C.prof, f"{C.short}  |  Roadshow presentation (draft)  |  {C.ccy}, {C.period}  |  {C.cfg['confidentiality']}")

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
    D.tb(s, 0.8, 1.75, 11.8, 1.3, "Initial public offering", 40, True, D.WHITE, D.HEAD)
    D.tb(s, 0.8, 2.9, 11.8, 0.6, "Roadshow presentation - working draft, not for distribution", 18, color=D.DARK_TEXT)
    D.tb(s, 0.8, 3.9, 11.6, 1.6, fb.nar_text(C.nar.get("headline")), 15, color=D.WHITE, italic=True)
    D.stamp_note(s, C.st, dark=True)
    s = D.new_slide("Investment highlights", kicker(fb.nar_text(C.sec("thesis").get("key_message", ""))))
    for i, b in enumerate((C.sec("thesis").get("bullets") or [])[:6]):
        t, body = split_lead(fb.nar_text(b))
        card(s, 0.6 + (i % 3) * 4.1, 1.7 + (i // 3) * 2.6, 3.9, 2.4, t, body)
    s = D.new_slide("Growth record and plan", kicker(fb.nar_text(C.sec("projections").get("key_message", ""))))
    pic(s, "growth", 0.5, 1.6, 6.3)
    pic(s, "margins", 6.9, 1.6, 5.9)
    for i, (v, lab) in enumerate(((fb.short("rev_fy5"), f"revenue {fb.tv['last_year'][1]}"), (fb.tok("rev_cagr"), "growth a year"),
                                  (fb.tok("ebitda_m_fy5"), "EBITDA margin"), (fb.tok("roe_fy5"), "return on equity"))):
        D.stat(s, 0.65 + i * 3.03, 5.55, 2.93, 1.2, v, lab, vsize=22)
    s = D.new_slide("Balance sheet and valuation perspective", "Supporting analysis; the issue manager sets the price")
    pic(s, "balance", 0.5, 1.6, 6.3)
    pic(s, "valuation", 6.9, 1.6, 5.9)
    s = D.new_slide("Readiness", "What must be done before filing")
    gl = C.gaps()
    D.table(s, 0.6, 1.6, 12.1, [["#", "Action"]] + [[str(i + 1), g[4]] for i, g in enumerate(gl[:8])], [0.6, 11.5],
            size=12, row_h=0.55, left_cols=(0, 1))
    risks = C.nar.get("risks") or []
    if risks:
        s = D.new_slide("Key risks and management's view", "")
        D.table(s, 0.6, 1.5, 12.1, [["Risk", "Rating", "Management's view"]] + [[fb.nar_text(r["risk"]), r.get("rating", ""),
                                                                               fb.nar_text(r.get("mitigant", ""))] for r in risks[:6]],
                [3.6, 1.3, 7.2], size=12, row_h=0.6, left_cols=(0, 1, 2))
    s = D.new_slide("Indicative timetable", None, dark=True)
    D.tb(s, 0.8, 1.8, 11.6, 3, fb.allow_text(F.get("Offer_IPO", "timetable")), 20, color=D.WHITE)
    D.stamp_note(s, C.st, dark=True)
    return D.save(C.path("IPO_Roadshow_Presentation", "pptx"))


def build(root, facts_path, as_of=None, pdf=True):
    C = IPO(root, facts_path, as_of)
    docs = []
    for name, fn in (("readiness", readiness), ("draft_prospectus", prospectus)):
        path, D = fn(C)
        docs.append((name, D.save(path), D))
    dk = deck(C)
    return C.finish(docs, [dk], narrative="equity", pdf=pdf,
                    route_note=None if C.ready else "readiness gaps are listed in the IPO readiness assessment",
                    extra={"ready": C.ready, "boards": C.board_status, "gaps": len(C.gaps())})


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
