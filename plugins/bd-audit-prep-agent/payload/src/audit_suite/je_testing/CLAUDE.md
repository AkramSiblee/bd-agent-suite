# Project Context for Claude Code

This is the **JE Testing & Anomaly Screener** — an audit automation tool
that tests journal entry populations for fraud-risk/management-override
characteristics per ISA 240 / AU-C 240 / PCAOB AS 2401.

## Read these before making changes

1. `docs/je_testing/Skill-Workflow-Spec.md` — the audit methodology. Every rule's
   logic, threshold, and standard reference lives here. If you're asked to
   add, change, or tune a rule, this document is the source of truth —
   update it alongside the code, not after.
2. `docs/je_testing/IO-Spec.md` — the exact data contracts between pipeline stages.
   Schema changes must stay backward-compatible per IO Spec Section 11, or
   be called out explicitly as a breaking change.
3. `README.md` — setup, run commands, project structure.

## Non-negotiable design constraints

- **Stages 1-4 (ingestion → validation → rule engine → scoring) are pure,
  deterministic Python. No LLM calls anywhere in that path.** This is what
  makes the tool's output defensible to a peer reviewer — reproducible
  byte-for-byte given the same input and config.
- **The OpenAI call in `src/audit_suite/je_testing/narrative.py` only explains findings the
  deterministic layer already produced.** It must never originate a risk
  score, allege fraud, or make a materiality/audit-opinion judgment. See
  Skill Spec Section 8 for the exact guardrail language and IO Spec
  Section 8 for the enforced input/output JSON contract. If you touch the
  narrative prompt, re-read both sections first.
- **Every rule is its own module under `src/audit_suite/je_testing/rules/`.** `src/audit_suite/je_testing/rule_engine.py`
  only orchestrates — it should never contain rule logic itself. If you're
  adding rule R13+, add a new module under `src/audit_suite/je_testing/rules/`, register it in
  `rule_engine.RULE_REGISTRY`, and document it in the Skill Spec's Rule
  Catalog (Section 6) with the same fields every existing rule has: logic,
  default threshold, configurable parameters, weight, standard reference,
  false-positive drivers.
- **Config, not code, for thresholds.** Every numeric threshold or weight
  lives in `src/audit_suite/je_testing/default_config.yaml`, matching IO Spec Section 5. Don't
  hardcode a threshold inside a `src/audit_suite/je_testing/rules/` module.
- **Input is flexible; output is not.** `src/audit_suite/je_testing/ingestion.py` auto-detects
  headers, derives debit/credit from a signed amount column, and defaults
  several optional fields — see IO Spec Section 12. That flexibility ends
  at the normalized schema boundary (IO Spec Section 4): validation, rule
  engine, scoring, and export never change based on how the input arrived.
  If you're tempted to special-case a new client's format anywhere past
  `src/audit_suite/je_testing/ingestion.py`, that's a sign the fix belongs in the alias table or
  a new adapter step instead.

## Validating changes

`<engagement>/Input/07_JE_Testing/JE_Testing_Agent_Validation_File.xlsx` is a synthetic
test population with a graded `Answer_Key` tab (41 documented scenarios,
including deliberate "trap" cases that should NOT fire). After any change
to rule logic, run:

```bash
python -m audit_suite.je_testing.main --input <engagement>/Input/07_JE_Testing/JE_Testing_Agent_Validation_File.xlsx \
  --sheet GL_Journal_Entries --mapping <engagement>/Working/07_JE_Testing/column_mapping.json \
  --config src/audit_suite/je_testing/default_config.yaml --output-dir <engagement>/Output/07_JE_Testing/ --working-dir <engagement>/Working/07_JE_Testing/ --skip-narrative

python -m audit_suite.je_testing.score_against_answer_key \
  --flagged <engagement>/Working/07_JE_Testing/flagged_entries.json \
  --answer-key tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx
```

A regression here (a previously-correct case now failing, or a trap case
now firing) is a signal to stop and reconsider the change, not to update
the answer key to match — the answer key encodes the audit methodology's
expected behavior, not the code's current behavior.

