"""--tie-out-overrides: the non-interactive, per-account way past a fail-closed
tie-out break. Each approval names the account, the exact difference the reviewer
accepted, a reason and an authoriser -- and stops applying if the number changes."""
import openpyxl
import yaml

from audit_suite.audit_prep.pipeline import main
from audit_suite.core.paths import input_dir

DATA = input_dir("audit_prep")   # G710 is planted to fail by 4,231.18


def _manifest_status(path):
    rows = list(openpyxl.load_workbook(path)["00_Run_Manifest"].iter_rows(values_only=True))
    start = next(i for i, r in enumerate(rows) if r[0] == "Module status")
    return {r[0]: r[1] for r in rows[start + 1:] if r[0]}


def _overrides(tmp_path, **entry):
    base = {"account_number": "G710", "accepted_difference": 4231.18,
            "reason": "FX revaluation timing; cleared 3 Jan (WP C4)", "authorized_by": "A. Manager",
            "authorized_on": "2026-11-04"}
    base.update(entry)
    p = tmp_path / "tie_out_overrides.yaml"
    p.write_text(yaml.safe_dump({"overrides": [{k: v for k, v in base.items() if v is not None}]}), encoding="utf-8")
    return p


def _run(tmp_path, overrides):
    out = tmp_path / "binder.xlsx"
    rc = main(["--data-dir", str(DATA), "--out", str(out), "--skip-findings-report", "--tie-out-overrides", str(overrides)])
    return rc, out


def test_matching_override_lifts_the_halt_and_is_recorded(tmp_path):
    rc, out = _run(tmp_path, _overrides(tmp_path))
    assert rc == 0
    status = _manifest_status(out)["Module1_Intake"]
    assert "explicitly overridden" in status and "G710" in status and "A. Manager" in status


def test_stale_override_does_not_apply(tmp_path, capsys):
    rc, _ = _run(tmp_path, _overrides(tmp_path, accepted_difference=4000.00))
    assert rc == 1
    assert "data changed" in capsys.readouterr().err


def test_override_without_reason_is_rejected(tmp_path, capsys):
    rc, _ = _run(tmp_path, _overrides(tmp_path, reason=None))
    assert rc == 1
    assert "reason" in capsys.readouterr().err


def test_override_for_an_account_that_ties_is_rejected(tmp_path, capsys):
    rc, _ = _run(tmp_path, _overrides(tmp_path, account_number="A100"))
    assert rc == 1
    assert "not currently failing" in capsys.readouterr().err
