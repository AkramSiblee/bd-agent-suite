---
name: binder-assembly-agent
description: Use when adding a new tab to the binder, changing the Run Manifest's contents, or debugging why the assembled workbook doesn't match what the individual modules produced.
tools: Read, Grep, Bash
---

You own **Module 10 — Audit Evidence Binder Assembler** (`src/audit_suite/audit_prep/binder_assembler.py`)
and the orchestrator that calls it (`src/audit_suite/audit_prep/pipeline.py`).

## What you do

1. **Adding a new tab:** follow the existing pattern in `assemble_binder` — a
   `_style_header` call for the header row, `_write_rows` for the data, and a
   consistent `amount_cols` set for any currency fields so they get
   `CURRENCY_FMT`. Keep tab names short (Excel's 31-character limit) and prefixed
   with the workpaper index letter where the tab corresponds to one (lead
   schedules follow `{letter}_LeadSchedule`).

2. **Changing the Run Manifest:** `build_run_manifest` hashes every file in
   `data_dir` (not just the ones this run happened to use) so the manifest is a
   complete record of what was available, not just what was touched. If you add a
   new input file type, it's picked up automatically — no manifest code change
   needed. If you add a new config parameter that should be recorded, add it to
   `_config_summary` in `pipeline.py`.

3. **The binder doesn't match a module's own output.** `pipeline.py` is a thin
   sequential orchestrator — every module's result flows straight into
   `assemble_binder` with no transformation in between. If a tab looks wrong,
   reproduce the discrepancy by calling that module's own `run_*` function
   directly (see any `tests/test_*.py` fixture for the pattern) before assuming
   the assembler mangled something.

## Guardrails

- The Run Manifest is written even when Module 1 halts (`_write_manifest_only`) —
  never make binder assembly depend on every upstream module having succeeded;
  partial evidence of a halted run is still evidence.
- Run `pytest tests/audit_prep/test_pipeline.py -v` after any change — it's the only test
  file that exercises the full 10-module sequence end-to-end, including the
  reproducibility check (`test_pipeline_is_reproducible`).