## Known gaps intentionally left for iteration

See the "Known Limitations" section of `README.md` — in particular, R06
and R11(a) use the loaded file itself as their historical baseline rather
than a persisted store. Don't silently "fix" this by hardcoding the
validation file's stats; flag it as a real architectural gap if asked to
productionize.

## In the Audit Prep Agent (merged 2026-11-04)

- The original `skills/` folder of rule modules is now `src/audit_suite/je_testing/rules/`. It was renamed so it isn't confused with Claude Code skills. The other modules import as `audit_suite.je_testing.*`. Data, config and samples live in `workspaces/je_testing/`.
- **R13–R15 were ported** from the suite's audit-prep JE module (related party, large entry without document reference, restricted account by unauthorised role), so this engine covers every rule that module had. Spec: Skill Spec Section 6, IO Spec Section 11.1. Tests: `tests/je_testing/test_ported_rules.py`. R13 is off until the engagement configures its related-party list.
- **Disclosure fix:** rule-level `data_completeness_notes` (including the Benford population-size suppression) used to be dropped from the deliverables. `main` now discloses each one as a `RULE_NOT_PERFORMED` warning. The validation file's answer-key score is unchanged by the port and the fix (verified with a diff of `score_against_answer_key` output).
- **Not the binder's system of record (user decision, 2026-11-04).** The binder's built-in JE testing (`audit_prep/je_testing.py`) stays the system of record, and the suite does NOT delegate JE testing here. Measured on the audit-prep sample GL via `adapters/audit_prep_gl.py`, this engine:
  - flagged all 447 entries, because R06 fires on every entry when the extract has no contra legs;
  - rated the 12 legitimate recurring entries High;
  - selected 2 of 18 planted anomalies for review;
  - suppressed R04 entirely, because the extract has no posting times.

  The root causes are the sample's single-sided, timeless extract. Fixing them means:
  - weekend/holiday checks without times;
  - recurring/allow-listed exemptions across R03/R05/R11;
  - R06 skipped when there is no contra leg;
  - `misc`-style descriptions in R10.

  Then re-measure and ask the user before enabling delegation. Don't switch delegation on quietly.
- The narrative layer (OpenAI) is opt-in from the suite (`je_testing.narrative: true`). The suite always runs `--skip-narrative` by default.

## 2026-11-05: answer-key score 100% / 100%, Word report, template

- **Routine intercompany exemption** on R03 and R06 (`routine_intercompany_keywords` / `routine_intercompany_exempt_rules`,
  Skill Spec Section 6): an entry touching an account named "intercompany" in the chart of accounts is a routine
  funding leg, not a round-sum or novel-pair anomaly. Fixes traps SEED_IC_ENT01/02. Intercompany scrutiny stays
  with R13 once related-party accounts are configured.
- **Scorer**: answer-key rows that say an entry "WILL still show up ... via R07" (the Apex grace-period traps) pass
  when the entry is flagged by those rules only. Before, they were counted as false positives although the engine
  behaved exactly as the key describes. Validation file now: TP 34, FP 0, FN 0, TN 4.
- **No sample data in the product defaults**: `known_sod_limitation_entities` was `["ENT-03"]` (the sample's Apex
  entity) in `default_config.yaml`, which would have softened R07 for any client using that code. It is `[]`; the
  sample's value lives in `sample_engagement/Working/07_JE_Testing/engagement_config.yaml` (auto-detected, copied
  by `init --with-samples`).
- **Word report**: the suite runs `generate_docx_summary` after the screen, writing
  `Output/07_JE_Testing/JE_Testing_Summary_Report.docx` (population, selections, results by rule, patterns, tests
  not performed, next steps, basis with the knowledge-register date, sign-off).
- **Blank template**: `templates/07_JE_Testing/JE_Testing_Input_Template.xlsx` (`build_input_template.py`).
- The binder-sample measurement above (2 of 18 anomalies on the single-sided audit-prep GL) has NOT been redone;
  delegation stays off.
