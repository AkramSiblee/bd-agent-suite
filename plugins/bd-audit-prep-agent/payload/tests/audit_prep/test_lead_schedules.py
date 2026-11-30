from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.lead_schedules import build_lead_schedules

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def accounts():
    return io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


@pytest.fixture(scope="module")
def gl_entries():
    return io_utils.load_gl_detail(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


def test_all_17_index_letters_present_except_memo_only_q(accounts, gl_entries):
    schedules = build_lead_schedules(accounts, gl_entries)
    # Q is memo-only in this dataset -> excluded entirely (no real accounts)
    expected = set("ABCDEFGHIJKLMNOP")
    assert set(schedules.keys()) == expected


def test_schedule_ending_balances_tie_to_tb(accounts, gl_entries):
    schedules = build_lead_schedules(accounts, gl_entries)
    tb_by_index = {}
    for a in accounts:
        if a.account_type == "Memo":
            continue
        tb_by_index.setdefault(a.workpaper_index, 0.0)
        tb_by_index[a.workpaper_index] += a.ending_balance
    for idx, sched in schedules.items():
        assert abs(sched.ending_balance_total - round(tb_by_index[idx], 2)) < 0.01

def test_g710_line_flagged_fail(accounts, gl_entries):
    schedules = build_lead_schedules(accounts, gl_entries)
    g_lines = {l.account_number: l for l in schedules["G"].lines}
    assert g_lines["G710"].tie_out_status == "FAIL"
    # every other G-index account should pass
    for acct, line in g_lines.items():
        if acct != "G710":
            assert line.tie_out_status == "PASS"


def test_beginning_plus_activity_equals_ending(accounts, gl_entries):
    schedules = build_lead_schedules(accounts, gl_entries)
    for sched in schedules.values():
        for line in sched.lines:
            assert abs((line.beginning_balance + line.period_activity) - line.ending_balance) < 0.01


def test_revenue_accounts_have_zero_beginning_balance(accounts, gl_entries):
    schedules = build_lead_schedules(accounts, gl_entries)
    for line in schedules["K"].lines:
        assert line.beginning_balance == 0.0
