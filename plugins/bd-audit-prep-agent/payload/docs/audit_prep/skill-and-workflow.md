# Audit Prep Agent — Skill & Workflow Specification

## Purpose & Positioning

- Standalone agent producing external financial statement audit-readiness deliverables for interim and year-end fieldwork.
- Complements, but does not depend on, the AP Automation Agent and FP&A suite already built in this project; accepts generic ERP exports so it works for clients without those agents deployed.
- Target user: experienced finance/accounting professionals and the external audit team reviewing their work — every output must withstand line-by-line scrutiny from a senior auditor or reviewing partner.
- Design bar: same as the rest of this build — enterprise-grade, globally applicable, real-world data volumes and messiness, not a simplified demo.
- **Scoped for any jurisdiction from day one** — auditing standard, accounting framework, and local regulator are engagement-level configuration, never hard-coded to one country.

## Standards Basis (configurable, not hard-coded — global by default)

Two independent config axes determine which rules and terminology apply, both set at the engagement level (see IO-spec, Engagement Configuration) and never assumed:

**1. Auditing standards framework** — governs procedures (JE testing, sampling, confirmations, materiality):

| Framework | Governs | Key sections referenced by this agent |
|---|---|---|
| **ISA (IAASB)** — global default | International audits; the baseline adopted, often with local endorsement amendments, in 130+ countries | ISA 240 (fraud/JE testing), ISA 320 (materiality), ISA 330 (further procedures), ISA 505 (confirmations), ISA 530 (sampling) |
| National ISA-converged variants | e.g., ISA (UK) [FRC], Canadian Auditing Standards (CAS), Australian Auditing Standards (ASA), Standards on Auditing (SA) in India | Same numbering/logic as ISA, with local endorsement amendments — the agent references the base ISA section and flags where a national variant adds a local requirement |
| AICPA GAAS (AU-C) | US nonpublic company audits | AU-C 240, AU-C 320, AU-C 330, AU-C 505, AU-C 530 |
| PCAOB AS | US public company audits | AS 2401, AS 2105, AS 2301, AS 2310, AS 2315 |

**2. Accounting (financial reporting) framework** — governs account classification, statement terminology, and what "the numbers" mean:

| Framework | Typical use |
|---|---|
| **IFRS (incl. IFRS for SMEs)** — global default | Required or permitted in 140+ countries |
| US GAAP | US entities |
| Local GAAP | Where a jurisdiction retains its own domestic standard (e.g., UK FRS 102 for non-IFRS entities, Ind AS in India) |

- The underlying procedural *logic* (which JE patterns are risky, how sample sizes scale with risk, what a materiality-based variance threshold means) is standards-convergent and nearly identical across all of the above — only citations, a handful of procedural specifics (e.g., PCAOB's stricter documentation requirements), and account/statement terminology (e.g., IFRS's "Statement of Financial Position" vs. the more generic "Balance Sheet") change per framework.
- The workpaper index, module logic, and output schemas below are written framework-agnostically; the standards table above is what a given engagement's outputs *cite*, not what the engine hard-codes.

## Architecture Principles

1. **Deterministic core, narrow LLM use.** Tie-out math, roll-forward arithmetic, sampling calculations, and JE anomaly rules run as deterministic code with zero LLM calls at runtime — same rationale as the AP Agent (cost, reliability, reproducibility, and because an auditor testing this agent's output will re-derive the numbers by hand). LLM calls are scoped to: (a) drafting variance narratives for human review, (b) parsing unstructured documents (bank confirmation letters, PBC list text) into structured data, (c) normalizing inconsistent ERP export layouts during intake.
2. **Full traceability.** Every number in every output ties back to a source system row via a stable transaction/GL-entry ID. This is the first thing an experienced reviewer checks — a schedule that can't be traced to source is worthless as audit evidence.
3. **Fail-closed on data quality.** If the TB doesn't tie to the sum of GL detail, or a required field is missing/unparseable, the pipeline halts that module and reports the discrepancy — it never silently proceeds on incomplete data (same principle as the AP Agent's fail-closed sanctions screening).
4. **Jurisdiction and materiality as config, not code.** Standards framework, materiality thresholds, sampling risk parameters, and fiscal calendar are all engagement-level inputs, resolved at runtime — never hard-coded defaults.
5. **Modular, independently testable.** Each module below is a separate, independently runnable unit with its own test suite and deliberate-anomaly test fixtures, matching this project's established build pattern.
6. **Iterative, phased delivery.** Each phase produces something runnable before the next layer is added (see Phased Build Plan).

