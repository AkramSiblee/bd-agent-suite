from pathlib import Path
import pytest

from audit_suite.audit_prep.input_resolution import resolve_input_path, MissingInputError


def test_exact_configured_name_resolves(tmp_path):
    (tmp_path / "TB.xlsx").touch()
    result = resolve_input_path(tmp_path, "TB.xlsx", ["*TB*.xlsx"], "Trial Balance")
    assert result == tmp_path / "TB.xlsx"


def test_falls_back_to_unique_glob_match(tmp_path):
    (tmp_path / "Client_TrialBalance_Export.xlsx").touch()
    result = resolve_input_path(tmp_path, "A1_A2_TrialBalance_and_GLDetail.xlsx",
                                 ["*TrialBalance*.xlsx"], "Trial Balance")
    assert result == tmp_path / "Client_TrialBalance_Export.xlsx"


def test_raises_missing_input_error_with_no_candidates(tmp_path):
    with pytest.raises(MissingInputError) as exc_info:
        resolve_input_path(tmp_path, "A1_A2_TrialBalance_and_GLDetail.xlsx",
                            ["*TrialBalance*.xlsx"], "Trial Balance")
    msg = str(exc_info.value)
    assert "Trial Balance" in msg
    assert "A1_A2_TrialBalance_and_GLDetail.xlsx" in msg
    assert exc_info.value.candidates == []


def test_raises_missing_input_error_with_ambiguous_candidates(tmp_path):
    (tmp_path / "TrialBalance_Q1.xlsx").touch()
    (tmp_path / "TrialBalance_Q2.xlsx").touch()
    with pytest.raises(MissingInputError) as exc_info:
        resolve_input_path(tmp_path, "A1_A2_TrialBalance_and_GLDetail.xlsx",
                            ["*TrialBalance*.xlsx"], "Trial Balance")
    assert len(exc_info.value.candidates) == 2


def test_optional_input_returns_none_when_genuinely_absent(tmp_path):
    result = resolve_input_path(tmp_path, "A3_SubLedgers.xlsx", ["*SubLedger*.xlsx"],
                                 "Sub-ledgers workbook", optional=True)
    assert result is None
