# Audit Prep Agent — Input / Output Specification

## Conventions
- File formats: .xlsx (primary tabular output), .csv accepted for tabular inputs, .pdf for unstructured/scanned inputs, .md for the engagement config (or .yaml/.json equivalent).
- **Required** = pipeline halts (fail-closed) for that module if missing/invalid. **Optional** = module degrades gracefully, logs the gap, and surfaces it in the PBC Tracker.
- All monetary fields: decimal, minimum 2 dp, single currency per file (see multi-currency note at the end).
- All date fields: ISO 8601 (YYYY-MM-DD).
- All ID fields: must be stable and unique within their source system — this is the traceability key referenced throughout.

---

## SECTION A — INPUTS

### A1. GL Trial Balance
**Required.** One row per GL account, as of period-end.

| Field | Type | Required | Description |
|---|---|---|---|
| account_number | string | Y | GL account number, source-system native |
| account_name | string | Y | GL account description |
| account_type | enum | Y | Asset / Liability / Equity / Revenue / Expense |
| workpaper_index | string | N | Lead-schedule index letter (A–Q); auto-assigned from account_type + name if blank, human-confirmable |
| ending_balance | decimal | Y | Period-end balance, functional currency |
| prior_period_balance | decimal | N | For roll-forward/variance; sourced from A5 if absent here |
| currency | string (ISO 4217) | Y | Functional currency of this balance |
| entity_id | string | N | Required if multi-entity; single-entity assumed if absent |

### A2. GL Detail (Transaction-Level)
**Required.** Every posted transaction for the period.

| Field | Type | Required | Description |
|---|---|---|---|
| entry_id | string | Y | Unique, stable JE/transaction ID — the traceability key for every downstream output |
| account_number | string | Y | Must match an A1 account_number |
| posting_date | date | Y | |
| effective_date | date | N | If different from posting_date (backdated entries — a JE-testing risk signal) |
| amount | decimal | Y | Signed, or paired with debit_credit — declare convention in A9 |
| debit_credit | enum | Y (if amount unsigned) | D / C |
| description | string | N | Absence is itself a JE-testing risk flag |
| prepared_by | string | Y | User ID — cross-referenced against A7 for role/authority checks |
| approved_by | string | N | Required for entries above the engagement's manual-JE threshold |
| source_module | string | N | AP / AR / Payroll / Manual-Topside — manual/top-side entries get elevated JE-testing scrutiny |
| supporting_doc_ref | string | N | Link/reference to underlying support, if any |

### A3. Sub-Ledger Detail (AP / AR / Fixed Assets / Payroll)
Optional per sub-ledger, but **at least one must be present for Module 4 (Reconciliation) to run on that account.**

| Field | Type | Required | Description |
|---|---|---|---|
| sub_ledger_type | enum | Y | AP / AR / FixedAssets / Payroll |
| item_id | string | Y | Invoice #, asset tag, employee ID, etc. |
| gl_account_number | string | Y | Control account this item rolls up to — must match A1 |
| amount | decimal | Y | |
| transaction_date | date | Y | |
| counterparty | string | N | Vendor / customer / employee name |
| status | string | N | Open / paid / cleared / depreciated, etc. |

### A4. PBC Request List
Required for Module 2. Free-text or the auditor's own template — LLM-assisted parsing expected.

| Field | Type | Required | Description |
|---|---|---|---|
| raw_text | string | Y | The auditor's request list as provided, any format |
| engagement_id | string | Y | Ties to A9 |

### A5. Prior-Year Workpapers / Schedules
Optional but strongly recommended for roll-forward continuity.

| Field | Type | Required | Description |
|---|---|---|---|
| account_number | string | Y | |
| prior_period_ending_balance | decimal | Y | |
| prior_period_narrative | string | N | Prior-year variance explanation, for comparability |

### A6. Bank Statements / Confirmation Responses
Optional; required if Module 7 is in scope for the engagement. PDF/scanned image accepted — LLM-assisted extraction.

