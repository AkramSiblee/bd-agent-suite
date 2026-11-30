#!/usr/bin/env python3
"""Step 1: deterministic text extraction across a contract population.

Usage: python -m audit_suite.leases.step1_extract_text   (uses the engagement in AUDIT_SUITE_HOME)
"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

from audit_suite.core.paths import input_dir, working_dir

INPUT = input_dir("leases")    # Input/05_Leases/: contracts/ + ancillary workbook
WORK = working_dir("leases")   # Working/05_Leases/: raw_text/, lease_records/, validation_flags.json

from audit_suite.leases.io_loader import load_population_listing  # noqa: E402
from audit_suite.leases.pdf_extract import extract_population  # noqa: E402


def main():
    engagement_dir = INPUT
    ancillary = next(engagement_dir.glob("*.xlsx"))
    population = load_population_listing(str(ancillary))

    id_to_filename = {
        p.contract_id: p.file_name for p in population
        if p.file_name and not p.file_name.startswith("(")
    }

    contracts_dir = engagement_dir / "contracts"
    results = extract_population(contracts_dir, id_to_filename)

    out_dir = WORK / "raw_text"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for r in results:
        (out_dir / f"{r.contract_id}.txt").write_text(r.text)
        manifest.append({
            "contract_id": r.contract_id, "file_name": r.file_name, "page_count": r.page_count,
            "extraction_method": r.extraction_method, "ocr_confidence": r.ocr_confidence,
            "needs_manual_rekey": r.needs_manual_rekey, "error": r.error,
        })
    (out_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2))

    n_ocr = sum(1 for m in manifest if m["extraction_method"] == "ocr")
    n_rekey = sum(1 for m in manifest if m["needs_manual_rekey"])
    n_failed = sum(1 for m in manifest if m["extraction_method"] == "failed")
    print(f"Extracted {len(manifest)} contracts -> {out_dir}")
    print(f"  {n_ocr} required OCR, {n_rekey} flagged for manual re-key, {n_failed} failed outright")


if __name__ == "__main__":
    main()
