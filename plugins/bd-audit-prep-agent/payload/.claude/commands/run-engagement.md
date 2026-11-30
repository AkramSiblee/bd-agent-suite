---
description: Run a whole engagement through the Audit Prep Agent and work every open step to completion
argument-hint: "[Client_Name_FY | path] [--modules a,b]"
---

Run the engagement at: $ARGUMENTS

Follow `.claude/skills/audit-suite/SKILL.md` exactly:

1. Resolve the engagement folder. A bare client name means `engagements/<name>/`. With no argument, run `audit-suite list` and ask which engagement (offer the `sample_engagement/` demo only if asked). Never run the `_TEMPLATE_` folder. Pass any `--modules` through to `audit-suite run`.
2. Preview with `audit-suite status --home <home> --json` and give a short summary before running anything.
3. Run `audit-suite run --home <home>`, then read `<home>/Working/00_Suite_Index/suite_status.json`.
4. Work each module's `next_action` in audit order, using the skill, command or subagent it names. Stop and ask the user at every `decision`, and before any optional action.
5. Re-run after each batch of judgment work, at most 3 runs without new input.
6. Finish with the skill's final report: statuses, decisions needed, what you did, and where the Suite Index is.

Never send anything, never feed answer keys or worked examples to a judgment step, and never accept a tie-out break or set an audit threshold without the user's explicit instruction.
