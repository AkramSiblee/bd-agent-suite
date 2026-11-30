"""
Stage 2 -- Data Validation & Cleaning. See Skill Spec Section 5.2 and
IO Spec Section 10.2 for the full error-code table this module implements.

Blocking issues halt the run (return to the mapping step). Warnings are
disclosed but do not halt the run -- they must surface in the Population
Summary's data-completeness notes (src/export.py), never silently dropped.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from audit_suite.je_testing.schemas import ValidationIssue

REQUIRED_FIELDS = [
    "je_id", "line_id", "posting_date", "preparer_id", "account_code",
    "debit_amount", "credit_amount", "currency", "entry_type", "period",
]


def check_required_fields(df: pd.DataFrame) -> list[ValidationIssue]:
    """E001: required field missing/null."""
    issues = []
    for field_name in REQUIRED_FIELDS:
        if field_name not in df.columns:
            issues.append(ValidationIssue(
                error_code="E001", severity="blocking", je_id=None,
                message=f"Required field '{field_name}' is entirely absent "
                        f"after mapping.", field=field_name))
            continue
        null_rows = df[df[field_name].isna()]
        for je_id in null_rows["je_id"].dropna().unique() if "je_id" in df.columns else []:
            issues.append(ValidationIssue(
                error_code="E001", severity="blocking", je_id=str(je_id),
                message=f"Required field '{field_name}' is missing.",
                field=field_name))
    return issues


def check_balance(df: pd.DataFrame) -> list[ValidationIssue]:
    """E002: entry where sum(debit) != sum(credit) for a given je_id."""
    issues = []
    grouped = df.groupby("je_id").agg(
        total_debit=("debit_amount", "sum"), total_credit=("credit_amount", "sum"))
    grouped["variance"] = (grouped["total_debit"] - grouped["total_credit"]).round(2)
    imbalanced = grouped[grouped["variance"].abs() > 0.001]
    for je_id, row in imbalanced.iterrows():
        issues.append(ValidationIssue(
            error_code="E002", severity="warning", je_id=str(je_id),
            message=f"Entry does not balance: total debit {row['total_debit']:.2f} "
                    f"!= total credit {row['total_credit']:.2f} "
                    f"(variance {row['variance']:.2f}). May indicate a broken export "
                    f"or a genuine posting error -- investigate before relying on "
                    f"downstream rule results for this entry."))
    return issues


def check_duplicate_lines(df: pd.DataFrame) -> list[ValidationIssue]:
    """E003: the same (je_id, line_id) pair appears more than once."""
    issues = []
    dup_mask = df.duplicated(subset=["je_id", "line_id"], keep=False)
    dup_ids = df.loc[dup_mask, "je_id"].unique()
    for je_id in dup_ids:
        issues.append(ValidationIssue(
            error_code="E003", severity="warning", je_id=str(je_id),
            message="Document Number has duplicate (je_id, line_id) pairs -- "
                    "possible ERP export numbering glitch or two unrelated "
                    "entries merged under one ID. Investigate before treating "
                    "this as a single coherent entry."))
    return issues


def check_missing_time(df: pd.DataFrame) -> tuple[pd.DataFrame, list[ValidationIssue]]:
    """
    E004: posting_time unavailable. Checked PER ENTITY, since a whole
    source system (e.g. a legacy ERP at a small subsidiary) commonly lacks
    timestamp granularity entirely -- see Skill Spec Section 5.2's data-gap
    disclosure requirement. Adds a `time_data_available` column used by
    skills/r04_r05_timing.py to suppress R04 for affected entities.
    """
    issues = []
    df = df.copy()

    if "posting_time" not in df.columns:
        df["posting_time"] = None
        df["time_data_available"] = False
        issues.append(ValidationIssue(
            error_code="E004", severity="warning", je_id=None,
            message="No posting-time column found anywhere in the source "
                    "file. The after-hours part of R04 is suppressed for the "
                    "entire population (weekend and holiday tests still run on "
                    "the posting date) and must be disclosed in the Population "
                    "Summary -- not silently skipped."))
        return df, issues

    df["time_data_available"] = True
    if "entity_id" not in df.columns:
        df["time_data_available"] = df["posting_time"].notna()
        return df, issues

    for entity_id, group in df.groupby("entity_id"):
        pct_missing = group["posting_time"].isna().mean()
        if pct_missing >= 0.99:
            df.loc[df["entity_id"] == entity_id, "time_data_available"] = False
            issues.append(ValidationIssue(
                error_code="E004", severity="warning", je_id=None,
                message=f"Entity '{entity_id}': posting time is unavailable for "
                        f"{pct_missing:.0%} of entries. The after-hours part of R04 "
                        f"is suppressed for this entity (weekend and holiday tests "
                        f"still run on the posting date) and must be disclosed in "
                        f"the Population Summary -- not silently skipped."))
        elif pct_missing > 0:
            df.loc[(df["entity_id"] == entity_id) & (df["posting_time"].isna()),
                    "time_data_available"] = False
    return df, issues


def check_unknown_preparers(df: pd.DataFrame, roster: pd.DataFrame) -> list[ValidationIssue]:
    """E008: preparer_id not found in the roster reference table."""
    issues = []
    if roster is None or roster.empty or "Preparer_ID" not in roster.columns:
        return issues
    known = set(roster["Preparer_ID"].astype(str))
    unknown_mask = ~df["preparer_id"].astype(str).isin(known)
    for je_id in df.loc[unknown_mask, "je_id"].unique():
        issues.append(ValidationIssue(
            error_code="E008", severity="warning", je_id=str(je_id),
            message="Preparer is not present in the Preparer_Roster reference "
                    "table. R11(b) (outside-normal-role check) cannot be "
                    "evaluated for this preparer -- disclose as a data-quality "
                    "gap and investigate the preparer's authorization "
                    "independently rather than silently including or "
                    "excluding the entry."))
    return issues


def check_missing_approval_limits(df: pd.DataFrame, approval_limits: pd.DataFrame
                                   ) -> tuple[list[str], list[ValidationIssue]]:
    """
    E007: an entity has no rows in the approval-limits reference table.
    Returns the list of affected entity_ids so skills/r08 can suppress
    itself for them.
    """
    issues = []
    affected = []
    if "entity_id" not in df.columns:
        return affected, issues
    entities_present = set(df["entity_id"].dropna().astype(str).unique())
    entities_with_limits = set()
    if approval_limits is not None and not approval_limits.empty and "Entity_ID" in approval_limits.columns:
        entities_with_limits = set(approval_limits["Entity_ID"].astype(str).unique())
    for entity_id in entities_present - entities_with_limits:
        affected.append(entity_id)
        issues.append(ValidationIssue(
            error_code="E007", severity="warning", je_id=None,
            message=f"Entity '{entity_id}': no approval-limit matrix on file. "
                    f"R08 (just-under-threshold) is suppressed for this "
                    f"entity and must be disclosed in the Population Summary."))
    return affected, issues


def validate(df: pd.DataFrame, reference_tables: dict[str, pd.DataFrame]
             ) -> tuple[pd.DataFrame, list[ValidationIssue], dict]:
    """
    Top-level Stage 2 entrypoint. Returns (cleaned_df, all_issues, context)
    where context carries derived flags (entities missing approval limits,
    etc.) forward to the rule engine.
    """
    issues: list[ValidationIssue] = []
    issues += check_required_fields(df)

    blocking = [i for i in issues if i.severity == "blocking"]
    if blocking:
        return df, issues, {}

    df = df.copy()
    # pd.to_datetime is idempotent-safe here: works whether ingestion
    # already produced date/time objects, datetime64, or this DataFrame
    # was built directly (e.g. in a test) with plain strings.
    df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce").dt.date
    if "posting_time" in df.columns:
        df["posting_time"] = pd.to_datetime(
            df["posting_time"].astype(str), format="%H:%M:%S", errors="coerce").dt.time

    issues += check_balance(df)
    issues += check_duplicate_lines(df)
    df, time_issues = check_missing_time(df)
    issues += time_issues

    roster = reference_tables.get("preparer_roster_sheet", pd.DataFrame())
    issues += check_unknown_preparers(df, roster)

    approval_limits = reference_tables.get("approval_limits_sheet", pd.DataFrame())
    entities_missing_limits, limit_issues = check_missing_approval_limits(df, approval_limits)
    issues += limit_issues

    context = {"entities_missing_approval_limits": entities_missing_limits}
    return df, issues, context
