"""
Stage 1 -- Data Ingestion. See Skill Spec Section 5.1 and IO Spec Section 3
(and the addendum at the bottom of IO-Spec.md Section 3.4 describing this
auto-mapping behavior).

Loads a raw GL export (CSV or XLSX) and produces a DataFrame with standard
field names (IO Spec Section 4), ready for src/validation.py. A mapping
config is now OPTIONAL GUIDANCE, not a strict requirement:

  - If you provide one, any field it names is used exactly as given --
    explicit mapping always wins.
  - Any standard field the config doesn't name (or if no config is given
    at all) is auto-detected against a header-alias table below.
  - A single signed "amount" column is automatically split into
    debit_amount/credit_amount if no separate debit/credit columns exist.
  - Reference sheets (Entity_Structure, Chart_of_Accounts, etc.) are
    auto-detected by sheet name if the mapping doesn't name them.

WHAT NEVER CHANGES: the output of this module is always the same
normalized schema (STANDARD_FIELDS below), regardless of how flexible the
input was. Every downstream stage -- validation, rule engine, scoring,
export -- is unaffected by any of this and produces the exact same
deliverable schemas documented in IO Spec Section 9. Flexibility lives
entirely at this one boundary, on purpose.

Nothing here is silent: every auto-detected mapping, every derived field,
and every unresolved field is recorded in a MappingReport and written to
`column_mapping_used.json` in the output directory by main.py -- an
auto-detected mapping that turns out wrong should be easy to catch and
override, not a mystery.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

from audit_suite.je_testing.schemas import ValidationIssue

STANDARD_FIELDS = [
    "je_id", "line_id", "posting_date", "posting_time", "preparer_id",
    "approver_id", "account_code", "debit_amount", "credit_amount",
    "currency", "description", "entry_type", "source_module", "period",
    "entity_id",
    # Optional (IO Spec Section 4, v1.1): absent from many exports. Rules that
    # need them (R13 counterparty, R14 document_reference) report NOT PERFORMED
    # in data_completeness_notes instead of guessing.
    "document_reference", "counterparty",
]

REQUIRED_FOR_INGESTION = [
    "je_id", "posting_date", "preparer_id", "account_code",
]  # debit/credit handled separately -- see the signed-amount fallback below

# ---- Header alias table for auto-detection ----
# Keys are standard field names; values are alias strings AFTER
# normalize_header() (lowercased, non-alphanumeric collapsed to "_").
COLUMN_ALIASES: dict[str, list[str]] = {
    "je_id": ["document_number", "doc_number", "doc_no", "journal_entry_number",
              "je_number", "je_id", "entry_number", "voucher_number",
              "transaction_id", "journal_id", "gl_document_number"],
    "line_id": ["line_item", "line_no", "line_number", "line_id", "seq",
                "sequence", "item_no", "line"],
    "posting_date": ["posting_date", "post_date", "entry_date",
                      "transaction_date", "gl_date", "date", "effective_date"],
    "posting_time": ["entry_time", "posting_time", "time", "post_time",
                      "created_time", "timestamp", "time_created"],
    "preparer_id": ["created_by", "prepared_by", "entered_by", "preparer",
                     "preparer_id", "user_id", "posted_by", "author", "entered_by_user"],
    "approver_id": ["approved_by", "approver", "approver_id", "authorized_by",
                     "reviewer", "reviewed_by"],
    "account_code": ["gl_account", "account", "account_code", "account_number",
                      "account_no", "gl_acct", "gl_account_number"],
    "debit_amount": ["debit_amt", "debit", "dr", "debit_amount", "debit_usd",
                      "dr_amount", "debit_value"],
    "credit_amount": ["credit_amt", "credit", "cr", "credit_amount",
                       "credit_usd", "cr_amount", "credit_value"],
    "_signed_amount": ["amount", "net_amount", "transaction_amount", "amt",
                        "value", "line_amount", "posting_amount"],
    "currency": ["currency_code", "currency", "ccy", "curr"],
    "description": ["text", "description", "memo", "narrative",
                     "line_description", "desc", "line_text"],
    "entry_type": ["doc_type", "entry_type", "document_type", "source_type",
                    "je_type", "record_type"],
    "source_module": ["module", "source_module", "source", "subledger",
                       "sub_ledger"],
    "period": ["fiscal_period", "period", "accounting_period", "gl_period",
               "posting_period"],
    "entity_id": ["company_code", "entity_id", "entity", "company",
                   "legal_entity", "co_code", "business_unit"],
    # Not "document_number"/"doc_number": those identify the journal (je_id).
    "document_reference": ["supporting_doc_ref", "supporting_document", "supporting_document_ref",
                            "doc_ref", "document_reference", "attachment_ref", "support_ref",
                            "invoice_number", "invoice_no", "source_document"],
    "counterparty": ["counterparty", "counterparty_name", "trading_partner", "partner_name",
                      "customer_vendor", "vendor_customer", "related_party_name"],
}

REFERENCE_SHEET_ALIASES: dict[str, list[str]] = {
    "entity_structure_sheet": ["entity_structure", "entities", "legal_entities",
                                "company_master", "entity_list"],
    "chart_of_accounts_sheet": ["chart_of_accounts", "coa", "account_list",
                                 "gl_accounts"],
    "approval_limits_sheet": ["approval_limits", "approval_matrix",
                               "authorization_limits"],
    "preparer_roster_sheet": ["preparer_roster", "user_roster", "roster",
                               "user_list", "employees"],
    "fiscal_calendar_sheet": ["fiscal_calendar", "period_calendar",
                               "accounting_calendar"],
    "holiday_calendar_sheet": ["holiday_calendar", "holidays", "public_holidays"],
}


@dataclass
class MappingReport:
    """Full audit trail of what was explicit, what was auto-detected, and
    what couldn't be resolved -- written to column_mapping_used.json."""
    explicit_fields: dict = field(default_factory=dict)
    auto_detected_fields: dict = field(default_factory=dict)
    unresolved_required_fields: list = field(default_factory=list)
    derived_fields: list = field(default_factory=list)
    reference_sheets_used: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "explicit_fields": self.explicit_fields,
            "auto_detected_fields": self.auto_detected_fields,
            "unresolved_required_fields": self.unresolved_required_fields,
            "derived_fields": self.derived_fields,
            "reference_sheets_used": self.reference_sheets_used,
            "notes": self.notes,
        }


