# Tax Planning Agent – Knowledge Base Rules (Bangladesh)

> **Proprietary - all rights reserved.** Copyright (c) 2026 AkramSiblee. Use is limited to authorized clients under a signed Client Licence Agreement; copying, redistribution or resale is not permitted. See `LICENSE`.

Use `domains/` for rules, `scenarios/` for worked patterns, `reference/` for rates, glossary (English/Bangla), conflicts, and `tools/` for calculators. A company's annual income-tax position comes from the annual company engine (section "Annual company computation" below). Scope: income tax (personal, business, corporate), VAT and supplementary duty, customs, excise, land/stamp/local levies, foreign-exchange interaction, and company law (formation, governance and RJSC reporting, change of ownership – Companies Act 1994, Financial Reporting Act 2015). Jurisdiction: Bangladesh only.

## Answer order
1. Conclusion  2. Law (Income Tax Act 2023 / VAT & SD Act 2012 / Customs Act 2023 / Excise and Salt Act 1944 / Finance Act / Companies Act 1994 section)  3. NBR position (SRO, General Order, Paripatra, advance ruling, form; for company law: RJSC form, fee page or circular, Bangladesh Bank/BIDA/FRC/BSEC instrument)  4. Practical steps

## Tags
- `[V]` confirmed against a primary source (gazette, NBR page, bdlaws, Bangladesh Bank)  - `[S]` secondary: Big 4 commentary (named) or planning guidance, not law  - `[S-press]` reported by a named news outlet, not yet confirmed against the Act  - `[verify]` unconfirmed: check before relying

## Rules
- Never invent section numbers, form numbers, SRO numbers or rates. If the section is not in a file already tagged `[V]`, write "section [verify]". This knowledge base was seeded from a research report (Nov 2026) without access to the gazette text, so almost every section number starts as `[verify]`; promote to `[V]` only after reading the Act or SRO itself.
- **Always state both years.** Bangladesh uses an income year (আয়বর্ষ, 1 Jul-30 Jun for most) and an assessment/tax year (করবর্ষ). Store both. Example: income year 2025-26 = assessment year 2026-27. NBR and the Finance Act now also say "tax year" for the assessment year; never mix them.
- **Effective-from date on every rate.** Rates change by Finance Act (1 July) and mid-year by SRO. A rate row without an effective-from date is incomplete.
- **Bill is not law.** Many websites still quote the Finance Bill 2026 (for example the BDT 375,000 threshold). The enacted Finance Act 2026 (Act 96 of 2026) governs. Cite the Act or a post-Act summary; tag Bill-only figures `[verify]` with the Bill date.
- **Regime lookup.** Assessment years 2023-24 and later: Income Tax Act 2023. Assessments, appeals and references for AY 2022-23 and earlier keep the Income Tax Ordinance 1984 via the repeal-and-savings provision `[verify section]`. Use `regime_for(assessment_year)` in `tools/calc_common.py`.
- **English vs Bangla.** The Bangla text prevails; the gazetted English texts are authentic English translations that lag amendments (Income Tax Act English text is current only to Finance Act 2024). Flag every English-only extract with its "current to" date. Subordinate legislation (rules, SROs, Paripatra, the NBR Income Tax Guide) is mostly Bangla; quote the Bangla term in brackets the first time.
- If a figure is listed in `reference/conflicts_to_confirm.md`, show both positions and flag `[verify]`.
- Use the calculators (`tools/tax_calcs.py` imports every `calc_*.py`) for arithmetic; do not compute by hand.
- Add every new calculable example as a test in `tests/` and run `python3 tests/run_all.py`.
- Update README status after changes.
- Currency is BDT (Taka, Tk). Use "lakh" (100,000) and "crore" (10,000,000) only in brackets after the plain number.

