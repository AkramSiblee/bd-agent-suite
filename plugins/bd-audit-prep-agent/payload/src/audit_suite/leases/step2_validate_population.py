#!/usr/bin/env python3
"""Step 2 (pre-extraction): structural checks that don't require reading contract language --
duplicate detection and orphan-amendment detection. Run this before Phase 1 so nobody spends time
abstracting a duplicate twice.

Usage: python -m audit_suite.leases.step2_validate_population 
"""
import json
import sys
from pathlib import Path

from audit_suite.core.paths import input_dir, working_dir

INPUT = input_dir("leases")    # Input/05_Leases/: contracts/ + ancillary workbook
WORK = working_dir("leases")   # Working/05_Leases/: raw_text/, lease_records/, validation_flags.json

from audit_suite.leases.io_loader import load_population_listing  # noqa: E402
from audit_suite.leases.validators import PopulationRow, find_duplicate_contracts, find_orphan_amendments  # noqa: E402


def main():
    engagement_dir = INPUT
    ancillary = next(engagement_dir.glob("*.xlsx"))
    population = load_population_listing(str(ancillary))
    rows = [PopulationRow(p.contract_id, p.file_name, p.base_contract_id, p.contract_type, p.status)
            for p in population]

    raw_text_dir = WORK / "raw_text"
    raw_texts = {}
    for row in rows:
        f = raw_text_dir / f"{row.contract_id}.txt"
        if f.exists():
            raw_texts[row.contract_id] = f.read_text()

    flags = find_duplicate_contracts(raw_texts) + find_orphan_amendments(rows)

    out_path = WORK / "validation_flags.json"
    out_path.write_text(json.dumps([f.model_dump() for f in flags], indent=2, default=str))

    print(f"{len(flags)} structural flags written to {out_path}")
    for f in flags:
        print(f"  [{f.code}] {f.description}")


if __name__ == "__main__":
    main()
