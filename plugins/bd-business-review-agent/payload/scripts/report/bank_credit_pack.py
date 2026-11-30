"""Reporting module (5): bank credit pack for a Bangladeshi bank, from a Plan engagement.

What a bank in Bangladesh needs from the borrower to rate and approve a loan (references/bangladesh/
bank-lending-requirements.md):
  * the data and the 16 quantitative ratios of Bangladesh Bank's Internal Credit Risk Rating System (ICRRS, BRPD
    Circular 16/2018 as amended), for the last three audited years and every projected year, with the ratios the
    bank is likely to rate weak flagged for a written explanation (ICRRS para 1.10 c);
  * the ICRRS qualitative scorecard, pre-filled from facts the firm knows, as an INDICATIVE score only (the bank's
    relationship manager scores it; the quantitative score needs Bangladesh Bank's sector benchmarks, which banks
    hold);
  * a repayment schedule for a term facility (equal principal or equal instalments, grace period, monthly or
    quarterly) and the drawing power of a cash-credit / overdraft line against hypothecated stock and receivables;
  * a loan-classification risk test (BRPD Circular 15/2024): any quarter where operating cash flow is below
    principal and interest, which caps the bank's classification at Sub-standard;
  * the rule checks the bank will apply (audited statements within 18 months, ICAB DVC on each audited year, current
    portion of long-term loans and interest shown separately, audited balance sheet = the plan's opening balances).

Reads only hand-offs (projection.json, with the 31_Audited_History and 32_Bank_Credit tabs passed through by the
engine). Writes <engagement>/3_Plan/<engagement>_Bank_Credit_Pack_<CCY>.xlsx (formula-driven) and
_handoff/bank_credit.json, which the lender package reads for its Bangladesh Bank section.

    python scripts/report/bank_credit_pack.py <engagement_root>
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

import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402
from stamp import reporting_stamp  # noqa: E402

SC = ("Base", "Downside", "Upside")
SCREEN = os.path.join(ROOT, "config", "icrrs-screening.json")
ICRRS_EXEMPT_SMALL = 5_000_000   # para 1.5 b as substituted by BRPD CL 05/2021: small enterprises < BDT 50 lac,
ICRRS_EXEMPT_SMALL_MFG = 10_000_000  # ... and small enterprises in manufacturing < BDT 1 crore
NON_MFG_SECTORS = {"Trade and commerce", "Housing and construction", "Hospitals and clinics", "Telecommunication",
                   "Other service"}
STALE_MONTHS = 18                # para 1.11 c

# Financial data lines: key, label. Audited years come from 31_Audited_History (same keys); projected years from the
# Plan engine's annual results (see projected_column).
LINES = [
    ("revenue", "Net sales / revenue"), ("cogs", "Cost of goods sold"), ("operating_profit", "Operating profit (EBIT)"),
    ("depreciation", "Depreciation and amortisation"), ("interest_expense", "Financial (interest) expense"),
    ("net_profit", "Net profit after tax"),
    ("cash", "Cash and cash equivalents"), ("securities", "Easily marketable securities"),
    ("receivables", "Trade receivables"), ("inventory", "Inventory"), ("current_assets", "Total current assets"),
    ("intangibles", "Intangible assets"), ("total_assets", "Total assets"),
    ("cpltd", "Current portion of long-term loans"), ("short_term_debt", "Short-term borrowings (OD / CC / revolver)"),
    ("current_liabilities", "Total current liabilities"), ("long_term_debt", "Long-term loans (excl. current portion)"),
    ("total_equity", "Total equity"), ("cfo", "Cash flow from operating activities"),
    ("cfi", "Cash flow from investing activities"),
]
META = [("audit_status", "Audit status"), ("auditor", "Audit firm"), ("report_date", "Audit report date"),
        ("dvc", "ICAB Document Verification Code (DVC)")]
DERIVED = [  # key, label, Excel expression over line keys (row refs), python lambda over a column dict
    ("financial_debt", "Financial debt (interest-bearing)", "{cpltd}+{short_term_debt}+{long_term_debt}"),
    ("tnw", "Tangible net worth (equity - intangibles)", "{total_equity}-{intangibles}"),
    ("ebitda", "EBITDA (operating profit + depreciation)", "{operating_profit}+{depreciation}"),
    ("debt_service", "Debts to be serviced (interest + current portion of long-term loans)",
     "{interest_expense}+{cpltd}"),
    ("operating_assets", "Operating assets (total assets - cash - securities)", "{total_assets}-{cash}-{securities}"),
    ("net_operating_assets", "Net operating assets (operating assets - non-interest-bearing liabilities)",
     "{operating_assets}-({total_assets}-{total_equity}-{financial_debt})"),
]
# ICRRS quantitative indicators (para 2.2): id, label, group, weight, numerator, denominator, kind ("avg" = average of
# this and last year's balance for the denominator), format
RATIOS = [
    ("DTN", "Debt to tangible net worth", "Leverage", 7, "financial_debt", "tnw", None, "x"),
    ("DTA", "Debt to total assets", "Leverage", 3, "financial_debt", "total_assets", "avg", "x"),
    ("CR", "Current ratio", "Liquidity", 7, "current_assets", "current_liabilities", None, "x"),
    ("CASH", "Cash ratio", "Liquidity", 3, "cash+securities", "current_liabilities", None, "x"),
    ("NPM", "Net profit margin", "Profitability", 5, "net_profit", "revenue", None, "pct"),
    ("ROA", "Return on assets", "Profitability", 3, "net_profit", "total_assets", "avg", "pct"),
    ("OPOA", "Operating profit to operating assets", "Profitability", 2, "operating_profit", "operating_assets", "avg", "pct"),
    ("IC", "Interest coverage", "Coverage", 3, "operating_profit", "interest_expense", None, "x"),
    ("DSCR", "Debt service coverage", "Coverage", 5, "ebitda", "debt_service", None, "x"),
    ("FDOCF", "Financial debt to operating cash flow", "Coverage", 4, "financial_debt", "cfo", None, "x"),
    ("CCR", "Cash flow coverage", "Coverage", 3, "cfo", "debt_service", None, "x"),
    ("STD", "Stock turnover days", "Operational efficiency", 4, "inventory*360", "cogs", None, "days"),
    ("TDCD", "Trade debtor collection days", "Operational efficiency", 3, "receivables*360", "revenue", None, "days"),
    ("AT", "Asset turnover", "Operational efficiency", 3, "revenue", "total_assets", "avg", "x"),
    ("OCFS", "Operating cash flow to sales", "Earning quality", 3, "cfo", "revenue", None, "pct"),
    ("CAR", "Cash-flow-based accrual ratio", "Earning quality", 2, "net_profit-(cfo+cfi)", "net_operating_assets", "avg", "pct"),
]
SECTORS = ["RMG", "Textile", "Food and allied", "Pharmaceutical", "Chemical", "Fertilizer", "Cement", "Ceramic",
           "Ship building", "Ship breaking", "Jute mills", "Steel engineering", "Power and gas", "Other industry",
           "Trade and commerce", "Agro-based and agro-processing", "Housing and construction", "Hospitals and clinics",
           "Telecommunication", "Other service"]


# ------------------------------------------------------------------------------------------------ helpers
def num(v):
    if v in (None, ""):
        return None
    try:
        return float(str(v).replace(",", "")) if not isinstance(v, (int, float)) else float(v)
    except ValueError:
        return None


def yes(v):
    return str(v or "").strip().lower() in ("yes", "y", "true", "1")


def fy_end(label):
    """'FY2027' -> 30 Jun 2027 (Bangladesh income year)."""
    y = int(re.sub(r"\D", "", str(label))[:4])
    return dt.date(y, 6, 30)


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month) + (b.day - a.day) / 31.0


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def projected_column(pj, y, scen="Base"):
    """ICRRS data for projected FY y from the Plan engine's results. The current portion of long-term loans is the
    principal scheduled in the 12 months after the year-end (for the last year: the last 12 months' repayment)."""
    A = pj["scenarios"][scen]["annual"][y]
    mo = pj["scenarios"][scen]["monthly"]
    per = pj["periods"]
    end = max(i for i, p in enumerate(per, start=1) if (int(p[:4]) + (1 if int(p[5:]) >= 7 else 0)) == int(y))
    nxt = mo["term_repay"][end + 1:end + 13]
    cpltd = sum(nxt) if len(nxt) == 12 else min(A["term_loan"], sum(mo["term_repay"][max(1, end - 11):end + 1]))
    cpltd = min(cpltd, A["term_loan"])
    g = lambda k: float(A.get(k, 0.0) or 0.0)  # noqa: E731
    col = {
        "revenue": g("revenue"), "cogs": g("cogs"), "operating_profit": g("ebit"), "depreciation": g("depreciation"),
        "interest_expense": g("interest_exp"), "net_profit": g("net_income"), "cash": g("cash"), "securities": 0.0,
        "receivables": g("ar"), "inventory": g("inventory"),
        "current_assets": g("cash") + g("ar") + g("inventory") + g("prepaid_bal") + g("other_recv") + g("retention"),
        "intangibles": 0.0, "total_assets": g("total_assets"), "cpltd": cpltd, "short_term_debt": g("revolver"),
        "current_liabilities": (g("ap") + g("tax_payable") + g("wppf_payable") + g("deferred_rev") + g("revolver")
                                + cpltd),
        "long_term_debt": g("term_loan") - cpltd, "total_equity": g("total_equity"), "cfo": g("cfo"), "cfi": g("cfi"),
    }
    return col


def derive(c):
    d = dict(c)
    d["financial_debt"] = d["cpltd"] + d["short_term_debt"] + d["long_term_debt"]
    d["tnw"] = d["total_equity"] - d["intangibles"]
    d["ebitda"] = d["operating_profit"] + d["depreciation"]
    d["debt_service"] = d["interest_expense"] + d["cpltd"]
    d["operating_assets"] = d["total_assets"] - d["cash"] - d["securities"]
    d["net_operating_assets"] = d["operating_assets"] - (d["total_assets"] - d["total_equity"] - d["financial_debt"])
    return d


def _term(expr, d):
    return eval(re.sub(r"[a-z_]+", lambda m: repr(d[m.group(0)]), expr))  # noqa: S307 - expressions are constants above


def ratio_values(cols):
    """{ratio: [value or None per column]} -- None = not meaningful (zero or negative denominator)."""
    out = {}
    for rid, _, _, _, nu, de, kind, _ in RATIOS:
        vals = []
        for i, d in enumerate(cols):
            den = d[de]
            if kind == "avg" and i > 0:
                den = (cols[i - 1][de] + d[de]) / 2
            n_ = _term(nu, d)
            ok = den not in (None, 0) and not (rid in ("FDOCF",) and den <= 0)
            vals.append(n_ / den if ok else None)
        out[rid] = vals
    return out


def screen(rid, v, th):
    if v is None:
        return "n/m"
    t = th[rid]
    if t["better"] == "higher":
        return "Weak" if v < t["weak"] else ("Watch" if v < t["watch"] else "OK")
    return "Weak" if v > t["weak"] else ("Watch" if v > t["watch"] else "OK")


# ------------------------------------------------------------------------------------------------ qualitative
def qualitative(bc, cols, labels, as_of):
    """ICRRS qualitative scorecard (para 3.3). Returns rows: area, item, fact, points (None = not assessed), max,
    basis. Indicative only: the bank's relationship manager scores it."""
    rows = []

    def add(area, item, mx, fact, pts, basis):
        rows.append({"area": area, "item": item, "max": mx, "fact": fact, "points": pts, "basis": basis})

    def band(v, bands):
        for lo, p in bands:
            if v >= lo:
                return p
        return bands[-1][1]

    a = num(bc.get("times_adversely_classified_3y"))
    add("Performance behaviour", "Times adversely classified (SS / DF / BL), last 3 years", 5, a,
        None if a is None else {0: 5, 1: 4, 2: 3, 3: 1}.get(int(a), 0), "client / CIB report")
    r = num(bc.get("times_rescheduled_3y"))
    add("Performance behaviour", "Times rescheduled / restructured, last 3 years", 4, r,
        None if r is None else {0: 4, 1: 3, 2: 2, 3: 1}.get(int(r), 0), "client / CIB report")
    s = bc.get("suppliers_paid_regularly")
    add("Performance behaviour", "Paid suppliers / creditors regularly in the last year", 1, s,
        None if s in (None, "") else (1 if yes(s) else 0), "client")
    aud = [i for i, l in enumerate(labels) if l.startswith("FY") and cols[i].get("_audited")]
    if len(aud) >= 2 and cols[aud[-2]]["revenue"]:
        g = cols[aud[-1]]["revenue"] / cols[aud[-2]]["revenue"] - 1
        add("Business and industry", "Sales growth (latest audited year)", 2, f"{g:.1%}",
            2 if g > 0.10 else (1 if g >= 0.05 else 0), f"audited {labels[aud[-2]]} -> {labels[aud[-1]]}")
    else:
        add("Business and industry", "Sales growth (latest audited year)", 2, None, None, "needs two audited years")
    ye = num(bc.get("year_established"))
    if ye:
        age = as_of.year - ye
        add("Business and industry", "Age of business", 2, f"{age:.0f} years",
            band(age, [(10.0001, 2), (7, 1.5), (5, 1), (4, 0.5), (-1e9, 0)]), f"established {int(ye)}")
    else:
        add("Business and industry", "Age of business", 2, None, None, "year_established not given")
    ip = str(bc.get("industry_prospects") or "").strip().lower()
    ipm = {"growing low volatility": 1, "growing and low volatility": 1, "stable": 0.75,
           "growing high volatility": 0.5, "growing but high volatility": 0.5, "declining": 0}
    add("Business and industry", "Industry prospects (5 years)", 1, ip or None, ipm.get(ip), "firm's assessment")
    er = str(bc.get("external_rating_grade") or "").strip().lower()
    erp = None if not er else (0 if er == "unrated" else ({"1": 2, "2": 1.5, "3": 1.5}.get(er, 0.5)))
    add("Business and industry", "Long-term external credit rating (BB grade)", 2, er or None, erp, "ECAI rating mapped to BB grade")
    me = num(bc.get("mgmt_experience_years"))
    add("Management", "Senior management experience in the line of business", 2, me,
        None if me is None else (2 if me > 10 else (1 if me >= 5 else 0)), "MD and next two tiers")
    sp = str(bc.get("succession_plan") or "").strip().lower()
    add("Management", "Succession plan", 2, sp or None,
        {"capable": 2, "yes": 2, "questionable": 1, "none": 0, "no": 0}.get(sp), "firm's assessment")
    at = str(bc.get("auditor_type") or "").strip().lower()
    add("Management", "Auditing firm", 2, at or None,
        {"recognized": 2, "recognised": 2, "bsec listed": 2, "other": 1, "unaudited": 0}.get(at),
        "recognised = BSEC-panel auditor")
    ac = bc.get("auditor_changed_4y")
    add("Management", "Change of external auditor in the last 4 years", 1, ac, None,
        "fact shown, not scored: the guideline prints Yes = 1 / No = 0, which reads as a misprint")
    ps = str(bc.get("primary_security") or "").strip().lower()
    add("Security", "Primary security", 2, ps or None,
        {"fully pledged": 2, "hypothecation 1st charge": 1.5, "hypothecation pari passu": 1.5, "2nd charge": 1,
         "none": 0}.get(ps), "registered charge per RJSC")
    co = str(bc.get("collateral") or "").strip().lower()
    add("Security", "Collateral", 2, co or None,
        {"mortgage city corporation": 2, "mortgage prime area": 2, "mortgage pourashava": 1.5, "mortgage semi-urban": 1.5,
         "mortgage union parishad": 1.5, "equitable mortgage": 1, "plant and machinery": 1, "none": 0}.get(co),
        "registered mortgage location")
    ecv, exp = num(bc.get("eligible_collateral_value")), num(bc.get("total_exposure"))
    if ecv is not None and exp:
        cov = ecv / exp
        add("Security", "Eligible collateral / total loans", 5, f"{cov:.0%}",
            band(cov, [(1.000001, 5), (0.8, 4), (0.7, 3), (0.5, 2), (-1e9, 0)]), "forced sale value (BRPD 14/2012)")
    else:
        add("Security", "Eligible collateral / total loans", 5, None, None, "eligible_collateral_value and total_exposure needed")
    gt = str(bc.get("guarantee_type") or "").strip().lower()
    add("Security", "Type of guarantee", 2, gt or None,
        {"government": 2, "bank": 2, "strong corporate": 1.5, "personal": 1, "corporate": 1, "none": 0}.get(gt),
        "personal guarantees of directors = 1")
    cd = str(bc.get("account_conduct") or "").strip().lower()
    add("Relationship", "Account conduct", 3, cd or None,
        {"faultless over 3 years": 3, "faultless under 3 years": 2, "some late payments": 1, "frequent past dues": 0}.get(cd),
        "bank statement / CIB")
    for item, key in (("Compliance with environmental rules and covenants", "env_compliance"),
                      ("Corporate governance (independence of management)", "corporate_governance")):
        v = bc.get(key)
        add("Compliance", item, 1, v, None if v in (None, "") else (1 if yes(v) or str(v).lower() == "good" else 0), "")
    return rows


# ------------------------------------------------------------------------------------------------ facility
def term_schedule(amount, rate, tenor_m, grace_m, freq_m, method, start):
    """Repayment schedule of a term loan. Interest is paid every period (also in the grace period). Returns rows."""
    n_per = tenor_m // freq_m
    n_inst = (tenor_m - grace_m) // freq_m
    g_per = grace_m // freq_m
    r = rate * freq_m / 12
    y, m = map(int, str(start)[:7].split("-"))
    rows, bal = [], amount
    emi = amount * r / (1 - (1 + r) ** -n_inst) if method == "emi" and r else amount / n_inst
    for k in range(1, n_per + 1):
        m += freq_m
        while m > 12:
            y, m = y + 1, m - 12
        intr = bal * r
        if k <= g_per:
            prin = 0.0
        elif method == "emi":
            prin = emi - intr if k < n_per else bal
        else:
            prin = amount / n_inst if k < n_per else bal
        prin = min(prin, bal)
        rows.append({"k": k, "period": f"{y:04d}-{m:02d}", "opening": bal, "interest": intr, "principal": prin,
                     "payment": intr + prin, "closing": bal - prin})
        bal -= prin
    return rows


def drawing_power(pj, limit, m_stock, m_recv, scen="Base"):
    mo, per = pj["scenarios"][scen]["monthly"], pj["periods"]
    out = []
    for t, p in enumerate(per, start=1):
        dp = min(limit, mo["inventory"][t] * (1 - m_stock) + mo["ar"][t] * (1 - m_recv))
        out.append({"period": p, "inventory": mo["inventory"][t], "receivables": mo["ar"][t], "dp": dp,
                    "used": mo["revolver"][t], "excess": max(0.0, mo["revolver"][t] - dp)})
    return out


def classification_risk(pj):
    """BRPD Circular 15/2024 para 6(b)(2): 'cash flow less than repayment of principal and interest' caps the class at
    Sub-standard. Tested on the trailing 12 months at each quarter-end from month 12, per scenario: cash available for
    debt service = operating cash flow + interest paid (the engine's operating cash flow is after interest)."""
    out = {}
    per = pj["periods"]
    for s in SC:
        mo = pj["scenarios"][s]["monthly"]
        rows = []
        for t in range(12, len(per) + 1):
            if int(per[t - 1][5:]) % 3:
                continue
            w = range(t - 11, t + 1)
            cfo = sum(mo["cfo"][i] for i in w)
            intr = sum(mo["interest_exp"][i] for i in w)
            prin = sum(mo["term_repay"][i] for i in w)
            earn = sum(mo["ebitda"][i] - mo["cash_taxes"][i] for i in w)
            due = intr + prin
            rows.append({"period": per[t - 1], "cfo": cfo, "interest": intr, "principal": prin, "ebitda_less_tax": earn,
                         "cover": (cfo + intr) / due if due else None, "short": due > 0 and cfo + intr < due,
                         "earnings_cover": earn / due if due else None, "earnings_short": due > 0 and earn < due})
        out[s] = rows
    return out


# ------------------------------------------------------------------------------------------------ build
def build(root, overrides=None):
    pj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
    bc = dict(pj.get("bank_credit") or {})
    bc.update(overrides or {})
    hist = pj.get("audited_history") or {}
    th = json.load(open(SCREEN, encoding="utf-8"))
    ccy, eng = pj["currency"], pj["engagement"]
    as_of = dt.date.fromisoformat(str(bc.get("analysis_date") or pj["generated"])[:10])
    checks = []

    # ---- columns: audited years (oldest first), then projected years (Base)
    aud_labels = sorted({k for line in hist.values() for k in line}, key=lambda s: re.sub(r"\D", "", s))
    cols, labels, kinds = [], [], []
    for yl in aud_labels:
        c = {k: num(hist.get(k, {}).get(yl)) for k, _ in LINES}
        missing = [k for k, v in c.items() if v is None]
        for k in missing:
            c[k] = 0.0
        c["_audited"] = True
        c["_meta"] = {k: hist.get(k, {}).get(yl) for k, _ in META}
        c["_missing"] = missing
        cols.append(c)
        labels.append(yl)
        kinds.append("Audited" if str(c["_meta"].get("audit_status") or "Audited").lower().startswith("audit") else
                     str(c["_meta"].get("audit_status")))
    for y in sorted(pj["scenarios"]["Base"]["annual"]):
        c = projected_column(pj, y)
        c["_audited"] = False
        cols.append(c)
        labels.append(f"FY{y}")
        kinds.append("Projected" if pj["fofi_type"] == "projection" else "Forecast")
    D = [derive({k: c[k] for k, _ in LINES}) for c in cols]
    R = ratio_values(D)
    flags = {rid: [screen(rid, v, th["ratios"]) for v in R[rid]] for rid in R}

    # ---- rule checks the bank will apply
    sector = str(bc.get("sector") or "").strip()
    checks.append(chk("ICRRS sector template", "PASS" if sector in SECTORS else "FAIL",
                      sector if sector in SECTORS else f"'{sector or 'blank'}' is not one of the 20 ICRRS sectors: "
                      + "; ".join(SECTORS), "para 1.7"))
    exp = num(bc.get("total_exposure"))
    cms = str(bc.get("cmsme_category") or "").strip().lower()
    mfg = sector in SECTORS and sector not in NON_MFG_SECTORS
    lim = ICRRS_EXEMPT_SMALL_MFG if mfg else ICRRS_EXEMPT_SMALL
    if cms in ("cottage", "micro", "small") and exp is not None and exp < lim:
        checks.append(chk("ICRRS applies", "INFO", f"{cms} enterprise{' in manufacturing' if mfg else ''} with total "
                                                   f"exposure {exp:,.0f} < {lim:,.0f}: outside ICRRS (the bank uses its "
                                                   "own SME scoring)", "para 1.5 b (BRPD CL 05/2021)"))
    else:
        checks.append(chk("ICRRS applies", "PASS" if exp is not None else "REVIEW",
                          f"total exposure {exp:,.0f} {ccy}; CMSME category {cms or 'not given'}" if exp is not None else
                          "total_exposure not given (32_Bank_Credit)", "para 1.5 b"))
    aud_idx = [i for i, c in enumerate(cols) if c["_audited"]]
    if not aud_idx:
        checks.append(chk("Audited financial statements", "FAIL",
                          "No audited years in 31_Audited_History: the bank can rate a new company on projections only, "
                          "and the rating can be no better than Marginal", "para 1.11 a"))
    else:
        last = aud_idx[-1]
        age = months_between(fy_end(labels[last]), as_of)
        checks.append(chk("Latest audited statements within 18 months", "PASS" if age <= STALE_MONTHS else "FAIL",
                          f"{labels[last]} year-end {fy_end(labels[last]):%d %b %Y}, {age:.0f} months before the analysis "
                          f"date {as_of:%d %b %Y}" + ("" if age <= STALE_MONTHS else
                                                     ": the rating can be no better than Marginal; give up-to-date "
                                                     "unaudited statements too"), "para 1.11 c"))
        checks.append(chk("Three years of audited data", "PASS" if len(aud_idx) >= 3 else "REVIEW",
                          f"{len(aud_idx)} audited year(s): {', '.join(labels[i] for i in aud_idx)}", "para 3.4"))
        own = str(bc.get("ownership_type") or "").lower()
        for i in aud_idx:
            m = cols[i]["_meta"]
            st_ = str(m.get("audit_status") or "")
            if not st_.lower().startswith("audit"):
                ok = own.startswith(("sole", "proprietor", "partner"))
                checks.append(chk(f"{labels[i]} audit status", "REVIEW" if ok else "FAIL",
                                  f"'{st_}': " + ("a proprietorship / partnership may give unaudited statements; the bank "
                                                  "checks them against bank statements" if ok else
                                                  "a company must give audited statements"), "para 1.11 e"))
                continue
            dvc = re.sub(r"\D", "", str(m.get("dvc") or ""))
            checks.append(chk(f"{labels[i]} ICAB DVC", "PASS" if len(dvc) == 18 else "FAIL",
                              f"DVC {m.get('dvc')}" if len(dvc) == 18 else
                              f"'{m.get('dvc') or 'none'}': banks verify audited statements through ICAB's Document "
                              "Verification System; record the 18-digit code printed on the signed statements",
                              "BB circular on ICAB DVS (see references)"))
            if cols[i]["_missing"]:
                checks.append(chk(f"{labels[i]} data complete", "FAIL", "missing: " + ", ".join(cols[i]["_missing"]),
                                  "para 3.2"))
            if D[i]["long_term_debt"] > 0 and not D[i]["cpltd"]:
                checks.append(chk(f"{labels[i]} current portion of long-term loans", "FAIL",
                                  "long-term loans but no current portion: the bank needs the split to compute DSCR",
                                  "para 3.2 a"))
            if D[i]["financial_debt"] > 0 and not D[i]["interest_expense"]:
                checks.append(chk(f"{labels[i]} interest expense", "FAIL", "borrowings but no financial expense shown",
                                  "para 3.2 c"))
        # audited latest year-end = the plan's opening balance sheet
        mo = pj["scenarios"]["Base"]["monthly"]
        L = D[last]
        pairs = [("cash", L["cash"], mo["cash"][0]), ("receivables", L["receivables"], mo["ar"][0]),
                 ("inventory", L["inventory"], mo["inventory"][0]), ("total assets", L["total_assets"], mo["total_assets"][0]),
                 ("total equity", L["total_equity"], mo["total_equity"][0]),
                 ("term loans", L["cpltd"] + L["long_term_debt"], mo["term_loan"][0]),
                 ("short-term borrowings", L["short_term_debt"], mo["revolver"][0])]
        bad = [f"{k} {a:,.0f} vs plan {b:,.0f}" for k, a, b in pairs if abs(a - b) > 1]
        checks.append(chk(f"{labels[last]} audited balance sheet = the plan's opening balances", "PASS" if not bad else "FAIL",
                          "cash, receivables, inventory, total assets, equity, borrowings agree" if not bad else "; ".join(bad),
                          "consistency"))

    weak = [(rid, labels[i], R[rid][i], flags[rid][i]) for rid in R for i in range(len(labels))
            if flags[rid][i] in ("Weak", "Watch")]
    checks.append(chk("Ratios likely to be rated weak", "PASS" if not weak else "REVIEW",
                      f"{len(weak)} flagged (firm screening levels, config/icrrs-screening.json): each needs a written "
                      "explanation of how the risk is mitigated" if weak else "none flagged", "para 1.10 c"))

    # ---- facility: term schedule and / or drawing power
    sched, dpw = None, None
    amt = num(bc.get("term_amount"))
    if amt:
        method = "emi" if str(bc.get("term_method") or "").lower().startswith(("emi", "equal instal", "annuity")) else "equal_principal"
        freq = 3 if str(bc.get("term_frequency") or "quarterly").lower().startswith("q") else 1
        sched = {"amount": amt, "rate": num(bc.get("term_rate")), "tenor_months": int(num(bc.get("term_tenor_months"))),
                 "grace_months": int(num(bc.get("term_grace_months")) or 0), "freq_months": freq, "method": method,
                 "start": str(bc.get("term_start"))[:7]}
        sched["rows"] = term_schedule(sched["amount"], sched["rate"], sched["tenor_months"], sched["grace_months"], freq,
                                      method, sched["start"])
        mo_ = pj["scenarios"]["Base"]["monthly"]
        # new term borrowing = rise in the term-loan balance plus the principal repaid in the month
        drawn = sum(max(0.0, mo_["term_loan"][t] - mo_["term_loan"][t - 1] + mo_["term_repay"][t])
                    for t in range(1, len(mo_["term_loan"])))
        checks.append(chk("Requested term loan is in the projection", "PASS" if drawn >= amt - 1 else "REVIEW",
                          f"projection draws {drawn:,.0f} {ccy} of term debt; request {amt:,.0f}"
                          + ("" if drawn >= amt - 1 else ": the projected DSCR does not include this loan -- add its "
                             "drawdown and repayments to the plan before relying on the coverage figures"), "consistency"))
    lim = num(bc.get("cc_limit"))
    if lim:
        ms, mr = num(bc.get("cc_margin_stock")), num(bc.get("cc_margin_receivables"))
        ms = 0.25 if ms is None else ms
        mr = 0.25 if mr is None else mr
        rows = drawing_power(pj, lim, ms, mr)
        over = [r for r in rows if r["excess"] > 1]
        dpw = {"limit": lim, "margin_stock": ms, "margin_receivables": mr, "rows": rows,
               "months_over": [r["period"] for r in over], "peak_use": max(r["used"] for r in rows),
               "min_headroom": min(r["dp"] - r["used"] for r in rows)}
        checks.append(chk("Cash-credit use within drawing power (Base)", "PASS" if not over else "REVIEW",
                          f"limit {lim:,.0f}; margins stock {ms:.0%}, receivables {mr:.0%}; "
                          + ("use within drawing power every month" if not over else
                             f"use above drawing power in {len(over)} month(s): {', '.join(r['period'] for r in over[:6])}"
                             + (" ..." if len(over) > 6 else "")), "bank sanction terms"))
    cr = classification_risk(pj)
    for s in SC:
        # two readings of "cash flow": operating cash flow (after working capital) and earnings cash flow (EBITDA less
        # cash taxes, the covenant basis). Short on earnings = FAIL in Base; short on operating cash flow only = REVIEW
        # (a working-capital build the bank will want to see funded by the line).
        short = [r["period"] for r in cr[s] if r["short"]]
        eshort = [r["period"] for r in cr[s] if r["earnings_short"]]
        lst = lambda xs: ", ".join(xs[:6]) + (" ..." if len(xs) > 6 else "")  # noqa: E731
        if eshort:
            res_, det = ("FAIL" if s == "Base" else "REVIEW"), (
                f"EBITDA less cash taxes below principal and interest in {lst(eshort)}: under BRPD Circular 15/2024 the "
                "bank must classify the loan no better than Sub-standard while this lasts")
        elif short:
            res_, det = "REVIEW", (
                f"earnings cover debt service every quarter, but operating cash flow (after working capital) is below "
                f"principal and interest in {lst(short)}: explain to the bank how the working-capital build is funded "
                "(the cash-credit line) and when it reverses")
        else:
            res_, det = "PASS", "operating cash flow and earnings both cover principal and interest every quarter"
        checks.append(chk(f"{s}: cash flow covers principal and interest (TTM, quarter-ends)", res_, det,
                          "BRPD 15/2024 para 6(b)(2)"))
    qual = qualitative(bc, cols, labels, as_of)
    q_pts = sum(r["points"] for r in qual if r["points"] is not None)
    q_max = sum(r["max"] for r in qual if r["points"] is not None)

    res = {"module": "Reporting", "engagement": eng, "client": pj["client"], "currency": ccy, "as_of": as_of.isoformat(),
           "bank": {k: bc.get(k) for k in ("bank_name", "branch", "sector", "ownership_type", "registration_no",
                                            "cib_status", "cmsme_category", "total_exposure")},
           "labels": labels, "kinds": kinds, "data": D, "meta": [c.get("_meta") for c in cols],
           "ratios": R, "flags": flags, "weak": [{"ratio": a, "year": b, "value": c, "flag": d} for a, b, c, d in weak],
           "qualitative": qual, "qualitative_points": q_pts, "qualitative_assessed_max": q_max,
           "term_schedule": sched, "drawing_power": dpw, "classification": cr, "checks": checks,
           "screening_source": th["source"]}
    path = write_workbook(res, root, pj)
    res["workbook"] = os.path.relpath(path, root)
    with open(os.path.join(root, "_handoff", "bank_credit.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=str)
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "bank_credit_pack",
                                 "inputs": ["_handoff/projection.json"], "outputs": [res["workbook"],
                                                                                   "_handoff/bank_credit.json"],
                                 "result": "BUILT", "type": "⚙ Script"})
    return res


# ------------------------------------------------------------------------------------------------ workbook
def write_workbook(res, root, pj):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L

    wb = openpyxl.Workbook()
    head = PatternFill("solid", fgColor="1F3864")
    sub = PatternFill("solid", fgColor="D9E1F2")
    inp = PatternFill("solid", fgColor="FFF7D6")          # house input style (blue on pale yellow)
    BLUE = Font(color="0000CC")
    fills = {"OK": "C6EFCE", "Watch": "FFEB9C", "Weak": "FFC7CE", "PASS": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C",
             "INFO": "EDEDED", "n/m": "EDEDED"}
    MONEY, X, PCT, DAYS = "#,##0;(#,##0);-", '0.00"x"', "0.0%", "0"
    ccy = res["currency"]
    stamp = reporting_stamp("Plan", res["engagement"], pj["generated"], ["Bank credit pack"])

    def title(ws, t, note):
        ws["A1"] = f"{res['client']} -- {t}"
        ws["A1"].font = Font(bold=True, size=13)
        ws["A2"] = note
        ws["A2"].font = Font(italic=True, size=9)
        ws["A3"] = f"Currency {ccy} | income year July-June | {pj['framework']} | {stamp}"
        ws["A3"].font = Font(size=8, color="7F7F7F")

    def hdr(ws, r, vals, c0=1):
        for j, v in enumerate(vals):
            c = ws.cell(r, c0 + j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(horizontal="center", wrap_text=True)

    # Summary
    ws = wb.active
    ws.title = "Summary"
    title(ws, "Bank credit pack (Bangladesh Bank ICRRS and loan classification)",
          "Supporting data for the bank's credit appraisal. The bank rates the borrower; nothing here is a credit rating.")
    r = 5
    for k, v in res["bank"].items():
        ws.cell(r, 1, k.replace("_", " ").capitalize()).font = Font(bold=True)
        c = ws.cell(r, 2, v)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            c.fill, c.font = inp, BLUE
        r += 1
    ws.cell(r, 1, "Analysis date").font = Font(bold=True)
    ws.cell(r, 2, res["as_of"])
    r += 2
    hdr(ws, r, ["Check the bank will apply", "Result", "Detail", "Rule"])
    for c in res["checks"]:
        r += 1
        for j, v in enumerate((c["check"], c["result"], c["detail"], c["rule"]), start=1):
            ws.cell(r, j, v).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 2).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 44, 30
    ws.column_dimensions["C"].width, ws.column_dimensions["D"].width = 90, 26

    # Financial data (typed values: audited from the client's statements, projected from the Plan model)
    fd = wb.create_sheet("ICRRS_Data")
    title(fd, "ICRRS financial data", "Audited years: the signed statements (verify the DVC). Projected years: the Plan "
          "model, Base case. Yellow = typed values; derived lines are formulas.")
    labels, D = res["labels"], res["data"]
    hdr(fd, 5, ["Line", "Key"] + [f"{l}\n{k}" for l, k in zip(labels, res["kinds"])])
    row = {}
    r = 6
    for key, lab in LINES:
        fd.cell(r, 1, lab)
        fd.cell(r, 2, key).font = Font(size=8, color="7F7F7F")
        for i, d in enumerate(D):
            c = fd.cell(r, 3 + i, round(d[key], 2))
            c.number_format, c.fill, c.font = MONEY, inp, BLUE
        row[key] = r
        r += 1
    r += 1
    for key, lab, expr in DERIVED:
        fd.cell(r, 1, lab).font = Font(bold=True)
        fd.cell(r, 2, key).font = Font(size=8, color="7F7F7F")
        row[key] = r
        for i in range(len(D)):
            col = L(3 + i)
            f = re.sub(r"\{([a-z_]+)\}", lambda m: f"{col}{row[m.group(1)]}", expr)
            fd.cell(r, 3 + i, "=" + f).number_format = MONEY
        r += 1
    r += 1
    for key, lab in META:
        fd.cell(r, 1, lab)
        for i, m in enumerate(res["meta"]):
            c = fd.cell(r, 3 + i, (m or {}).get(key) if m else "")
            c.fill, c.font = inp, BLUE
        r += 1
    fd.column_dimensions["A"].width, fd.column_dimensions["B"].width = 52, 18
    for i in range(len(D)):
        fd.column_dimensions[L(3 + i)].width = 15
    fd.freeze_panes = "C6"

    t = wb.create_sheet("Thresholds")
    title(t, "Screening levels", "Firm's own screening levels (config/icrrs-screening.json), not Bangladesh Bank "
          "benchmarks. Replace with the bank's sector bands if it shares them.")
    hdr(t, 5, ["Indicator", "Better when", "Watch", "Weak"])
    th = json.load(open(SCREEN, encoding="utf-8"))["ratios"]
    th_at = {}
    for k, (rid, v) in enumerate(th.items(), start=6):
        th_at[rid] = k
        for j, x in enumerate((rid, v["better"], v["watch"], v["weak"]), start=1):
            c = t.cell(k, j, x)
            c.fill, c.font = inp, BLUE
    kb = 7 + len(th)
    t.cell(kb, 1, "Day basis for the days ratios (ICRRS)")
    c = t.cell(kb, 3, 360)
    c.fill, c.font = inp, BLUE
    t.cell(kb + 1, 1, "Full qualitative maximum (ICRRS para 3.3)")
    c = t.cell(kb + 1, 3, 40)
    c.fill, c.font = inp, BLUE
    t.cell(kb + 2, 1, "Months in a year")
    c = t.cell(kb + 2, 3, 12)
    c.fill, c.font = inp, BLUE
    DAYB, QMAX, MPY = f"Thresholds!$C${kb}", f"Thresholds!$C${kb + 1}", f"Thresholds!$C${kb + 2}"

    # Ratios (formulas on ICRRS_Data) and screening flags
    rs = wb.create_sheet("ICRRS_Ratios")
    title(rs, "ICRRS quantitative indicators (BRPD Circular 16/2018 para 2.2)",
          "Formulas on ICRRS_Data. Flags use the firm's screening levels (Thresholds tab), NOT Bangladesh Bank's sector "
          "benchmarks, which are in the bank's ICRRS model: the bank's score may differ.")
    hdr(rs, 5, ["Group", "Indicator", "Weight", "Definition"] + labels + [f"Flag {l}" for l in labels])
    th_row = {}
    r = 6
    ref = lambda k, i: f"ICRRS_Data!{L(3 + i)}{row[k]}"  # noqa: E731

    def xl(expr, i):
        return re.sub(r"[a-z_]+", lambda m: ref(m.group(0), i), expr)
    for rid, lab, grp, w, nu, de, kind, fmt in RATIOS:
        rs.cell(r, 1, grp)
        rs.cell(r, 2, f"{lab} ({rid})")
        c = rs.cell(r, 3, w)
        c.fill, c.font = inp, BLUE
        rs.cell(r, 4, f"{nu} / {'average ' if kind else ''}{de}".replace("_", " "))
        th_row[rid] = r
        for i in range(len(labels)):
            den = ref(de, i) if not (kind == "avg" and i > 0) else f"(({ref(de, i - 1)}+{ref(de, i)})/2)"
            cond = f"{den}<=0" if rid == "FDOCF" else f"{den}=0"
            c = rs.cell(r, 5 + i, f'=IF({cond},"n/m",({xl(nu, i).replace("*360", "*" + DAYB)})/{den})')
            c.number_format = {"x": X, "pct": PCT, "days": DAYS}[fmt]
            vc, tr = f"{L(5 + i)}{r}", th_at[rid]
            fc = rs.cell(r, 5 + len(labels) + i,
                         f'=IF(NOT(ISNUMBER({vc})),"n/m",IF(Thresholds!$B${tr}="higher",IF({vc}<Thresholds!$D${tr},"Weak",'
                         f'IF({vc}<Thresholds!$C${tr},"Watch","OK")),IF({vc}>Thresholds!$D${tr},"Weak",'
                         f'IF({vc}>Thresholds!$C${tr},"Watch","OK"))))')
            fc.fill = PatternFill("solid", fgColor=fills[res["flags"][rid][i]])
        r += 1
    rs.column_dimensions["A"].width, rs.column_dimensions["B"].width = 20, 40
    rs.column_dimensions["D"].width = 44
    rs.freeze_panes = "E6"


    # Qualitative scorecard
    q = wb.create_sheet("ICRRS_Qualitative")
    title(q, "ICRRS qualitative scorecard (para 3.3) -- INDICATIVE",
          "Pre-filled from facts the firm holds. The bank's relationship manager scores this; blank = not assessed.")
    hdr(q, 5, ["Area", "Item", "Max", "Fact", "Indicative points", "Basis"])
    r = 6
    for x in res["qualitative"]:
        for j, v in enumerate((x["area"], x["item"], x["max"], x["fact"], x["points"], x["basis"]), start=1):
            c = q.cell(r, j, v)
            if j in (3, 4, 5):
                c.fill, c.font = inp, BLUE
        r += 1
    q.cell(r + 1, 2, "Indicative points (assessed items)").font = Font(bold=True)
    q.cell(r + 1, 5, f"=SUM(E6:E{r - 1})").font = Font(bold=True)
    q.cell(r + 2, 2, "Maximum of the assessed items")
    q.cell(r + 2, 5, f'=SUMPRODUCT((E6:E{r - 1}<>"")*C6:C{r - 1})')
    q.cell(r + 3, 2, "Full qualitative maximum (ICRRS)")
    q.cell(r + 3, 5, f"={QMAX}")
    q.column_dimensions["A"].width, q.column_dimensions["B"].width = 22, 52
    q.column_dimensions["D"].width, q.column_dimensions["F"].width = 26, 50

    # Term schedule (formulas)
    s = res["term_schedule"]
    if s:
        ts = wb.create_sheet("Term_Schedule")
        title(ts, "Term loan repayment schedule", f"{'Equal instalments' if s['method'] == 'emi' else 'Equal principal'}; "
              f"{'quarterly' if s['freq_months'] == 3 else 'monthly'}; grace {s['grace_months']} months (interest paid); "
              "yellow = terms, the rest are formulas.")
        terms = [("Amount", s["amount"], MONEY), ("Annual interest rate", s["rate"], "0.00%"),
                 ("Tenor (months, incl. grace)", s["tenor_months"], "0"), ("Grace (months)", s["grace_months"], "0"),
                 ("Months per instalment", s["freq_months"], "0"),
                 ("Method (1 = equal instalments, 0 = equal principal)", 1 if s["method"] == "emi" else 0, "0"),
                 ("First drawdown (YYYY-MM)", s["start"], "@")]
        for k, (lab, v, fmt) in enumerate(terms, start=5):
            ts.cell(k, 1, lab)
            c = ts.cell(k, 2, v)
            c.number_format, c.fill, c.font = fmt, inp, BLUE
        ts["A12"], ts["B12"] = "Rate per period", f"=B6*B9/{MPY}"
        ts["A13"], ts["B13"] = "Instalments (after grace)", "=(B7-B8)/B9"
        ts["A14"], ts["B14"] = "Grace periods", "=B8/B9"
        ts["A15"], ts["B15"] = "Equal instalment (if method 1)", "=IF(B12=0,B5/B13,PMT(B12,B13,-B5))"
        ts["B15"].number_format = MONEY
        hdr(ts, 17, ["#", "Period", "Opening", "Interest", "Principal", "Payment", "Closing"])
        n = len(s["rows"])
        for k, x in enumerate(s["rows"]):
            rr = 18 + k
            ts.cell(rr, 1, "=ROW()-ROW($A$17)")
            ts.cell(rr, 2, x["period"])
            ts.cell(rr, 3, "=B5" if k == 0 else f"=G{rr - 1}")
            ts.cell(rr, 4, f"=C{rr}*$B$12")
            last = "TRUE" if k == n - 1 else "FALSE"
            ts.cell(rr, 5, f"=IF(A{rr}<=$B$14,0,IF({last},C{rr},MIN(C{rr},IF($B$10=1,$B$15-D{rr},$B$5/$B$13))))")
            ts.cell(rr, 6, f"=D{rr}+E{rr}")
            ts.cell(rr, 7, f"=C{rr}-E{rr}")
            for j in range(3, 8):
                ts.cell(rr, j).number_format = MONEY
        rr = 18 + n
        ts.cell(rr, 2, "Total").font = Font(bold=True)
        for j, colL in ((4, "D"), (5, "E"), (6, "F")):
            ts.cell(rr, j, f"=SUM({colL}18:{colL}{rr - 1})").number_format = MONEY
        ts.column_dimensions["A"].width = 46
        for j in "BCDEFG":
            ts.column_dimensions[j].width = 15

    # Drawing power (formulas over the Base projection's month-end stock and receivables)
    d = res["drawing_power"]
    if d:
        dp = wb.create_sheet("Drawing_Power")
        title(dp, "Cash-credit drawing power (Base case)", "Drawing power = MIN(limit, stock x (1 - margin) + receivables x "
              "(1 - margin)). Month-end stock, receivables and line use from the Plan model.")
        for k, (lab, v, fmt) in enumerate((("Limit", d["limit"], MONEY), ("Margin on stock", d["margin_stock"], "0%"),
                                           ("Margin on receivables", d["margin_receivables"], "0%")), start=5):
            dp.cell(k, 1, lab)
            c = dp.cell(k, 2, v)
            c.number_format, c.fill, c.font = fmt, inp, BLUE
        hdr(dp, 9, ["Month", "Stock", "Receivables", "Drawing power", "Line used", "Use above drawing power"])
        for k, x in enumerate(d["rows"]):
            rr = 10 + k
            dp.cell(rr, 1, x["period"])
            for j, v in ((2, x["inventory"]), (3, x["receivables"]), (5, x["used"])):
                c = dp.cell(rr, j, round(v, 2))
                c.fill, c.font = inp, BLUE
            dp.cell(rr, 4, f"=MIN($B$5,B{rr}*(1-$B$6)+C{rr}*(1-$B$7))")
            dp.cell(rr, 6, f"=MAX(0,E{rr}-D{rr})")
            for j in range(2, 7):
                dp.cell(rr, j).number_format = MONEY
        dp.column_dimensions["A"].width = 24
        for j in "BCDEF":
            dp.column_dimensions[j].width = 16

    # Classification risk
    cl = wb.create_sheet("Classification_Risk")
    title(cl, "Loan classification risk (BRPD Circular 15/2024)", "Trailing 12 months at each quarter-end. If operating "
          "cash flow plus interest is below interest plus principal, the bank must classify no better than Sub-standard.")
    r = 5
    for s_ in SC:
        cl.cell(r, 1, s_).font = Font(bold=True)
        r += 1
        hdr(cl, r, ["Quarter-end", "Operating cash flow", "Interest", "Principal", "Cover (operating cash flow)",
                    "Short?", "EBITDA less cash taxes", "Cover (earnings)", "Short?"])
        for x in res["classification"][s_]:
            r += 1
            cl.cell(r, 1, x["period"])
            for j, k in ((2, "cfo"), (3, "interest"), (4, "principal"), (7, "ebitda_less_tax")):
                c = cl.cell(r, j, round(x[k], 2))
                c.number_format, c.fill, c.font = MONEY, inp, BLUE
            cl.cell(r, 5, f'=IF(C{r}+D{r}=0,"n/m",(B{r}+C{r})/(C{r}+D{r}))').number_format = X
            cl.cell(r, 6, f'=IF(C{r}+D{r}=0,"",IF(B{r}+C{r}<C{r}+D{r},"SHORT",""))')
            cl.cell(r, 8, f'=IF(C{r}+D{r}=0,"n/m",G{r}/(C{r}+D{r}))').number_format = X
            cl.cell(r, 9, f'=IF(C{r}+D{r}=0,"",IF(G{r}<C{r}+D{r},"SHORT",""))')
        r += 2
    cl.column_dimensions["A"].width = 16
    for j in "BCDEFGHI":
        cl.column_dimensions[j].width = 18

    path = os.path.join(root, "3_Plan", f"{res['engagement']}_Bank_Credit_Pack_{ccy}.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return brlib.safe_save(wb.save, path)


def main(argv=None):
    root = (argv or sys.argv[1:])[0]
    res = build(root)
    print(f"[Reporting] Bank credit pack: {os.path.join(root, res['workbook'])}")
    for c in res["checks"]:
        print(f"[Reporting] {c['result']:6s} {c['check']}: {c['detail']}")
    print(f"[Reporting] Indicative qualitative points {res['qualitative_points']:g} of {res['qualitative_assessed_max']:g} "
          "assessed (of 40); quantitative score: the bank's ICRRS model")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
