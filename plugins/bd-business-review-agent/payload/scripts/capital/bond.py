"""Capital-raising suite, family 3: bond / sukuk (private placement or public issue).

From the verified capex appraisal, the financing-options study (scripts/capex/financing.py: the bond option, its debt
service and cover), the business-case narrative and the deal facts:
  * Information Memorandum (Word + PDF) in the order of Schedule B of the BSEC (Debt Securities) Rules 2021 (as amended
    2026): risk factors with management's view (the Schedule B 2(3) list), use of proceeds, features of the securities,
    debt service and cover, rights and obligations, the issuer, the project, rating / trustee / security, investor tax
    (ITA 2023 s.106), subscription procedure; figure-register annex;
  * Indicative Term Sheet (Word + PDF) and the Investor Presentation (PowerPoint + PDF).
Output: <engagement>/7_Capital/. English only. The IM is a draft for the arranger, trustee and BSEC.

    python scripts/capital/bond.py <engagement root> --facts <Deal_Facts.xlsx> [--option "<financing option name>"]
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
import json
import os
import sys

from pptx.util import Inches

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import ROOT, Context, kicker, money, num, pctv, report  # noqa: E402
from design import CapitalDoc  # noqa: E402
from pptx_kit import Deck  # noqa: E402
import charts  # noqa: E402

FAMILY = "bond"
DEBT_RULES = os.path.join(ROOT, "config", "bsec-debt-rules.json")
RISKS = [("Interest rate risks", ("rate", "interest")), ("Foreign exchange risks", ("taka", "exchange", "fx", "currency")),
         ("Non-repayment risks", ("repay", "cover", "dscr")), ("Prepayment, call or refunding risks", ("prepay", "call", "refinanc")),
         ("Security risks", ("security", "collateral")), ("Liquidity risks", ("liquidity", "working capital")),
         ("Management risks", ("management",)), ("Operational risks", ("ramp", "operation", "supply", "breakdown")),
         ("Business risks", ("price", "customer", "demand")), ("Industry risks", ("competit", "capacity", "industry")),
         ("Market and technology-related risks", ("market", "technology")),
         ("Risks related to government regulations", ("permit", "regulat", "clearance")),
         ("Risks related to changes in global or national policies", ("policy", "tariff", "tax"))]
OBLIGATIONS = {
    "The issuer": "Pay coupon and principal on time; keep the security perfected and insured; give the trustee audited and "
                  "half-yearly statements and surveillance ratings; use the proceeds only as stated; report to BSEC and the "
                  "trustee as the Debt Securities Rules require.",
    "The trustee": "Act for all bondholders; monitor covenants, security and use of proceeds; call meetings of bondholders; "
                   "enforce the security on an event of default; report to BSEC.",
    "The arranger / issue manager": "Prepare the IM with due diligence; obtain BSEC consent; manage subscription and "
                                    "allotment; for a public issue, sign the due-diligence certificate.",
    "The investors": "Pay for the bonds on allotment; receive coupon and principal net of tax at source; act through the "
                     "trustee; vote at bondholder meetings on matters reserved to them.",
}


class Bond(Context):
    def __init__(self, root, facts_path, as_of, option=None):
        super().__init__(root, facts_path, as_of, FAMILY, "Plan", need="capex")
        fb = self.fb
        if not fb.fin:
            raise SystemExit("[Capital] no financing-options hand-off: run scripts/capex/financing.py first")
        opts = [o for o in fb.fin["options"] if o["type"] != "bank_loan"]
        self.o = next((o for o in opts if o["name"] == option), None) or \
            next((o for o in opts if o.get("eligible")), None) or opts[0]
        self.rules = json.load(open(DEBT_RULES, encoding="utf-8"))
        self.nar = fb.nar or {}
        self.charts = charts.all_charts(fb.meta, self.nar, self.chart_dir)
        m = fb.meta
        self.period = f"FY{m['first_fy']}-FY{m['first_fy'] + m['nc'] + m['N'] - 1}"
        self.is_sukuk = "sukuk" in self.o["type"]
        self.word = "profit rate" if self.is_sukuk else "coupon"

    def headline(self):
        """The bond's own key message (the business case speaks of a term loan)."""
        o, fb = self.o, self.fb
        return (f"{self.company} offers {self.f('amount', o['amount'], 'tkm')} of {o['label'].lower()} at a "
                f"{self.f('rate', o['rate'], 'pct2')} {self.word} to finance {fb.meta.get('project')}; project cash flow covers "
                f"debt service on the issue at least {self.f('dscr_min', o['dscr_min'], 'x')} in every repayment year of the "
                f"Base case{self.security_clause()}.")

    def security_clause(self):
        sec = str((self.F.raw("Offer_Bond", "security") or {}).get("value") or "").lower()
        if not sec:
            return ""
        return "; the bonds are unsecured" if "unsecur" in sec else "; the bonds are secured (see the term sheet)"

    def f(self, key, v, fmt, src=None):
        return self.fb.fig(f"bond.{key}", v, fmt, src or f"financing options: {self.o['name']}, {key}")

    def terms(self):
        o, F, fb = self.o, self.F, self.fb
        nc = fb.meta["nc"]
        g = lambda k, d=None: F.get("Offer_Bond", k, d)  # noqa: E731
        rows = [("Issuer", self.company),
                ("Instrument", g("bond_type", o["label"])), ("Offer", g("offer_type", o["label"])),
                ("Issue size", self.f("amount", o["amount"], "tkm")),
                ("Face value per bond", money(fb, (F.raw("Offer_Bond", "face_value_unit") or {}).get("value"))
                 if F.has("Offer_Bond", "face_value_unit") else Facts_TBC()),
                (self.word.capitalize(), self.f("rate", o["rate"], "pct2") + (" a year, fixed" if not self.is_sukuk else " a year")),
                ("Coupon frequency", g("coupon_frequency")),
                ("Tenor", self.f("tenor_total", o["tenor"] + nc, "int", "financing option tenor + construction years") +
                 " years from issue"),
                ("Grace before first principal", self.f("grace_total", o["grace"] + nc, "int",
                                                        "financing option grace + construction years") + " years"),
                ("Redemption", o["repay"].replace("_", " ").capitalize() + (f"; final payment {fb.allow_text('FY' + str(o['repaid_fy']))}"
                                                               if o.get("repaid_fy") else "")),
                ("Security", g("security")), ("Call / put / conversion", g("call_put")),
                ("Credit rating", g("rating_bond")), ("Trustee", g("trustee")), ("Arranger / issue manager", g("arranger")),
                ("Listing", g("listing")), ("Target investors", g("investors")),
                ("Purpose", f"To finance {fb.meta.get('project') or 'the project'}"),
                ("Governing law", "Laws of Bangladesh; BSEC (Debt Securities) Rules 2021 as amended; trust deed")]
        for _, v in rows:
            fb.allow_text(v)
        return rows


