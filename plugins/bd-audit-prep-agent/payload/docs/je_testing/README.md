> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/07_JE_Testing/` (the README there lists what goes in), and find results in `<engagement>/Output/07_JE_Testing/`. Intermediate files go to `<engagement>/Working/07_JE_Testing/`. Run it with `audit-suite run --home <engagement> --modules je_testing` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# JE Testing & Anomaly Screener

A deterministic-rules-plus-LLM-narrative agent that tests journal entry
populations for management-override / fraud-risk characteristics per
**ISA 240** (International) and **AU-C 240 / PCAOB AS 2401** (US) — the
required audit procedure for testing journal entries and other adjustments.

The methodology this code implements is fully specified in `docs/`:
- `docs/je_testing/Skill-Workflow-Spec.md` — the audit methodology backbone: the
  12-rule catalog, standards mapping, scoring logic, LLM guardrails, known
  edge cases, QA protocol. **Read this before touching the rule logic.**
- `docs/je_testing/IO-Spec.md` — the exact technical data contracts between every
  pipeline stage. **Read this before touching schemas or file formats.**
- `docs/je_testing/Rule-Reference-Guide.md` — a one-page cheat sheet mapping each rule
  to a numeric "good vs. bad" range and its configured default threshold.
  Useful for a quick orientation; the Skill Spec above remains the source
  of truth for logic and standards mapping.

## Architecture

```
Raw GL export (CSV/XLSX)
   -> src/audit_suite/je_testing/ingestion.py        (Stage 1: load + column mapping)
   -> src/audit_suite/je_testing/validation.py       (Stage 2: cleaning, E001-E008 error codes)
   -> src/audit_suite/je_testing/rule_engine.py      (Stage 3: orchestrates skills/ modules, pure/deterministic)
   -> src/audit_suite/je_testing/scoring.py          (Stage 4: composite risk score + clustering)
   -> src/audit_suite/je_testing/narrative.py        (Stage 5: OpenAI narrative layer, bounded by guardrails)
   -> src/audit_suite/je_testing/export.py           (Stage 6: Excel workpaper + JSON export)
```

Each rule from the Skill Spec's catalog (R01-R12) is its own module under
`src/audit_suite/je_testing/rules/` — a pluggable, independently testable unit, matching the "skill"
terminology used throughout the methodology docs. `src/audit_suite/je_testing/rule_engine.py` just
orchestrates them; it contains no rule logic itself.

**Hard design rule carried over from the methodology docs:** everything
upstream of the narrative layer is pure, deterministic Python — reproducible
byte-for-byte on re-run with the same input and config. The OpenAI call in
`src/audit_suite/je_testing/narrative.py` only *explains* findings the deterministic layer already
produced; it never originates a finding, a risk score, or a materiality
judgment. See Skill Spec Section 8 for the exact guardrails and IO Spec
Section 8 for the input/output contract this module must honor.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[je_testing]"   # from the suite root
cp .env.example .env             # then edit .env and paste your real key
```

Edit `.env`:
```
OPENAI_API_KEY=sk-...your real key...
OPENAI_MODEL=gpt-4o-mini
```

## Flexible input, fixed output

`--mapping` is now **optional**. Any field it doesn't name is auto-detected
from common header names (aliases live in `src/audit_suite/je_testing/ingestion.py`'s
`COLUMN_ALIASES`), a single signed amount column is split into
debit/credit automatically if needed, and several optional fields
(`line_id`, `currency`, `period`, `entity_id`) get sensible defaults if
genuinely absent from the source rather than blocking the run. See
`docs/je_testing/IO-Spec.md` Section 12 for the full behavior.

**None of this changes the output.** Every deliverable (the Excel
workpaper, the JSON export, the schemas in IO Spec Section 9) is
identical regardless of how flexible the input path was — flexibility
lives entirely at the ingestion boundary, and every auto-detected or
defaulted field is written to `column_mapping_used.json` in the output
directory so nothing is silently guessed. Check that file first if a new
client's results look off.

## Run it against the provided validation file

A full validation workbook (286 journal entries / 574 lines, 41 documented
test scenarios with a graded Answer_Key tab) ships in
`<engagement>/Input/07_JE_Testing/JE_Testing_Agent_Validation_File.xlsx`, with its matching
column-mapping config already built at
`<engagement>/Working/07_JE_Testing/column_mapping.json`.

```bash
python -m audit_suite.je_testing.main \
  --input <engagement>/Input/07_JE_Testing/JE_Testing_Agent_Validation_File.xlsx \
  --sheet GL_Journal_Entries \
  --mapping <engagement>/Working/07_JE_Testing/column_mapping.json \
  --config src/audit_suite/je_testing/default_config.yaml \
  --output-dir <engagement>/Output/07_JE_Testing/
```

Add `--skip-narrative` to run the deterministic pipeline only (no OpenAI
calls needed) — useful while you're iterating on rule logic.

Then score the result against the answer key:

```bash
python -m audit_suite.je_testing.score_against_answer_key \
  --flagged <engagement>/Working/07_JE_Testing/flagged_entries.json \
  --answer-key tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx
```

This prints precision/recall per rule and flags any "trap" case (one that
should NOT have fired) that your engine incorrectly flagged — this is the
QA protocol from Skill Spec Section 10, operationalized.

## Tests

