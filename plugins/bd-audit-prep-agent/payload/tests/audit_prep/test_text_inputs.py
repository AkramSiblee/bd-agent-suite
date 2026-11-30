"""Every tabular input can be supplied as delimited text (.csv/.txt/.tsv, one
file per sheet, named after the sheet) instead of an Excel workbook. Text
exports are where silent misreads happen -- shifted columns, decimal commas,
wrong encodings -- so each of those is refused with a message naming the
file and row, never guessed."""
import codecs
import csv
import datetime as dt
import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir

import openpyxl
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.input_resolution import InputFileSetError, resolve_all_inputs
from audit_suite.audit_prep.io_utils import InputDataError, TextSheets, _to_float
from audit_suite.audit_prep.pipeline import _load_inputs, main, run_pipeline

DATA = input_dir("audit_prep")
WORKBOOKS = ("A1_A2_TrialBalance_and_GLDetail.xlsx", "A3_SubLedgers.xlsx",
             "A5_PriorYear_Workpapers.xlsx", "A6_Bank_AR_AP_Confirmations.xlsx",
             "A7_Access_Activity_Log.xlsx")


def _cell_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.date().isoformat() if v.time() == dt.time() else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, float):
        return repr(v)
    return str(v)


def _export_sheets_as_text(workbook: Path, out_dir: Path, ext=".csv", delimiter=","):
    """What a client's 'export each report to CSV' produces: one file per sheet."""
    wb = openpyxl.load_workbook(workbook, data_only=True, read_only=True)
    try:
        for ws in wb.worksheets:
            with open(out_dir / f"{ws.title}{ext}", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, delimiter=delimiter)
                for row in ws.iter_rows(values_only=True):
                    w.writerow([_cell_text(v) for v in row])
    finally:
        wb.close()


@pytest.fixture
def text_engagement(tmp_path):
    """The sample engagement with every workbook replaced by per-sheet CSVs."""
    d = tmp_path / "engagement"
    shutil.copytree(DATA, d)
    for name in WORKBOOKS:
        _export_sheets_as_text(d / name, d)
        (d / name).unlink()
    return d


def _write(path: Path, text: str, encoding="utf-8"):
    path.write_bytes(text.encode(encoding))
    return path


# --- whole-engagement equivalence ------------------------------------------
def test_text_engagement_loads_identically_to_the_excel_one(text_engagement):
    config = io_utils.load_engagement_config(DATA)
    from_excel = _load_inputs(DATA, config)
    from_text = _load_inputs(text_engagement, io_utils.load_engagement_config(text_engagement))
    assert from_text.accounts == from_excel.accounts
    assert from_text.gl_entries == from_excel.gl_entries
    assert from_text.subledgers == from_excel.subledgers
    assert from_text.subledger_gaps == from_excel.subledger_gaps
    assert from_text.prior_narratives == from_excel.prior_narratives
    assert from_text.confirmations == from_excel.confirmations
    assert from_text.access_log == from_excel.access_log


def test_text_engagement_produces_the_same_binder(text_engagement, tmp_path):
    out_xlsx, out_text = tmp_path / "x" / "binder.xlsx", tmp_path / "t" / "binder.xlsx"
    run_pipeline(DATA, out_xlsx, fail_closed=False, skip_findings_report=True)
    run_pipeline(text_engagement, out_text, fail_closed=False, skip_findings_report=True)
    wb_x = openpyxl.load_workbook(out_xlsx, data_only=True)
    wb_t = openpyxl.load_workbook(out_text, data_only=True)
    assert wb_x.sheetnames == wb_t.sheetnames
    for name in wb_x.sheetnames:
        if name == "00_Run_Manifest":  # run timestamp and input-file list legitimately differ
            continue
        assert (list(wb_x[name].iter_rows(values_only=True))
                == list(wb_t[name].iter_rows(values_only=True))), name