| Field | Type | Required | Description |
|---|---|---|---|
| document_type | enum | Y | BankStatement / ARConfirmation / APConfirmation |
| counterparty | string | Y | |
| stated_balance | decimal | Y | Balance per the document |
| as_of_date | date | Y | |
| response_type | enum | N | Positive / Negative (confirmations only) |
| confirmation_protocol | string | N | Standard form used, where the jurisdiction has one (e.g., UK bank confirmation certificate, India's RBI-aligned format) — informs how extraction parses the document |

### A7. Access / Activity Log
Optional but required for Module 5's role-based JE risk scoring and for Module 8 in full.

| Field | Type | Required | Description |
|---|---|---|---|
| user_id | string | Y | Must match A2's prepared_by / approved_by |
| role | string | Y | e.g., AP Clerk, Controller, CFO |
| permission_scope | string | N | What this role is authorized to do (vendor edit, JE post, payment release) — feeds SoD conflict detection |
| action_log | table | N | Timestamped record of actual actions taken, if available (vs. just role definition) |

### A8. Org Chart / DOA Matrix / Contracts
Optional context input for Module 8 and for Module 9 narrative grounding. No fixed schema — parsed as supporting context.

### A9. Engagement Configuration
**Required.** One record per engagement; every module reads from this.

| Field | Type | Required | Description |
|---|---|---|---|
| engagement_id | string | Y | |
| client_name | string | Y | |
| jurisdiction_country | string (ISO 3166-1 alpha-2) | Y | Country of the operating entity being audited — drives which local standards variant and regulator apply |
| fiscal_period_start / fiscal_period_end | date | Y | |
| comparative_period | enum | N | PriorYear / Budget / Both |
| standards_framework | enum | Y | ISA / ISA-National-Variant / US-GAAS / US-PCAOB / Other (specify) |
| local_standards_variant | string | N | Required if standards_framework = ISA-National-Variant — e.g. "ISA (UK)", "CAS" (Canada), "ASA" (Australia), "SA" (India) |
| accounting_framework | enum | Y | IFRS / IFRS-for-SMEs / US-GAAP / Local-GAAP (specify) |
| overall_materiality | decimal | Y | |
| performance_materiality | decimal | Y | |
| clearly_trivial_threshold | decimal | Y | |
| confidence_level | decimal | Y | e.g., 0.95 |
| expected_error_rate | decimal | N | For sample-size calculation |
| functional_currency | string (ISO 4217) | Y | |
| workpaper_index_scheme | enum | N | Standard (A–Q, default) / FirmCustom (requires a mapping table) |
| amount_sign_convention | enum | Y | Signed / DebitCreditPair — how A2.amount is interpreted |

---

## SECTION B — OUTPUTS

### B1. PBC Status Tracker (.xlsx)
| Column | Description |
|---|---|
| pbc_item_id | |
| description | Parsed from A4 |
| workpaper_index | Cross-ref to related schedule |
| status | Outstanding / In Progress / Provided / N/A |
| fulfilling_artifact | Link to the output file/tab that satisfies this item, where auto-fulfilled |
| owner | |
| due_date | |

### B2. Lead Schedules & Roll-Forwards (.xlsx, one tab per index letter)
| Column | Description |
|---|---|
| account_number / account_name | |
| beginning_balance | |
| period_activity (subtotaled by category) | |
| ending_balance | Must equal A1's ending_balance — tie-out check embedded on the schedule |
| prior_period_comparative | |
| variance_amount / variance_percent | In functional currency |
| tie_out_status | PASS/FAIL flag, visible on the schedule itself |

### B3. Reconciliation Packages (.xlsx, one per sub-ledger)
| Column | Description |
|---|---|
| gl_control_balance | From A1 |
| sub_ledger_sum | From A3 |
| unreconciled_difference | Never silently netted to zero |
| reconciling_items (detail table) | item_id, amount, age_days, category (timing / error / unrecorded) |

### B4. JE Testing Exception Report (.xlsx)
| Column | Description |
|---|---|
| entry_id | Traces to A2 |
| rules_triggered | Every Module 5 rule this entry hit, listed explicitly |
| risk_score | Count/weight of rules triggered — transparent, not a black-box score |
| prepared_by / approved_by | |
| disposition | Open / Cleared / Escalated — for reviewer sign-off |

### B5. Sample Selection Listing (.xlsx)
| Column | Description |
|---|---|
| population | Account/schedule sampled from |
| method | MUS / Classical Variables / Attribute / Judgmental |
| parameters | Tolerable misstatement, confidence level, expected error — full formula inputs shown |
| sample_size | |
| selected_items | item_id, amount, selection_interval (if MUS) |
| selection_seed | For reperformance |

### B6. SoD / Control Conflict Report (.xlsx)
| Column | Description |
|---|---|
| user_id | |
| conflicting_duties | e.g., "Vendor edit + Payment release" |
| conflict_type | From the standard SoD conflict matrix (vendor / approval / payment / reconciliation) |
| evidence_ref | Link to A7 activity log rows |
| compensating_control_noted | Y/N + description, for small-team engagements |

### B7. Variance Narrative Memo (.docx or .xlsx)
| Column | Description |
|---|---|
| account_number | |
| variance_amount / variance_percent | In functional currency |
| draft_narrative | LLM-drafted, labeled "draft — requires preparer review" |
| preparer_sign_off | Blank field for human completion |

### B8. Audit Evidence Binder (folder/zip)
```
/Audit_Binder_<engagement_id>/
  00_Run_Manifest.md
  01_PBC_Tracker.xlsx
  A_Cash/
  B_AR/
  ...(per workpaper_index)...
  Q_Commitments_Contingencies/
```
Each index folder contains that area's lead schedule, reconciliation, samples, and confirmations together.

### B9. Run Manifest (.md, auto-generated)
| Section | Description |
|---|---|
| inputs_used | Every input file (name, hash, row count) |
| config_applied | Every A9 parameter used for this run |
| processing_timestamps | Per module |
| traceability_index | output file/cell → source entry_id(s) |

This manifest is itself audit evidence of the agent's own work and should be the first thing a reviewer opens.

---

## Notes
- **Jurisdiction fields (`jurisdiction_country`, `standards_framework`, `local_standards_variant`, `accounting_framework`) drive terminology and citations throughout every output.** None of the schemas above assume a US entity — confirm the specific local variant/regulator with local counsel or the firm's methodology group for each country of operation.
- **Multi-currency engagements:** A1/A2 currency fields must be consistent per file; cross-currency consolidation is out of v1 scope per the agreed Audit Prep Agent scope — flag as a phase-2 item if the client is multi-entity/multi-currency.
- Every schema above is a v1 baseline; firm-specific PBC templates and workpaper conventions will require the mapping/override layers noted in Module 1 and A9 of the companion skill-and-workflow spec.