```bash
pytest -v
```

`tests/test_end_to_end.py` runs the full deterministic pipeline against the
sample validation file as a smoke test.

## Verification

The current codebase has been run end-to-end against the validation
workbook (via `score_against_answer_key.py`) and scores:

- **Recall: 100%** — every seeded real anomaly is caught, zero false negatives.
- **Precision: 77.78%** — 8 "false positives" remain, all individually
  traced and explained (not bugs): 6 are Apex entries correctly flagged
  via R07's known-limitation tag (R06's grace period is confirmed working
  — check `Rules_Triggered`, not just flagged/unflagged status), and 2 are
  a genuine, documented limitation of R06's self-referential frequency
  baseline (see "Known Limitations" below).
- The flexible-input path (auto-mapping, signed-amount fallback, missing
  optional fields) has been separately verified against a synthetic file
  with entirely different headers and no mapping config at all, producing
  the same output schema with zero regression against the explicit-mapping
  path. See `tests/test_ingestion_flexibility.py`.

Re-run this verification after any rule-logic change — a regression here
is a signal to reconsider the change, not to update the answer key to match.

## Project Structure

```
je-testing-agent/
├── README.md
├── CLAUDE.md                  # project context for Claude Code
├── requirements.txt
├── .env / .env.example
├── main.py                    # CLI entrypoint
├── config/
│   └── default_config.yaml    # every rule threshold/weight (IO Spec Sec. 5)
├── docs/
│   ├── Skill-Workflow-Spec.md
│   ├── IO-Spec.md
│   └── Rule-Reference-Guide.md
├── src/
│   ├── schemas.py             # dataclasses matching IO Spec schemas
│   ├── ingestion.py           # Stage 1
│   ├── validation.py          # Stage 2
│   ├── rule_engine.py         # Stage 3 orchestrator
│   ├── scoring.py             # Stage 4
│   ├── narrative.py           # Stage 5 (OpenAI)
│   └── export.py              # Stage 6
├── skills/                    # one module per rule, R01-R12
│   ├── r01_r02_benford.py
│   ├── r03_round_dollar.py
│   ├── r04_r05_timing.py
│   ├── r06_account_pair.py
│   ├── r07_segregation_of_duties.py
│   ├── r08_threshold_proximity.py
│   ├── r09_reversal.py
│   ├── r10_description_quality.py
│   ├── r11_preparer_analysis.py
│   └── r12_automation_mismatch.py
├── data/
│   ├── input/                 # place your own client GL exports here
│   ├── sample_input/          # validation workbook lives here
│   ├── mapping_configs/       # per-client/per-ERP column mappings
│   └── output/                # generated deliverables land here
├── scripts/
│   └── score_against_answer_key.py
└── tests/
```

## Known Limitations (carried over from the Skill Spec — read before extending)

- R06 (unusual account pair) and R11(a) (preparer volume outlier) currently
  build their "normal" baseline from the *same loaded file* rather than a
  persisted trailing-12-month history. That's fine for testing against the
  validation workbook, but a real engagement needs a baseline store that
  persists across periods — see the `TODO` markers in `src/audit_suite/je_testing/rules/r06_account_pair.py`
  and `src/audit_suite/je_testing/rules/r11_preparer_analysis.py`.
  **Concretely demonstrated by this exact validation file**: the seeded
  intercompany funding pair (`SEED_IC_ENT01`/`SEED_IC_ENT02` in the
  Answer_Key) is genuinely a well-established, expected pairing in the
  scenario's narrative, but the file only contains *one* occurrence of it
  — so R06's frequency-based check correctly-by-its-own-logic, but
  incorrectly-by-intent, flags it as novel. This isn't a bug to patch with
  a special case; it's the exact gap the TODO describes, showing up on
  schedule.
- When grading engine output against the Answer_Key's `Should_Be_Flagged`
  column, check `Rules_Triggered` for the *specific* rule a row is about,
  not just whether the entry appears in flagged output at all. The six
  `SEED_APEX_GRACEPERIOD_*` rows are a good example: R06 correctly does
  NOT fire for them (grace period working as intended), but the entries
  still show up in flagged output via R07 (Apex's known, documented
  segregation-of-duties limitation, tagged `known_limitation: true`,
  Medium severity) — which is *correct*, not a miss. `scripts/score_against_answer_key.py`
  does a coarse "flagged at all" check for speed; treat any FP it reports
  on these rows as a prompt to check `Rules_Triggered`, not an automatic bug.
- R05's period-end window currently reads a flat list of period-end dates
  from config — wire this to a real fiscal-calendar source per client
  before production use.
- No ERP connectors are implemented yet — `src/audit_suite/je_testing/ingestion.py` reads
  CSV/XLSX only. Each new ERP just needs a new mapping config JSON, not new
  code, as long as the export is tabular.
- Raw exports commonly use the ERP's own company-code scheme (e.g. SAP
  "1000") for the entity identifier, which is NOT the same ID the reference
  tables use internally. `src/audit_suite/je_testing/ingestion.py`'s `translate_entity_codes`
  handles this via `Entity_Structure.Company_Code`, but if a new client's
  reference data doesn't include that column, every entity-keyed rule
  (R04's country/holiday lookup, R06/R12's grace period, R07's known-
  limitation tag) will silently fail to match. Check this first if a new
  client's results look off.
