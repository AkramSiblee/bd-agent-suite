"""Capital gains – ITA 2023 ss.57-61, Sixth Schedule Part 1 para 36, Seventh Schedule para 1 [V].

- Gain = higher of consideration and FMV at transfer, minus cost of acquisition (s.58(1)-(2)); inherited/
  gifted assets: cost = FMV when the transferor acquired them (s.58(2)(b)(ii)).
- Rates (Seventh Schedule para 1 as substituted by Act 89 s.136, FY 2025-26 onward):
  companies, AOPs, trusts (and funds per the FA 2024 text): 15%;
  others: listed securities 15%; other assets held <= 5 years: added to total income (slab rates);
  held > 5 years: 15%.
- Individuals: listed-share/fund-unit gains up to BDT 50 lakh exempt (para 36; not sponsor/director/
  placement shares).
- Personal gold, silver, jewellery, gems, coins, precious metals: 5% (para 1(uma), FA 2026 – from income
  year 2026-27, i.e. AY 2027-28 [verify first year]).
- Landowner under a development agreement: (benefits received - land cost) x 15%, payable over 3 tax
  years (s.58(3), FA 2026).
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

LISTED_EXEMPTION = 5_000_000


def gain(consideration, cost, fmv=None):
    price = max(consideration, fmv or 0.0)
    return round2(price - cost)


def capital_gains_tax(taxpayer, asset, gain_amount, holding_years=None, sponsor_shares=False):
    """taxpayer: 'individual' or 'company' (incl. AOP, trust, fund).
    asset: 'listed_security', 'personal_gold', 'other'.
    Returns dict: tax at a separate rate, or the amount to add to total income (slab rates)."""
    g = max(gain_amount, 0.0)
    out = {"gain": round2(g), "separate_tax": 0.0, "add_to_total_income": 0.0, "exempt": 0.0, "rule": ""}
    if taxpayer != "individual":
        out.update(separate_tax=round2(g * 0.15), rule="Seventh Sch. para 1(ka): 15%")
        return out
    if asset == "listed_security":
        ex = 0.0 if sponsor_shares else min(g, LISTED_EXEMPTION)
        out.update(exempt=round2(ex), separate_tax=round2((g - ex) * 0.15),
                   rule="Sixth Sch. Part 1 para 36 exemption up to 50 lakh; then 15% (para 1(kha))")
        return out
    if asset == "personal_gold":
        out.update(separate_tax=round2(g * 0.05), rule="Seventh Sch. para 1(uma), FA 2026: 5% [verify first year]")
        return out
    if holding_years is None:
        raise ValueError("holding_years needed for other assets")
    if holding_years > 5:
        out.update(separate_tax=round2(g * 0.15), rule="held > 5 years: 15% (para 1(ga)(aa))")
    else:
        out.update(add_to_total_income=round2(g), rule="held <= 5 years: added to total income at slab rates")
    return out


def landowner_development_tax(benefits_value, land_cost):
    """s.58(3) (FA 2026): (value of all benefits from the developer - land cost) x 15%, may be paid in
    3 equal annual instalments."""
    tax = round2(max(benefits_value - land_cost, 0.0) * 0.15)
    return {"tax": tax, "instalment": round2(tax / 3.0)}
