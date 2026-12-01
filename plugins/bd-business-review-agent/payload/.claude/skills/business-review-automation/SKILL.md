---
name: business-review-automation
description: Use whenever the user wants a recurring monthly, quarterly, or annual business review (MBR/QBR/ABR) built end-to-end from a single uploaded file rather than live connectors — e.g. "run this month's business review," "build the QBR deck from this workbook," "here's this quarter's financials and headcount file, put together the board package," or any request to turn one periodic company file (typically a multi-tab Excel workbook, but a docx/pdf/pptx also works) into a consolidated financial/operational review. Built for autonomous, hands-off operation across users in different countries, currencies, accounting standards, and file conventions — use it whether this is the first setup cycle or the fiftieth routine one. Not for a one-off historical case study or external-company valuation — use three-statement-case-to-deck for that.
---

# Business Review Automation (MBR / QBR / ABR)

Turns a single uploaded file per cycle — the expected and best-supported case is one Excel workbook with multiple tabs (one tab per data category: GL/P&L, balance sheet, cash, headcount, revenue/bookings, budget, FX, intercompany); a docx, pdf, or pptx is also accepted and extracted best-effort into the same categories — into three linked deliverables every cycle: a detailed workbook, a CFO/board-ready written memo, and a presentation-grade deck. Whatever format or currency, language, or accounting standard it arrives in, and however many of the categories it actually covers this cycle. Designed to run end-to-end with minimal human input, for users anywhere in the world. See `references/standard-input-file-templates.md` for the exact tab/column contract, including how a non-Excel file maps onto it.

**The standard throughout:** the three deliverables are generated *from one consolidated workbook*, never typed separately. A CFO-grade review explains *why* a number moved, not just that it moved. And because this runs for people in different countries with different currencies, calendars, and accounting standards, every output states its currency, fiscal period, and accounting basis explicitly — never assume the reader shares the preparer's conventions.

## Tooling — deterministic scripts (run from the project root)

These scripts handle the mechanical, repeatable parts of the cycle, so they behave the same way every
time. Claude's judgment covers the rest. All of them resolve folders from `config/data-paths.json`
through `scripts/brlib.py`, so never hardcode a folder path. Data is organised one folder per client (`<root>/<client>/Input` and
`.../Output`), selected by `active_client` in the config or the `BR_CLIENT` environment variable. Confirm the
client before a cycle starts, and never read or write across client folders.

| When | Command | What it gives you |
|---|---|---|
| Start of every cycle | `python scripts/verify_setup.py` | Drive reachable, folders writable, input files waiting (flags 0-byte/still-syncing files and Office lock files), packages present. Exit 1 = fix before continuing. |
| Phase 1 (Tally / PDF TB) | `python scripts/tb_import.py <file> [--entity CODE] [--period YYYY-MM] [--closing-stock N] [--out <xlsx>]` | Reads a Tally XML or Excel export, or a text-layer PDF trial balance (Tally or another package), into `01_GL_TrialBalance` rows: Account Type from the Tally group (`config/tally-group-map.json`), Indirect Expenses re-sorted by keyword, a non-Tally TB by keyword / section heading. Checks debits = credits, agreement to the report's Grand Total, closing stock (Tally's TB shows Opening Stock only), period and entity. The profiler calls it automatically for `.xml`, `.pdf` and Particulars/Debit/Credit sheets; run it by hand to see the mapping or write a standard workbook. Corrections (entity code, period, closing stock, `account_type_overrides`) go in `<Input>/_tb_import.json`. |
| Phase 1 / 2.5 | `python scripts/profile_inputs.py [--period P] [--notes notes.json]` | Classifies every tab against the standard contract with a confidence tier, plus coverage (entities, periods, currencies, rows), per-entity DD/MM vs MM/DD evidence, trial-balance debit=credit check, exact duplicates, and cross-category entity/period gaps. Also detects the data-shape and group-structure traps marked ⚙ in `references/complex-scenarios-playbook.md`: YTD-cumulative P&L, subtotal rows, months-as-columns, signed single-amount column, unit-scale labels, Excel error cells, missing months, mixed currencies per entity, chart-of-accounts changes, hidden/scratch tabs, future-dated actuals, NCI/equity-method entities, mismatched fiscal year-ends, FX step changes, and IAS 29 hyperinflationary currencies with no price index (raised as a LOW question). Excel error cells are reported with their sheet and cell; hidden or "Copy of" tabs are ignored (LOW) when a visible tab covers the category. Writes `<outputs>/<Period>/1_Validation/<Period>_Intake_Data_Validation_Report.xlsx` and `<outputs>/<Period>/_handoff/validation.json`. The fiscal year comes from the `00_Company_Config` tab, else `income_year_start_month` in the client's `Client-Profile.json`, else the Bangladesh income year (July-June, flagged for confirmation). |
| Phase 8 | `python scripts/verify_workbook.py <workbook.xlsx>` | Excel full recalculation, formula-error scan with cell addresses, articulation/tie-out rows, and the formula-driven audit (`scripts/qa/xlsx_audit.py`). Exit 3 = no desktop Excel, so do this check manually and say so. |
| Any Excel output | `python scripts/qa/xlsx_audit.py <workbook.xlsx or folder>` | Firm rule: every number is an input or a formula. Flags any typed number that is not input-styled (blue text, or the pale-yellow input fill) and not on a declared input / data tab (`config/xlsx-input-tabs.json`), and any constant typed inside a formula (other than 0, 1, 2, 0.5 and function arguments). |
| Phase 8 | `python scripts/render_deck.py <deck.pptx>` | One PNG per slide in `_deck_preview/`. Read every PNG for the visual QA pass. |
| Phase 8 | `python scripts/final_qa.py --period P --currency CCY --module Review [--period-text ..] [--basis ..] --expect "Revenue=1,234,567" ...` | Checks for placeholder text, checks that currency, period and basis are stated on every deliverable, and that the headline figures match between memo and deck. |
| Phase 9 | `python scripts/build_signoff.py --spec <outputs>/<Period>/_work/signoff_inputs.json` | Writes `<Period>/5_Signoff/<Period>_QA_Reconciliation_and_Signoff.xlsx`: control totals for the client to tick against their own systems, the cycle's built-in check results, every MEDIUM/LOW judgment call with an Agree / Correct dropdown, open items, and a sign-off block. Re-building the same period keeps the client's entries. |
| Phase 9 / next cycle | `python scripts/build_signoff.py --check <outputs>/<Period>/5_Signoff/<Period>_QA_Reconciliation_and_Signoff.xlsx` | Reads the client's completed copy back: CHECK figures, corrections, unanswered questions, open items, decision. Exit 0 = signed off clean, 1 = items to action, 2 = not filled in yet. |