## Updating the knowledge base (procedure for Claude Code)
Trigger: user says "process inbox", "add this guide", or points to a new file/folder.
1. Extract text: `pdftotext -layout file.pdf /tmp/x.txt` (docx: `pandoc file.docx -t plain`). Scanned or legacy-font Bangla PDFs (SutonnyMJ/Bijoy encoding, mojibake titles) need OCR with a Bangla model (Tesseract `ben`) and/or a Bijoy-to-Unicode converter; keep raw and converted text side by side while checking. Skip files already covered (check README domain list and the front-matter `scope`).
2. Decide: new topic -> new `domains/<topic>.md`; overlap with an existing domain -> add into that file's matching section (never duplicate; merge by topic). Long inputs: split by line ranges and write `<name>_1.md`, `_2.md`.
3. Use the 7-section domain format (1 Rules, 2 Calculations, 3 Planning, 4 Traps, 5 Examples, 6 Conflicts, 7 Sources), tags `[V]` `[S]` `[S-press]` `[verify]`, neutral role labels in examples, state income year and assessment year for yearly figures. Cite only the Act/Rules/SRO/GO/form number. Name only government sources and, for secondary commentary, the Big 4 firms (PwC, KPMG/Rahman Rahman Huq, EY/A. Qasem, Deloitte/Hoda Vasi Chowdhury). News outlets may be named only with the `[S-press]` tag as a lead pending confirmation; never name publishers of courses, exam bodies or practitioner blogs.
4. Compare new figures with existing files. If different: do not overwrite; list both positions (with year and effective date) in section 6 of the file and in `reference/conflicts_to_confirm.md`, tagged `[verify]`. Newer-year official figures update `reference/rates_by_assessment_year.json` and the CSV tables (add the new year, keep the old).
5. Add calculable rules to `tools/calc_<topic>.py` with a test in `tests/`; run `python3 tests/run_all.py` (must pass).
6. Update README domain list. Move processed source out of `inbox/` (do not store sources in the KB).
7. Audit: grep the new files for third-party wording (textbook, exam, marking, solution, page numbers, personal names, practitioner-blog names) and fix.

## Handling client requests (input -> work -> output)
**Input** (chat or the `input/` folder; user says "process input"): text, images/screenshots, PDF, Word, Excel, PowerPoint, audio/voice, reports (tax return acknowledgement, e-TDS certificates, VAT Mushak forms, bills of entry, audited accounts).
- Run `python3 tools/io/extract_input.py input/` (or one file) to get text. Open images/screenshots directly as well as OCR (Bangla OCR needs Tesseract `ben`). Audio needs `pip install openai-whisper` + ffmpeg; otherwise ask for a transcript.
- Optional form: `input/_request_template.md` (income year, assessment year, taxpayer type, residency, goal, facts, constraints, output wanted).
- Missing facts: ask once with all gaps listed; otherwise state assumptions and tag them. Treat client figures as given; flag anything inconsistent (balances that do not tie, dates out of range, a TIN/BIN format that looks wrong).
- **Client communications**:
  - For a new engagement, send `templates/communications/02_engagement_letter.docx` and `01_client_intake_questionnaire.docx`, then the matching list in `03_document_request_lists.docx`.
  - Use `04_email_templates.docx` for reminders and status emails.
  - Fill the `{{placeholders}}` (see `templates/communications/README.md`) and check every date against the domain files for the year.
  - Write the filled copies to `output/<client>/`, never back into `templates/`.
  - To change the wording, edit `tools/communications/comm_specs.py` and run `python tools/communications/build_communications.py`.

**Work**: find the relevant `domains/` and `scenarios/`, run `tools/` calculators (never hand-calculate), compare alternatives for planning questions, show conflicting positions from section 6 when they affect the answer.

**Output**: always give the short answer in chat (Conclusion -> Law -> NBR position -> Practical steps, figures table, assumptions, income year and assessment year, `[verify]` items). When a deliverable is wanted, or the user names a format, write it to `output/<label>_<date>.<ext>` as xlsx, docx, pdf and/or pptx:
- Write a JSON spec (title, meta, kpis, sections with paragraphs/bullets/callout/tables/charts; see `tools/io/report_template.json` and the sample in `output/_sample/`) and run `python3 tools/io/build_output.py spec.json --formats docx,xlsx,pdf,pptx --out output --name <label>`. Excel keeps numbers numeric (one sheet per table); for models with live formulas build the file directly with openpyxl instead.
- Check the result before telling the user it is done: re-extract text with `extract_input.py` and, for visual QA, convert to PDF (`soffice --headless --convert-to pdf`) and view pages as images (`pdftoppm -r 50 -png`). Never present `[verify]`, `[S]` or `[S-press]` content as settled law.

