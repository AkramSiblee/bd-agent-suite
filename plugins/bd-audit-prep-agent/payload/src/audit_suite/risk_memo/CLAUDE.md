# CLAUDE.md — Risk Assessment Memo Generator (ISA 315)

Persistent knowledge layer for Claude Code sessions on this project. Read this before running the agent.

## Project

One of the Audit Automation Products suite (independent from BizInfoGraph), built for small-to-mid-size and Big 4-caliber audit firms.

Synthesizes a prior-year audit file, current-year client risk questionnaire, mandatory engagement team discussion notes, and — where applicable — group structure, IT environment, service organization, and specialist inputs into an ISA 315 (Revised 2019) Risk Assessment Memo (Word) and Risk Matrix (Excel).

## How to run

1. Create the engagement: `audit-suite init <Client_Name_FY>` (creates `engagements/<Client_Name_FY>/`), or copy `engagements/_TEMPLATE_Client_Name_FY2026/`. Send the client `templates/01_Risk_Assessment/Risk_Assessment_Input_Package.xlsx`.
2. Drop the required inputs into `<engagement>/Input/01_Risk_Assessment/` (see checklist below; exact schemas in `.claude/skills/risk-assessment-memo-generator/io-spec.md`)
3. In Claude Code: `/generate-risk-memo <engagement>/` — or ask directly, e.g. "run the risk assessment memo generator on <engagement>/acme-corp"
4. Review `<engagement>/Output/01_Risk_Assessment/` — memo, matrix, Changelog, Escalation Log
5. **Validate the build first** against `sample_engagement/Input/01_Risk_Assessment/` — a fixed test fixture with every hard-gate and graduated-flag condition deliberately embedded. The conditions are listed in `tests/risk_memo/fixtures/Cascade_ANSWER-KEY.md` (never in the inputs, never given to the judgment step). If a run doesn't surface all of them unprompted, something regressed.

## Firm settings

`knowledge/firm/Firm_Profile.xlsx` (letterhead, logo, sign-off titles) and `knowledge/firm/Risk_Rating_Scale.xlsx` (levels, grid, significant-risk criteria, version) are read by `build_memo` / `build_matrix` through `audit_suite.core.firm`. Both ship with product defaults ('Sample CPA LLP'; an ISA 315-based scale marked 'not yet adopted by the firm'). `build_matrix` fails closed when a rating breaks the scale. Recreate the defaults with `python -m audit_suite.core.firm --write-defaults`.

## Required inputs

Blank client workbook: `templates/01_Risk_Assessment/Risk_Assessment_Input_Package.xlsx`. Change it in `build_input_template.py` and rebuild (`python -m audit_suite.risk_memo.build_input_template`); `tests/risk_memo/test_input_template.py` keeps it in step with the layout the skill reads.


- Engagement team discussion notes — **MANDATORY**, never optional, regardless of engagement size (ISA 315.16 / ISA 240.15)
- Prior-year audit file
- Current-year risk questionnaire — any format, no fixed template expected
- Jurisdiction(s) — one per entity/component
- Industry/sector data
- Group structure & component data — conditional, group audits only
- IT environment profile
- Service organization reports — conditional
- Specialist/expert reports — conditional
- Materiality — optional; if absent, ratings are qualitative and this is logged as a gap, not silently assumed

## Known failure modes — check every time

- **Don't silently reconcile contradictions.** If the questionnaire says "no unusual pressure" in one section and describes an EBITDA bonus cliff in another, that contradiction IS the finding — never quietly resolve it before drafting.
- **Triage before you branch.** Group-audit, IT-deep-dive, service-org, and specialist steps (Step 0 of the skill) are conditional — don't run them at full depth on a single-entity engagement, and don't skip them on a real group engagement.
- **Thin engagement team discussion is itself a finding**, not raw material to pad out on the agent's own initiative.
- **Never invent a source citation.** Every footnote in the memo and every "Source" cell in the matrix must trace to an actual file in `<engagement>/Input/01_Risk_Assessment/`. If a document is referenced but not provided — a common real-world condition — flag it; don't fabricate its content.
- **Significant risk is criterion-based, not grid-only.** A high likelihood × magnitude score alone doesn't make something a significant risk — check it against the explicit criteria in the io-spec before labeling it one.
- **Excel output:** use real formulas for any roll-up or percentage calculation, never hardcoded results (write with `openpyxl`, formulas as strings — openpyxl does not cache values). Recalculate before calling it done: `soffice --headless --convert-to xlsx --outdir <dir> <file>.xlsx` forces LibreOffice to recompute and rewrite the file. Confirm no `#NAME?` / `#REF!` cells afterward — LibreOffice supports fewer functions than Excel (e.g. no `XLOOKUP`/`FILTER`/`SORT`); stick to `SUMIFS`/`INDEX`/`MATCH`/`IFERROR`.
- **This is not a zero-LLM pipeline.** Unlike the deterministic finance-automation agents in this suite, drafting a risk narrative and judging significant risk requires reasoning at runtime — Claude Code reads the inputs, drafts the content per the skill/io-spec, and only uses `openpyxl`/`python-docx` as the final write step. Don't try to reduce this to a fixed template script.
- **Word output:** verify by converting to PDF and looking at the rendered pages before considering the memo final.
- **Stand-back is a real gate, not a formality.** If Step 15 finds a gap, loop back — don't note the gap in the Changelog and proceed anyway.

## Setup

```
pip install -e ".[risk_memo]"     # from the product root; LibreOffice is needed for the PDF copy and the recalculation
```

No Anthropic API key or other credentials required — this runs entirely through Claude Code's own reasoning plus local Python for file output.

## Directory map

- `.claude/skills/risk-assessment-memo-generator/SKILL.md` — the skill definition: triage logic, 20-step workflow, RACI, governing principles, quality standards
- `.claude/skills/risk-assessment-memo-generator/io-spec.md` — input schemas, the five-factor/likelihood-magnitude rating framework, two-tier flagging rules, output structure, pre-delivery checklist
- `.claude/commands/generate-risk-memo.md` — the slash command that runs the skill against an engagement folder
- `sample_engagement/Input/01_Risk_Assessment/` — fixed test fixture. **Never overwrite or "clean up" this data** — the contradictions and gaps in it are intentional test conditions. Notes that point the agent at those conditions don't belong in the inputs; they live in `tests/risk_memo/fixtures/Cascade_ANSWER-KEY.md`
- `engagements/<Client_Name_FY>/` — one folder per real engagement (`Input/`, `Output/`, `Working/`), never committed; `engagements/_TEMPLATE_Client_Name_FY2026/` is the empty template
- `knowledge/firm/Firm_Profile.xlsx`, `knowledge/firm/Risk_Rating_Scale.xlsx` — the firm's letterhead and rating scale
- `tests/risk_memo/fixtures/Cascade_ANSWER-KEY.md` — QA answer key for the sample; never give it to the drafting step
- `docs/workflow-diagram.svg` — visual reference for the full workflow

## Conventions

- Real client data lives only in an engagement folder (`<engagement>/Input/01_Risk_Assessment/`), never in git. The only client-like content tracked is the synthetic demo in `sample_engagement/Input/01_Risk_Assessment/`.
- Engagement outputs are never committed (client data). The audit trail is the engagement folder itself: `Working/01_Risk_Assessment/` keeps the JSON payloads behind every memo and matrix.
- **Non-triggers** — do not extend this agent to cover: substantive testing or sampling, control operating-effectiveness testing, materiality calculation, revenue recognition / contract analysis (see the separate Revenue Contract Review Agent), client acceptance/continuance, component auditor fieldwork execution, or SOC report control testing
