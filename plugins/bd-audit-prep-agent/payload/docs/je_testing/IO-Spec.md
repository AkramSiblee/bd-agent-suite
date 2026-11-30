---
name: je-testing-anomaly-screener-io-spec
description: >
  Technical input/output contract for every stage of the JE Testing &
  Anomaly Screener pipeline. Companion to the Skill & Workflow Spec —
  that document defines the audit methodology; this one defines the
  exact data shapes engineering builds against.
version: 1.0
---

# JE Testing & Anomaly Screener — IO Specification

## 1. Purpose
Defines the exact data contract at every handoff point in the pipeline,
so ingestion, the rule engine, scoring, the LLM layer, and export can be
built and tested independently against a fixed interface.

## 2. Pipeline Data Flow

```
Raw Client File (CSV/XLSX)
   → [Column Mapping Config] →
Normalized JE Record (internal schema)
   → [Rule Engine, per Skill Spec §6] →
Rule Evaluation Record (per-entry flags + values)
   → [Scoring Engine, per Skill Spec §7] →
Scored JE Record (risk score, severity band, cluster ID)
   → [LLM Narrative Layer] →
Narrated JE Record (+ explanation text)
   → [Export] →
Excel Workbook + Summary Memo + JSON export
```

---

## 3. Input Specification

### 3.1 Accepted File Formats
- CSV (UTF-8, comma-delimited, header row required)
- XLSX (single sheet, header row required)
- Direct ERP pull (future): each ERP connector must produce the same normalized schema in Section 4 before entering the rule engine — no ERP-specific logic downstream of ingestion.

### 3.2 Required Fields (raw client export → must be mappable to these)

| Field | Type | Description | Required | Validation |
|---|---|---|---|---|
| je_id | string | Unique journal entry identifier | Yes | Non-null, unique per period |
| line_id | string | Line-level identifier within the JE | Yes | Non-null |
| posting_date | date (YYYY-MM-DD) | Date entry was posted to GL | Yes | Valid date within period under test |
| posting_time | time (HH:MM:SS) | Time entry was posted | No (flag as data gap if absent) | Valid time if present |
| preparer_id | string | User ID/name who prepared the entry | Yes | Non-null |
| approver_id | string | User ID/name who approved the entry | No (flag if required-but-blank per client control matrix) | — |
| account_code | string | GL account number | Yes | Must exist in client chart of accounts |
| debit_amount | decimal | Debit amount (0 if credit line) | Yes | ≥ 0 |
| credit_amount | decimal | Credit amount (0 if debit line) | Yes | ≥ 0 |
| currency | string (ISO 4217) | Transaction currency | Yes | Valid ISO code |
| description | string | Line memo/description | No | — |
| entry_type | enum | manual / system / recurring / intercompany | Yes | Must map to one of the four |
| source_module | string | Originating module (AP, AR, Payroll, Manual JE, etc.) | No | — |
| period | string (YYYY-MM) | Fiscal period the entry is posted to | Yes | Must match a period in the engagement scope |

### 3.3 Optional / Enrichment Fields (improve rule accuracy, not required to run)

| Field | Type | Used by |
|---|---|---|
| approval_limit_table | reference table | R08 |
| preparer_role | string | R11(b) |
| chart_of_accounts_effective_date | date | R06 grace-period exception |
| fiscal_calendar | reference table | R05 (non-calendar year-ends) |
| entity_id | string | multi-entity segregation of all rules |

### 3.4 Column Mapping Configuration (JSON)
Maps a client's raw export column names to the standard schema above. One
config per client/ERP combination, reusable across periods.

```json
{
  "client_id": "string",
  "erp_system": "SAP | Oracle | NetSuite | Dynamics365 | SageIntacct | QuickBooks | Xero | Other",
  "field_mapping": {
    "je_id": "Document Number",
    "line_id": "Line Item",
    "posting_date": "Posting Date",
    "posting_time": "Entry Time",
    "preparer_id": "Created By",
    "approver_id": "Approved By",
    "account_code": "GL Account",
    "debit_amount": "Debit Amt",
    "credit_amount": "Credit Amt",
    "currency": "Currency Code",
    "description": "Text",
    "entry_type": "Doc Type",
    "source_module": "Module",
    "period": "Fiscal Period"
  },
  "entry_type_value_map": {
    "manual": ["JE", "Manual"],
    "system": ["SYS", "Auto"],
    "recurring": ["REC"],
    "intercompany": ["IC"]
  },
  "date_format": "MM/DD/YYYY",
  "time_format": "HH:mm:ss",
  "timezone": "America/Edmonton"
}
```