def Facts_TBC():
    return "to be confirmed"


# ====================================================================== information memorandum
def im(C):
    fb, F, o, nar, meta = C.fb, C.F, C.o, C.nar, C.fb.meta
    D = CapitalDoc(C.prof, FAMILY, "info_memorandum", fb)
    title = D.spec["title"]
    D.cover_page(C.company, title, f"{o['label']}: {C.f('amount', o['amount'], 'tkm')} to finance {meta.get('project')}",
                 tiles=[(C.f("amount.short", o["amount"], "short"), "issue size"), (C.f("rate", o["rate"], "pct2"), C.word),
                        (C.f("tenor_total", o["tenor"] + meta["nc"], "int", "financing option tenor + construction years")
                         + " years", "tenor"), (C.f("dscr_min", o["dscr_min"], "x"), "minimum debt cover")],
                 fields=[("Issuer", C.company), ("Trustee", F.get("Offer_Bond", "trustee")),
                         ("Arranger", F.get("Offer_Bond", "arranger")), ("Rating", F.get("Offer_Bond", "rating_bond")),
                         ("Date", f"{C.as_of:%d %B %Y}")],
                 status=f"Draft for the arranger, trustee and BSEC  |  {D.cfg['confidentiality']}",
                 prepared_by="If you have any query about this document, you may consult the issuer, the arranger and the "
                             "trustee.  " + C.st)
    D.toc()
    D.disclaimers(C.fam["disclaimers"])
    D.confidential_header(C.short, title)

    D.section("offer_summary", new_page=True)
    D.callout(fb.allow_text(C.headline()), "The issuer and the purpose")
    D.term_sheet(C.terms(), caption="The offer at a glance")

    D.section("risks")
    D.body("Schedule B 2(3) of the BSEC (Debt Securities) Rules 2021 requires each risk below with management's own view of "
           "it. The text comes from the business case where it addresses the risk; items still to be written by management "
           "are marked.", italic=True, size=9)
    nrisks = nar.get("risks") or []
    for name, words in RISKS:
        hits = [r for r in nrisks if any(w in (r["risk"] + " " + r.get("assessment", "")).lower() for w in words)]
        D.sub(name)
        if hits:
            for r in hits:
                a_ = fb.nar_text(r.get('assessment', '')).rstrip('.')
                D.bullet(f"{a_}. Management's view: {fb.nar_text(r.get('mitigant', ''))}.",
                         fb.nar_text(r["risk"]) + ":")
        elif name.startswith("Non-repayment"):
            D.body(f"Minimum debt service cover on this issue is {C.f('dscr_min', o['dscr_min'], 'x')} (average "
                   f"{C.f('dscr_avg', o['dscr_avg'], 'x')}) in the Base case; cover falls to 1.00x if selling prices fall "
                   f"{fb.tok('be_price_dscr')}. Management's view: price clauses with the main customers protect cover.")
        elif name.startswith("Interest rate"):
            D.body(f"The {C.word} is fixed at {C.f('rate', o['rate'], 'pct2')}, so the issuer bears no rate risk on the issue; "
                   "investors bear the market-value risk if rates rise. Management's view: a fixed rate suits a project with "
                   "stable cash flows.")
        elif name.startswith("Prepayment"):
            D.body(f"{F.get('Offer_Bond', 'call_put')}. Management's view: to be provided by the issuer.")
        elif name.startswith("Security"):
            D.body(f"{F.get('Offer_Bond', 'security')}. Management's view: to be provided by the issuer.")
        else:
            D.body("Management's view: to be provided by the issuer.", italic=True)

    D.section("use_of_proceeds")
    B = meta["metrics"]["Base"]
    D.grid(["Package", "Tk million"], [[p["name"], fb.fig(f"pkg.{i}.total", p["total"], "m", f"verified appraisal: package "
                                                                                             f"{p['name']} incl. duty")]
                                       for i, p in enumerate(meta["packages"])] +
           [["Capital cost", fb.fig("cf.capex", B["gross_capex"], "m")]],
           widths=[13, 4], total_rows=(len(meta["packages"]),), caption="Capital cost of the project")
    D.body(f"The issue of {C.f('amount', o['amount'], 'tkm')} funds part of the capital cost; the sponsors fund "
           f"{C.f('equity_needed', o['equity_needed'], 'tkm')} including interest during construction and issue costs. "
           "Proceeds not yet spent are held in deposits with the trustee's oversight.")
    D.figure(C.charts["capex"], "Capital cost by package", "verified capex appraisal")

    D.section("features")
    D.grid(["Feature", "Terms"], [
        ["Instrument", F.get("Offer_Bond", "bond_type", o["label"])],
        ["Issue size", C.f("amount", o["amount"], "tkm")],
        [f"{C.word.capitalize()} and yield", f"{C.f('rate', o['rate'], 'pct2')}; yield to maturity at par equals the {C.word}"],
        ["All-in cost to the issuer (before tax)", C.f("all_in", o["all_in_pre_tax"], "pct2")],
        ["Upfront issue costs", C.f("upfront", o["upfront"], "tkm") + " incl. BSEC application and consent fees"],
        ["Total interest over the life", C.f("total_interest", o["total_interest"], "tkm")],
        ["Transferability", F.get("Offer_Bond", "listing")],
        ["Call / put / conversion", F.get("Offer_Bond", "call_put")]], widths=[5.5, 11.5], left=(0, 1),
        caption="Features of the securities")

    D.section("repayment")
    rows = [r for r in o["rows"] if r["interest"] or r["principal"] or r["draw"]]
    D.grid(["FY", "Opening", "Interest", "Principal", "Closing"],
           [[fb.allow_text(f"FY{r['fy']}"), C.f(f"row{r['fy']}.open", r["opening"] + r["draw"], "m"),
             C.f(f"row{r['fy']}.int", r["interest"], "m"), C.f(f"row{r['fy']}.prin", r["principal"], "m"),
             C.f(f"row{r['fy']}.close", r["closing"], "m")] for r in rows],
           widths=[2.6, 3.6, 3.6, 3.6, 3.6], caption="Debt service on the issue (Tk million)")
    D.body(f"Project cash flow covers debt service on the issue at least {C.f('dscr_min', o['dscr_min'], 'x')} in every "
           f"repayment year (average {C.f('dscr_avg', o['dscr_avg'], 'x')}). In the Downside case of the project appraisal "
           f"the minimum cover on the term-loan structure is {fb.tok('down_dscr_min')}.")
    D.figure(C.charts["dscr"], "Project debt service cover by year (appraisal financing)", "verified capex appraisal")
    D.figure(C.charts["tornado"], "What moves the project result", "verified capex appraisal")

    D.section("rights")
    for who, text in OBLIGATIONS.items():
        D.sub(who)
        D.body(text + " (Final wording per the trust deed under Schedule C.)")

    D.section("issuer")
    D.body(fb.allow_text(F.get("Company", "business")))
    D.term_sheet([(lab, F.get("Company", k)) for k, lab in (
        ("legal_form", "Legal form"), ("incorporation", "Incorporation"), ("registered_office", "Registered office"),
        ("factory", "Factory"), ("authorised_capital", "Authorised capital (Tk)"), ("paid_up_capital", "Paid-up capital (Tk)"),
        ("credit_rating", "Entity rating"), ("auditor", "Auditor"), ("bankers", "Bankers"), ("group", "Group"))],
        caption="Issuer profile (deal facts)")
    sh = F.table("Shareholders")
    if sh:
        D.grid(["Shareholder", "Type", "Shares", "Holding"], [[r.get("Name"), r.get("Type"), money(fb, r.get("Shares")),
                                                               pctv(fb, r.get("Holding %"), 1)] for r in sh],
               widths=[6.5, 4, 3.3, 3.2], left=(0, 1), caption="Capital structure")
    dr = F.table("Directors")
    if dr:
        D.grid(["Director", "Position", "Experience"], [[r.get("Name"), r.get("Position"), r.get("Experience")] for r in dr],
               widths=[5, 4.5, 7.5], left=(0, 1, 2), caption="Management and directors")
    sec_rows = F.table("Security")
    if sec_rows:
        D.grid(["Asset", "Charge", "Forced sale value (Tk)", "Ranking"],
               [[r.get("Asset"), r.get("Charge"), money(fb, r.get("Forced sale value (Tk)")), r.get("Ranking")] for r in sec_rows],
               widths=[7, 3.4, 3.6, 3], left=(0, 1, 3), caption="Encumbered assets (security for this issue)")
    ed = F.table("Existing_Debt")
    if ed:
        D.grid(["Lender", "Facility", "Outstanding (Tk)", "Maturity", "Security"],
               [[r.get("Lender"), r.get("Facility"), money(fb, r.get("Outstanding (Tk)")), r.get("Maturity"), r.get("Security")]
                for r in ed], widths=[4, 3, 3, 2.5, 4.5], left=(0, 1, 3, 4), caption="Existing liabilities")
    D.body("Securities issued previously: none (deal facts); to be confirmed by the issuer.")

    D.section("project")
    for sid in ("project", "market", "commercial"):
        sec = fb.section(sid)
        if sec.get("key_message"):
            D.callout(fb.nar_text(sec["key_message"]), sid.capitalize())
        for p in sec.get("paragraphs") or []:
            D.body(fb.nar_text(p))
    D.figure(C.charts["rev_ebitda"], "Project revenue and EBITDA", "verified capex appraisal")

    D.section("rating_trustee")
    ai = {c["id"]: c for c in C.rules["all_issues"]["conditions"]}
    D.term_sheet([("Issue rating", F.get("Offer_Bond", "rating_bond")),
                  ("Rating rule", ai.get("min_rating", {}).get("text", "")),
                  ("Surveillance", ai.get("rated", {}).get("text", "")),
                  ("Trustee", F.get("Offer_Bond", "trustee")),
                  ("Trustee rule", C.rules["trustee"]["independence"]),
                  ("Security", F.get("Offer_Bond", "security"))], caption="Rating, trustee and security (DSR 2021 rule 3(1))")

    D.section("tax")
    tx = C.rules["investor_tax"]["tds_s106"]
    D.body(f"The issuer deducts tax at source from each {C.word} payment under section 106 of the Income Tax Act 2023: "
           f"{fb.fig('tax.company', tx['company'], 'pct0', 'BSEC debt rules / tax table BD-WHT-INT-SECURITIES')} for company "
           f"investors and {fb.fig('tax.other', tx['other'], 'pct0', 'BSEC debt rules / tax table BD-WHT-INT-SECURITIES')} "
           "for others, and deposits it with the government. Investors set the tax deducted against their own tax.")

    D.section("subscription")
    pr = C.rules["private_offer"]
    pub = C.routes.get("bond_public_issue", {})
    D.body(fb.allow_text(f"Private placement: subscription within {pr['subscription_days'][0]} to {pr['subscription_days'][1]} "
                         f"days after the IM is published; {pr['underwriting']}; {pr['issue_manager_note']}."))
    D.body(f"Public issue: not open to this issuer at present ({pub.get('status', 'not screened')}); it needs a public "
           "limited company with statements audited by a BSEC panel auditor.")
    D.signoff(("Issuer (authorised director)", "Arranger", "Prepared by (firm)"))
    D.section("annex_figures", new_page=True)
    D.figure_register(fb)
    return C.path("Bond_Information_Memorandum"), D


