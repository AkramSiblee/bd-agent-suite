from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.control_evidence import run_control_evidence, detect_static_conflicts, detect_demonstrated_conflicts

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def access_log():
    return io_utils.load_access_log(DATA / "A7_Access_Activity_Log.xlsx")


def test_sod01_vendor_edit_plus_invoice_approval_found(access_log):
    conflicts = run_control_evidence(access_log)
    r_patel = [c for c in conflicts if c.user_id == "U04"]
    assert any("Vendor-master edit" in c.conflict_type or "VENDOR_EDIT" in c.conflict_type for c in r_patel)


def test_sod02_je_payment_bankrec_concentration_found(access_log):
    conflicts = run_control_evidence(access_log)
    s_okafor = [c for c in conflicts if c.user_id == "U02"]
    assert len(s_okafor) >= 3  # at least the three pairwise static conflicts
    conflict_texts = " ".join(c.conflict_type for c in s_okafor)
    assert "payment release" in conflict_texts.lower()
    assert "bank reconciliation" in conflict_texts.lower()


def test_sod03_self_approval_found_and_references_correct_je(access_log):
    conflicts = run_control_evidence(access_log)
    d_osei = [c for c in conflicts if c.user_id == "U06"
              and c.detection_layer == "Demonstrated"
              and "self-approval" in c.conflict_type.lower()]
    assert len(d_osei) == 1
    assert "JE-2025-0812" in d_osei[0].evidence


def test_clean_users_have_no_conflicts(access_log):
    """Users with a single, non-overlapping duty should not be flagged."""
    conflicts = run_control_evidence(access_log)
    flagged_users = {c.user_id for c in conflicts}
    # AR clerk (cash application only) and Payroll admin should be clean
    assert "U07" not in flagged_users
    assert "U08" not in flagged_users


def test_static_and_demonstrated_layers_both_populate(access_log):
    static = detect_static_conflicts(access_log)
    demonstrated = detect_demonstrated_conflicts(access_log)
    assert len(static) > 0
    assert len(demonstrated) > 0


def test_dedupe_removes_exact_duplicates(access_log):
    conflicts = run_control_evidence(access_log)
    keys = [(c.user_id, c.conflict_type, c.detection_layer) for c in conflicts]
    assert len(keys) == len(set(keys))
