#!/usr/bin/env python3
"""
Fund-raising routes: which ways of raising money a Bangladeshi company qualifies for, and what each needs.

    python scripts/fundraise/routes.py --make-template <Fundraising_Profile.xlsx>
    python scripts/fundraise/routes.py <engagement root> --input <Fundraising_Profile.xlsx> [--as-of YYYY-MM-DD]
    python scripts/fundraise/routes.py --audit            # rules file: sources, PRIMARY vs SECONDARY, gaps

Rules come from config/bd-fundraising-rules.json (equity, other debt, foreign money, corporate / banking law and tax;
every rule cites its source text and is PRIMARY when read from the Gazette / BSEC / Bangladesh Bank / bdlaws text,
SECONDARY when only from a professional summary) and config/bsec-debt-rules.json (bonds and sukuk). Each route's
conditions are tested against the client's profile:

    PASS      the profile meets the test
    FAIL      it does not -> the route is NOT ELIGIBLE (the reason and the rule are shown)
    MISSING   the profile lacks the figure -> CHECK DATA
    CONFIRM   a condition with no numeric test (e.g. "board approval") -> the firm confirms it

The workbook (3_Plan/<eng>_Fundraising_Routes.xlsx) lists every route with its status, the failed and open
conditions, approvals, lock-ins, costs and timeline, the source of each rule, and the gaps in the rules file. The
hand-off (_handoff/fundraising_routes.json) feeds the business case, the bond pack and investor materials. This is
a screening aid for the firm: legal eligibility is confirmed by the client's lawyers and the regulator.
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

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (SCRIPTS, os.path.join(SCRIPTS, "qa"), os.path.join(SCRIPTS, "report"), os.path.join(SCRIPTS, "model5y")):
    sys.path.insert(0, p)
import brlib  # noqa: E402

RULES_PATH = os.path.join(ROOT, "config", "bd-fundraising-rules.json")
DEBT_RULES_PATH = os.path.join(ROOT, "config", "bsec-debt-rules.json")
RATING_ORDER = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-",
                "CCC+", "CCC", "CCC-", "CC", "C", "D"]

# profile fields: (field, description, kind, example)
PROFILE = [
    ("company_name", "Company name", "text", ""),
    ("company_type", "Company type: private_ltd / public_ltd / listed / opc", "text", "private_ltd"),
    ("sector", "Sector (e.g. manufacturing, rmg, pharmaceuticals, power, bank, nbfi, insurance, services)", "text", ""),
    ("location", "Location: bida / beza (both now the Invest Bangladesh Authority, 2026) / bepza / hi_tech_park", "text", "bida"),
    ("is_industrial", "Industrial enterprise (yes / no)", "bool", ""),
    ("is_exporter", "Exporter (yes / no)", "bool", ""),
    ("cmsme_category", "CMSME category if any: cottage / micro / small / medium / none", "text", "none"),
    ("years_in_operation", "Years of commercial operation", "num", ""),
    ("audited_years", "Years of audited financial statements available", "num", ""),
    ("profitable_years", "Number of the last years with a net profit (after tax)", "num", ""),
    ("panel_auditor", "Latest statements audited by a BSEC panel auditor (yes / no)", "bool", ""),
    ("paid_up_capital_bdt", "Paid-up capital now, Tk", "num", ""),
    ("post_issue_paid_up_bdt", "Paid-up capital after the proposed issue, Tk", "num", ""),
    ("shareholders_equity_bdt", "Shareholders' equity excluding revaluation reserve, Tk", "num", ""),
    ("net_asset_value_bdt", "Net asset value, Tk", "num", ""),
    ("total_debt_bdt", "Existing total debt incl. redeemable preference shares, Tk", "num", ""),
    ("total_tangible_assets_bdt", "Total tangible assets, Tk", "num", ""),
    ("total_bank_exposure_bdt", "Total funded + non-funded bank exposure, Tk", "num", ""),
    ("credit_rating", "Credit rating (local long-term scale, e.g. A+, BBB)", "text", ""),
    ("cib_clean", "Company, directors, sponsors and CEO unclassified in CIB (yes / no)", "bool", ""),
    ("wilful_defaulter", "Company or a director declared a wilful defaulter (yes / no)", "bool", "no"),
    ("members_count", "Number of shareholders (members)", "num", ""),
    ("directors_count", "Number of directors", "num", ""),
    ("sponsor_holding_pct", "Sponsors' and directors' shareholding, % (e.g. 0.45)", "pct", ""),
    ("foreign_ownership_pct", "Foreign shareholding, % (e.g. 0.30)", "pct", ""),
    ("amount_bdt", "Amount to raise, Tk", "num", ""),
    ("amount_usd", "Amount to raise in foreign currency, USD (foreign routes)", "num", ""),
    ("offer_size_bdt", "Proposed public offer size, Tk (IPO / QIO)", "num", ""),
    ("offer_pct_of_post_issue_capital", "Public offer as % of post-issue paid-up capital", "pct", ""),
    ("tenor_months", "Debt tenor, months", "num", ""),
    ("loan_tenor_months", "Foreign loan tenor, months", "num", ""),
    ("all_in_cost_pct", "Foreign loan all-in cost, % a year", "pct", ""),
    ("debt_equity_ratio", "Debt / equity after the raise", "num", ""),
    ("green_project", "Project qualifies as green / sustainable (yes / no)", "bool", "no"),
    ("renewable_power_share", "Share of the plant's power from renewables, % (green refinance)", "pct", ""),
    ("loan_to_cost_ratio", "Loan as % of project cost", "pct", ""),
    ("current_ratio", "Current ratio (current assets / current liabilities)", "num", ""),
    ("credit_rating_bb_grade", "Bangladesh Bank rating grade mapped from the rating (1 best .. 6)", "num", ""),
    ("prior_reschedulings", "Number of times a loan has been rescheduled", "num", "0"),
    ("overdue_export_proceeds", "Export proceeds overdue beyond the repatriation period (yes / no)", "bool", "no"),
    ("application_date", "Date of the application (YYYY-MM-DD), for time-limited schemes", "text", ""),
    ("annual_turnover_bdt", "Annual turnover (revenue), Tk", "num", ""),
    ("shariah_compliant", "Business and the instrument are Shariah-compliant (yes / no)", "bool", ""),
    ("short_term_rating", "Short-term credit rating of the issue on the CRC scale (ST-1 best .. ST-6), for CP / short-term debt", "text", ""),
    ("sme_foundation_recognised", "Issuer recognised as an SME by the SME Foundation, or holds its NOC (yes / no) -- unlocks DSR SME relaxations", "bool", ""),
    ("proceeds_to_related_parties", "Any part of the bond / sukuk proceeds will be lent to, or used to buy shares of, a parent, subsidiary, associate or sister concern (yes / no)", "bool", ""),
    ("prior_issue_funds_used_pct", "Share of funds from the issuer's previous capital issue already used, % (public bond test: >= 90%)", "pct", ""),
    ("shariah_board_appointed", "A Shari'ah Supervisory Board meeting the Sukuk Rules (>= 5 members, >= 3 Shari'ah advisors) is appointed for the issue (yes / no)", "bool", ""),
    ("sukuk_assets_identified", "Identified, cash-generating assets / receivables can be transferred to an SPV at fair value (sukuk or ABS) (yes / no)", "bool", ""),
    ("external_reviewer_appointed", "An external reviewer is appointed for a green / social / sustainability / sustainability-linked bond (yes / no)", "bool", ""),
    ("sustainability_kpis_defined", "KPIs and sustainability performance targets with a timeline are defined (sustainability-linked bond) (yes / no)", "bool", ""),
    ("conversion_shares_pct_of_paid_up", "Ordinary shares to be issued on conversion / exchange as % of pre-issue paid-up capital (convertible bond test <= 60%)", "pct", ""),
    ("credit_rating_grade_bb", "Bangladesh Bank rating grade (1 best to 6) mapped from the ECAI rating under the BB Risk Based Capital Adequacy guidelines", "num", ""),
    ("oei_amount_pct_net_assets", "Proposed overseas equity investment as a fraction of net assets in the latest audited FS", "pct", ""),
    ("oei_amount_pct_avg_export", "Proposed overseas equity investment as a fraction of average annual export earnings of the last 5 years", "pct", ""),
    ("oei_destination_restricted", "True if the investment country is under UN / EU / OFAC sanctions, FATF counter-measures or has no diplomatic relations with Bangladesh", "bool", ""),
    ("investor_post_issue_holding_pct", "Investor's stake in a listed company after the deal, % (takeover rules: 10% offer test)", "pct", ""),
    ("lender_bank_under_resolution", "The lending bank is under resolution by Bangladesh Bank (yes / no)", "bool", "no"),
    ("camels_rating", "Bank issuers only: CAMELS composite rating (1 best .. 5)", "num", ""),
    ("pending_suits_vs_govt_bb_bank", "Borrower has a pending suit against the Government, Bangladesh Bank or the lending bank (yes / no)", "bool", "no"),
    ("export_policy_priority_sector", "Product is in a priority / diversification sector of Export Policy 2024-27 chapter 6 (yes / no)", "bool", ""),
    ("ict_activity_eligible", "Business is an eligible ICT / software / IT-enabled service activity under SFD 04/2026 (yes / no)", "bool", ""),
    ("fund_diversion_or_fraud", "A loan of the borrower involved fund diversion, forgery or fraud (yes / no)", "bool", "no"),
    ("listing_category", "Listed company's DSE category: A / B / N / Z / G", "text", ""),
    ("pie_size_tests_met", "FRC public-interest-entity size tests met (2 of: 50+ staff, assets > Tk 30 crore, liabilities > Tk 10 crore), count 0-3", "num", ""),
    ("trailing_pe", "Listed share's trailing price / earnings ratio", "num", ""),
    ("eps_ttm_bdt", "Listed company's trailing 12-month EPS, Tk", "num", ""),
    ("purpose", "Purpose of the funds (free text)", "text", ""),
]
KIND = {f: k for f, _, k, _ in PROFILE}


# ------------------------------------------------------------------------------------------------------------ values
def parse(v, kind):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if kind == "bool":
        s = str(v).strip().lower()
        return True if s in ("yes", "y", "true", "1") else False if s in ("no", "n", "false", "0") else None
    if kind in ("num", "pct"):
        if isinstance(v, (int, float)):
            x = float(v)
        else:
            s = str(v).replace(",", "").replace("Tk", "").strip()
            pct = s.endswith("%")
            try:
                x = float(s.rstrip("%"))
            except ValueError:
                return None
            if pct:
                x /= 100
        return x / 100 if kind == "pct" and x > 1 else x
    return str(v).strip()


def derived(p):
    """Ratios a rule may test that the firm should not have to type."""
    p = dict(p)
    for alias, f in (("equity_bdt", "shareholders_equity_bdt"), ("npat_positive_years", "profitable_years"),
                     ("credit_rating_grade_bb", "credit_rating_bb_grade"), ("credit_rating_bb_grade", "credit_rating_grade_bb")):
        if p.get(alias) is None and p.get(f) is not None:
            p[alias] = p[f]
    if p.get("debt_equity_ratio") is None and p.get("total_debt_bdt") is not None and p.get("shareholders_equity_bdt"):
        p["debt_equity_ratio"] = (p["total_debt_bdt"] + (p.get("amount_bdt") or 0)) / p["shareholders_equity_bdt"]
    if p.get("company_type") == "listed":
        p.setdefault("listed", True)
    debt, tang, amt = p.get("total_debt_bdt"), p.get("total_tangible_assets_bdt"), p.get("amount_bdt") or 0
    if debt is not None and tang:
        p.setdefault("debt_to_tangible_assets_after", (debt + amt) / (tang + amt))
    if p.get("offer_pct_of_post_issue_capital") is None and p.get("offer_size_bdt") and p.get("post_issue_paid_up_bdt"):
        p["offer_pct_of_post_issue_capital"] = p["offer_size_bdt"] / p["post_issue_paid_up_bdt"]
    return p


def rating_rank(r):
    """'AA-', 'AA- (Stable)', 'LT-A+' -> position in RATING_ORDER (0 = best), or None."""
    core = str(r or "").upper().replace(" ", "").split("(")[0]
    for pre in ("LT-", "LT"):
        if core.startswith(pre) and core[len(pre):] in RATING_ORDER:
            core = core[len(pre):]
    return RATING_ORDER.index(core) if core in RATING_ORDER else None


def test(cond, p):
    """-> (result, client value as text)."""
    t = cond.get("test")
    if not t:
        return "CONFIRM", ""
    f, op, val = t.get("field"), t.get("op"), t.get("value")
    v = p.get(f)
    if v is None:
        return "MISSING", ""
    if KIND.get(f) == "pct" and isinstance(val, (int, float)) and val > 1:
        val = val / 100.0          # a rule written as 100 or 3.0 (per cent) against a profile fraction
    shown = f"{v:,.4g}" if isinstance(v, float) and abs(v) < 10 else (f"{v:,.0f}" if isinstance(v, float) else str(v))
    if isinstance(val, str) and len(val) == 10 and val[4] == "-" and op in (">=", ">", "<=", "<"):
        a, b = str(v)[:10], val          # ISO dates compare as text
        ok = {">=": a >= b, ">": a > b, "<=": a <= b, "<": a < b}[op]
        return ("PASS" if ok else "FAIL"), str(v)
    try:
        if op == "rating>=" or (f == "credit_rating" and op in (">=", ">")):
            a, b = rating_rank(v), rating_rank(val)
            if a is None or b is None:
                return "MISSING", shown
            ok = a <= b
        elif op == ">=":
            ok = float(v) >= float(val)
        elif op == ">":
            ok = float(v) > float(val)
        elif op == "<=":
            ok = float(v) <= float(val)
        elif op == "<":
            ok = float(v) < float(val)
        elif op in ("==", "="):
            ok = (v == val) if not isinstance(val, str) else str(v).lower() == val.lower()
        elif op == "!=":
            ok = (v != val) if not isinstance(val, str) else str(v).lower() != val.lower()
        elif op == "in":
            ok = str(v).lower() in [str(x).lower() for x in val]
        elif op == "not in":
            ok = str(v).lower() not in [str(x).lower() for x in val]
        elif op == "between":
            ok = float(val[0]) <= float(v) <= float(val[1])
        else:
            return "CONFIRM", shown
    except (TypeError, ValueError):
        return "MISSING", shown
    return ("PASS" if ok else "FAIL"), shown


def test_text(t):
    if not t:
        return ""
    v = t.get("value")
    if isinstance(v, float) and v < 1 and t.get("op") != "rating>=":
        v = f"{v:.0%}"
    elif isinstance(v, (int, float)) and abs(v) >= 1000:
        v = f"{v:,.0f}"
    op = "rating>=" if t.get("field") == "credit_rating" and t.get("op") == ">=" else t.get("op")
    return f"{t.get('field')} {op} {v}"


def dedupe(items):
    seen, out = set(), []
    for a in items:
        k = (str(a.get("who")).lower(), str(a.get("what"))[:60].lower()) if isinstance(a, dict) else str(a)
        if k not in seen:
            seen.add(k)
            out.append(a)
    return out


def apply_kind(c, res, shown):
    """Rule kinds (key "kind"; default eligibility):
         eligibility  must pass
         exclusion    the route is ruled out when the test is TRUE (reserved sector, trading business)
         caution      TRUE -> the firm confirms (e.g. a low-priority sector), never an automatic FAIL
         approval     an extra approval is needed when the test result equals "approval_if" (default FAIL);
                      the route stays open and the approval is listed
       A rule with "case" applies to one sub-case of the route (a goods type, a parent loan): it is shown with its
       result but does not decide the route's status."""
    k = c.get("kind", "eligibility")
    if res in ("MISSING", "CONFIRM"):
        return res, shown
    if k == "exclusion":
        return ("FAIL" if res == "PASS" else "PASS"), shown
    if k == "caution":
        return ("CONFIRM" if res == "PASS" else "PASS"), shown
    if k == "approval":
        return ("APPROVAL" if res == c.get("approval_if", "FAIL") else "PASS"), shown
    return res, shown