### 3.5 Sample Input Row (post-mapping)
```
je_id: JE-100234 | line_id: 1 | posting_date: 2026-12-29 | posting_time: 22:14:07
preparer_id: jsmith | approver_id: jsmith | account_code: 6100-00
debit_amount: 48000.00 | credit_amount: 0.00 | currency: CAD
description: "adjustment" | entry_type: manual | source_module: Manual JE
period: 2026-12
```
(This row would trigger R03 round-dollar, R04 after-hours, R05 period-end,
R07 same preparer/approver, and R10 generic description — a good worked
example for test fixtures.)

---

## 4. Normalized JE Record Schema (internal, post-validation)

```json
{
  "je_id": "string",
  "line_id": "string",
  "entity_id": "string | null",
  "posting_date": "ISO 8601 date",
  "posting_time": "ISO 8601 time | null",
  "time_data_available": "boolean",
  "preparer_id": "string",
  "approver_id": "string | null",
  "account_code": "string",
  "debit_amount": "decimal",
  "credit_amount": "decimal",
  "amount": "decimal (signed: debit positive, credit negative, for rule convenience)",
  "currency": "string",
  "description": "string | null",
  "entry_type": "manual | system | recurring | intercompany",
  "source_module": "string | null",
  "period": "string YYYY-MM",
  "validation_flags": ["string"]
}
```
`validation_flags` carries Stage 2 issues (e.g., `"imbalanced_entry"`,
`"missing_approver"`, `"duplicate_je_id"`) forward — these are audit-relevant
findings in their own right, not just cleaning artifacts to discard.

---

## 5. Configuration Parameters (defaults; all overridable per engagement)

| Parameter | Default | Rule(s) affected |
|---|---|---|
| benford_significance_level | 0.05 | R01, R02 |
| benford_min_population | 300 | R01, R02 |
| round_dollar_floor | 10000 | R03 |
| round_dollar_zero_count | 3 | R03 |
| materiality_linkage_pct | 5% of performance materiality | R03 |
| business_hours_start | 07:00 | R04 |
| business_hours_end | 19:00 | R04 |
| period_end_window_days | 3 | R05 |
| account_pair_lookback_months | 12 | R06 |
| account_pair_min_occurrences | 3 | R06 |
| just_under_threshold_pct | 5% | R08 |
| reversal_window_days | 5 | R09 |
| description_repeat_threshold | 10 | R10 |
| preparer_zscore_threshold | 2.5 | R11 |
| manual_in_automated_account_pct | 95% | R12 |
| review_population_pct | top 5% by score | Stage 4 |
| severity_high_score_floor | 8 | Stage 4 |
| severity_medium_score_floor | 4 | Stage 4 |

---

## 6. Rule Evaluation Output Schema (per JE record)

```json
{
  "je_id": "string",
  "line_id": "string",
  "rules_triggered": [
    {
      "rule_id": "R03",
      "rule_name": "Round-Dollar Entry",
      "triggered": true,
      "weight": 2,
      "trigger_values": { "amount": 48000.00, "zero_count": 3 },
      "standard_reference": "ISA 240.A47"
    }
  ],
  "data_quality_flags": ["missing_posting_time"]
}
```

---

## 7. Scored JE Record Schema (post Stage 4)

```json
{
  "je_id": "string",
  "line_id": "string",
  "risk_score": "integer",
  "severity_band": "High | Medium | Low",
  "percentile_rank": "float (0-100)",
  "cluster_id": "string | null",
  "cluster_reason": "string | null (e.g. 'same preparer + same week')",
  "selected_for_review": "boolean"
}
```

---