The profiler's output is the **starting point** for triage, not the final word. Claude still reviews
anything that isn't HIGH, reads any docx/pdf/pptx the profiler lists as "needs extraction", and adds the
structural tie-outs the script can't do: BS balances, CF reconciles, headcount ties to payroll. To put
those results into the report, re-run the profiler with `--notes`.

**Robustness rules (every cycle):**
- Never modify, move, or delete the input file(s).
- Never overwrite a *different* period's deliverables. Re-running the *same* period replaces its files.
  Write every deliverable through `brlib.safe_save` (temp file, then atomic replace). That way Drive
  never syncs a half-written file, and a deliverable the user has open in Office gets a timestamped
  copy instead of crashing the cycle.
- Cycle-specific build scripts go in `<outputs>/<Period>/_work/`, next to the data and outside the
  git repo. Never put them in `scripts/`. Two worked examples show the structure:
  `scripts/reference/bd_sample_fy2026/` (the Bangladesh practice client: BDT, 30 June income year, an EPZ unit in
  USD, the Statutory & Tax (BD) tab -- **start a Bangladeshi cycle from this one**) and
  `scripts/reference/meridian_fy2025/` (international: USD, calendar year, mixed standards). Copy their *structure*,
  but **never reuse their hardcoded facts, figures, entity codes, or narrative** in another cycle. Their
  `common_paths.py` finds the project folder from `_work/` (or `BR_PROJECT` when outputs live on Drive).
- If `verify_setup.py` reports the Drive root unreachable, tell the user before falling back to local
  folders. Don't let deliverables land somewhere they won't see without saying so.

## Autonomy doctrine — read this before every cycle

The default mode is **run the full cycle to a complete draft in one pass**, not stop-and-check at every step. Stalling repeatedly on low-stakes questions defeats the purpose of automation; silently guessing on high-stakes ones defeats the purpose of rigor. Resolve this with confidence tiers, applied at every judgment point in every phase below:

- **HIGH confidence** (the evidence is unambiguous — e.g., a column literally headed "Revenue," a date format confirmed by a day-value >12): proceed silently, log the decision in the workbook's Assumptions & Judgment Log (Phase 6), move on.
- **MEDIUM confidence** (a reasonable, defensible call, but a genuine alternative reading exists): proceed with the most defensible interpretation, log it prominently, and surface it in the final summary as something to glance at — but do not stop the pipeline for it.
- **LOW confidence** (the file, figure, or period genuinely could not be resolved with reasonable defaults — e.g., an unclassifiable file with no matching category, a number that would flip a red flag depending on which reading is right): this is the one tier that stops and asks. Batch every LOW-confidence item from the whole cycle into a single round of questions at the point they're discovered, rather than interrupting repeatedly.
- **Materiality override:** even a HIGH-confidence item gets treated as if MEDIUM if it's large enough to flip a red-flag threshold (Phase 5) or change a headline KPI's direction — a confidently-read wrong number is worse than an uncertain one, precisely because nothing will flag it later.
- **Never silently fabricate.** A gap gets a documented, reasonable default and a flag, or an explicit "not available this cycle" — never a plausible-looking invented figure.
- **One deliberate exception to "run in one pass":** Phase 2.5 below is a hard checkpoint. The pipeline always stops there and waits for the user before consolidating anything into the history workbook — this is not a LOW-confidence judgment call, it applies every cycle regardless of confidence tier.

## Phase 0 — Standing setup (once per business, revisited only when something structural changes)

