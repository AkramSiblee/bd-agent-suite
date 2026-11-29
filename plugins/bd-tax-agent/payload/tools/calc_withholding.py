"""Withholding / advance-tax lookups by item and date from reference/wht_rates_by_section_and_date.csv.
Rows are tagged per source (ITA text, Act 89 of 2026, Finance Act 2026, Tax at Source Rules 2024 as amended by
SRO 157/2025 for FY 2025-26, Withholding Tax Rules 2026 from 1 Jul 2026) [V]; items not in the CSV raise [verify]."""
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

from datetime import date

from calc_common import load_csv, round2


def wht_rate(item, on=None):
    on = on or date.today()
    best = None
    for r in load_csv("wht_rates_by_section_and_date.csv"):
        if r["item"] == item and date.fromisoformat(r["effective_from"]) <= on:
            if best is None or r["effective_from"] > best["effective_from"]:
                best = r
    if best is None:
        raise ValueError("No verified withholding rate for %r on %s [verify]" % (item, on))
    return float(best["rate"])


def wht_amount(item, base, on=None):
    return round2(base * wht_rate(item, on))


def psr_default_uplift(tax_shortfall, uplift=1.5):
    """Total cost when withholding is short: shortfall + 50% additional tax (ITA s.56 as substituted by FA 2026) [V] = 150% of the shortfall."""
    return round2(tax_shortfall * uplift)


def treaty_cap(country, income, qualifying=False, payee_is_bank=False):
    """Treaty withholding cap from reference/dtaa_rates.csv (confirmed rows only) [V].
    income: dividend, interest, royalties, technical_fees. Returns None if the treaty sets no cap for it
    (or it is not captured) – then the domestic rate applies [verify the treaty]."""
    from calc_common import load_csv
    rows = [r for r in load_csv("dtaa_rates.csv") if r["country"].lower() == country.lower()]
    if not rows:
        raise ValueError("No confirmed treaty row for %r – see reference/dtaa_list_and_rates.md [verify]" % country)
    r = rows[0]
    if income == "dividend":
        val = r["dividend_qualifying"] if qualifying and r["dividend_qualifying"] else r["dividend_other"]
    elif income == "interest":
        val = r["interest_banks"] if payee_is_bank and r["interest_banks"] else r["interest"]
    elif income in ("royalties", "technical_fees"):
        val = r[income]
    else:
        raise ValueError("income must be dividend, interest, royalties or technical_fees")
    return float(val) if val else None


def nonresident_rate(domestic_item, country, income, on=None, qualifying=False, payee_is_bank=False,
                     has_board_certificate=False):
    """Lower of the domestic rate and the treaty cap – the cap applies only with the Board's
    s.119(2) certificate (ITA s.119(2); Withholding Tax Rules 2026 rule 5(2)) [V]."""
    dom = wht_rate(domestic_item, on)
    cap = treaty_cap(country, income, qualifying, payee_is_bank)
    if cap is None or not has_board_certificate:
        return {"rate": dom, "basis": "domestic" + ("" if has_board_certificate else " (no s.119(2) certificate)")}
    return {"rate": min(dom, cap), "basis": "treaty cap" if cap < dom else "domestic", "treaty_cap": cap}
