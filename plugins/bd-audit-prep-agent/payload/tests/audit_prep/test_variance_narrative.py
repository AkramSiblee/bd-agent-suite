from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.variance_narrative import (
    run_variance_narrative, should_flag, TemplateNarrativeDrafter, LLMNarrativeDrafter,
)

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def accounts():
    return io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")


@pytest.fixture(scope="module")
def prior_narratives():
    return io_utils.load_prior_year_narratives(DATA / "A5_PriorYear_Workpapers.xlsx")


def test_known_large_movers_are_flagged(accounts):
    # I900 (Bank Loan) moved GBP -400,000 -- well above the GBP 50,000 default threshold
    flagged = [a.account_number for a in accounts if should_flag(a, 50000, 0.15)]
    assert "I900" in flagged
    assert "N1420" in flagged  # FX swing from a 28k gain to a 62k loss


def test_stable_accounts_not_flagged(accounts):
    flagged = [a.account_number for a in accounts if should_flag(a, 50000, 0.15)]
    assert "J1000" not in flagged  # Share Capital, unchanged
    assert "F600" not in flagged  # Goodwill, unchanged


def test_narratives_include_prior_year_context_when_available(accounts, prior_narratives):
    results = run_variance_narrative(accounts, prior_narratives, flag_abs=50000, flag_pct=0.15)
    i900 = next(r for r in results if r.account_number == "I900")
    assert "Prior-year context on file" in i900.draft_narrative


def test_narratives_flag_missing_context_when_absent(accounts, prior_narratives):
    results = run_variance_narrative(accounts, prior_narratives, flag_abs=50000, flag_pct=0.15)
    # find a flagged account with no prior_year narrative entry
    no_narrative_accounts = {r.account_number for r in results} - set(prior_narratives.keys())
    if no_narrative_accounts:
        example = next(r for r in results if r.account_number in no_narrative_accounts)
        assert "No prior-year narrative on file" in example.draft_narrative


def test_every_narrative_labeled_as_draft(accounts, prior_narratives):
    results = run_variance_narrative(accounts, prior_narratives, flag_abs=50000, flag_pct=0.15)
    for r in results:
        assert r.draft_narrative.startswith("[DRAFT")
        assert r.preparer_sign_off == ""


def test_llm_drafter_extension_point_is_actually_wired_correctly(accounts, prior_narratives):
    """Prove the Protocol/adapter works end-to-end with a fake LLM, so a
    real Claude call can be dropped in without touching this module."""
    calls = []

    def fake_complete(prompt: str) -> str:
        calls.append(prompt)
        return "FAKE LLM OUTPUT"

    drafter = LLMNarrativeDrafter(fake_complete)
    results = run_variance_narrative(accounts, prior_narratives, flag_abs=50000, flag_pct=0.15, drafter=drafter)
    assert len(calls) == len(results)
    assert all("FAKE LLM OUTPUT" in r.draft_narrative for r in results)
    assert all("Draft a one-sentence audit workpaper variance explanation" in p for p in calls)


def test_threshold_is_configurable(accounts):
    loose = [a for a in accounts if should_flag(a, 1000000, 0.99)]
    tight = [a for a in accounts if should_flag(a, 1000, 0.01)]
    assert len(loose) < len(tight)
