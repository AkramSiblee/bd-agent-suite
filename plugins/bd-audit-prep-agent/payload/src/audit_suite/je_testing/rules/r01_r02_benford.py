"""
R01 / R02 -- Benford's Law (first-digit and first-two-digit deviation).
Skill Spec Section 6, R01/R02. Standard reference: ISA 520 / ISA 240.A47.

Runs at TWO levels, deliberately:
  1. Full population -- the textbook approach, but weak against a small
     fraud cluster that's a tiny fraction of total volume.
  2. Segmented by (preparer_id, debit_account) -- can catch structuring by
     one individual that never moves the population-level statistic, IF
     that individual's volume is large enough for the test to have any
     statistical power. Be honest about that last clause: at very low n
     (a dozen or so entries), Benford's Law does not reliably fire even on
     genuinely structured amounts -- this is a real statistical limitation,
     not a tuning problem to force away. A composite of the other rules
     (R04/R05/R07/R08/R10) is the primary, more reliable detection
     mechanism for a low-volume structuring pattern; segment-level Benford
     is a supplementary signal that strengthens with volume, not a
     guaranteed catch at any size. See the Delgado cluster scenario in the
     QA answer key (tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx) and README "Known Limitations" for the
     worked example of exactly this tradeoff.

Also guards against a narrower statistical trap: Benford's Law only holds
for data spanning multiple orders of magnitude. A narrow-banded subset
(fixed monthly rent, a tight payroll range) will look "significant" purely
because of its narrow range -- see `_sufficient_magnitude_spread` below.
Skipping the test on such subsets is deliberate, not a bug.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chisquare

BENFORD_FIRST_DIGIT = {d: np.log10(1 + 1 / d) for d in range(1, 10)}
BENFORD_FIRST_TWO_DIGIT = {d: np.log10(1 + 1 / d) for d in range(10, 100)}


def _sufficient_magnitude_spread(amounts: pd.Series, min_orders_of_magnitude: float = 1.0) -> bool:
    """
    Benford's Law only holds for data that naturally spans multiple orders
    of magnitude. A narrow-banded subset -- e.g. monthly rent always ~$8,200,
    or payroll runs all in the $6,000-$45,000 range -- will show a "skewed"
    leading-digit distribution purely because of that narrow range, not
    because of any anomaly. Running the chi-square test on such a subset
    produces a confident, wrong answer. Skip the test rather than let it fire.
    """
    positive = amounts[amounts > 0]
    if len(positive) == 0:
        return False
    ratio = positive.max() / positive.min()
    return ratio > 0 and np.log10(ratio) >= min_orders_of_magnitude


def _leading_digits(amount: float, n_digits: int) -> int:
    s = str(int(round(abs(amount))))
    s = s.lstrip("0") or "0"
    if len(s) < n_digits:
        return int(s)
    return int(s[:n_digits])


def _chisquare_test(amounts: pd.Series, n_digits: int, expected_dist: dict):
    digits = amounts.apply(lambda a: _leading_digits(a, n_digits))
    digits = digits[digits > 0]
    if n_digits == 1:
        digits = digits[digits.between(1, 9)]
        keys = range(1, 10)
    else:
        digits = digits[digits.between(10, 99)]
        keys = range(10, 100)
    if len(digits) == 0:
        return None
    observed_counts = digits.value_counts().reindex(keys, fill_value=0)
    total = observed_counts.sum()
    expected_counts = pd.Series({k: expected_dist[k] * total for k in keys})
    stat, pvalue = chisquare(f_obs=observed_counts.values, f_exp=expected_counts.values)
    return pvalue, total


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    flags = []

    amounts = je_headers["amount"].abs()

    # ---- Population-level test ----
    if len(je_headers) >= config["benford_min_population"] and _sufficient_magnitude_spread(amounts):
        for rule_id, n_digits, dist in [("R01", 1, BENFORD_FIRST_DIGIT),
                                          ("R02", 2, BENFORD_FIRST_TWO_DIGIT)]:
            result = _chisquare_test(amounts, n_digits, dist)
            if result is None:
                continue
            pvalue, n = result
            if pvalue < config["benford_significance_level"]:
                for je_id in je_headers["je_id"]:
                    flags.append({
                        "je_id": je_id, "rule_id": rule_id,
                        "rule_name": f"Benford's Law -- population-level "
                                     f"{'first' if n_digits == 1 else 'first-two'}-digit deviation",
                        "weight": config["rule_weights"][rule_id],
                        "trigger_values": {"p_value": round(pvalue, 4), "population_n": int(n)},
                        "standard_reference": "ISA 520 / ISA 240.A47",
                    })
    else:
        context.setdefault("data_completeness_notes", []).append(
            f"Population size ({len(je_headers)}) is below the Benford minimum "
            f"({config['benford_min_population']}) -- R01/R02 population-level "
            f"test suppressed as statistically unreliable.")

    # ---- Segmented test: by preparer_id + primary debit account ----
    min_n = config["benford_segment_min_population"]
    sig = config["benford_segment_significance_level"]
    grouped = je_headers.groupby(["preparer_id", "primary_debit_account"])
    for (preparer_id, account), group in grouped:
        if len(group) < min_n:
            continue
        seg_amounts = group["amount"].abs()
        if not _sufficient_magnitude_spread(seg_amounts):
            continue
        for rule_id, n_digits, dist in [("R01", 1, BENFORD_FIRST_DIGIT),
                                          ("R02", 2, BENFORD_FIRST_TWO_DIGIT)]:
            result = _chisquare_test(seg_amounts, n_digits, dist)
            if result is None:
                continue
            pvalue, n = result
            if pvalue < sig:
                for je_id in group["je_id"]:
                    flags.append({
                        "je_id": je_id, "rule_id": rule_id,
                        "rule_name": f"Benford's Law -- segment deviation "
                                     f"(preparer={preparer_id}, account={account})",
                        "weight": config["rule_weights"][rule_id],
                        "trigger_values": {
                            "p_value": round(pvalue, 4), "segment_n": int(n),
                            "preparer_id": preparer_id, "account": account,
                        },
                        "standard_reference": "ISA 520 / ISA 240.A47",
                    })
    return flags