## Workpaper Indexing Convention

Audit workpapers are conventionally organized under an alphabetic lead-schedule index so any reviewer can navigate a binder without a legend. The agent adopts this as its default output structure (overridable per engagement, since some firms use their own scheme):

| Index | Area |
|---|---|
| A | Cash & cash equivalents |
| B | Accounts receivable / allowance for doubtful accounts |
| C | Inventory |
| D | Prepaid expenses & other current assets |
| E | Property, plant & equipment / depreciation |
| F | Intangibles & other long-term assets |
| G | Accounts payable & accrued liabilities |
| H | Accrued payroll & benefits |
| I | Debt / notes payable / leases |
| J | Equity |
| K | Revenue |
| L | Cost of goods sold |
| M | Operating expenses |
| N | Other income & expense |
| O | Income taxes |
| P | Related-party transactions |
| Q | Commitments, contingencies & subsequent events |

Every lead schedule, reconciliation, and sample selection output is tagged with its index letter so the Audit Evidence Binder (Module 10) assembles in standard order.

## Materiality & Sampling Parameters (engagement-level config)

Governed by ISA 320 / AU-C 320 / AS 2105 (materiality in planning and performing an audit) — logic is standards-convergent worldwide. Set once per engagement, consumed by every module — never inferred by the agent:

- **Overall (planning) materiality**
- **Performance materiality** (typically 50–75% of overall materiality)
- **Clearly trivial threshold** (commonly ~5% of overall materiality — individually immaterial differences below this are not accumulated)
- **Tolerable misstatement per account/schedule**
- **Confidence level / risk of incorrect acceptance** (e.g., 95%, 90%)
- **Expected error rate** (for sample size calculation)
- **Fiscal period and comparative period(s)** for the engagement

## End-to-End Pipeline

```
Engagement Config + Raw Data
        |
        v
[1] Intake & Normalization  --> normalized TB, GL detail, sub-ledger tables
        |
        +--> [2] PBC Tracker  ------------------> PBC Status Tracker
        |
        +--> [3] Lead Schedules & Roll-Forwards -> Lead Schedules (by index letter)
        |              |
        |              v
        +--> [4] Reconciliation Engine ---------> Reconciliation Packages
        |
        +--> [5] JE Testing --------------------> JE Exception Report
        |
        +--> [6] Sample Selection --------------> Sample Selection Listing
        |              |
        |              v
        +--> [7] Confirmation Tracking ---------> Confirmation Status Report
        |
        +--> [8] Control Evidence Packager -----> SoD/Control Conflict Report
        |
        +--> [9] Variance Narrative Generator --> Variance Memo (draft)
        |
        v
[10] Audit Evidence Binder Assembler --> Indexed binder (all of the above, cross-referenced)
        |
        v
   Run Manifest (processing log, traceability index)
```

Modules 2–9 can run in parallel once Module 1 completes; Module 10 is the final aggregation step.

## Module Specifications

### Module 1 — Intake & Normalization
- **Purpose:** ingest TB/GL/sub-ledger exports in whatever layout the client's ERP produces and normalize to the agent's internal schema.
- **Processing:** column-mapping engine (header fuzzy-match + user-confirmable mapping table, not a fixed schema); data-type coercion and validation; TB-to-GL-detail tie-out check (sum of GL detail by account must equal TB balance — halt and report if not, per fail-closed principle).
- **Output:** normalized internal tables + a mapping log documenting how source columns were interpreted (itself part of the audit trail).
- **Edge cases to test:** multi-currency TBs, accounts with mid-year number changes, GL detail missing for zero-activity accounts, duplicate account numbers across entities.

