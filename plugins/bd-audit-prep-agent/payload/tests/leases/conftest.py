"""Shared fixtures for the deterministic-core test suite.

These build minimal, valid `LeaseRecord`s in Python rather than loading the sample engagement's
JSON files, so a test failure points at the engine, not at fixture drift. The sample engagement's
`sample_engagement/Working/05_Leases/lease_records/*.json` remain the closest thing to a golden-output
fixture for Phase 1 judgment calls (see CLAUDE.md) -- these tests exercise Phase 2 only.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest


from audit_suite.leases.schema import (  # noqa: E402
    ClassificationInputs,
    DiscountRateInfo,
    Escalation,
    LeaseRecord,
    Money,
    RelatedPartyInfo,
)


def make_record(**overrides) -> LeaseRecord:
    """A plain-vanilla 36-month USD operating-profile lease, no options, no escalation, fixed
    IBR of 6%. Override any field via kwargs (e.g. make_record(base_term_months=60))."""
    defaults = dict(
        contract_id="TEST-001",
        file_name="TEST-001.pdf",
        counterparty="Test Landlord LLC",
        legal_entity="Test Opco Inc.",
        functional_currency="USD",
        commencement_date=date(2024, 1, 1),
        expiry_date=date(2026, 12, 31),
        base_term_months=36,
        base_payment=Money(amount=10000, currency="USD"),
        discount_rate=DiscountRateInfo(tier="ibr", rate=0.06, reasoning="test fixture"),
        classification_inputs=ClassificationInputs(),
    )
    defaults.update(overrides)
    return LeaseRecord(**defaults)


@pytest.fixture
def base_record():
    return make_record()
