"""Robustness of the input layer against the shapes real ERP exports take:
text amounts, non-ISO dates, float account numbers, messy headers, and
inconsistent engagement settings. Every refusal must name where and why."""
import datetime as dt
import os
import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir

import openpyxl
import pytest
import yaml

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.engagement_settings import SettingsWorkbookError
from audit_suite.audit_prep.io_utils import InputDataError, _to_date, _to_float, _to_id

DATA = input_dir("audit_prep")
SAMPLE_YAML = Path(__file__).parent / "fixtures" / "engagement_config.yaml"   # same values as the sample's Engagement_Settings.xlsx
TB_SHEET = "A1_Trial_Balance"
GL_SHEET = "A2_GL_Detail"


@pytest.mark.parametrize("raw, expected", [
    (1234.5, 1234.5),
    ("1,234.50", 1234.5),
    ("£1,234.50", 1234.5),
    (" -£1,234 ", -1234.0),
    ("(1,234.50)", -1234.5),
    ("1234.50-", -1234.5),
    ("", 0.0),
    (None, 0.0),
])
def test_to_float_accepts_common_export_formats(raw, expected):
    assert _to_float(raw) == expected


@pytest.mark.parametrize("raw", ["abc", "12..3", "nan", "inf", True])
def test_to_float_refuses_non_numbers(raw):
    with pytest.raises(ValueError):
        _to_float(raw)


@pytest.mark.parametrize("raw, expected", [
    ("2025-12-31", dt.date(2025, 12, 31)),
    ("2025-12-31T14:05:00", dt.date(2025, 12, 31)),
    (dt.datetime(2025, 12, 31, 9, 0), dt.date(2025, 12, 31)),
    (46022, dt.date(2025, 12, 31)),  # Excel serial
    ("31 Dec 2025", dt.date(2025, 12, 31)),
    ("31-Dec-2025", dt.date(2025, 12, 31)),
    ("December 31, 2025", dt.date(2025, 12, 31)),
])
def test_to_date_accepts_unambiguous_formats(raw, expected):
    assert _to_date(raw) == expected


@pytest.mark.parametrize("raw", ["03/04/2025", "03.04.2025", "not a date", -5])
def test_to_date_refuses_ambiguous_or_invalid(raw):
    with pytest.raises(ValueError):
        _to_date(raw)


def test_to_id_drops_spurious_float_suffix():
    assert _to_id(1000.0) == "1000"
    assert _to_id(" 1000 ") == "1000"
    assert _to_id("1000.5") == "1000.5"
    assert _to_id(None) == ""


