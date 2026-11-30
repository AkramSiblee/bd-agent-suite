"""
Stage 3 -- Deterministic Rule Engine. See Skill Spec Section 5.3.

This module ONLY orchestrates. Rule logic lives in rules/*.py. Adding a
new rule means adding a new rules/ module and registering it in
RULE_REGISTRY below -- never adding logic here.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from audit_suite.je_testing.rules import (
    r01_r02_benford, r03_round_dollar, r04_r05_timing, r06_account_pair,
    r07_segregation_of_duties, r08_threshold_proximity, r09_reversal,
    r10_description_quality, r11_preparer_analysis, r12_automation_mismatch,
    r13_related_party, r14_large_no_doc_ref, r15_restricted_account_role,
)

RULE_REGISTRY = [
    r01_r02_benford,
    r03_round_dollar,
    r04_r05_timing,
    r06_account_pair,
    r07_segregation_of_duties,
    r08_threshold_proximity,
    r09_reversal,
    r10_description_quality,
    r11_preparer_analysis,
    r12_automation_mismatch,
    # R13-R15 ported from the suite's audit_prep JE module when JE testing was
    # consolidated here (2026-11-04), so the consolidation lost no coverage.
    r13_related_party,
    r14_large_no_doc_ref,
    r15_restricted_account_role,
]

# Every rule id the catalog can emit (narrative guardrail + coverage map use this).
ALL_RULE_IDS = tuple(f"R{n:02d}" for n in range(1, 16))


def build_je_headers(normalized_lines: pd.DataFrame) -> pd.DataFrame:
    """
    Collapses the line-level normalized DataFrame into one row per je_id.
    Assumes simple two-sided entries (one primary debit account, one
    primary credit account per JE) -- true for the validation file and for
    most GL exports. Multi-leg entries would need a richer representation;
    flag this as a gap if you're extending to a client with complex
    multi-line JEs.
    """
    def _agg(group: pd.DataFrame) -> pd.Series:
        debit_lines = group[group["debit_amount"] > 0]
        credit_lines = group[group["credit_amount"] > 0]
        total_debit = group["debit_amount"].sum()
        total_credit = group["credit_amount"].sum()

        def _first_or_none(col):
            return group[col].iloc[0] if col in group.columns else None

        def _first_present(col):
            """First non-blank value across the JE's lines (None if the column is absent)."""
            if col not in group.columns:
                return None
            vals = group[col].dropna().astype(str).str.strip()
            vals = vals[vals != ""]
            return vals.iloc[0] if len(vals) else None

        return pd.Series({
            "entity_id": _first_or_none("entity_id"),
            "posting_date": _first_or_none("posting_date"),
            "posting_time": _first_or_none("posting_time"),
            "time_data_available": bool(_first_or_none("time_data_available")) if _first_or_none("time_data_available") is not None else True,
            "preparer_id": _first_or_none("preparer_id"),
            "approver_id": _first_or_none("approver_id"),
            "currency": _first_or_none("currency"),
            "description": _first_or_none("description"),
            "entry_type": _first_or_none("entry_type"),
            "source_module": _first_or_none("source_module"),
            "period": _first_or_none("period"),
            "primary_debit_account": debit_lines["account_code"].iloc[0] if len(debit_lines) else None,
            "primary_credit_account": credit_lines["account_code"].iloc[0] if len(credit_lines) else None,
            "account_codes": sorted(group["account_code"].astype(str).unique()),
            "document_reference": _first_present("document_reference"),
            "counterparty": _first_present("counterparty"),
            "amount": max(total_debit, total_credit),
        })

    headers = normalized_lines.groupby("je_id").apply(_agg, include_groups=False).reset_index()
    return headers


def _entity_country_map(entities_df: pd.DataFrame) -> dict:
    if entities_df is None or entities_df.empty:
        return {}
    return dict(zip(entities_df["Entity_ID"], entities_df["Country"]))


def run_rules(normalized_lines: pd.DataFrame, reference_tables: dict, config: dict,
              validation_context: dict, run_date: date | None = None) -> tuple[list[dict], pd.DataFrame, dict]:
    """
    Top-level Stage 3 entrypoint. Returns (flags, je_headers, extra_context)
    where flags is a flat list of per-rule-trigger dicts (IO Spec Section 6
    shape, pre-aggregation) and je_headers is the one-row-per-JE table other
    stages (scoring, export) can reuse.
    """
    je_headers = build_je_headers(normalized_lines)

    context = {
        "config": config,
        "reference_tables": reference_tables,
        "entity_country": _entity_country_map(reference_tables.get("entity_structure_sheet")),
        "run_date": run_date or date.today(),
        # Optional fields the source export actually supplied (so a rule can say
        # NOT PERFORMED rather than treat an absent column as blank values).
        "available_optional_fields": {f for f in ("document_reference", "counterparty")
                                      if f in normalized_lines.columns},
        "data_completeness_notes": [],
        **validation_context,
    }

    all_flags = []
    for module in RULE_REGISTRY:
        all_flags.extend(module.evaluate(je_headers, context))

    return all_flags, je_headers, context