0. **Fast-path check, every cycle, before reading anything else.** Look for an existing history workbook in the resolved outputs folder. If one exists and this cycle carries no flagged structural change, read its **Config & Setup** tab directly (`references/deliverable-templates.md`) for the reporting currency, fiscal year convention, accounting standard, thresholds, and consolidation methodology, and skip straight to Phase 1 — do not re-read the reference files in steps 1-4 below. Fall through to the full setup below only on a genuine first cycle for this business, or when a structural change is being declared this cycle.
0a. **Prior period's sign-off, every cycle.** If the previous period's sign-off file exists (`<outputs>/<Period>/5_Signoff/<Period>_QA_Reconciliation_and_Signoff.xlsx`, or `<Period>_Reconciliation_and_Signoff.xlsx` directly in the outputs folder for runs before Nov 2026), run `build_signoff.py --check` on it. Tell the user in one line whether it was signed off. Carry every unresolved item (CHECK figure, "Correct this", "Need more info", open item) into this cycle: treat a correction as a confirmed instruction for this cycle's treatment and log it in the Judgment Log, and list still-open items on this cycle's Open Items tab. A prior period that was never reviewed is not a blocker; say so and continue.
1. **Locale & standards configuration.** Read `references/locale-and-standards-config.md`. Confirm once, per business (or per entity if consolidating multiple): reporting currency, fiscal year convention, accounting standard (US GAAP / IFRS / local GAAP, including IFRS for SMEs), and the number/date format conventions to use in output. **For a Bangladeshi client, also read `references/bangladesh/frameworks.md` (project root, shared by all modules): IFRS as adopted by the Financial Reporting Council is the default, IFRS for SMEs is used by some non-PIE private companies, the income year runs 1 July to 30 June, and WPPF and turnover tax change the profit-before-tax and tax lines.** This is the configuration most likely to silently corrupt a global user's numbers if skipped — do not infer it from the first file alone without checking it explicitly at least once.
2. **Taxonomy.** Read `references/chart-of-accounts-kpi-taxonomy.md` — a default P&L / balance sheet / cash flow / revenue-driver / headcount taxonomy and KPI list, with GAAP/IFRS variant notes. Confirm or edit once; treat the agreed version as fixed across cycles so comparability isn't broken by silent redesign.
3. **Thresholds.** Read `references/red-flag-thresholds.md` — defaults are materiality-scaled (percentage- and standard-deviation-based) rather than fixed dollar amounts, so the same configuration works for a business of any size or currency. Confirm or adjust once.
4. **Multi-entity/currency setup, if applicable.** If more than one entity or currency is involved, read `references/multi-currency-multi-entity-consolidation.md` and confirm the consolidation methodology once. This includes the per-entity consolidation method (full / full with NCI / equity / proportionate) from `Ownership %` and `Consolidation Method`, and any entity with a different fiscal year-end.
4a. **Business model & KPI pack.** Read `references/industry-kpi-packs.md`, pick the pack(s) per entity or segment from the revenue and cost evidence, and confirm once. Record the selection on Config & Setup.
4b. **Debt & covenant register, if the business has borrowings.** Record each facility's limit, maturity and covenant definitions (from `08_Debt_Covenants` or the user) on Config & Setup, so Phase 4 can test headroom every cycle without re-asking.
5. **History workbook.** Create the master workbook with the taxonomy and configuration built in (including the Config & Setup tab) but no period data yet.
6. **Log structural changes going forward.** Any later change to the taxonomy, thresholds, or locale configuration gets dated and logged with a reason, in both the workbook's Config & Setup tab and the Assumptions & Judgment Log — silent, undated changes are what make multi-year trend data untrustworthy, and an undated change is also what would force every future cycle back onto the full setup path unnecessarily.

## Phases 1-2.5 run inside a fresh `general-purpose` agent, then pause for the user

Delegate Phases 1, 2, and 2.5 below to a fresh agent via the Agent tool with `subagent_type: "general-purpose"`,
rather than running the raw file parsing in the main thread — this keeps the main orchestrator thread's
context lean across many cycles, since raw spreadsheet contents never need to pass through it. This agent
stops after Phase 2.5 and does **not** touch Phase 3 (consolidation) yet — see the checkpoint below.

**History note (do not reintroduce):** this used to delegate to a dedicated custom subagent,
`business-review-data-processor` (`.claude/agents/business-review-data-processor.md`). That file has
been removed. On this project's Windows/Claude Code setup, a custom subagent whose frontmatter declares
`tools: Bash` silently receives **no shell/code-execution tool at all** — the allowlist resolver doesn't
map the literal string `Bash` to the platform's actual shell tool (`PowerShell` on Windows), and there is
no error, just a subagent that reports itself blocked on the first binary file it tries to open.
Confirmed by direct test: a fresh `general-purpose` agent (which is granted *all* tools rather than a
named allowlist) has no such problem and gets working shell access immediately. Do not recreate a custom
`.claude/agents/*.md` subagent for this skill's Phase 1-3 work — use `general-purpose` with the
self-contained prompt below instead.

**What to put in the spawn prompt**, every cycle (this agent starts cold with no memory of this
conversation, so the prompt must be fully self-contained):

- Instruct it to read `.claude/skills/business-review-automation/SKILL.md` in full first, for the
  autonomy doctrine (HIGH/MEDIUM/LOW confidence tiers) and the exact rules for Phases 1, 2, 2.5, and 3 —
  treat that as the authoritative process spec.
- Tell it which reference files to read and when: `references/standard-input-file-templates.md` and
  `references/file-triage-guide.md` always (Phase 1 schema matching and fallback classification);
  `references/chart-of-accounts-kpi-taxonomy.md` and `references/red-flag-thresholds.md` always (it
  needs the concrete structure/values, not just a summary); `references/complex-scenarios-playbook.md`
  always (sections 1–9: source-of-truth hierarchy, data-shape traps, group structure, currency,
  liquidity, earnings quality, revenue, tax, and plan scenarios); `references/multilingual-term-tables.md`
  only if a file's language isn't otherwise resolved; `references/multi-currency-multi-entity-consolidation.md`
  only if multi-entity/currency.
