"""Foreign direct investment – entry, foreign offices, foreign workers and outward remittances.

Sources (read 12 Nov 2026):
- Invest Bangladesh (formerly BIDA) "Setting Up a Foreign Office, Hiring Foreign Workers & Repatriating
  Payments" (2026 practical guide to the 2023 office/visa/work-permit Guideline and the 2020 royalty
  Guideline) [V-office]; BIDA Visa Quick Reference (2026) [V-office].
- Bangladesh Bank FEID Circular 01/2026 as summarised by Invest Bangladesh ("Comparison of 2018 and 2020
  Circulars with the 2026 Master Circular") [V-office]; FEID 01/2026 itself in forex_fdi_repatriation.md.
These guidelines were issued under the BIDA Act 2016, repealed on 20 Aug 2026 by the Invest Bangladesh
Act 2026; they continue under its s.66(2) until replaced [verify].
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

from calc_common import round2

CRORE = 10_000_000


def royalty_fee_cap(stage, base_value):
    """Royalty / technical know-how / technical assistance fees remittable without separate approval once
    the agreement is endorsed: 6% of the accumulated C&F value of imported machinery (stage
    'implementation') or 6% of the previous year's sales excluding VAT as declared in the tax return
    (stage 'operation'). Above the cap: prior approval. Income-tax deduction is separately limited by
    ITA s.55(e) (business_income_deductions.md)."""
    if stage not in ("implementation", "operation"):
        raise ValueError("stage must be 'implementation' or 'operation'")
    return round2(0.06 * base_value)


def franchise_fee_schedule(approved_fee_usd):
    """Franchise fees above USD 0.1 million are remitted in instalments: 50% in year 1, 30% in year 2,
    20% in year 3."""
    if approved_fee_usd <= 100_000:
        return [round2(approved_fee_usd)]
    return [round2(approved_fee_usd * p) for p in (0.5, 0.3, 0.2)]


ADVANCE_FEE_LIMIT_USD = 10_000   # per agreement per year, with prior approval and a guarantee


def branch_office_eligible(profitable_last_3_years=False, net_assets_usd=0.0, accumulated_profits=False,
                           associate_undertaking_usd=0.0, proprietorship=False):
    """Financial eligibility for a branch office (2023 Guideline): (a) profit in each of the last 3 years
    and net assets >= USD 100,000; or (b) accumulated profits and net assets >= USD 1,000,000; or
    (c) an associate's solvency undertaking of >= USD 10,000,000. Proprietorships cannot open any
    foreign office."""
    if proprietorship:
        return {"eligible": False, "route": "proprietorships excluded"}
    if profitable_last_3_years and net_assets_usd >= 100_000:
        return {"eligible": True, "route": "3-year profits + net assets >= USD 100k"}
    if accumulated_profits and net_assets_usd >= 1_000_000:
        return {"eligible": True, "route": "accumulated profits + net assets >= USD 1m"}
    if associate_undertaking_usd >= 10_000_000:
        return {"eligible": True, "route": "associate undertaking >= USD 10m"}
    return {"eligible": False, "route": "none met"}


def office_inward_remittance(months_late=0):
    """Branch/liaison/representative/project office: at least USD 50,000 brought in through banks within
    2 months of permission; for each month of delay an extra 5% of USD 50,000 (USD 2,500) is required."""
    return round2(50_000 + 2_500 * max(int(months_late), 0))


def pi_visa_eligible(company_foreign_equity_usd, investor_own_usd, industrial=False, renewal=False,
                     total_investment_usd=None):
    """PI (private investor) visa: enterprise foreign equity >= USD 100,000, of which the investor's own
    >= USD 40,000. Industrial enterprise work-permit extension: total investment >= USD 200,000."""
    ok = company_foreign_equity_usd >= 100_000 and investor_own_usd >= 40_000
    if industrial and renewal:
        ok = ok and (total_investment_usd or 0) >= 200_000
    return ok


def foreign_worker_limit(local_workers, establishment="industrial", phase="operation"):
    """Maximum foreign workers (investors excluded) by local-to-foreign ratio: industrial 10:1 during
    project implementation, 20:1 in regular production; non-industrial/educational 5:1 before commercial
    operation, 10:1 after. Ratios may be relaxed only for highly technical or senior managerial posts."""
    ratios = {("industrial", "implementation"): 10, ("industrial", "operation"): 20,
              ("non_industrial", "implementation"): 5, ("non_industrial", "operation"): 10}
    key = (establishment, phase)
    if key not in ratios:
        raise ValueError("establishment: industrial/non_industrial; phase: implementation/operation")
    return int(local_workers // ratios[key])


def share_transfer_route(deal_value_bdt, nav_value_bdt=None):
    """Bangladesh Bank FEID Circular 01/2026 (unlisted shares, resident <-> non-resident):
    <= BDT 1 crore: no independent valuation (joint declaration by buyer and seller);
    <= NAV per latest audited accounts: AD bank processes directly;
    <= BDT 100 crore: AD bank with an independent valuation (prescribed methods);
    above: Bangladesh Bank approval [verify the top band]. AD banks: share transfer within 45 days,
    repatriation within 5 working days of complete documents; post-facto report to BB within 14 days."""
    v = float(deal_value_bdt)
    if v <= 1 * CRORE:
        return "AD bank – no valuation (joint declaration)"
    if nav_value_bdt is not None and v <= nav_value_bdt:
        return "AD bank – NAV basis (audited accounts)"
    if v <= 100 * CRORE:
        return "AD bank – independent valuation"
    return "Bangladesh Bank approval [verify]"
