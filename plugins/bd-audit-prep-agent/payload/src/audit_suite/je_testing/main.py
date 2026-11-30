#!/usr/bin/env python3
"""
CLI entrypoint for the JE Testing & Anomaly Screener.

    python -m audit_suite.je_testing.main --input <file> --mapping <mapping.json> --config <config.yaml> \
        --output-dir <dir> [--sheet SHEET_NAME] [--skip-narrative]

See README.md for a worked example against the sample validation file.
"""
from __future__ import annotations

import argparse
import json
import sys

import yaml

from audit_suite.je_testing.ingestion import ingest
from audit_suite.je_testing.validation import validate
from audit_suite.je_testing.rule_engine import run_rules
from audit_suite.je_testing.scoring import score_population
from audit_suite.je_testing.export import export_all


def load_config(path: str) -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


def main():
    parser = argparse.ArgumentParser(description="JE Testing & Anomaly Screener")
    parser.add_argument("--input", required=True, help="Path to raw GL export (CSV or XLSX)")
    parser.add_argument("--sheet", default=None, help="Sheet name if --input is XLSX")
    parser.add_argument("--mapping", default=None,
                         help="Path to column-mapping config JSON. OPTIONAL -- any field "
                              "not named here is auto-detected from common header names. "
                              "Omit entirely to run on full auto-detection.")
    parser.add_argument("--config", required=True, help="Path to rule-threshold config YAML")
    parser.add_argument("--output-dir", required=True, help="Where to write deliverables")
    parser.add_argument("--working-dir", default=None,
                        help="Where the machine-readable files go (flagged_entries.json, column_mapping_used.json; "
                             "default: --output-dir)")
    parser.add_argument("--skip-narrative", action="store_true",
                         help="Run the deterministic pipeline only, no OpenAI calls")
    parser.add_argument("--narrative-limit", type=int, default=None,
                         help="Cap the number of entries sent for narrative generation "
                              "(cost control). Default: all selected_for_review entries.")
    args = parser.parse_args()

    config = load_config(args.config)

    print(f"[1/6] Ingesting {args.input} ...")
    normalized_lines, reference_tables, ingest_issues, mapping_report = ingest(
        args.input, args.mapping, args.sheet)

    from pathlib import Path as _Path
    _Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    _work = _Path(args.working_dir or args.output_dir)
    _work.mkdir(parents=True, exist_ok=True)
    with open(_work / "column_mapping_used.json", "w") as f:
        json.dump(mapping_report.to_dict(), f, indent=2)
    if mapping_report.auto_detected_fields:
        print(f"       Auto-detected fields: {mapping_report.auto_detected_fields}")
    if mapping_report.derived_fields:
        print(f"       Derived fields: {mapping_report.derived_fields}")
    for note in mapping_report.notes:
        print(f"       NOTE: {note}")

    blocking = [i for i in ingest_issues if i.severity == "blocking"]
    if blocking:
        print("BLOCKING ingestion errors -- fix the mapping config and re-run:", file=sys.stderr)
        for i in blocking:
            print(f"  [{i.error_code}] {i.message}", file=sys.stderr)
        sys.exit(1)

    print("[2/6] Validating ...")
    clean_lines, validation_issues, validation_context = validate(normalized_lines, reference_tables)
    blocking = [i for i in validation_issues if i.severity == "blocking"]
    if blocking:
        print("BLOCKING validation errors:", file=sys.stderr)
        for i in blocking:
            print(f"  [{i.error_code}] {i.message}", file=sys.stderr)
        sys.exit(1)
    warnings = [i for i in validation_issues if i.severity == "warning"]
    print(f"       {len(warnings)} data-quality warning(s) -- will be disclosed in Population_Summary.")

    print("[3/6] Running rule engine ...")
    raw_flags, je_headers, rule_context = run_rules(clean_lines, reference_tables, config,
                                                       validation_context)
    print(f"       {len(raw_flags)} raw rule triggers across {je_headers['je_id'].nunique()} entries.")
    # Rules that could not run (missing column, unconfigured parameter, population
    # too small) record why in data_completeness_notes. Surface them as disclosed
    # warnings so the Population_Summary never presents a skipped rule as a clean result.
    from audit_suite.je_testing.schemas import ValidationIssue
    # Notes from the input adapter (e.g. an incomplete holiday calendar, allow-listed routine entries left out,
    # a single-sided GL extract) are part of the population's scope: disclose them too.
    for note in config.get("source_notes") or []:
        validation_issues.append(ValidationIssue(error_code="SOURCE_NOTE", severity="warning", je_id=None, message=note))
        print(f"       Disclosed: {note}")
    for note in rule_context.get("data_completeness_notes", []):
        validation_issues.append(ValidationIssue(error_code="RULE_NOT_PERFORMED", severity="warning",
                                                 je_id=None, message=note))
        print(f"       Disclosed: {note}")

    print("[4/6] Scoring ...")
    scored_jes = score_population(je_headers, raw_flags, config)
    print(f"       {len(scored_jes)} entries flagged; "
          f"{sum(1 for s in scored_jes if s.selected_for_review)} selected for review.")

    narratives = {}
    population_narrative = ""
    if args.skip_narrative:
        print("[5/6] Skipping narrative layer (--skip-narrative).")
    else:
        print("[5/6] Generating narratives via OpenAI ...")
        from audit_suite.je_testing.narrative import narrate_entry, narrate_population
        headers_idx = je_headers.set_index("je_id")
        to_narrate = [s for s in scored_jes if s.selected_for_review]
        if args.narrative_limit:
            to_narrate = to_narrate[: args.narrative_limit]
        for i, s in enumerate(to_narrate, start=1):
            print(f"       narrating {i}/{len(to_narrate)}: {s.je_id}")
            row = headers_idx.loc[s.je_id].to_dict()
            row["je_id"] = s.je_id
            narratives[s.je_id] = narrate_entry(
                s, row, s.cluster_reason,
                population_baseline={"total_population": len(je_headers)})
        from audit_suite.je_testing.export import build_population_summary
        pop_stats = build_population_summary(je_headers, scored_jes, validation_issues, config)
        population_narrative = narrate_population(pop_stats)

    print("[6/6] Exporting deliverables ...")
    xlsx_path, json_path = export_all(
        scored_jes, je_headers, narratives, validation_issues, config, args.output_dir,
        population_narrative=population_narrative, working_dir=_work)
    print(f"Done.\n  Workpaper: {xlsx_path}\n  JSON:      {json_path}")


if __name__ == "__main__":
    main()
