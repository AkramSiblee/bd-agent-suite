> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/04_Confirmations/` (the README there lists what goes in), and find results in `<engagement>/Output/04_Confirmations/`. Intermediate files go to `<engagement>/Working/04_Confirmations/`. Run it with `audit-suite run --home <engagement> --modules confirmations` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Confirmation Management Agent

Drafts, tracks, chases, and reconciles bank, AR, and legal external audit
confirmations — plus intercompany balance agreement — for multi-jurisdiction
group audits. Built for Big 4-caliber engagements; sold as pure administrative
relief: no audit judgment is automated, only the clerical load around it.

Full specification: [`docs/confirmations/workflow-skill.md`](docs/confirmations/workflow-skill.md) (methodology,
standards basis, RACI, execution steps) and [`docs/confirmations/io-spec.md`](docs/confirmations/io-spec.md)
(column-level input schemas, flagging framework, output tab structure). The
`.claude/skills/` copy is a slim router pointing back at these two — see
"Repository conventions" below for why.

## Current build state

| Step | Module | Status |
|---|---|---|
| 1. Intake & Validation | `src/audit_suite/confirmations/intake.py` | **Implemented & tested** |
| 2. Template Selection & Drafting | `templates.py` | **Implemented & tested** |
| 3. Dispatch Logging | `dispatch.py` | **Implemented & tested** (dry-run by default; `--live` needs Google OAuth setup) |
| 4. Response Tracking & Matching | `tracking.py` | **Implemented & tested** (e-confirmation export + Response Log) |
| 5. Chase Cadence | `chase.py` | **Implemented & tested** (drafts only; negative AR never chased) |
| 6. Exception Schedule Consolidation | `exception_schedule.py` | **Implemented & tested** |
| 7. Reconciliation (GL & Intercompany) | `reconciliation.py` | **Implemented & tested** |
| 8. Workpaper Generation | `workpaper.py` | **Implemented & tested** (10-tab Excel workpaper) |
| Gmail/Drive integration | `integrations/google/` | **Implemented** — draft-only by design |
| E-confirmation platform integration | `integrations/econfirmation/` | Placeholder — no provider wired up yet |

All eight steps are implemented. Each module's docstring cites the io-spec /
workflow-skill section it satisfies. Remaining gaps are listed under "Known
gaps" below.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"          # editable install + pytest
cp .env.example .env             # fill in Google OAuth + engagement details
```

The editable install registers a `confirmation-agent` console script and makes
`audit_suite.confirmations` importable from anywhere in the repo — no `PYTHONPATH`
juggling needed, in the terminal or in VS Code.

## Running Step 1 & 2 against the sample engagement

```bash
confirmation-agent --input <engagement>/Input/04_Confirmations/confirmation-management-input-package.xlsx
# equivalent: python -m audit_suite.confirmations.main --input ...

# also run Step 2 (template selection & drafting):
confirmation-agent --input <engagement>/Input/04_Confirmations/confirmation-management-input-package.xlsx --stop-after templates
```

This loads `<engagement>/Input/04_Confirmations/confirmation-management-input-package.xlsx` — a
deliberately imperfect Meridian Supply Group (fictional) group-audit
package spanning US/UK/Canada entities — and prints every Tier 0/1/2 issue
the agent found. Expected output: 1 Tier 0 (a look-alike bank domain),
5 Tier 1 (missing contact emails), 6 Tier 2 (understated related-party
flags, a blank non-standard-paragraph selection, two near-duplicate
counterparty names). See `tests/test_intake.py` for the full assertion set.

With `--stop-after templates`, Step 2 then drafts a letter for every
record — 46 drafted (bank, AR, legal, its 3 legal bring-downs, and 6
intercompany two-sided requests), skipping the 6 records still blocked by
an unresolved Tier 0/Tier 1 issue from Step 1 (drafting refuses on those,
it never drafts-and-warns). See `tests/test_templates.py`.

With `--stop-after dispatch`, Step 3 then logs a dispatch record for each
drafted letter — 40 dispatched, 6 errors (the 6 intercompany two-sided
requests, which always lack a recipient email since io-spec.md's
Intercompany tab has no contact-email column — supply the internal
contact directly before a real dispatch). By default this runs as a
**dry run**: no real Gmail draft or Drive upload is created, only
placeholder ids, so it works with zero Google Cloud setup. Pass `--live`
once `GMAIL_CREDENTIALS_PATH` / `AUDIT_TEAM_MAILBOX` / `DRIVE_ROOT_FOLDER_ID`
are configured in `.env` (see "Google Workspace setup" below) to actually
create drafts. See `tests/test_dispatch.py`.

