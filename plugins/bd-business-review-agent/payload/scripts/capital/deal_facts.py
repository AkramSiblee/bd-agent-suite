"""Capital-raising suite: the deal-facts input (one Excel file per engagement).

The verified model gives the numbers; this file gives the facts a model cannot: who owns and runs the company, the
security, existing debt, legal matters, approvals, and the terms offered under each instrument. Every answer has a
'Source / evidence' column (e.g. 'RJSC Form XII, 2026', 'valuation report, Sheltech, Mar 2026'); the documents print
facts without evidence as 'to be confirmed' and the QA step lists them.

    python scripts/capital/deal_facts.py --make-template <file.xlsx>
    python scripts/capital/deal_facts.py --show <file.xlsx>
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
sys.path.insert(0, os.path.join(SCRIPTS, "model5y"))

# key / value sheets: sheet -> [(key, label, guidance)]
KV = {
    "Company": [
        ("legal_name", "Legal name", "as registered with RJSC"),
        ("short_name", "Short name used in the documents", "e.g. 'Padma Polymers' or 'the Company'"),
        ("legal_form", "Legal form", "private limited / public limited (unlisted) / public limited (listed)"),
        ("incorporation", "Incorporation (RJSC number and date)", ""),
        ("commencement", "Commencement of business / commercial operation (date)", ""),
        ("registered_office", "Registered office", ""),
        ("factory", "Factory / main operating sites", "district matters for accelerated depreciation and DoE"),
        ("tin_bin", "e-TIN and BIN", ""),
        ("sector", "Sector (ICRRS sector name)", "e.g. Chemical, Food and allied, RMG, Other industry"),
        ("business", "What the company does (2-3 sentences)", ""),
        ("history", "Key milestones (year: event; ...)", "e.g. 2014: incorporated; 2016: first line; 2021: ISO 9001"),
        ("products", "Main products / services", ""),
        ("capacity", "Installed capacity and utilisation", ""),
        ("employees", "Number of employees", ""),
        ("authorised_capital", "Authorised capital (Tk)", ""),
        ("paid_up_capital", "Paid-up capital (Tk)", ""),
        ("face_value", "Face value per share (Tk)", "Tk 10 for most companies"),
        ("shares_outstanding", "Shares outstanding", ""),
        ("credit_rating", "Credit rating (agency, long / short term, outlook, date)", "BSEC-registered CRC"),
        ("auditor", "Statutory auditor (firm; FRC enlisted / BSEC panel?)", ""),
        ("audited_years", "Audited years available (with ICAB DVC)", "e.g. FY2024, FY2025, FY2026"),
        ("bankers", "Principal bankers", ""),
        ("legal_adviser", "Legal adviser", ""),
        ("website", "Website", ""),
        ("group", "Group / sister concerns (name: business; ...)", "banks aggregate group exposure"),
        ("certifications", "Certifications and awards", "ISO, BSTI, export awards"),
        ("esg", "Environment, social and governance (ETP, DoE category, compliance)", ""),
    ],
    "Offer_BankLoan": [
        ("lender", "Lending bank (and branch) / arranger for a syndicate", ""),
        ("facility", "Facility type", "term loan; cash credit (hypothecation); LC / LTR limits"),
        ("amount", "Amount requested (Tk)", "blank = the verified model's loan amount"),
        ("tenor", "Tenor (years, incl. grace)", "blank = model terms"),
        ("grace", "Grace period (years)", "blank = model terms"),
        ("repayment", "Repayment", "e.g. 28 equal quarterly instalments after grace"),
        ("pricing", "Interest rate / pricing", "e.g. SMART + 3.5% (floating) or 12.5% p.a."),
        ("fees", "Fees (processing, commitment, arrangement)", ""),
        ("wc_facility", "Working-capital facility requested", "e.g. cash credit Tk 120 million"),
        ("purpose", "Purpose of the loan", ""),
        ("covenants", "Proposed covenants", "e.g. DSCR >= 1.25x, debt / equity <= 1.5x, no dividend if DSCR < 1.25x"),
        ("conditions", "Conditions precedent", ""),
        ("syndicate", "Syndicate (banks and shares), if any", ""),
    ],
    "Bank_Environment": [
        ("bank_capital", "Lending bank's capital (Bank Company Act s.13(1)), Tk", "from the bank's latest published statements"),
        ("existing_funded", "Group's existing funded exposure with this bank, Tk", ""),
        ("existing_non_funded", "Group's existing non-funded exposure with this bank, Tk", ""),
        ("new_non_funded", "New non-funded facilities requested (LC / guarantee limit), Tk", "0 if none"),
        ("bank_share", "This bank's share of the term loan", "1 = 100% unless syndicated"),
        ("min_equity_share", "Bank's minimum sponsor equity share of project cost", "e.g. 0.30"),
        ("min_dscr", "Bank's minimum DSCR", "e.g. 1.25"),
        ("cib_status", "CIB status of the company, sponsors and directors", "unclassified / classified"),
        ("insurance", "Financed assets insured with the bank as loss payee? (yes / no)", ""),
        ("exclusion_screened", "Screened against the ESRM exclusion list? (yes / no)", ""),
        ("doe_category", "DoE category under the Environment Conservation Rules 2023", "Green / Yellow / Orange / Red"),
        ("location_clearance", "Location (site) clearance", "obtained / applied / not applied"),
        ("ecc", "Environmental Clearance Certificate", "obtained (date) / applied / not applied"),
        ("fire_licence", "Fire licence and factory layout approval (DIFE)", ""),
        ("esdd_rating", "ESDD checklist risk rating (High / Medium / Low)", ""),
        ("infrastructure", "Infrastructure project under ESRM s.3.6? (yes / no)", ""),
        ("etp", "Effluent treatment / emission controls", ""),
    ],
    "Offer_Bond": [
        ("bond_type", "Bond type", "fixed / floating coupon; zero-coupon; convertible; green; sukuk"),
        ("offer_type", "Offer", "private placement / public offer"),
        ("amount", "Issue size (Tk)", ""), ("face_value_unit", "Face value per bond (Tk)", ""),
        ("tenor", "Tenor (years)", ""), ("coupon", "Coupon / profit rate", "e.g. 10.5% fixed or reference rate + margin, floor / cap"),
        ("coupon_frequency", "Coupon frequency", "semi-annual / quarterly"),
        ("redemption", "Redemption", "e.g. 20% a year from year 3"),
        ("security", "Security", "secured (first charge, pari passu) / unsecured"),
        ("arranger", "Arranger / issue manager", ""), ("trustee", "Trustee", "BSEC-registered trustee"),
        ("rating_bond", "Issue rating (agency, grade)", ""), ("listing", "Listing (ATB / main board / none)", ""),
        ("investors", "Target investors", "banks, insurers, funds, high-net-worth"),
        ("call_put", "Call / put / conversion features", ""),
    ],
    "Offer_PE": [
        ("codename", "Project codename for the teaser", "the teaser never names the company, e.g. 'Project Delta'"),
        ("amount", "Amount sought (Tk)", ""), ("instrument", "Instrument", "ordinary shares; CCPS; redeemable preference; convertible note"),
        ("stake", "Stake offered (%)", ""), ("pre_money", "Indicative pre-money valuation (Tk)", "blank = the Value module range only"),
        ("investor_type", "Target investors", "PE / VC funds, strategic investors, DFIs; local or foreign"),
        ("primary_secondary", "Primary (new shares) / secondary (sale by sponsors)", ""),
        ("governance_rights", "Investor rights offered", "board seat, reserved matters, information rights"),
        ("exit", "Exit routes envisaged", "IPO in 3-5 years, strategic sale, sponsor buy-back"),
        ("timetable", "Process timetable", "teaser, NDA, CIM, management meetings, term sheet, due diligence, closing"),
    ],
    "Offer_IPO": [
        ("method", "Method", "fixed price / book building / QIO (SME platform) / RPO"),
        ("board", "Exchange board", "main board / SME platform"),
        ("shares_offered", "Shares offered", ""), ("offer_price", "Offer price or indicative range (Tk per share)", ""),
        ("amount", "Amount to be raised (Tk)", ""), ("post_issue_capital", "Post-issue paid-up capital (Tk)", ""),
        ("issue_manager", "Issue manager(s)", "BSEC-registered merchant bank"), ("underwriters", "Underwriters", ""),
        ("registrar", "Registrar to the issue", ""), ("auditor_ipo", "Auditor for the prospectus", "FRC / BSEC panel auditor"),
        ("valuer", "Valuation report by", ""),
        ("lock_in", "Sponsor / director lock-in", "per the 2025 Rules"),
        ("dividend_policy", "Dividend policy", ""),
        ("timetable", "Indicative timetable", "board resolution, BSEC filing, consent, subscription, listing"),
    ],
}

# the route-screen profile (field names of scripts/fundraise/routes.py PROFILE): the families run the screen on it
FUNDRAISING_FIELDS = ["company_type", "sector", "location", "is_industrial", "is_exporter", "cmsme_category",
                      "years_in_operation", "audited_years", "profitable_years", "panel_auditor", "paid_up_capital_bdt",
                      "post_issue_paid_up_bdt", "shareholders_equity_bdt", "total_debt_bdt", "total_tangible_assets_bdt",
                      "credit_rating", "cib_clean", "wilful_defaulter", "members_count", "directors_count",
                      "sponsor_holding_pct", "foreign_ownership_pct", "amount_bdt", "offer_size_bdt",
                      "offer_pct_of_post_issue_capital", "tenor_months", "debt_equity_ratio", "annual_turnover_bdt",
                      "shariah_compliant", "green_project", "investor_post_issue_holding_pct", "pie_size_tests_met", "prior_issue_funds_used_pct",
                      "proceeds_to_related_parties", "sme_foundation_recognised", "purpose"]


def _fundraising_rows():
    try:
        sys.path.insert(0, os.path.join(SCRIPTS, "fundraise"))
        import routes
        lab = {f: (label, kind) for f, label, kind, _ in routes.PROFILE}
        return [(f, lab[f][0], f"route screen field ({lab[f][1]})") for f in FUNDRAISING_FIELDS if f in lab]
    except Exception:  # noqa: BLE001
        return [(f, f, "route screen field") for f in FUNDRAISING_FIELDS]


KV["Fundraising_Profile"] = _fundraising_rows()

# table sheets: sheet -> [(column, guidance)]
TABLES = {
    "Shareholders": [("Name", ""), ("Type", "sponsor / director / institution / foreign / public"),
                     ("Shares", ""), ("Holding %", "0.40 = 40%"), ("Notes", "")],
    "Directors": [("Name", ""), ("Position", "Chairman / MD / director / independent director / nominee"),
                  ("Independent (Y/N)", ""), ("Experience", "years and background"), ("Other directorships", ""),
                  ("Shares held", "")],
    "Management": [("Name", ""), ("Role", ""), ("Years of experience", ""), ("Background", "")],
    "Use_of_Proceeds": [("Item", ""), ("Amount (Tk)", ""), ("Timing", ""), ("Notes", "")],
    "Security": [("Asset", ""), ("Charge", "registered mortgage / hypothecation / pledge / lien / guarantee"),
                 ("Market value (Tk)", ""), ("Forced sale value (Tk)", ""), ("Valuer and date", ""), ("Ranking", "first / pari passu / second")],
    "Existing_Debt": [("Lender", ""), ("Facility", ""), ("Limit (Tk)", ""), ("Outstanding (Tk)", ""), ("Rate", ""),
                      ("Maturity", ""), ("Security", ""), ("CIB status", "UC / SMA / SS / DF / BL")],
    "Customers_Suppliers": [("Name", ""), ("Type", "customer / supplier"), ("Share %", "0.25 = 25%"),
                            ("Years of relationship", ""), ("Notes", "contract / LOI")],
    "Legal_Matters": [("Matter", ""), ("Type", "litigation / claim / tax / regulatory"), ("Amount (Tk)", ""),
                      ("Status", ""), ("Assessment", "")],
    "Approvals": [("Approval / licence", ""), ("Authority", ""), ("Status", "obtained / applied / to apply"), ("Date", "")],
    "Advisers": [("Role", "arranger / issue manager / trustee / legal / auditor / valuer / registrar"), ("Name", "")],
    "Historical_Financials": [("Year", "FY2024 ..."), ("Revenue (Tk)", ""), ("Gross profit (Tk)", ""), ("EBITDA (Tk)", ""),
                              ("Profit after tax (Tk)", ""), ("Total assets (Tk)", ""), ("Total equity (Tk)", ""),
                              ("Total debt (Tk)", ""), ("Operating cash flow (Tk)", ""), ("Audited by / DVC", "")],
    "Capital_History": [("Date", ""), ("Shares allotted", ""), ("Form", "cash / bonus / other than cash"),
                        ("Paid-up after allotment (Tk)", "")],
    "Related_Parties": [("Party", ""), ("Relationship", ""), ("Transaction", ""), ("Amount (Tk)", ""), ("Year", "")],
    "Property": [("Asset", ""), ("Location", ""), ("Area / size", ""), ("Ownership", "owned / leased"),
                 ("Encumbrance", "mortgaged to ... / free")],
    "Exec_Compensation": [("Name and role", ""), ("Year", ""), ("Remuneration (Tk)", ""), ("Benefits", "")],
    "Material_Contracts": [("Contract", ""), ("Counterparty", ""), ("Date", ""), ("Key terms", "")],
}


def make_template(path):
    from xl import FILL_INPUT, F_INPUT, MUTED, font, header_band, setup_sheet
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet, rows in KV.items():
        ws = wb.create_sheet(sheet)
        setup_sheet(ws, f"Deal facts: {sheet.replace('_', ' ')}", "Blue on yellow = to be filled. Give the evidence for "
                    "each answer; facts without evidence print as 'to be confirmed'.", "",
                    widths={"A": 2, "B": 48, "C": 58, "D": 34, "E": 46})
        header_band(ws, 5, ["Item", "Answer", "Source / evidence", "Guidance"])
        for i, (k, lab, g) in enumerate(rows):
            r = 6 + i
            ws.cell(r, 1, k).font = font(MUTED, size=7)
            ws.cell(r, 2, lab).font = font()
            for col in (3, 4):
                c = ws.cell(r, col)
                c.font, c.fill = font(F_INPUT), FILL_INPUT
                c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(r, 5, g).font = font(MUTED, size=9, italic=True)
        ws.column_dimensions["A"].hidden = True
    for sheet, cols in TABLES.items():
        ws = wb.create_sheet(sheet)
        widths = {"A": 2}
        for j in range(len(cols) + 1):
            widths[chr(66 + j)] = 30 if j == 0 else 20
        setup_sheet(ws, f"Deal facts: {sheet.replace('_', ' ')}", "One row per item; the last column is the evidence.",
                    "", widths=widths)
        header_band(ws, 5, [c for c, _ in cols] + ["Source / evidence"])
        for j, (_, g) in enumerate(cols):
            ws.cell(4, 2 + j, g).font = font(MUTED, size=8, italic=True)
        for r in range(6, 26):
            for j in range(len(cols) + 1):
                c = ws.cell(r, 2 + j)
                c.font, c.fill = font(F_INPUT), FILL_INPUT
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def route_profile(data):
    """The Fundraising_Profile sheet as a routes.py profile (parsed by the screen's own types)."""
    sys.path.insert(0, os.path.join(SCRIPTS, "fundraise"))
    import routes
    raw = {k: e["value"] for k, e in (data["kv"].get("Fundraising_Profile") or {}).items()}
    raw.setdefault("company_name", ((data["kv"].get("Company") or {}).get("legal_name") or {}).get("value"))
    return {f: routes.parse(raw.get(f), routes.KIND[f]) for f in routes.KIND
            if routes.parse(raw.get(f), routes.KIND[f]) is not None}


def _clean(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def read(path):
    """{'kv': {sheet: {key: {'value', 'source', 'label'}}}, 'tables': {sheet: [ {col: value, ..., 'Source / evidence'} ]}}"""
    out = {"path": path, "kv": {}, "tables": {}}
    if not path or not os.path.exists(path):
        return out
    wb = openpyxl.load_workbook(path, data_only=True)
    for sheet, rows in KV.items():
        labels = {k: lab for k, lab, _ in rows}
        d = out["kv"][sheet] = {}
        if sheet not in wb.sheetnames:
            continue
        for row in wb[sheet].iter_rows(min_row=6, values_only=True):
            if row and row[0] in labels:
                v, src = _clean(row[2]), _clean(row[3] if len(row) > 3 else None)
                if v is not None:
                    d[row[0]] = {"value": v, "source": src, "label": labels[row[0]]}
    for sheet, cols in TABLES.items():
        names = [c for c, _ in cols] + ["Source / evidence"]
        rows = out["tables"][sheet] = []
        if sheet not in wb.sheetnames:
            continue
        for row in wb[sheet].iter_rows(min_row=6, min_col=2, max_col=1 + len(names), values_only=True):
            vals = [_clean(x) for x in row]
            if any(x is not None for x in vals):
                rows.append(dict(zip(names, vals)))
    return out


class Facts:
    """Read access with evidence tracking: get() returns the value, or 'to be confirmed' when missing; every call is
    logged so the QA step can list facts used without evidence."""
    TBC = "to be confirmed"

    def __init__(self, data):
        self.d = data
        self.used = {}

    def raw(self, sheet, key):
        return (self.d["kv"].get(sheet) or {}).get(key)

    def get(self, sheet, key, default=None):
        e = self.raw(sheet, key)
        if not e and default is not None:
            self.used[(sheet, key)] = {"value": default, "source": "verified model (default)"}
            return default
        self.used[(sheet, key)] = e
        if not e:
            return self.TBC
        return e["value"]

    def has(self, sheet, key):
        return bool(self.raw(sheet, key))

    def table(self, sheet):
        return list(self.d["tables"].get(sheet) or [])

    def missing(self):
        return [f"{s}.{k}" for (s, k), e in self.used.items() if not e]

    def no_evidence(self):
        out = [f"{s}.{k}" for (s, k), e in self.used.items() if e and not e.get("source")]
        for s, rows in self.d["tables"].items():
            out += [f"{s} row {i + 1}" for i, r in enumerate(rows) if not r.get("Source / evidence")]
        return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-template")
    ap.add_argument("--show")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[Capital] Deal-facts template: {make_template(a.make_template)}")
    if a.show:
        print(json.dumps(read(a.show), ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
