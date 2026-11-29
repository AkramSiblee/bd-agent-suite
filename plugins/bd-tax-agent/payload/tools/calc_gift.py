"""Gift tax under the Gift Tax Act 1990 (Act 44 of 1990) [V: compiled text, amendments to 1996 shown;
later Finance Act changes [verify]].

Schedule (s.3): on the value of taxable gifts in a financial year above the exemption limit:
first 5 lakh 5%, next 10 lakh 10%, next 20 lakh 15%, remainder 20%.
s.4(2): no gift tax on gifts up to BDT 20,000 in a year. Whether the 20,000 is deducted from larger
totals (treated here as an exemption limit) is [verify].
s.4(1)(ja): gifts to son, daughter, father, mother, husband, wife, full brother, full sister are exempt.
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

ANNUAL_EXEMPTION = 20000
BANDS = ((500000, 0.05), (1000000, 0.10), (2000000, 0.15), (None, 0.20))
EXEMPT_RELATIONS = ("son", "daughter", "father", "mother", "husband", "wife", "brother", "sister")


def gift_tax(gifts):
    """gifts: list of (value_bdt, relation) for one donor and one financial year.
    relation in EXEMPT_RELATIONS (full siblings) makes that gift exempt; anything else is taxable.
    Returns dict with taxable value and tax."""
    taxable_total = sum(v for v, rel in gifts if rel not in EXEMPT_RELATIONS)
    base = max(taxable_total - ANNUAL_EXEMPTION, 0.0) if taxable_total > ANNUAL_EXEMPTION else 0.0
    tax, left = 0.0, base
    for width, rate in BANDS:
        if left <= 0:
            break
        part = left if width is None else min(left, width)
        tax += part * rate
        left -= part
    return {"taxable_gifts": round2(taxable_total), "taxable_after_exemption": round2(base),
            "gift_tax": round2(tax), "tag": "[V] schedule; threshold mechanics [verify]"}
