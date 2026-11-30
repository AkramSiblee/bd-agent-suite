---
description: Run the Risk Assessment Memo Generator (ISA 315) against an engagement's input folder
---

Run the risk-assessment-memo-generator skill for the engagement folder at: $ARGUMENTS

Inputs are read from `$ARGUMENTS/Input/01_Risk_Assessment/`. The memo and matrix are written to `$ARGUMENTS/Output/01_Risk_Assessment/`. Your JSON payloads and working notes go in `$ARGUMENTS/Working/01_Risk_Assessment/`.

1. Read every file in `$ARGUMENTS/Input/01_Risk_Assessment/`. If the folder or a mandatory input (engagement team discussion notes, prior-year file, current-year questionnaire, jurisdiction) is missing, stop and say so — don't draft around a mandatory gap.
2. Follow `.claude/skills/risk-assessment-memo-generator/SKILL.md` exactly, starting with Step 0 (complexity triage) to decide which conditional steps (group structure, IT/ITGC depth, service org/specialist) apply to this engagement.
3. Use `.claude/skills/risk-assessment-memo-generator/io-spec.md` for schemas, the five-factor/likelihood × magnitude rating framework, the two-tier flagging rules, and the output artifact structure.
4. Assemble the drafted memo sections and matrix rows into the JSON payloads described in `src/audit_suite/risk_memo/build_memo.py` and `build_matrix.py`, then run them (`python -m audit_suite.risk_memo.build_memo <memo.json> <out.docx>` and `python -m audit_suite.risk_memo.build_matrix <matrix.json> <out.xlsx>`) to write the Word memo and Excel risk matrix to `$ARGUMENTS/Output/01_Risk_Assessment/`. Do not hand-write python-docx/openpyxl code for this — the scripts already handle formatting and, in the matrix, write real formulas for every roll-up/percentage cell. Then run `python -m audit_suite.risk_memo.recalc <matrix.xlsx> --pdf <memo.docx>`: it recalculates the matrix in place (safely, via a temporary folder), writes the memo's PDF copy, and fails if any cell shows an error. In the group roll-up, give each component a `Match` list of every Entity/Component label in the register that belongs to it; the roll-up's 'Risks not assigned to any component' row must be 0. Use a table's optional `widths` (relative column weights) in the memo payload for wide tables.
5. Run the pre-delivery checklist from the io-spec before finishing. List any hard gates hit, and everything logged to the Changelog and Escalation Log, in your final summary — don't bury them only inside the output files.
