"""ASC 842 lessee classification / IFRS 16 single-model (src/audit_suite/leases/classification.py)."""
from __future__ import annotations

from audit_suite.leases.classification import classify, classify_asc842, classify_ifrs16
from audit_suite.leases.schema import ClassificationInputs

from tests.leases.conftest import make_record


def test_classify_asc842_no_criteria_met_is_operating():
    record = make_record(classification_inputs=ClassificationInputs(
        ownership_transfers=False,
        purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False,
        pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ))
    result = classify_asc842(record)
    assert result.classification == "operating"
    assert result.criteria_met == []


def test_classify_asc842_ownership_transfer_is_finance():
    record = make_record(classification_inputs=ClassificationInputs(ownership_transfers=True))
    result = classify_asc842(record)
    assert result.classification == "finance"
    assert "ownership_transfers" in result.criteria_met


def test_classify_asc842_pv_substantially_all_is_finance():
    record = make_record(classification_inputs=ClassificationInputs(pv_substantially_all_fair_value=True))
    result = classify_asc842(record)
    assert result.classification == "finance"


def test_classify_asc842_specialized_asset_is_finance():
    record = make_record(classification_inputs=ClassificationInputs(asset_specialized_no_alternative_use=True))
    result = classify_asc842(record)
    assert result.classification == "finance"


def test_classify_asc842_purchase_reasonably_certain_via_option_helper_counts_as_criterion():
    from audit_suite.leases.schema import EconomicPenaltyAnalysis, OptionTerm

    purchase = OptionTerm(
        option_type="purchase",
        analysis=EconomicPenaltyAnalysis(reasoning="bargain price", conclusion="reasonably_certain"),
    )
    record = make_record(options=[purchase])
    result = classify_asc842(record)
    assert result.classification == "finance"
    assert "purchase_option_reasonably_certain" in result.criteria_met


def test_classify_asc842_all_criteria_unassessed_flags_missing_inputs():
    record = make_record(classification_inputs=ClassificationInputs())  # all None (default)
    result = classify_asc842(record)
    assert result.classification == "operating"
    assert any(f.code == "CLASSIFICATION_INPUTS_MISSING" for f in result.flags)


def test_classify_asc842_at_least_one_criterion_assessed_suppresses_missing_inputs_flag():
    record = make_record(classification_inputs=ClassificationInputs(ownership_transfers=False))
    result = classify_asc842(record)
    assert not any(f.code == "CLASSIFICATION_INPUTS_MISSING" for f in result.flags)


def test_classify_ifrs16_is_always_single_model():
    record = make_record(classification_inputs=ClassificationInputs(ownership_transfers=True))
    result = classify_ifrs16(record)
    assert result.classification == "single_model"
    assert result.criteria_met == []
    assert result.flags == []


def test_classify_dispatcher_returns_one_result_per_requested_framework():
    record = make_record()
    results = classify(record, ["ASC842", "IFRS16"])
    frameworks = {r.framework for r in results}
    assert frameworks == {"ASC842", "IFRS16"}
    assert len(results) == 2


def test_classify_dispatcher_respects_framework_subset():
    record = make_record()
    results = classify(record, ["IFRS16"])
    assert len(results) == 1
    assert results[0].framework == "IFRS16"
