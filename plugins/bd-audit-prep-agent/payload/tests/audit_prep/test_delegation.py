"""In the suite, confirmations and PBC tracking are performed by the dedicated
audit_suite.confirmations and audit_suite.pbc modules. The audit-prep pipeline
then skips its own Module 7 / Module 2, must not require their inputs, and must
say in the binder which module did the work -- an empty tab must never read as
'performed here, nothing found'."""
import shutil

import openpyxl
import pytest

from audit_suite.audit_prep.pipeline import DELEGABLE_MODULES, main, run_pipeline
from audit_suite.core.paths import input_dir

DATA = input_dir("audit_prep")


def _manifest_status(wb) -> dict:
    rows = list(wb["00_Run_Manifest"].iter_rows(values_only=True))
    start = next(i for i, r in enumerate(rows) if r[0] == "Module status")
    status = {}
    for r in rows[start + 1:]:
        if not r[0]:
            break
        status[r[0]] = r[1]
    return status


@pytest.fixture
def engagement_without_delegated_inputs(tmp_path):
    d = tmp_path / "engagement"
    shutil.copytree(DATA, d)
    (d / "A6_Bank_AR_AP_Confirmations.xlsx").unlink()
    (d / "PBC_Request_List.txt").unlink()
    return d


def test_delegated_steps_need_no_inputs_and_are_labelled(engagement_without_delegated_inputs, tmp_path):
    out = tmp_path / "binder.xlsx"
    run_pipeline(engagement_without_delegated_inputs, out, fail_closed=False,
                 skip_findings_report=True, delegated_modules={"confirmations", "pbc"})
    wb = openpyxl.load_workbook(out)
    status = _manifest_status(wb)
    assert status["Module7_Confirmations"] == DELEGABLE_MODULES["confirmations"]
    assert status["Module2_PBCTracker"] == DELEGABLE_MODULES["pbc"]
    assert wb["Confirmation_Exceptions"].cell(2, 1).value.startswith("DELEGATED")
    assert wb["01_PBC_Tracker"].cell(2, 1).value.startswith("DELEGATED")
    # the rest of the pipeline still ran
    assert status["Module5_JETesting"].startswith("OK")


def test_without_delegation_missing_pbc_list_still_fails(engagement_without_delegated_inputs, tmp_path):
    from audit_suite.audit_prep.input_resolution import MissingInputError
    with pytest.raises(MissingInputError):
        run_pipeline(engagement_without_delegated_inputs, tmp_path / "b.xlsx", fail_closed=False,
                     skip_findings_report=True)


def test_unknown_delegation_is_refused(tmp_path):
    with pytest.raises(ValueError, match="Cannot delegate"):
        run_pipeline(DATA, tmp_path / "b.xlsx", fail_closed=False, skip_findings_report=True,
                     delegated_modules={"leases"})


def test_cli_delegate_flag(engagement_without_delegated_inputs, tmp_path):
    out = tmp_path / "binder.xlsx"
    rc = main(["--data-dir", str(engagement_without_delegated_inputs), "--out", str(out),
               "--continue-on-tie-out-failure", "--skip-findings-report", "--delegate", "confirmations,pbc"])
    assert rc == 0
    status = _manifest_status(openpyxl.load_workbook(out))
    assert status["Module2_PBCTracker"].startswith("DELEGATED")


def test_cli_rejects_unknown_delegate(tmp_path):
    with pytest.raises(SystemExit):
        main(["--data-dir", str(DATA), "--out", str(tmp_path / "b.xlsx"), "--delegate", "sampling"])