## 8. LLM Narrative Layer Contract

**Input to LLM (per flagged entry):**
```json
{
  "je_id": "string",
  "normalized_record": { "...": "as Section 4" },
  "rules_triggered": [ "...": "as Section 6" ],
  "risk_score": "integer",
  "severity_band": "string",
  "cluster_context": "string | null",
  "population_baseline": {
    "preparer_normal_volume": "integer",
    "account_pair_normal_frequency": "integer"
  }
}
```

**Output from LLM (per flagged entry):**
```json
{
  "je_id": "string",
  "narrative": "string — must cite rule_id(s) and specific data values only",
  "recommended_next_step": "string — testing action only, never an audit conclusion"
}
```

**Population-level narrative output (one per run):**
```json
{
  "population_size": "integer",
  "population_value": "decimal",
  "count_reviewed": "integer",
  "exception_rate_pct": "float",
  "dominant_patterns": ["string"],
  "data_completeness_notes": ["string — e.g. 'posting time unavailable for 100% of entries; R04 suppressed'"],
  "summary_narrative": "string"
}
```

Validation on every LLM output before it's accepted downstream: reject
and regenerate if the narrative contains a rule_id not present in the
input, or contains any of the disallowed terms from Skill Spec §8.

---

## 9. Final Deliverable Schemas

### 9.1 Excel Workbook — Sheet Structure

**Sheet 1: Flagged JEs**
| Column | Source |
|---|---|
| JE_ID, Line_ID | Normalized record |
| Date, Time | Normalized record (Time = "N/A" if unavailable) |
| Preparer, Approver | Normalized record |
| Account | Normalized record |
| Amount, Currency | Normalized record |
| Description | Normalized record |
| Entry_Type | Normalized record |
| Risk_Score | Scored record |
| Severity_Band | Scored record |
| Rules_Triggered | Comma-joined rule names from Rule Evaluation record |
| Narrative_Explanation | LLM output |
| Recommended_Next_Step | LLM output |

**Sheet 2: Population Summary** — population size/value, count and % reviewed, exception rate, data-completeness notes, Benford chart data (first-digit observed vs. expected frequency table).

**Sheet 3: Rule Configuration Used** — every parameter from Section 5 as actually run, so the engagement file shows exactly what was tested.

**Sheet 4: Methodology & Standards Mapping** — static content from Skill Spec §2, for peer review.

