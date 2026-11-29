# Report generation

1. Run `python tools/calc_company_annual.py input/<file>.xlsx`. It writes these files to `output/<file name>/`:
   - `calculation_results.json`
   - `Calculation_Results.xlsx`, with sheets Summary, Depreciation, s.55, Losses, Advance tax and Flags
   - `figures_for_recommendations.md`
2. Claude writes `output/<label>/recommendations.md`:
   - 4-7 numbered, ranked recommendations;
   - each one a bold headline plus 1-3 sentences;
   - each one cites the `domains/` rule.

   Quote BDT figures exactly as they appear in `figures_for_recommendations.md`. That covers totals, schedule rows and advance-tax instalments. Percentages of the company rate and the turnover-tax rate are also allowed. Never compute a new figure in prose: compare alternatives with the `tools/` calculators in chat or in a separate report instead.
3. Rerun with `--recommendations output/<label>/recommendations.md`. The number check (`reporting/narrative.py`) rejects any figure not in the results, with exit code 2 and the figures named. If it does, fix the prose and rerun. Years 2000-2100 are ignored.
4. `Tax_Planning_Report.docx` (`reporting/docx_report.py`) contains:
   - title block;
   - key-figures table;
   - computation table, with taxable income, total tax and balance payable shaded;
   - depreciation, s.55, loss and advance-tax schedules (only those with content);
   - recommendations, flags and the fixed limitations paragraph;
   - a footer with the draft notice and page number.

   Do not write a limitations section in `recommendations.md`.
5. Check the report before delivering it. Convert it with `soffice --headless --convert-to pdf` and view the pages.

For a fuller client deliverable, with cover, contents, KPI cards, charts, slides and a workbook, write a JSON spec with the engine figures and build it with `tools/io/build_output.py`.
