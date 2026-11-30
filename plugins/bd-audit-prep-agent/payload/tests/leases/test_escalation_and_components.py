"""Engine additions from the 2026-11-05 Phase 1 pass on the sample: a rent increase that starts after a fixed period
(RE-007: fixed four years, then +3% a year) and a bundled fee split by relative standalone selling price (RE-012)."""
import pytest

from audit_suite.leases.amortization import ComponentAllocationError, generate_monthly_payments, lease_component_payment
from audit_suite.leases.schema import ComponentAllocation, Escalation, LeaseRecord, Money


def test_first_increase_after_four_years():
    p = generate_monthly_payments(52000, 96, Escalation(kind="fixed", fixed_rate=0.03, first_increase_month=48))
    assert p[47] == 52000 and p[48] == pytest.approx(52000 * 1.03) and p[60] == pytest.approx(52000 * 1.03 ** 2)


def test_default_first_increase_is_the_first_anniversary():
    p = generate_monthly_payments(1000, 25, Escalation(kind="fixed", fixed_rate=0.02))
    assert p[11] == 1000 and p[12] == pytest.approx(1020) and p[24] == pytest.approx(1000 * 1.02 ** 2)


def _record(**ca):
    return LeaseRecord(contract_id="X", file_name="X.pdf", counterparty="C", legal_entity="E", functional_currency="USD",
                       base_payment=Money(amount=148000, currency="USD"), component_allocation=ComponentAllocation(**ca))


def test_bundled_fee_allocated_by_relative_ssp():
    rec = _record(is_bundled=True, lease_component_ssp=Money(amount=121000, currency="USD"),
                  nonlease_component_ssp=Money(amount=31000, currency="USD"))
    assert lease_component_payment(rec) == pytest.approx(148000 * 121000 / 152000)


def test_combine_election_keeps_the_whole_fee():
    assert lease_component_payment(_record(is_bundled=True, combine_election_made=True)) == 148000


def test_bundled_fee_without_ssp_is_never_treated_as_all_lease():
    with pytest.raises(ComponentAllocationError):
        lease_component_payment(_record(is_bundled=True, ssp_data_available=False))
