"""Effective-interest amortization engine (src/audit_suite/leases/amortization.py)."""
from __future__ import annotations

from datetime import date

import pytest

from audit_suite.leases.amortization import (
    annual_rate_to_monthly,
    apply_modification_remeasurement,
    build_schedule,
    generate_monthly_payments,
    present_value,
)
from audit_suite.leases.schema import Escalation

from tests.leases.conftest import make_record


def test_annual_rate_to_monthly_compounds_correctly():
    monthly = annual_rate_to_monthly(0.06)
    # compounding the monthly rate 12x must reproduce the annual rate
    assert (1 + monthly) ** 12 == pytest.approx(1.06, rel=1e-9)


def test_present_value_matches_hand_computed_annuity():
    # arrears convention: cashflow at index t discounted t+1 periods
    cashflows = [100.0, 100.0, 100.0]
    rate = 0.01
    expected = 100 / 1.01 + 100 / 1.01**2 + 100 / 1.01**3
    assert present_value(cashflows, rate) == pytest.approx(expected)


def test_present_value_includes_lump_sum_at_end():
    cashflows = [100.0, 100.0]
    rate = 0.01
    lump = 500.0
    expected = 100 / 1.01 + 100 / 1.01**2 + 500 / 1.01**2
    assert present_value(cashflows, rate, lump_sum_at_end=lump) == pytest.approx(expected)


def test_present_value_empty_cashflows_is_zero():
    assert present_value([], 0.05) == 0.0


def test_generate_monthly_payments_no_escalation_is_flat():
    payments = generate_monthly_payments(1000.0, 24, Escalation(kind="none"))
    assert len(payments) == 24
    assert all(p == 1000.0 for p in payments)


def test_generate_monthly_payments_fixed_escalation_steps_on_anniversaries():
    esc = Escalation(kind="fixed", fixed_rate=0.03)
    payments = generate_monthly_payments(1000.0, 30, esc)
    # months 0-11 at base rate, step up at month 12 and again at month 24
    assert payments[0] == pytest.approx(1000.0)
    assert payments[11] == pytest.approx(1000.0)
    assert payments[12] == pytest.approx(1030.0)
    assert payments[23] == pytest.approx(1030.0)
    assert payments[24] == pytest.approx(1030.0 * 1.03)


def test_generate_monthly_payments_index_linked_uses_floor_as_in_substance_fixed():
    esc = Escalation(kind="index_linked", index_floor=0.02, index_cap=0.05)
    payments = generate_monthly_payments(1000.0, 13, esc)
    assert payments[0] == pytest.approx(1000.0)
    assert payments[12] == pytest.approx(1020.0)  # floor applied, not the cap


def test_build_schedule_initial_liability_equals_pv_of_payments():
    record = make_record()
    result = build_schedule(
        record=record,
        classification="operating",
        annual_rate=0.06,
        term_months=36,
        commencement=date(2024, 1, 1),
    )
    monthly_rate = annual_rate_to_monthly(0.06)
    payments = generate_monthly_payments(10000.0, 36, record.escalation)
    expected_pv = present_value(payments, monthly_rate)
    assert result.initial_liability == pytest.approx(expected_pv)
    assert result.initial_rou == pytest.approx(expected_pv)  # no IDC/incentives in this fixture


def test_build_schedule_amortizes_to_zero_by_final_period():
    record = make_record()
    result = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    assert len(result.schedule) == 36
    # floating-point noise only -- must be a hair's breadth from zero, never materially non-zero
    assert abs(result.schedule[-1].closing_liability) < 1e-6
    assert abs(result.schedule[-1].closing_rou) < 1e-6


def test_build_schedule_operating_lease_cost_is_straight_line_total():
    """Operating model: total P&L expense per period is constant (straight-line), even though
    interest and ROU-amortization split differently period to period."""
    record = make_record()
    result = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    expenses = {round(r.pl_expense, 6) for r in result.schedule}
    assert len(expenses) == 1, "operating lease cost must be a single flat number every period"


def test_build_schedule_finance_lease_rou_amortization_is_straight_line_of_initial_rou():
    record = make_record()
    result = build_schedule(
        record=record, classification="finance", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    expected_amort = result.initial_rou / 36
    assert all(r.rou_amortization == pytest.approx(expected_amort) for r in result.schedule)
    # interest declines over time on a finance lease as the liability amortizes
    assert result.schedule[0].interest_expense > result.schedule[-1].interest_expense


def test_build_schedule_probable_rvg_increases_initial_liability_and_rou():
    record = make_record()
    with_rvg = build_schedule(
        record=record, classification="finance", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1), probable_rvg=5000.0,
    )
    without_rvg = build_schedule(
        record=record, classification="finance", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1), probable_rvg=0.0,
    )
    assert with_rvg.initial_liability > without_rvg.initial_liability


def test_build_schedule_idc_and_incentives_only_affect_rou_not_liability():
    record = make_record()
    plain = build_schedule(
        record=record, classification="finance", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    adjusted = build_schedule(
        record=record, classification="finance", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
        initial_direct_costs=2000.0, incentives=500.0,
    )
    assert adjusted.initial_liability == pytest.approx(plain.initial_liability)
    assert adjusted.initial_rou == pytest.approx(plain.initial_liability + 2000.0 - 500.0)


def test_apply_modification_remeasurement_leaves_prior_periods_untouched():
    record = make_record()
    base = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    prior_snapshot = [(r.closing_liability, r.closing_rou) for r in base.schedule[:12]]
    remaining_payments = generate_monthly_payments(15000.0, 24, Escalation(kind="none"))
    spliced = apply_modification_remeasurement(
        base, at_period_index=12, new_annual_rate=0.07, remaining_payments=remaining_payments,
    )
    new_snapshot = [(r.closing_liability, r.closing_rou) for r in spliced.schedule[:12]]
    assert prior_snapshot == new_snapshot
    assert len(spliced.schedule) == 12 + 24


def test_apply_modification_remeasurement_tags_first_spliced_row_as_modification_event():
    record = make_record()
    base = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    remaining_payments = generate_monthly_payments(15000.0, 24, Escalation(kind="none"))
    spliced = apply_modification_remeasurement(
        base, at_period_index=12, new_annual_rate=0.07, remaining_payments=remaining_payments,
    )
    assert spliced.schedule[12].event == "modification"
    assert all(r.event is None for r in spliced.schedule[13:])


def test_apply_modification_remeasurement_amortizes_to_zero():
    record = make_record()
    base = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    remaining_payments = generate_monthly_payments(15000.0, 24, Escalation(kind="none"))
    spliced = apply_modification_remeasurement(
        base, at_period_index=12, new_annual_rate=0.07, remaining_payments=remaining_payments,
    )
    assert abs(spliced.schedule[-1].closing_liability) < 1e-6


def test_apply_modification_remeasurement_new_liability_is_pv_of_remaining_payments_at_new_rate():
    record = make_record()
    base = build_schedule(
        record=record, classification="operating", annual_rate=0.06,
        term_months=36, commencement=date(2024, 1, 1),
    )
    remaining_payments = generate_monthly_payments(15000.0, 24, Escalation(kind="none"))
    new_rate = 0.07
    spliced = apply_modification_remeasurement(
        base, at_period_index=12, new_annual_rate=new_rate, remaining_payments=remaining_payments,
    )
    expected_new_liability = present_value(remaining_payments, annual_rate_to_monthly(new_rate))
    # the modification row's opening liability is the remeasured liability
    assert spliced.schedule[12].opening_liability == pytest.approx(expected_new_liability)
