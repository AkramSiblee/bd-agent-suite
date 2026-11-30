> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/03_PBC_Requests/` (the README there lists what goes in), and find results in `<engagement>/Output/03_PBC_Requests/`. Intermediate files go to `<engagement>/Working/03_PBC_Requests/`. Run it with `audit-suite run --home <engagement> --modules pbc` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# PBC List Tracker & Client Chase Agent

Generates a PBC (Prepared By Client) list from one or more audit programs,
tracks receipt across a multi-entity Drive/inbox structure, drafts chase
emails, and maintains a live dashboard — built to hold up under real Big
4-caliber group-audit complexity: multiple components, confidentiality tiers,
GDPR/data-residency rules, materiality-weighted urgency, dependency chains,
client disputes, interim-to-final rollforward, and PBC items generated
dynamically from fieldwork sampling (not just the static audit program).

## Start here

- **`CLAUDE.md`** — read this first if you're working on the code. Known
  failure modes, non-negotiable rules, repo conventions.
- **`docs/pbc/skill-workflow.md`** — the full methodology (execution steps, RACI,
  governing principles).
- **`docs/pbc/io-spec.md`** — the full data contracts (input requirements, tracker
  schema, output specs).
- **`.claude/skills/pbc-list-tracker-client-chase-agent/SKILL.md`** — how
  Claude Code should actually operate this agent, including which decisions
  are scripted and which require real judgment.

## Folder structure

```
.
├── CLAUDE.md                    # persistent knowledge layer for Claude Code
├── README.md                    # this file
├── requirements.txt
├── .claude/
│   ├── skills/pbc-list-tracker-client-chase-agent/SKILL.md
│   └── commands/                # /build-pbc-list, /run-pbc-chase, /add-component, /pbc-dashboard
├── scripts/                     # deterministic logic (parsing, gates, engine, dashboard)
├── docs/                        # the two spec markdown files
├── <engagement>/Input/03_PBC_Requests/                 # single input root — nothing here is ever written by a script
│   ├── audit_programs/          # 4 real test fixtures: docx, xlsx, pdf, docx
│   ├── engagement_setup/        # the source-of-truth workbook <engagement>/Working/03_PBC_Requests/config/ is generated from
│   ├── fieldwork/               # dynamic, sample-based PBC request stream
│   └── submissions/             # Submission_Log.xlsx: 19 sample submissions
├── tests/                       # 48 pytest tests, all passing
└── <engagement>/Output/03_PBC_Requests/                      # single output root — everything generated lands here
    └── config/                  # generated JSON config — see generate_config.py
```

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

You also need `pandoc` on PATH (used to parse the `.docx` audit programs):

```bash
# macOS
brew install pandoc
# Debian/Ubuntu
sudo apt-get install pandoc
```

## Running it

```bash
# Generate config from the engagement setup workbook (run once, and again
# whenever that workbook changes):
python -m audit_suite.pbc.generate_config

# Core pipeline:
python -m audit_suite.pbc.extract_pbc_items       # parses the 4 sample audit programs
python -m audit_suite.pbc.build_master_tracker    # assembles the local tracker mirror
python -m audit_suite.pbc.match_submissions       # classifies the 19-row test harness

# Run the test suite:
python -m pytest tests/pbc -v
```

## What's real vs. what's a placeholder

Everything in `scripts/` actually runs against the real sample data and is
covered by tests — this isn't a mockup. What's **not** wired up yet is live
Gmail/Drive access: this was originally scoped for Claude Cowork's built-in
connectors, and moving it into Claude Code/VS Code means deciding between
MCP-server access (if configured for this environment) or a direct Google API
/ OAuth integration. See `CLAUDE.md`'s "Integration decision not yet made"
section before wiring that up — the scripts here are connector-agnostic and
don't need to change either way.

## Sample scenario

The sample data models a group audit of **Meridian Global Holdings Inc.**
(US parent) with three existing components — Meridian Europe GmbH (Germany,
component auditor), Meridian Asia Pacific Pte Ltd (Singapore, group-audited
directly), Meridian Manufacturing Co. (Canada, insignificant but flagged for
related-party risk) — plus **Meridian Nordics AB**, a mid-year acquisition
scoped for opening-balance-sheet and purchase-price-allocation procedures
only. Every rule in the two spec docs has at least one corresponding test
case in `<engagement>/Input/03_PBC_Requests/submissions/Submission_Log.xlsx`.