def normalize_header(name: str) -> str:
    s = str(name).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def load_mapping_config(path: Optional[str]) -> dict:
    if not path:
        return {}
    with open(path, "r") as f:
        return json.load(f)


def _detect_header_row(path: Path, sheet, max_scan_rows: int = 10) -> int:
    """
    Most exports have headers on row 0. Some real-world exports have a
    title/logo row (or a blank row) above the real header. Scan the first
    `max_scan_rows` rows and pick whichever one has the most cells that
    match a known alias -- default to row 0 if nothing scores better.
    """
    preview = pd.read_excel(path, sheet_name=sheet, header=None, nrows=max_scan_rows)
    all_aliases = {a for aliases in COLUMN_ALIASES.values() for a in aliases}
    best_row, best_score = 0, -1
    for i in range(len(preview)):
        row_vals = [normalize_header(v) for v in preview.iloc[i].tolist() if pd.notna(v)]
        score = sum(1 for v in row_vals if v in all_aliases)
        if score > best_score:
            best_row, best_score = i, score
    return best_row


def load_raw_file(path: str, sheet: Optional[str] = None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        header_row = _detect_header_row(p, sheet or 0)
        return pd.read_excel(p, sheet_name=sheet or 0, header=header_row)
    elif p.suffix.lower() in (".csv",):
        return pd.read_csv(p)
    else:
        raise ValueError(f"Unsupported input file type: {p.suffix}")


def _auto_map_columns(raw_columns: list[str], already_mapped_raw: set) -> dict[str, str]:
    """Returns {standard_field: raw_column} for fields found via alias match,
    skipping raw columns already claimed by an explicit mapping."""
    normalized_lookup = {normalize_header(c): c for c in raw_columns if c not in already_mapped_raw}
    detected = {}
    for standard_field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized_lookup:
                detected[standard_field] = normalized_lookup[alias]
                break
    return detected


def apply_mapping(raw_df: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, list[ValidationIssue], MappingReport]:
    """
    Renames raw columns to standard field names. Explicit config entries win;
    anything unmapped is auto-detected. A required field neither explicit
    nor auto-detectable is a blocking E001-equivalent error, listing every
    available raw column so the fix is obvious.
    """
    issues: list[ValidationIssue] = []
    report = MappingReport()
    explicit_field_mapping: dict = mapping.get("field_mapping", {})

    rename_map = {}
    claimed_raw_cols = set()
    for standard_field, raw_col in explicit_field_mapping.items():
        if raw_col not in raw_df.columns:
            issues.append(ValidationIssue(
                error_code="E006", severity="blocking", je_id=None,
                message=f"Mapping config references column '{raw_col}' for "
                        f"standard field '{standard_field}', but that column "
                        f"was not found in the source file. Available columns: "
                        f"{list(raw_df.columns)}",
                field=standard_field))
            continue
        rename_map[raw_col] = standard_field
        claimed_raw_cols.add(raw_col)
        report.explicit_fields[standard_field] = raw_col

    auto_detected = _auto_map_columns(list(raw_df.columns), claimed_raw_cols)
    for standard_field, raw_col in auto_detected.items():
        if standard_field in rename_map.values() or standard_field == "_signed_amount":
            continue
        if standard_field not in explicit_field_mapping:
            rename_map[raw_col] = standard_field
            report.auto_detected_fields[standard_field] = raw_col

    mapped = raw_df.rename(columns=rename_map)

    # ---- Resolve debit/credit vs. a single signed amount column ----
    have_debit = "debit_amount" in mapped.columns
    have_credit = "credit_amount" in mapped.columns
    if not (have_debit and have_credit):
        signed_col = explicit_field_mapping.get("_signed_amount") or auto_detected.get("_signed_amount")
        if signed_col and signed_col in raw_df.columns:
            sign_convention = mapping.get("net_amount_sign_convention", "debit_positive")
            signed_series = pd.to_numeric(raw_df[signed_col], errors="coerce")
            if sign_convention == "debit_positive":
                mapped["debit_amount"] = signed_series.clip(lower=0) + 0.0
                mapped["credit_amount"] = (-signed_series.clip(upper=0)) + 0.0
            else:
                mapped["debit_amount"] = (-signed_series.clip(upper=0)) + 0.0
                mapped["credit_amount"] = signed_series.clip(lower=0) + 0.0
            report.derived_fields.append(
                f"debit_amount/credit_amount derived from signed column "
                f"'{signed_col}' (sign_convention={sign_convention})")
        else:
            for f in ("debit_amount", "credit_amount"):
                if f not in mapped.columns:
                    report.unresolved_required_fields.append(f)

    for f in REQUIRED_FOR_INGESTION:
        if f not in mapped.columns:
            report.unresolved_required_fields.append(f)

    if report.unresolved_required_fields:
        issues.append(ValidationIssue(
            error_code="E001", severity="blocking", je_id=None,
            message=f"Could not resolve required field(s) "
                    f"{report.unresolved_required_fields} from either an explicit "
                    f"mapping or auto-detection. Available raw columns: "
                    f"{list(raw_df.columns)}. Add these to the mapping "
                    f"config's field_mapping, or rename the source columns.",
            field=",".join(report.unresolved_required_fields)))

    # Keep only standard fields that actually resolved -- optional ones may
    # legitimately be absent.
    mapped = mapped[[c for c in STANDARD_FIELDS if c in mapped.columns]].copy()

    # entity_id entirely absent (single-entity client) -- inject a constant
    # so downstream entity-keyed logic (R04/R06/R07/R12) has something to
    # key on instead of crashing, and disclose it.
    if "entity_id" not in mapped.columns:
        mapped["entity_id"] = "DEFAULT-ENTITY"
        report.notes.append(
            "No entity/company-code column found -- treating the entire "
            "file as a single entity ('DEFAULT-ENTITY'). Entity-specific "
            "behavior (holiday calendar by country, acquisition grace "
            "period, per-entity approval limits) will not apply.")

    # line_id entirely absent -- not every export has an explicit line-
    # sequence column. Synthesize one from row order within each je_id so
    # downstream duplicate-line detection (E003) and balance checks still
    # work on a stable key.
    if "line_id" not in mapped.columns and "je_id" in mapped.columns:
        mapped["line_id"] = mapped.groupby("je_id").cumcount() + 1
        report.notes.append(
            "No line-sequence column found -- synthesized line_id from row "
            "order within each je_id. If the source file's row order isn't "
            "reliable, duplicate-line detection (E003) may be less "
            "meaningful for this run.")

    # currency entirely absent -- common for a single-currency book. Default
    # rather than block; this field is informational/display only and no
    # rule branches on its value.
    if "currency" not in mapped.columns:
        default_currency = mapping.get("default_currency", "UNK")
        mapped["currency"] = default_currency
        report.notes.append(
            f"No currency column found -- defaulted every entry to "
            f"'{default_currency}'. Set \"default_currency\" in the mapping "
            f"config to override.")

    # entry_type normalization -- unrecognized raw codes pass through
    # lowercased rather than erroring, so an unmapped code doesn't blow up
    # the run; it just won't match rule scoping (e.g. R04's manual-only
    # default) until someone adds it to entry_type_value_map.
    if "entry_type" in mapped.columns:
        value_map = {}
        for standard_val, raw_vals in mapping.get("entry_type_value_map", {}).items():
            for rv in raw_vals:
                value_map[str(rv).lower()] = standard_val
        original = mapped["entry_type"].astype(str)
        mapped["entry_type"] = original.str.lower().map(value_map).fillna(original.str.lower())
        unrecognized = set(mapped["entry_type"]) - set(value_map.values())
        if unrecognized:
            report.notes.append(
                f"entry_type values with no mapping to manual/system/recurring/"
                f"intercompany, passed through as-is: {sorted(unrecognized)}. "
                f"These won't match entry-type-scoped rule defaults (e.g. R04, "
                f"R10, R12) until added to entry_type_value_map.")
    else:
        mapped["entry_type"] = "manual"
        report.notes.append(
            "No entry_type/doc_type column found -- defaulting every entry "
            "to 'manual'. This is the conservative choice (more rules apply "
            "to manual entries), but means system/recurring-specific "
            "de-weighting (R04, R10, R12) won't trigger for anything.")

    return mapped, issues, report


def _parse_datetime_flexible(series: pd.Series, explicit_format: Optional[str] = None):
    if explicit_format:
        parsed = pd.to_datetime(series, format=explicit_format, errors="coerce")
        if parsed.notna().mean() > 0.9:
            return parsed
    return pd.to_datetime(series, errors="coerce")


def _auto_detect_reference_sheets(path: str, explicit: dict) -> dict:
    try:
        xl = pd.ExcelFile(path)
    except Exception:
        return dict(explicit)
    sheet_lookup = {normalize_header(s): s for s in xl.sheet_names}
    resolved = dict(explicit)
    for key, aliases in REFERENCE_SHEET_ALIASES.items():
        if key in resolved:
            continue
        for alias in aliases:
            for norm_name, actual_name in sheet_lookup.items():
                if alias in norm_name:
                    resolved[key] = actual_name
                    break
            if key in resolved:
                break
    return resolved


def load_reference_tables(path: str, mapping: dict, report: MappingReport) -> dict[str, pd.DataFrame]:
    """
    Loads reference sheets (entities, chart of accounts, approval limits,
    preparer roster, fiscal calendar, holidays) from the same workbook.
    Explicit `reference_data` entries in the mapping config win; anything
    else is auto-detected by sheet-name alias. Absence of any of these is
    never fatal -- callers (validation, skills/) must already handle it
    gracefully and disclose it (E004/E007/E008), and they do.
    """
    explicit_ref = mapping.get("reference_data", {})
    resolved_ref = _auto_detect_reference_sheets(path, explicit_ref)
    report.reference_sheets_used = resolved_ref

    tables = {}
    for key, sheet_name in resolved_ref.items():
        try:
            tables[key] = pd.read_excel(path, sheet_name=sheet_name)
        except (ValueError, FileNotFoundError):
            tables[key] = pd.DataFrame()
    for key in REFERENCE_SHEET_ALIASES:
        tables.setdefault(key, pd.DataFrame())
    return tables


def translate_entity_codes(mapped_df: pd.DataFrame, reference_tables: dict) -> pd.DataFrame:
    """
    The raw GL export's entity_id column often carries the ERP's own
    company-code scheme (e.g. SAP company code "1000"), which is NOT the
    same identifier the reference tables use internally (e.g. "ENT-01").
    Translate via Entity_Structure.Company_Code -> Entity_ID if that
    reference table is present; otherwise leave entity_id as given.
    """
    entities_df = reference_tables.get("entity_structure_sheet")
    if entities_df is None or entities_df.empty or "Company_Code" not in entities_df.columns:
        return mapped_df
    code_to_entity = dict(zip(
        entities_df["Company_Code"].astype(str), entities_df["Entity_ID"].astype(str)))
    mapped_df = mapped_df.copy()
    mapped_df["entity_id"] = mapped_df["entity_id"].astype(str).map(code_to_entity).fillna(
        mapped_df["entity_id"])
    return mapped_df


def ingest(input_path: str, mapping_path: Optional[str] = None, sheet: Optional[str] = None
           ) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], list[ValidationIssue], MappingReport]:
    """
    Top-level Stage 1 entrypoint used by main.py. `mapping_path` is now
    optional -- pass None (or a config missing some fields) to run fully or
    partially on auto-detection. Always returns a MappingReport; main.py
    writes it to column_mapping_used.json so every run has a full audit
    trail of what was explicit vs. inferred, per IO Spec Section 3.4 addendum.
    """
    mapping = load_mapping_config(mapping_path)
    raw_df = load_raw_file(input_path, sheet=sheet)
    mapped_df, issues, report = apply_mapping(raw_df, mapping)

    if not any(i.severity == "blocking" for i in issues):
        if "posting_date" in mapped_df.columns:
            mapped_df["posting_date"] = _parse_datetime_flexible(
                mapped_df["posting_date"], mapping.get("date_format"))
        if "posting_time" in mapped_df.columns:
            parsed_time = _parse_datetime_flexible(
                mapped_df["posting_time"].astype(str), mapping.get("time_format"))
            mapped_df["posting_time"] = parsed_time.dt.time
        if "period" not in mapped_df.columns and "posting_date" in mapped_df.columns:
            mapped_df["period"] = mapped_df["posting_date"].dt.strftime("%Y-%m")
            report.notes.append(
                "No fiscal-period column found -- derived period as "
                "calendar YYYY-MM from posting_date. If this client's "
                "fiscal periods don't align with calendar months, supply "
                "an explicit period mapping instead.")

    reference_tables = load_reference_tables(input_path, mapping, report)
    mapped_df = translate_entity_codes(mapped_df, reference_tables)
    return mapped_df, reference_tables, issues, report
