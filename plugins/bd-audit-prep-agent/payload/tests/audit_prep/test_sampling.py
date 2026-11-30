from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.sampling import (
    mus_sample_size, run_mus_sampling, attribute_sample_size,
    run_attribute_sampling, run_judgmental_sampling,
)

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def ar_items():
    subs, _gaps = io_utils.load_all_subledgers(DATA / "A3_SubLedgers.xlsx")
    return subs["AR"]


def test_mus_sample_size_increases_with_population_value():
    small = mus_sample_size(500000, 100000, 0, 0.95)
    large = mus_sample_size(3000000, 100000, 0, 0.95)
    assert large > small


def test_mus_sample_size_decreases_with_looser_tolerance():
    tight = mus_sample_size(1000000, 50000, 0, 0.95)
    loose = mus_sample_size(1000000, 200000, 0, 0.95)
    assert loose < tight


def test_mus_sample_size_rejects_invalid_params():
    with pytest.raises(ValueError):
        mus_sample_size(1000000, 10000, 20000, 0.95)  # tolerable < expected


def test_mus_sampling_selects_from_population_with_reproducible_seed(ar_items):
    r1 = run_mus_sampling("AR - Trade Receivables", ar_items,
                           tolerable_misstatement=100000, expected_misstatement=0,
                           confidence_level=0.95, seed=20260916)
    r2 = run_mus_sampling("AR - Trade Receivables", ar_items,
                           tolerable_misstatement=100000, expected_misstatement=0,
                           confidence_level=0.95, seed=20260916)
    assert r1.sample_size == r2.sample_size
    assert [s["item_id"] for s in r1.selected_items] == [s["item_id"] for s in r2.selected_items]
    assert r1.sample_size > 0
    assert r1.sample_size <= len(ar_items)


def test_mus_high_value_items_are_certain_hits(ar_items):
    # An item larger than the sampling interval must appear in the sample.
    total = sum(i.amount for i in ar_items)
    result = run_mus_sampling("AR", ar_items, tolerable_misstatement=150000,
                               expected_misstatement=0, confidence_level=0.95, seed=1)
    interval = result.parameters["sampling_interval"]
    largest = max(ar_items, key=lambda i: i.amount)
    if largest.amount >= interval:
        selected_ids = {s["item_id"] for s in result.selected_items}
        assert largest.item_id in selected_ids


def test_attribute_sample_size_increases_with_confidence():
    n90 = attribute_sample_size(0.05, 0.0, 0.90)
    n99 = attribute_sample_size(0.05, 0.0, 0.99)
    assert n99 > n90


def test_attribute_sampling_reproducible(ar_items):
    r1 = run_attribute_sampling("AR controls", ar_items, 0.05, 0.01, 0.95, seed=42)
    r2 = run_attribute_sampling("AR controls", ar_items, 0.05, 0.01, 0.95, seed=42)
    assert r1.sample_size == r2.sample_size
    assert r1.selected_items == r2.selected_items


def test_judgmental_sampling_records_rationale(ar_items):
    result = run_judgmental_sampling("AR - large balances", ar_items, 5, seed=7,
                                      rationale="All customers over GBP 100k selected for cut-off testing")
    assert result.method == "Judgmental/Haphazard"
    assert result.parameters["rationale"]
    assert result.sample_size == 5


def test_sample_never_exceeds_population_size(ar_items):
    result = run_mus_sampling("AR", ar_items, tolerable_misstatement=1000,
                               expected_misstatement=0, confidence_level=0.99, seed=1)
    assert result.sample_size <= len(ar_items)
