from pathlib import Path

from audit_suite.core.paths import input_dir
import shutil

import openpyxl
import pytest
import yaml

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.io_utils import SchemaMismatchError

DATA = input_dir("audit_prep")
SAMPLE_YAML = Path(__file__).parent / "fixtures" / "engagement_config.yaml"   # same values as the sample's Engagement_Settings.xlsx


def test_default_config_produces_todays_exact_input_files():
    """Regression guard: an engagement_config.yaml with no input_files/
    column_mapping block gets exactly today's hardcoded filenames."""
    config = io_utils.load_engagement_config(SAMPLE_YAML)
    assert config.input_files["trial_balance_and_gl_workbook"] == "A1_A2_TrialBalance_and_GLDetail.xlsx"
    assert config.input_files["subledger_sheets"] == {
        "AP": "AP_SubLedger", "AR": "AR_SubLedger",
        "FixedAssets": "FixedAssets_Register", "Payroll": "Payroll_SubLedger",
    }
    assert config.column_mapping == {}
    assert config.confirmations_individually_significant_threshold == 60000.0


def test_input_files_override_is_merged_onto_defaults(tmp_path):
    shutil.copy(SAMPLE_YAML, tmp_path / "engagement_config.yaml")
    with open(tmp_path / "engagement_config.yaml", "a", encoding="utf-8") as f:
        yaml.safe_dump({"input_files": {"trial_balance_and_gl_workbook": "Renamed.xlsx"}}, f)
    config = io_utils.load_engagement_config(tmp_path / "engagement_config.yaml")
    assert config.input_files["trial_balance_and_gl_workbook"] == "Renamed.xlsx"
    # every other default filename is untouched by the partial override
    assert config.input_files["prior_year_workpapers_workbook"] == "A5_PriorYear_Workpapers.xlsx"


def test_column_mapping_lets_a_strict_loader_succeed_on_a_renamed_header(tmp_path):
    src = DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx"
    dst = tmp_path / "TB.xlsx"
    shutil.copy(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb["A1_Trial_Balance"]
    for cell in ws[1]:
        if cell.value == "account_number":
            cell.value = "Acct No"
    wb.save(dst)

    with pytest.raises(SchemaMismatchError):
        io_utils.load_trial_balance(dst)

    accounts = io_utils.load_trial_balance(dst, column_mapping={"account_number": "Acct No"})
    assert len(accounts) > 0
    assert all(a.account_number for a in accounts)


def test_schema_mismatch_error_lists_available_columns(tmp_path):
    src = DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx"
    dst = tmp_path / "TB.xlsx"
    shutil.copy(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb["A1_Trial_Balance"]
    for cell in ws[1]:
        if cell.value == "account_number":
            cell.value = "Acct No"
    wb.save(dst)

    with pytest.raises(SchemaMismatchError) as exc_info:
        io_utils.load_trial_balance(dst)
    assert exc_info.value.loader_name == "trial_balance"
    assert exc_info.value.expected_column == "account_number"
    assert "acct_no" in exc_info.value.available_columns


def test_load_all_subledgers_degrades_missing_sheet_instead_of_raising(tmp_path):
    src = DATA / "A3_SubLedgers.xlsx"
    dst = tmp_path / "A3_SubLedgers.xlsx"
    shutil.copy(src, dst)
    wb = openpyxl.load_workbook(dst)
    del wb["Payroll_SubLedger"]
    wb.save(dst)

    subledgers, gaps = io_utils.load_all_subledgers(dst)
    assert subledgers["Payroll"] == []
    assert subledgers["AP"]  # other sub-ledgers still load normally
    assert len(gaps) == 1
    assert "Payroll" in gaps[0]
