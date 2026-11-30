"""FX translation mechanics (src/audit_suite/leases/fx.py) -- translation only, not full consolidation
accounting or P&L remeasurement (see module docstring for the scoped-out parts)."""
from __future__ import annotations

import pytest

from audit_suite.leases.fx import translate_monetary, translate_non_monetary, translation_adjustment


def test_translate_monetary_uses_period_end_rate():
    result = translate_monetary(functional_amount=1000.0, period_end_rate=1.10)
    assert result.group_currency_amount == pytest.approx(1100.0)
    assert result.rate_used == pytest.approx(1.10)
    assert result.rate_basis == "period_end"


def test_translate_non_monetary_uses_historical_rate():
    result = translate_non_monetary(functional_amount=1000.0, historical_rate=1.05)
    assert result.group_currency_amount == pytest.approx(1050.0)
    assert result.rate_used == pytest.approx(1.05)
    assert result.rate_basis == "historical"


def test_translate_monetary_and_non_monetary_diverge_when_rate_moves():
    """The whole point of the monetary/non-monetary split: the liability re-translates every
    period, the ROU asset stays pinned at its historical rate -- so a rate move after
    commencement must produce two different group-currency figures for the same functional
    amount."""
    monetary = translate_monetary(functional_amount=1000.0, period_end_rate=1.20)
    non_monetary = translate_non_monetary(functional_amount=1000.0, historical_rate=1.05)
    assert monetary.group_currency_amount != non_monetary.group_currency_amount


def test_translation_adjustment_is_the_period_over_period_movement():
    monetary = translate_monetary(functional_amount=1000.0, period_end_rate=1.20)
    prior_group_amount = 1000.0 * 1.10  # last period's translated balance
    adj = translation_adjustment(monetary, prior_group_amount)
    assert adj == pytest.approx(1000.0 * 1.20 - 1000.0 * 1.10)


def test_translation_adjustment_zero_when_rate_unchanged():
    monetary = translate_monetary(functional_amount=1000.0, period_end_rate=1.10)
    adj = translation_adjustment(monetary, prior_group_amount=1000.0 * 1.10)
    assert adj == pytest.approx(0.0)
