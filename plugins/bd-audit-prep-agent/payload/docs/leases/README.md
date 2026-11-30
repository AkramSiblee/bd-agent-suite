> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/05_Leases/` (the README there lists what goes in), and find results in `<engagement>/Output/05_Leases/`. Intermediate files go to `<engagement>/Working/05_Leases/`. Run it with `audit-suite run --home <engagement> --modules leases` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Lease Contract Abstraction Agent

Independent-recalculation audit tool for lease populations under IFRS 16 / ASC 842 (lessee-side
only). Built as a two-phase agent: Claude Code reads the contracts and makes the judgment calls
interactively; a deterministic, zero-formula-error Python/Excel engine does the math.

Full scope and I/O contract: [`docs/leases/skills/workflow-skill.md`](docs/leases/skills/workflow-skill.md) and
[`docs/leases/skills/io-spec.md`](docs/leases/skills/io-spec.md). Operating instructions for Claude Code sessions:
[`CLAUDE.md`](CLAUDE.md).

## Setup

Full system requirements (including why each piece is needed and Windows install commands):
[`docs/leases/system-requirements.md`](docs/leases/system-requirements.md).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# OCR fallback also needs system packages:
#   Debian/Ubuntu: sudo apt-get install tesseract-ocr poppler-utils
#   macOS:         brew install tesseract poppler
# Recalculation check needs LibreOffice (soffice) on PATH.
```

## Quick start (bundled sample engagement)

A 26-document test population already ships in `<engagement>/Input/05_Leases/` — every scenario in
the scope matrix (modifications, sale-leaseback, embedded leases, subleases, related-party,
master lease, portfolio approach, bundled components, FX, discount-rate hierarchy, economic-
penalty renewal) plus a few planted data-quality issues (duplicate upload, orphan amendment,
scanned/OCR-only page). Its worked extraction output lives in
`<engagement>/Working/05_Leases/lease_records/` as a reference.

```bash
python -m audit_suite.leases.step1_extract_text
python -m audit_suite.leases.step2_validate_population
# Phase 1 (Claude Code, interactive) already done for this sample — see CLAUDE.md if redoing it
python -m audit_suite.leases.step3_run_pipeline
```

Output lands in `<engagement>/Output/05_Leases/Lease_Abstraction_Output.xlsx`.

## Running a real engagement

1. Create `<engagement>/Input/05_Leases/contracts/` and drop in the PDF population.
2. Add the ancillary Excel (entity profile, IBR table, FX rates, SSP data, related-party list,
   portfolio criteria, materiality threshold, optional client-prepared schedule) to
   `<engagement>/Input/05_Leases/`.
3. Follow the six-step workflow in `CLAUDE.md`.

`<engagement>/Input/05_Leases/` and `<engagement>/Working/05_Leases/` are gitignored per-engagement (only `sample_engagement/` is checked in
as test fixtures) — real client data should never end up in this repo's history.

## Tests

```bash
pytest
```

65 tests covering the deterministic core in isolation: discount-rate tier hierarchy
(`test_discount_rate_hierarchy.py`), the amortization engine including modification
remeasurement (`test_amortization.py`), FX translation mechanics (`test_fx.py`), ASC 842 / IFRS 16
classification (`test_classification.py`), and the Tier 1 structural validators
(`test_validators.py`). These build minimal `LeaseRecord`s directly in Python
(`tests/conftest.py`) rather than loading the sample engagement's JSON, so a failure points at the
engine, not at fixture drift. `<engagement>/Working/05_Leases/lease_records/*.json` remains the
closest thing to a golden-output fixture for Phase 1 judgment calls, which aren't unit-testable in
this sense (see `CLAUDE.md`).

## Current status / what's stubbed

This repo runs end to end against the bundled sample engagement with zero formula errors (5,063
formulas, `scripts/leases/recalc_check.py`). Before pointing it at a live engagement, know what's not
built yet:

- **Only 14 of the 26 sample contracts have a Phase 1 `lease_records/*.json`.** The rest
  (`RE-007` sublease, `FL-009` master lease, the `KIOSK-*` portfolio group, `RE-012`/`RE-013`
  component allocation, `VEH-016`, `TS-017`, `EQ-018`, and the standalone event memos) are in the
  input population and referenced in `docs/leases/skills/io-spec.md`'s scope matrix, but nobody has run Phase
  1 extraction on them yet — they exist to prove out those scenarios once extracted, not as
  evidence they already work end to end.
- **No dedicated workbook tabs yet for**: sublease scheduling, master-lease multi-asset tranche
  splitting, portfolio-approach validation (the `KIOSK` group), component-allocation numeric
  split, the short-term/low-value exemption register, and separate narrative tabs for the
  Embedded-Lease-Screen / Sale-Leaseback-Assessment / Renewal-Economic-Penalty-Analysis
  conclusions (`io-spec.md` calls for these as tabs #4–8). Today those conclusions only surface as
  text in Exceptions & Flags and the Changelog — real, but not laid out the way the spec
  describes.
- **Payments are modeled in arrears** (see `amortization.py`'s module docstring) — most real
  leases pay in advance. A production build for a client whose population pays in advance needs
  that convention changed deliberately, not assumed away.
- **`apply_modification_remeasurement()` doesn't take a `classification` parameter** — see its
  docstring in `amortization.py`. The delivered workbook is unaffected (the workbook builder
  re-derives every formula from `classification` directly), but don't consume
  `AmortizationResult.total_expense()` or a spliced row's `.pl_expense` in Python for an operating
  lease without fixing this first.

None of this blocks running the agent on a real engagement whose contracts fall inside the 14
already-modeled scenario types — it just means the other scenario types need Phase 1 extraction
and, for the six unbuilt tab types, a workbook-builder addition before they show up in the output
the way the spec promises.
