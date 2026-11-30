"""The five-step review is performed by the revenue-contract-reviewer subagent in
Claude Code; the deterministic pieces around it are tested here: corpus staging
(docx -> readable text, answer keys never staged) and the shipped JSON schemas."""
import json
import subprocess
import sys
from pathlib import Path

from audit_suite.core.paths import PACKAGE_DIR, input_dir

CORPUS = input_dir("revenue")
QA_KEYS = Path(__file__).parent / "qa-answer-keys"   # QA fixtures live with the tests, never in Input/


def test_extract_text_stages_docx_as_text(tmp_path):
    staging = tmp_path / "stage"
    r = subprocess.run([sys.executable, "-m", "audit_suite.revenue.extract_text",
                        str(CORPUS / "package-a-helix-cloud-saas"), str(staging)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    staged = sorted(p.name for p in staging.iterdir())
    assert staged and all(n.endswith(".txt") for n in staged)
    assert len(staged) == len(list((CORPUS / "package-a-helix-cloud-saas").glob("*.docx")))
    assert "Master" in (staging / "01-master-services-agreement.txt").read_text(encoding="utf-8") or \
        (staging / "01-master-services-agreement.txt").stat().st_size > 1000


def test_answer_keys_are_never_staged(tmp_path):
    r = subprocess.run([sys.executable, "-m", "audit_suite.revenue.extract_text", str(CORPUS), str(tmp_path / "s")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    staged = [p.as_posix().lower() for p in (tmp_path / "s").rglob("*") if p.is_file()]
    assert staged and not any("answer-key" in s or "qa-answer-keys" in s for s in staged)
    # and the QA answer keys are kept out of the Input folder altogether
    assert QA_KEYS.is_dir() and not list(CORPUS.rglob("*answer-key*"))


def test_schemas_ship_with_package_and_require_citations():
    out_schema = json.loads((PACKAGE_DIR / "revenue" / "schemas" / "output.schema.json").read_text(encoding="utf-8"))
    json.loads((PACKAGE_DIR / "revenue" / "schemas" / "input.schema.json").read_text(encoding="utf-8"))
    # Every red flag must cite the contract clause and the standard paragraph; every
    # performance obligation judgment must carry a confidence rating (CLAUDE.md rule).
    required_sets = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("required"), list):
                required_sets.append(set(node["required"]))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(out_schema)
    assert any({"clause_ref", "standard_ref"} <= r for r in required_sets)
    assert any("confidence" in r for r in required_sets)