# ------------------------------------------------------------------------------------------------------------ rules
def load_rules(path=RULES_PATH, debt_path=DEBT_RULES_PATH):
    R = json.load(open(path, encoding="utf-8"))
    routes = dict(R.get("routes", {}))
    for rid, r in debt_routes(json.load(open(debt_path, encoding="utf-8"))).items():
        routes.setdefault(rid, r)
    R["routes"] = routes
    return R


def debt_routes(D):
    """Bonds and sukuk from bsec-debt-rules.json (read from the Gazette text) in the routes shape."""
    src = "BSEC-DSR-2021"
    allc = []
    for c in D["all_issues"]["conditions"]:
        tst = None
        if c["id"] == "min_rating":
            tst = {"field": "credit_rating", "op": "rating>=", "value": D["all_issues"]["min_rating_long"]}
        elif c["id"] == "cib_clean":
            tst = {"field": "cib_clean", "op": "==", "value": True}
        allc.append({"id": c["id"], "text": c["text"], "test": tst, "cite": f"{src} r.{c['rule']}", "status": "PRIMARY"})
    pub = D["public_issue"]
    pubc = allc + [
        {"id": "public_ltd", "text": "issuer is a public limited company", "test": {"field": "company_type", "op": "in",
         "value": ["public_ltd", "listed"]}, "cite": f"{src} r.{pub['rule']}", "status": "PRIMARY"},
        {"id": "min_equity", "text": pub["min_equity_note"], "test": {"field": "shareholders_equity_bdt", "op": ">=",
         "value": pub["min_equity_bdt"]}, "cite": f"{src} r.{pub['rule']}", "status": "PRIMARY"},
        {"id": "debt_cap", "text": pub["debt_note"], "test": {"field": "debt_to_tangible_assets_after", "op": "<=",
         "value": pub["max_debt_to_tangible_assets"]}, "cite": f"{src} r.{pub['rule']}", "status": "PRIMARY"},
        {"id": "pub_rating", "text": f"public issue rated at least {pub['min_rating_long']} (SME {pub['min_rating_sme_long']})",
         "test": {"field": "credit_rating", "op": "rating>=", "value": pub["min_rating_long"]}, "cite": f"{src} r.{pub['rule']}",
         "status": "PRIMARY"},
        {"id": "panel_auditor", "text": pub["panel_auditor"], "test": {"field": "panel_auditor", "op": "==", "value": True},
         "cite": f"{src} r.{pub['rule']}", "status": "PRIMARY"}]
    appr = [{"who": "Board of directors", "what": "approve the issue", "cite": f"{src} r.3(1)(g)"},
            {"who": "BSEC-registered credit rating company", "what": "rate the issue; surveillance until redemption", "cite": f"{src} r.3(1)(b)"},
            {"who": "BSEC-registered trustee", "what": "trust deed; due diligence certificate", "cite": f"{src} r.3(1)(d)"},
            {"who": "BSEC", "what": "consent to the issue", "cite": f"{src} r.4"}]
    fee = [{"item": "BSEC application fee", "value": D["all_issues"].get("application_fee_bdt"), "basis": "Tk", "cite": src},
           {"item": "BSEC consent fee", "value": D["all_issues"].get("consent_fee"), "basis": "of issue size (sustainable "
            f"{D['all_issues'].get('consent_fee_sustainable')})", "cite": src}]
    po = D["private_offer"]
    return {
        "bond_private_offer": {"name": "Bond / sukuk, private offer", "area": "debt", "summary":
                               "Debt securities offered to eligible / institutional investors under the Debt Securities Rules",
                               "eligibility": allc, "approvals": appr, "costs": fee,
                               "timeline": f"subscription {po['subscription_days'][0]}-{po['subscription_days'][1]} days after consent",
                               "notes": [po["issue_manager_note"], po["underwriting"]], "sources_from": "config/bsec-debt-rules.json"},
        "bond_public_issue": {"name": "Bond, public issue", "area": "debt", "summary": "Debt securities offered to the public, listed",
                              "eligibility": pubc, "approvals": appr + [{"who": "Stock exchange", "what": "listing", "cite": src}],
                              "costs": fee + [{"item": "Issue management fee (cap)", "value": pub["issue_management_fee_max"],
                                               "basis": "of issue size", "cite": src},
                                              {"item": "Underwriting fee (cap)", "value": pub["underwriting_fee_max"],
                                               "basis": "of underwritten amount", "cite": src}],
                              "timeline": f"subscription {pub['subscription_working_days'][0]}-{pub['subscription_working_days'][1]} working days",
                              "notes": [f"cancelled if more than {pub['cancel_if_undersubscribed_over']:.0%} undersubscribed"],
                              "sources_from": "config/bsec-debt-rules.json"}}


