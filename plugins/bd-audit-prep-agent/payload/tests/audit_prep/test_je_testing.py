from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.je_testing import run_je_testing

DATA = input_dir("audit_prep")
SAMPLE_YAML = Path(__file__).parent / "fixtures" / "engagement_config.yaml"   # same values as the sample's Engagement_Settings.xlsx

# (account_number, amount) for every genuine Module-5 anomaly planted in the
# sample data. Entry IDs are not used here because they shift whenever the
# sample data is regenerated; account+amount is stable. (SoD-03's self-
# approval entry, G700/8400, deliberately does NOT appear here -- it's a
# Module 8 control-evidence case, not a JE-testing rule case.)
KNOWN_ANOMALIES = [
    ("C390", 18500, "Rule1-UnusualAccountOrUser"),
    ("G700", 19800, "Rule5-MissingOrGenericDescription"),
    ("G700", 24600, "Rule7-WeekendOrHoliday"),
    ("G720", 50000, "Rule4-RoundDollar"),
    ("H810", 35000, "Rule2-OutsideNormalRole"),
    ("I910", 85000, "Rule8-LargeNoDocRef"),
    ("I930", 15000, "Rule6-RelatedParty"),
    ("J1020", 12400, "Rule3a-TopsidePeriodEnd"),
    ("K1100", 68400, "Rule7-WeekendOrHoliday"),
    ("L1220", 41200, "Rule5-MissingOrGenericDescription"),
    ("M1300", 54300, "Rule8-LargeNoDocRef"),
    ("M1330", 28750, "Rule2-OutsideNormalRole"),
    ("M1340", 75000, "Rule4-RoundDollar"),
    ("O1500", 38000, "Rule3b-PostCloseBackdated"),
    ("P1600", 45000, "Rule6-RelatedParty"),
    ("P1600", 60000, "Rule6-RelatedParty"),
]


@pytest.fixture(scope="module")
def setup():
    cfg = io_utils.load_engagement_config(SAMPLE_YAML)
    accounts = io_utils.load_trial_balance(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")
    gl = io_utils.load_gl_detail(DATA / "A1_A2_TrialBalance_and_GLDetail.xlsx")
    access_log = io_utils.load_access_log(DATA / "A7_Access_Activity_Log.xlsx")
    return cfg, accounts, gl, access_log


@pytest.fixture(scope="module")
def results(setup):
    cfg, accounts, gl, access_log = setup
    return run_je_testing(gl, accounts, cfg, access_log)


@pytest.fixture(scope="module")
def flagged_by_key(results):
    d = {}
    for r in results:
        d.setdefault((r.account_number, round(r.amount)), []).append(r)
    return d


@pytest.mark.parametrize("account,amount,expected_rule", KNOWN_ANOMALIES)
def test_every_known_anomaly_is_caught(flagged_by_key, account, amount, expected_rule):
    matches = flagged_by_key.get((account, amount), [])
    assert matches, f"{account}/{amount} was not flagged at all"
    all_rules = [r for m in matches for r in m.rules_triggered]
    assert expected_rule in all_rules, f"{account}/{amount} flagged but not by {expected_rule}: got {all_rules}"


def test_allow_listed_recurring_depreciation_never_flagged(flagged_by_key):
    assert ("M1350", 40000) not in flagged_by_key


def test_every_flag_names_at_least_one_rule(results):
    for r in results:
        assert len(r.rules_triggered) >= 1
        assert r.risk_score == len(r.rules_triggered)


def test_false_positive_rate_is_reasonable(setup, results):
    """Not a strict correctness test -- a sanity guard against a rule
    regression that would make the report useless (e.g. flagging most of
    the population). Real audit JE-testing screens commonly flag 5-15%."""
    cfg, accounts, gl, access_log = setup
    total = len(gl)
    known_amounts = {(a, amt) for a, amt, _ in KNOWN_ANOMALIES}
    non_anomaly_flagged = [r for r in results if (r.account_number, round(r.amount)) not in known_amounts
                            and r.account_number != "M1350"]
    rate = len(non_anomaly_flagged) / total
    assert rate < 0.15, f"false-positive rate too high: {rate:.1%}"


def test_related_party_accounts_flag_every_posting(flagged_by_key, setup):
    """Rule 6 is deliberately exhaustive, not just-the-anomalies -- every
    related-party posting should surface for review, matching real audit
    practice for related-party transactions."""
    cfg, accounts, gl, access_log = setup
    p1600_entries = [e for e in gl if e.account_number == "P1600"]
    for e in p1600_entries:
        key = ("P1600", round(e.amount))
        assert key in flagged_by_key, f"P1600 entry {e.entry_id} not flagged by related-party rule"
