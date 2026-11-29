"""Shared helpers: assessment-year parsing, regime lookup, reference loaders.

Bangladesh years: income year (আয়বর্ষ) vs assessment/tax year (করবর্ষ).
AY 2026-27 = income year 2025-26. Strings use the form "2026-27".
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

import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "reference")


def round2(x):
    return round(x + 0.0, 2)


def norm_ay(ay):
    """Accept 'AY2026-27', '2026-27', 2026 (start year) and return '2026-27'."""
    if isinstance(ay, int):
        return "%d-%02d" % (ay, (ay + 1) % 100)
    s = str(ay).upper().replace("AY", "").strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})", s)
    if not m:
        raise ValueError("assessment year must look like 2026-27, got %r" % ay)
    a, b = int(m.group(1)), int(m.group(2))
    if (a + 1) % 100 != b:
        raise ValueError("assessment year %r is not consecutive" % ay)
    return s


def ay_start(ay):
    return int(norm_ay(ay)[:4])


def income_year_for(ay):
    """Income year that is assessed in assessment year `ay` (one year earlier)."""
    y = ay_start(ay) - 1
    return "%d-%02d" % (y, (y + 1) % 100)


def assessment_year_for(income_year):
    y = ay_start(income_year) + 1
    return "%d-%02d" % (y, (y + 1) % 100)


def regime_for(ay):
    """Which law governs an assessment year.

    AY 2023-24 and later: Income Tax Act 2023. AY 2022-23 and earlier: Income Tax
    Ordinance 1984 kept alive for assessments/appeals by the repeal-and-savings
    provision [verify section]. The Act repealed the Ordinance from 22 June 2023.
    """
    return "ITA2023" if ay_start(ay) >= 2023 else "ITO1984"


def load_rates():
    with open(os.path.join(REF, "rates_by_assessment_year.json"), encoding="utf-8") as f:
        return json.load(f)


def load_csv(name):
    with open(os.path.join(REF, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
