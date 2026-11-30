# Revenue Contract Review Agent (IFRS 15 / ASC 606)

This project is one product in an audit-automation suite: an agent that reviews customer contracts against the IFRS 15 / ASC 606 five-step model and produces audit-file-ready output for Big 4 / large regional audit engagement teams.

## Folder map

- `docs/revenue/skills-workflow.md` — the agent's skills and execution pipeline. Source of truth for *how* it reasons.
- `docs/revenue/io-spec.md` — exact input assumptions and output field definitions. Source of truth for *what* it takes in and produces.
- `src/audit_suite/revenue/schemas/input.schema.json`, `src/audit_suite/revenue/schemas/output.schema.json` — formal JSON Schema versions of the above, for validation.
- `.claude/agents/revenue-contract-reviewer.md` — the subagent definition. This is the actual agent; it reads the two spec files at the start of every invocation rather than duplicating them.
- `.claude/commands/review-contract.md`, `.claude/commands/review-portfolio.md` — slash commands (`/review-contract <folder>`, `/review-portfolio <parent-folder>`) that invoke the subagent.
- `<engagement>/Input/06_Revenue_Contracts/` — two fictional but realistic multi-document contract corpora (`package-a-helix-cloud-saas/`, `package-b-atlas-epc/`) built to stress-test the agent, plus `qa-answer-keys/` with the expected professional conclusions for each.
- `<engagement>/Output/06_Revenue_Contracts/` — where generated memos and rollups are written. Gitignored except for a placeholder.

## Working rules for this repo

- Files under `tests/revenue/qa-answer-keys/` (and anything named `ANSWER-KEY*`) are QA fixtures, never agent input. Never pass them to the subagent, and flag it if asked to.
- When `docs/revenue/` changes, the subagent picks up the change automatically on its next run — it reads those files live rather than caching their content in its own definition. Don't duplicate spec content into the subagent file; keep it thin and pointed at the specs.
- `src/audit_suite/revenue/schemas/*.json` must stay consistent with `docs/revenue/io-spec.md`. If you edit one, check the other.
- Every judgment the agent produces requires a clause citation, a standard-paragraph citation, and a confidence rating — this is enforced in the subagent's instructions and mirrored in the required fields of `output.schema.json`. Don't relax either without relaxing both.

## How to run a review

- Single contract: `/review-contract <engagement>/Input/06_Revenue_Contracts/package-a-helix-cloud-saas`
- Batch/portfolio: `/review-portfolio test-packages`
- Or just ask directly: "review the contract corpus in <engagement>/Input/06_Revenue_Contracts/package-b-atlas-epc" — the subagent description is written to trigger on natural-language requests too.

## Validating against the test packages

After a run, compare `<engagement>/Working/06_Revenue_Contracts/<folder-name>-memo.md` against the matching file in `tests/revenue/qa-answer-keys/`. Each answer key calls out at least one "hard call" the agent should get right — that's the actual bar, not just mechanical completeness of the memo.

## Engagement-level Word summary (2026-11-05)

- `report_doc.py` writes `Output/06_Revenue_Contracts/Revenue_Findings_Summary.docx` from every reviewed
  `<package>.json` in Working/06 (plus `portfolio-rollup.json` if present). The suite runs it, and renders the
  portfolio rollup, as soon as no package is pending. It quotes the reviewer; it adds no judgment.
- Every module ships a Word report beside its spreadsheets (user rule).
- `extract_text.stage_folder` clears the staging folder file by file: OneDrive/Windows refuses to delete a folder
  a sync client has open (WinError 5).
- First scored run of the reviewer on the samples: `tests/revenue/fixtures/sample_review_scoring_2026-11-05.md`.
  All hard calls matched; the open follow-ups are listed there.
