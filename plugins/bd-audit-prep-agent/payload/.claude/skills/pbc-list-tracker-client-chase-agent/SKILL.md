---
name: pbc-list-tracker-client-chase-agent
description: Generates PBC lists from audit programs (single-entity or group/component), tracks receipt across Drive and inbox, drafts phase- and materiality-aware chase emails, enforces confidentiality and data-privacy gates, and maintains a live dashboard. Use when the user asks to build a PBC list, chase outstanding client documents, update the tracker, onboard a new component/entity mid-engagement, or check PBC status.
---

# PBC List Tracker & Client Chase Agent

Full methodology: `docs/pbc/skill-workflow.md`. Full data contracts: `docs/pbc/io-spec.md`.
Known gotchas and non-negotiable rules: `CLAUDE.md` at the repo root — read it
before running anything in this skill.

This skill wraps a set of deterministic Python modules (`src/audit_suite/pbc/`) with the
judgment calls that only Claude should make. **The scripts decide what's
mechanically determinable; you decide everything that depends on actually
understanding content, and you always hold the line on the rules below even
when a script doesn't check for you.**

## Knowledge base (read before any judgment)

1. Read the engagement's jurisdiction and frameworks from `Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx`
   (Country, Auditing standards, Local standards name, Accounting framework). If they are missing, ask the user
   before starting. Then read `knowledge/REGISTER.md` (the rows for that jurisdiction, then the international rows), `knowledge/03_PBC_Requests.md` and any documents in `knowledge/firm/`.
2. Where they disagree with your general knowledge, follow them: they record the edition and effective date
   in force, checked against official sources. Firm methodology overrides both.
3. **Bangladesh (Country = BD):** check that `Input/03_PBC_Requests/audit_programs/` holds an
   `<Entity>_BD_Statutory_Audit_Program.xlsx` for each Bangladesh entity (from
   `templates/03_PBC_Requests/BD_Statutory_Audit_Program.xlsx`, rows that don't apply deleted, due dates set).
   If it is missing, tell the user before building the list: the area programs alone leave out the statutory
   requests (RJSC, tax, VAT, WPPF and so on). Never add those items to the list yourself without that file.
4. Choose the standard edition from the period under audit (e.g. ISA 240 (Revised) applies to periods beginning
   on/after 15 Dec 2026), and name it, with its effective date, in the deliverable's basis section.
5. State in the deliverable which register date you relied on ("Knowledge register reviewed 2026-11-04").
   If a standard you rely on is marked **Unverified** or **Changing**, or the register is past its "Next review
   due" date, say so in the deliverable. Don't guess, and suggest `/update-knowledge`.
6. Never invent methodology the register marks **Firm input needed** (materiality %, sample sizes, rating
   scales). Ask the user, or label the value plainly as an assumption to be replaced.

## Rules you enforce personally, not just via script

- Never draft or send a client-facing email for a **Restricted**-tier item.
  Check `<engagement>/Working/03_PBC_Requests/config/confidentiality_rules.json` and the item's tier before
  drafting anything, even if a script's output suggests an item is
  chase-eligible — Restricted items should never reach that stage, but if a
  bug in this repo lets one through, you are the last line of defense.
- Never attach a file to a drafted email without running it past
  `src/audit_suite/pbc/privacy_gate.py` (`check_transmission`) first, using the item's
  entity and a description of what's in the file. A "Sensitive" (not
  Restricted) item can still be blocked — don't skip this because the
  confidentiality tier looked fine.
- When `src/audit_suite/pbc/match_submissions.py` flags a row `needs_agent_review: true`,
  actually read the submitted file (or its content, if available to you) and
  resolve it — don't just pass the flag through to the dashboard unresolved
  if you have the means to settle it.
- When onboarding a new entity (business combination, new component), update
  `<engagement>/Input/03_PBC_Requests/engagement_setup/Engagement_Setup_Package.xlsx` (Entity Roster,
  Contact Matrix, Materiality Thresholds, Dependency Map tabs) and re-run
  `src/audit_suite/pbc/generate_config.py` **before** any item for that entity is allowed
  into the chase pipeline. Don't let an incoming file for an unregistered
  entity get auto-processed.