## Running the full pipeline (Steps 4-8) to the Excel workpaper

```bash
confirmation-agent --stop-after workpaper \
    --responses <engagement>/Input/04_Confirmations/sample-response-log.csv \
    --dispatch-date 2025-12-17 --as-of 2026-01-23
```

- `--responses`: the team-maintained **Response Log** (io-spec.md 1.9), one row
  per response received, keyed in by the team. With the sample workbook it
  defaults to `<engagement>/Input/04_Confirmations/sample-response-log.csv`, which exercises every path:
  clean replies, a balance difference, a spoofed sender domain (Tier 0,
  Suspense), a negative-confirmation disagreement, limited / no-comment legal
  replies, and an unmatched response.
- `--dispatch-date`: when the requests were sent (drives the chase clock).
- `--as-of`: the status date for chase cadence and the workpaper.
- FX translation uses the optional **FX Rates** tab (io-spec.md 1.8). The
  sample workbook's rates are illustrative. With no rate, the translation is
  a Tier 1 gate; a rate is never assumed.

Output: `<engagement>/Output/04_Confirmations/<EngagementCode>_Confirmation_Workpaper.xlsx` with the ten tabs
from io-spec.md Section 6. Variance, tolerance and translation columns are
Excel formulas; the file is recalculated with LibreOffice headless when it is
installed. Chase reminders are Gmail drafts (dry run unless `--live`).

### Known gaps

- Chase is stateless: reminders are derived from `--dispatch-date` and
  `--as-of` on each run, so run it once per chase cycle.
- The Intercompany tab has no contact-email column, so intercompany requests
  are drafted but not dispatched (Tier 1 until a contact is supplied).
- Non-original response indicators (photocopy, no letterhead) are team input,
  not automated.
- No holiday calendar in business-day counts.

## When a client's workbook doesn't match `io-spec.md`

`docs/confirmations/io-spec.md` / `schemas.py` are the canonical input schema every module
relies on — but a real client's export won't always match it exactly
(different tab names, a shifted header row, renamed columns). Rather than
loosening validation to guess at variant layouts, write a small
`AdapterSpec` under `src/audit_suite/confirmations/intake_adapters/` (copy
`example_client.py`) that maps that client's actual layout onto the
canonical one before validation runs:

```bash
confirmation-agent --input /path/to/client_export.xlsx --adapter example_client
```

An adapter only needs to list what's actually different for that client —
everything else falls back to the canonical `config.py`/`schemas.py`
values. See the module docstring in `intake_adapters/__init__.py` for the
step-by-step, and `tests/test_intake_adapters.py` for the pattern proven
against a synthetic mismatched workbook.

## Tests

```bash
pytest -v
```

No `sys.path` hacks in the test files — `pyproject.toml`'s
`[tool.pytest.ini_options] pythonpath = ["src"]` handles it, whether or not
you've done the editable install.

## VS Code

Opening the repo root in VS Code picks up `.vscode/settings.json` (interpreter
path, pytest integration, `src` added to the analysis path) and
`.vscode/launch.json` (two debug configs: run Step 1 against the sample
workbook, or debug whichever test file is open). Select the `.venv`
interpreter created above if VS Code doesn't pick it up automatically.

## Google Workspace setup (required before implementing dispatch.py / tracking.py)

1. Create a Google Cloud project, enable the **Gmail API** and **Drive API**.
2. Create OAuth 2.0 Desktop-app credentials; download the client secret JSON.
3. Set `GMAIL_CREDENTIALS_PATH` in `.env` to that file's path.
4. Request scopes are **compose-only for Gmail** (`gmail.compose`, never
   `gmail.send`) and **file-scoped for Drive** (`drive.file`, never full
   Drive access) — see `integrations/google/gmail_client.py` and
   `drive_client.py` for why, and do not widen these scopes.
5. Set `AUDIT_TEAM_MAILBOX` to the mailbox drafts should be created from —
   never a client-controlled address (this is a control requirement under
   ISA 505/AU-C 505, not a style preference — see `docs/confirmations/workflow-skill.md`
   Section 2).