def _copy_tb(tmp_path) -> Path:
    dst = tmp_path / "TB.xlsx"
    shutil.copy(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx", dst)
    return dst


def _column_index(ws, header: str) -> int:
    for cell in ws[1]:
        if cell.value == header:
            return cell.column
    raise AssertionError(f"{header} not in sheet")


def test_bad_amount_names_file_sheet_row_and_column(tmp_path):
    dst = _copy_tb(tmp_path)
    wb = openpyxl.load_workbook(dst)
    ws = wb[TB_SHEET]
    ws.cell(row=3, column=_column_index(ws, "ending_balance")).value = "n/a"
    wb.save(dst)
    with pytest.raises(InputDataError) as e:
        io_utils.load_trial_balance(dst)
    msg = str(e.value)
    assert "TB.xlsx" in msg and TB_SHEET in msg and "row 3" in msg
    assert "ending_balance" in msg and "'n/a'" in msg


def test_float_account_numbers_and_text_amounts_load_cleanly(tmp_path):
    dst = _copy_tb(tmp_path)
    wb = openpyxl.load_workbook(dst)
    ws = wb[TB_SHEET]
    acct_col = _column_index(ws, "account_number")
    bal_col = _column_index(ws, "ending_balance")
    original = io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")[0]
    ws.cell(row=2, column=acct_col).value = 1100.0  # numeric account code stored as a float
    ws.cell(row=2, column=bal_col).value = f"£{original.ending_balance:,.2f}"
    wb.save(dst)
    first = io_utils.load_trial_balance(dst)[0]
    assert first.account_number == "1100"
    assert first.ending_balance == pytest.approx(original.ending_balance)


def test_duplicate_headers_are_refused(tmp_path):
    dst = _copy_tb(tmp_path)
    wb = openpyxl.load_workbook(dst)
    ws = wb[TB_SHEET]
    ws.cell(row=1, column=ws.max_column + 1).value = "Ending Balance"
    wb.save(dst)
    with pytest.raises(InputDataError, match="duplicate column header"):
        io_utils.load_trial_balance(dst)


def test_empty_sheet_is_refused_with_a_reason(tmp_path):
    dst = tmp_path / "empty.xlsx"
    wb = openpyxl.Workbook()
    wb.active.title = TB_SHEET
    wb.save(dst)
    with pytest.raises(InputDataError, match="empty"):
        io_utils.load_trial_balance(dst)


def test_gl_debit_credit_variants_normalise_and_junk_is_refused(tmp_path):
    dst = _copy_tb(tmp_path)
    wb = openpyxl.load_workbook(dst)
    ws = wb[GL_SHEET]
    dc_col = _column_index(ws, "debit_credit")
    ws.cell(row=2, column=dc_col).value = "Debit"
    ws.cell(row=3, column=dc_col).value = " cr "
    wb.save(dst)
    entries = io_utils.load_gl_detail(dst)
    assert entries[0].debit_credit == "D" and entries[1].debit_credit == "C"

    ws.cell(row=4, column=dc_col).value = "X"
    wb.save(dst)
    with pytest.raises(InputDataError, match="row 4.*debit_credit"):
        io_utils.load_gl_detail(dst)


def test_loader_releases_the_file(tmp_path):
    """A leaked read-only handle locks the client's file on Windows/OneDrive."""
    dst = _copy_tb(tmp_path)
    io_utils.load_trial_balance(dst)
    io_utils.load_all_subledgers(shutil.copy(DATA / "A3_SubLedgers.xlsx", tmp_path / "A3.xlsx"))
    os.remove(dst)
    os.remove(tmp_path / "A3.xlsx")


def _write_config(tmp_path, **overrides) -> Path:
    raw = yaml.safe_load((SAMPLE_YAML).read_text(encoding="utf-8"))
    for dotted, value in overrides.items():
        node = raw
        *parents, leaf = dotted.split("__")
        for p in parents:
            node = node.setdefault(p, {})
        if value is None:
            node.pop(leaf, None)
        else:
            node[leaf] = value
    path = tmp_path / "engagement_config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_missing_required_setting_is_named(tmp_path):
    path = _write_config(tmp_path, functional_currency=None)
    with pytest.raises(SettingsWorkbookError, match="functional_currency"):
        io_utils.load_engagement_config(path)


def test_performance_materiality_above_overall_is_refused(tmp_path):
    path = _write_config(tmp_path, materiality__performance=200000)
    with pytest.raises(SettingsWorkbookError, match="performance materiality"):
        io_utils.load_engagement_config(path)


def test_period_end_before_start_is_refused(tmp_path):
    path = _write_config(tmp_path, fiscal_period_end="2024-12-31")
    with pytest.raises(SettingsWorkbookError, match="fiscal_period_end"):
        io_utils.load_engagement_config(path)


def test_non_numeric_setting_is_reported_not_crashed(tmp_path):
    path = _write_config(tmp_path, materiality__overall="lots")
    with pytest.raises(SettingsWorkbookError, match="invalid setting value"):
        io_utils.load_engagement_config(path)


def test_malformed_yaml_is_reported(tmp_path):
    path = tmp_path / "engagement_config.yaml"
    path.write_text("engagement_id: [unclosed\n", encoding="utf-8")
    with pytest.raises(SettingsWorkbookError, match="not valid YAML"):
        io_utils.load_engagement_config(path)
