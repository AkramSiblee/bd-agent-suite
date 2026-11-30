import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir
import openpyxl
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.pipeline import run_pipeline
from audit_suite.audit_prep.intake import TieOutError, TieOutOverride
from audit_suite.audit_prep.input_resolution import MissingInputError
from audit_suite.audit_prep.io_utils import SchemaMismatchError
from audit_suite.audit_prep.pbc_tracker import PBCItem

DATA = input_dir("audit_prep")


def test_pipeline_halts_by_default_on_tie_out_failure(tmp_path):
    out = tmp_path / "binder.xlsx"
    with pytest.raises(TieOutError):
        run_pipeline(DATA, out, fail_closed=True)
    # a manifest-only binder should still exist, documenting the halt
    assert out.exists()
    wb = openpyxl.load_workbook(out)
    assert "00_Run_Manifest_HALTED" in wb.sheetnames


def test_pipeline_completes_with_override(tmp_path):
    out = tmp_path / "binder.xlsx"
    result = run_pipeline(DATA, out, fail_closed=False)
    assert result == out
    assert out.exists()


def test_binder_contains_all_expected_tabs(tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False)
    wb = openpyxl.load_workbook(out)
    expected = {"00_Run_Manifest", "01_PBC_Tracker", "Reconciliations", "JE_Testing_Exceptions",
                "Sample_Selections", "Confirmation_Exceptions", "SoD_Conflicts", "Variance_Narratives"}
    assert expected.issubset(set(wb.sheetnames))
    for letter in "ABCDEFGHIJKLMNOP":
        assert f"{letter}_LeadSchedule" in wb.sheetnames


def test_binder_je_exceptions_tab_has_expected_row_count(tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False)
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["JE_Testing_Exceptions"]
    assert ws.max_row - 1 == 45  # matches Module 5's own test-suite expectation


def test_manifest_records_the_tie_out_break(tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False)
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["00_Run_Manifest"]
    all_text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "G710" in all_text


def test_pipeline_is_reproducible(tmp_path):
    """Same inputs, same config -> same JE-testing and sampling results
    (the reperformance property the skill-and-workflow spec requires)."""
    out1 = tmp_path / "binder1.xlsx"
    out2 = tmp_path / "binder2.xlsx"
    run_pipeline(DATA, out1, fail_closed=False)
    run_pipeline(DATA, out2, fail_closed=False)
    wb1 = openpyxl.load_workbook(out1, data_only=True)
    wb2 = openpyxl.load_workbook(out2, data_only=True)
    rows1 = list(wb1["Sample_Selections"].iter_rows(values_only=True))
    rows2 = list(wb2["Sample_Selections"].iter_rows(values_only=True))
    assert rows1 == rows2


def test_pipeline_auto_writes_findings_report_after_assembly(tmp_path):
    pytest.importorskip("docx")
    pytest.importorskip("reportlab")
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False)
    assert (tmp_path / "findings_summary.docx").exists()
    assert (tmp_path / "findings_summary.pdf").exists()


def test_pipeline_skip_findings_report_flag_suppresses_it(tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False, skip_findings_report=True)
    assert not (tmp_path / "findings_summary.docx").exists()
    assert not (tmp_path / "findings_summary.pdf").exists()


def _renamed_engagement_copy(tmp_path):
    """A copy of the sample engagement with the TB/GL workbook renamed and
    its account_number column renamed, plus matching input_files/
    column_mapping config overrides -- proves flexible inputs work via
    config alone, no code changes."""
    engagement_dir = tmp_path / "engagement"
    shutil.copytree(DATA, engagement_dir)
    (engagement_dir / "A1_A2_TrialBalance_and_GLDetail.xlsx").rename(engagement_dir / "TB_GL_Export.xlsx")
    wb = openpyxl.load_workbook(engagement_dir / "TB_GL_Export.xlsx")
    ws = wb["A1_Trial_Balance"]
    for cell in ws[1]:
        if cell.value == "account_number":
            cell.value = "Acct No"
    wb.save(engagement_dir / "TB_GL_Export.xlsx")
    return engagement_dir


def test_config_driven_renamed_inputs_run_successfully(tmp_path):
    engagement_dir = _renamed_engagement_copy(tmp_path)
    config = io_utils.load_engagement_config(engagement_dir)
    config.input_files["trial_balance_and_gl_workbook"] = "TB_GL_Export.xlsx"
    config.column_mapping["trial_balance"] = {"account_number": "Acct No"}

    out = tmp_path / "binder.xlsx"
    result = run_pipeline(engagement_dir, out, fail_closed=False, config_override=config)
    assert result == out
    wb = openpyxl.load_workbook(out)
    assert "00_Run_Manifest" in wb.sheetnames


def test_missing_input_without_config_override_raises_friendly_error(tmp_path):
    engagement_dir = _renamed_engagement_copy(tmp_path)
    out = tmp_path / "binder.xlsx"
    # no config_override supplied -- the pipeline still looks for the
    # original hardcoded filename, which no longer exists
    with pytest.raises(MissingInputError):
        run_pipeline(engagement_dir, out, fail_closed=False)


def test_tie_out_overrides_proceed_under_fail_closed(tmp_path):
    out = tmp_path / "binder.xlsx"
    override = TieOutOverride(account_number="G710", difference=4231.18,
                               reason="client confirmed timing difference",
                               authorized_by="Jane Auditor", timestamp="2026-01-01T00:00:00+00:00")
    result = run_pipeline(DATA, out, fail_closed=True, tie_out_overrides=[override])
    assert result == out
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["00_Run_Manifest"]
    all_text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "G710" in all_text
    assert "client confirmed timing difference" in all_text
    assert "Jane Auditor" in all_text


def test_tie_out_overrides_for_wrong_account_still_halts(tmp_path):
    out = tmp_path / "binder.xlsx"
    override = TieOutOverride(account_number="A999", difference=1.0, reason="wrong account",
                               authorized_by="Jane Auditor", timestamp="2026-01-01T00:00:00+00:00")
    with pytest.raises(TieOutError) as exc_info:
        run_pipeline(DATA, out, fail_closed=True, tie_out_overrides=[override])
    assert "G710" in str(exc_info.value)


def test_determinism_notice_is_fully_deterministic_by_default(tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False)
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["00_Run_Manifest"]
    all_text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "Fully deterministic default path" in all_text


def test_determinism_notice_flags_non_default_pbc_parser(tmp_path):
    class DummyParser:
        def parse(self, raw_text: str) -> list[PBCItem]:
            return []

    out = tmp_path / "binder.xlsx"
    run_pipeline(DATA, out, fail_closed=False, pbc_parser=DummyParser())
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["00_Run_Manifest"]
    all_text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "NON-DETERMINISTIC RUN" in all_text
    assert "PBC parser" in all_text
