# Audit Prep Agent

*Audit automation for external financial-statement audits: eight modules, one engagement folder, one command (`audit-suite`).*

Eight audit automation modules in one package. Together they cover an external
financial-statement audit from planning to the indexed evidence binder, with
one command line and one combined run index.

| Phase | Module | What it delivers |
|---|---|---|
| 1 Planning | **Risk Assessment Memo** (`risk_memo`) | ISA 315 (Revised 2019) risk assessment memo (Word) and risk matrix (Excel), synthesised from the prior-year file, current-year questionnaire and engagement team discussion |
| 1 Planning | **Fraud Risk Brainstorming** (`fraud_risk`) | ISA 240 / AS 2401 fraud brainstorming memo, fraud risk register, escalation log and pre-session checklists from session notes and component submissions, with hard-gate and graduated flags |
| 2 Requests | **PBC List & Client Chase** (`pbc`) | PBC list generated from audit programs; receipt matching across Drive and inbox; confidentiality and data-privacy gates; materiality-aware chase drafts; live status dashboard |
| 3 Evidence | **External Confirmations** (`confirmations`) | Jurisdiction-specific bank, AR, legal and intercompany letters; dispatch log; response tracking and chase; fraud-indicator screening; reconciliation of confirmed balances to the GL; exception schedule |
| 3 Evidence | **Lease Abstraction** (`leases`) | IFRS 16 / ASC 842 lessee contract abstraction; discount-rate hierarchy, classification, amortisation, modifications and FX; independent recalculation against the client's schedule |
| 3 Evidence | **Revenue Contract Review** (`revenue`) | IFRS 15 / ASC 606 five-step review of customer contract corpora; every judgment cites the contract clause and the standard paragraph and carries a confidence rating; memo, workbook and PDF |
| 4 Fieldwork | **JE Testing & Anomaly Screener** (`je_testing`) | 15-rule journal-entry screen (Benford, timing, account pairs, SoD, near-approval-limit amounts, reversals, descriptions, preparers, related parties, document support, restricted accounts); transparent scores; flexible GL ingestion |
| 4 Fieldwork & Binder | **Audit Prep & Evidence Binder** (`audit_prep`) | TB/GL tie-out (fail-closed), lead schedules, sub-ledger reconciliations, JE testing (the binder's system of record), sampling (MUS / attribute / judgmental), SoD conflicts, variance narratives, and an indexed evidence binder with run manifest |

Every run also writes `Output/00_Suite_Index/Suite_Index.xlsx`. This one workbook
shows each module's status and next action, links to every output, and holds
a run log and an input register with the SHA-256 of every client file used.

## Design principles (shared by every module)

- **Draft-only.** Nothing is ever sent. Letters and chase emails become drafts
  for a person to review. The suite never runs a module in "live" mode.
- **Deterministic numbers.** Every calculation (tie-outs, JE rules, sampling,
  amortisation, reconciliations) is plain, seeded Python that a reviewer can
  re-perform. The same inputs always produce the same outputs.
- **Fail-closed.** A tie-out break halts the binder instead of being carried
  forward silently, and the Suite Index reports it as **HALTED**.
- **Every flag gives its reason.** No opaque scores. A flagged item is a
  variance to investigate, never a conclusion.
- **Judgment stays with the engagement team.** Contract reading, risk
  assessment narrative and evidence sufficiency are analyst-led steps done with
  Claude in-session. The suite marks them **AWAITING ANALYST** and never
  reports them as done.

## Install

Python 3.10+. Install the core, plus the modules you use:

```bash
pip install -e ".[all,dev]"                     # everything, plus test tools
pip install -e ".[leases,pbc]"                  # or just the modules you need
```

| Extra | Adds | Also needs on PATH |
|---|---|---|
| `confirmations` | Google Gmail/Drive client (draft creation only) | — |
| `pbc` | PDF reading | `pandoc` (for .docx audit programs) |
| `leases` | PDF reading, OCR, schema validation | Tesseract and Poppler (for scanned contracts) |
| `risk_memo` | Word output | LibreOffice (optional, to recalculate the matrix) |
| `fraud_risk` | Word output | — |
| `revenue` | Word and PDF output | — |
| `je_testing` | Statistics (Benford), Word summary | — (opt-in narrative layer: `llm` extra + `OPENAI_API_KEY`) |
| `reports` | Findings summary (.docx / .pdf) for the binder | — |

`audit-suite modules` shows which modules are installed.

## The engagement folder: Input in, Output out

Each client engagement is one folder in the product's `engagements/` folder.
The client's documents go into `Input/`, with one sub-folder per module. Each
module's results appear in the matching sub-folder of `Output/`.

```
engagements/
  _TEMPLATE_Client_Name_FY2026/  empty template: copy and rename it for each new client
  Client_ABC_FY2026/
  suite.yaml                     which modules run (+ a few module choices)
  Input/                         <- you put the client's documents here
    01_Risk_Assessment/          risk questionnaire, team discussion minutes, prior-year file, SOC 1 / specialist reports
    02_Fraud_Brainstorming/      fraud input workbook + session notes / component submissions
    03_PBC_Requests/             audit_programs/, engagement_setup/, fieldwork/, submissions/
    04_Confirmations/            confirmation input workbook (+ response log)
    05_Leases/                   contracts/ (PDFs) + ancillary workbook
    06_Revenue_Contracts/        one sub-folder per customer contract package
    07_JE_Testing/               GL journal export
    08_Audit_Prep_Binder/        Engagement_Settings.xlsx, TB/GL, sub-ledgers, prior year, confirmations, access log, PBC list
  Output/                        <- results appear here
    00_Suite_Index/              Suite_Index.xlsx
    01_Risk_Assessment/          Risk Assessment Memo + Risk Matrix
    02_Fraud_Brainstorming/      Brainstorming Memo, Fraud Risk Register, Escalation Log, checklists
    03_PBC_Requests/             Master_Tracker.xlsx
    04_Confirmations/            Confirmation Workpaper
    05_Leases/                   Lease_Abstraction_Output.xlsx
    06_Revenue_Contracts/        per-package memo (.docx/.pdf/.md) + workbook
    07_JE_Testing/               flagged_jes_workpaper.xlsx
    08_Audit_Prep_Binder/        Audit_Evidence_Binder.xlsx + Findings Summary
  Working/                       intermediate files (extracted text, judgment files, generated config)
```

Each `Input` and `Output` sub-folder has a README that says exactly what goes
in, or what comes out. To start a client, copy and rename the template in File
Explorer, or run `audit-suite init Client_ABC_FY2026`. `audit-suite list` shows
all engagements. **Nothing a firm puts in `engagements/` is ever committed**:
`.gitignore` keeps out everything except the empty template, and a test checks
this. See `engagements/README.md`, including the note on cloud-synced drives.

## Quick start (demo data)

```bash
audit-suite init demo --with-samples     # an engagement folder pre-filled with the sample documents
audit-suite status --home demo           # what will run, what is waiting on whom
audit-suite run --home demo              # run in audit order; results in demo/Output/
```

The repository's own `sample_engagement/` is the same demo, already laid out.
The sample binder data has a deliberate tie-out break (account G710), so the
first run reports `audit_prep HALTED (fail-closed)`. Resolve it the way a team
would: record an approval in `demo/Working/08_Audit_Prep_Binder/tie_out_overrides.yaml`
and set `tie_out_overrides: tie_out_overrides.yaml` under `audit_prep` in
`demo/suite.yaml`. Alternatively, let `/run-engagement` walk you through it.

## Working in Claude Code: `/run-engagement`

Open the suite folder in Claude Code and run:

```
/run-engagement Client_ABC_FY2026         # a client in engagements/ (no argument: pick from the list)
```

Claude runs the engine, reads `Working/00_Suite_Index/suite_status.json`, and works
every waiting step with the right tool. For example, it abstracts lease
contracts, runs the revenue contract review and drafts the ISA 315 memo.
It re-runs the engine until everything is complete, then reports. It
**stops and asks** the engagement team at every decision: a tie-out break,
materiality and thresholds, the related-party list, a duplicate contract.
It never sends anything, and it never treats an answer key as input.

| Claude Code asset | Use |
|---|---|
| `/run-engagement` (+ `audit-suite` skill) | Whole engagement, end to end |
| `/generate-risk-memo` | ISA 315 memo and risk matrix |
| `fraud-risk-brainstorming-documenter` skill | ISA 240 topic-coverage judgment |
| `/build-pbc-list`, `/run-pbc-chase`, `/pbc-dashboard`, `/add-component` | PBC list and chase rounds (drafts only) |
| `confirmation-management-agent` skill | Confirmation process |
| `lease-contract-abstraction` skill | Lease Phase 1 (one reasoned record per contract) |
| `/review-contract`, `/review-portfolio` (+ `revenue-contract-reviewer` subagent) | IFRS 15 / ASC 606 review |
| `je-testing-screener` skill | Set up, run and explain the JE screen |
| 10 developer subagents (`.claude/agents/`) | Maintaining the audit-prep module's code |

Tie-out breaks are resolved per account, never in bulk. An approval names the
account, the exact difference, a reason and an authoriser in
`Working/08_Audit_Prep_Binder/tie_out_overrides.yaml`. It stops applying if the difference changes.

## The knowledge base: which standards the judgment steps follow

`knowledge/REGISTER.md` lists every auditing and reporting standard the product relies on, with the
edition, effective date, official source, the date it was last checked, and where it is built into the
code. Each area has its own file (`knowledge/01_Risk_Assessment.md` ... `08_Audit_Prep_Binder.md`), and your
firm's methodology goes in `knowledge/firm/`.

- Every judgment step (risk memo, fraud brainstorming, lease reading, revenue review, PBC chase, JE tuning)
  reads these files first and follows them ahead of Claude's general knowledge. Firm methodology overrides both.
  Deliverables state which edition was applied and which register date was used.
- `/update-knowledge` runs monthly. It checks the official sources in `knowledge/sources.yaml` (IAASB,
  PCAOB, IFRS Foundation, FASB, PSAB; add your national standard setter), records what changed, and opens a
  pull request. It **proposes** changes to rules, thresholds and templates but never makes them: a partner
  approves by merging.

## Running a real engagement

1. `audit-suite init Client_ABC_FY2026` creates `engagements/Client_ABC_FY2026/` with
   `suite.yaml` and the `Input/`, `Output/` and `Working/` folders (or copy the template folder).
2. Put the client's documents into the right `Input/<NN_Module>/` folder. `Folder_Guide.txt`
   at the top of the engagement folder lists what each one needs; full column specifications are in
   `docs/<module>/`. Blank templates are in `templates/`.
3. Edit `suite.yaml` if needed: switch modules on or off for the engagement,
   and set `as_of` for a reproducible status date.
4. Run `audit-suite run --home Client_ABC_FY2026`. You can also run a subset:
   `--modules confirmations,audit_prep`.
5. Complete the analyst-led steps in Claude Code. The Suite Index names them:
   `/generate-risk-memo`, the fraud topic-coverage judgment, lease Phase 1
   abstraction, `/review-contract`, `/run-pbc-chase`, `/pbc-dashboard`.

When the Confirmations and PBC modules run, the binder **delegates** those
steps to them. The binder tabs then say which module did the work, so the
team never reviews two versions of the same evidence.

JE testing is different. The binder's built-in JE testing stays the system of
record. The JE Testing module is a deeper screen alongside it, best suited to
double-entry, time-stamped GL exports. It can also read the binder's GL
(`je_testing.source: audit_prep_gl`). See Known limits.

Point `AUDIT_SUITE_HOME` at an engagement folder to run any module on its own,
e.g. `python -m audit_suite.audit_prep.pipeline --help`.

## Repository layout

```
src/audit_suite/
  core/            paths, suite.yaml manifest, module registry, orchestrator, Suite Index
  cli.py           audit-suite command
  risk_memo/ fraud_risk/ pbc/ confirmations/ leases/ revenue/ je_testing/ audit_prep/
                   one package per module (each has its own CLAUDE.md)
tests/<module>/    tests per module, plus tests/core for the suite layer (QA answer keys live here, never in Input/)
engagements/       your clients' engagement folders (+ the empty template); contents never committed
sample_engagement/ the demo engagement: Input/ filled with synthetic sample documents, Output/ empty
templates/         blank input templates for clients
docs/<module>/     specifications, input requirements, workflow guides
.claude/           Claude Code skills, slash commands and subagents for every module
```

## Tests

```bash
pytest                    # whole suite
pytest tests/leases -v    # one module
```

## Known limits

- The audit-prep sample sizes use documented simplifications of the AICPA
  tables. Replace them with your firm's methodology before relying on them.
  See `docs/audit_prep/`.
- Lease Phase 1 (reading contracts), the risk-memo narrative, the fraud
  topic-coverage judgment and the revenue five-step review are done with
  Claude in-session by design, and the code does not call a language model.
  The JE module's optional narrative layer is the one exception: it is off by
  default and labelled when used.
- The JE Testing module is tuned for double-entry, time-stamped GL exports. On
  a single-sided extract with no posting times (like the audit-prep sample GL)
  it over-flags. One rule fires on every entry, and the timing rules switch
  off. That is why the binder's built-in JE testing remains the system of
  record. See `src/audit_suite/je_testing/CLAUDE.md`.
- The audit-prep module's own small confirmation and PBC steps are kept as a
  fallback for when the dedicated modules are not run. They are scheduled for
  removal once nothing depends on them.
- Each module has its own input format. There is not yet a single shared
  client data model across modules.

## License

Proprietary. All rights reserved.
