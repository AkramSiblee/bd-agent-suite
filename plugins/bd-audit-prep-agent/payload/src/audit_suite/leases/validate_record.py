"""Validate Phase 1 lease records against the schema before running Phase 2.

    python -m audit_suite.leases.validate_record <record.json> [<record.json> ...]
    python -m audit_suite.leases.validate_record --all      (every record in Working/05_Leases/lease_records/)

Exits 0 only if every record parses as a LeaseRecord, its contract_id matches its
file name, and every *_conclusion / *_analysis block carries a non-empty reasoning
string (CLAUDE.md: Phase 1 judgments must be auditable). Prints one line per problem.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from audit_suite.core.paths import working_dir
from audit_suite.leases.schema import LeaseRecord


def _missing_reasoning(node, path="") -> list[str]:
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{path}.{k}" if path else k
            if (k.endswith("_conclusion") or k.endswith("_analysis")) and isinstance(v, dict):
                if not str(v.get("reasoning") or "").strip():
                    out.append(f"{here}: missing reasoning")
            out += _missing_reasoning(v, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out += _missing_reasoning(v, f"{path}[{i}]")
    return out


def validate(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"not valid JSON: {e}"]
    problems = []
    try:
        LeaseRecord.model_validate(data)
    except ValidationError as e:
        problems += [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
    if data.get("contract_id") != path.stem:
        problems.append(f"contract_id {data.get('contract_id')!r} does not match file name {path.stem!r}")
    problems += _missing_reasoning(data)
    return problems


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("records", nargs="*", type=Path)
    p.add_argument("--all", action="store_true", help="validate every record in Working/05_Leases/lease_records/")
    a = p.parse_args(argv)
    files = list(a.records)
    if a.all:
        files += sorted((working_dir("leases") / "lease_records").glob("*.json"))
    if not files:
        p.error("give record files or --all")
    bad = 0
    for f in files:
        probs = validate(f)
        if probs:
            bad += 1
            for pr in probs:
                print(f"FAIL {f.name}: {pr}")
        else:
            print(f"OK   {f.name}")
    print(f"{len(files) - bad}/{len(files)} records valid")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
