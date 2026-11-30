"""Tests for main()'s --interactive wizard and CLI flag wiring. All prompts
are driven by monkeypatching pipeline._prompt -- the sole input() seam --
never real stdin, and always against a scratch copy of the sample
engagement, never the shared fixture directory."""
import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir

import openpyxl
import pytest

import audit_suite.audit_prep.pipeline as pipeline_mod
from audit_suite.audit_prep.pipeline import main

DATA = input_dir("audit_prep")


def _scratch_engagement(tmp_path):
    engagement_dir = tmp_path / "engagement"
    shutil.copytree(DATA, engagement_dir)
    return engagement_dir


def _scripted_prompt(answers):
    it = iter(answers)

    def _prompt(msg):
        return next(it)

    return _prompt


def test_interactive_missing_file_prompts_and_resolves(tmp_path, monkeypatch):
    engagement_dir = _scratch_engagement(tmp_path)
    (engagement_dir / "A1_A2_TrialBalance_and_GLDetail.xlsx").rename(
        engagement_dir / "Client_TrialBalance_and_GLDetail_Export.xlsx")

    # resolve_input_path's glob for the TB workbook (*TrialBalance*GLDetail*.xlsx)
    # matches the renamed file unambiguously, so no prompt is even needed for
    # the file itself -- this proves discovery works silently when unambiguous.
    out = tmp_path / "binder.xlsx"
    monkeypatch.setattr(pipeline_mod, "_prompt", _scripted_prompt(["h"]))  # halt on the G710 tie-out prompt
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out), "--interactive"])
    assert rc == 1  # halted because the tie-out prompt chose to halt
    assert out.exists()


def test_interactive_tie_out_override_flows_through(tmp_path, monkeypatch):
    engagement_dir = _scratch_engagement(tmp_path)
    out = tmp_path / "binder.xlsx"
    answers = ["o", "client confirmed timing difference", "Jane Auditor"]
    monkeypatch.setattr(pipeline_mod, "_prompt", _scripted_prompt(answers))
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out), "--interactive"])
    assert rc == 0
    wb = openpyxl.load_workbook(out, data_only=True)
    ws = wb["00_Run_Manifest"]
    all_text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "G710" in all_text
    assert "client confirmed timing difference" in all_text


def test_interactive_schema_mismatch_prompts_for_mapping_and_persists(tmp_path, monkeypatch):
    engagement_dir = _scratch_engagement(tmp_path)
    # the YAML settings format (the sample ships the Excel one)
    (engagement_dir / "Engagement_Settings.xlsx").unlink()
    shutil.copy(Path(__file__).parent / "fixtures" / "engagement_config.yaml", engagement_dir)
    tb_path = engagement_dir / "A1_A2_TrialBalance_and_GLDetail.xlsx"
    wb = openpyxl.load_workbook(tb_path)
    ws = wb["A1_Trial_Balance"]
    for cell in ws[1]:
        if cell.value == "account_number":
            cell.value = "Acct No"
    wb.save(tb_path)

    out = tmp_path / "binder.xlsx"
    answers = ["Acct No", "y", "h"]  # mapping, persist=yes, then halt on tie-out
    monkeypatch.setattr(pipeline_mod, "_prompt", _scripted_prompt(answers))
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out), "--interactive"])
    assert rc == 1

    import yaml
    persisted = yaml.safe_load((engagement_dir / "engagement_config.yaml").read_text())
    assert persisted["column_mapping"]["trial_balance"]["account_number"] == "Acct No"
    backups = list(engagement_dir.glob("engagement_config.yaml.bak-*"))
    assert len(backups) == 1


def test_non_interactive_missing_input_prints_friendly_error_not_traceback(tmp_path, capsys):
    engagement_dir = _scratch_engagement(tmp_path)
    (engagement_dir / "A1_A2_TrialBalance_and_GLDetail.xlsx").unlink()
    out = tmp_path / "binder.xlsx"
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out), "--continue-on-tie-out-failure"])
    assert rc == 1
    captured = capsys.readouterr()
    assert "INPUT ERROR" in captured.err


def test_pbc_parser_llm_flag_raises_clear_runtime_error_without_the_llm_extra(tmp_path, monkeypatch):
    """When the `openai` package isn't installed, --pbc-parser llm should
    raise a clear, actionable RuntimeError -- not an ImportError traceback."""
    monkeypatch.setattr("audit_suite.audit_prep.llm_adapters.openai", None)
    out = tmp_path / "binder.xlsx"
    with pytest.raises(RuntimeError, match="pip install"):
        main(["--data-dir", str(DATA), "--out", str(out),
              "--continue-on-tie-out-failure", "--pbc-parser", "llm"])


def test_confirmation_documents_without_dir_errors_at_arg_parse(tmp_path):
    out = tmp_path / "binder.xlsx"
    with pytest.raises(SystemExit):
        main(["--data-dir", str(DATA), "--out", str(out), "--confirmation-source", "documents"])
