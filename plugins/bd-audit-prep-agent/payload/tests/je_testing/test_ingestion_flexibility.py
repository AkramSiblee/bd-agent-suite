"""
Tests for the flexible-input ingestion added on top of the original
mapping-config-required design. See src/ingestion.py's module docstring.
"""
import pandas as pd

from audit_suite.je_testing.ingestion import apply_mapping, MappingReport


def test_auto_detects_common_headers_with_no_mapping_config():
    raw = pd.DataFrame([
        {"Doc No": "JE-1", "Line No": 1, "Post Date": "2026-02-01",
         "Prepared By": "jalvarez", "GL Acct": "6400",
         "Debit": 100.0, "Credit": 0.0, "Currency": "USD",
         "Memo": "office supplies", "Doc Type": "JE", "Period": "P08"},
    ])
    mapped, issues, report = apply_mapping(raw, mapping={})
    assert not [i for i in issues if i.severity == "blocking"]
    assert mapped.loc[0, "je_id"] == "JE-1"
    assert mapped.loc[0, "preparer_id"] == "jalvarez"
    assert mapped.loc[0, "debit_amount"] == 100.0
    assert "je_id" in report.auto_detected_fields
    assert report.explicit_fields == {}


def test_explicit_mapping_overrides_auto_detection():
    raw = pd.DataFrame([
        {"Doc No": "JE-1", "Weird Col": "jalvarez_override", "Post Date": "2026-02-01",
         "Prepared By": "jalvarez", "GL Acct": "6400",
         "Debit": 100.0, "Credit": 0.0, "Period": "P08"},
    ])
    mapping = {"field_mapping": {"preparer_id": "Weird Col"}}
    mapped, issues, report = apply_mapping(raw, mapping)
    assert mapped.loc[0, "preparer_id"] == "jalvarez_override"
    assert report.explicit_fields["preparer_id"] == "Weird Col"
    # "Prepared By" should NOT also get auto-mapped to preparer_id since
    # that standard field is already claimed by the explicit mapping.
    assert "preparer_id" not in report.auto_detected_fields


def test_signed_net_amount_column_splits_into_debit_credit():
    raw = pd.DataFrame([
        {"Document Number": "JE-1", "Posting Date": "2026-02-01",
         "Created By": "jalvarez", "GL Account": "6400", "Net Amount": 250.0,
         "Period": "P08"},
        {"Document Number": "JE-1", "Posting Date": "2026-02-01",
         "Created By": "jalvarez", "GL Account": "1000", "Net Amount": -250.0,
         "Period": "P08"},
    ])
    mapped, issues, report = apply_mapping(raw, mapping={})
    assert not [i for i in issues if i.severity == "blocking"]
    assert mapped.loc[0, "debit_amount"] == 250.0
    assert mapped.loc[0, "credit_amount"] == 0.0
    assert mapped.loc[1, "debit_amount"] == 0.0
    assert mapped.loc[1, "credit_amount"] == 250.0
    assert any("derived from signed column" in d for d in report.derived_fields)


def test_missing_required_field_is_blocking_with_helpful_message():
    raw = pd.DataFrame([{"Some Column": "value", "Another": 1}])
    mapped, issues, report = apply_mapping(raw, mapping={})
    blocking = [i for i in issues if i.severity == "blocking"]
    assert blocking
    assert blocking[0].error_code == "E001"
    assert "Some Column" in blocking[0].message  # available columns listed


def test_missing_entity_id_defaults_to_single_entity():
    raw = pd.DataFrame([
        {"Document Number": "JE-1", "Posting Date": "2026-02-01",
         "Created By": "jalvarez", "GL Account": "6400",
         "Debit Amt": 100.0, "Credit Amt": 0.0, "Period": "P08"},
    ])
    mapped, issues, report = apply_mapping(raw, mapping={})
    assert mapped.loc[0, "entity_id"] == "DEFAULT-ENTITY"
    assert any("single entity" in n for n in report.notes)
