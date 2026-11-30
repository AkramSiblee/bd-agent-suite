"""Regression test for the fraud documenter's deterministic steps (ingest ->
boilerplate -> flag -> export), run as the suite runs them, against both sample
engagements' answer keys. The topic-coverage judgment itself is Claude's job
in-session, so these use each sample's published worked-example judgment."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from audit_suite.core.paths import input_dir

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
# thornbury is the demo engagement (inputs in Input/02_Fraud_Brainstorming); castellan is a second QA fixture.
CASES = [("thornbury", "score_against_answer_key.py"), ("castellan", "score_castellan_answer_key.py")]


def _sample(engagement):
    return input_dir("fraud_risk") if engagement == "thornbury" else FIXTURES / engagement


def _cli(*args):
    r = subprocess.run([sys.executable, "-m", "audit_suite.fraud_risk.cli", *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r


@pytest.mark.parametrize("engagement,scorer", CASES)
def test_pipeline_meets_answer_key(tmp_path, engagement, scorer):
    sample = _sample(engagement)
    wd, out = tmp_path / "working", tmp_path / "output"
    wd.mkdir()
    for name in ("topic_coverage.json", "escalation_fields.json", "register_rows.json"):
        shutil.copy2(FIXTURES / engagement / "worked_example" / name, wd / name)
    ing, tc, esc = wd / "ingested.json", wd / "topic_coverage.json", wd / "escalation_fields.json"
    _cli("ingest", sample, "-o", ing)
    _cli("boilerplate", "--ingested", ing, "--topic-coverage", tc)
    _cli("flag", "--ingested", ing, "--topic-coverage", tc, "--escalation-fields", esc, "-o", wd / "flags.json")
    _cli("export", "--ingested", ing, "--topic-coverage", tc, "--flags", wd / "flags.json",
         "--register", wd / "register_rows.json", "--escalation-fields", esc, "-o", out)
    score = subprocess.run([sys.executable, str(HERE / scorer), str(sample), str(tc), str(wd / "flags.json")],
                           capture_output=True, text=True)
    assert score.returncode == 0, score.stdout
    produced = {p.suffix for p in out.rglob("*") if p.is_file()}
    assert {".docx", ".xlsx"} <= produced   # memo/checklists and register/escalation log
