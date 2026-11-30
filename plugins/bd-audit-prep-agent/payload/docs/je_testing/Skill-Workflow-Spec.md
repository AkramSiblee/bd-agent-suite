---
name: je-testing-anomaly-screener
description: >
  Detects journal entries carrying fraud-risk / management-override characteristics
  per ISA 240 (International) and AU-C 240 / PCAOB AS 2401 (US) by combining
  deterministic statistical/rule-based testing with an LLM narrative layer.
  Use for GL journal entry testing during audit fieldwork — never for
  making the audit judgment call itself.
version: 1.0
owner: [Your Firm/Product Name]
standard_reference: ISA 240, ISA 500, ISA 520, AU-C 240, PCAOB AS 2401
last_updated: 2026-09-10
---

# JE Testing & Anomaly Screener — Skill & Workflow Specification

## 1. Purpose & Scope

This document is the methodology backbone for the JE Testing & Anomaly Screener.
It defines *what the agent does, why, and under what audit-standard authority* —
independent of any specific codebase. Engineering should build to this spec;
the IO Spec (companion document) defines the exact technical contracts.

**In scope:** testing the full population (or a defined stratum) of journal
entries and other adjustments for characteristics associated with management
override of controls, per the required procedure in ISA 240.32 / AU-C 240.32.

**Out of scope:** this tool does not test controls design/operation, does not
substitute for substantive testing of account balances, and does not make
materiality or fraud-risk-response judgments. It surfaces evidence; the
auditor exercises judgment.

**Non-negotiable design principle:** every claim in the tool's output must be
traceable to a deterministic rule and the underlying data. The LLM layer
explains findings — it never generates a finding on its own.

---

## 2. Audit Standards Mapping

