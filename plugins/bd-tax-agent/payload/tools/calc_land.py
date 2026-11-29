"""Land development tax (Land Development Tax Act 2023, in force 1 Jul 2024) [V].

Rates: Ministry of Land notification 31.00.0000.044.39.025.15-77(1200), 30 Jun 2015 (effective 1 Jul 2015),
continued by s.22(2)(kha) of the 2023 Act [V]; still the latest rate notice on the Ministry of Land page (8 Nov 2026).
BDT per decimal (shotok) per year. Fractions of a decimal round up (s.11); taka fractions round up (s.12).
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

import math

from calc_common import round2

NON_AGRI_RATES = {  # tier: (commercial, industrial, residential_other)
    "ka": (300, 150, 60), "kha": (250, 150, 50), "ga": (200, 125, 40),
    "gha": (100, 75, 20), "uma": (60, 40, 15), "cha": (40, 30, 10),
}
USES = ("commercial", "industrial", "residential")
AGRI_RATE = 2              # BDT per decimal, only when the family holding exceeds 25 bighas
AGRI_EXEMPT_DECIMALS = 825  # 8.25 acres = 25 bighas


def ldt_non_agricultural(decimals, tier, use):
    if tier not in NON_AGRI_RATES or use not in USES:
        raise ValueError("tier must be one of %s and use one of %s" % (list(NON_AGRI_RATES), USES))
    return math.ceil(decimals) * NON_AGRI_RATES[tier][USES.index(use)]


def ldt_agricultural(family_total_decimals, plot_decimals=None):
    """Exempt if the family's total agricultural land is 825 decimals (25 bighas) or less;
    above that the whole holding pays (s.3(2) proviso). plot_decimals: part being computed."""
    if family_total_decimals <= AGRI_EXEMPT_DECIMALS:
        return 0
    base = family_total_decimals if plot_decimals is None else plot_decimals
    return math.ceil(base) * AGRI_RATE


# Arrears penalty (s.9(2)): 6.25% a year for years 1-3 after 3 consecutive unpaid years; the
# computation convention is not stated in the Act, so no function is provided [verify].


# ---------------------------------------------------------------------------
# Income tax collected at registration of a land transfer: ITA s.125, Withholding Tax Rules 2026 rule 6
# [V: SRO 210-Law/Income Tax-1/2026, in force 1 Jul 2026]. Amounts per decimal (shotok).
# The same table applied from 1 Jul 2025 under the Tax at Source Rules 2024 as amended by
# SRO 269-Law/Income Tax-14/2025 (24 Jun 2025) [V]; plot classes defined by SRO 362/2025.
TRANSFER_AREAS = {  # area_no: (rate, {class: per-decimal minimum})
    1: (0.05, {"ka": 900000, "kha": 350000, "ga": 900000, "gha": 350000, "uma": 500000, "cha": 300000}),
    2: (0.05, {"ka": 650000, "kha": 300000, "ga": 650000, "gha": 300000, "uma": 300000, "cha": 200000}),
    3: (0.05, {"ka": 400000, "kha": 175000, "ga": 400000, "gha": 175000, "uma": 175000, "cha": 85000}),
    4: (0.05, {"ka": 350000, "kha": 150000, "ga": 350000, "gha": 150000, "uma": 150000, "cha": 75000}),
    5: (0.03, {"ka": 175000, "kha": 70000, "ga": 175000, "gha": 70000, "uma": 70000, "cha": 35000}),
    6: (0.03, {"ka": 125000, "kha": 60000, "ga": 125000, "gha": 60000, "uma": 60000, "cha": 30000}),
    7: (0.03, {"ka": 100000, "kha": 50000, "ga": 100000, "gha": 50000, "uma": 50000, "cha": 25000}),
    "other_pourashava": (0.02, None, 10000),
    "upazila": (0.02, None, 500),
}


def land_transfer_tax(area, plot_class, decimals, deed_value):
    """Higher of rate x deed value or per-decimal minimum (rule 6(1)). area: 1-7 (Table 1) or
    'other_pourashava' / 'upazila' (Table 2). plot_class (Table 1 only): ka, kha, ga, gha, uma, cha."""
    spec = TRANSFER_AREAS[area]
    if area in ("other_pourashava", "upazila"):
        rate, _, per = spec
    else:
        rate, table = spec
        per = table[plot_class]
    return max(rate * deed_value, per * decimals)


def structure_transfer_tax(band, floor_area_m2, structure_deed_value):
    """Additional tax for structures/flats (rule 6(2)): band 'ka_gha' (800/m2 or 8%),
    'uma_or_pourashava' (500/m2 or 6%), 'other' (300/m2 or 6%) - higher of the two."""
    per, pct = {"ka_gha": (800, 0.08), "uma_or_pourashava": (500, 0.06), "other": (300, 0.06)}[band]
    return max(per * floor_area_m2, pct * structure_deed_value)


# ---------------------------------------------------------------------------
# Stamp duty – Stamp Act 1899 Schedule I as substituted by Finance Act 2022 s.3 [V].
CLOSE_RELATIVES = {"spouse", "parent", "child", "grandparent", "grandchild", "full_sibling",
                   # aliases so the same words work here and in calc_gift
                   "husband", "wife", "father", "mother", "son", "daughter", "brother", "sister",
                   "grandfather", "grandmother", "grandson", "granddaughter"}


def stamp_duty(instrument, value=0.0, relation=None, mortgage_to_bank=False, with_possession=True,
               poa_kind=None):
    """instrument: conveyance (art.22), exchange (30), gift (32), mortgage (39), partition (44),
    power_of_attorney (47; poa_kind: registration, general, bank_sale, irrevocable_no_consideration,
    irrevocable_for_consideration), share_transfer (61), lease_assignment (62), settlement (57A)."""
    v = float(value)
    if instrument == "conveyance":
        return round2(min(0.015 * v, 20_000_000))
    if instrument == "exchange":
        return round2(min(0.01 * v, 10_000_000))
    if instrument == "gift":
        return 1000.0 if relation in CLOSE_RELATIVES else round2(0.015 * v)
    if instrument == "mortgage":
        if mortgage_to_bank:
            if v <= 5_000_000:
                return 2000.0
            if v <= 10_000_000:
                return 5000.0
            return round2(min(5000 + 0.001 * (v - 10_000_000), 50_000_000))
        return round2(min(0.015 * v, 50_000_000)) if with_possession else 300.0
    if instrument == "partition":
        return 100.0
    if instrument == "power_of_attorney":
        fixed = {"registration": 800.0, "general": 1500.0, "bank_sale": 2000.0,
                 "irrevocable_no_consideration": 1500.0}
        if poa_kind in fixed:
            return fixed[poa_kind]
        if poa_kind == "irrevocable_for_consideration":
            return round2(min(max(0.015 * v, 10_000), 100_000))
        raise ValueError("poa_kind required")
    if instrument in ("share_transfer", "lease_assignment", "settlement"):
        return round2(0.015 * v)
    raise ValueError("instrument not covered [verify Schedule I]")
