"""
Foreign-currency translation for consolidation (io-spec.md Section 3).

Scope note: this module handles TRANSLATION of a foreign entity's own-functional-currency lease
into the group reporting currency for consolidated reporting -- the lease liability (monetary) is
translated at the period-end spot rate, the ROU asset (non-monetary) at the historical rate from
commencement. It does not attempt full consolidation accounting (e.g. where the resulting
translation adjustment is booked -- typically CTA/OCI for a foreign operation, versus a P&L
remeasurement gain/loss for a genuine transactional exposure where the lease is denominated in a
currency other than the entity's own functional currency). That distinction is an engagement-level
consolidation judgment outside this agent's scope (workflow-skill.md non-triggers) -- flag it,
don't resolve it.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TranslatedAmount:
    functional_currency_amount: float
    group_currency_amount: float
    rate_used: float
    rate_basis: str  # "historical" | "period_end"


def translate_monetary(functional_amount: float, period_end_rate: float) -> TranslatedAmount:
    """Lease liability -- monetary; translate at the period-end (closing) rate every period."""
    return TranslatedAmount(
        functional_currency_amount=functional_amount,
        group_currency_amount=functional_amount * period_end_rate,
        rate_used=period_end_rate,
        rate_basis="period_end",
    )


def translate_non_monetary(functional_amount: float, historical_rate: float) -> TranslatedAmount:
    """ROU asset -- non-monetary; translate at the historical rate from commencement (or from a
    remeasurement date, for the incremental portion -- not modeled separately here)."""
    return TranslatedAmount(
        functional_currency_amount=functional_amount,
        group_currency_amount=functional_amount * historical_rate,
        rate_used=historical_rate,
        rate_basis="historical",
    )


def translation_adjustment(monetary_translated: TranslatedAmount, prior_group_amount: float) -> float:
    """Illustrative period-over-period translation movement on the monetary liability. Routing
    (CTA/OCI vs. P&L) is a consolidation-level call outside this agent's scope -- see module
    docstring."""
    return monetary_translated.group_currency_amount - prior_group_amount