- Give it: the resolved inputs folder path, the resolved outputs folder path, the Phase 0 configuration
  (freshly confirmed this cycle, or read from the workbook's Config & Setup tab via the Phase 0 fast
  path), and whether a structural change was declared this cycle.
- Tell it to run `python scripts/profile_inputs.py` first (see Tooling) and to use its classification,
  gaps, and checks as the triage baseline. It then reviews anything that isn't HIGH, adds its own
  findings, and re-runs the profiler with `--notes` so the final report contains them.
- Tell it to run Phase 1 (file triage & locale-aware parsing) over the one file in the inputs folder —
  its tabs if it's an Excel workbook, or its extracted tables/sections if it's a docx/pdf/pptx (if more
  than one file is somehow present this cycle, triage all of them the same way rather than erroring) —
  then Phase 2 (validation & anomaly detection) against the parsed data and the existing history workbook
  if one exists, and Phase 2.5 (produce the standalone Data Validation Report — see below) — **then stop.**
  Tell it explicitly not to start Phase 3 (consolidation) or touch the history workbook's period data yet;
  it should hold the parsed data in its own context so it can resume Phase 3 later without re-parsing.
- Tell it explicitly **not** to return raw spreadsheet rows, full file dumps, or a step-by-step restating
  of its parsing work. It should return only: a File Log summary (one line per input file — classified
  as, confidence tier, fate: used/flagged/unclassified); the Judgment Log entries it drafted so far this
  cycle; any genuine LOW-confidence items worded ready for the batched question round; and the Data
  Validation Report's file path plus a short summary of what it found.

**Checkpoint — do not skip.** Present the Data Validation Report's summary (and any batched LOW-confidence
questions) to the user in the main thread and wait for their go-ahead or corrections — a missing file
supplied, a triage call overridden, a flagged gap acknowledged as expected. Do not proceed to Phase 3 on
your own judgment, even at HIGH confidence across the board; this checkpoint is unconditional, per the
autonomy doctrine's one deliberate exception above.

Once the user responds, resume the *same* Phase 1-2.5 agent via SendMessage (not a fresh agent — it
already holds the parsed data). SendMessage may be a deferred tool, so load it with ToolSearch first.
If the agent can't be resumed (session restarted, agent gone), spawn a fresh `general-purpose` agent
instead. Give it the same self-contained prompt plus `<outputs>/<Period>/_handoff/validation.json`, the Judgment Log
entries returned earlier, and the user's corrections, so it re-parses with the triage already settled
rather than re-deriving it. Tell the agent to proceed with Phase 3 (consolidation — append the validated
period, applying the confirmed Phase 0 configuration exactly as given, never re-deriving it, and folding
in any corrections the user just gave), then write/update the workbook's **Config & Setup**, **File Log &
Lineage**, **Assumptions & Judgment Log**, and **Taxonomy Map** tabs plus the financial-statement tabs,
per `references/deliverable-templates.md`. Create the workbook fresh if this is the first cycle; otherwise
update the existing one in place. If a structural change was declared, log it with a reason and today's
date in both the Config & Setup tab and the Judgment Log. Have it return the same kind of summary as
before (File Log, Judgment Log entries, workbook file path, confirmation Phase 3 completed) — still no raw
spreadsheet rows.

Continue Phases 4-8 in the main thread using that report and the updated workbook — never pull the raw
spreadsheet contents back into the main thread. If delegation still somehow reports itself blocked on a
tool-access issue, fall back to running Phases 1-3 directly in the main orchestrator thread rather than
retrying the same delegation (the checkpoint still applies: pause after Phase 2.5 and wait for the user
before consolidating).

## Phase 1 — File triage & locale-aware parsing (every cycle, run independently to completion)