def test_text_inputs_are_hashed_in_the_run_manifest(text_engagement, tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(text_engagement, out, fail_closed=False, skip_findings_report=True)
    cells = {c for row in openpyxl.load_workbook(out)["00_Run_Manifest"].iter_rows(values_only=True)
             for c in row}
    assert "A2_GL_Detail.csv" in cells


def test_tab_and_pipe_delimited_txt_exports_are_read(tmp_path):
    for delimiter, folder in (("\t", "tab"), ("|", "pipe")):
        d = tmp_path / folder
        d.mkdir()
        _export_sheets_as_text(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx", d,
                               ext=".txt", delimiter=delimiter)
        source = TextSheets(d, {"A2_GL_Detail": d / "A2_GL_Detail.txt"})
        assert (io_utils.load_gl_detail(source, "A2_GL_Detail")
                == io_utils.load_gl_detail(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx"))


def test_utf16_unicode_text_export_is_read(tmp_path):
    """Excel's 'Unicode Text (*.txt)' is tab-delimited UTF-16 with a BOM."""
    p = _write(tmp_path / "AP.txt",
               "﻿item_id\tamount\tcounterparty\nINV1\t£1,234.50\tCafé Ltd\n", "utf-16-le")
    (item,) = io_utils.load_subledger(p, "AP")
    assert (item.amount, item.counterparty) == (1234.5, "Café Ltd")


def test_quoted_values_may_contain_the_separator(tmp_path):
    p = _write(tmp_path / "AP.csv",
               'item_id,amount,counterparty\nINV1,"1,234.50","Smith, Jones & Co"\n')
    (item,) = io_utils.load_subledger(p, "AP")
    assert (item.amount, item.counterparty) == (1234.5, "Smith, Jones & Co")


def test_blank_cells_behave_like_blank_excel_cells(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id,amount,counterparty\nINV1,,\n\nINV2,5,X\n")
    items = io_utils.load_subledger(p, "AP")
    assert [(i.item_id, i.amount, i.counterparty) for i in items] == [("INV1", 0.0, ""),
                                                                      ("INV2", 5.0, "X")]


def test_formatted_fixed_asset_amounts_are_read_as_numbers(tmp_path):
    """Module 4 sums cost and accumulated depreciation from these columns."""
    p = _write(tmp_path / "FA.csv", 'item_id,cost,accumulated_depreciation\n'
                                    'FA1,"£12,500.00","(2,500.00)"\n')
    (item,) = io_utils.load_subledger(p, "FixedAssets_Register")
    assert item.extra == {"cost": 12500.0, "accumulated_depreciation": -2500.0}


def test_bad_fixed_asset_amount_names_its_row(tmp_path):
    p = _write(tmp_path / "FA.csv", "item_id,cost\nFA1,100\nFA2,n/a\n")
    with pytest.raises(InputDataError) as e:
        io_utils.load_subledger(p, "FixedAssets_Register")
    assert e.value.row_number == 3 and "cost" in str(e.value)


def test_trailing_empty_separators_are_tolerated(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id,amount\nINV1,5,,\n")
    assert io_utils.load_subledger(p, "AP")[0].amount == 5.0


# --- refusals ----------------------------------------------------------------
def test_unquoted_separator_inside_a_value_is_refused_with_its_row(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id,counterparty,amount\nINV1,Acme,100\n"
                                    "INV2,Smith, Jones & Co,250\n")
    with pytest.raises(InputDataError) as e:
        io_utils.load_subledger(p, "AP")
    assert e.value.row_number == 3
    assert "unquoted comma" in str(e.value)


def test_non_utf8_file_is_refused_not_guessed(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id,amount,counterparty\nINV1,5,Café\n", "cp1252")
    with pytest.raises(InputDataError) as e:
        io_utils.load_subledger(p, "AP")
    assert "CSV UTF-8" in str(e.value)
    assert e.value.row_number == 2


def test_header_with_no_separator_is_refused(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id amount\nINV1 5\n")
    with pytest.raises(InputDataError, match="column separator"):
        io_utils.load_subledger(p, "AP")


def test_header_ambiguous_between_separators_is_refused(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id,amount;counterparty\n")
    with pytest.raises(InputDataError, match="comma and semicolon"):
        io_utils.load_subledger(p, "AP")


def test_empty_text_file_is_refused(tmp_path):
    p = _write(tmp_path / "AP.csv", "")
    with pytest.raises(InputDataError, match="empty"):
        io_utils.load_subledger(p, "AP")


# "12,34,567.00" used to be refused here. In the Bangladesh edition it is read as lakh grouping
# (1,234,567.00): it has no decimal-comma reading, so it cannot be misread 100-fold. See
# tests/core/test_bangladesh.py::test_amounts_in_taka_and_lakh_grouping_are_read.
@pytest.mark.parametrize("raw", ["1234,56", "1.234,56", "12,34,56", "1,23"])
def test_decimal_or_irregular_commas_in_amounts_are_refused(raw):
    """1234,56 read as 123456 would be a silent 100-fold misstatement."""
    with pytest.raises(ValueError, match="thousands separator"):
        _to_float(raw)


@pytest.mark.parametrize("raw, expected", [("1,234,567.89", 1234567.89), ("-£1,234", -1234.0),
                                           ("(12,000)", -12000.0), ("999", 999.0)])
def test_genuine_thousands_separators_still_read(raw, expected):
    assert _to_float(raw) == expected


def test_semicolon_file_with_decimal_comma_amounts_is_refused_with_its_row(tmp_path):
    p = _write(tmp_path / "AP.csv", "item_id;amount\nINV1;1234,56\n")
    with pytest.raises(InputDataError) as e:
        io_utils.load_subledger(p, "AP")
    assert e.value.row_number == 2


# --- resolution ----------------------------------------------------------------
def test_excel_and_text_versions_of_the_same_input_are_refused(text_engagement):
    shutil.copy(DATA / "A7_Access_Activity_Log.xlsx", text_engagement)
    config = io_utils.load_engagement_config(text_engagement)
    with pytest.raises(InputFileSetError, match="Keep only one format"):
        resolve_all_inputs(text_engagement, config)


def test_two_text_files_for_one_sheet_are_refused(text_engagement):
    shutil.copy(text_engagement / "A2_GL_Detail.csv", text_engagement / "A2_GL_Detail.txt")
    config = io_utils.load_engagement_config(text_engagement)
    with pytest.raises(InputFileSetError, match="A2_GL_Detail"):
        resolve_all_inputs(text_engagement, config)


def test_text_trial_balance_without_gl_detail_is_refused(text_engagement):
    (text_engagement / "A2_GL_Detail.csv").unlink()
    config = io_utils.load_engagement_config(text_engagement)
    with pytest.raises(InputFileSetError, match="A2_GL_Detail"):
        resolve_all_inputs(text_engagement, config)


def test_missing_text_subledger_is_a_logged_gap_not_a_failure(text_engagement):
    (text_engagement / "Payroll_SubLedger.csv").unlink()
    loaded = _load_inputs(text_engagement, io_utils.load_engagement_config(text_engagement))
    assert loaded.subledgers["Payroll"] == []
    assert any("Payroll_SubLedger.csv" in g for g in loaded.subledger_gaps)
    assert loaded.subledgers["AP"]


def test_sheet_setting_may_name_a_text_file_directly(text_engagement):
    (text_engagement / "A7_Access_Activity_Log.csv").rename(text_engagement / "client_access.txt")
    config = io_utils.load_engagement_config(text_engagement)
    config.input_files["access_log_sheet"] = "client_access.txt"
    assert _load_inputs(text_engagement, config).access_log


def test_pbc_request_list_may_be_a_word_document(text_engagement):
    from docx import Document
    txt = text_engagement / "PBC_Request_List.txt"
    doc = Document()
    for line in txt.read_text(encoding="utf-8").splitlines():
        doc.add_paragraph(line)
    doc.save(text_engagement / "PBC_Request_List.docx")
    txt.unlink()
    config = io_utils.load_engagement_config(text_engagement)
    loaded = _load_inputs(text_engagement, config).pbc_raw
    assert "Signed trial balance" in loaded and loaded.count("due 20") >= 5


def test_cli_reports_conflicting_inputs_as_an_input_error(text_engagement, tmp_path, capsys):
    shutil.copy(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx", text_engagement)
    rc = main(["--data-dir", str(text_engagement), "--out", str(tmp_path / "b.xlsx")])
    assert rc == 1
    assert "INPUT ERROR" in capsys.readouterr().err
