"""A5 prior-year workpapers, A6 confirmations and A7 access log are optional:
a first-year audit has no prior-year file, confirmations are often still
outstanding at prep time, and small clients may have no access log. The run
must continue without them -- but every skipped step must say NOT PERFORMED
and why, so an empty tab is never read as a clean result."""
import shutil
from pathlib import Path

from audit_suite.core.paths import input_dir

import openpyxl
import pytest

from audit_suite.audit_prep.pipeline import main

DATA = input_dir("audit_prep")
OPTIONAL_FILES = ("A5_PriorYear_Workpapers.xlsx", "A6_Bank_AR_AP_Confirmations.xlsx",
                  "A7_Access_Activity_Log.xlsx")


def _engagement_without(tmp_path, *filenames):
    engagement_dir = tmp_path / "engagement"
    shutil.copytree(DATA, engagement_dir)
    for name in filenames:
        (engagement_dir / name).unlink()
    return engagement_dir


def _manifest_status(wb) -> dict:
    ws = wb["00_Run_Manifest"]
    rows = list(ws.iter_rows(values_only=True))
    start = next(i for i, r in enumerate(rows) if r[0] == "Module status")
    status = {}
    for r in rows[start + 1:]:
        if not r[0]:
            break
        status[r[0]] = r[1]
    return status


def test_run_completes_without_optional_inputs_and_says_what_was_skipped(tmp_path):
    engagement_dir = _engagement_without(tmp_path, *OPTIONAL_FILES)
    out = tmp_path / "binder.xlsx"
    rc = main(["--data-dir", str(engagement_dir), "--out", str(out),
               "--continue-on-tie-out-failure", "--skip-findings-report"])
    assert rc == 0

    wb = openpyxl.load_workbook(out, data_only=True)
    status = _manifest_status(wb)
    assert status["Module7_Confirmations"].startswith("NOT PERFORMED")
    assert status["Module8_ControlEvidence"].startswith("NOT PERFORMED")
    assert "Rule2-OutsideNormalRole" in status["Module5_JETesting"]
    assert "NOT PERFORMED" in status["Module5_JETesting"]
    assert "no prior-year workpapers (A5)" in status["Module9_VarianceNarrative"]

    # The skipped finding tabs carry the reason instead of looking clean.
    assert wb["SoD_Conflicts"]["A2"].value.startswith("NOT PERFORMED")
    assert wb["Confirmation_Exceptions"]["A2"].value.startswith("NOT PERFORMED")


def test_missing_access_log_skips_role_rules_instead_of_flagging_everyone(tmp_path):
    engagement_dir = _engagement_without(tmp_path, "A7_Access_Activity_Log.xlsx")
    out = tmp_path / "binder.xlsx"
    assert main(["--data-dir", str(engagement_dir), "--out", str(out),
                 "--continue-on-tie-out-failure", "--skip-findings-report"]) == 0

    ws = openpyxl.load_workbook(out, data_only=True)["JE_Testing_Exceptions"]
    headers = [c.value for c in ws[1]]
    rules_col = headers.index("rules_triggered")
    triggered = [r[rules_col] for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]
    assert triggered  # the other rules still ran
    assert not any("Rule1-" in t or "Rule2-" in t for t in triggered)


def test_findings_report_shows_not_performed_rather_than_no_items(tmp_path):
    docx = pytest.importorskip("docx")
    engagement_dir = _engagement_without(tmp_path, "A7_Access_Activity_Log.xlsx")
    out = tmp_path / "binder.xlsx"
    assert main(["--data-dir", str(engagement_dir), "--out", str(out),
                 "--continue-on-tie-out-failure"]) == 0

    doc = docx.Document(tmp_path / "findings_summary.docx")
    paragraphs = [p.text for p in doc.paragraphs]
    sod_idx = paragraphs.index("SoD Conflicts")
    assert paragraphs[sod_idx + 1].startswith("NOT PERFORMED")