0. **Confirm what arrived.** The expected input is one file: a multi-tab Excel workbook is the primary case, with a docx, pdf, or pptx also accepted (see "Non-Excel single files" in `references/standard-input-file-templates.md`). If it's a workbook, each tab is triaged independently as its own candidate category below; if it's a docx/pdf/pptx, extract its tables/figures first, then triage each extracted block the same way. **A Tally export (`.xml`, or an Excel sheet laid out Particulars / Debit / Credit) or a PDF trial balance with a text layer is read by `scripts/tb_import.py`** (the profiler does this itself): review its TB-import checks in the Data Validation Report, treat every MEDIUM mapping as a MEDIUM item and every LOW one as a question for the batched round, and never run the cycle on a Tally TB with Opening Stock but no closing stock (ask for the Stock Summary figure). Tally balances are closing balances, so income and expense are year to date: the month's activity is this TB less last month's. A scanned PDF (no text layer) stays with you to read, at LOW confidence.
1. Check whether the workbook's tabs (or the non-Excel file's extracted sections) match the concrete schemas in `references/standard-input-file-templates.md` — a match gives HIGH confidence by construction. If they don't match exactly, fall back to the content-based heuristics in `references/file-triage-guide.md`. Assign a confidence tier per the doctrine above either way.
2. **Parse numbers and dates according to the file's own internal evidence, not assumption.** Detect decimal/thousands-separator convention and date-component order from patterns within the file itself (see `references/locale-and-standards-config.md` for the detection heuristics); fall back to the Phase 0 locale configuration only when the file itself is ambiguous, and log that fallback as a MEDIUM-confidence assumption.
3. Detect the file's currency and unit scale (actual / thousands / millions / regional conventions like lakhs or crores) from headers or note fields where present; if genuinely absent, assume the Phase 0 reporting currency and flag as an assumption.
4. Map classified line items into the fixed taxonomy. New or unrecognized line items get a MEDIUM-confidence best-fit placement and a log entry, not a silent drop and not a pipeline stop, unless the item is large enough to trigger the materiality override.
5. If a tab or extracted section doesn't match any category, or an expected category has no data this cycle, note it plainly in the File Log and proceed with the rest of the cycle — a gap in one category should not block the rest of the review. This is routine (not an error) when the input is a non-Excel single document that was never going to cover all eight categories.
6. If file content is in a language the classification heuristics don't cover with reasonable confidence, consult `references/multilingual-term-tables.md` where it reaches HIGH/MEDIUM confidence; anything left is a LOW-confidence item for the batched question round, and once resolved for one cycle, reuse that entity's mapping key in every future cycle rather than re-asking.
7. **Normalize the data's shape before using any figure.** Work through `references/complex-scenarios-playbook.md` section 2 for each tab: YTD-cumulative to period activity, drop subtotal rows, unpivot months-as-columns, normalize the sign convention, apply unit scale, treat Excel error cells as missing, exclude scratch/hidden duplicates and future-dated actuals. The profiler's ⚙ checks tell you which of these fired. Re-run the debit=credit and balance checks *after* normalizing; a shape fix that makes them pass is the confirmation.

**Budget from the Plan module.** If the client's file has no budget tab, `profile_inputs.py` looks for an approved
Plan budget (`<outputs>/<plan engagement>/_handoff/budget.json`) covering the review's months. If it finds one, it
marks `05_Budget_Forecast` Present ("Plan module budget …, approved by … on …"). Cycle scripts then read it with
`brlib.plan_budget_rows(outputs, periods)`: the same row shape as the budget tab, each row carrying its `_source`.
Say in the memo which budget version the review compares against. A budget tab in the client's own file always
wins over a Plan budget.

## Phase 2 — Validation & anomaly detection

- **Structural checks:** P&L flows into the retained-earnings rollforward; balance sheet balances; cash flow reconciles to the reported cash position; headcount file total ties to the payroll/opex line it should drive. An interim or pre-close trial balance will often fail the balance-sheet-balances check until current-period earnings are rolled into retained earnings — treat that specific imbalance as an expected unclosed-earnings adjustment to make, not a red flag, and confirm the balance check passes only after making it.
- **Continuity check:** any account, department, entity, or segment present last cycle and absent this cycle is flagged — the model never assumes whether that's a real discontinuation, a rename, or a data gap.
- **Restatement handling:** if a file revises a prior period's previously-reported figures, keep both the "as previously reported" and "as restated" values visible in the history workbook rather than overwriting history silently — a global multi-user tool has to assume restatements will happen and be auditable when they do.
- **Statistical anomaly detection, not just fixed thresholds:** once enough history exists (roughly 6+ periods), flag values that deviate materially from the trailing trend (mean and spread), in addition to the fixed materiality-scaled thresholds from Phase 0 — this catches issues a flat percentage threshold misses on unusually stable metrics, and avoids over-flagging on metrics that are normally volatile.
- **Duplicate and double-count checks:** watch for the same transaction or balance appearing in two source files (common when both a GL export and a sub-ledger detail file are provided).
- **Conflicting sources:** when two inputs give different figures for the same thing (GL vs roster cost, GL vs bank cash, the two sides of an intercompany balance), resolve with the source-of-truth hierarchy in `references/complex-scenarios-playbook.md` section 1 *before* raising a question. Escalate to LOW only under that section's escalation test.
- **Complex-scenario scan:** run through playbook sections 3–9 (group structure, currency stress, liquidity and going-concern indicators, earnings quality, revenue complexity, tax and cost, plan complexity). For each scenario detected, apply its default, assign its tier, and draft the Judgment Log entry now, so the Data Validation Report shows the full picture at the checkpoint.

## Phase 2.5 — Data Validation Report & checkpoint (every cycle — the pipeline always pauses here)

Before any data is consolidated into the history workbook, produce a standalone **Data Validation
Report** (`.xlsx`, one sheet, `openpyxl`), written by `profile_inputs.py` to
`<outputs>/<Period>/1_Validation/<Period>_Intake_Data_Validation_Report.xlsx`. This is a distinct
file, not a tab buried inside the history workbook — the point is that it can be opened and skimmed in
seconds, before the full workbook/memo/deck exist, so the user can catch a data problem while it's still
cheap to fix. It covers:

- **Expected vs received:** every standard input category (`references/standard-input-file-templates.md`)
  against what actually arrived this cycle — Present / Missing / Unrecognized, with the matched tab name
  (or extracted section, for a non-Excel file) and Phase 1 triage confidence tier for each present category.
- **Coverage per file:** entities, periods, and row counts found in each received file.
- **Cross-file entity/period gaps:** any entity, period, account, or department present in one file but
  absent in another where it would normally be expected — e.g., an entity with a full year of GL data but
  zero budget rows. Name it explicitly; don't fold it silently into an average or a lower confidence tier
  on some other line.