### Module 2 — PBC Tracker
- **Purpose:** ingest the auditor's PBC request list (free-text or templated) and track fulfillment status per item.
- **Processing:** LLM-assisted parsing of the auditor's PBC list into structured line items (since every firm's template differs); maps each item to an owner, due date, and — where possible — an automatically-generated output from another module (e.g., "AR aging" auto-links to Module 3's B-index schedule).
- **Output:** PBC Status Tracker (Outstanding / In Progress / Provided / N/A, with links to the fulfilling artifact).

### Module 3 — Lead Schedules & Roll-Forwards
- **Purpose:** produce the standard audit lead schedule per account/index letter: beginning balance + activity = ending balance, tied to the TB.
- **Processing:** deterministic roll-forward math from GL detail; prior-year comparative pulled from Module 1's prior-year input; variance (amount and %) computed vs. prior period and vs. budget where available, in the engagement's functional currency.
- **Output:** one lead schedule per index letter, each tying to the TB to the cent.
- **Edge cases:** accounts with reclassifications mid-year, restated prior-year balances, accounts that didn't exist in the prior period.

### Module 4 — Reconciliation Engine
- **Purpose:** tie sub-ledger detail (AP, AR, fixed assets, payroll) to the GL control account; age and itemize reconciling differences.
- **Processing:** sub-ledger sum vs. GL balance; unreconciled items bucketed by age and root-cause category (timing, error, unrecorded).
- **Output:** reconciliation package per sub-ledger with an explicit "unreconciled difference" figure — never silently netted to zero.

### Module 5 — JE Testing
- **Purpose:** apply AU-C 240 / AS 2401 / ISA 240 fraud-risk criteria to the full GL detail population and flag entries warranting further audit attention.
- **Risk criteria (deterministic rules, each independently toggleable and threshold-configurable):**
  - Entries posted to unusual, rarely-used, or unrelated account combinations
  - Entries made by users outside their normal posting pattern or role (cross-referenced against the access/activity log)
  - Entries posted at period-end, after the close date, or as top-side/manual adjusting entries
  - Round-dollar or suspiciously patterned amounts
  - Entries lacking a description/memo, or with generic boilerplate descriptions
  - Entries to intercompany or related-party accounts
  - Entries posted on weekends, holidays, or outside normal business hours
  - Entries above a configurable dollar threshold with no linked supporting document reference
- **Output:** JE Exception Report — every flagged entry with the specific rule(s) triggered, so the reviewing auditor can assess rather than just accept/reject a black-box score.
- **Edge cases:** legitimate recurring top-side entries (e.g., standard accruals) that would otherwise false-positive — support a documented allow-list with justification, itself logged.

### Module 6 — Sample Selection
- **Purpose:** generate defensible samples for substantive testing per AU-C 530 / AS 2315 / ISA 530.
- **Methods supported (selectable per population/account):**
  - **Monetary Unit Sampling (MUS/PPS)** — for populations where overstatement is the primary risk (AR, inventory, revenue); sample size driven by tolerable misstatement, expected misstatement, and confidence level.
  - **Classical variables sampling** — where both over- and understatement risk exist.
  - **Attribute sampling** — for tests of controls (e.g., approval-control operating effectiveness), using tolerable deviation rate, expected deviation rate, and confidence level against standard AICPA sample-size tables.
  - **Haphazard/judgmental selection** — for small populations or nonstatistical approaches, with documented selection rationale (never "random" without a seed/method recorded).
- **Output:** Sample Selection Listing — items selected, method used, parameters (with the formula/table reference), and a re-derivable selection log (same seed -> same sample, for reperformance).

### Module 7 — Confirmation Tracking
- **Purpose:** track external confirmation requests and responses per AU-C 505 / AS 2310 / ISA 505.
- **Processing:** classifies each confirmation as positive or negative per engagement instruction; ingests scanned/PDF responses (LLM-assisted extraction) and flags: no response received (positive confirms require alternative procedures), amount disagreements, and non-responses on negative confirms of individually significant balances (a control gap the auditor must address).
- **Regional note:** standardized confirmation forms vary by market — e.g., the UK's bank confirmation certificate format agreed between UK Finance and the accounting bodies, India's RBI-aligned bank confirmation format, versus ad hoc/firm-drafted letters common elsewhere. Extraction logic should not assume one fixed layout.
- **Output:** Confirmation Status Report with exception detail.

### Module 8 — Control Evidence Packager
- **Purpose:** assemble control-testing evidence — SoD matrix results, approval-authority logs, access-change logs — into an audit-ready package.
- **Processing:** accepts a generic activity/access-log format; if the client happens to be running the AP Automation Agent, its Activity Log satisfies this input directly, but the module makes no assumption of that dependency.
- **Framework reference:** SoD/control logic is benchmarked against COSO, used internationally as the control-framework reference regardless of which local statute — SOX (US), J-SOX (Japan), UK Corporate Governance Code, or none — actually drives the requirement in a given jurisdiction.
- **Output:** SoD/Control Conflict Report, cross-referenced to Module 6's attribute-sampling results where controls testing (not just design walkthrough) was performed.

### Module 9 — Variance Narrative Generator
- **Purpose:** draft human-reviewable fluctuation explanations for account balances that moved beyond a materiality-linked threshold vs. prior period/budget.
- **Processing:** deterministic threshold flagging (which accounts need a narrative) feeds an LLM drafting step; the LLM is never the source of the underlying numbers, only the prose explaining them, and every draft is explicitly labeled **"draft — requires preparer review and sign-off."**
- **Output:** Variance Narrative Memo, one entry per flagged account, with the underlying amount and % variance shown alongside the draft narrative, in functional currency.

### Module 10 — Audit Evidence Binder Assembler
- **Purpose:** final aggregation — assembles every module's output into a single indexed binder mirroring the workpaper index (A, B, C…), with a table of contents and cross-references between related schedules (e.g., B-index AR lead schedule links to its Module 6 sample and Module 7 confirmations).
- **Output:** indexed binder (folder or zip) + a **Run Manifest** documenting every input file used, every config parameter applied, processing timestamps, and a full traceability index (which source rows fed which output cells) — itself an audit trail of the agent's own work product, since the agent's output will itself be subject to review.

## Claude Code Subagent Structure

Mirrors the AP Agent's `.claude/agents/` pattern — one domain-specific subagent per module family, not a single monolithic agent:

- `intake-normalization-agent`
- `pbc-tracker-agent`
- `lead-schedule-agent`
- `reconciliation-agent`
- `je-testing-agent`
- `sampling-agent`
- `confirmation-tracking-agent`
- `control-evidence-agent`
- `variance-narrative-agent`
- `binder-assembly-agent`

## Testing & Validation Strategy

- Unit tests per module, following the AP Agent's precedent of catching real bugs through line-by-line output verification rather than trusting summary counts.
- Deliberate-anomaly test dataset required before any module is considered done: TB that doesn't tie, JE entries hitting every Module 5 risk rule, a sample population sized to force edge-case sample-size calculations, at least one non-responding positive confirmation, at least one SoD conflict.
- Reperformance test: given the same inputs and config, every deterministic module must produce byte-identical output on a second run (no non-determinism in "audit evidence").

## Phased Build Plan

**Stage 1 — Foundation:** Module 1 (Intake & Normalization) + Module 3 (Lead Schedules) + Module 4 (Reconciliation Engine). Nothing else can be validated without these three working first.

**Stage 2 — Substantive testing core:** Module 5 (JE Testing) + Module 6 (Sample Selection) + Module 7 (Confirmation Tracking).

**Stage 3 — Controls & synthesis:** Module 2 (PBC Tracker) + Module 8 (Control Evidence Packager) + Module 9 (Variance Narrative) + Module 10 (Binder Assembler).

## Caveats

- **Every standards citation and terminology mapping above is jurisdiction-dependent** and should be confirmed against the current edition applicable in the engagement's country. IFAC/IAASB issues ISA as the international baseline, but local regulators (FRC in the UK, AUASB in Australia, ICAI in India, CPAB/CPA Canada, AICPA/PCAOB in the US, and equivalents elsewhere) issue the operative local standard, and endorsement amendments differ by country even where the base ISA text is adopted.
- Sample-size formulas and standard-table values (AICPA tables in the US, or the IAASB/ISA-aligned equivalents used elsewhere) must be validated against the current edition of the applicable sampling guide or the firm's own methodology before being locked into code — these are periodically revised and differ by standard-setter.
- JE-testing risk criteria above are drawn from ISA 240/AU-C 240/AS 2401 common practice, which is largely convergent internationally; a specific engagement may layer on firm-specific, industry-specific, or local-regulator rules (e.g., revenue recognition-specific JE patterns for software companies) — the rule set should be extensible, not closed.
- This agent produces audit-**prep** evidence for the client/preparer side; it does not substitute for the external auditor's own risk assessment, professional judgment, or opinion formation.
