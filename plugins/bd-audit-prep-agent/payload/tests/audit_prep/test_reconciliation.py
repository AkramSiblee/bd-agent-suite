from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.reconciliation import run_reconciliation

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def accounts():
    return io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


@pytest.fixture(scope="module")
def subledgers():
    subledgers, _gaps = io_utils.load_all_subledgers(DATA / "A3_SubLedgers.xlsx")
    return subledgers


def test_ap_g710_shows_the_planted_break(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    g710 = next(r for r in results["AP"] if r.gl_account_number == "G710")
    assert abs(g710.unreconciled_difference - 2150.00) < 0.01


def test_ap_g700_reconciles_clean(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    g700 = next(r for r in results["AP"] if r.gl_account_number == "G700")
    assert abs(g700.unreconciled_difference) < 0.01


def test_ar_reconciles_clean_on_all_accounts(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    for r in results["AR"]:
        assert abs(r.unreconciled_difference) < 0.01, f"{r.gl_account_number} unexpectedly broken"


def test_fixed_assets_cost_and_accum_dep_all_tie(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    for r in results["FixedAssets"]:
        assert abs(r.unreconciled_difference) < 0.01, f"{r.gl_account_number} ({r.sub_ledger_type}) broken"
    # both dimensions present
    types = {r.sub_ledger_type for r in results["FixedAssets"]}
    assert "FixedAssets-Cost" in types
    assert "FixedAssets-AccumDep" in types


def test_payroll_accruals_tie(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    for r in results["Payroll"]:
        assert abs(r.unreconciled_difference) < 0.01


def test_aging_summary_present_for_ap_and_ar(accounts, subledgers):
    results = run_reconciliation(accounts, subledgers)
    g700 = next(r for r in results["AP"] if r.gl_account_number == "G700")
    assert sum(g700.aging_summary.values()) == pytest.approx(g700.sub_ledger_sum, abs=0.01)