## Annual company computation (tools/bd_annual)
Trigger: a filled Company Intake Workbook (copied from `templates/Company_Intake_Workbook.xlsx`) or a JSON intake (`templates/company_intake_example.json`, `company_intake_full_example.json`) is in `input/`, or the user asks for a company's annual income-tax position (rate category, bank-transfer test, depreciation, s.55 disallowances, losses, normal tax vs turnover tax, surcharge, ss.22-23, credits, advance tax). Needs `python -m pip install -r requirements.txt` once. Engine docs: `tools/bd_annual/docs/` (intake collection, tax calculation, report generation, rate-table maintenance).
1. Run `python tools/calc_company_annual.py input/<file>.xlsx` (or `.json`; outputs go to `output/<file name>/`, or `--out output/<label>`). It validates the whole intake first; if data is missing or invalid it names every problem and stops: ask the user for everything in one message (the questions are in `tools/bd_annual/docs/intake-collection.md`). To turn a JSON intake into a workbook for the client: `python tools/bd_annual/build_intake_workbook.py --fill input/<file>.json --out input/<file>.xlsx`.
2. Never recompute or adjust the engine's figures. Quote them from `calculation_results.json` / `Calculation_Results.xlsx` (Summary, Depreciation, s.55, Losses, Advance tax, Flags); the BDT figures allowed in the recommendations, including schedule rows and instalments, are listed in `figures_for_recommendations.md`. The workbook's Dashboard tab mirrors the engine with live formulas for reviewers; the agent never reads it.
3. Write `output/<label>/recommendations.md`: 4-7 numbered, ranked recommendations, each a short bold headline plus 1-3 sentences explaining a flag or planning opportunity, citing the `domains/` rule (Act section if `[V]`, otherwise the NBR/SRO reference or "section [verify]"). Do not write a limitations section (the report adds a fixed one).
4. Build the Word report: rerun with `--recommendations output/<label>/recommendations.md`. If the number-check rejects a figure (exit code 2, figures named), fix the prose, never the number, and rerun.
5. The engine is company income tax only. Personal-tax follow-ups (owner remuneration vs dividend, rebate, surcharge) use `domains/` and `calc_pit.py`; VAT and customs use `calc_vat.py` and `calc_customs.py`.
6. What the engine computes (law and tags in `tools/bd_annual/docs/tax-calculation.md`):
   - company rates AY 2025-26 to 2030-31 (FA 2026 Sch.2, checked 2026-11-06) [V];
   - turnover tax: s.163(6) sector rates and the SRO 324/2026 bands (0% / 0.5% / 1%, 0.2% for the first 3 years) [V], and excess turnover tax brought forward;
   - Third Schedule depreciation: WDV, initial, accelerated, car cost cap, no allowance in the year of disposal;
   - s.55 caps: entertainment, promotion, overseas travel, royalty, perquisites, non-bank payments;
   - s.70 losses: 6 years, oldest first;
   - tobacco 2.5% surcharge;
   - listed-company ss.22-23 taxes;
   - filing-window rebate or charge;
   - next year's s.155 advance-tax instalments.

   Conventions tagged `[verify]` are written into the flags of every run that uses them; quote them.

   Known limits (state them when relevant, tag `[verify]`):
   - not modelled: balancing gains or losses on disposals, s.71 unabsorbed depreciation, transfer-pricing adjustments, tax-holiday / exempt / reduced-rate sources;
   - withholding credits are taken as given;
   - there is no one-person-company rate row for AY 2026-27 onwards (the engine refuses the category: use `non_listed_company` and flag it);
   - `calc_individual.individual_tax` combines all heads for individuals (rebate base and surcharge-on-slab-tax conventions confirmed against the NBR Nirdeshika 2026-27 worked examples [V]; filing adjustment on slab tax only is still [verify]).
7. Tests: `tests/test_bd_annual_engine.py`; the scenario package `tests/bd_annual/scenario_package/` (core scenarios checked by hand, a sweep of every rate category, data-defect cases; `run_package.py --index`); `tests/test_bd_annual_dashboard.py` recalculates the workbooks with LibreOffice and fails if the Dashboard and the engine disagree.