- **Structural check results from Phase 2:** balance sheet balances, cash flow reconciles, headcount ties,
  continuity check, restatement flags, duplicate/double-count flags — pass/fail per entity/period.
- **Every LOW-confidence item** discovered so far, batched per the autonomy doctrine, plus any
  MEDIUM-confidence call material enough to be worth a second look before it propagates further.

**This is the one unconditional checkpoint in the cycle** (see the autonomy doctrine above). Stop here
regardless of confidence tier — even an all-HIGH-confidence cycle still pauses, because the point of this
report is letting the user catch something the automation itself would have no reason to flag (e.g., a
file they meant to include but forgot to export). Present the report's summary to the user and wait for
their go-ahead or corrections before continuing to Phase 3.

## Phase 3 — Consolidation into the history workbook (multi-entity/currency aware)

- Append the validated period to the running master workbook.
- If multiple entities/currencies are involved, apply the confirmed methodology from `references/multi-currency-multi-entity-consolidation.md`: translate at the appropriate rate basis (spot for balance sheet, average for P&L, under the current-rate method unless configured otherwise), eliminate identifiable intercompany transactions, and disclose plainly if intercompany data wasn't available to fully eliminate.
- Apply each entity's consolidation method: full; full with non-controlling interest (NCI share of net income and equity shown separately); equity method (one-line share of profit and investment balance, excluded from group revenue/opex/headcount/cash KPIs); or proportionate. See `references/multi-currency-multi-entity-consolidation.md`.
- Flag entity changes mid-period (acquisition, divestiture, new subsidiary) explicitly, and show an organic/like-for-like view alongside the as-reported consolidated view where the data supports it. A disposal of a major line of business is presented as discontinued operations, with all KPIs on continuing operations (playbook §3.5).
- If multi-currency, also compute constant-currency results (playbook §4.4), so every growth and budget variance can be split into operational vs FX.
- Recompute MoM/QoQ/YoY and actual-vs-budget views automatically — this should never require being re-specified each cycle.

## Phase 4 — Driver-based analysis

- Revenue: new business, expansion/upsell, churn/contraction, and price vs. volume where the data supports it.
- Opex: headcount-driven vs. non-headcount cost, by department, with hiring/attrition detail.
- Margin: a bridge from prior to current period isolating price, cost, mix, and one-time effects.
- Cash: operating cash generation vs. reported net income, burn rate, runway.
- Balance sheet: working-capital trend, leverage, covenant-relevant ratios.
- **Earnings quality:** an Adjusted EBITDA bridge from reported operating income, one sourced line per add-back. Flag "non-recurring" items that recur, capitalization shifts, provision releases, and cutoff signals (playbook §6). The reported figure always leads; the adjusted one never replaces it.
- **Liquidity & solvency:** runway on unrestricted cash plus undrawn committed facilities, against a burn normalized for financing flows and one-offs. Covenant headroom per the facility's own definitions. Debt maturities within the runway window. Every going-concern indicator present, listed factually, with no conclusion drawn (playbook §5).
- **Industry pack KPIs:** compute the KPIs from the pack(s) selected in Phase 0 (`references/industry-kpi-packs.md`), only where their inputs were provided.
- **Standard-awareness:** if entities on different accounting standards are being rolled up (e.g., one subsidiary under IFRS, another under US GAAP), flag known divergence points that commonly distort a combined view — lease capitalization, revenue-recognition timing, R&D/development cost capitalization, inventory valuation method — rather than presenting a blended number as if it were prepared on one consistent basis.

## Phase 5 — Insight generation & red-flag scan

- Rank the largest movers by dollar impact relative to their own base (e.g., % of revenue or % of the relevant line), not by raw dollar size alone — this is what makes the ranking meaningful across companies of very different scale.
- Run every metric against both the fixed materiality-scaled thresholds and the statistical trend check from Phase 2; anything tripping either gets a place on the list regardless of how it would otherwise rank.
- Draft the one-line "why" for each flagged item, tied to the Phase 4 driver analysis, and reuse this narrative in both the memo and the deck rather than redrafting it twice.
- Carry forward any prior-cycle flag that hasn't improved and say so explicitly — repetition without progress is itself the finding.
- **Prioritize when there are many flags** (playbook §10). Score each one; collapse related flags into storylines; look explicitly for the interactions that hide the real finding (financing × burn, FX × budget, capitalization × margin, acquisition × organic growth). Lead the memo summary and the deck with at most 5 ranked storylines. Liquidity, solvency, covenant and data-integrity issues always rank above performance issues. Nothing is dropped: the rest go to the Red Flags tab and a memo appendix.

## Phase 6 — Generate the three deliverables

Generate the files with `openpyxl` (.xlsx), `python-docx` (.docx), and `python-pptx` (.pptx). If the session lists the `xlsx`, `docx`, or `pptx` skills, load them first for their formatting guidance. Write the build scripts for this cycle to `<outputs>/<Period>/_work/`, following the structure in `scripts/reference/meridian_fy2025/`. The memo and deck builders use the shared Reporting library (`scripts/report/docx_kit.py`, `pptx_kit.py`), branded from `config/firm-profile.json`, and carry the module stamp from `scripts/report/stamp.py`: the model builder writes the workbook first, and the memo and deck builders then read figures *from that model*, never typing them separately. Every figure and narrative fact must come from this cycle's data. Structure templates, including the workbook's required **Assumptions & Judgment Log** tab, are in `references/deliverable-templates.md`.