| Standard | Requirement | How this tool satisfies it |
|---|---|---|
| ISA 240.32 / AU-C 240.32 | Test journal entries and other adjustments for evidence of management override of controls | Full rule catalog (Section 6) |
| ISA 240.A47 | Consider unusual timing, preparers with unusual authority, round numbers | Rules R03, R04, R11 |
| ISA 520 / AU-C 520 | Analytical procedures, including digit-frequency analysis | Rules R01, R02 (Benford's Law) |
| ISA 230 / AU-C 230 | Audit documentation sufficient for an experienced auditor with no prior connection | Deliverables (Section 5.6) and Methodology Memo |
| PCAOB AS 2401.62–.65 (issuers) | Same override-testing requirement, PCAOB language | Same rule catalog; memo uses PCAOB terminology when configured for issuer clients |

---

## 3. Terminology

- **Population**: the full set of GL journal entries for the period under test (or a defined stratum, e.g. manual entries only, or entries above a de minimis floor).
- **Flag**: a Boolean trigger from a single deterministic rule.
- **Risk Score**: the weighted sum of all triggered flags for one entry.
- **Severity Band**: High / Medium / Low, derived from the Risk Score distribution.
- **False positive**: an entry flagged by the engine that, on review, has an innocuous explanation. Tracked to tune thresholds — see Section 10.
- **Management override risk**: the specific fraud risk this testing targets — someone with authority bypassing normal controls to post an entry.

---

## 4. Workflow Overview

```
[1] Data Ingestion
     ↓
[2] Data Validation & Cleaning
     ↓
[3] Deterministic Rule Engine  ← pure code, no LLM, fully deterministic
     ↓
[4] Composite Risk Scoring & Clustering
     ↓
[5] LLM Narrative Layer        ← explains findings, does not create them
     ↓
[6] Deliverables (workpaper file + memo)
```

Everything upstream of Stage 5 must be reproducible byte-for-byte on
re-run with the same input and config — this is what makes the tool
defensible to a peer reviewer or regulator.

---

## 5. Stage-by-Stage Specification

### 5.1 Data Ingestion
- Accepts GL detail export (CSV/XLSX) or direct ERP pull.
- Each supported ERP (SAP, Oracle, NetSuite, Dynamics 365, Sage Intacct, QuickBooks, Xero) gets its own field-mapping template, since native export structures differ.
- A **column-mapping step** normalizes any client file to the standard schema (defined in the IO Spec) without bespoke code per engagement.
- Auditor confirms the mapping before the run proceeds — this is a manual checkpoint, not automated, because a wrong mapping silently invalidates every downstream result.

### 5.2 Data Validation & Cleaning
- Debits = credits per entry — imbalance is an immediate flag and may indicate a broken export, not a real anomaly.
- Completeness check on required fields (Section 3 of IO Spec).
- **Data-gap flag**: if posting *time* is unavailable from the source system (common — many ERPs export date only), the tool must disclose this explicitly in the deliverable rather than silently skipping Rule R04. A testing tool that quietly weakens itself is worse than one that discloses its limits.
- Deduplication check on JE ID.
- Currency/date-format normalization.

### 5.3 Deterministic Rule Engine
Pure statistical/rule-based logic — see full catalog in Section 6. No LLM
involvement at this stage. Each rule outputs a Boolean flag, a severity
weight, and the specific data values that triggered it (needed for the
narrative layer and for audit documentation).

### 5.4 Composite Risk Scoring & Clustering
- Risk Score per entry = Σ(weight × flag) across all triggered rules.
- Population is ranked by Risk Score; auditor reviews the top N or top X% (configurable — see IO Spec), not the full population. This is the actual time-saving mechanism.
- **Clustering**: group flagged entries by shared attributes (same preparer, same account pair, same week) so the auditor sees *patterns* — a single preparer with 40 flagged entries in the last week of the period is a materially different finding than 40 unrelated one-offs, even at the same aggregate score.

### 5.5 LLM Narrative Layer
- Input: one flagged entry + the specific rules it triggered + the raw data values + relevant population-level context (e.g., "this preparer's normal posting pattern").
- Output: plain-English explanation of *why* this was flagged, referencing only what the deterministic layer already found.
- Guardrails (see Section 8) — the LLM must not: assign a risk score, decide materiality, allege fraud, or introduce any fact not present in the input data.
- A second LLM pass produces the population-level summary narrative (Section 5.6).

### 5.6 Deliverables & Output
Full schema in the IO Spec. At the methodology level, the deliverable set is:
1. **Flagged-JE workpaper** (Excel) — ready to drop into the audit file.
2. **Population Summary** — testing scope, coverage, exception rate.
3. **Methodology & Standards Mapping sheet** — static reference tying every rule to its ISA/AU-C/PCAOB citation, for peer review defense.
4. **One-page memo** — drafted in audit-file language, human-edited before filing.

---

## 6. Rule Catalog

Each rule below follows the same structure: logic, default threshold,
configurable parameters, severity weight (1–5), standard reference, and
known false-positive drivers. Weights and thresholds are starting points —
firms should calibrate per Section 10.

### R01 — Benford's Law: First-Digit Deviation
- **Logic**: Chi-square goodness-of-fit test comparing the observed first-digit distribution of entry amounts against Benford's expected distribution.
- **Default threshold**: chi-square p-value < 0.05 flags the *population* as warranting attention; individual entries in over-represented digit buckets are flagged at entry level.
- **Configurable**: significance level, minimum population size to run the test (Benford's Law is unreliable below ~300 entries).
- **Weight**: 3
- **Reference**: ISA 520 / ISA 240.A47
- **False-positive drivers**: naturally structured pricing (e.g., a client whose invoices are always round numbers by design), small populations.

### R02 — Benford's Law: First-Two-Digit Deviation
- **Logic**: Same test, more granular (00–99 buckets) — catches manipulation that survives first-digit testing.
- **Default threshold**: p-value < 0.05.
- **Weight**: 3
- **Reference**: ISA 520
- **False-positive drivers**: same as R01, amplified by smaller bucket sizes needing larger populations for reliability.

### R03 — Round-Dollar Entries
- **Logic**: Amount ends in 3+ zeros AND exceeds a materiality-linked floor.
- **Default threshold**: ≥ $10,000 (or local currency equivalent) ending in 000, or ≥ 5% of performance materiality, whichever is lower.
- **Configurable**: floor amount, zero-count, materiality linkage on/off.
- **Weight**: 2
- **Reference**: ISA 240.A47
- **False-positive drivers**: legitimate round-number transactions (e.g., intercompany funding, standard accruals).
- **Routine intercompany exemption (v1.2)**: entries touching an account whose chart-of-accounts name contains a
  `routine_intercompany_keywords` word (default "intercompany") are not tested by R03 when R03 is listed in
  `routine_intercompany_exempt_rules`. Intercompany scrutiny is R13's role once related-party accounts are configured.

### R04 — Weekend / After-Hours Posting
- **Logic**: Posting timestamp falls outside configured business hours or on a non-business day.
- **Default threshold**: outside 7am–7pm local, or Sat/Sun.
- **Configurable**: business-hours window, timezone, client-specific holiday calendar.
- **Weight**: 3
- **Reference**: ISA 240.A47
- **False-positive drivers**: legitimate shift work, month-end close teams working weekends, batch/system-generated entries misclassified as manual, global entities across time zones.
- **Dependency**: the after-hours test requires posting time — see data-gap flag in Section 5.2. Without posting
  times (E004) only the after-hours part is suppressed and disclosed; the weekend and statutory-holiday tests
  still run on the posting date (the jurisdiction's weekend, e.g. Friday–Saturday in Bangladesh, and its holiday
  calendar).

### R05 — Period-End Clustering
- **Logic**: Entry posted within the last N business days of the reporting period AND flagged by at least one other rule.
- **Default threshold**: last 3 business days.
- **Configurable**: window length.
- **Weight**: 2 (standalone) / +2 bonus if combined with another flag
- **Reference**: ISA 240.A47 (unusual timing)
- **False-positive drivers**: normal close-process adjusting entries.

### R06 — Unusual Account Pair
- **Logic**: Debit/credit account combination not observed (or observed <X times) in the trailing 12 months of history for this client.
- **Default threshold**: fewer than 3 occurrences in trailing 12 months.
- **Configurable**: lookback window, occurrence floor.
- **Weight**: 3
- **Reference**: ISA 240.A47
- **False-positive drivers**: new account structure, first year of a new business line, chart-of-accounts restructuring — requires a recency exception rule (Section 9).
- **Not applicable**: an entry without both a debit and a credit account (a single-sided GL extract) has no pair
  to judge and is skipped; the extract is disclosed as unbalanced (E002).
- **Routine intercompany exemption (v1.2)**: as R03 -- a once-a-period intercompany funding pair is routine for a
  group, and the in-file baseline (no persisted 12-month history yet) would otherwise call it novel.

### R07 — Segregation of Duties Violation
- **Logic**: Preparer and approver are the same user ID, or approver field is blank on an entry requiring approval.
  If no entry in the population carries an approver (the field was not exported), the blank-approver test is a
  disclosed data gap (approval evidence comes from the access log / SoD review), not a finding on every entry;
  the same-person test still runs.
- **Default threshold**: any occurrence.
- **Weight**: 5 (highest — direct control bypass)
- **Reference**: ISA 240.32, ISA 315 (control environment)
- **False-positive drivers**: small-client environments with genuine lack of segregation (a known, documented limitation rather than an anomaly — should be cross-referenced to the risk assessment, not re-flagged as new).

### R08 — Just-Under-Threshold Amount
- **Logic**: Amount falls within X% below a known approval limit from the client's control matrix.
- **Default threshold**: within 5% below the limit.
- **Configurable**: proximity band, requires client approval-limit table as an input.
- **Weight**: 4
- **Reference**: ISA 240.A47
- **False-positive drivers**: requires accurate client control-matrix input; stale limits produce noise.

### R09 — Reversal Pattern
- **Logic**: Entry reversed (same amount, opposite direction, same accounts) within a short window.
- **Default threshold**: reversed within 5 business days.
- **Configurable**: window length.
- **Weight**: 2
- **Reference**: ISA 240.A47
- **False-positive drivers**: legitimate correcting entries — very common, expect a high false-positive rate on this rule alone; it's most useful as a *combination* signal with other flags.

### R10 — Description Quality
- **Logic**: Description field is blank, matches a generic term list ("adjustment," "correction," "misc," "n/a"), or is repeated verbatim across an unusual number of unrelated entries.
- **Default threshold**: blank, generic-term match, or >10 verbatim repeats.
- **Configurable**: generic-term list (localize per language/jurisdiction), repeat threshold.
- **Weight**: 2
- **Reference**: ISA 230 (documentation quality as a control indicator)
- **False-positive drivers**: system-generated entries with templated descriptions by design.

### R11 — Preparer Concentration / Outside Normal Role
- **Logic**: (a) entry volume or value for a preparer is a statistical outlier (z-score) vs. that preparer's own history, or (b) preparer's role/department is not typically associated with journal entry posting (e.g., a sales executive posting to the GL).
- **Default threshold**: z-score > 2.5 for (a); role list mismatch for (b) — requires a client org/role reference as input.
- **Weight**: 4
- **Reference**: ISA 240.A47 (individuals with unusual authority)
- **False-positive drivers**: role changes, temporary coverage during staff turnover.

### R12 — Manual Entry in a Predominantly Automated Account
- **Logic**: Account normally receives >X% of postings via system-generated/automated source; this entry is manual.
- **Default threshold**: account is >95% automated historically, this entry is manual.
- **Configurable**: automation-rate threshold.
- **Weight**: 3
- **Reference**: ISA 240.A47
- **False-positive drivers**: legitimate manual corrections to automated sub-ledgers.

### R13 — Related-Party / Intercompany Entry *(v1.1, ported from the suite's audit-prep JE module)*
- **Logic**: The entry posts to a configured related-party/intercompany account, names a party on the engagement's related-party list (counterparty field or description), or its description contains a configured related-party phrase.
- **Default threshold**: none. **Off until configured.** With no accounts, names or keywords configured, the rule reports NOT PERFORMED. Routine intercompany funding is an expected pairing for many groups (see the validation file's SEED_IC traps), so keyword matching is not defaulted.
- **Configurable**: `related_party_accounts`, `related_party_names`, `related_party_keywords`.
- **Weight**: 3
- **Reference**: ISA 550.A42 / ISA 240.A47
- **False-positive drivers**: routine intercompany recharges and funding legs; descriptions that mention a related party only in passing.

### R14 — Large Entry Without Supporting-Document Reference *(v1.1, ported)*
- **Logic**: Absolute JE amount ≥ threshold and the supporting-document reference is blank.
- **Default threshold**: 50,000 (set per engagement, typically by reference to performance materiality).
- **Configurable**: `large_entry_no_doc_threshold`.
- **Data required**: the optional `document_reference` field (IO Spec Section 4, v1.1). If the export has no such column at all, the rule reports NOT PERFORMED, because a missing column is not evidence that entries are unsupported.
- **Weight**: 3
- **Reference**: ISA 240.A44 / AS 2401.61
- **False-positive drivers**: ERPs that store attachments outside the GL; accruals supported by a schedule rather than a document number.

### R15 — Restricted Account Posted by Unauthorised Role *(v1.1, ported)*
- **Logic**: The entry touches an account that only authorised roles may post to (configured codes, or Chart_of_Accounts categories such as Contra-Asset), and the preparer's Preparer_Roster role matches none of the authorised role keywords. A preparer missing from the roster is flagged as "not on roster". Distinct from R11(b): R11(b) asks whether a person posts journals at all, R15 whether their role may post to *this* account.
- **Default threshold**: categories `Contra-Asset`, `Equity`; authorised roles controller, CFO, accountant.
- **Configurable**: `restricted_accounts`, `restricted_account_categories`, `authorised_role_keywords`.
- **Data required**: Preparer_Roster (Preparer_ID, Role). Without it the rule reports NOT PERFORMED.
- **Weight**: 4
- **Reference**: ISA 240.A44 / AS 2401.61
- **False-positive drivers**: outdated rosters; delegated authority during absences.

**Disclosure of rules that cannot run (v1.1).** Every rule that cannot run because a column, reference table or configuration value is missing, or because the population is too small (R01/R02), records why. `main` discloses each reason as a `RULE_NOT_PERFORMED` warning in the Population Summary. Before v1.1 these rule-level notes were dropped from the deliverables.

---

## 7. Scoring Methodology
- Composite Risk Score = Σ(rule weight) for every rule triggered on that entry, with the R05 period-end bonus applied where relevant.
- Population is percentile-ranked by score.
- Default review cutoff: top 5% of population by score, or all entries above a fixed score floor (configurable) — whichever produces the larger review set, subject to a firm-set cap on review hours.
- Severity bands (default, tune per Section 10):
  - **High**: score ≥ 8, or any R07 (segregation) hit regardless of aggregate score
  - **Medium**: score 4–7
  - **Low**: score 1–3

## 8. LLM Narrative Guardrails
The narrative layer is a bounded explanation function, not a reasoning
agent. Hard constraints for the prompt/output contract:
1. Every sentence in the narrative must cite a specific rule ID and the underlying data value.
2. The narrative must never use the words "fraud," "fraudulent," or "override" to characterize an entry — those are audit conclusions, not tool outputs. Use "meets the criteria for [rule name]" instead.
3. The narrative must never recommend an audit opinion or materiality conclusion — only a next testing step ("obtain supporting documentation," "corroborate with preparer").
4. If the LLM has no rule-based basis for a statement, it must omit the statement rather than infer one.
5. Full input/output contract is defined in the IO Spec, Section 8.

## 9. Known Limitations & Edge Cases
- **New/restructured chart of accounts**: R06 needs a grace-period exception for entities that recently changed account structure — otherwise every legitimate new pairing false-flags in year one.
- **Missing timestamp data**: disclose, don't silently degrade (Section 5.2).
- **Small populations**: Benford's Law (R01/R02) is statistically unreliable below ~300 entries — the tool must suppress these rules and disclose the suppression rather than report a misleading result.
- **Multi-entity / multi-currency clients**: rules must run per-entity, not on a blended population, or account-pair and preparer baselines become meaningless.
- **Non-calendar fiscal years / 52-53 week years**: period-end window logic (R05) must key off the client's actual fiscal calendar, not calendar month-end.
- **Known segregation-of-duties limitations** (small clients): should be flagged once and cross-referenced to the risk assessment, not repeatedly re-surfaced as if new each period.

## 10. QA & Validation Protocol
Before this tool is sold or relied upon in a real engagement:
1. Run against ACFE occupational fraud case datasets (or synthetic GL data with seeded anomalies of known type/location) — confirm known issues are caught.
2. Run against a real (anonymized) client file; have an actual audit manager/partner review the flagged list and record a false-positive rate.
3. Target false-positive rate: no single rule should drive >40% of the review population, or the threshold needs recalibration for that rule.
4. Where feasible, benchmark output against ACL/IDEA results on the same file to support an equivalence claim in sales conversations.
5. Recalibrate thresholds per client/industry where the standard defaults produce an unworkable review volume — document the recalibration rationale in the engagement file.

## 11. Change Control & Versioning
- Any change to a rule's logic, threshold, or weight is a **methodology change** and requires sign-off before use on a live engagement — this is testing relied upon for a required audit procedure, not a convenience feature.
- Version this document and the rule catalog together; every deliverable should record which methodology version produced it.

## 12. Glossary
- **Management override of controls**: a person with sufficient authority overriding controls that would otherwise prevent or detect a misstatement.
- **De minimis floor**: minimum dollar amount below which entries are excluded from testing.
- **Stratum**: a defined subset of the population (e.g., manual entries only) selected for testing rather than the full population.
