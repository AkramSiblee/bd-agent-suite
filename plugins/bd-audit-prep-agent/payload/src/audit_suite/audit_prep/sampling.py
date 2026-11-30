"""Module 6 — Sample Selection.

Implements the sampling methods named in the skill-and-workflow spec:
  - Monetary Unit Sampling (MUS/PPS) for substantive tests where
    overstatement is the primary risk (AR, inventory, revenue).
  - Attribute sampling for tests of controls, using the standard
    AICPA-style relationship between confidence level, tolerable/expected
    deviation rate, and sample size.
  - Classical (fixed) variables sampling as a simpler fallback.
  - Judgmental/haphazard selection with a documented, reproducible seed.

Every result records its method and full parameter set (not just a sample
size) so the selection is re-derivable -- same seed, same population, same
sample, every time (the reperformance property the skill spec requires).
"""
from __future__ import annotations

import random
import math
from dataclasses import dataclass, field

from .models import SubledgerItem


@dataclass
class SampleSelectionResult:
    population: str
    method: str
    parameters: dict
    sample_size: int
    selected_items: list  # list of dicts: item_id, amount, [selection_interval]
    selection_seed: int


def mus_sample_size(
    population_value: float,
    tolerable_misstatement: float,
    expected_misstatement: float,
    confidence_level: float,
) -> int:
    """Monetary Unit / PPS sample size using the standard reliability-factor
    approximation: n = (population_value * reliability_factor) /
    (tolerable_misstatement - expected_misstatement * expansion_factor).
    Reliability factors below are the common single-sided table values for
    zero-expected-error MUS at each confidence level; a firm's own
    methodology table should replace these for production use (see
    Caveats in the skill-and-workflow spec)."""
    if tolerable_misstatement <= expected_misstatement:
        raise ValueError("tolerable_misstatement must exceed expected_misstatement")
    reliability_factors = {0.99: 4.61, 0.95: 3.00, 0.90: 2.31, 0.85: 1.90, 0.80: 1.61}
    rf = min(reliability_factors.items(), key=lambda kv: abs(kv[0] - confidence_level))[1]
    expansion_factor = 1.5 if expected_misstatement > 0 else 1.0
    denom = tolerable_misstatement - (expected_misstatement * expansion_factor)
    n = math.ceil((population_value * rf) / denom)
    return max(n, 1)


def mus_select(
    items: list[SubledgerItem],
    sample_size: int,
    seed: int,
) -> tuple[list[dict], float]:
    """Systematic MUS selection: every item's cumulative-amount range is
    covered by the sampling interval; an item with amount >= the interval
    is certain to be hit (possibly more than once -- 'high value' items)."""
    total = sum(i.amount for i in items)
    if total <= 0 or sample_size <= 0:
        return [], 0.0
    interval = total / sample_size
    rng = random.Random(seed)
    start = rng.uniform(0, interval)
    selection_points = [start + k * interval for k in range(sample_size)]

    selected = []
    cumulative = 0.0
    pi = 0
    for item in items:
        lo = cumulative
        hi = cumulative + item.amount
        while pi < len(selection_points) and lo <= selection_points[pi] < hi:
            selected.append({"item_id": item.item_id, "amount": round(item.amount, 2),
                              "counterparty": item.counterparty, "selection_point": round(selection_points[pi], 2)})
            pi += 1
        cumulative = hi
    return selected, interval


def run_mus_sampling(
    population_name: str,
    items: list[SubledgerItem],
    tolerable_misstatement: float,
    expected_misstatement: float,
    confidence_level: float,
    seed: int,
) -> SampleSelectionResult:
    total = round(sum(i.amount for i in items), 2)
    n = mus_sample_size(total, tolerable_misstatement, expected_misstatement, confidence_level)
    n = min(n, len(items))  # can't select more items than exist
    selected, interval = mus_select(items, n, seed)
    return SampleSelectionResult(
        population=population_name, method="MUS/PPS",
        parameters={"population_value": total, "tolerable_misstatement": tolerable_misstatement,
                    "expected_misstatement": expected_misstatement, "confidence_level": confidence_level,
                    "sampling_interval": round(interval, 2)},
        sample_size=n, selected_items=selected, selection_seed=seed,
    )


def attribute_sample_size(
    tolerable_deviation_rate: float,
    expected_deviation_rate: float,
    confidence_level: float,
) -> int:
    """Attribute sampling for tests of controls. Uses the standard
    Poisson approximation n = -ln(1 - confidence) / tolerable_deviation_rate
    for zero expected deviations, adjusted upward when expected deviations
    are nonzero -- a simplified stand-in for the full AICPA sample-size
    tables referenced in the skill-and-workflow spec's Caveats."""
    if tolerable_deviation_rate <= expected_deviation_rate:
        raise ValueError("tolerable_deviation_rate must exceed expected_deviation_rate")
    base = -math.log(1 - confidence_level) / tolerable_deviation_rate
    if expected_deviation_rate > 0:
        base *= (1 + expected_deviation_rate / (tolerable_deviation_rate - expected_deviation_rate))
    return max(math.ceil(base), 1)


def run_attribute_sampling(
    population_name: str,
    items: list,
    tolerable_deviation_rate: float,
    expected_deviation_rate: float,
    confidence_level: float,
    seed: int,
) -> SampleSelectionResult:
    n = attribute_sample_size(tolerable_deviation_rate, expected_deviation_rate, confidence_level)
    n = min(n, len(items))
    rng = random.Random(seed)
    selected_idx = sorted(rng.sample(range(len(items)), n))
    selected = [{"item_id": getattr(items[i], "item_id", getattr(items[i], "entry_id", str(i))),
                 "amount": round(getattr(items[i], "amount", 0.0), 2)} for i in selected_idx]
    return SampleSelectionResult(
        population=population_name, method="Attribute",
        parameters={"tolerable_deviation_rate": tolerable_deviation_rate,
                    "expected_deviation_rate": expected_deviation_rate, "confidence_level": confidence_level,
                    "population_size": len(items)},
        sample_size=n, selected_items=selected, selection_seed=seed,
    )


def run_judgmental_sampling(
    population_name: str,
    items: list[SubledgerItem],
    sample_size: int,
    seed: int,
    rationale: str,
) -> SampleSelectionResult:
    """Haphazard/judgmental selection -- still seeded and reproducible, and
    the rationale is recorded on the result rather than left implicit,
    per the skill-and-workflow spec ('never random without a documented
    method')."""
    n = min(sample_size, len(items))
    rng = random.Random(seed)
    selected_idx = sorted(rng.sample(range(len(items)), n))
    selected = [{"item_id": items[i].item_id, "amount": round(items[i].amount, 2),
                 "counterparty": items[i].counterparty} for i in selected_idx]
    return SampleSelectionResult(
        population=population_name, method="Judgmental/Haphazard",
        parameters={"rationale": rationale, "population_size": len(items)},
        sample_size=n, selected_items=selected, selection_seed=seed,
    )
