"""Reporting module (5): financing options memo and draft bond information memorandum (Reporting from Plan).

    python scripts/report/bond_pack.py <engagement root> [--option "<option name>"] [--as-of YYYY-MM-DD] [--no-pdf]

Reads only hand-offs: _handoff/financing_options.json (scripts/capex/financing.py), _handoff/capex_appraisal.json
(verified) and, if present, the business case narrative (_work/business_case_narrative.json) for the issuer and risk
text. Writes to 3_Plan/ (with PDFs when desktop Office is available):
  <eng>_Financing_Options_Memo_<CCY>.docx    the options compared, the recommendation, BSEC eligibility and process
  <eng>_Bond_IM_Draft_<CCY>.docx             draft information memorandum in the order of BSEC Schedule B for the
                                             chosen bond / sukuk option (default: the cheapest eligible one); every part
                                             the agent cannot fill from verified data is marked [to be completed]
English only. Rules: config/bsec-debt-rules.json.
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

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "bizcase")):
    sys.path.insert(0, p)
import brlib  # noqa: E402
import charts  # noqa: E402
from docx_pro import ProDoc  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

TBC = "[to be completed by the issuer / issue manager]"
RISKS = [("interest rate risks", ("rate", "interest")), ("foreign exchange risks with risk mitigation policy", ("taka", "exchange", "fx", "currency")),
         ("non-repayment risks", ("repay", "cover", "dscr")), ("prepayment, call or refunding risks", ("prepay", "call", "refinanc")),
         ("security risks", ("security", "collateral")), ("liquidity risks", ("liquidity", "working capital")),
         ("management risks", ("management",)), ("operational risks", ("ramp", "operation", "supply", "breakdown")),
         ("business risks", ("price", "customer", "demand")), ("industry risks", ("competit", "capacity", "industry")),
         ("market and technology-related risks", ("market", "technology")),
         ("risks related to potential or existing government regulations", ("permit", "regulat", "clearance")),
         ("risk related to potential changes in global or national policies", ("policy", "tariff", "tax"))]


def tk(v):
    return "n/a" if v is None else f"Tk {v:,.0f}"


def mn(v):
    return "–" if v is None or abs(v) < 0.05e6 else f"{v / 1e6:,.1f}"


def pct(v, d=2):
    return "n/a" if v is None else f"{v:.{d}%}"


def build(root, option=None, as_of=None, pdf=True):
    fo = json.load(open(os.path.join(root, "_handoff", "financing_options.json"), encoding="utf-8"))
    meta = json.load(open(os.path.join(root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    rules = json.load(open(os.path.join(ROOT, "config", "bsec-debt-rules.json"), encoding="utf-8"))
    nar_p = os.path.join(root, "_work", "business_case_narrative.json")
    nar = json.load(open(nar_p, encoding="utf-8")) if os.path.exists(nar_p) else {}
    prof = firm_profile()
    as_of = as_of or dt.date.today().isoformat()
    eng, ccy = meta["engagement"], meta["currency"]
    company = nar.get("company") or meta.get("client_name") or ""
    project = nar.get("title") or meta.get("project") or ""
    opts = fo["options"]
    elig = sorted([o for o in opts if o["eligible"]], key=lambda o: o["effective_after_tax"])
    best = elig[0] if elig else None
    bank = next((o for o in opts if o["type"] == "bank_loan"), None)
    st = reporting_stamp("Plan", eng, as_of, ["Financing options and bond pack"])
    fy0, T = meta["first_fy"], meta["nc"] + meta["N"]
    basis = (f"{ccy} (Tk) | FY{fy0}-FY{fy0 + T - 1} (1 July - 30 June) | IFRS as adopted in Bangladesh | Projection - "
             "restricted distribution | Draft")
    out_dir = os.path.join(root, "3_Plan")
    work = os.path.join(root, "_work", "charts")
    os.makedirs(work, exist_ok=True)
    c_cost = charts.financing_costs(opts, os.path.join(work, "fin_costs.png"))
    show = ([best] if best else []) + [o for o in opts if o is not best and o["type"] == "bank_loan"] + \
           [o for o in opts if o["repay"] == "bullet" and o is not best][:1]
    c_ds = charts.debt_service_profiles(show, os.path.join(work, "fin_ds.png"))
    date_txt = dt.date.fromisoformat(as_of).strftime("%d %B %Y")
    paths = {}

    # ================================================================== options memo
    D = ProDoc(prof)
    D.cover_page(company, "Financing options", f"{project}: bank loan, bonds and sukuk compared",
                 tiles=[(f"Tk {best['amount'] / 1e6:,.1f} m" if best else "n/a", "amount to raise"),
                        (best["name"] if best else "none eligible", "recommended"),
                        (pct(best["effective_after_tax"]) if best else "n/a", "effective cost after tax"),
                        (f"{best['dscr_min']:.2f}x" if best and best["dscr_min"] else "n/a", "minimum DSCR")],
                 fields=[("Question", "Which way of raising the debt for the project costs least, keeps the debt covered and "
                                      "is open to the company under the rules?"),
                         ("Basis", basis), ("Date", date_txt)],
                 status="Draft", prepared_by=f"Prepared by {prof['firm_name']}.")
    D.toc()
    D.running(f"{company}  |  Financing options  |  {project}", [basis, st])
    D.h1("1. Recommendation")
    if best:
        msg = (f"Raise the {tk(best['amount'])} through the {best['name'].lower()}: effective cost on the funds used "
               f"{pct(best['effective_after_tax'])} after tax ({pct(best['effective_pre_tax'])} before), minimum debt "
               f"service cover {best['dscr_min']:.2f}x.")
        D.callout(msg, "Recommendation")
    bonds = [o for o in opts if o["type"] != "bank_loan" and o["eligible"]]
    if bank and bonds:
        cheaper = [o for o in bonds if o["all_in_pre_tax"] < bank["all_in_pre_tax"]]
        dearer_eff = [o for o in cheaper if o["effective_pre_tax"] > bank["effective_pre_tax"]]
        if dearer_eff:
            D.body(f"{len(dearer_eff)} eligible bond option(s) cost less than the bank loan as instruments but more on the funds actually "
                   f"used: a bond raises the whole amount at the start, so the company pays the coupon on money that sits "
                   f"in deposits until the construction spend ({meta['nc']} years). Issuing the bond in tranches as the "
                   "construction proceeds, or after construction to refinance a bridge loan, removes most of this cost; "
                   "test it by setting the bond's drawdown to with_capex in the options file.")
    for o in opts:
        if not o["eligible"]:
            fails = [e for e in o["eligibility"] if e[1] == "FAIL"]
            D.bullet(f"{o['name']}: not open to the company now - " + "; ".join(f"{e[0]} ({e[2]})" for e in fails[:3]))
    D.h1("2. The options compared")
    D.figure(c_cost, "Effective after-tax cost on the funds used (eligible options in blue).", f"{fo['workbook']}")
    keys = [("Type", lambda o: o["label"]), ("Rate / coupon", lambda o: pct(o["rate"])),
            ("Tenor after start of operations", lambda o: f"{o['tenor']} yrs, {o['repay'].replace('_', ' ')}"),
            ("Upfront costs incl. BSEC fees (Tk m)", lambda o: mn(o["upfront"])),
            ("Instrument cost before / after tax", lambda o: f"{pct(o['all_in_pre_tax'])} / {pct(o['all_in_after_tax'])}"),
            ("Effective cost on funds used, after tax", lambda o: pct(o["effective_after_tax"])),
            ("Equity needed during construction (Tk m)", lambda o: mn(o["equity_needed"])),
            ("Minimum DSCR", lambda o: f"{o['dscr_min']:.2f}x" if o["dscr_min"] else "n/a"),
            ("Bullet to refinance (Tk m)", lambda o: mn(o["bullet"])), ("Eligible now", lambda o: "yes" if o["eligible"] else "no")]
    n = len(opts)
    D.grid(["Measure"] + [o["name"] for o in opts], [[k] + [f(o) for o in opts] for k, f in keys],
           widths=[4.2] + [12.8 / n] * n, size=7.5, caption="Options compared (same amount, same project, same timeline).",
           bold_rows=(5,))
    D.figure(c_ds, "Debt service by year for the recommended option, the bank loan and a bullet bond.", fo["workbook"])
    D.body(f"Method: the cost of the instrument is the IRR of the money raised against coupon, principal and fees. The "
           f"effective cost counts money when the project spends it and credits interest earned on unspent proceeds at "
           f"{fo['deposit_rate']:.2%}. After tax, interest and fees are deductible at {fo['corp_rate']:.1%}. Debt service "
           "cover uses the verified appraisal's cash flow available for debt service, adjusted for the tax effect of each "
           "option's interest; a bullet's final redemption is shown separately because it is refinanced, not paid from "
           "one year's cash flow.", italic=True, size=9)
    D.h1("3. Eligibility under the BSEC rules")
    D.body("The BSEC (Debt Securities) Rules 2021, as amended on 7 April 2026, set conditions for every issue (rule 3(1)) "
           "and further conditions for a public issue (rule 3(2)). The table shows each option's position from the "
           "company's facts.")
    for o in opts:
        D.h2(o["name"])
        D.grid(["Condition", "Result", "Detail", "Rule"], [[e[0], e[1], e[2], e[3]] for e in o["eligibility"]],
               widths=[5.2, 1.6, 6.8, 3.4], left=(0, 1, 2, 3), size=7.5)
    D.h1("4. Process, timetable and costs for a bond", new_page=True)
    pr, pu, al = rules["private_offer"], rules["public_issue"], rules["all_issues"]
    D.grid(["Step", "Private offer", "Public issue"], [
        ["Rating", "BSEC-registered agency; at least BBB (SME one notch lower)", "at least A (SME BBB); surveillance to maturity"],
        ["Advisers", "issue manager optional up to Tk 100 crore (trustee reports use of proceeds); BSEC-registered trustee",
         "issue manager (fee <= 0.50%), underwriters for at least 20% firm (fee <= 0.10%), trustee"],
        ["Documents", "IM (Schedule B), trust deed (Schedule C), trustee due diligence certificate, board resolution",
         "the same, plus panel-auditor statements, listing application"],
        ["BSEC fees", f"application Tk {al['application_fee_bdt']:,} (SME Tk {al['application_fee_sme_bdt']:,}); consent 0.10% "
                      "of face value (0.03% sustainable)", "the same"],
        ["Subscription", f"{pr['subscription_days'][0]}-{pr['subscription_days'][1]} days after the IM is published",
         f"{pu['subscription_working_days'][0]}-{pu['subscription_working_days'][1]} working days; cancelled if more than 50% "
         "undersubscribed"],
        ["Tax for investors", "issuer deducts tax at source on the coupon: 15% for company investors, 10% for others "
                              "(ITA 2023 s.106, from Oct 2025)", "the same"]],
        widths=[2.8, 7.1, 7.1], left=(0, 1, 2), size=8, caption="What a bond issue involves (BSEC Debt Securities Rules 2021, "
                                                                     "as amended 2026).")
    D.h1("Sources and basis of preparation")
    for s in rules["_meta"]["sources"].values():
        D.bullet(f"{s['title']}. {s['url']}")
    for k in ("fofi_projection", "management_information", "tax_estimates"):
        D.bullet(prof["disclaimers"][k])
    D.bullet("Rates, fees and the indicative rating are market inputs from the options file (term sheets, arranger and "
             "rating agency quotes); the firm does not arrange or place securities.")
    paths["memo"] = D.save(os.path.join(out_dir, f"{eng}_Financing_Options_Memo_{ccy}.docx"))

    # ================================================================== draft IM (Schedule B order)
    bond = next((o for o in opts if o["name"] == option), None) if option else None
    bond = bond or next((o for o in elig if o["type"] != "bank_loan"), None) or next((o for o in opts if o["type"] != "bank_loan"), None)
    if bond:
        paths["im"] = draft_im(bond, meta, nar, rules, prof, company, project, st, basis, date_txt, out_dir, eng, ccy,
                               fo["issuer"].get("credit_rating"))
    pdfs = {}
    if pdf:
        from build_business_case import export_pdfs
        pdfs = export_pdfs(list(paths.values()))
    out = {"module": "Reporting", "source_module": "Plan", "engagement": eng, "as_of": as_of,
           "recommended": best["name"] if best else None, "im_option": bond["name"] if bond else None,
           "outputs": {k: os.path.basename(v) for k, v in paths.items()},
           "pdf": [os.path.basename(v) for v in pdfs.values()]}
    json.dump(out, open(os.path.join(root, "_handoff", "bond_pack.json"), "w", encoding="utf-8"), indent=1)
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "bond_pack",
                                 "inputs": ["_handoff/financing_options.json", "_handoff/capex_appraisal.json"],
                                 "outputs": [os.path.relpath(p, root) for p in list(paths.values()) + list(pdfs.values())],
                                 "result": "BUILT", "type": "⚙ Script"})
    return paths, out


def draft_im(o, meta, nar, rules, prof, company, project, st, basis, date_txt, out_dir, eng, ccy, rating=None):
    B = meta["metrics"]["Base"]
    D = ProDoc(prof)
    D.cover_page(company, "Information Memorandum (draft)",
                 f"{o['label']} of {tk(o['amount'])}, {pct(o['rate'])} {'profit rate' if 'sukuk' in o['type'] else 'coupon'}, "
                 f"{o['tenor'] + meta['nc']} years",
                 tiles=[(f"Tk {o['amount'] / 1e6:,.1f} m", "issue size"), (pct(o["rate"]), "coupon / profit rate"),
                        (f"{o['tenor'] + meta['nc']} yrs", "tenor from issue"), (o["repay"].replace("_", " "), "repayment")],
                 fields=[("Issuer", company), ("Purpose", f"to finance {project}"),
                         ("Credit rating", f"indicative {rating}; final rating {TBC}" if rating else TBC), ("Trustee", TBC), ("Issue manager", TBC),
                         ("Status", "Draft prepared from the verified project appraisal; not approved by BSEC; not an offer"),
                         ("Date", date_txt)],
                 status="Draft - not for distribution",
                 prepared_by="If you have any query about this document, you may consult the issuer or originator, issue "
                             "manager and the trustee.")
    D.toc()
    D.running(f"{company}  |  Information Memorandum (draft)  |  {o['label']}", [basis, st])
    sec = (nar.get("sections") or {})
    from build_business_case import Text
    import narrative as nv
    T = Text(nv.token_values(meta), nar.get("sources") or []) if nar else (lambda s: s)
    D.h1("1. Risk factors and management's perception of the risks")
    D.body("Schedule B 2(3) requires every risk below with management's own view. Text is drawn from the business case "
           "where it addresses the risk; the rest is for management to write.", italic=True, size=9)
    nrisks = nar.get("risks") or []
    for name, words in RISKS:
        hits = [r for r in nrisks if any(w in (r["risk"] + " " + r.get("assessment", "")).lower() for w in words)]
        D.h2(name[0].upper() + name[1:])
        if hits:
            for r in hits:
                D.bullet(f"{T(r.get('assessment', ''))} Mitigation: {T(r.get('mitigant', ''))}", r["risk"] + ":")
        elif name.startswith("non-repayment"):
            D.body(f"Base-case minimum debt service cover {o['dscr_min']:.2f}x; see the repayment schedule in section 3.")
        elif name.startswith("prepayment") and o["repay"] == "bullet":
            D.body(f"The issue is repaid in one bullet of {tk(o['bullet'])} in FY{o['repaid_fy']}; the issuer will "
                   f"refinance or build a sinking fund of about {tk(o.get('sinking_fund_per_year'))} a year. {TBC}")
        else:
            D.body(TBC, italic=True)
    D.h1("2. Use of proceeds")
    D.grid(["Package", "Tk m"], [[p["name"], mn(p["total"])] for p in meta["packages"]] +
           [["Capital cost", mn(B["gross_capex"])]], widths=[13, 4], total_rows=(len(meta["packages"]),),
           caption="Capital cost of the project financed by the issue and the sponsors' equity.")
    D.body(f"The issue funds {meta['terms']['debt_share']:.0%} of the capital cost; the sponsors fund the rest, interest "
           "during construction and the issue costs. Unspent proceeds are held in deposits until spent.")
    D.h1("3. Features of the securities")
    D.grid(["Feature", "Terms"], [
        ["Instrument", o["label"]], ["Issue size", tk(o["amount"])],
        ["Coupon / profit rate; yield to maturity", f"{pct(o['rate'])}; yield to maturity equal to the coupon at par {TBC}"],
        ["Tenor and repayment", f"{o['tenor'] + meta['nc']} years from issue; {o['grace'] + meta['nc']} years before the first "
                                f"principal payment; {o['repay'].replace('_', ' ')}"],
        ["Transferability / liquidity", TBC], ["Prepayment, call, conversion", TBC],
        ["Tax features", "tax deducted at source by the issuer on each payment: 15% for company investors, 10% for others "
                         "(ITA 2023 s.106)"],
        ["Costs of the issue", f"{tk(o['upfront'])} upfront (incl. BSEC application and consent fees) and annual trustee / "
                               f"surveillance fees"],
        ["Credit enhancement / guarantee", TBC], ["Security and charges", TBC]], widths=[5, 12], left=(0, 1))
    rows = [r for r in o["rows"] if r["interest"] or r["principal"]]
    D.grid(["FY", "Opening", "Interest", "Principal", "Closing"],
           [[f"FY{r['fy']}", mn(r["opening"] + r["draw"]), mn(r["interest"]), mn(r["principal"]), mn(r["closing"])] for r in rows],
           widths=[2.6, 3.6, 3.6, 3.6, 3.6], caption="Repayment schedule (Tk million).")
    D.h1("4. Rights and obligations")
    for x in ("the issuer", "the trustee", "the issue manager, underwriter and other parties", "the investors"):
        D.h2(f"Rights and obligations of {x}")
        D.body(f"{TBC} (per the trust deed, Schedule C).", italic=True)
    D.h1("5. The issuer")
    D.h2("Business")
    for p in (sec.get("company") or {}).get("paragraphs", []) or [TBC]:
        D.body(T(p))
    for x in ("Capital structure", "Management and directors", "Encumbered and unencumbered assets", "Assets and liabilities",
              "Securities issued previously"):
        D.h2(x)
        D.body(TBC, italic=True)
    D.h2("The project and its financial case")
    for p in (sec.get("financials") or {}).get("paragraphs", []):
        D.body(T(p))
    D.h1("Basis of this draft")
    D.bullet("Drafted by the firm in the order of Schedule B of the BSEC (Debt Securities) Rules 2021 (as amended 7 April "
             "2026) from the verified project appraisal and the business case. The issuer and issue manager are responsible "
             "for the IM, its disclosures and BSEC approval.")
    D.bullet(prof["disclaimers"]["fofi_projection"])
    return D.save(os.path.join(out_dir, f"{eng}_Bond_IM_Draft_{ccy}.docx"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--option")
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    paths, out = build(a.root, a.option, a.as_of, pdf=not a.no_pdf)
    print("[Reporting] Bond pack:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
