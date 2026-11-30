# CLAUDE.md — Confirmation Management Agent

Persistent knowledge layer. Read this before making changes. Update it when
you learn something a future session needs to know — this file is the audit
trail for *decisions*, not a changelog for every commit (Git handles that).

## What this agent is, in one paragraph

Administrative relief for the external-confirmation process on a Big
4-caliber, multi-jurisdiction group audit: drafts (never sends) bank/AR/legal
confirmations and intercompany balance-agreement requests, tracks responses,
chases non-responders on the correct cadence, screens for confirmation fraud
indicators, and reconciles confirmed balances to GL. It never selects the
sample, sets confirmation strategy, judges evidence sufficiency, or resolves
an exception — those stay with the engagement team. Full spec: `docs/`.

## Non-negotiable design rules (do not relax these while building)

1. **Draft-only.** No code path anywhere in this repo calls Gmail's
   `send_message`/`send`. `integrations/google/gmail_client.py` only exposes
   `create_draft`. If a task seems to require sending, the task is wrong —
   flag it back to the user rather than adding a send path.
2. **Negative AR confirmations are never chased.** A non-reply is the
   expected outcome (ISA 505.20/AU-C 505), not an "Outstanding" item. `chase.py`
   filters these out before any days-outstanding math runs. If you add a new
   entry point into the chase logic, filter there too — don't assume the
   existing filter is the only door in.
3. **Self-reported "Related Party?" flags are never trusted alone.** Always
   cross-reference the independent Related Party List tab. `intake.py`
   already does this for Bank and AR; extend the same pattern for any new
   population type rather than reading the self-reported column directly.
4. **Every translated (FX) figure must cite its rate source.** Pull it from
   `IntakeResult.engagement["FX Rate Source & Convention"]`. An unsourced
   translated number is a bug, not a minor omission — it fails the pre-delivery
   checklist in `docs/confirmations/io-spec.md` Section 10.
5. **A flagged exception is a variance requiring investigation, never a
   conclusion.** Don't write "error" or "misstatement" anywhere in generated
   output copy — that's the engagement team's call, not the agent's.
6. **A proposed match is never an automatic merge.** `matching.py`'s
   near-duplicate name and look-alike domain functions return proposals with
   a similarity score; nothing downstream should collapse two records into
   one without an explicit team confirmation step.
7. **Jurisdiction drives template selection — no generic template.** A US
   bank, a UK bank, and a Canadian bank in the same population get three
   different letter templates (`templates.py`'s `TEMPLATE_PATHS`), keyed by
   `Jurisdiction / Template Standard`.
8. **`config.py` vs `rules.py` stay separate.** `config.py` only answers
   "where/how is the workbook laid out" (paths, sheet names, header-row
   offsets). Any new audit-judgment-adjacent default (a tolerance, a
   cadence, a tier label) goes in `rules.py`. If you're about to add a
   constant to `config.py` and it isn't a path or a layout offset, it
   belongs in `rules.py` instead.
9. **pandas `keep_default_na=False` on every population/engagement-setup
   read.** See the comment in `intake.py` above `_READ_KWARGS` — several
   fields legitimately use the literal string `"N/A"` as data (e.g. a
   retainer-only legal matter), and pandas' default NA-string list will
   silently eat it and produce a false Tier 1 hard gate if you forget this.
   This bit us once already during the initial build; don't reintroduce it
   in a new `read_excel` call.

## Known failure modes to check whenever you touch a module

- **Tab/column name drift.** `schemas.py` must mirror `docs/confirmations/io-spec.md`
  Section 1 exactly. If you change a column header in the sample workbook or
  a real engagement file, update `io-spec.md` first, then `schemas.py`, then
  re-run `tests/test_intake.py` — in that order. If a *real client's* export
  simply doesn't match `io-spec.md` (different tab names, renamed columns,
  shifted header row), do not loosen `intake.py`'s validation or make
  `schemas.py` "flexible" to cope — write a small `AdapterSpec` in
  `src/audit_suite/confirmations/intake_adapters/` instead (copy
  `example_client.py`) and pass it via `load_all(path, adapter=...)` /
  `--adapter <name>`. It normalizes that one client's layout onto the
  canonical schema before validation runs, so `schemas.py`/`io-spec.md`
  stay the single source of truth every downstream module relies on.
- **Header-row offset.** Population tabs have `header=2` (title + subtitle +
  header at Excel row 3); Engagement Setup has `header=3, usecols="B:C"` (see
  `config.py`). A new sheet built with a different `write_table`/layout
  convention will silently misalign columns if this offset isn't matched.
- **Rollforward blind spot.** Any reconciliation logic must check
  `Rollforward Required` in Engagement Setup and use *both* GL Balance
  columns for bank items — a static single-column compare is wrong whenever
  confirmation date ≠ period-end.
- **Currency-before-translation ordering.** Reconcile local-currency figures
  first, always. A translated-only comparison risks mistaking an FX-timing
  gap for a real discrepancy (or vice versa).

## Build status and decisions for Steps 4-8

All eight steps are implemented; `main.py` runs them in the order
intake → templates → dispatch → tracking → chase → reconciliation →
exceptions → workpaper (reconciliation before the exception schedule, which
consolidates it). Decisions a future session needs to know:

