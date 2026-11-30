---
description: Run the Revenue Contract Review Agent on a single contract corpus folder
argument-hint: [path-to-contract-folder]
---

Review the contract corpus located at: $ARGUMENTS

`<engagement>` is the engagement folder that contains this package, i.e. the package is `<engagement>/Input/06_Revenue_Contracts/<package>/`. The review's working files (.md, .json) go to `<engagement>/Working/06_Revenue_Contracts/`; the Word, Excel and PDF deliverables go to `<engagement>/Output/06_Revenue_Contracts/`.

1. List every file in that folder. Exclude any file named `ANSWER-KEY*` or anything under a `qa-answer-keys/` subfolder — those are QA-only and must never be treated as contract input. Note in the final report if any were excluded.
2. Run `python -m audit_suite.revenue.extract_text <folder> <engagement>/Working/06_Revenue_Contracts/staging/<folder-name>` to stage a Read-able copy of the corpus. The subagent's tools (Read/Grep/Glob/Write) cannot extract text from `.docx` directly, so this converts each `.docx` to plain text (tables included) while passing `.pdf`/`.txt`/`.md` through unchanged. If this step fails, stop and report the error rather than pointing the subagent at unreadable files.
3. Invoke the `revenue-contract-reviewer` subagent on the staged folder (`<engagement>/Working/06_Revenue_Contracts/staging/<folder-name>`), mode = single, per `docs/revenue/io-spec.md`. Tell it plainly that these are staged text extractions of the original corpus (note this in filenames/context) so it knows clause citations should reference section/paragraph text rather than assuming page numbers are preserved from the original docx.
4. The subagent saves the resulting memo to `<engagement>/Working/06_Revenue_Contracts/<folder-name>-memo.md` and the structured equivalent to `<engagement>/Working/06_Revenue_Contracts/<folder-name>.json`.
5. Run `python -m audit_suite.revenue.render_outputs contract <engagement>/Working/06_Revenue_Contracts/<folder-name>.json --out-dir <engagement>/Output/06_Revenue_Contracts` to produce `<engagement>/Output/06_Revenue_Contracts/<folder-name>-memo.docx`, `<engagement>/Output/06_Revenue_Contracts/<folder-name>-workbook.xlsx`, and `<engagement>/Output/06_Revenue_Contracts/<folder-name>-memo.pdf`. If this fails, report the error rather than silently skipping the docx/xlsx/pdf deliverables.
6. Report back: contract name, PO count, red-flag count by severity, overall risk rating, and the saved file paths (.md, .json, .docx, .xlsx, .pdf). Do not paste the full memo into the chat.