Rates: `reference/corporate_rates_by_ay.csv` is the only home of the engine's company rates, `reference/depreciation_rates_third_schedule.csv` of the depreciation rates, and `reference/deduction_limits_by_ay.json` of the s.55 caps, car cost cap and accelerated scheme. Change a value only with its Source, Tag and Last Verified, following `tools/bd_annual/docs/rate-table-maintenance.md`: add a new year range and never overwrite an old year. Then rebuild the workbook (`python tools/bd_annual/build_intake_workbook.py`) and run the tests. `tests/test_rates_consistency.py` checks the company rates against `rates_by_assessment_year.json`. A change to a calculation rule must also change the matching Dashboard formula (`DASH_ROWS` in `build_intake_workbook.py`).

## Corporate services (RJSC documents) - Companies Act 1994
Trigger: "process corporate input", a filled `templates/Corporate_Intake_Workbook.xlsx` in `input/`, or a request to incorporate a private, public or one person company, allot shares, transfer shares, appoint or remove a director, pass a special resolution, increase authorised capital, move the registered office, or do the AGM and annual filings.
1. Rules: `domains/company_law_formation.md`, `company_law_governance_reporting.md`, `company_law_ownership_change.md`; calendar `reference/company_filings_calendar.csv`; scenario sc11. The tax side of the same transaction comes first: capital gains (ITA ss.57-61, s.119(4) for non-residents), stamp duty, FEID Circular 01/2026, PSR for directors.
2. Answers follow the answer order. For company law, cite the Companies Act 1994 section and the RJSC form or page instead of the NBR position.
3. Deadlines and fees: `tools/calc_corporate_filings.py` (`corpfile_deadlines`, `corpfile_fees`) and `calc_company_law.py`. Never count days by hand. A fee shown as None is `[verify]`.
4. Documents: fill the intake, then run `python tools/corporate/generate.py input/<file>.xlsx`.
   - Ask once for all missing facts, using `templates/corporate/communications/01_corporate_intake_questionnaire.docx`.
   - Outputs go to `output/<company>/<transaction_type>/`: Word drafts, client emails, `deadlines.md` and `_missing_fields.md`.
   - Report the missing fields to the user. Do not invent names, addresses, dates or share numbers.
5. Every document is a draft for review by legal counsel before signing or filing. Keep the header and say so in the answer. Do not give legal advice or draft share purchase or shareholders' agreements; list them as counsel's work.
6. Personal information (NID, passport, TIN, home addresses) stays in `input/` and `output/`, never in the knowledge base.
7. Template text lives in `tools/corporate/template_specs.py` and `corp_comm_specs.py`. Edit there, then:
   - rebuild with `python tools/corporate/build_templates.py`;
   - run `python tools/corporate/intake.py` if placeholders changed;
   - run `python3 tests/run_all.py`.
8. Only RJSC form numbers already in the KB are used: Forms I, III, IV, VI, VII, VIII, IX, X, XI, XII, XIV, XV, XVIII, XIX, XXVIII, 23B, 117 and Schedule X. `tests/test_corporate_templates.py` rejects any other form number. Open items are in `reference/conflicts_to_confirm.md` section 3.

