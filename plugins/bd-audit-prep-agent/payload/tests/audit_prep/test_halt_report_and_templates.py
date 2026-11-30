"""2026-11-05: the Word report written when the binder halts, the blank A1-A7 templates, and the planted-scenario
score (all 28 found without any answer label in the inputs)."""
import subprocess
import sys

import docx
import openpyxl

from audit_suite.audit_prep.build_input_templates import build_all
from audit_suite.audit_prep.halt_report import REPORT_NAME
from audit_suite.core.paths import REPO_ROOT

SAMPLE = REPO_ROOT / "sample_engagement" / "Input" / "08_Audit_Prep_Binder"


def _pipeline(out, *extra):
    return subprocess.run([sys.executable, "-m", "audit_suite.audit_prep.pipeline", "--data-dir", str(SAMPLE),
                           "--out", str(out / "Audit_Evidence_Binder.xlsx"), *extra],
                          capture_output=True, text=True, cwd=REPO_ROOT)


def test_halt_writes_a_word_report_naming_the_break(tmp_path):
    r = _pipeline(tmp_path)
    assert r.returncode != 0 and "HALTED" in r.stderr
    d = docx.Document(tmp_path / REPORT_NAME)
    text = "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for row in t.rows for c in row.cells])
    assert "G710" in text and "4,231.18" in text
    assert "Correct the data" in text and "authoris" in text and "Knowledge register reviewed" in text
    assert "misstatement" not in text.lower()


def test_all_planted_scenarios_found_without_answer_labels(tmp_path):
    sys.path.insert(0, str(REPO_ROOT / "tests" / "audit_prep"))
    from score_binder_answer_key import score
    assert _pipeline(tmp_path, "--continue-on-tie-out-failure").returncode == 0
    results = score(tmp_path / "Audit_Evidence_Binder.xlsx")
    missed = [name for name, ok, _ in results if not ok]
    assert not missed, missed


def test_blank_templates_have_headers_and_no_data(tmp_path):
    paths = build_all(tmp_path, SAMPLE)
    assert {p.name for p in paths} >= {"A1_A2_TrialBalance_and_GLDetail.xlsx", "A3_SubLedgers.xlsx",
                                        "A7_Access_Activity_Log.xlsx"}
    for p in paths:
        wb = openpyxl.load_workbook(p)
        assert wb.sheetnames[0] == "How_To_Use" and "Tie_Out_Check" not in wb.sheetnames
        for ws in wb.worksheets[1:]:
            assert ws[1][0].value and all(c.value is None for c in ws[2])