def audit(R):
    """Counts and problems: rules without a citation, citations to unknown sources, SECONDARY share."""
    srcs = set(R.get("sources", {}))
    n = sec = 0
    problems = []
    items = [(rid, c) for rid, r in R["routes"].items() for c in r.get("eligibility", [])]
    items += [("general", g) for g in R.get("general_rules", [])] + [("corporate", g) for g in R.get("corporate_rules", [])]
    for rid, c in items:
        n += 1
        if c.get("status") != "PRIMARY":
            sec += 1
        cite = str(c.get("cite") or "")
        if not cite:
            problems.append(f"{rid}/{c.get('id')}: no citation")
        elif not any(cite.startswith(s) for s in srcs | {"BSEC-DSR-2021"}):
            problems.append(f"{rid}/{c.get('id')}: cites unknown source '{cite[:40]}'")
    return {"rules": n, "secondary": sec, "routes": len(R["routes"]), "sources": len(srcs), "problems": problems,
            "gaps": len(R.get("gaps", [])), "questions": len(R.get("regulator_questions", [])),
            "watch": len(R.get("watch_list", []))}


# ------------------------------------------------------------------------------------------------------------ evaluate
def evaluate(profile, R):
    p = derived(profile)
    out = []
    corp = R.get("corporate_rules", [])
    for rid, r in R["routes"].items():
        conds = list(r.get("eligibility", []))
        fam = set(r.get("family") or []) | {rid}
        conds += [dict(c, id=f"law:{c['id']}") for c in corp if fam & set(c.get("applies_to_routes") or [])]
        rows, extra = [], []
        for c in conds:
            res, shown = apply_kind(c, *test(c, p))
            if res == "APPROVAL":
                extra.append({"who": c.get("approval") or "regulator", "what": c.get("text"), "cite": c.get("cite")})
            rows.append({"id": c.get("id"), "text": c.get("text"), "test": test_text(c.get("test")), "value": shown,
                         "result": res, "kind": c.get("kind", "eligibility"), "case": c.get("case"),
                         "cite": c.get("cite"), "status": c.get("status", "PRIMARY")})
        core = [x for x in rows if not x["case"]]
        fails = [x for x in core if x["result"] == "FAIL"]
        miss = [x for x in core if x["result"] == "MISSING"]
        conf = [x for x in core if x["result"] == "CONFIRM"]
        status = ("NOT ELIGIBLE" if fails else "CHECK DATA" if miss else "ELIGIBLE, SUBJECT TO CONFIRMATIONS" if conf
                  else "ELIGIBLE")
        out.append({"route": rid, "name": r.get("name", rid), "area": r.get("area", ""), "summary": r.get("summary", ""),
                    "status": status, "fails": len(fails), "missing": len(miss), "confirm": len(conf),
                    "secondary": sum(1 for x in rows if x["status"] != "PRIMARY"), "conditions": rows,
                    "approvals": dedupe(r.get("approvals", []) + extra), "costs": r.get("costs", []),
                    "cases": sorted({x["case"] for x in rows if x["case"]}),
                    "lock_in": r.get("lock_in", []), "limits": r.get("limits", []) + r.get("investor_limits", []),
                    "repatriation": r.get("repatriation", []), "timeline": r.get("timeline", ""),
                    "tenor": r.get("tenor", ""), "notes": r.get("notes", [])})
    order = {"ELIGIBLE": 0, "ELIGIBLE, SUBJECT TO CONFIRMATIONS": 1, "CHECK DATA": 2, "NOT ELIGIBLE": 3}
    out.sort(key=lambda x: (order[x["status"]], x["fails"], x["missing"]))
    return out


