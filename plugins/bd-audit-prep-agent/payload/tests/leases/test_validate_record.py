"""Phase 1 records are checked before Phase 2 runs: schema, file-name match, and a
reasoning string on every judgment block (so Phase 1 stays auditable)."""
import json

from audit_suite.core.paths import working_dir
from audit_suite.leases.validate_record import main, validate

SAMPLE = working_dir("leases") / "lease_records"


def test_all_sample_records_are_valid():
    assert main(["--all"]) == 0


def test_missing_reasoning_and_wrong_id_are_reported(tmp_path):
    data = json.loads((SAMPLE / "RE-001.json").read_text(encoding="utf-8"))
    def strip(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if (k.endswith("_conclusion") or k.endswith("_analysis")) and isinstance(v, dict) and "reasoning" in v:
                    v["reasoning"] = ""
                    return True
                if strip(v):
                    return True
        elif isinstance(node, list):
            return any(strip(v) for v in node)
        return False
    had_judgment = strip(data)
    bad = tmp_path / "WRONG-ID.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    problems = validate(bad)
    assert any("does not match file name" in p for p in problems)
    if had_judgment:
        assert any("missing reasoning" in p for p in problems)


def test_schema_violation_is_reported(tmp_path):
    data = json.loads((SAMPLE / "RE-001.json").read_text(encoding="utf-8"))
    data["commencement_date"] = "not a date"
    f = tmp_path / "RE-001.json"
    f.write_text(json.dumps(data), encoding="utf-8")
    assert validate(f)
