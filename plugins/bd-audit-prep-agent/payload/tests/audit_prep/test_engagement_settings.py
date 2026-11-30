"""Tests for the Engagement_Settings.xlsx alternative to engagement_config.yaml.
The core guarantee: a workbook converted from the sample YAML loads to an
identical EngagementConfig, so the pipeline can't behave differently
depending on which format a user chose."""
import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir

import openpyxl
import pytest
import yaml

import audit_suite.audit_prep.pipeline as pipeline_mod
from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.engagement_settings import (
    SETTINGS_FILENAME, SETTINGS_SHEET, SettingsWorkbookError, read_settings_workbook, write_settings_workbook,
)
from audit_suite.audit_prep.pipeline import main

DATA = input_dir("audit_prep")
SAMPLE_YAML = Path(__file__).parent / "fixtures" / "engagement_config.yaml"   # same values as the sample's Engagement_Settings.xlsx


def _sample_raw():
    return yaml.safe_load((SAMPLE_YAML).read_text(encoding="utf-8"))


def _xlsx_engagement(tmp_path):
    """Scratch copy of the sample engagement, whose settings are an Engagement_Settings.xlsx
    rebuilt from the YAML fixture (so the two formats are compared on identical values)."""
    engagement_dir = tmp_path / "engagement"
    shutil.copytree(DATA, engagement_dir)
    write_settings_workbook(_sample_raw(), engagement_dir / SETTINGS_FILENAME)
    return engagement_dir


def _set_value(path, label, value):
    wb = openpyxl.load_workbook(path)
    ws = wb[SETTINGS_SHEET]
    for row in ws.iter_rows(min_row=2):
        if row[1].value == label:
            row[2].value = value
    wb.save(path)


def test_workbook_converted_from_yaml_loads_identical_config(tmp_path):
    engagement_dir = _xlsx_engagement(tmp_path)
    from_yaml = io_utils.load_engagement_config(SAMPLE_YAML)
    from_xlsx = io_utils.load_engagement_config(engagement_dir)
    assert from_xlsx == from_yaml


def test_blank_template_names_every_missing_required_setting(tmp_path):
    path = write_settings_workbook(None, tmp_path / SETTINGS_FILENAME)
    with pytest.raises(SettingsWorkbookError) as e:
        read_settings_workbook(path)
    msg = str(e.value)
    for label in ("Client name", "Financial year end", "Overall materiality", "Accounting framework"):
        assert f"'{label}'" in msg
    assert "Confidence level" not in msg  # optional, pre-filled with its default


def test_unreadable_value_is_reported_in_plain_language(tmp_path):
    engagement_dir = _xlsx_engagement(tmp_path)
    _set_value(engagement_dir / SETTINGS_FILENAME, "Overall materiality", "about 145k")
    with pytest.raises(SettingsWorkbookError, match="'Overall materiality'.*not a number"):
        io_utils.load_engagement_config(engagement_dir)


def test_percent_typed_as_text_is_understood(tmp_path):
    engagement_dir = _xlsx_engagement(tmp_path)
    _set_value(engagement_dir / SETTINGS_FILENAME, "Confidence level", "90%")
    _set_value(engagement_dir / SETTINGS_FILENAME, "Overall materiality", "150,000")
    config = io_utils.load_engagement_config(engagement_dir)
    assert config.confidence_level == pytest.approx(0.90)
    assert config.overall_materiality == 150000.0


def test_both_settings_files_present_is_refused(tmp_path):
    engagement_dir = _xlsx_engagement(tmp_path)
    shutil.copy(SAMPLE_YAML, engagement_dir / "engagement_config.yaml")
    with pytest.raises(SettingsWorkbookError, match="both"):
        io_utils.load_engagement_config(engagement_dir)


def test_pipeline_runs_from_workbook_and_missing_settings_is_friendly(tmp_path, capsys):
    engagement_dir = _xlsx_engagement(tmp_path)
    out = tmp_path / "binder.xlsx"
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out),
               "--continue-on-tie-out-failure", "--skip-findings-report"])
    assert rc == 0 and out.exists()

    (engagement_dir / SETTINGS_FILENAME).unlink()
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out), "--skip-findings-report"])
    assert rc == 1
    assert "No engagement settings found" in capsys.readouterr().err


def test_interactive_mapping_persists_into_workbook(tmp_path, monkeypatch):
    engagement_dir = _xlsx_engagement(tmp_path)
    tb_path = engagement_dir / "A1_A2_TrialBalance_and_GLDetail.xlsx"
    wb = openpyxl.load_workbook(tb_path)
    for cell in wb["A1_Trial_Balance"][1]:
        if cell.value == "account_number":
            cell.value = "Acct No"
    wb.save(tb_path)

    answers = iter(["Acct No", "y", "h"])  # mapping, persist=yes, then halt on tie-out
    monkeypatch.setattr(pipeline_mod, "_prompt", lambda msg: next(answers))
    rc = main(["--data-dir", str(engagement_dir), "--out", str(tmp_path / "binder.xlsx"),
               "--interactive", "--skip-findings-report"])
    assert rc == 1

    raw = read_settings_workbook(engagement_dir / SETTINGS_FILENAME)
    assert raw["column_mapping"]["trial_balance"]["account_number"] == "Acct No"
    assert raw["materiality"]["overall"] == 145000  # the rest of the settings survived the rewrite
    assert len(list(engagement_dir.glob(f"{SETTINGS_FILENAME}.bak-*"))) == 1
    assert not (engagement_dir / "engagement_config.yaml").exists()
