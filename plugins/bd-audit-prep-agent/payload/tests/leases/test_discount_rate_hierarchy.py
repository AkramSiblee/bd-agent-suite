"""Discount-rate tier hierarchy (src/audit_suite/leases/discount_rate.py): Tier 1 implicit > Tier 2 IBR
> Tier 3 risk-free, resolved deterministically -- never silently defaulted."""
from __future__ import annotations

from datetime import date

import pytest

from audit_suite.leases.discount_rate import (
    RateBand,
    effective_term_years,
    lookup_band_rate,
    parse_term_band,
    resolve_discount_rate,
)
from audit_suite.leases.schema import DiscountRateInfo, EconomicPenaltyAnalysis, OptionTerm

from tests.leases.conftest import make_record

USD_IBR_BANDS = [
    RateBand(currency="USD", lo_years=0.0, hi_years=3.0, rate=0.05, source="IBR table row 1"),
    RateBand(currency="USD", lo_years=3.0, hi_years=5.0, rate=0.06, source="IBR table row 2"),
    RateBand(currency="USD", lo_years=5.0, hi_years=10.0, rate=0.07, source="IBR table row 3"),
]
USD_RF_BANDS = [
    RateBand(currency="USD", lo_years=0.0, hi_years=10.0, rate=0.045, source="Treasury curve"),
]


def test_parse_term_band_basic():
    assert parse_term_band("3-5 years") == (3.0, 5.0)
    assert parse_term_band("0-3 years") == (0.0, 3.0)
    assert parse_term_band("0-3 year") == (0.0, 3.0)


def test_lookup_band_rate_picks_correct_band():
    band = lookup_band_rate(USD_IBR_BANDS, "USD", 4.0)
    assert band is not None
    assert band.rate == 0.06


def test_lookup_band_rate_boundary_is_upper_inclusive_lower_exclusive():
    # bands are (lo, hi] per discount_rate.lookup_band_rate's "lo_years < term_years <= hi_years"
    band_at_3 = lookup_band_rate(USD_IBR_BANDS, "USD", 3.0)
    assert band_at_3.rate == 0.05
    band_just_over_3 = lookup_band_rate(USD_IBR_BANDS, "USD", 3.01)
    assert band_just_over_3.rate == 0.06


def test_lookup_band_rate_no_match_returns_none():
    assert lookup_band_rate(USD_IBR_BANDS, "EUR", 4.0) is None
    assert lookup_band_rate(USD_IBR_BANDS, "USD", 50.0) is None


def test_effective_term_years_adds_reasonably_certain_renewal():
    renewal = OptionTerm(
        option_type="renewal", term_months=24,
        analysis=EconomicPenaltyAnalysis(reasoning="test", conclusion="reasonably_certain"),
    )
    record = make_record(base_term_months=36, options=[renewal])
    assert effective_term_years(record) == pytest.approx((36 + 24) / 12.0)


def test_effective_term_years_ignores_renewal_not_reasonably_certain():
    renewal = OptionTerm(
        option_type="renewal", term_months=24,
        analysis=EconomicPenaltyAnalysis(reasoning="test", conclusion="not_reasonably_certain"),
    )
    record = make_record(base_term_months=36, options=[renewal])
    assert effective_term_years(record) == pytest.approx(36 / 12.0)


def test_resolve_discount_rate_tier1_implicit_used_directly_no_lookup():
    record = make_record(discount_rate=DiscountRateInfo(
        tier="implicit", rate=0.0784, implicit_rate_determinable=True, reasoning="IRR-derived",
    ))
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate == pytest.approx(0.0784)
    assert resolved.tier == "implicit"
    assert resolved.flags == []


def test_resolve_discount_rate_implicit_marked_but_not_quantified_flags():
    record = make_record(discount_rate=DiscountRateInfo(tier="implicit", rate=None, reasoning="n/a"))
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate is None
    assert any(f.code == "IMPLICIT_RATE_NOT_QUANTIFIED" for f in resolved.flags)


def test_resolve_discount_rate_tier2_ibr_falls_back_to_band_lookup():
    record = make_record(
        base_term_months=48,  # 4 years -> the 3-5yr band
        discount_rate=DiscountRateInfo(tier="ibr", rate=None, reasoning="no explicit rate given"),
    )
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate == pytest.approx(0.06)
    assert resolved.tier == "ibr"
    assert resolved.flags == []


def test_resolve_discount_rate_tier2_ibr_missing_band_flags_and_returns_none():
    record = make_record(
        functional_currency="EUR",
        discount_rate=DiscountRateInfo(tier="ibr", rate=None, reasoning="no explicit rate given"),
    )
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate is None
    assert any(f.code == "NO_IBR_BAND" for f in resolved.flags)


def test_resolve_discount_rate_tier3_risk_free_band_lookup():
    record = make_record(discount_rate=DiscountRateInfo(tier="risk_free", rate=None, reasoning="nonpublic election"))
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate == pytest.approx(0.045)
    assert resolved.tier == "risk_free"


def test_resolve_discount_rate_no_discount_rate_info_at_all_flags_and_returns_none():
    record = make_record(discount_rate=None)
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.rate is None
    assert resolved.tier == "none"
    assert any(f.code == "NO_DISCOUNT_RATE" for f in resolved.flags)


def test_resolve_discount_rate_never_silently_substitutes_a_different_tier():
    """An IBR lease with no covering band must come back with rate=None, tier still 'ibr' --
    never silently fall through to risk-free or an unrelated band."""
    record = make_record(
        functional_currency="EUR",
        discount_rate=DiscountRateInfo(tier="ibr", rate=None, reasoning="no explicit rate given"),
    )
    resolved = resolve_discount_rate(record, USD_IBR_BANDS, USD_RF_BANDS)
    assert resolved.tier == "ibr"
    assert resolved.rate is None