# ------------------------------------------------------------------------------------------------------------ io
def make_template(path):
    from xl import header_band, setup_sheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Profile"
    setup_sheet(ws, "Fund-raising profile", "Fill column D; leave blank what is not known (the route shows CHECK DATA)", "",
                widths={"A": 2, "B": 34, "C": 70, "D": 22})
    header_band(ws, 5, ["Field", "What to enter", "Value"])
    for i, (f, d, _, ex) in enumerate(PROFILE):
        ws.cell(6 + i, 2, f)
        ws.cell(6 + i, 3, d)
        ws.cell(6 + i, 4, ex or None)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_profile(path):
    if path.lower().endswith(".json"):
        raw = json.load(open(path, encoding="utf-8"))
    else:
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb["Profile"] if "Profile" in wb.sheetnames else wb.active
        raw = {}
        for r in ws.iter_rows(min_row=1, values_only=True):
            if len(r) >= 4 and r[1] in KIND:
                raw[r[1]] = r[3]
    return {f: parse(raw.get(f), KIND[f]) for f in KIND if parse(raw.get(f), KIND[f]) is not None}


def build(root, input_path, as_of=None, rules_path=RULES_PATH):
    as_of = as_of or dt.date.today().isoformat()
    R = load_rules(rules_path)
    prof = read_profile(input_path)
    res = evaluate(prof, R)
    eng = os.path.basename(os.path.normpath(root))
    path = write_xlsx(root, eng, prof, res, R, as_of)
    hand = {"module": "Plan", "tool": "fundraising_routes", "engagement": eng, "as_of": as_of, "profile": prof,
            "regulator_questions": R.get("regulator_questions", []), "watch_list": R.get("watch_list", []),
            "rules_verified_on": R.get("_meta", {}).get("verified_on"), "workbook": os.path.basename(path),
            "routes": [{k: v for k, v in r.items()} for r in res],
            "eligible": [r["name"] for r in res if r["status"].startswith("ELIGIBLE")]}
    os.makedirs(os.path.join(root, "_handoff"), exist_ok=True)
    json.dump(hand, open(os.path.join(root, "_handoff", "fundraising_routes.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": "Plan", "version": "1.0", "step": "fundraising_routes",
                                 "inputs": [os.path.basename(input_path), "config/bd-fundraising-rules.json",
                                            "config/bsec-debt-rules.json"],
                                 "outputs": [os.path.relpath(path, root)], "as_of": as_of})
    return path, hand


def write_xlsx(root, eng, prof, res, R, as_of):
    from stamp import stamp
    from xl import MUTED, font, header_band, setup_sheet
    from openpyxl.styles import Alignment, PatternFill
    fills = {"ELIGIBLE": "D9EAD3", "ELIGIBLE, SUBJECT TO CONFIRMATIONS": "E2F0D9", "CHECK DATA": "FFF2CC",
             "NOT ELIGIBLE": "F4CCCC", "PASS": "D9EAD3", "FAIL": "F4CCCC", "MISSING": "FFF2CC", "CONFIRM": "DDEBF7", "APPROVAL": "FCE4D6"}
    wrap = Alignment(wrap_text=True, vertical="top")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Routes"
    st = stamp("Plan", eng, as_of, ["Fund-raising routes"])
    setup_sheet(ws, "Fund-raising routes: eligibility screen", st, prof.get("company_name") or "",
                widths={"A": 2, "B": 34, "C": 12, "D": 30, "E": 10, "F": 10, "G": 10, "H": 60})
    header_band(ws, 5, ["Route", "Area", "Status", "Failed", "Missing data", "To confirm", "Why not / what is open"], height=30)
    for i, r in enumerate(res):
        rr = 6 + i
        why = "; ".join(f"{x['text'][:70]} ({x['cite']})" for x in r["conditions"] if x["result"] == "FAIL")[:600] or \
            "; ".join(f"needs {x['test'].split(' ')[0]}" for x in r["conditions"] if x["result"] == "MISSING")[:600]
        nc = 5 + sum(len(x["conditions"]) for x in res)          # last row of the Conditions tab
        cnt = lambda res_: (f"=COUNTIFS(Conditions!$B$6:$B${nc},$B{rr},Conditions!$F$6:$F${nc},\"{res_}\","  # noqa: E731
                            f"Conditions!$I$6:$I${nc},\"\")")
        status_f = (f'=IF(E{rr}>0,"NOT ELIGIBLE",IF(F{rr}>0,"CHECK DATA",IF(G{rr}>0,'
                    f'"ELIGIBLE, SUBJECT TO CONFIRMATIONS","ELIGIBLE")))')
        for j, v in enumerate([r["name"], r["area"], status_f, cnt("FAIL"), cnt("MISSING"), cnt("CONFIRM"), why]):
            c = ws.cell(rr, 2 + j, v)
            c.alignment = wrap
            c.font = font(size=9, bold=j == 2)
        ws.cell(rr, 4).fill = PatternFill("solid", fgColor=fills[r["status"]])
    n = 7 + len(res)
    ws.cell(n, 2, "Screening aid for the firm: eligibility is confirmed with the client's lawyers, the issue manager and the "
                  "regulator. Rules: config/bd-fundraising-rules.json (verified on "
                  f"{R.get('_meta', {}).get('verified_on', '?')}) and config/bsec-debt-rules.json.").font = font(MUTED, italic=True, size=9)
    # conditions
    w2 = wb.create_sheet("Conditions")
    setup_sheet(w2, "Every condition tested", st, prof.get("company_name") or "",
                widths={"A": 2, "B": 26, "C": 58, "D": 30, "E": 16, "F": 11, "G": 30, "H": 11})
    header_band(w2, 5, ["Route", "Condition (sub-case)", "Test", "Client value", "Result", "Source", "Basis", "Sub-case"],
                height=24)
    k = 6
    for r in res:
        for x in r["conditions"]:
            txt = f"[{x['case']}] {x['text']}" if x["case"] else x["text"]
            for j, v in enumerate([r["name"], txt, x["test"], x["value"], x["result"], x["cite"], x["status"], x["case"] or None]):
                c = w2.cell(k, 2 + j, v)
                c.alignment = wrap
                c.font = font(size=9)
            w2.cell(k, 6).fill = PatternFill("solid", fgColor=fills[x["result"]])
            k += 1
    # approvals, costs, timelines
    w3 = wb.create_sheet("Approvals and costs")
    setup_sheet(w3, "Approvals, lock-ins, costs and timeline by route", st, prof.get("company_name") or "",
                widths={"A": 2, "B": 26, "C": 16, "D": 40, "E": 50, "F": 30})
    header_band(w3, 5, ["Route", "Kind", "Who / item", "What / value", "Source"], height=24)
    k = 6
    for r in res:
        lines = [("Approval", a.get("who"), a.get("what"), a.get("cite")) for a in r["approvals"]]
        lines += [("Cost", c.get("item"), f"{c.get('value')} {c.get('basis', '')}".strip(), c.get("cite")) for c in r["costs"]]
        for key, label in (("lock_in", "Lock-in"), ("limits", "Limit"), ("repatriation", "Repatriation"), ("notes", "Note")):
            for x in r[key]:
                lines.append((label, x.get("item") or x.get("who") or "", x.get("text") or x.get("what") or "", x.get("cite"))
                             if isinstance(x, dict) else (label, "", str(x), ""))
        if r["timeline"]:
            lines.append(("Timeline", "", r["timeline"], ""))
        if r["tenor"]:
            lines.append(("Tenor", "", r["tenor"], ""))
        for ln in lines:
            for j, v in enumerate([r["name"], *ln]):
                c = w3.cell(k, 2 + j, v)
                c.alignment = wrap
                c.font = font(size=9)
            k += 1
    # sources and gaps
    w4 = wb.create_sheet("Sources")
    setup_sheet(w4, "Sources of the rules", st, "", widths={"A": 2, "B": 22, "C": 70, "D": 14, "E": 12, "F": 60})
    header_band(w4, 5, ["ID", "Title", "Date", "Kind", "URL"])
    for i, (sid, s) in enumerate(sorted(R.get("sources", {}).items())):
        for j, v in enumerate([sid, s.get("title"), s.get("date"), s.get("kind"), s.get("url")]):
            w4.cell(6 + i, 2 + j, v).font = font(size=9)
    g0 = 8 + len(R.get("sources", {}))
    w4.cell(g0, 2, "Gaps in the rules file (not yet read from a primary text)").font = font(bold=True)
    for i, g in enumerate(R.get("gaps", [])):
        w4.cell(g0 + 1 + i, 2, g).font = font(size=9)
    # open points: what to ask the regulators, drafts to watch, confirmed absence of a rule
    w5 = wb.create_sheet("Open points")
    setup_sheet(w5, "Open points in the law", "Ask the regulator before relying on these; drafts are not in force", "",
                widths={"A": 2, "B": 22, "C": 110})
    header_band(w5, 5, ["Kind / to", "Question or point"])
    k = 6
    for q in R.get("regulator_questions", []):
        w5.cell(k, 2, f"Ask {q.get('to')}").font = font(size=9, bold=True)
        c = w5.cell(k, 3, q.get("question"))
        c.font, c.alignment = font(size=9), wrap
        k += 1
    for g in R.get("watch_list", []):
        w5.cell(k, 2, "Draft to watch").font = font(size=9, bold=True)
        c = w5.cell(k, 3, g)
        c.font, c.alignment = font(size=9), wrap
        k += 1
    for d in R.get("manual_downloads", []):
        w5.cell(k, 2, "Download by hand").font = font(size=9, bold=True)
        c = w5.cell(k, 3, f"{d.get('what')} -- {d.get('where')}")
        c.font, c.alignment = font(size=9), wrap
        k += 1
    for n in R.get("no_rule_exists", []):
        w5.cell(k, 2, "No rule exists").font = font(size=9, bold=True)
        c = w5.cell(k, 3, n.get("finding"))
        c.font, c.alignment = font(size=9), wrap
        k += 1
    out_dir = os.path.join(root, brlib.MODULE_DIRS["Plan"])
    os.makedirs(out_dir, exist_ok=True)
    return brlib.safe_save(wb.save, os.path.join(out_dir, f"{eng}_Fundraising_Routes.xlsx"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?")
    ap.add_argument("--input")
    ap.add_argument("--make-template")
    ap.add_argument("--as-of")
    ap.add_argument("--audit", action="store_true")
    a = ap.parse_args(argv)
    if a.make_template:
        print("[Plan] Fund-raising profile template:", make_template(a.make_template))
        return 0
    if a.audit:
        R = load_rules()
        au = audit(R)
        print(f"[Plan] Fund-raising rules: {au['routes']} routes, {au['rules']} rules from {au['sources']} sources; "
              f"{au['secondary']} SECONDARY; {au['gaps']} research gaps; {au['questions']} regulator questions; "
              f"{au['watch']} drafts to watch")
        for p in au["problems"]:
            print("  PROBLEM", p)
        return 1 if au["problems"] else 0
    if not (a.root and a.input):
        ap.error("give <engagement root> --input <profile>")
    path, out = build(a.root, a.input, a.as_of)
    print("[Plan] Fund-raising routes:", path)
    for r in out["routes"]:
        print(f"  {r['name'][:44]:44s} {r['status']:36s} fail {r['fails']} missing {r['missing']} confirm {r['confirm']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
