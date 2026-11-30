import pandas as pd

from audit_suite.je_testing.validation import check_balance, check_duplicate_lines


def test_check_balance_flags_imbalanced_entry():
    df = pd.DataFrame([
        {"je_id": "JE-1", "debit_amount": 100.00, "credit_amount": 0.0},
        {"je_id": "JE-1", "debit_amount": 0.0, "credit_amount": 90.00},   # imbalanced by 10
        {"je_id": "JE-2", "debit_amount": 50.00, "credit_amount": 0.0},
        {"je_id": "JE-2", "debit_amount": 0.0, "credit_amount": 50.00},   # balanced
    ])
    issues = check_balance(df)
    flagged_ids = {i.je_id for i in issues}
    assert flagged_ids == {"JE-1"}
    assert issues[0].error_code == "E002"


def test_check_duplicate_lines_detects_collision():
    df = pd.DataFrame([
        {"je_id": "JE-100", "line_id": 1},
        {"je_id": "JE-100", "line_id": 2},
        {"je_id": "JE-100", "line_id": 1},   # duplicate (je_id, line_id)
        {"je_id": "JE-200", "line_id": 1},
    ])
    issues = check_duplicate_lines(df)
    assert len(issues) == 1
    assert issues[0].je_id == "JE-100"
    assert issues[0].error_code == "E003"
