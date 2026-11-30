---
description: Run the Revenue Contract Review Agent across multiple contract corpus folders and produce a portfolio rollup
argument-hint: [parent-folder-containing-multiple-contract-folders]
---

Review every contract corpus under: $ARGUMENTS

`<engagement>` is the engagement folder that contains this package, i.e. the package is `<engagement>/Input/06_Revenue_Contracts/<package>/`. The review's working files (.md, .json) go to `<engagement>/Working/06_Revenue_Contracts/`; the Word, Excel and PDF deliverables go to `<engagement>/Output/06_Revenue_Contracts/`.

1. Treat each immediate subfolder as one separate contract corpus. Exclude any `qa-answer-keys` folder and any file named `ANSWER-KEY*` from analysis entirely.
2. For each contract folder, run `python -m audit_suite.revenue.extract_text <contract-folder> <engagement>/Working/06_Revenue_Contracts/staging/<contract-name>` to stage a Read-able copy. The subagent's tools (Read/Grep/Glob/Write) cannot extract text from `.docx` directly, so this converts each `.docx` to plain text (tables included) while passing `.pdf`/`.txt`/`.md` through unchanged. If this step fails for a contract, stop and report the error rather than pointing the subagent at unreadable files.
3. Invoke the `revenue-contract-reviewer` subagent once per staged contract folder, mode = batch, per `docs/revenue/io-spec.md`. Tell it these are staged text extractions of the original corpus, so clause citations should reference section/paragraph text rather than assuming page numbers are preserved from the original docx.
4. Save one memo (`.md`) and one structured file (`.json`) per contract under `<engagement>/Working/06_Revenue_Contracts/` (working files; only the rendered .docx/.xlsx/.pdf go to Output), plus a portfolio rollup at `<engagement>/Working/06_Revenue_Contracts/portfolio-rollup.md` and `<engagement>/Working/06_Revenue_Contracts/portfolio-rollup.json` (contracts reviewed, aggregate variable consideration exposure, red-flag heatmap, risk-stratified list, high-severity contracts).
5. For each contract's `.json`, run `python -m audit_suite.revenue.render_outputs contract <engagement>/Working/06_Revenue_Contracts/<contract-name>.json --out-dir <engagement>/Output/06_Revenue_Contracts` to produce its `.docx` memo, `.xlsx` workbook, and `.pdf` memo. Then run `python -m audit_suite.revenue.render_outputs portfolio <engagement>/Working/06_Revenue_Contracts/portfolio-rollup.json --out-dir <engagement>/Output/06_Revenue_Contracts` to produce `<engagement>/Output/06_Revenue_Contracts/portfolio-rollup.xlsx` and `<engagement>/Output/06_Revenue_Contracts/portfolio-rollup.pdf`. If any render fails, report the error rather than silently skipping it.
6. Report back the risk-stratified list as a short table in chat, plus the output folder path. Do not paste full memos.
