> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/08_Audit_Prep_Binder/` (the README there lists what goes in), and find results in `<engagement>/Output/08_Audit_Prep_Binder/`. Intermediate files go to `<engagement>/Working/08_Audit_Prep_Binder/`. Run it with `audit-suite run --home <engagement> --modules audit_prep` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Audit Prep Agent

A deterministic pipeline that turns a client's raw GL/TB/sub-ledger exports into
external financial statement audit-readiness workpapers — lead schedules,
reconciliations, JE-testing exceptions, sample selections, confirmation tracking,
SoD conflict detection, variance narratives, and an indexed evidence binder.

Built for use as a Claude Code project: open this folder in VS Code with Claude
Code connected, and `CLAUDE.md` gives it full context automatically. Ten
domain-specific subagents in `.claude/agents/` map one-to-one to the ten modules
below.

Scope: external financial statement audit prep (interim + year-end), any
jurisdiction (ISA-default, with US GAAS/PCAOB as named alternatives — see
`docs/audit_prep/skill-and-workflow.md`). Full design rationale, standards citations, and
input/output field specs live in `docs/`.

## Status

All 10 modules implemented and tested — **196 passing tests**, including a full
end-to-end pipeline integration test. This is a working v1, not a skeleton.

| # | Module | File | Tests |
|---|---|---|---|
| 1 | Intake & Normalization (fail-closed tie-out) | `intake.py` | 6 |
| 2 | PBC Tracker | `pbc_tracker.py` | 9 |
| 3 | Lead Schedules & Roll-Forwards | `lead_schedules.py` | 5 |
| 4 | Reconciliation Engine | `reconciliation.py` | 6 |
| 5 | JE Testing (8 fraud-risk rules) | `je_testing.py` | 20 |
| 6 | Sample Selection (MUS/attribute/judgmental) | `sampling.py` | 9 |
| 7 | Confirmation Tracking | `confirmations.py` | 7 |
| 8 | Control Evidence / SoD | `control_evidence.py` | 6 |
| 9 | Variance Narrative | `variance_narrative.py` | 7 |
| 10 | Binder Assembly + Run Manifest | `binder_assembler.py` | — |
| — | Pipeline orchestrator (end-to-end) | `pipeline.py` | 6 |

## Install & run

```bash
pip install -e ".[all,dev]"   # from the suite root
pytest tests/audit_prep -v
```

Run the pipeline against the included sample engagement (a fully synthetic UK
manufacturer, IFRS/ISA-UK, with 28 documented planted anomalies — see
docs/audit_prep/sample_answer_key_README_Test_Scenarios.md`):

```bash
python -m audit_suite.audit_prep.pipeline \
    --data-dir sample_engagement/Input/08_Audit_Prep_Binder/ \
    --out <engagement>/Output/08_Audit_Prep_Binder/audit_evidence_binder.xlsx
```

This halts by default — the sample data plants one deliberate tie-out break
(account G710) specifically to prove Module 1's fail-closed gate works. Add
`--continue-on-tie-out-failure` to proceed anyway and get the full 24-tab binder
(the halt is still logged in the Run Manifest either way).

## Running against a real engagement

1. Create a new folder under `data/` with the inputs described in `INPUT_FILES.md` (only the TB + GL workbook, PBC list and engagement settings are required; the rest are optional) and
   `docs/audit_prep/io-spec.md` (Trial Balance + GL Detail in one workbook, Sub-ledgers,
   Prior-Year Workpapers, Confirmations, Access Log — all `.xlsx` — plus a PBC
   list and the engagement settings — either fill in a copy of
   `templates/08_Audit_Prep_Binder/Engagement_Settings.xlsx` (Excel, no technical knowledge needed)
   or write an `engagement_config.yaml` — both following the sample engagement's
   format).
2. `python -m audit_suite.audit_prep.pipeline --data-dir data/<your-engagement> --out <engagement>/Output/08_Audit_Prep_Binder/<name>.xlsx`
3. Review `<engagement>/Output/08_Audit_Prep_Binder/<name>.xlsx` — start with the `00_Run_Manifest` tab.

## What's deliberately not automated

Three touchpoints are LLM-assisted by design, not deterministic — see
`CLAUDE.md`'s "Known gaps" section and each module's docstring:

- **PBC list parsing** for a firm template that doesn't fit the shipped regex
  parser (`pbc_tracker.PBCParser` is a swappable interface).
- **Confirmation-document extraction** from a scanned/PDF confirmation
  (`confirmations.extract_confirmation_from_document` — intentionally raises
  `NotImplementedError` until wired to a real vision call).
- **Variance-narrative prose** (`variance_narrative.LLMNarrativeDrafter` — the
  flagging *decision* is deterministic; only the sentence explaining it is
  delegated, and every draft is labeled as requiring preparer sign-off).

Everything else — tie-outs, reconciliations, JE-testing rules, sample-size math,
SoD detection — runs with zero LLM calls, on purpose: audit evidence needs to be
reperformable by a human with a calculator, not just plausible-sounding.

## License / status

Internal BIZINFOGRAPH project. Sample engagement data is entirely fictional.