## Repository conventions

See [`CLAUDE.md`](CLAUDE.md) — the persistent knowledge layer for Claude Code
sessions working in this repo. Read it before making changes; update it
when you learn something a future session needs to know.

Two things worth knowing up front:
- **`config.py` vs `rules.py`**: `config.py` only answers "where/how is the
  workbook laid out" (paths, sheet names, header-row offsets). `rules.py`
  holds every audit-judgment-adjacent default (tolerances, chase cadence,
  flag-tier labels) in one place, since those are the values a reviewer
  most needs to be able to find and sanity-check at a glance.
- **`docs/` is the single source of truth for the spec.** The
  `.claude/skills/.../SKILL.md` Claude Code loads automatically is a slim
  router (trigger phrases + a quick-reference list + links back to
  `docs/`) rather than a second full copy — keeps the two from drifting
  apart and keeps Claude Code's per-trigger context smaller.

## Folder structure

```
confirmation-management-agent/
├── pyproject.toml                   # packaging, console script, pytest config
├── CLAUDE.md                        # persistent knowledge layer — read first
├── README.md                        # this file
├── .env.example
├── .gitignore
├── .vscode/
│   ├── settings.json                # interpreter, pytest integration, src path
│   └── launch.json                  # debug configs (run sample data / current test)
├── .claude/skills/confirmation-management-agent/
│   └── SKILL.md                     # slim trigger/router file -> points to docs/
├── docs/
│   ├── workflow-skill.md            # methodology, standards, RACI, steps (canonical)
│   └── io-spec.md                   # input schemas, flagging framework, output spec
├── <engagement>/Input/04_Confirmations/
│   ├── confirmation-management-input-package.xlsx   # test engagement, intentionally imperfect (incl. illustrative FX Rates tab)
│   └── sample-response-log.csv      # sample team Response Log exercising every Step 4 path
├── src/audit_suite/confirmations/
│   ├── __init__.py                  # version + convenience exports (load_all, etc.)
│   ├── config.py                    # I/O layout: paths, sheet names, header offsets
│   ├── rules.py                     # business defaults: tolerances, cadence, flag tiers
│   ├── schemas.py                   # column-level schema constants (mirrors io-spec.md)
│   ├── matching.py                  # domain look-alike + near-duplicate name proposals
│   ├── intake.py                    # Step 1 — IMPLEMENTED
│   ├── intake_adapters/             # per-client layout mapping onto io-spec.md's canonical schema
│   ├── templates.py                 # Step 2 — IMPLEMENTED
│   ├── dispatch.py                  # Step 3 — IMPLEMENTED (dry-run by default)
│   ├── tracking.py                  # Step 4 — IMPLEMENTED
│   ├── chase.py                     # Step 5 — IMPLEMENTED (drafts only)
│   ├── exception_schedule.py        # Step 6 — IMPLEMENTED
│   ├── reconciliation.py            # Step 7 — IMPLEMENTED
│   ├── workpaper.py                 # Step 8 — IMPLEMENTED
│   ├── integrations/
│   │   ├── google/
│   │   │   ├── auth.py              # shared OAuth flow (one token, both scopes)
│   │   │   ├── gmail_client.py      # draft-only, never send
│   │   │   └── drive_client.py
│   │   └── econfirmation/           # placeholder — no platform wired up yet
│   └── main.py                      # CLI entrypoint (also the `confirmation-agent` script)
├── src/audit_suite/confirmations/templates/                       # letter body text, $placeholder-rendered by templates.py
│   ├── bank/                        # us_standard/expanded, uk_standard/expanded, ca_standard/expanded
│   ├── ar/                          # positive_standard, positive_blank, negative
│   ├── legal/                       # standard, bring_down
│   ├── intercompany/                # data_request (two-sided, internal)
│   └── chase/                       # reminder (positive and legal only)
├── tests/
│   ├── test_intake.py               # 8 passing tests against the sample workbook
│   ├── test_intake_adapters.py      # 3 tests for the client-adapter mechanism
│   ├── test_templates.py            # 8 tests for Step 2 drafting
│   ├── test_dispatch.py             # 9 tests for Step 3 dispatch logging
│   └── test_pipeline_steps_4_8.py   # 24 tests for Steps 4-8 against the sample engagement
└── <engagement>/Output/04_Confirmations/                         # generated workpapers land here (gitignored)
```
