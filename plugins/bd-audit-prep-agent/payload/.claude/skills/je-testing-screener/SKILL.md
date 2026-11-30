---
name: je-testing-screener
description: Configures, runs and explains the suite's 15-rule journal-entry screen (ISA 240 / AS 2401 management-override testing). Use for "run JE testing on <GL export>", "set up JE testing for <client>", "why was this entry flagged", "tune the JE rules", or when the suite reports je_testing BLOCKED. The binder's built-in JE testing remains the system of record; this is the deeper screen alongside it. Not for adding or changing rule code (see src/audit_suite/je_testing/CLAUDE.md).
---

# JE testing & anomaly screener

Read `src/audit_suite/je_testing/CLAUDE.md` first. The rule catalogue is in `docs/je_testing/Skill-Workflow-Spec.md` Section 6 and `docs/je_testing/Rule-Reference-Guide.md`. The data contract is `docs/je_testing/IO-Spec.md`.

**Its place in the suite:** this module does **not** replace the binder's JE testing (user decision, 2026-11-04). It works best on **double-entry, time-stamped** GL exports. On a single-sided or time-less extract it over-flags: R06 fires on every entry, and R04 switches off. Say so whenever that is the input.

## Knowledge base (read before any judgment)

1. Read the engagement's jurisdiction and frameworks from `Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx`
   (Country, Auditing standards, Local standards name, Accounting framework). If they are missing, ask the user
   before starting. Then read `knowledge/REGISTER.md` (the rows for that jurisdiction, then the international rows), `knowledge/07_JE_Testing.md` and any documents in `knowledge/firm/`.
2. Where they disagree with your general knowledge, follow them: they record the edition and effective date
   in force, checked against official sources. Firm methodology overrides both.
3. Choose the standard edition from the period under audit (e.g. ISA 240 (Revised) applies to periods beginning
   on/after 15 Dec 2026), and name it, with its effective date, in the deliverable's basis section.
4. State in the deliverable which register date you relied on ("Knowledge register reviewed 2026-11-04").
   If a standard you rely on is marked **Unverified** or **Changing**, or the register is past its "Next review
   due" date, say so in the deliverable. Don't guess, and suggest `/update-knowledge`.
5. Never invent methodology the register marks **Firm input needed** (materiality %, sample sizes, rating
   scales). Ask the user, or label the value plainly as an assumption to be replaced.

## Set up a client

Everything goes in `<engagement>/Input/07_JE_Testing/`. Results appear in `<engagement>/Output/07_JE_Testing/`.

1. **GL export:** put exactly one GL export (.xlsx/.csv) in the folder. Ingestion auto-detects common headers. If a required field can't be resolved, the run stops with E001 and lists the columns. Then add `column_mapping.json` to `<engagement>/Working/07_JE_Testing/` (copy the sample's; it's picked up automatically), and map the optional `document_reference` / `counterparty` columns if the export has them.
2. **Reference sheets** (same workbook, matched by sheet name): Chart_of_Accounts, Preparer_Roster (Preparer_ID, Role, Normally_Posts_JEs), Approval_Limits, Entity_Structure, Fiscal_Calendar, Holiday_Calendar. A missing sheet doesn't fail the run. The rules that need it disclose RULE_NOT_PERFORMED.
3. **Engagement settings:** `engagement_config.yaml` in `<engagement>/Working/07_JE_Testing/` (picked up automatically; never in Input, which holds only client documents), with only what differs from the shipped `src/audit_suite/je_testing/default_config.yaml`. The merged file used by the run is written to `Working/07_JE_Testing/config_used.yaml`. **Ask the user** for every value below; they are engagement judgments:
   - `performance_materiality`, `period_end_dates` (the client's real fiscal calendar).
   - R13 `related_party_accounts` / `related_party_names` (from the ISA 550 related-party list). R13 is off until these are set.
   - R14 `large_entry_no_doc_threshold`.
   - R15 `restricted_accounts` / `restricted_account_categories`, `authorised_role_keywords`.
   - `known_sod_limitation_entities` (only documented, risk-assessed limitations).
4. **`suite.yaml`:** usually nothing to set. Set `sheet:` if the workbook has several sheets and the GL isn't the first one. Set `input:` if the folder holds more than one export.
   ```yaml
   je_testing:
     source: file          # or audit_prep_gl: screen the binder's GL (Input/08) - only sensible if it is double-entry
     sheet: <GL sheet>
   ```
5. Run `audit-suite run --home <engagement> --modules je_testing`.

## Explain the results

Open `<engagement>/Output/07_JE_Testing/flagged_jes_workpaper.xlsx` (and `Working/07_JE_Testing/flagged_entries.json`).

- **Score = the sum of the triggered rules' weights.** It is transparent, not a probability. Explain an entry by listing its rules and each rule's trigger values.
- **Start with Population_Summary:** every `RULE_NOT_PERFORMED` and data-quality warning. A rule that didn't run is a coverage gap to report, not a clean result.
- `Selected_For_Review` is the review population (top % / score floor in config). It is a selection, not a finding.
- **Never** call an entry fraudulent, an error, or a misstatement. It "exhibits characteristics the rule targets" and "requires inquiry and supporting evidence."
- The narrative layer (`narrative: true`) calls an external LLM and is not reproducible. It is off by default. Only enable it if the user asks, and say that it explains findings but never creates them.

## Tuning

If a rule over-fires on legitimate patterns (recurring entries, a new entity's pairings), change **config**, never code: thresholds, `entry_type_value_map`, grace periods, excluded entry types. Record the reason in the overlay file as a comment. Re-run, and compare `flagged_entries.json` before and after.