def term_sheet(C):
    D = CapitalDoc(C.prof, FAMILY, "bond_term_sheet", C.fb)
    D.cover_page(C.company, "Indicative Term Sheet", C.o["label"],
                 fields=[("Status", "Indicative; subject to BSEC consent, rating and documentation"),
                         ("Date", f"{C.as_of:%d %B %Y}")], status=D.cfg["confidentiality"], prepared_by=C.st)
    D.confidential_header(C.short, "Indicative Term Sheet (Bond)")
    D.section("terms")
    D.term_sheet(C.terms() + [("Covenants", C.F.get("Offer_BankLoan", "covenants")),
                              ("Events of default", "Non-payment; covenant breach not cured within 30 days; cross-default; "
                                                    "insolvency; security impaired; change of control without consent")],
                 caption=None)
    C.fb.allow_text("30")
    D.disclaimers(["capital_general", "bond_im"])
    D.signoff(("Issuer (authorised director)", "Arranger", "Prepared by (firm)"))
    return C.path("Bond_Term_Sheet"), D


def deck(C):
    fb, o = C.fb, C.o
    D = Deck(C.prof, f"{C.short}  |  Investor presentation  |  {C.ccy}, {C.period}  |  {C.cfg['confidentiality']}")

    def pic(s, key, x, y, w):
        s.shapes.add_picture(C.charts[key], Inches(x), Inches(y), width=Inches(w))

    s = D.new_slide(None, dark=True)
    D.tb(s, 0.8, 1.2, 11.5, 0.5, C.company.upper(), 14, True, D.DARK_TEXT)
    D.tb(s, 0.8, 1.75, 11.8, 1.3, o["label"], 40, True, D.WHITE, D.HEAD)
    D.tb(s, 0.8, 2.9, 11.8, 0.6, f"to finance {fb.meta.get('project')}", 20, color=D.DARK_TEXT)
    D.tb(s, 0.8, 3.9, 11.6, 1.6, C.headline(), 15, color=D.WHITE, italic=True)
    D.stamp_note(s, C.st, dark=True)

    s = D.new_slide("The offer", "Key terms")
    for i, (v, lab) in enumerate(((C.f("amount.short", o["amount"], "short"), "issue size"), (C.f("rate", o["rate"], "pct2"), C.word),
                                  (C.f("tenor_total", o["tenor"] + fb.meta["nc"], "int") + " years", "tenor"),
                                  (C.f("dscr_min", o["dscr_min"], "x"), "minimum debt cover"))):
        D.stat(s, 0.6 + i * 3.05, 1.6, 2.95, 1.25, v, lab, vsize=26)
    keep = ("Offer", "Redemption", "Security", "Credit rating", "Trustee", "Listing", "Target investors")
    D.table(s, 0.6, 3.1, 12.1, [["Term", "Proposed"]] + [[k, str(v)] for k, v in C.terms() if k in keep], [3.0, 9.1],
            size=11, row_h=0.45, left_cols=(0, 1))

    s = D.new_slide("The issuer and the project", kicker(fb.nar_text(fb.section("company").get("key_message", ""))))
    pic(s, "capex", 0.5, 1.6, 6.3)
    D.tb(s, 7.1, 1.7, 5.6, 4.6, "\n\n".join(fb.nar_text(p) for p in (fb.section("project").get("paragraphs") or [])[:2]), 12)

    s = D.new_slide("Cash flow and cover", f"Debt service covered at least {C.f('dscr_min', o['dscr_min'], 'x')} every year")
    pic(s, "rev_ebitda", 0.5, 1.6, 6.3)
    pic(s, "dscr", 6.9, 1.6, 5.9)
    for i, (v, lab) in enumerate(((C.f("dscr_avg", o["dscr_avg"], "x"), "average cover on the issue"),
                                  (fb.tok("be_price_dscr"), "price fall to 1.00x cover"),
                                  (fb.tok("be_volume_dscr"), "volume fall to 1.00x cover"),
                                  (fb.tok("llcr"), "loan-life cover (appraisal)"))):
        D.stat(s, 0.65 + i * 3.03, 5.55, 2.93, 1.2, v, lab, vsize=22)

    s = D.new_slide("Security and protection for bondholders", "Rating, trustee, security and covenants")
    D.table(s, 0.6, 1.6, 12.1, [["Protection", "Detail"], ["Security", C.F.get("Offer_Bond", "security")],
                                ["Rating", C.F.get("Offer_Bond", "rating_bond")], ["Trustee", C.F.get("Offer_Bond", "trustee")],
                                ["Covenants", C.F.get("Offer_BankLoan", "covenants")],
                                ["Tax at source", f"{fb.fig('tax.company', C.rules['investor_tax']['tds_s106']['company'], 'pct0')} "
                                                  f"company investors; {fb.fig('tax.other', C.rules['investor_tax']['tds_s106']['other'], 'pct0')} others"]],
            [2.6, 9.5], size=12, row_h=0.6, left_cols=(0, 1))

    risks = C.nar.get("risks") or []
    if risks:
        s = D.new_slide("Key risks and management's view", "")
        D.table(s, 0.6, 1.5, 12.1, [["Risk", "Rating", "Management's view"]] + [[fb.nar_text(r["risk"]), r.get("rating", ""),
                                                                               fb.nar_text(r.get("mitigant", ""))] for r in risks[:6]],
                [3.6, 1.3, 7.2], size=12, row_h=0.6, left_cols=(0, 1, 2))

    s = D.new_slide("Subscription", None, dark=True)
    pr = C.rules["private_offer"]
    D.tb(s, 0.8, 1.8, 11.6, 3, fb.allow_text(f"Private placement to {C.F.get('Offer_Bond', 'investors').lower()}. Subscription "
                                             f"within {pr['subscription_days'][0]}-{pr['subscription_days'][1]} days of the IM; "
                                             f"contact {C.F.get('Offer_Bond', 'arranger')}."), 20, color=D.WHITE)
    D.stamp_note(s, C.st, dark=True)
    return D.save(C.path("Bond_Investor_Presentation", "pptx"))


def build(root, facts_path, as_of=None, option=None, pdf=True):
    C = Bond(root, facts_path, as_of, option)
    docs = []
    for name, fn in (("info_memorandum", im), ("bond_term_sheet", term_sheet)):
        path, D = fn(C)
        docs.append((name, D.save(path), D))
    dk = deck(C)
    return C.finish(docs, [dk], narrative="business_case", pdf=pdf, extra={"option": C.o["name"]})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--option")
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    return report(build(a.root, a.facts, a.as_of, a.option, not a.no_pdf))


if __name__ == "__main__":
    sys.exit(main())
