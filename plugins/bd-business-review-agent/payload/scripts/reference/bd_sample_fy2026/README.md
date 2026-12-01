# Reference build: Kashful Foods Group, FY2026 (Bangladesh practice client)

These scripts built the FY2026 deliverables for the synthetic `TEST-BD-Sample-FY2026` client (input:
`sample-data/bd-sample-test-data/Business_Review_BD_Sample_Input_FY2026.xlsx`; answer key:
`sample-data/answer-keys/BD_Sample_Answer_Key_FY2026.xlsx`). It is the first Review cycle run in BDT on a 30 June income
year, so **start a Bangladeshi cycle from this folder**; `scripts/reference/meridian_fy2025/` stays as the international
(USD, calendar-year, mixed-standard) example.

| Script | Phase | Module | Role |
|---|---|---|---|
| `common_paths.py` | - | - | Finds the project folder from `<outputs>/<Period>/_work/` (first parent with `scripts/brlib.py`, else `BR_PROJECT`) |
| `common.py` | - | - | Loads `model.json`; engagement folders; module stamps; firm profile; BDT number / date formatting shared by memo, deck and sign-off |
| `notes.json` | 1-2.5 | Intake | Judgment items added to the Data Validation Report (`profile_inputs.py --notes`) |
| `build_model.py` | 3-5 | Intake / Review | Parses the input, consolidates (BD03 USD -> BDT, current-rate), eliminates intercompany, runs the analysis and the Bangladesh statutory tests, writes `model.json` and `_handoff/history.json` |
| `build_workbook.py` | 6 | Review | Formula-driven history workbook -> `2_Review/<Period>_Review_Model_BDT.xlsx` (23 tabs incl. **Statutory & Tax (BD)** and a **Bank** tab); `xlsx_audit.py` PASS |
| `build_memo.py` | 6 | Reporting | Executive memo via `scripts/report/docx_kit.py` |
| `build_deck.py` | 6 | Reporting | Board deck (16 slides) via `scripts/report/pptx_kit.py` |
| `build_signoff_spec.py` | 9 | QA | Control figures for `scripts/build_signoff.py`, read from the Excel-recalculated workbook |

## Run order (what the cycle ran)

```
set BR_CLIENT=TEST-BD-Sample-FY2026          (PowerShell: $env:BR_CLIENT = "TEST-BD-Sample-FY2026")
python scripts/verify_setup.py
python scripts/qa/tax_tables.py                                     # audit the tax table before using it
python scripts/profile_inputs.py                                    # Phase 1-2.5 -> 1_Validation report, then PAUSE
python scripts/profile_inputs.py --notes <Output>/2026-FY/_work/notes.json
   ... Phase 2.5 checkpoint: present the report, wait for the go-ahead ...
cd <Output>/2026-FY/_work
python build_model.py && python build_workbook.py
python <project>/scripts/verify_workbook.py ../2_Review/2026-FY_Review_Model_BDT.xlsx     # Excel recalculation
python build_memo.py && python build_deck.py
python <project>/scripts/render_deck.py ../2_Review/2026-FY_Review_Deck_BDT.pptx           # look at every slide
python <project>/scripts/final_qa.py --period 2026-FY --currency BDT --module Review --period-text FY2026 --basis IFRS --expect "Revenue=..." ...
python <project>/scripts/qa/check_attribution.py <Output>/2026-FY
python build_signoff_spec.py && python <project>/scripts/build_signoff.py --spec signoff_inputs.json
python <project>/scripts/qa/engagement_summary.py <Output>/2026-FY
```

`verify_workbook.py` must run before `build_signoff_spec.py`: it saves Excel's computed values, which the spec reads.

## What is Bangladesh-specific here (reuse the pattern, not the facts)

- **Period:** `Fiscal Year Start Month` 7 -> FY2026 = income year 2025-26 (1 Jul 2025 - 30 Jun 2026), assessment year
  2026-27; fiscal quarters Q1 = Jul-Sep ... Q4 = Apr-Jun; the period label `2026-FY` comes from the profiler.
- **Currency:** BDT reporting, ISO code on every figure, international grouping, crore only as a reading aid; an EPZ
  entity keeping USD books translated at the file's own spot / average rates.
- **Foreign-currency bank accounts inside a BDT entity** (an Export Retention Quota account) are translated at the
  month-end rate before cash is tied to the bank (playbook 2.8); the Bank tab shows the translation as formulas.
- **Statutory & Tax (BD) tab:** WPPF (5% of profit when the Labour Act thresholds are met), corporate tax at the company
  category's rate vs the minimum (turnover) tax on gross receipts, VAT payable trend (Mushak 9.1 arrears), advance income
  tax vs the year's charge, USD LC payables FX loss and stress, export receivable days vs the repatriation limit. Every
  rate and threshold is a named, blue input cell citing its entry in `config/bangladesh-tax-tables.json` /
  `config/bd-fx-rules.json`, looked up by `scripts/qa/tax_tables.py` in `build_model.py`. The amounts are shown as
  review estimates (pro forma), never booked into the client's figures.
- **Seasonality:** months whose salary rows carry the company's "Eid ... festival bonus" note are treated as seasonal:
  statistical spikes in those months go to an "Explained - not red flags" list instead of the red-flag log.
- **Going-concern list:** the playbook's indicators plus "statutory dues in arrears", labelled as a Bangladesh addition.

**Do not reuse these for another cycle as-is.** They hardcode the BD01 / BD02 / BD03 entity codes, account-name keywords,
this year's periods and, in the memo and deck, narrative facts specific to this dataset (Meghna Trade Links' churn, the
cash credit draw, the June goods in transit and so on). For a new cycle, Claude writes fresh scripts to
`<outputs>/<Period>/_work/` that follow this split (model, then workbook, then memo and deck reading from the model) and
take every fact from that cycle's data.
