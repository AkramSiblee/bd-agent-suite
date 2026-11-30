"""Tier 1 structural checks (src/audit_suite/leases/validators.py)."""
from __future__ import annotations

from datetime import date

from audit_suite.leases.schema import ComponentAllocation, DiscountRateInfo
from audit_suite.leases.validators import (
    PopulationRow,
    check_component_ssp,
    check_missing_discount_rate,
    check_status_conflict,
    find_duplicate_contracts,
    find_orphan_amendments,
    run_all_record_level_checks,
)

from tests.leases.conftest import make_record


# --------------------------------------------------------------------------- duplicate detection

def test_find_duplicate_contracts_flags_near_identical_text_above_threshold():
    text = "This Lease Agreement is entered into between Landlord and Tenant. " * 20
    flags = find_duplicate_contracts({"A": text, "B": text}, threshold=0.80)
    assert len(flags) == 1
    assert flags[0].code == "DUPLICATE_CONTRACT"


def test_find_duplicate_contracts_does_not_flag_dissimilar_text():
    flags = find_duplicate_contracts(
        {"A": "Office lease for 123 Main Street, five year term.",
         "B": "Equipment lease for a fleet of forklifts, three year term."},
        threshold=0.80,
    )
    assert flags == []


def test_find_duplicate_contracts_respects_custom_threshold():
    # two texts that share a long common prefix but diverge -- similarity lands in a mid-range
    common = "Section 1. Premises. " * 15
    a = common + "Tenant shall occupy Suite 100."
    b = common + "Tenant shall occupy Suite 200 with a materially different fitout allowance clause here."
    flags_strict = find_duplicate_contracts({"A": a, "B": b}, threshold=0.95)
    flags_loose = find_duplicate_contracts({"A": a, "B": b}, threshold=0.50)
    assert flags_strict == []
    assert len(flags_loose) == 1


def test_find_duplicate_contracts_skips_empty_text():
    flags = find_duplicate_contracts({"A": "", "B": "some real text here"}, threshold=0.80)
    assert flags == []


def test_find_duplicate_contracts_never_reports_the_same_pair_twice():
    text = "identical contract text " * 10
    flags = find_duplicate_contracts({"A": text, "B": text, "C": "totally unrelated content"}, threshold=0.80)
    assert len(flags) == 1  # only (A, B), never (B, A) as a second entry


# --------------------------------------------------------------------------- orphan amendments

def test_find_orphan_amendments_flags_unresolvable_base_contract_id():
    rows = [
        PopulationRow("AMEND-1", "amend1.pdf", base_contract_id="BASE-999", contract_type="Amendment", status="active"),
    ]
    flags = find_orphan_amendments(rows)
    assert len(flags) == 1
    assert flags[0].code == "ORPHAN_AMENDMENT"


def test_find_orphan_amendments_does_not_flag_resolvable_base_contract_id():
    rows = [
        PopulationRow("BASE-1", "base.pdf", base_contract_id=None, contract_type="Lease", status="active"),
        PopulationRow("AMEND-1", "amend.pdf", base_contract_id="BASE-1", contract_type="Amendment", status="active"),
    ]
    flags = find_orphan_amendments(rows)
    assert flags == []


def test_find_orphan_amendments_flags_amendment_type_with_no_base_contract_id_linked():
    rows = [
        PopulationRow("AMEND-1", "amend.pdf", base_contract_id=None, contract_type="Lease Amendment", status="active"),
    ]
    flags = find_orphan_amendments(rows)
    assert len(flags) == 1
    assert flags[0].code == "ORPHAN_AMENDMENT"


def test_find_orphan_amendments_ignores_standalone_leases():
    rows = [
        PopulationRow("BASE-1", "base.pdf", base_contract_id=None, contract_type="Lease", status="active"),
    ]
    assert find_orphan_amendments(rows) == []


# --------------------------------------------------------------------------- status conflict

def test_check_status_conflict_flags_active_status_past_expiry():
    record = make_record(status_as_filed="active", expiry_date=date(2020, 1, 1))
    flags = check_status_conflict(record, as_of=date(2024, 1, 1))
    assert len(flags) == 1
    assert flags[0].code == "STATUS_EXPIRY_CONFLICT"


def test_check_status_conflict_no_flag_when_active_and_not_yet_expired():
    record = make_record(status_as_filed="active", expiry_date=date(2030, 1, 1))
    flags = check_status_conflict(record, as_of=date(2024, 1, 1))
    assert flags == []


def test_check_status_conflict_no_flag_for_expired_status_as_filed():
    record = make_record(status_as_filed="expired", expiry_date=date(2020, 1, 1))
    flags = check_status_conflict(record, as_of=date(2024, 1, 1))
    assert flags == []


# --------------------------------------------------------------------------- missing discount rate

def test_check_missing_discount_rate_flags_when_absent():
    record = make_record(discount_rate=None)
    flags = check_missing_discount_rate(record)
    assert len(flags) == 1
    assert flags[0].code == "NO_DISCOUNT_RATE"


def test_check_missing_discount_rate_silent_when_present():
    record = make_record(discount_rate=DiscountRateInfo(tier="ibr", rate=0.06, reasoning="test"))
    assert check_missing_discount_rate(record) == []


def test_check_missing_discount_rate_silent_when_excluded_from_amortization():
    """A duplicate/orphan/financing-arrangement record already carries its own, more specific
    flag -- it should not also get a generic 'no rate' flag just because nobody bothered
    supplying one for a contract that was never going into the schedule."""
    record = make_record(discount_rate=None, exclude_from_amortization=True, exclusion_reason="duplicate")
    assert check_missing_discount_rate(record) == []


# --------------------------------------------------------------------------- component SSP

def test_check_component_ssp_flags_bundled_no_election_no_ssp_data():
    record = make_record(component_allocation=ComponentAllocation(
        is_bundled=True, combine_election_made=False, ssp_data_available=False,
    ))
    flags = check_component_ssp(record)
    assert len(flags) == 1
    assert flags[0].code == "SSP_DATA_MISSING"


def test_check_component_ssp_silent_when_combine_election_made():
    record = make_record(component_allocation=ComponentAllocation(
        is_bundled=True, combine_election_made=True, ssp_data_available=False,
    ))
    assert check_component_ssp(record) == []


def test_check_component_ssp_silent_when_ssp_data_available():
    record = make_record(component_allocation=ComponentAllocation(
        is_bundled=True, combine_election_made=False, ssp_data_available=True,
    ))
    assert check_component_ssp(record) == []


def test_check_component_ssp_silent_when_not_bundled():
    record = make_record(component_allocation=ComponentAllocation(is_bundled=False))
    assert check_component_ssp(record) == []


# --------------------------------------------------------------------------- aggregate runner

def test_run_all_record_level_checks_aggregates_every_check():
    record = make_record(
        discount_rate=None,
        status_as_filed="active",
        expiry_date=date(2020, 1, 1),
        component_allocation=ComponentAllocation(
            is_bundled=True, combine_election_made=False, ssp_data_available=False,
        ),
    )
    flags = run_all_record_level_checks(record, as_of=date(2024, 1, 1))
    codes = {f.code for f in flags}
    assert codes == {"STATUS_EXPIRY_CONFLICT", "NO_DISCOUNT_RATE", "SSP_DATA_MISSING"}
