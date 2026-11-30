import pandas as pd

from audit_suite.je_testing.rules import r03_round_dollar, r07_segregation_of_duties, r09_reversal


def test_r03_flags_round_dollar_above_floor(base_config):
    je_headers = pd.DataFrame([
        {"je_id": "JE-1", "amount": 75000.00},   # round, above floor -> should flag
        {"je_id": "JE-2", "amount": 1234.56},    # not round -> should not flag
    ])
    flags = r03_round_dollar.evaluate(je_headers, {"config": base_config})
    flagged_ids = {f["je_id"] for f in flags}
    assert flagged_ids == {"JE-1"}


def test_r07_flags_same_preparer_and_approver(base_config):
    je_headers = pd.DataFrame([
        {"je_id": "JE-1", "preparer_id": "swhitfield", "approver_id": "swhitfield",
         "entity_id": "ENT-01"},   # new deficiency, not in known-limitation list
        {"je_id": "JE-2", "preparer_id": "lbianchi", "approver_id": "lbianchi",
         "entity_id": "ENT-03"},   # known limitation entity
        {"je_id": "JE-3", "preparer_id": "jalvarez", "approver_id": "swhitfield",
         "entity_id": "ENT-01"},   # proper segregation -> should not flag
    ])
    # The known limitation is an engagement setting (Working/07/engagement_config.yaml), not a product default.
    config = {**base_config, "known_sod_limitation_entities": ["ENT-03"]}
    flags = r07_segregation_of_duties.evaluate(je_headers, {"config": config})
    by_id = {f["je_id"]: f for f in flags}
    assert set(by_id.keys()) == {"JE-1", "JE-2"}
    assert by_id["JE-1"]["trigger_values"]["known_limitation"] is False
    assert by_id["JE-2"]["trigger_values"]["known_limitation"] is True


def test_r09_flags_matched_reversal_pair(base_config):
    je_headers = pd.DataFrame([
        {"je_id": "JE-ORIG", "entity_id": "ENT-01", "posting_date": pd.Timestamp("2025-09-29").date(),
         "amount": 32500.00, "primary_debit_account": "2150", "primary_credit_account": "6900"},
        {"je_id": "JE-REV", "entity_id": "ENT-01", "posting_date": pd.Timestamp("2025-10-01").date(),
         "amount": 32500.00, "primary_debit_account": "6900", "primary_credit_account": "2150"},
        {"je_id": "JE-UNRELATED", "entity_id": "ENT-01", "posting_date": pd.Timestamp("2025-10-15").date(),
         "amount": 500.00, "primary_debit_account": "6400", "primary_credit_account": "1000"},
    ])
    flags = r09_reversal.evaluate(je_headers, {"config": base_config})
    flagged_ids = {f["je_id"] for f in flags}
    assert flagged_ids == {"JE-ORIG", "JE-REV"}
