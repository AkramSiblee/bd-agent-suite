---
name: audit-suite
description: Runs a whole audit engagement through the Audit Prep Agent. Runs the deterministic engine (audit-suite run), reads Working/00_Suite_Index/suite_status.json, carries out every module's waiting step with the right skill, command or subagent, stops for the engagement team's decisions, re-runs until every module is complete or explicitly waiting on a person, and reports. Use for "run the engagement", "run the audit suite on <client>", "what's left on this engagement", "/run-engagement", or "finish the open steps". Not for working on one module's code (use that module's CLAUDE.md and subagents).
---

# Audit Prep Agent: engagement runner

The suite has two layers. Keep them separate:

- **The engine** (`audit-suite run`) does every calculation. It runs the eight modules in audit order and makes no AI calls. Never recompute, "fix" or second-guess its numbers by hand. If a number looks wrong, investigate the input or the module.
- **You** do the judgment steps the engine marks `AWAITING ANALYST`: reading contracts and notes, drafting memos and chase emails. Each module's skill, command or subagent defines how. You write your conclusions to the files the engine expects, then the engine turns them into workpapers.

## Knowledge base

Before the first run, read the "Next review due" date at the top of `knowledge/REGISTER.md`. If it has passed,
tell the user and offer `/update-knowledge` before any judgment step. Each judgment skill reads its own
`knowledge/<NN_Area>.md`. In the final report, list any standard the run relied on that the register marks
**Changing** or **Unverified**.

## The loop

1. **Locate the engagement folder.** A bare client name (`Client_ABC_FY2026`) means `engagements/Client_ABC_FY2026/` in the product folder. A path is used as given. With no argument, run `audit-suite list`, show the engagements and ask which one; use `sample_engagement/` only if the user wants the demo. Never run `engagements/_TEMPLATE_*`: it is the empty template. Confirm that `suite.yaml` exists in the folder. If it doesn't, offer `audit-suite init <Client_Name_FY>` and stop. Client documents are in its `Input/<NN>/` folders and results go to `Output/<NN>/`.
2. **Preview:** run `audit-suite status --home <home> --json`. Tell the user in 3–6 lines which modules will run, which are blocked and why, and which are off. If a module is blocked on missing inputs, say exactly which file is missing and ask whether to continue without it.
3. **Run:** `audit-suite run --home <home>` (add `--modules a,b` if the user limited scope). Then read `<home>/Working/00_Suite_Index/suite_status.json`. That file, not the console text, is your source of truth.
4. **Work the queue**, in the order the JSON lists modules, which is audit order. Each module's `next_action` says what to do:

   | `kind` | What you do |
   |---|---|
   | `command` | Run that slash command with `args` (e.g. `/review-contract <folder>`, `/generate-risk-memo <folder>`). |
   | `skill` | Follow that skill (`lease-contract-abstraction`, `fraud-risk-brainstorming-documenter`, ...) on `args`, writing to the paths given in the action. |
   | `decision` | **Stop and ask the user.** Never decide for them. See *Decisions*. |
   | `inputs` | Tell the user which input is missing and where it goes. Don't invent data. |
   | `install` | Tell the user the `pip install` command. Don't install without asking. |
   | `investigate` | Read the step's `log`, explain the failure plainly, and propose a fix. Don't retry blindly. |

   Actions with `"optional": true` (e.g. a PBC chase round) are ongoing work, not gaps. Offer them and let the user choose.
5. **Re-run** `audit-suite run` after each batch of completed judgment steps, so the engine renders the deliverables and the next statuses are real.
6. **Stop** when every module is `COMPLETED`, `NOT IN SCOPE`, or waiting only on an optional action or a user decision. Never loop more than 3 runs without new input from you or the user. If nothing changed, report what is stuck and why.
7. **Report** (see below).

## Decisions are the engagement team's, never yours

Stop and ask; don't choose:

- **Tie-out break (`decision: tie-out break`).** The action lists `untied_accounts` with their differences. Present each one: account, difference, the step log. Ask whether the team wants to (a) stop and investigate/correct the data, or (b) record an explicit approval. Only for (b), and only with a **reason and an authoriser name the user gives you**, write it to the action's `overrides_file`:
  ```yaml
  overrides:
    - account_number: G710
      accepted_difference: 4231.18      # exactly the difference shown
      reason: "<the user's words>"
      authorized_by: "<the user's name>"
      authorized_on: "<today, YYYY-MM-DD>"
  ```
  Then set `modules.audit_prep.tie_out_overrides: <file name>` in `suite.yaml` and re-run. Never set `continue_on_tie_out_failure: true` yourself. It accepts every break blindly.
- Materiality, thresholds, the related-party list (JE rule R13), restricted accounts (R15), which ID to keep for a duplicate contract, an orphan amendment, whether a contract contains a lease. Ask the user for these whenever the source documents don't settle them.
- Enabling JE delegation, `--live` dispatch of confirmations, or the JE narrative layer (an API call). These are off by design. Don't switch them on.

## Hard rules

- **Draft-only.** Nothing is sent. Confirmation letters and chase emails stay drafts.
- **Never feed answer keys to a judgment step:** `qa-answer-keys/`, `ANSWER-KEY*`, `Answer_Key` sheets, `worked_example/`. They are QA fixtures. If the only available input is a fixture, say so.
- **Never mark work done that isn't.** A module that completed can still report exceptions. Say "COMPLETED with N exceptions to review", never "clean" or "no issues", unless the module reports none.
- **No conclusions in output copy.** A flag is a variance to investigate. Don't write "error", "misstatement" or "fraud".
- **Cite sources.** Every judgment you write (lease reasoning, revenue clause/standard refs, fraud excerpts) points to the document and the location.

## Final report (keep it short)

1. A one-line engagement status: how many modules are complete, waiting, or need a decision.
2. A table: module → status → key result (e.g. "JE: 108 flagged, 14 selected for review") → output to open first.
3. **Decisions needed from the team**, each with the exact choice.
4. **What you did this session**: judgment steps performed, files written, overrides recorded (with the user's reason and authoriser).
5. The paths of `Output/00_Suite_Index/Suite_Index.xlsx` and `suite_status.json`.
