"""The Bangladesh sample engagement (sample_engagement_bd/, Bonolota Knit Composite Ltd, fictional).

Pins three promises: the committed inputs are exactly what the generator produces; the binder ties out
and finds every planted scenario in tests/audit_prep/fixtures/bd_sample_answer_key.csv (and leaves the
traps alone: Sunday postings and allow-listed batch depreciation); and the suite runs it end to end."""
import csv
import importlib.util
import os
import shutil
import subprocess
import sys

import openpyxl
import pytest

from audit_suite.core.paths import BD_SAMPLE_HOME, REPO_ROOT

B08 = BD_SAMPLE_HOME / "Input" / "08_Audit_Prep_Binder"
KEY = REPO_ROOT / "tests" / "audit_prep" / "fixtures" / "bd_sample_answer_key.csv"
GENERATOR = REPO_ROOT / "scripts" / "bd_sample" / "build_bd_sample.py"


def _env():
    return {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
            "PYTHONIOENCODING": "utf-8"}


def _values(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    return {ws.title: [tuple(r) for r in ws.iter_rows(values_only=True)] for ws in wb}


def test_committed_sample_is_what_the_generator_produces(tmp_path):
    spec = importlib.util.spec_from_file_location("build_bd_sample", GENERATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.build(tmp_path, tmp_path / "key.csv")
    fresh = tmp_path / "Input" / "08_Audit_Prep_Binder"
    for name in sorted(p.name for p in B08.iterdir()):
        if name.endswith(".xlsx"):
            assert _values(fresh / name) == _values(B08 / name), f"{name}: re-run scripts/bd_sample/build_bd_sample.py"
        else:
            assert (fresh / name).read_text(encoding="utf-8") == (B08 / name).read_text(encoding="utf-8"), name
    assert (tmp_path / "key.csv").read_text(encoding="utf-8") == KEY.read_text(encoding="utf-8")


def test_sample_is_a_bangladesh_engagement():
    from audit_suite.core.jurisdiction import settings_jurisdiction
    s = settings_jurisdiction(BD_SAMPLE_HOME)
    assert (s["country"], s["framework"], s["auditing"]) == ("BD", "IFRS", "ISA")
    tb = _values(B08 / "A1_A2_TrialBalance_and_GLDetail.xlsx")["A1_Trial_Balance"][1:]
    assert {r[6] for r in tb} == {"BDT"}


@pytest.fixture(scope="module")
def binder(tmp_path_factory):
    out = tmp_path_factory.mktemp("bd_binder") / "binder.xlsx"
    r = subprocess.run([sys.executable, "-m", "audit_suite.audit_prep.pipeline", "--data-dir", str(B08),
                        "--out", str(out), "--skip-findings-report"], capture_output=True, text=True, env=_env())
    assert r.returncode == 0, r.stderr[-2000:]
    return openpyxl.load_workbook(out, data_only=True)


def _key(kind):
    return [k for k in csv.DictReader(KEY.open(encoding="utf-8")) if k["kind"] == kind]


def test_binder_ties_out_without_an_override(binder):
    status = {r[0]: r[1] for r in binder["00_Run_Manifest"].iter_rows(values_only=True) if r and r[0]}
    assert status["Module1_Intake"] == "OK - all accounts tied"


def test_every_planted_je_scenario_is_found_and_no_trap_is(binder):
    rows = [r for r in binder["JE_Testing_Exceptions"].iter_rows(min_row=2, values_only=True) if r and r[0]]
    for k in _key("JE"):
        if not k["amount"]:
            continue
        hits = [r for r in rows if r[1] == k["account_or_party"] and abs(float(r[2]) - float(k["amount"])) < 0.01]
        if k["expected"] == "none":
            assert not hits, f"{k['scenario']} must not be flagged: {hits}"
        else:
            assert hits and k["expected"] in hits[0][7], f"{k['scenario']}: expected {k['expected']}, got {hits}"
    assert not [r for r in rows if r[5] == "SYSTEM-BATCH"], "allow-listed depreciation postings were flagged"


def test_reconciliation_sod_and_confirmations_match_the_key(binder):
    recon = {r[1]: r[4] for r in binder["Reconciliations"].iter_rows(min_row=2, values_only=True) if r and r[1]}
    for k in _key("Reconciliation"):
        assert recon[k["account_or_party"]] == pytest.approx(float(k["amount"]))
    assert sum(abs(v or 0) for v in recon.values()) == pytest.approx(432_000)      # the only difference
    sod_users = {r[0] for r in binder["SoD_Conflicts"].iter_rows(min_row=2, values_only=True) if r and r[0]}
    assert {k["account_or_party"] for k in _key("SoD")} <= sod_users
    conf = {r[1]: (r[2], r[3]) for r in binder["Confirmation_Exceptions"].iter_rows(min_row=2, values_only=True)
            if r and r[1]}
    for k in _key("Confirmation"):
        assert conf[k["account_or_party"]][0] == k["expected"], k["scenario"]
    assert all("GBP" not in detail for _, detail in conf.values())


def test_init_sample_bd_runs_end_to_end(tmp_path):
    home = tmp_path / "Bonolota_FY2025"
    env = _env()
    assert subprocess.run([sys.executable, "-m", "audit_suite.cli", "init", str(home), "--sample", "bd"],
                          capture_output=True, text=True, env=env).returncode == 0
    r = subprocess.run([sys.executable, "-m", "audit_suite.cli", "run", "--home", str(home)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    for module in ("je_testing", "audit_prep"):
        line = next(ln for ln in r.stdout.splitlines() if ln.strip().startswith(module))
        assert "COMPLETED" in line, line
    assert (home / "Output" / "08_Audit_Prep_Binder").glob("*.xlsx")
    shutil.rmtree(home, ignore_errors=True)
