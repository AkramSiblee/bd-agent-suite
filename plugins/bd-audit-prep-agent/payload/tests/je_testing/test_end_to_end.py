from pathlib import Path
from audit_suite.core.paths import input_dir, working_dir

from audit_suite.je_testing.ingestion import ingest
from audit_suite.je_testing.validation import validate
from audit_suite.je_testing.rule_engine import run_rules
from audit_suite.je_testing.scoring import score_population

SAMPLE_INPUT = input_dir("je_testing") / "JE_Testing_Agent_Validation_File.xlsx"
SAMPLE_MAPPING = working_dir("je_testing") / "column_mapping.json"


def test_full_deterministic_pipeline_runs_against_sample_file(base_config):
    if not SAMPLE_INPUT.exists():
        import pytest
        pytest.skip("Sample validation file not present in this checkout.")

    normalized_lines, reference_tables, ingest_issues, mapping_report = ingest(
        str(SAMPLE_INPUT), str(SAMPLE_MAPPING), sheet="GL_Journal_Entries")
    assert not [i for i in ingest_issues if i.severity == "blocking"]

    clean_lines, validation_issues, validation_context = validate(normalized_lines, reference_tables)
    assert not [i for i in validation_issues if i.severity == "blocking"]

    # Expect the seeded imbalance (E002) and duplicate-ID (E003) cases to surface.
    codes = {i.error_code for i in validation_issues}
    assert "E002" in codes
    assert "E003" in codes
    assert "E004" in codes  # Apex whole-entity missing-timestamp gap
    assert "E007" in codes  # Apex missing approval-limit matrix
    assert "E008" in codes  # unrecorded preparer

    raw_flags, je_headers, rule_context = run_rules(
        clean_lines, reference_tables, base_config, validation_context)
    assert je_headers["je_id"].nunique() == 286  # per the workbook's design (see docs)
    assert len(raw_flags) > 0

    scored = score_population(je_headers, raw_flags, base_config)
    assert len(scored) > 0
    # The Delgado cluster should show up as a cluster, not just isolated flags.
    cluster_ids = {s.cluster_id for s in scored if s.cluster_id}
    assert len(cluster_ids) > 0
