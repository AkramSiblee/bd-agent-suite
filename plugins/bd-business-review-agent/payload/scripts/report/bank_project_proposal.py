"""Reporting module (5): bank project proposal for a term loan (Bangladeshi bank format) from a capex appraisal.

    python scripts/report/bank_project_proposal.py --make-template <Proposal_Info.xlsx>
    python scripts/report/bank_project_proposal.py <engagement root> --info <Proposal_Info.xlsx> [--as-of YYYY-MM-DD]

Reads only hand-offs: _handoff/capex_appraisal.json and capex_appraisal_results.json (the Excel verification must
have PASSED), plus the firm-filled Proposal Info file (applicant, request, market, technical, the lending bank's
capital and policy, environmental status). Calculates no new projection figures.

Writes <engagement>/3_Plan/<engagement>_Bank_Project_Proposal_<CCY>.docx and _handoff/bank_proposal.json.

Structure follows what the bank's credit application must address (Bangladesh Bank CRM guidelines, s.1.2.1): request
and loan structure, borrower, industry, supplier / buyer, historical and projected financial performance (sufficiency of
cash flow to service debt), risks and mitigants, security; plus cost of project and means of finance, repayment
schedule, returns, sensitivity, the bank's regulatory tests (single-borrower and large-loan limits, BRPD Circular
01/2022 as amended by BRPD-1 Circular Letter 18/2026; CIB; ICRRS) and environmental and social due diligence (ESRM
Guidelines 2022; Environment Conservation Rules 2023). Rules and citations: config/bd-bank-rules.json.
English only.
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
from openpyxl.styles import Alignment

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "model5y")):
    sys.path.insert(0, p)
import brlib  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

RULES_PATH = os.path.join(ROOT, "config", "bd-bank-rules.json")

# sheet -> [(key, label, guidance)]
INFO = {
    "Applicant": [
        ("company", "Borrower (legal name)", ""), ("legal_form", "Legal form and incorporation (RJSC no., date)", ""),
        ("address", "Registered office and factory location", "the factory district matters for accelerated depreciation"),
        ("tin_bin", "e-TIN and BIN", ""), ("business", "Existing business and years in operation", ""),
        ("sponsors", "Sponsors / shareholders and holdings", "e.g. Mr A 40%, Mr B 35%, ABC Ltd 25%"),
        ("management", "Management team and experience", ""), ("group", "Group / sister concerns", "the bank aggregates group exposure"),
        ("other_banks", "Existing liabilities with other banks and FIs (Tk, by bank)", "large loans: the bank must consider these"),
        ("cib_status", "CIB status of the company, sponsors and directors (unclassified / classified)", "from the CIB report"),
        ("audited_years", "Number of years of audited financial statements available (with ICAB DVS)", "3 years expected"),
        ("credit_rating", "External credit rating (agency, grade, date), if any", "")],
    "Request": [
        ("bank", "Lending bank and branch", ""), ("facility", "Facility", "Term loan (and cash credit for working capital)"),
        ("purpose", "Purpose", ""), ("security_primary", "Primary security", "e.g. hypothecation of the financed machinery"),
        ("security_collateral", "Collateral security", "e.g. registered mortgage of the factory land and building"),
        ("guarantees", "Personal / corporate guarantees", ""), ("insurance", "Financed assets insured with the bank as loss payee? (yes / no)", ""),
        ("new_non_funded", "New non-funded facilities requested from this bank (LC / guarantee limit, Tk)", "0 if none")],
    "Project": [
        ("rationale", "Why the project: need, capacity gap, strategy", ""),
        ("market", "Market: demand, growth, the client's share, competitors", "cite the market study / association data"),
        ("customers", "Main customers and contracts or LOIs", ""),
        ("top_customer_share", "Largest customer's share of the new line's sales (%)", "50% or more = economic interdependence"),
        ("suppliers", "Main raw-material suppliers and sourcing", ""),
        ("top_supplier_share", "Largest supplier's share of purchases (%)", ""),
        ("technology", "Technology, machinery supplier and country of origin", ""),
        ("utilities", "Power, gas and water: source and connection status", ""),
        ("implementation", "Implementation schedule (land, civil works, LC opening, installation, trial run, commercial operation)", ""),
        ("employment", "New jobs created", "")],
    "Bank": [
        ("bank_capital", "Lending bank's capital (Bank Company Act s.13(1)), Tk", "from the bank's latest published statements"),
        ("existing_funded", "Group's existing funded exposure with this bank, Tk", ""),
        ("existing_non_funded", "Group's existing non-funded exposure with this bank, Tk", ""),
        ("min_equity_share", "Bank's minimum sponsor equity share of project cost (%)", "bank's credit policy / term sheet"),
        ("min_dscr", "Bank's minimum DSCR", "bank's credit policy / term sheet"),
        ("bank_share", "This bank's share of the term loan (100% unless syndicated)", "")],
    "Environment": [
        ("exclusion_screened", "Screened against the ESRM exclusion list? (yes / no)", ""),
        ("doe_category", "DoE category under the Environment Conservation Rules 2023 (Green / Yellow / Orange / Red)", ""),
        ("location_clearance", "Location (site) clearance: obtained / applied / not applied", "needed for Yellow, Orange, Red"),
        ("ecc", "Environmental Clearance Certificate: obtained (date) / applied / not applied", ""),
        ("fire_licence", "Fire licence and factory layout approval (DIFE): status", ""),
        ("esdd_rating", "ESDD checklist risk rating (High / Medium / Low), if the bank has run it", ""),
        ("infrastructure", "Is this an infrastructure project under ESRM s.3.6? (yes / no)", "power, transport, EZ, telecom, real estate, tourism"),
        ("etp", "Effluent treatment / emissions controls planned", "")],
}


def make_template(path):
    from xl import FILL_INPUT, F_INPUT, MUTED, font, header_band, setup_sheet
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet, rows in INFO.items():
        ws = wb.create_sheet(sheet)
        setup_sheet(ws, f"Proposal information: {sheet}", "Blue on yellow = to be filled by the client / firm. Blank = "
                    "shown as 'to be provided' in the proposal.", "", widths={"A": 2, "B": 62, "C": 60, "D": 50})
        header_band(ws, 5, ["Item", "Answer", "Guidance"])
        for i, (k, lab, g) in enumerate(rows):
            r = 6 + i
            ws.cell(r, 1, k).font = font(MUTED, size=7)
            ws.cell(r, 2, lab).font = font()
            c = ws.cell(r, 3)
            c.font, c.fill = font(F_INPUT), FILL_INPUT
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(r, 4, g).font = font(MUTED, size=9, italic=True)
        ws.column_dimensions["A"].hidden = True
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_info(path):
    info = {}
    if not path or not os.path.exists(path):
        return info
    wb = openpyxl.load_workbook(path, data_only=True)
    for sheet in INFO:
        if sheet not in wb.sheetnames:
            continue
        for row in wb[sheet].iter_rows(min_row=6, values_only=True):
            if row[0] and row[2] not in (None, ""):
                info[row[0]] = row[2]
    return info


def num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "")) / (100 if "%" in str(v) else 1)
    except (TypeError, ValueError):
        return None


def tk(v):
    return "n/a" if v is None else f"Tk {v:,.0f}"


def mn(v):
    return "–" if v is None or abs(v) < 0.05e6 else f"{v / 1e6:,.1f}"


def pct(v, d=1):
    return "n/a" if v is None else f"{v:.{d}%}"


def xx(v):
    return "n/a" if v is None else f"{v:.2f}x"


def conv_factor(rules, on):
    for step in rules["exposure"]["non_funded_conversion_factor"]:
        if step["until"] is None or on <= dt.date.fromisoformat(step["until"]):
            return step["factor"]


def run_checks(meta, info, rules, as_of):
    """Returns list of {area, check, result, detail, source}; result PASS / WARN / FAIL / INFO."""
    out = []
    M, Md = meta["metrics"]["Base"], meta["metrics"]["Downside"]
    sens = meta["sensitivity"]["breakeven"]
    t = meta["terms"]

    def add(area, check, result, detail, source=""):
        out.append({"area": area, "check": check, "result": result, "detail": detail, "source": source})

    # ---------------------------------------------------------------- exposure (BRPD 01/2022 as amended)
    ex = rules["exposure"]
    cap = num(info.get("bank_capital"))
    share = num(info.get("bank_share")) or 1.0
    share = share / 100 if share > 1 else share
    cc_peak = max(meta["series"]["Base"]["cc"])
    new_funded = (M["loan"] + cc_peak) * share
    new_nf = num(info.get("new_non_funded")) or 0.0
    ef, enf = num(info.get("existing_funded")) or 0.0, num(info.get("existing_non_funded")) or 0.0
    cf = conv_factor(rules, as_of)
    agg = ef + new_funded + cf * (enf + new_nf)
    if cap:
        lim = ex["single_borrower_total_pct"] * cap
        room = lim - (ef + cf * (enf + new_nf)) - cc_peak * share
        add("Exposure", "Single borrower / group limit: funded + non-funded (at conversion factor) <= 25% of the bank's capital",
            "PASS" if agg <= lim else "FAIL",
            f"{tk(agg)} vs limit {tk(lim)} (conversion factor {cf:.2f} on non-funded, as of {as_of:%d %b %Y}). "
            + ("" if agg <= lim else f"This bank alone can lend at most {tk(max(0, room))} of term loan: syndicate the rest "
                                     f"(each bank's share is tested against its own limit)."),
            "BRPD Circular 01/2022 para 2A(i)(a), 2A(ii); BRPD-1 Circular Letter 18/2026 para 3(a)-(c)")
        repaid_fy = meta["first_fy"] + meta["nc"] + t["grace"] + t["repay_years"] - 1
        funded = ef + new_funded
        flim = ex["single_borrower_funded_pct"] * cap
        add("Exposure", "Funded exposure <= 15% of capital (postponed to 30 June 2028; the loan is outstanding after that "
            "date)" if repaid_fy > 2028 else "Funded exposure <= 15% of capital (postponed to 30 June 2028)",
            "PASS" if funded <= flim else ("WARN" if repaid_fy > 2028 else "INFO"),
            f"funded {tk(funded)} vs {tk(flim)}; the loan runs to FY{repaid_fy}. "
            + ("" if funded <= flim else "From 1 July 2028 the bank must bring funded exposure within 15%: plan the "
                                         "syndication or repayment profile now."),
            "BRPD Circular 01/2022 para 2A(i)(b); BRPD-1 Circular Letter 18/2026 para 3(a)")
        large = agg >= ex["large_loan_pct"] * cap
        add("Exposure", "Large loan (exposure >= 10% of the bank's capital)", "INFO",
            ("Yes: " + "; ".join(ex["large_loan_norms"]) + ".") if large else "No: approval at the bank's delegated authority.",
            "BRPD Circular 01/2022 paras 1B(iii), 4A-4E")
    else:
        add("Exposure", "Single borrower / group and large-loan limits", "WARN",
            "The lending bank's capital is not on the Proposal Info file: the limits cannot be tested. A large loan (10% "
            "of capital or more) needs Board approval.", "BRPD Circular 01/2022")
    # ---------------------------------------------------------------- repayment capacity (CRM)
    add("Debt service", "Projected cash flow sufficient to service the loan in every year (Base)",
        "PASS" if M["dscr_min"] >= 1 else "FAIL",
        f"minimum DSCR {xx(M['dscr_min'])}, average {xx(M['dscr_avg'])}, LLCR {xx(M['llcr'])}",
        "CRM guidelines s.1.2.1: loans should not be granted if projected cash flow is insufficient")
    md = num(info.get("min_dscr"))
    if md:
        add("Debt service", f"Bank's minimum DSCR {md:.2f}x (Base, every repayment year)", "PASS" if M["dscr_min"] >= md else "FAIL",
            f"minimum {xx(M['dscr_min'])}", "Lending bank's credit policy / term sheet")
    else:
        add("Debt service", "Bank's minimum DSCR", "WARN", "not stated: take it from the bank's term sheet",
            "Lending bank's credit policy")
    pb = sens.get("price_dscr1")
    add("Debt service", "Downside case and headroom", "PASS" if Md["dscr_min"] >= 1 else "WARN",
        f"Downside minimum DSCR {xx(Md['dscr_min'])}; selling prices can fall {pct(1 - pb) if pb else 'n/a'} and volumes "
        f"{pct(1 - sens['volume_dscr1']) if sens.get('volume_dscr1') else 'n/a'} before the minimum DSCR reaches 1.00x",
        "CRM guidelines s.1.2.1 (mitigating factors)")
    # ---------------------------------------------------------------- structure
    eq_share = M["equity"] / M["project_cost"]
    me = num(info.get("min_equity_share"))
    if me:
        me = me / 100 if me > 1 else me
        add("Structure", f"Sponsor equity >= bank's minimum {me:.0%} of project cost", "PASS" if eq_share >= me else "FAIL",
            f"equity {tk(M['equity'])} = {eq_share:.1%} of {tk(M['project_cost'])}", "Lending bank's credit policy")
    else:
        add("Structure", "Sponsor equity share", "WARN", f"{eq_share:.1%} of project cost; the bank's minimum is not stated "
            "(Bangladesh Bank sets no ratio for domestic project loans: it is the bank's credit policy)", "")
    w = sum(p["total"] for p in meta["packages"])
    wlife = sum(p["total"] * p["life"] for p in meta["packages"]) / w
    tenor = t["grace"] + t["repay_years"]
    add("Structure", "Loan tenor within the useful life of the financed assets", "PASS" if tenor <= wlife else "FAIL",
        f"{tenor} years after start of operations (+{meta['nc']} construction) vs cost-weighted asset life {wlife:.1f} years",
        "CRM guidelines s.1.2.1: tenor justified by repayment ability and purpose")
    # ---------------------------------------------------------------- borrower
    ay = num(info.get("audited_years"))
    add("Borrower", "At least 3 years of audited financial statements", "PASS" if ay and ay >= 3 else "WARN",
        f"{int(ay) if ay else 'none stated'}" + ("" if ay and ay >= 3 else ": a new company is assessed on projections and "
                                                  "the sponsors' / group's statements"),
        "CRM guidelines s.1.2.1 (historical financial analysis); BRPD Circular 01/2022 para 4D")
    cib = str(info.get("cib_status") or "").lower()
    add("Borrower", "CIB report: company, sponsors and directors unclassified",
        "FAIL" if "classified" in cib and "unclassified" not in cib else ("PASS" if "unclassified" in cib else "WARN"),
        info.get("cib_status") or "CIB report not yet obtained", "BRPD Circular 01/2022 para 4A")
    for key, lab in (("top_customer_share", "customer"), ("top_supplier_share", "supplier")):
        v = num(info.get(key))
        if v is not None:
            v = v / 100 if v > 1 else v
            add("Borrower", f"Concentration: largest {lab}", "WARN" if v >= 0.5 else "PASS",
                f"{v:.0%}" + (": economic interdependence, so the bank may treat them as one group" if v >= 0.5 and
                              lab == "customer" else ""),
                "CRM guidelines s.1.2.1 (supplier / buyer analysis); BRPD Circular 01/2022 para 1E(ii)(a)")
    # ---------------------------------------------------------------- environmental & social
    es = rules["esrm"]
    infra = str(info.get("infrastructure") or "").lower().startswith("y")
    add("E&S", "ESRM due diligence", "INFO",
        es["large_enterprise"] + (". " + es["infrastructure"] if infra else "") + ". Loan file: " + es["loan_file"] + ".",
        "ESRM Guidelines 2022 s.3.5" + (", s.3.6" if infra else ""))
    rating = str(info.get("esdd_rating") or "").strip().capitalize()
    if rating in es["rating_approval"]:
        add("E&S", f"ESDD risk rating {rating}", "INFO", f"approval: {es['rating_approval'][rating]}"
            + ("; corrective action plan and E&S covenants required" if rating != "Low" else ""), "ESRM Guidelines 2022 s.F-G")
    else:
        add("E&S", "ESDD risk rating", "WARN", "not yet run: the bank completes the ESDD checklist (Annex-2)", "ESRM Guidelines 2022")
    if not str(info.get("exclusion_screened") or "").lower().startswith("y"):
        add("E&S", "Exclusion-list screening", "WARN", "not confirmed", "ESRM Guidelines 2022 s.3, Annex-1")
    cat = str(info.get("doe_category") or "").strip().capitalize()
    doe = rules["doe"]
    if cat not in doe["categories"]:
        add("E&S", "DoE category", "WARN", "not stated (Green / Yellow / Orange / Red)", "Environment Conservation Rules 2023")
    else:
        lc = str(info.get("location_clearance") or "").lower()
        ecc = str(info.get("ecc") or "").lower()
        if cat in doe["location_clearance_needed"] and "obtained" not in lc:
            add("E&S", f"{cat} category: location clearance", "WARN",
                f"{info.get('location_clearance') or 'not stated'}: needed before the ECC; {doe['utilities_withheld']}. "
                f"Make it a condition precedent to first disbursement.", "ECR 2023 rules 5 and 23 (DoE Enforcement Guidelines 2023); location-clearance sequence from "
                "secondary sources")
        add("E&S", "Environmental Clearance Certificate", "PASS" if "obtained" in ecc else "WARN",
            (info.get("ecc") or "not stated") + ("" if "obtained" in ecc else ": condition precedent to disbursement")
            + (f"; {doe['study'][cat]} required" if cat in doe["study"] else ""),
            "ESRM Guidelines 2022 (loan file; conditions precedent); Environment Conservation Rules 2023")
    # ---------------------------------------------------------------- security, insurance, evidence
    add("Security", "Financed assets insured with the bank as loss payee",
        "PASS" if str(info.get("insurance") or "").lower().startswith("y") else "WARN", info.get("insurance") or "not stated",
        "CRM guidelines s.1.2.1 (security and insurance); term-loan documents (insurance cover note)")
    imp = sum(p["total"] * p["import_share"] / (1 + p["import_share"] * p["duty"]) * (1 + p["duty"]) for p in meta["packages"])
    cbe = sens.get("capex_npv0")
    add("Risk", "Taka depreciation on imported machinery", "INFO",
        f"imported share {tk(imp)} ({imp / w:.0%} of capital cost): a 10% fall in the taka adds about {tk(0.1 * imp)} "
        f"({0.1 * imp / w:.1%}); the capital cost can rise {pct(cbe - 1) if cbe else 'n/a'} before NPV reaches nil. Open LCs "
        f"early or agree a deferred-payment LC in a fixed currency amount.", "")
    issues = [m for lv, m in meta["input_issues"] if lv in ("LOW", "MEDIUM")]
    weak = [p["name"] for p in meta["packages"] if not p.get("source") or str(p["source"]).lower().startswith("sample")]
    add("Evidence", "Every input supported by evidence", "PASS" if not issues and not weak else "WARN",
        "; ".join(issues[:4] + ([f"capital cost without a firm quotation: {', '.join(weak[:4])}"] if weak else [])) or "all inputs sourced",
        "CRM guidelines s.1.2.1 (no name lending; sound fundamentals)")
    return out


def build(root, info_path=None, as_of=None):
    meta = json.load(open(os.path.join(root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    rp = os.path.join(root, "_handoff", "capex_appraisal_results.json")
    if not os.path.exists(rp) or json.load(open(rp, encoding="utf-8")).get("result") != "PASS":
        raise SystemExit("[Reporting] The capex appraisal has not passed verify_appraisal.py: run it first. No figure is "
                         "used before the Excel verification passes.")
    rules = json.load(open(RULES_PATH, encoding="utf-8"))
    info = read_info(info_path)
    as_of = dt.date.fromisoformat(as_of) if as_of else dt.date.today()
    prof = firm_profile()
    eng, ccy = meta["engagement"], meta["currency"]
    M, S, X = meta["metrics"], meta["series"]["Base"], meta["extra_series"]["Base"]
    B = M["Base"]
    nc, N, fy0 = meta["nc"], meta["N"], meta["first_fy"]
    T, t = nc + N, meta["terms"]
    checks = run_checks(meta, info, rules, as_of)
    company = info.get("company") or meta.get("client_name") or meta["client"]
    tbp = "[to be provided by the client]"
    g = lambda k: str(info.get(k)) if info.get(k) not in (None, "") else tbp  # noqa: E731
    st = reporting_stamp("Plan", eng, as_of.isoformat(), ["Bank project proposal"])

    D = MemoDoc(prof)
    para, bullet, table, H = D.para, D.bullet, D.table, D.doc.add_heading
    D.cover(company, f"Project proposal for term-loan financing: {meta.get('project') or ''}", [
        ("Lending bank", g("bank")), ("Facility requested", f"{g('facility')}: term loan {tk(B['loan'])}"),
        ("Total project cost", tk(B["project_cost"])),
        ("Projection period", f"FY{fy0}-FY{fy0 + T - 1} (fiscal years 1 July - 30 June); {nc} construction + {N} operating years"),
        ("Currency and basis", f"{ccy} (Tk), excluding VAT; IFRS as adopted in Bangladesh; Income Tax Act 2023"),
        ("Type", "Projection: based on hypothetical assumptions; restricted to the lending bank's credit assessment"),
        ("Prepared", f"{as_of:%d %B %Y} by {prof['firm_name']} from information provided by management")])

    # 1 summary
    H("1. Summary of the proposal", 1)
    fails = [c for c in checks if c["result"] == "FAIL"]
    warns = [c for c in checks if c["result"] == "WARN"]
    table(["Item", "Detail"], [
        ["Borrower", company], ["Project", meta.get("project") or ""], ["Purpose", g("purpose")],
        ["Term loan", f"{tk(B['loan'])} ({t['debt_share']:.0%} of capital cost), {t['tl_rate']:.2%} a year"],
        ["Tenor", f"{nc} years' construction + {t['grace']} year(s) grace + {t['repay_years']} years' equal principal "
                  f"repayment (to FY{fy0 + nc + t['grace'] + t['repay_years'] - 1})"],
        ["Working capital", f"cash credit up to {tk(max(S['cc']))} ({t['cc_share']:.0%} of net working capital) at {t['cc_rate']:.2%}"],
        ["Sponsors' equity", f"{tk(B['equity'])} ({B['equity'] / B['project_cost']:.1%} of project cost; debt : equity "
                             f"{B['loan'] / B['project_cost'] * 100:.0f} : {B['equity'] / B['project_cost'] * 100:.0f})"],
        ["Security", f"{g('security_primary')}; {g('security_collateral')}"],
        ["Project IRR / NPV", f"{pct(B['irr'], 2)} / {tk(B['npv'])} at {t['wacc']:.1%}"],
        ["Debt service", f"minimum DSCR {xx(B['dscr_min'])}, average {xx(B['dscr_avg'])}, LLCR {xx(B['llcr'])}"],
        ["Break-even", f"{pct(B['bep'])} of capacity in a normal year (cash break-even {pct(B['cash_bep'])})"],
        ["Regulatory and policy checks", f"{len(checks) - len(fails) - len(warns)} pass / information, {len(warns)} to "
                                         f"resolve, {len(fails)} fail (section 13)"]], widths=[4.5, 12], left=(1,))
    if fails:
        para("Must be resolved before submission: " + "; ".join(f"{c['check']} ({c['detail'][:120]})" for c in fails), bold=True)

    H("2. The borrower and its sponsors", 1)
    for k, lab in (("legal_form", "Legal form"), ("address", "Location"), ("tin_bin", "e-TIN / BIN"),
                   ("business", "Existing business"), ("sponsors", "Sponsors"), ("management", "Management"),
                   ("group", "Group concerns"), ("other_banks", "Other bank liabilities"), ("credit_rating", "Credit rating")):
        bullet(" " + g(k), f"{lab}:")

    H("3. The project and its rationale", 1)
    para(g("rationale"))
    rows = [[p["name"], f"{p['capacity']:,.0f} {p.get('unit', '')}", f"{p['price']:,.2f}", f"{p['var']:,.2f}",
             f"{(p['price'] - p['var']) / p['price']:.0%}"] for p in meta["products"]]
    table(["Product", "Capacity a year", "Price (Tk)", "Variable cost (Tk)", "Contribution"], rows, widths=[5, 3.5, 2.5, 3, 2.5])
    para("Capacity utilisation: " + ", ".join(f"year {i + 1} {u:.0%}" for i, u in enumerate(meta["util"][:5]))
         + (", then " + f"{meta['util'][-1]:.0%}" if N > 5 else "") + ".")

    H("4. Market, customers and suppliers", 1)
    for k, lab in (("market", "Market"), ("customers", "Customers"), ("suppliers", "Suppliers")):
        bullet(" " + g(k), f"{lab}:")

    H("5. Technical aspects and implementation", 1)
    for k, lab in (("technology", "Technology"), ("utilities", "Utilities"), ("implementation", "Implementation"),
                   ("employment", "Employment")):
        bullet(" " + g(k), f"{lab}:")

    H("6. Cost of the project and means of finance", 1)
    rows = [[p["name"], f"{p['amount'] / 1e6:,.1f}", f"{p['import_share']:.0%}", f"{p['total'] / 1e6:,.1f}"] for p in meta["packages"]]
    rows += [["Capital cost (incl. contingency and import duty)", "", "", f"{B['gross_capex'] / 1e6:,.1f}"],
             ["Interest during construction", "", "", f"{B['idc'] / 1e6:,.1f}"], ["Upfront fee", "", "", f"{B['fee'] / 1e6:,.1f}"],
             ["Total project cost", "", "", f"{B['project_cost'] / 1e6:,.1f}"]]
    table(["Tk million", "Quoted", "Imported", "With contingency and duty"], rows, widths=[8, 2.5, 2.5, 3.5],
          bold_rows=(len(rows) - 1,))
    table(["Means of finance", "Tk million", "Share"], [
        ["Term loan", f"{B['loan'] / 1e6:,.1f}", f"{B['loan'] / B['project_cost']:.1%}"],
        ["Sponsors' equity (incl. interest during construction and fee)", f"{B['equity'] / 1e6:,.1f}",
         f"{B['equity'] / B['project_cost']:.1%}"],
        ["Total", f"{B['project_cost'] / 1e6:,.1f}", "100.0%"]], widths=[10, 3, 3], bold_rows=(2,))
    para(f"Contingency {t['contingency']:.0%} on every package; import duty on the imported share as quoted. Equity is "
         f"injected in step with the loan drawdown: {', '.join(f'FY{fy0 + i}: {tk(X['equity_in'][i])}' for i in range(nc))}.")

    H("7. Financial projections (Base case)", 1)
    ops = list(range(nc, T))
    hdr = ["Tk million"] + [f"FY{str(fy0 + i)[2:]}" for i in ops]
    pbt = [X["pbw_l"][i] for i in ops]
    rows = [["Revenue"] + [mn(S["rev"][i]) for i in ops], ["EBITDA"] + [mn(S["ebitda"][i]) for i in ops],
            ["Depreciation"] + [mn(X["bdep_pk"][i] + X["bdep_maint"][i] + X["bdep_fin"][i]) for i in ops],
            ["Interest"] + [mn(X["int_op"][i] + S["cc_int"][i]) for i in ops], ["Profit before WPPF and tax"] + [mn(v) for v in pbt],
            ["WPPF and income tax"] + [mn(S["l_wppf"][i] + S["l_tax"][i]) for i in ops],
            ["Profit after tax"] + [mn(S["pat"][i]) for i in ops]]
    table(hdr, rows, widths=[3.2] + [1.34] * N, bold_rows=(1, 6))
    rows = [["CFADS"] + [mn(S["cfads"][i]) for i in ops], ["Interest"] + [mn(X["int_op"][i]) for i in ops],
            ["Principal"] + [mn(S["principal"][i]) for i in ops], ["Debt service"] + [mn(S["ds"][i]) for i in ops],
            ["DSCR"] + [xx(S["dscr"][i]) if S["dscr"][i] is not None else "–" for i in ops]]
    table(hdr, rows, widths=[3.2] + [1.34] * N, bold_rows=(4,))
    para("CFADS: cash flow available for debt service = EBITDA less WPPF, tax, maintenance capex and the increase in "
         "working capital, plus cash credit drawn less its interest. DSCR = CFADS / term-loan interest and principal.",
         italic=True, size=8)

    H("8. Loan drawdown and repayment schedule", 1)
    rows = []
    for i in range(T):
        if S["draw"][i] or S["principal"][i] or X["bal_open"][i]:
            rows.append([f"FY{fy0 + i}", mn(X["bal_open"][i]), mn(S["draw"][i]), mn(S["interest"][i]), mn(S["principal"][i]),
                         mn(S["bal_close"][i])])
    table(["Tk million", "Opening", "Drawn", "Interest", "Principal", "Closing"], rows, widths=[3, 2.6, 2.6, 2.6, 2.6, 2.6])
    para(f"Interest during construction ({tk(B['idc'])}) is paid by the sponsors and capitalised (IAS 23). Repayment in "
         f"{t['repay_years']} equal annual principal instalments after a {t['grace']}-year grace period; quarterly "
         "instalments can be agreed with the bank without changing the annual totals.")

    H("9. Returns", 1)
    table(["Measure", "Base", "Downside", "Upside"], [
        ["Project NPV (Tk million)"] + [mn(M[s]["npv"]) for s in ("Base", "Downside", "Upside")],
        ["Project IRR"] + [pct(M[s]["irr"], 2) for s in ("Base", "Downside", "Upside")],
        ["Equity IRR"] + [pct(M[s]["eq_irr"], 2) for s in ("Base", "Downside", "Upside")],
        ["Payback from start of operations (years)"] + [f"{M[s]['payback'] - nc:.1f}" if M[s]["payback"] else "beyond horizon"
                                                        for s in ("Base", "Downside", "Upside")],
        ["Minimum DSCR"] + [xx(M[s]["dscr_min"]) for s in ("Base", "Downside", "Upside")],
        ["Break-even capacity"] + [pct(M[s]["bep"]) for s in ("Base", "Downside", "Upside")]], widths=[7, 3, 3, 3])
    para(f"Discount rate {t['wacc']:.1%} (project), cost of equity {t['ke']:.1%}. Downside: prices, volumes, unit costs, "
         "capital and fixed costs moved together as set on the model's Scenarios tab.")

    H("10. Sensitivity and break-even", 1)
    lab = {"price": "Selling prices", "volume": "Sales volumes", "var": "Variable cost a unit", "capex": "Capital cost",
           "fixed": "Fixed costs"}
    table(["Driver -10% / +10%", "NPV -10%", "NPV +10%", "Min DSCR -10%", "Min DSCR +10%"],
          [[lab[r["driver"]], mn(r["npv_low"]), mn(r["npv_high"]), xx(r["dscr_min_low"]), xx(r["dscr_min_high"])]
           for r in meta["sensitivity"]["tornado"]], widths=[5, 2.8, 2.8, 2.8, 2.8])
    be = meta["sensitivity"]["breakeven"]
    for k, text in (("price_dscr1", "Selling prices can fall {} before the minimum DSCR reaches 1.00x"),
                    ("volume_dscr1", "Sales volumes can fall {} before the minimum DSCR reaches 1.00x"),
                    ("price_npv0", "Selling prices can fall {} before NPV reaches nil"),
                    ("capex_npv0", "The capital cost can rise {} before NPV reaches nil")):
        if be.get(k):
            bullet(" " + text.format(pct(abs(be[k] - 1))))

    H("11. Risks and mitigants", 1)
    risks = [("Ramp-up and working capital", f"the first operating year carries the working-capital build-up "
              f"(DSCR {xx(next(d for d in S['dscr'] if d is not None))} during the grace period)",
              "grace period; cash-credit line sized to working capital; sponsor support undertaking for the first year"),
             ("Selling price and margin", f"prices {pct(abs(be['price_dscr1'] - 1)) if be.get('price_dscr1') else 'n/a'} lower "
              "take the minimum DSCR to 1.00x", "price-adjustment clauses with key customers; raw-material pass-through"),
             ("Capital cost overrun and taka depreciation", next(c["detail"] for c in checks if c["area"] == "Risk"),
              "fixed-price EPC / supplier contracts; contingency; LC opened early"),
             ("Customer / supplier concentration", g("customers"), "contracts or LOIs; diversified sourcing"),
             ("Environmental and regulatory", "permits listed in section 12", "conditions precedent to disbursement")]
    table(["Risk", "Assessment", "Mitigant"], [list(r) for r in risks], widths=[3.5, 7, 6], left=(1, 2))

    H("12. Security, insurance and environmental status", 1)
    for k, lab in (("security_primary", "Primary security"), ("security_collateral", "Collateral"),
                   ("guarantees", "Guarantees"), ("insurance", "Insurance"), ("doe_category", "DoE category"),
                   ("location_clearance", "Location clearance"), ("ecc", "Environmental Clearance Certificate"),
                   ("fire_licence", "Fire licence / layout approval"), ("etp", "Pollution control")):
        bullet(" " + g(k), f"{lab}:")

    H("13. Regulatory and bank-policy checks", 1)
    table(["Area", "Check", "Result", "Detail", "Basis"],
          [[c["area"], c["check"], c["result"], c["detail"], c["source"]] for c in checks], widths=[1.8, 4.2, 1.4, 5.6, 3.6], left=(1, 2, 3, 4))

    H("14. Documents for the credit file", 1)
    ca = rules["credit_application"]
    para("General (Bangladesh Bank CRM guidelines 2016, Annexure-1): " + "; ".join(ca["general_documents_2016"]) + ".")
    para("Term loan: " + "; ".join(ca["term_loan_documents_2016"]) + ".")
    para("Project: supplier quotations / proforma invoices, civil BoQ and approved plan, land title and mutation, "
         "environmental clearance (and location clearance where required), fire licence, factory layout approval, "
         "trade licence, e-TIN, BIN, RJSC documents, board resolution to borrow, three years' audited financial "
         "statements with the ICAB DVS code, and this proposal's model and verification.")

    H("15. Basis of preparation", 1)
    for k in ("fofi_projection", "management_information", "tax_estimates"):
        bullet(" " + prof["disclaimers"][k])
    bullet(f" Figures from the capital project appraisal model {meta['workbook']}: every figure is a formula, and desktop "
           "Excel recalculation was verified against an independent engine for each scenario, sensitivity and break-even.")
    bullet(" The lending bank, not the firm, assesses and rates the borrower and decides the loan. Regulatory tests use "
           "Bangladesh Bank circulars as read on " + rules["_meta"]["verified_on"] + " (config/bd-bank-rules.json).")
    D.footer([f"{company} | Bank project proposal | FY{fy0}-FY{fy0 + T - 1} | {ccy} | IFRS (Bangladesh) | Projection - "
              "restricted distribution", st])
    path = D.save(os.path.join(root, "3_Plan", f"{eng}_Bank_Project_Proposal_{ccy}.docx"))
    out = {"module": "Reporting", "source_module": "Plan", "engagement": eng, "as_of": as_of.isoformat(),
           "document": os.path.basename(path), "checks": checks,
           "summary": {"fail": len(fails), "warn": len(warns), "pass_info": len(checks) - len(fails) - len(warns)},
           "info_file": os.path.abspath(info_path) if info_path else None}
    json.dump(out, open(os.path.join(root, "_handoff", "bank_proposal.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "bank_project_proposal",
                                 "inputs": ["_handoff/capex_appraisal.json", "_handoff/capex_appraisal_results.json"]
                                 + ([os.path.basename(info_path)] if info_path else []),
                                 "outputs": [os.path.relpath(path, root)], "result": "BUILT", "type": "⚙ Script"})
    return path, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?")
    ap.add_argument("--info")
    ap.add_argument("--as-of")
    ap.add_argument("--make-template")
    a = ap.parse_args(argv)
    if a.make_template:
        print("[Reporting] Proposal Info template:", make_template(a.make_template))
        return 0
    path, out = build(a.root, a.info, a.as_of)
    print("[Reporting] Bank project proposal:", path)
    for c in out["checks"]:
        if c["result"] in ("FAIL", "WARN"):
            print(f"[Reporting] {c['result']}: {c['check']} -- {c['detail'][:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
