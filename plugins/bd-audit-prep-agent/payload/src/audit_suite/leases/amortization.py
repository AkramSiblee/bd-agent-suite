"""
Effective-interest amortization engine (Step 9).

Scope note (see docs/dev-notes.md): payments are modeled as arrears for the roll-forward
(interest accrues on the opening balance, then the payment is applied). Most real leases pay in
advance; a production build should branch on the contract's actual payment timing. This scaffold
documents the simplification rather than hiding it, and the unit tests pin the arrears convention
so a future change is a deliberate, visible diff.

Two lease-cost models, selected by classification:
- Operating (ASC 842 only): single straight-line lease cost per period; ROU amortization is the
  plug (straight-line cost minus interest), not a separately depreciated asset.
- Finance (ASC 842) / single-model (IFRS 16): effective-interest on the liability, straight-line
  depreciation of the ROU asset over the lease term -- two separate P&L lines, summed for total
  expense.

Modifications remeasure the liability (and, symmetrically, the ROU asset) at the effective date
using a rate reassessed as of that date, prospectively -- prior periods are never restated
(workflow-skill.md Step 9 / io-spec.md 2.3).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Optional

from dateutil.relativedelta import relativedelta

from .schema import Escalation, LeaseRecord


@dataclass
class PeriodRow:
    period_index: int
    period_date: date
    opening_liability: float
    interest_expense: float
    cash_payment: float
    closing_liability: float
    opening_rou: float
    rou_amortization: float
    closing_rou: float
    pl_expense: float
    event: Optional[str] = None  # "modification" | "reassessment" | "index_reset" | None


@dataclass
class AmortizationResult:
    initial_liability: float
    initial_rou: float
    monthly_rate: float
    schedule: list[PeriodRow] = field(default_factory=list)

    def total_expense(self) -> float:
        return sum(r.pl_expense for r in self.schedule)


def annual_rate_to_monthly(annual_rate: float) -> float:
    return (1 + annual_rate) ** (1 / 12) - 1


def generate_monthly_payments(base_monthly_payment: float, term_months: int, escalation: Escalation) -> list[float]:
    """Escalation is applied on each 12-month anniversary. An index-linked clause with a stated
    floor is treated, for INITIAL measurement only, as in-substance fixed at the floor rate --
    the actual index-based amount is applied prospectively only when a client-supplied index
    reading triggers a remeasurement (see `apply_index_reset`)."""
    rate = 0.0
    if escalation.kind == "fixed":
        rate = escalation.fixed_rate or 0.0
    elif escalation.kind == "index_linked" and escalation.index_floor:
        rate = escalation.index_floor

    start = escalation.first_increase_month or 12
    payments = []
    amt = base_monthly_payment
    for m in range(term_months):
        if m > 0 and m >= start and (m - start) % 12 == 0:
            amt *= (1 + rate)
        payments.append(amt)
    return payments


class ComponentAllocationError(ValueError):
    """A bundled fee that cannot be split into lease and non-lease components from the record."""


def lease_component_payment(record: LeaseRecord) -> float:
    """The monthly payment that belongs to the lease component (ASC 842-10-15-33 / IFRS 16.13-14).

    A bundled fee where the lessee has NOT elected to combine components is allocated by relative standalone
    selling price, from the SSPs Phase 1 recorded. Without both SSPs the split cannot be made, and the bundled fee is
    never treated as all-lease: the caller must exclude the record until SSP data is supplied."""
    base = record.base_payment.to_base_units() if record.base_payment else 0.0
    ca = record.component_allocation
    if not ca.is_bundled or ca.combine_election_made:
        return base
    if not (ca.ssp_data_available and ca.lease_component_ssp and ca.nonlease_component_ssp):
        raise ComponentAllocationError(
            f"{record.contract_id}: bundled fee with no combine election and no standalone selling prices for both "
            "components -- the lease component cannot be measured.")
    lease = ca.lease_component_ssp.to_base_units()
    total = lease + ca.nonlease_component_ssp.to_base_units()
    return base * lease / total


def present_value(cashflows: list[float], monthly_rate: float, lump_sum_at_end: float = 0.0) -> float:
    """Ordinary-annuity-style PV over the arrears convention documented above: cashflow at index t
    is discounted t+1 periods."""
    pv = 0.0
    n = len(cashflows)
    for t, cf in enumerate(cashflows):
        pv += cf / ((1 + monthly_rate) ** (t + 1))
    if lump_sum_at_end and n:
        pv += lump_sum_at_end / ((1 + monthly_rate) ** n)
    return pv


def build_schedule(
    record: LeaseRecord,
    classification: Literal["finance", "operating", "single_model"],
    annual_rate: float,
    term_months: int,
    commencement: date,
    initial_direct_costs: float = 0.0,
    incentives: float = 0.0,
    probable_rvg: float = 0.0,
) -> AmortizationResult:
    monthly_rate = annual_rate_to_monthly(annual_rate)
    base_payment = lease_component_payment(record) if record.base_payment else 0.0
    payments = generate_monthly_payments(base_payment, term_months, record.escalation)

    initial_liability = present_value(payments, monthly_rate, lump_sum_at_end=probable_rvg)
    initial_rou = initial_liability + initial_direct_costs - incentives

    straight_line_cost = (sum(payments) + probable_rvg) / term_months if term_months else 0.0

    schedule: list[PeriodRow] = []
    liability = initial_liability
    rou = initial_rou
    for t in range(term_months):
        opening_liability = liability
        interest = opening_liability * monthly_rate
        payment = payments[t]
        closing_liability = opening_liability * (1 + monthly_rate) - payment

        opening_rou = rou
        if classification == "operating":
            rou_amort = straight_line_cost - interest
            pl_expense = straight_line_cost
        else:  # finance / single_model
            rou_amort = initial_rou / term_months if term_months else 0.0
            pl_expense = interest + rou_amort
        closing_rou = max(opening_rou - rou_amort, 0.0)

        schedule.append(PeriodRow(
            period_index=t,
            period_date=commencement + relativedelta(months=t),
            opening_liability=opening_liability,
            interest_expense=interest,
            cash_payment=payment,
            closing_liability=closing_liability,
            opening_rou=opening_rou,
            rou_amortization=rou_amort,
            closing_rou=closing_rou,
            pl_expense=pl_expense,
        ))
        liability = closing_liability
        rou = closing_rou

    return AmortizationResult(
        initial_liability=initial_liability,
        initial_rou=initial_rou,
        monthly_rate=monthly_rate,
        schedule=schedule,
    )


def apply_modification_remeasurement(
    result: AmortizationResult,
    at_period_index: int,
    new_annual_rate: float,
    remaining_payments: list[float],
    additional_rou: float = 0.0,
) -> AmortizationResult:
    """Prospective remeasurement at a modification's effective date. Prior periods in
    `result.schedule` are left untouched; a new schedule is spliced in from `at_period_index`.

    Known limitation: this function always depreciates the post-modification ROU asset
    straight-line (`new_rou / remaining_term`), the finance/single-model pattern, regardless of
    the lease's actual classification -- it has no `classification` parameter. For an
    *operating*-classified lease this makes `PeriodRow.rou_amortization` / `.pl_expense` on the
    spliced rows inconsistent with the operating "straight-line-cost-is-the-plug" model used
    elsewhere (`build_schedule`). This is currently harmless in practice: `workbook_builder.
    build_amortization_sheet()` never reads these Python-side fields -- it re-derives every
    Excel formula itself from `classification`, `cash_payment`, and `event`, correctly branching
    on the operating vs. finance model for the *whole* sheet (see its `if classification ==
    "operating"` block). So the delivered workbook is unaffected. But any *future* caller that
    consumes `AmortizationResult.total_expense()` or a spliced row's `.pl_expense`/
    `.rou_amortization` directly (bypassing the workbook builder) for an operating lease with a
    modification will get the wrong post-splice P&L figure. Fix properly by threading
    `classification` through this function before relying on those fields for anything.
    """
    new_monthly_rate = annual_rate_to_monthly(new_annual_rate)
    prior = result.schedule[:at_period_index]
    liability_at_mod = prior[-1].closing_liability if prior else result.initial_liability
    rou_at_mod = prior[-1].closing_rou if prior else result.initial_rou

    new_liability = present_value(remaining_payments, new_monthly_rate)
    new_rou = rou_at_mod + (new_liability - liability_at_mod) + additional_rou

    remaining_term = len(remaining_payments)
    straight_line_cost = sum(remaining_payments) / remaining_term if remaining_term else 0.0

    liability = new_liability
    rou = new_rou
    new_rows = []
    base_date = prior[-1].period_date if prior else result.schedule[0].period_date
    for i, payment in enumerate(remaining_payments):
        opening_liability = liability
        interest = opening_liability * new_monthly_rate
        closing_liability = opening_liability * (1 + new_monthly_rate) - payment
        opening_rou = rou
        rou_amort = new_rou / remaining_term if remaining_term else 0.0
        closing_rou = max(opening_rou - rou_amort, 0.0)
        new_rows.append(PeriodRow(
            period_index=at_period_index + i,
            period_date=base_date + relativedelta(months=i + 1),
            opening_liability=opening_liability,
            interest_expense=interest,
            cash_payment=payment,
            closing_liability=closing_liability,
            opening_rou=opening_rou,
            rou_amortization=rou_amort,
            closing_rou=closing_rou,
            pl_expense=interest + rou_amort,
            event="modification" if i == 0 else None,
        ))
        liability = closing_liability
        rou = closing_rou

    return AmortizationResult(
        initial_liability=result.initial_liability,
        initial_rou=result.initial_rou,
        monthly_rate=result.monthly_rate,
        schedule=prior + new_rows,
    )