### 9.2 Summary Memo — Required Fields
Client name, entity/period scope, population size ($ and #), testing
approach description, materiality basis used, methodology version
(Skill Spec §11), number/value of exceptions by severity band,
categorized findings narrative, recommended follow-up procedures,
data-completeness caveats, preparer/reviewer sign-off lines.

### 9.3 JSON Export (for dashboard/API consumers)
```json
{
  "engagement_id": "string",
  "methodology_version": "string",
  "run_timestamp": "ISO 8601 datetime",
  "population_summary": { "...": "as Section 8 population-level output" },
  "flagged_entries": [ "...": "merged Scored + Narrated records" ]
}
```

---

## 10. Error & Exception Handling

### 10.1 Data Validation Error Schema
```json
{
  "error_code": "string",
  "severity": "blocking | warning",
  "je_id": "string | null",
  "message": "string",
  "field": "string | null"
}
```

### 10.2 Status/Error Codes

| Code | Severity | Meaning |
|---|---|---|
| E001 | blocking | Required field missing from mapped file |
| E002 | warning | Entry imbalanced (debit ≠ credit) |
| E003 | warning | Duplicate JE ID detected |
| E004 | warning | Posting time unavailable — R04 suppressed for this run |
| E005 | warning | Population below Benford minimum — R01/R02 suppressed |
| E006 | blocking | Column mapping config references a column not found in source file |
| E007 | warning | Approval-limit table not supplied — R08 suppressed |
| E008 | warning | Preparer role reference not supplied — R11(b) suppressed |

A **blocking** error halts the run and returns to the mapping step.
A **warning** allows the run to proceed but must appear in the
Population Summary's data-completeness notes — never silently dropped.

---

## 11. Versioning & Backward Compatibility
- This IO spec is versioned independently of the Skill Spec's rule catalog version, but every export (Section 9.3) must record both version numbers.
- Additive changes (new optional field, new rule) are non-breaking. Changing a required field's type or removing a field is breaking and requires a major version bump plus a migration note for any client already running the tool.

---

### 11.1 Version 1.1 (2026-11-04), non-breaking
- **New optional normalized fields**: `document_reference` (supporting-document reference; aliases include Supporting_Doc_Ref, Doc_Ref, Invoice_Number, Attachment_Ref) and `counterparty` (aliases include Counterparty, Trading_Partner). Absent columns stay absent. They are never defaulted to blank, so the rules that need them (R14, R13 name matching) can report NOT PERFORMED instead of treating every entry as blank.
- **JE header additions** (Stage 3, internal): `account_codes` (every account the JE touches), `document_reference`, and `counterparty` (each the first non-blank value across the JE's lines).
- **New rules** R13–R15 (Skill Spec Section 6) and their configuration keys (`related_party_*`, `large_entry_no_doc_threshold`, `restricted_account*`, `authorised_role_keywords`, `rule_weights.R13`–`R15`).
- **New warning code** `RULE_NOT_PERFORMED`: one per rule that could not run, with the reason. It is disclosed in the Population Summary alongside the validation warnings.

---

## 12. Addendum: Flexible Input via Auto-Mapping (non-breaking)

Section 3.4's mapping config is **optional guidance, not a strict
requirement**, as of this addendum. This section changes nothing about
Section 4 (the normalized schema every downstream stage consumes) or
Section 9 (the deliverable schemas) — it only changes how flexibly Section
3's raw input can be coerced into Section 4. Existing fully-explicit
mapping configs continue to work exactly as before (verified by regression
test against the validation workbook — see README "Verification").

**What auto-mapping covers:**
- **Header aliasing**: any standard field not named in an explicit mapping
  is matched against a header-alias table (`src/audit_suite/je_testing/ingestion.py`,
  `COLUMN_ALIASES`) — e.g. a raw column called "DR" or "Debit" or
  "Debit_USD" all resolve to `debit_amount` without a config entry.
- **Signed net-amount fallback**: if no separate debit/credit columns
  resolve, a single signed amount column (alias: "amount", "net_amount",
  "transaction_amount", etc.) is split into `debit_amount`/`credit_amount`
  by sign. Convention (`debit_positive` vs `credit_positive`) is
  configurable via `net_amount_sign_convention` in the mapping config;
  defaults to `debit_positive`.
- **Optional-field defaults**: `line_id` (synthesized from row order per
  `je_id` if absent), `currency` (defaults to `"UNK"` or a configured
  `default_currency`), `period` (derived as calendar `YYYY-MM` from
  `posting_date` if absent), and `entity_id` (defaults to a single
  constant `"DEFAULT-ENTITY"` if the source has no entity/company-code
  column at all) are all synthesized rather than causing a blocking
  failure when genuinely absent from the source.
- **Reference-sheet auto-detection**: `Entity_Structure`, `Chart_of_Accounts`,
  `Approval_Limits`, `Preparer_Roster`, `Fiscal_Calendar`, and
  `Holiday_Calendar` are matched by sheet-name alias if not named
  explicitly in the mapping config's `reference_data`.
- **Header-row detection**: for XLSX input, the first ~10 rows are scanned
  for the row that best matches known header aliases, so a title/logo row
  above the real header doesn't break ingestion.

**What is still required, with no possible default:** `je_id`,
`posting_date`, `preparer_id`, `account_code`, and (in some derivable
form) debit/credit amounts. A file missing any of these blocks with error
E001, listing every available raw column so the fix is obvious.

**Full transparency, every run.** Nothing above is silent. Every
auto-detected field, every derived value, and every default applied is
recorded in a `MappingReport` and written to `column_mapping_used.json` in
the output directory by `main.py`. Treat an unexpected entry in that file
as the first thing to check if a new client's results look wrong —
auto-detection guessing incorrectly is far more likely than a rule-logic
bug once a client's mapping has been verified once.

