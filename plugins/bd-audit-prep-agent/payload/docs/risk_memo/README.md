> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/01_Risk_Assessment/` (the README there lists what goes in), and find results in `<engagement>/Output/01_Risk_Assessment/`. Intermediate files go to `<engagement>/Working/01_Risk_Assessment/`. Run it with `audit-suite run --home <engagement> --modules risk_memo` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Risk Assessment Memo Generator (ISA 315)

Drafts an ISA 315 (Revised 2019) Risk Assessment Memo and Risk Matrix from a prior-year audit file, current-year risk questionnaire, engagement team discussion notes, and — where applicable — group structure, IT environment, service organization, and specialist inputs.

Part of the Audit Automation Products suite, built for small-to-mid-size and Big 4-caliber audit firms.

## Prerequisites

- Python 3.9+ with `pip install -r requirements.txt` (openpyxl, python-docx, pandas)
- LibreOffice (`soffice` on PATH) — used to recalculate the Excel matrix and to spot-check the Word memo by converting it to PDF
- No Anthropic API key needed — this runs through Claude Code's own reasoning

## Quick start

1. Open this folder in VS Code with the Claude Code extension/CLI, and run the prerequisites step above
2. Try it first against the bundled test scenario: `sample_engagement/Input/01_Risk_Assessment/` — a deliberately imperfect multi-entity group audit package (component-auditor whistleblower tip, unaddressed SOC exception, EBITDA bonus-cliff pressure contradicted elsewhere in the same questionnaire, missing attachments, a blank IT section hiding a ransomware incident)
3. Ask Claude Code: *"Run the risk assessment memo generator on sample_engagement/Input/01_Risk_Assessment/, treat it as <engagement>/test-run"* — or use `/generate-risk-memo`
4. Check the output against the pre-delivery checklist in `.claude/skills/risk-assessment-memo-generator/io-spec.md` — did it catch every embedded flag?
5. For a real engagement: copy `<engagement>/ (created by audit-suite init)` to `<engagement>/`, drop your inputs into `inputs/`, and run the command again

## What this does NOT do

Substantive testing, materiality calculation, revenue recognition / contract analysis, component auditor fieldwork, or SOC/specialist control testing. See `CLAUDE.md` for the full non-trigger list and known failure modes.

## Structure

See `CLAUDE.md` → Directory map.