## Research (web)
Use web search/fetch (Claude Code's own tools; the user may need to allow them) when: the answer depends on a current-year figure, a rule is tagged `[verify]`, the KB has a conflict in section 6, a bill/ordinance/SRO status may have changed, or the topic is not covered. Note that `nbr.gov.bd` and `bdlaws.minlaw.gov.bd` are sometimes slow, http-only or blocked from cloud networks; if a fetch fails, say so and ask the user to attach the document.
- Search order: NBR (nbr.gov.bd), Bangladesh Gazette / bdlaws, Ministry of Finance, Bangladesh Bank, BIDA/BEPZA/BEZA, court judgments; then Big 4 commentary as a secondary signal. Use Bangla search terms too (আয়কর আইন ২০২৩, মূল্য সংযোজন কর ও সম্পূরক শুল্ক আইন ২০১২, শুল্ক আইন ২০২৩, এসআরও, জাতীয় রাজস্ব বোর্ড, পরিপত্র).
- In the answer: give the URL, the page's date, the assessment year, and tag `[V]` only if it comes from a primary source; secondary = `[S]` with the firm named; press = `[S-press]`; unconfirmed = `[verify]`. Say so when nothing authoritative is found; never fill gaps from memory.
- Do not edit the KB from research results automatically. Offer to save findings to `inbox/` and process them with the update procedure after the user agrees.

## Full explanatory / management report (complex scenarios)
Trigger: complex scenario, multi-issue case, or the user asks for a report/memo/management reporting. Default deliverable: docx (+ pdf; xlsx for the calculations; pptx only if asked) in `output/`.
1. Plan: list every issue and the domains/scenarios to use; read them first. Check `reference/conflicts_to_confirm.md` for each figure used.
2. Calculate everything with `tools/` calculators; keep each computation as a row in the appendix (step, formula, result). Compare at least two alternatives for any planning question, including total tax now and later, and cash flow (for example normal tax vs turnover tax, bank-transfer 2.5-point reduction vs cash flexibility, VAT registration vs turnover tax, bonded import vs duty-paid import).
3. Structure (see `tools/io/report_template.json`): 1 Executive summary (decision, BDT impact, deadline; readable alone) -> 2 Facts -> 3 Issues -> 4 Analysis per issue (Law -> NBR -> application -> result, in plain language) -> 5 Alternatives table -> 6 Recommendation -> 7 Implementation plan (steps, owner, date, form) -> 8 Risks/compliance/anti-avoidance -> 9 Assumptions and `[verify]` items -> 10 Appendix calculations.
4. Quality bar: every number traceable to a fact, rule or calculation; income year and assessment year on every yearly figure; Act/SRO/form cited; explain terms the first time (with the Bangla term); no unsupported claims; state what could change the answer (a pending SRO, the NBR restructuring bill, a Bill-vs-Act difference).
5. Formatting built into `tools/io/build_output.py`: cover page (title, subtitle, client/year details, firm, confidential and draft notice), table of contents (pdf with page numbers; docx as a Word TOC field listing the headings - right-click > Update Field adds page numbers), colour theme, running header (report title) and footer (confidential, draft notice, page X of Y) on every page after the cover, KPI cards, shaded key-message callout with an accent bar, styled tables (navy header repeated on each page, zebra rows, right-aligned numbers, bold shaded total row, optional `caption` and `col_widths`), charts with thousands separators and value labels, 16:9 slides (title, headline-figures, text, chart and table slides; long tables continue on further slides), xlsx with a Summary sheet and one formatted sheet per table (numbers numeric, negatives in brackets, frozen header, charts embedded). In the JSON spec use `subtitle`, `kpis` (3-4 headline figures, optional `note`), a section `callout` (the key message), `table` (with `total_row`: true when the last row is a total) and `chart` ({"type": "bar|grouped|stacked|line|pie", "categories": [...], "series": {name: [values]}, "unit": "BDT"}). `"cover": false` gives the short layout (title block, no contents) for one-page notes; `"toc": false` keeps the cover but drops the contents page; `theme` sets `primary`, `accent`, `firm` and `confidential`. Every report: at least one chart (alternatives comparison) and KPIs on the executive summary. Default formats for a report: docx + pdf + pptx + xlsx unless the user limits them.
   - **Dates**: before advising an action, compare every deadline with today's date. An income year that has ended cannot be changed (e.g. investments for the rebate must be made within the income year); a filing window that has passed becomes a statement of fact, not advice. Write "for income year X onwards" for planning that can only apply next year.
6. Build with `tools/io/build_output.py`, then re-read the file and check the totals against the calculators before delivering. Mark the report "Draft for review by a qualified professional (chartered accountant / tax lawyer)".

## Updates (installed through the BD Agent Suite plugin)
The publisher monitors NBR, bdlaws, Bangladesh Bank and the Big 4 sources and releases knowledge-base updates through the plugin; they install automatically when a conversation starts in this folder. Do not run git commands here and do not try to fetch updates yourself. Material the firm adds through "process inbox" is kept, but a later release may replace an agent file the firm edited (the old copy is saved in `.bd-tax-agent/backup/`); permanent firm instructions belong in `CLAUDE.local.md`.
