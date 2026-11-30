# CLAUDE.md — Audit Prep Agent

This file is read automatically by Claude Code when this project is open. It's the
fastest way to get oriented — read this before making changes.

## What this is

A deterministic pipeline that turns a client's raw GL/TB/sub-ledger exports into
external-financial-statement audit-readiness workpapers: lead schedules,
reconciliations, a JE-testing exception report, sample selections, confirmation
tracking, SoD conflict detection, variance narratives, and an indexed evidence
binder. Full design spec: `docs/audit_prep/skill-and-workflow.md` and `docs/audit_prep/io-spec.md` if
present in this repo, or ask for them — they were the source document this
codebase was built from.

**Status: all 10 modules built and tested (201 passing tests).** This is a working
v1, not a skeleton — run it (see Quickstart) before assuming something needs
building from scratch.

## Architecture principles (do not violate these without a good reason)

1. **Deterministic core, narrow LLM use.** Every module except the three
   explicitly marked LLM-extension-points (`pbc_tracker.RegexPBCParser` →
   alternative `PBCParser` implementations, `confirmations.extract_confirmation_from_document`,
   `variance_narrative.LLMNarrativeDrafter`) is pure, seeded, reproducible Python
   with zero API calls. Keep it that way — the numeric/rule-based logic in this
   codebase is meant to be reperformable by a human with a calculator, which is
   the whole point for audit evidence.
2. **Fail-closed, not fail-silent.** Module 1's tie-out check halts the pipeline
   by default on any discrepancy (see `intake.py`, `pipeline.py`'s
   `--continue-on-tie-out-failure` flag). Don't "fix" a failing check by loosening
   a tolerance or catching-and-ignoring an exception — investigate the underlying
   data first.
3. **Every flag names its reason.** JE Testing, SoD conflicts, confirmation
   exceptions — none of them produce an opaque score. If you add detection logic
   anywhere in this codebase, it must say *why* it fired, in plain language a
   non-technical reviewer can read.
4. **Config-driven, not hard-coded.** Materiality, sampling parameters, JE-testing
   thresholds, the confirmation significance threshold — all engagement-specific
   values live in the engagement's settings file — `data/<engagement>/engagement_config.yaml`
   or its Excel equivalent `Engagement_Settings.xlsx` (see `engagement_settings.py`;
   both load to an identical `EngagementConfig`) — never as a literal in module code.
   A new setting must be added to `engagement_settings.SETTINGS` as well as the YAML loader. A new engagement should mean a new config + data folder, not a
   code change.
5. **Reproducible.** Every sampling call takes an explicit seed. Same inputs, same
   config, same seed → byte-identical output, checked by
   `tests/audit_prep/test_pipeline.py::test_pipeline_is_reproducible`.

## Quickstart

```bash
pip install -e ".[all,dev]"   # from the suite root
pytest tests/audit_prep -v                          # 201 tests, should all pass
python -m audit_suite.audit_prep.pipeline --data-dir sample_engagement/Input/08_Audit_Prep_Binder/ --out <engagement>/Output/08_Audit_Prep_Binder/binder.xlsx
# ^ this halts by default: the sample data has one deliberate tie-out break (G710)
python -m audit_suite.audit_prep.pipeline --data-dir sample_engagement/Input/08_Audit_Prep_Binder/ --out <engagement>/Output/08_Audit_Prep_Binder/binder.xlsx --continue-on-tie-out-failure
# ^ produces the full 24-tab binder
```

## Repo map

```
src/audit_suite/audit_prep/
  models.py              shared dataclasses (Account, GLEntry, SubledgerItem, ...)
  io_utils.py             loaders for every A1-A9 input
  intake.py                Module 1 — tie-out check
  lead_schedules.py        Module 3
  reconciliation.py        Module 4
  je_testing.py             Module 5 — the 8 fraud-risk rules
  sampling.py               Module 6 — MUS/attribute/judgmental
  confirmations.py          Module 7
  pbc_tracker.py            Module 2
  control_evidence.py       Module 8 — SoD
  variance_narrative.py     Module 9
  binder_assembler.py       Module 10 + Run Manifest
  engagement_settings.py    Excel alternative to engagement_config.yaml
  pipeline.py                orchestrator / CLI entry point
tests/                     one file per module, plus test_pipeline.py (integration)
sample_engagement/Input/08_Audit_Prep_Binder/    a fully synthetic, internally-consistent test engagement
                            (Meridian Industrial Group plc, UK/IFRS/ISA-UK) with
                            28 documented, deliberately planted anomalies -- see
                            docs/audit_prep/sample_answer_key_README_Test_Scenarios.md in that folder for the answer key
.claude/agents/            one subagent per module -- Claude Code should route to
                            these automatically based on which file you're touching
```

## Before you change a module

1. Read that module's docstring and its subagent file in `.claude/agents/`.
2. Run its test file. All 196 tests should pass on a clean checkout — if they
   don't, that's the first thing to fix, not a pre-existing condition to work
   around.
3. docs/audit_prep/sample_answer_key_README_Test_Scenarios.md` is the ground-truth answer
   key for every planted anomaly. If you change detection logic, re-check
   coverage against it, not just against whichever tests happen to already exist.

## Known gaps (the honest list, not aspirational)

- Sample-size formulas in `sampling.py` are documented simplifications of the
  real AICPA tables — see that module's docstring and the skill-and-workflow
  spec's Caveats. Replace before relying on them for a real sample size.
- No inventory sub-ledger yet (Module 4 covers AP/AR/FixedAssets/Payroll only) —
  the PBC tracker correctly surfaces this as a gap rather than claiming coverage.
- The three LLM-extension-points (PBC parsing for non-standard templates,
  confirmation-document extraction, variance-narrative drafting) are stubbed with
  working non-LLM defaults or clear `NotImplementedError`s, not wired to a live
  model. Wiring these up is exactly the kind of task to hand to the relevant
  subagent in `.claude/agents/`.
- Single-entity, single-currency (GBP) in this sample engagement. Multi-entity
  consolidation and cross-currency handling are out of v1 scope per the
  skill-and-workflow spec.

## 2026-11-05: answer-key check, answer labels out of the inputs, halt report, templates

- **Scored**: `python tests/audit_prep/score_binder_answer_key.py <binder.xlsx>` checks the 28 planted scenarios
  (tie-out, sub-ledger, 16 JE entries, the 12-entry allow-list trap, 3 SoD, 4 confirmations). All found. The README's
  JE entry IDs predate a regeneration of the sample GL, so the scorer matches on account and amount.
- **Answer labels removed from the sample inputs.** `A2_GL_Detail.test_flag` and `A7_Access_Activity_Log.sod_flag`
  labelled every planted row with its answer. No detection code read them (the score is unchanged without them),
  but inputs are evidence only. They are kept in `tests/audit_prep/fixtures/planted_scenario_flags.csv`, and
  `tests/core/test_no_answer_keys_in_input.py` now fails on answer-label columns.
- **Halt report**: when Module 1 fails closed, `halt_report.py` writes `Binder_Halt_Report.docx` beside the
  manifest-only binder (accounts and differences, what did not run, how to proceed: correct the data or record an
  approval with reason and authoriser; never the blanket switch).
- **Templates**: `build_input_templates.py` writes blank A1-A7 workbooks to `templates/08_Audit_Prep_Binder/`.
- About 23 further JE exceptions in the sample are real attributes, not noise: postings on UK bank holidays and all
  entries to related-party accounts. Left as designed.