- Every financial figure in every deliverable states its currency (code, not just symbol, given a global audience — "1,234 USD" not just "$1,234") and the accounting basis it was prepared under.
- Dates use an unambiguous format in every output (e.g., "31 Mar 2026," never a bare numeric date that could be read two ways).
- Number formatting in outputs follows the Phase 0 configuration, not the format any particular source file happened to arrive in.
- The workbook's Assumptions & Judgment Log lists every MEDIUM- and LOW-confidence call made this cycle, so a human reviewer can audit the automation's judgment without redoing the work.
- Never re-derive in the memo or deck a number the workbook already computed — pull it forward.

**Report language (Bangla for owner-managed clients).** If the client's `Client-Profile.json` has
`"report_language": "bn"`, or the user asks for Bangla, write the memo and deck in Bangla. The workbook stays in
English. Read `references/bangladesh/bangla-reporting.md` first.
- **Setup:** build `L = Lang.for_engagement(<engagement root>, firm_profile())` from `scripts/report/i18n.py`. Pass
  it to the kits: `MemoDoc(profile, lang=L)` and `Deck(profile, footer, lang=L)`. They set the Bangla font and the
  complex-script bold and size; without that, Bangla loses its bold in Word.
- **Numbers:** format every figure with `L.money`, `L.big` (crore), `L.pct`, `L.x`, `L.fy` and `L.date`: Bangla
  digits, lakh grouping, income years as ২০২৫-২৬. Write currency as টাকা in Bangla text.
- **Wording:**
  - Use the catalog wording in `config/report-language/bn.json` (via `L.tr`) for every label it has, and the term
    table in the reference for anything else, so the monthly pack uses the same terms as the plan.
  - Write the cycle-specific narrative directly in plain Bangla, in short sentences.
  - Keep EBITDA, DSCR, VAT and similar acronyms in Latin letters.
- **Disclaimers:** use `L.disclaimer(profile, key)`. Until the firm approves the Bangla wording, the English
  original follows it.
- **Files and QA:**
  - Name the files with a `_BN` suffix.
  - Render the deck (Phase 8) and look at it: Bangla text needs about 15% more room than English.
  - Tell the user that the Bangla wording is the agent's draft until the firm's reviewer signs off the catalog.

## Phase 7 — Scale depth to cadence

- **Monthly:** flash review — KPI dashboard, top movers, red flags, lighter deck (5-7 slides). The workbook is still fully updated; this is where the compounding trend value gets built even though the monthly output itself is light.
- **Quarterly:** the full three-deliverable package at full depth, plus quarter-over-quarter and quarter-to-date-vs-plan.
- **Annual:** full package plus a multi-year trend section, a strategic narrative, and explicit flags for where this year's actuals should change next year's budget assumptions.
- **First cycle covering a full prior year in one batch** (e.g. onboarding a business mid-year with all months-to-date supplied at once): populate every period into the history workbook as usual, but generate only the deliverables for the *most recent completed period* at its natural cadence — don't generate a separate report per historical month. Note plainly in the memo/deck that trend lines cover a backfilled history, not periods reviewed as they occurred.

## Phase 8 — QA (every cycle, before anything is delivered)

Run the three Phase 8 scripts from Tooling. A FAIL means fix the cause and re-run; never just report it
and deliver anyway. For `final_qa.py --expect`, take each headline figure (revenue, net income, ending
cash, plus any KPI on the title slide) *from the workbook* and format it exactly as the memo and deck
print it.

- [ ] `verify_workbook.py` PASS: zero formula errors, every articulation check within tolerance, and the formula-driven
      audit PASS -- raw records (GL, bookings, roster, bank lines) on data tabs in blue; every aggregate, movement,
      translation and count is a SUMIFS / COUNTIFS / lookup formula over them, never a value computed in Python and
      pasted in (blue styling on a computed value is still a violation, even if the audit cannot see it)
- [ ] `render_deck.py` run and every slide PNG viewed: no overflow, overlap, clipped chart, or placeholder
- [ ] Memo has been checked against the workbook for numerical consistency
- [ ] **Cross-document check:** `final_qa.py --expect ...` PASS, so headline figures in the deck and memo match the workbook exactly
- [ ] `final_qa.py` PASS: currency, fiscal period, and accounting basis are stated explicitly on every deliverable
- [ ] `scripts/qa/check_attribution.py <outputs>/<Period>` PASS: every deliverable stamped, every log row has a Module, manifest complete
- [ ] Every MEDIUM/LOW-confidence judgment call this cycle appears in the Assumptions & Judgment Log
- [ ] FX rates and consolidation methodology used (if applicable) are documented and consistent with Phase 0 configuration
- [ ] Every file received this cycle has a stated fate in the File Log: used, flagged, or explicitly unclassified — nothing silently dropped
- [ ] The Data Validation Report (Phase 2.5) was generated, presented to the user, and the pipeline actually paused for their response before Phase 3 ran — not skipped even on an all-HIGH-confidence cycle
- [ ] Every LOW-confidence item from Phase 1-5 was either resolved via the batched question round or explicitly carried as an open flag into the deliverables — never silently dropped because it was inconvenient to resolve
- [ ] Every ⚙ data-shape or group-structure finding in the Data Validation Report has a matching Judgment Log entry stating the treatment applied
- [ ] If NCI, equity-method, discontinued or acquired entities exist: net income attributable to parent vs NCI, the equity-method line, continuing vs discontinued, and organic vs reported are each shown
- [ ] If multi-currency: constant-currency growth and the FX impact are shown alongside reported growth
- [ ] Adjusted figures (Adjusted EBITDA etc.) reconcile line by line to the reported figure, which is presented first
- [ ] Going-concern indicators and covenant headroom are stated whenever any indicator is present; liquidity issues rank above performance issues in the executive summary