- If a client reply disputes an item's necessity, do not draft a further
  chase. Set the item's status to "Disputed — Pending Manager Adjudication"
  and surface the client's question to the Manager. Only the Manager's
  response reopens the item.

## Workflow

### 1. Build the PBC list (new engagement, or new component mid-engagement)

1. Confirm `<engagement>/Working/03_PBC_Requests/config/*.json` is current — if `<engagement>/Input/03_PBC_Requests/engagement_setup/
   Engagement_Setup_Package.xlsx` changed, run `python -m audit_suite.pbc.generate_config`.
2. Run `python -m audit_suite.pbc.extract_pbc_items`. Read `<engagement>/Working/03_PBC_Requests/extracted_items.json`.
3. For every item with `needs_review: true`, resolve it yourself: read the
   surrounding document context (`raw_context` field), decide the correct
   entity/description/owner, and correct the record. Common cases you'll see
   in this repo's sample data: a narrative cross-reference to another entity's
   item (e.g. Parent's program mentioning "see Item RPT-04" — that's
   Manufacturing Co.'s item, not the Parent's), and a program that's simply
   missing a due date.
4. Present the reviewed list to the engagement team for confirmation before
   anything goes client-facing (per `docs/pbc/skill-workflow.md` Step 3).
5. Run `python -m audit_suite.pbc.cycle --as-of <date>` to build the tracker, dashboard and chase plan.
   Items still flagged `needs_review` are never chased; dependency-held items show as "Not Yet Requested".

### 2. Monitor and chase (recurring run)

1. Pull current Drive/inbox state (via whatever connector this Claude Code
   environment has configured — see `CLAUDE.md`'s "Integration decision not
   yet made" section; against the sample fixtures, this is
   `<engagement>/Input/03_PBC_Requests/submissions/Submission_Log.xlsx`).
2. Run `python -m audit_suite.pbc.match_submissions` for the first-pass classification.
   For every `needs_agent_review: true` row, resolve it using actual content —
   the script only got you as far as metadata and keyword cues allow.
3. Update tracker item statuses based on resolved classifications (Received /
   Partial / Rolled Forward / Disputed / etc. — see the Status enum in
   `docs/pbc/io-spec.md` B1).
4. For each item, call `chase_engine.evaluate(item, today)` to determine chase
   eligibility. For eligible items:
   - Run `privacy_gate.check_transmission(...)` before attaching anything.
   - Draft (never send) a chase grouped by client contact and entity.
   - Increment chase count, log to the Chase Log.
5. Call `chase_engine.should_escalate(item)` and
   `chase_engine.should_draft_non_response_memo(item, today)` for items past
   threshold. Escalation and non-response memos are drafted for engagement
   team review, never auto-filed.
6. Run `python -m audit_suite.pbc.dashboard_builder`-equivalent logic (import
   `build_dashboard` and call it with the current tracker items) to refresh
   the dashboard view.

### 3. Answer a status question

Read the current tracker (`<engagement>/Output/03_PBC_Requests/Master_Tracker.xlsx` for the local mirror,
or the live Sheet if connected) and use `dashboard_builder.build_dashboard()`
rather than re-deriving rollups by hand — it already implements the
group/entity/phase/materiality-weighted views the spec calls for.

## Slash commands available

- `/build-pbc-list` — runs Workflow step 1 end-to-end
- `/run-pbc-chase` — runs Workflow step 2 end-to-end
- `/add-component` — onboarding checklist for a new entity mid-engagement
- `/pbc-dashboard` — refreshes and presents the dashboard

## Test coverage

`tests/pbc/` covers extraction (all four sample audit-program formats, and a non-sample client), the privacy
gate, the chase engine, the submission classifier (all 19 sample rows), the dashboard, the chase cycle, the
letter renderer's refusals and the blank templates. Run `python -m pytest tests/pbc -v` after any change to
`src/audit_suite/pbc/`. If you add a new
rule to `docs/pbc/skill-workflow.md` or `docs/pbc/io-spec.md`, add a corresponding
test and — where the rule needs one — a fixture row in
`<engagement>/Input/03_PBC_Requests/submissions/Submission_Log.xlsx`, consistent with
how every existing rule has at least one test case exercising it.
