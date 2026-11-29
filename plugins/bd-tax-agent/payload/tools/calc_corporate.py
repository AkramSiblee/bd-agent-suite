"""Company income tax: rate selection (incl. bank-transfer condition), turnover-tax floor, credits.

Rates: reference/corporate_rates_by_ay.csv (AY 2026-27 to 2030-31) [V: Finance Act 2026 Sch.2 Part 1].
Turnover tax: ITA s.163(6) as substituted by Finance Act 2026 s.91 [V]: tobacco 3%, carbonated/sweetened
beverages 2.5%, mobile operators and NTTN 1.5%, all others 0% / 0.5% / 1% by gross receipts
(SRO 324-Law/Income Tax-05/2026; 0.2% for the first 3 years of an industrial undertaking); excess of turnover tax over tax payable carries forward to the
next tax year. Not modelled: tobacco 2.5% surcharge, retained-earnings / stock-dividend 10% taxes,
loss carry-forward (6 years), depreciation.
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

from calc_common import load_csv, norm_ay, ay_start, round2


def rate_row(category, ay):
    ay = norm_ay(ay)
    for r in load_csv("corporate_rates_by_ay.csv"):
        if r["category"] == category and ay_start(r["ay_from"]) <= ay_start(ay) <= ay_start(r["ay_to"]):
            return r
    raise ValueError("No verified company rate for category %r in AY %s [verify]" % (category, ay))


def company_rate(category, ay, bank_transfer_compliant=False):
    r = rate_row(category, ay)
    return float(r["rate_bank_transfer"] if bank_transfer_compliant else r["rate_standard"])


TURNOVER_RATES = {"tobacco": 0.03, "beverage": 0.025, "mobile_operator": 0.015, "nttn": 0.015, "other": 0.01}
TURNOVER_EXEMPT = ("commission", "delivery_order", "money_exchange", "gold_jewellery", "govt_essentials")


def sector_turnover_rate(sector="other", first_three_years_manufacturing=False, gross_receipts=None):
    """ITA s.163(6) as substituted by FA 2026, applicable from tax year 2026-27 (NBR Income Tax Paripatra
    2026-27, p.72) [V]. The 'other' row was re-set by SRO 324-Law/Income Tax-05/2026 (31 Aug 2026) [V via
    Paripatra p.71]: gross receipts up to BDT 2 crore 0%; over 2 crore up to 4 crore 0.5%; over 4 crore 1%
    (rate applies to the whole receipts - Paripatra example 27). Industrial undertakings in their first 3
    years of commercial production: 0.2% (proviso). If gross_receipts is None the 1% top rate is used."""
    if sector in TURNOVER_EXEMPT:
        return 0.0
    if sector not in TURNOVER_RATES:
        raise ValueError("unknown turnover-tax sector %r" % sector)
    if sector != "other":
        return TURNOVER_RATES[sector]
    if gross_receipts is not None and gross_receipts <= 20_000_000:
        return 0.0
    if first_three_years_manufacturing:
        return 0.002
    if gross_receipts is not None and gross_receipts <= 40_000_000:
        return 0.005
    return 0.01


def sector_for_category(category):
    if category == "tobacco":
        return "tobacco"
    if category.startswith("mobile_operator"):
        return "mobile_operator"
    return "other"


def turnover_tax(turnover, rate=0.01):
    return round2(max(turnover, 0.0) * rate)


def company_tax(category, ay, taxable_income, turnover, bank_transfer_compliant=False,
                source_tax_credit=0.0, advance_tax_paid=0.0, turnover_rate=None,
                sector=None, first_three_years_manufacturing=False):
    """Normal tax vs turnover tax: payable = max(normal, turnover tax), s.163(6) [V]. Source tax and
    advance tax are credits; any excess is refundable or carried forward, s.163(1)-(2) [V].
    turnover_rate overrides the sector rate when given."""
    rate = company_rate(category, ay, bank_transfer_compliant)
    normal = round2(max(taxable_income, 0.0) * rate)
    if turnover_rate is None:
        turnover_rate = sector_turnover_rate(sector or sector_for_category(category),
                                             first_three_years_manufacturing, gross_receipts=turnover)
    tt = turnover_tax(turnover, turnover_rate)
    liability = max(normal, tt)
    credits = round2(source_tax_credit + advance_tax_paid)
    balance = round2(liability - credits)
    rate_standard = company_rate(category, ay, False)
    saving = round2(max(taxable_income, 0.0) * (rate_standard - rate))
    return {
        "assessment_year": norm_ay(ay), "category": category, "rate": rate,
        "bank_transfer_compliant": bank_transfer_compliant,
        "normal_tax": normal, "turnover_tax": tt,
        "liability": round2(liability), "turnover_tax_governs": tt > normal,
        "credits": credits, "balance_payable": balance if balance > 0 else 0.0,
        "refund_or_carry_forward": round2(-balance) if balance < 0 else 0.0,
        "bank_transfer_saving_vs_standard": saving,
        "turnover_rate": turnover_rate,
        "excess_turnover_tax_carried_forward": round2(tt - normal) if tt > normal else 0.0,
    }