## Phase 8b — History hand-off to the Plan module (every cycle)

Write `<outputs>/<Period>/_handoff/history.json` so a budget or forecast can start from this review:
- **Single entity, single currency:** `python scripts/review/export_history.py --input <file> --period <Period>`.
- **Consolidated group:** the cycle model writes it in the same schema: monthly P&L by Review category with
  depreciation split out, a month-end balance sheet mapped to the Plan opening lines, and the closing balance sheet
  with current-year earnings closed to retained earnings.

Any LOW item it reports (unmapped balance, balance sheet not balancing) goes to Open Items.

## Phase 9 — Reconciliation & Sign-off (every cycle, after Phase 8 passes)

A test dataset has an answer key; a real client's file doesn't. This file is the real-data substitute:
it lets the client prove the review against figures they already trust, and records their approval. It
is generated every cycle, real or test data, and is the last file written.

1. **Write the spec** `<outputs>/<Period>/_work/signoff_inputs.json` from the build scripts, reading every
   value *from the finished model workbook* (never retyped). Schema and the minimum control-figure list are
   in `references/deliverable-templates.md` ("Reconciliation & Sign-off"). In short:
   - **figures:** per entity, in its own currency, the totals the client can read straight off that
     entity's accounting system, bank or payroll (revenue, net income, closing cash, total assets, period-end
     headcount); then the group totals in the reporting currency; then any covenant ratio. Each with the
     model cell it came from and where the client finds their own figure. If the client already gave
     control totals in conversation, put them in `client_value`.
   - **checks:** the results of the structural tie-outs and the Phase 8 scripts (PASS / WARN / FAIL with detail).
   - **judgments:** every MEDIUM and LOW call, with the treatment applied and its effect. Omit the key to have
     the script read them from the model's Assumptions & Judgment Log tab.
   - **open_items:** every LOW item carried open, and anything else the data could not resolve.
2. Run `python scripts/build_signoff.py --spec ...`.
3. **Deliver** all five files and tell the user, in plain words, that the sign-off file is theirs to complete:
   type their own figures into the yellow cells, answer each judgment call, sign, save it in place, then say
   "check the sign-off for <Period>". Do not wait for this before ending the turn: unlike Phase 2.5 it is not
   a blocking checkpoint, because the client may take days.
4. **When the client returns it,** run `--check`. For every CHECK figure, find the cause before changing
   anything: the review's error (fix and rebuild), the export missing data (ask for a corrected file), or a
   legitimate difference such as the client's own consolidation using different rates (explain it in the
   comment and the Judgment Log). Apply every "Correct this" as a confirmed instruction, answer every "Need
   more info", then rebuild the affected deliverables for the same period, re-run Phase 8, and rebuild the
   sign-off file. The rebuild keeps the client's entries and resets only the decision, so they re-approve the
   changed numbers.

Never edit the client's entries (their figures, responses, comments or decision) yourself, and never mark a
figure PASS that the client hasn't entered.

## Output format

Five files per cycle: a `.xlsx` Data Validation Report (Phase 2.5, generated first, before the checkpoint),
then — once the user has responded to that checkpoint — the three main deliverables: `.xlsx` (full model),
`.docx` (executive memo), `.pptx` (board deck), and finally the `.xlsx` Reconciliation & Sign-off file
(Phase 9) for the client to complete.

**Layout and attribution (Advisory Suite, design spec section 4).** Every cycle writes into one engagement
folder, one sub-folder per module, so it is always clear which part of the agent produced what:

```
<outputs>/<Period>/1_Validation/<Period>_Intake_Data_Validation_Report.xlsx     Intake module
<outputs>/<Period>/2_Review/<Period>_Review_Model_<CCY>.xlsx                     Review module
<outputs>/<Period>/2_Review/<Period>_Review_Memo_<CCY>.docx, _Review_Deck_<CCY>.pptx   Reporting (from Review)
<outputs>/<Period>/5_Signoff/<Period>_QA_Reconciliation_and_Signoff.xlsx         QA module
<outputs>/<Period>/_handoff/validation.json, manifest.json                        hand-offs and run record
<outputs>/<Period>/_work/                                                         this cycle's build scripts
```

- Every deliverable carries a stamp line (`Prepared by: <Module> module v1.0 ...`; memo footer, first and
  last slide, workbook cover tab).
- The Judgment Log and File Log have a **Module** column (Intake for triage, structure, locale and
  source-conflict calls; Review for analysis and presentation calls).
- Each build step appends to `_handoff/manifest.json` (`brlib.append_manifest`).
- Phase 8 adds `python scripts/qa/check_attribution.py <outputs>/<Period>`, which must PASS.

Runs before Nov 2026 used a flat layout (`<Period>_Business_Review_<CCY>.xlsx` directly in the outputs
folder). Leave them where they are; the QA scripts still read them.
