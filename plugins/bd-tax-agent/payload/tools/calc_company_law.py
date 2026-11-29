"""Company law – Companies Act 1994 (Act 18 of 1994, as amended to Act 24 of 2020) and RJSC fees.

Sources (read 11 Nov 2026):
- Companies Act 1994, bdlaws consolidated Bangla text (act-788), current to the Companies (Second
  Amendment) Act 2020 (Act 24 of 2020) [V]. Section numbers below are from that text.
- RJSC fee pages on roc.gov.bd ("নিবন্ধন ফি", "রিটার্ন ফাইলিংয়ের জন্য ফি", "নামের ছাড়পত্র আবেদন ফি"),
  last updated 26 Jul 2023 [V-office]. RJSC's online fee calculator (app.roc.gov.bd/psp/fee_calculator)
  is the final word on a given filing; whether VAT is added on top is not shown on these pages [verify].

Functions
- rjsc_registration_cost(company_type, authorized_capital, documents=None, names_applied=1)
- capital_fee(authorized_capital)            – registration fee on authorized capital (also used for
                                                an increase [verify RJSC practice for increases])
- articles_stamp_duty(authorized_capital)    – stamp duty on the articles (Stamp Act Sch. I via RJSC page)
- filing_fee(days_late=0, entity='company')  – fee per document, with the late-filing fee
- charge_filing_fee(secured_amount, foreign=False)
- filing_deadline(event, event_date)         – statutory deadline, form and section for a filing
- agm_deadline(incorporation_date, last_agm_date=None, year=None, extension_days=0)
- accounts_period_ok(period_end, agm_date, business_abroad=False)
- opc_check(paid_up_capital, prior_year_turnover=None)
- structure_check(company_type, members, directors, corporate_directors=0, subsidiary_of_public=False)
- director_loan_cap(paid_up_value_of_directors_shares)
- share_transfer_costs(consideration, cost, fmv=None, transferor='individual', holding_years=None)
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import calendar
import datetime as _dt
import math

import calc_capital_gains as _cg
import calc_land as _land
from calc_common import round2

LAKH = 100_000
CRORE = 10_000_000

# --- RJSC fees (roc.gov.bd, updated 26 Jul 2023) [V-office] ---------------------------------
NAME_CLEARANCE_FEE = 500            # per proposed name, private and public companies
MOA_STAMP = 2000                    # memorandum of association
DOC_FEE = {"company": 200, "foreign": 500, "trade_org": 400}   # per document filed in time
LATE_FEE_UP_TO_3_YEARS = 500        # per year or part of a year
LATE_FEE_OVER_3_YEARS = 700         # per year


def _date(d):
    if isinstance(d, _dt.datetime):
        return d.date()
    if isinstance(d, _dt.date):
        return d
    return _dt.date.fromisoformat(str(d))


def add_months(d, months):
    d = _date(d)
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return _dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def capital_fee(authorized_capital):
    """Registration fee on authorized capital (private and public companies):
    nil up to BDT 10 lakh; BDT 80 per lakh (or part) from 10 lakh to 50 lakh;
    BDT 130 per lakh (or part) above 50 lakh."""
    a = float(authorized_capital)
    fee = 0.0
    if a > 10 * LAKH:
        fee += math.ceil((min(a, 50 * LAKH) - 10 * LAKH) / LAKH) * 80
    if a > 50 * LAKH:
        fee += math.ceil((a - 50 * LAKH) / LAKH) * 130
    return round2(fee)


def articles_stamp_duty(authorized_capital):
    """Stamp duty on the articles: BDT 10,000 up to 40 lakh capital; 30,000 up to 12 crore; 50,000 above."""
    a = float(authorized_capital)
    if a <= 40 * LAKH:
        return 10_000.0
    if a <= 12 * CRORE:
        return 30_000.0
    return 50_000.0


def rjsc_registration_cost(company_type, authorized_capital=0.0, documents=None, names_applied=1):
    """company_type: 'private', 'opc', 'public' or 'foreign' (branch/liaison of a foreign company).
    documents: number of documents filed (default: private/OPC 6, public 8, foreign 6).
    OPC fees are taken as for a private company – the RJSC fee page has no OPC line [verify]."""
    t = company_type
    if t not in ("private", "opc", "public", "foreign"):
        raise ValueError("company_type must be private, opc, public or foreign")
    if t == "foreign":
        docs = documents or 6
        out = {"filing_fee": docs * DOC_FEE["foreign"], "memorandum_articles_fee": 3000.0,
               "name_clearance": 0.0, "capital_fee": 0.0, "moa_stamp": 0.0, "aoa_stamp": 0.0}
    else:
        docs = documents or (8 if t == "public" else 6)
        out = {"name_clearance": float(NAME_CLEARANCE_FEE * names_applied),
               "moa_stamp": float(MOA_STAMP), "aoa_stamp": articles_stamp_duty(authorized_capital),
               "filing_fee": float(docs * DOC_FEE["company"]), "capital_fee": capital_fee(authorized_capital),
               "memorandum_articles_fee": 0.0}
    out = {k: round2(v) for k, v in out.items()}
    out["total"] = round2(sum(out.values()))
    out["note"] = "RJSC fee pages (26 Jul 2023) [V-office]; confirm with the RJSC fee calculator; VAT [verify]"
    return out


def filing_fee(days_late=0, entity="company"):
    """Fee for one document: BDT 200 (company), 400 (trade organisation), 500 (foreign company) in time.
    Late (Companies Act s.350; RJSC page): BDT 500 per year or part for a delay up to 3 years; BDT 700
    per year where the delay exceeds 3 years. Reading used: every year of the delay at 700 once the
    delay exceeds 3 years (the page does not say whether the first 3 years stay at 500) [verify].
    A late fee does not remove the fine for the default itself (s.350)."""
    base = DOC_FEE[entity]
    if days_late <= 0:
        return {"base_fee": float(base), "late_fee": 0.0, "total": float(base)}
    years = math.ceil(days_late / 365)
    late = years * (LATE_FEE_UP_TO_3_YEARS if years <= 3 else LATE_FEE_OVER_3_YEARS)
    if entity == "foreign":
        late = 0  # no late-fee line for foreign companies on the RJSC page [verify]
    return {"base_fee": float(base), "late_fee": float(late), "years_late": years,
            "total": float(base + late)}


def charge_filing_fee(secured_amount, foreign=False):
    """Registration of a mortgage/charge/debenture (Form XVIII): up to 5 lakh BDT 250 (foreign 400);
    5-50 lakh: + BDT 200 (foreign 300) per 5 lakh or part; above 50 lakh: + BDT 100 (foreign 200)
    per 5 lakh or part."""
    a = float(secured_amount)
    base, mid, top = (400, 300, 200) if foreign else (250, 200, 100)
    fee = base
    if a > 5 * LAKH:
        fee += math.ceil((min(a, 50 * LAKH) - 5 * LAKH) / (5 * LAKH)) * mid
    if a > 50 * LAKH:
        fee += math.ceil((a - 50 * LAKH) / (5 * LAKH)) * top
    return float(fee)


# --- Statutory filing deadlines [V: Companies Act 1994] -----------------------------------------
# event: (days, form, section, what)
DEADLINES = {
    "registered_office": (28, "Form VI", "s.77(2)", "situation of registered office or change"),
    "special_resolution": (15, "Form VIII", "s.88(1)", "special/extraordinary resolution"),
    "authorised_capital_increase": (15, "Form IV", "s.56(1)", "increase of share capital/members"),
    "consolidation_subdivision": (15, "Form III", "s.54", "consolidation, sub-division, conversion to stock [RJSC page]"),
    "director_consent": (30, "Form IX", "s.93(2)", "director's consent to act"),
    "director_particulars": (14, "Form XII", "s.115(2)", "directors/manager particulars or change "
                             "(RJSC page says 15 days)"),
    "allotment": (60, "Form XV", "s.151(1)", "return of allotment"),
    "charge": (21, "Form XVIII", "s.159(1)", "particulars of mortgage/charge"),
    "charge_satisfaction": (21, "Form XXVIII", "RJSC page", "memorandum of satisfaction [verify section]"),
    "annual_return_after_agm": (21, "Schedule X", "s.36(3)", "annual list of members and summary"),
    "accounts_after_agm": (30, "Balance sheet + P&L (3 copies)", "s.190(1)", "audited accounts"),
    "auditor_acceptance": (30, "Form 23B", "s.210(2)", "auditor tells RJSC of acceptance (from notice)"),
    "share_certificates": (90, "-", "s.158(1)", "certificates ready after allotment/transfer registration"),
    "refusal_of_transfer": (30, "-", "s.38(4)", "notice of refusal to register a transfer"),
    "foreign_company_establishment": (30, "Forms XXXVI-XLII", "s.379(1)", "documents of a foreign company"),
    "opc_accounts_after_year_end": (180, "Financial statements", "s.392I(1)", "OPC accounts to RJSC"),
    "qualification_shares": (60, "-", "s.97(1)", "director takes qualification shares (or shorter per AoA)"),
}


def filing_deadline(event, event_date):
    if event not in DEADLINES:
        raise ValueError("event must be one of %s" % sorted(DEADLINES))
    days, form, sec, what = DEADLINES[event]
    return {"event": event, "due": _date(event_date) + _dt.timedelta(days=days), "days": days,
            "form": form, "section": sec, "what": what}


def agm_deadline(incorporation_date, last_agm_date=None, year=None, extension_days=0):
    """Latest AGM date (s.81(1)).
    First AGM: within 18 months of incorporation (no extension for the first AGM).
    Later AGMs: one in every calendar year, and not more than 15 months after the previous AGM.
    Registrar extension (applied for within 30 days after the time expires): up to 90 days but not
    beyond 31 December of the year the AGM belongs to; not for the first AGM."""
    inc = _date(incorporation_date)
    if last_agm_date is None:
        if extension_days:
            raise ValueError("no extension for the first AGM (s.81(1) second proviso)")
        return {"latest": add_months(inc, 18), "rule": "first AGM within 18 months of incorporation"}
    last = _date(last_agm_date)
    yr = year or (last.year + 1)
    latest = min(add_months(last, 15), _dt.date(yr, 12, 31))
    if extension_days:
        if extension_days > 90:
            raise ValueError("extension cannot exceed 90 days")
        latest = min(latest + _dt.timedelta(days=extension_days), _dt.date(yr, 12, 31))
    return {"latest": latest, "rule": "calendar-year AGM, max 15 months after the last one"}


def accounts_period_ok(period_end, agm_date, business_abroad=False, registrar_extension_months=0):
    """s.183(2): accounts laid at an AGM must run to a date not more than 9 months before the AGM
    (12 months if the company has business or interests outside Bangladesh); the Registrar may extend
    by up to 3 months."""
    months = (12 if business_abroad else 9) + min(registrar_extension_months, 3)
    return _date(period_end) >= add_months(agm_date, -months)


def opc_check(paid_up_capital, prior_year_turnover=None):
    """s.392C(1): OPC paid-up capital BDT 25 lakh to 5 crore, and annual turnover of the preceding
    financial year BDT 1 crore to 50 crore. s.392C(2): if BOTH paid-up capital and turnover exceed the
    upper limits, the OPC may convert to a private (or public) company. The turnover test cannot apply
    to a new OPC with no preceding year [verify RJSC practice]."""
    issues = []
    if paid_up_capital < 25 * LAKH:
        issues.append("paid-up capital below BDT 25 lakh")
    if paid_up_capital > 5 * CRORE:
        issues.append("paid-up capital above BDT 5 crore")
    if prior_year_turnover is not None:
        if prior_year_turnover < 1 * CRORE:
            issues.append("preceding-year turnover below BDT 1 crore")
        if prior_year_turnover > 50 * CRORE:
            issues.append("preceding-year turnover above BDT 50 crore")
    conversion = (prior_year_turnover is not None and paid_up_capital > 5 * CRORE
                  and prior_year_turnover > 50 * CRORE)
    return {"within_limits": not issues, "issues": issues, "may_convert": conversion}


def structure_check(company_type, members, directors, corporate_directors=0, subsidiary_of_public=False):
    """Minimum/maximum members and directors.
    private: 2-50 members (employees and joint holders counted as allowed by s.2(1)(t)); >= 2 directors,
             >= 3 if a subsidiary of a public company (s.90).
    public:  >= 7 members (s.5), >= 3 directors (s.90(1)).
    opc:     exactly 1 member, a natural person, who is the director (ss.392B, 392E).
    Directors must be natural persons (s.90(3))."""
    issues = []
    if corporate_directors:
        issues.append("only natural persons can be directors (s.90(3))")
    if company_type == "private":
        if members < 2:
            issues.append("private company needs at least 2 members (s.5)")
        if members > 50:
            issues.append("private company members limited to 50 excluding employees (s.2(1)(t))")
        need = 3 if subsidiary_of_public else 2
        if directors < need:
            issues.append("private company needs at least %d directors (s.90)" % need)
    elif company_type == "public":
        if members < 7:
            issues.append("public company needs at least 7 members (s.5)")
        if directors < 3:
            issues.append("public company needs at least 3 directors (s.90(1))")
    elif company_type == "opc":
        if members != 1:
            issues.append("OPC has exactly one shareholder, a natural person (s.2(1)(khakha))")
        if directors != 1:
            issues.append("the sole shareholder is the director (s.392E)")
    else:
        raise ValueError("company_type must be private, public or opc")
    return {"ok": not issues, "issues": issues}


def director_loan_cap(paid_up_value_of_directors_shares):
    """s.103(1) second proviso: where a loan to a director is allowed (private company not a subsidiary
    of a public company, a bank, or holding-to-subsidiary; board sanction + general meeting approval +
    disclosure in the balance sheet), the total may not exceed 50% of the paid-up value of the shares
    held in the director's own name."""
    return round2(0.5 * paid_up_value_of_directors_shares)


def share_transfer_costs(consideration, cost, fmv=None, transferor="individual", holding_years=None):
    """Stamp duty on the transfer instrument (1.5% of consideration, Stamp Act Sch. I via calc_land) and
    the transferor's capital gains tax (ITA s.58: higher of consideration and FMV, minus cost;
    Seventh Schedule rates via calc_capital_gains). Unlisted shares are 'other' assets."""
    stamp = _land.stamp_duty("share_transfer", consideration)
    g = _cg.gain(consideration, cost, fmv)
    taxpayer = "individual" if transferor == "individual" else "company"
    cgt = _cg.capital_gains_tax(taxpayer, "other", g, holding_years=holding_years)
    return {"stamp_duty": stamp, "gain": g, "capital_gains": cgt,
            "transfer_price_used": round2(max(consideration, fmv or 0.0))}
