from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.intake import run_tie_out_check, run_intake, TieOutError, TieOutOverride

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def accounts():
    return io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


@pytest.fixture(scope="module")
def gl_entries():
    return io_utils.load_gl_detail(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


def test_all_accounts_produce_a_result(accounts, gl_entries):
    results = run_tie_out_check(accounts, gl_entries)
    real_accounts = [a for a in accounts if a.account_type != "Memo"]
    assert len(results) == len(real_accounts)


def test_exactly_one_account_fails_to_tie(accounts, gl_entries):
    """The sample package plants exactly one deliberate break: G710."""
    results = run_tie_out_check(accounts, gl_entries)
    failed = [r for r in results if r.status == "FAIL"]
    assert len(failed) == 1
    assert failed[0].account_number == "G710"
    assert abs(failed[0].difference - 4231.18) < 0.01


def test_all_other_accounts_tie_exactly(accounts, gl_entries):
    results = run_tie_out_check(accounts, gl_entries)
    for r in results:
        if r.account_number == "G710":
            continue
        assert r.status == "PASS", f"{r.account_number} unexpectedly failed to tie: {r.difference}"


def test_fail_closed_raises_on_break(accounts, gl_entries):
    with pytest.raises(TieOutError):
        run_intake(accounts, gl_entries, fail_closed=True)


def test_fail_open_returns_failures_without_raising(accounts, gl_entries):
    result = run_intake(accounts, gl_entries, fail_closed=False)
    assert not result.all_tied
    assert len(result.failed_accounts) == 1
    assert result.failed_accounts[0].account_number == "G710"


def test_memo_accounts_excluded(accounts, gl_entries):
    results = run_tie_out_check(accounts, gl_entries)
    account_numbers = {r.account_number for r in results}
    assert "Q1700" not in account_numbers
    assert "Q1710" not in account_numbers


def _override(account_number="G710", reason="client confirmed timing difference"):
    return TieOutOverride(account_number=account_number, difference=4231.18, reason=reason,
                           authorized_by="Jane Auditor", timestamp="2026-01-01T00:00:00+00:00")


def test_override_covering_the_only_failure_proceeds_without_raising(accounts, gl_entries):
    result = run_intake(accounts, gl_entries, fail_closed=True, overrides=[_override()])
    assert result.all_tied  # failed_accounts is empty once the one failure is covered
    assert len(result.overridden_accounts) == 1
    assert result.overridden_accounts[0].account_number == "G710"


def test_override_does_not_rewrite_the_underlying_finding(accounts, gl_entries):
    """The account still shows FAIL in tie_out_results -- only the pipeline's
    willingness to proceed changes, never the arithmetic finding itself."""
    result = run_intake(accounts, gl_entries, fail_closed=True, overrides=[_override()])
    g710 = next(r for r in result.tie_out_results if r.account_number == "G710")
    assert g710.status == "FAIL"


def test_override_for_a_different_account_still_raises_naming_g710(accounts, gl_entries):
    with pytest.raises(TieOutError) as exc_info:
        run_intake(accounts, gl_entries, fail_closed=True, overrides=[_override(account_number="A999")])
    assert "G710" in str(exc_info.value)
    assert exc_info.value.failed_accounts[0].account_number == "G710"


def test_tie_out_error_carries_structured_failed_accounts(accounts, gl_entries):
    with pytest.raises(TieOutError) as exc_info:
        run_intake(accounts, gl_entries, fail_closed=True)
    assert len(exc_info.value.failed_accounts) == 1
    assert exc_info.value.failed_accounts[0].account_number == "G710"
