"""The JE screen on a Bangladesh audit-prep GL (sample_engagement_bd/): what the adapter and the rules must do with a
single-sided GL extract that has no posting times and no approver field.

- R04 tests the Friday-Saturday weekend and Bangladesh holidays on the posting DATE even without posting times
  (only the after-hours part is suppressed, E004); the four planted timing entries are flagged.
- Entries the engagement allow-lists (SYSTEM-BATCH depreciation) are left out, as in the binder's own JE tests.
- Single-sided entries are not "unusual account pairs" (R06), and an extract with no approver on any entry is a
  disclosed data gap, not a blank-approver finding on every entry (R07).
- The adapter reads ISO and dd/mm/yyyy dates and stops with a clear INPUT ERROR on a malformed GL."""
import datetime
import os
import shutil
import subprocess
import sys

import openpyxl
import pandas as pd
import pytest

from audit_suite.core.paths import BD_SAMPLE_HOME, REPO_ROOT
from audit_suite.je_testing.adapters import audit_prep_gl as adapter

B08 = BD_SAMPLE_HOME / "Input" / "08_Audit_Prep_Binder"
PLANTED_TIMING = {"2024-11-15": "Friday", "2024-12-16": "Victory Day", "2025-03-08": "Saturday",
                  "2025-03-26": "Independence Day"}


def _env():
    return {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
            "PYTHONIOENCODING": "utf-8"}


@pytest.fixture(scope="module")
def flagged(tmp_path_factory):
    home = tmp_path_factory.mktemp("bd_je") / "Bonolota_FY2025"
    env = _env()
    assert subprocess.run([sys.executable, "-m", "audit_suite.cli", "init", str(home), "--sample", "bd"],
                          capture_output=True, text=True, env=env).returncode == 0
    r = subprocess.run([sys.executable, "-m", "audit_suite.cli", "run", "--home", str(home), "--modules", "je_testing"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    wp = home / "Output" / "07_JE_Testing" / "flagged_jes_workpaper.xlsx"
    df = pd.read_excel(wp, sheet_name="Flagged_JEs")
    yield df
    shutil.rmtree(home, ignore_errors=True)


def _with(df, rule):
    return df[df["Rules_Triggered"].fillna("").str.contains(rule)]


def test_r04_flags_the_planted_weekend_and_holiday_entries_on_the_date(flagged):
    dates = {str(d)[:10] for d in _with(flagged, "R04")["Date"]}
    assert dates == set(PLANTED_TIMING), dates


def test_allow_listed_batch_postings_are_left_out(flagged):
    assert not (flagged["Preparer"].astype(str) == "SYSTEM-BATCH").any()


def test_single_sided_entries_are_not_unusual_pairs_and_no_blanket_approver_flags(flagged):
    assert _with(flagged, "R06").empty
    assert _with(flagged, "R07").empty
    assert len(flagged) < 0.3 * 359, f"{len(flagged)} of 359 screened entries flagged"


def test_dates_iso_and_day_first():
    got = adapter._parse_dates(pd.Series(["2024-07-01", "14/07/2024", "05/07/2024", datetime.datetime(2024, 7, 1)],
                                         dtype=object))
    assert [x.date().isoformat() for x in got] == ["2024-07-01", "2024-07-14", "2024-07-05", "2024-07-01"]


def test_generic_gl_source_by_a_person_is_manual():
    assert adapter._entry_type({"prepared_by": "U03", "source_module": "GL", "description": "Travel"}) == "manual"
    assert adapter._entry_type({"prepared_by": "U03", "source_module": "AR", "description": "Invoice"}) == "system"
    assert adapter._entry_type({"prepared_by": "SYSTEM-BATCH", "source_module": "GL", "description": "x"}) == "recurring"


def test_malformed_gl_stops_with_a_clear_input_error(tmp_path):
    home = tmp_path / "Bad_GL"
    env = _env()
    assert subprocess.run([sys.executable, "-m", "audit_suite.cli", "init", str(home), "--sample", "bd"],
                          capture_output=True, text=True, env=env).returncode == 0
    gl = home / "Input" / "08_Audit_Prep_Binder" / "A1_A2_TrialBalance_and_GLDetail.xlsx"
    wb = openpyxl.load_workbook(gl)
    ws = wb["A2_GL_Detail"]
    ws.delete_cols([c.value for c in ws[1]].index("debit_credit") + 1)
    wb.save(gl)
    r = subprocess.run([sys.executable, "-m", "audit_suite.cli", "run", "--home", str(home), "--modules", "je_testing"],
                       capture_output=True, text=True, env=env)
    line = next(ln for ln in r.stdout.splitlines() if ln.strip().startswith("je_testing"))
    assert "FAILED" in line, line
    logs = "".join(p.read_text(encoding="utf-8") for p in home.rglob("je_testing_*.log"))
    assert "INPUT ERROR" in logs and "debit_credit" in logs and "Traceback" not in logs