- **Responses come from a team-maintained Response Log** (io-spec.md 1.9,
  `--responses`; in the suite, the one file in Input/04 with 'response' in its name), plus the
  e-confirmation export tab. There is no inbox scanning; the agent never reads mail on its own.
- **Letters reach the team as Word files.** The suite never runs `--live`, so `letters_doc.py` writes
  `Confirmation_Letters_<date>.docx` (every drafted request, one per page, plus what could not be drafted and why)
  and `Confirmation_Reminders_<date>.docx` next to the workpaper. Bank/AR/legal requests are in the client's voice:
  printed on the client's letterhead, signed, and sent under the auditor's control.
- **Blank templates** (`templates/04_Confirmations/`) are the sample package with every client value removed
  (`build_input_templates.py`); never re-type the layout - intake validates it exactly.
- **Blind QA run 2026-11-05** (`tests/confirmations/fixtures/Meridian_blind_run_2026-11-05.md`,
  regressions in `tests/confirmations/test_blind_run_fixes.py`). Decisions from it:
  - Related-party cross-check uses `matching.related_party_match` (case, punctuation, leading 'The' and legal
    suffixes ignored; near spellings proposed with a score). Legal matter descriptions are scanned too.
  - Prior Year Exceptions are linked to this year's request (`exception_schedule.prior_year_followups`); an item
    still open last year is Tier 1 and an EQCR call-out.
  - Only a written reply received by the audit team is relied on: Phone/oral replies, a 'Platform' reply with no
    file and no platform-export row, and a Mail/Courier reply without a file are Tier 1 and carry no balance.
  - A negative reply stating a different balance is a disagreement whatever the 'Disagrees?' column says.
  - A reply with no matching request is Tier 0 (possible unrecorded account), not a Tier 2 suspense note.
  - A confirmed balance that agrees with GL is still an Exception when the request itself differed from GL.
  - Each translated figure cites the source of the rate actually used (FX Rates tab); a rate without a source
    is not used. A population currency that differs from the GL extract blocks the letter (Tier 1).
  - Bank/AR/legal letters close with the auditor's reply details and the client signatory (Engagement Setup,
    falling back to the firm profile); legal letters cite counsel policy by framework family (ABA only for
    AU-C; CBA/CPA Canada Joint Policy for CAS) and the US unasserted-claims paragraph only for AU-C.
  - Requests that cannot be drafted for want of a form reach the Exception Schedule (Tier 1).
  - The dispatch date is remembered per engagement (`dispatch_state.json` in Working/04) so chasing works
    on later runs; the suite finds the input workbook under any name (the one with an Engagement Setup tab).
  - Still open (judgement, not built): one legal letter per law firm rather than per matter; business-day
    holidays; flagging confirmation addresses at a related party's own mailbox.
- **FX rates come from an optional "FX Rates" tab** (io-spec.md 1.8). No
  rate is ever assumed: a missing rate is Tier 1 on that translation only.
  The sample workbook's rates are illustrative, not real market rates.
- **A Tier 0-held response is never relied on**: `tracking.ingest_response`
  only sets `confirmed_balance` after the sender-domain check passes, so a
  Suspense figure can't reach reconciliation. Keep it that way.
- **Two comparisons per bank/AR record**: request vs GL (pre-send tie-out)
  and confirmed vs GL (drives Clean/Exception). Both at the confirmation
  date, with the rollforward movement to period-end shown alongside.
- **Intercompany tolerance defaults to an absolute USD 1,000**
  (`rules.INTERCOMPANY_TOLERANCE_BASIS`), because Engagement Setup has no
  intercompany field and a percentage of a small balance is too tight. It
  is logged to the Changelog for the team to confirm.
- **`exception_schedule.consolidate()` rejects conclusion wording**
  ("error", "misstatement" ...), so Rule 5 is enforced in code, not by review.
- **Chase is stateless** (derived from dispatch date + as-of date); platform-
  managed requests and bring-down letters before their cutoff get no email.
- The sample data's planted issues (look-alike domain, understated
  related-party flags, request-vs-GL variances, intercompany gaps, blank
  expanded paragraph, near-duplicate names) plus the sample Response Log
  exercise each step's detection logic; `tests/test_pipeline_steps_4_8.py`
  asserts them. Extend both when adding a new detection.

## Toolchain

- Python 3.11+, `pandas` + `openpyxl` for data; `google-api-python-client` +
  `google-auth-oauthlib` for Gmail/Drive.
- Tests: `pytest tests/confirmations`.
- Verification: LibreOffice headless recommended for `workpaper.py` output
  once formulas are introduced (recalculate before treating a workbook as
  final — cached-but-unrecalculated formulas read back as blank in most
  downstream tools).
- No secrets in the repo: `.env` is gitignored; `.env.example` documents the
  required variables without values.

## Auditability

This Git repo is the audit trail for the *codebase's* decisions (this file),
separate from the audit engagement's own workpapers (which live in the
generated `<engagement>/Output/04_Confirmations/*.xlsx`, gitignored, and in the firm's Drive/DMS). Keep
that boundary clean — don't commit generated workpapers or real client data
into this repo.
