> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/06_Revenue_Contracts/` (the README there lists what goes in), and find results in `<engagement>/Output/06_Revenue_Contracts/`. Intermediate files go to `<engagement>/Working/06_Revenue_Contracts/`. Run it with `audit-suite run --home <engagement> --modules revenue` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Revenue Contract Review Agent (IFRS 15 / ASC 606)

An AI agent that reviews customer contracts against the IFRS 15 / ASC 606 five-step model and produces an audit-file-ready Contract Review Memo — built for Big 4 / large regional audit engagement teams testing revenue as a significant risk area.

## Setup

1. Open this folder in VS Code.
2. Open the Claude Code panel (or run `claude` in the integrated terminal from this folder).
3. Claude Code auto-loads `CLAUDE.md` for project context and picks up the subagent in `.claude/agents/` and the slash commands in `.claude/commands/` automatically — nothing else to configure.

## Folder structure

```
revenue-contract-review-agent/
├── CLAUDE.md                       # project context Claude Code loads automatically
├── README.md                       # this file
├── .claude/
│   ├── agents/
│   │   └── revenue-contract-reviewer.md   # the agent itself
│   └── commands/
│       ├── review-contract.md      # /review-contract [folder]
│       └── review-portfolio.md     # /review-portfolio [parent-folder]
├── specs/
│   ├── skills-workflow.md          # skills + execution pipeline
│   └── io-spec.md                  # input/output field definitions
├── schemas/
│   ├── input.schema.json
│   └── output.schema.json
├── <engagement>/Input/06_Revenue_Contracts/
│   ├── package-a-helix-cloud-saas/ # 5-document SaaS contract corpus (input)
│   ├── package-b-atlas-epc/        # 4-document EPC contract corpus (input)
│   └── qa-answer-keys/             # expected conclusions — QA only, never agent input
└── <engagement>/Output/06_Revenue_Contracts/                         # generated memos land here
```

## Running a review

```
/review-contract <engagement>/Input/06_Revenue_Contracts/package-a-helix-cloud-saas
/review-contract <engagement>/Input/06_Revenue_Contracts/package-b-atlas-epc
/review-portfolio test-packages
```

Or in plain language: *"review the contract corpus in <engagement>/Input/06_Revenue_Contracts/package-a-helix-cloud-saas."*

Output lands in `<engagement>/Output/06_Revenue_Contracts/`. Nothing under `qa-answer-keys/` is ever sent to the agent — it's there so you (or a reviewing partner) can check the agent's memo against the expected professional conclusion afterward, including the specific "hard call" each test package was built to catch.

## Extending this agent

- **New industry:** add a row to the playbook table in `docs/revenue/skills-workflow.md` §4. The core five-step model already runs on every contract regardless of industry — a playbook only adds enrichment, so nothing else needs to change.
- **New red flag category:** add it to `docs/revenue/skills-workflow.md` §2.12 and, if it needs new output fields, extend `src/audit_suite/revenue/schemas/output.schema.json` to match.
- **New test package:** add a new folder under `<engagement>/Input/06_Revenue_Contracts/` with the contract documents, plus a matching answer key under `tests/revenue/qa-answer-keys/`.
