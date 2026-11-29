# Rate-table maintenance

The engine reads three tables. Each figure has one home.

| Table | Holds | Checked by |
|---|---|---|
| `reference/corporate_rates_by_ay.csv` | company rates by category and assessment-year range, standard and bank-transfer | `tests/test_rates_consistency.py` (against `rates_by_assessment_year.json`); category sweep in the scenario package |
| `reference/depreciation_rates_third_schedule.csv` | Third Schedule normal and initial rates by asset class | `tests/test_bd_annual_engine.py` |
| `reference/deduction_limits_by_ay.json` | s.55 caps, passenger-car cost cap and the accelerated-depreciation scheme, by assessment-year period | `tests/test_bd_annual_engine.py` |

The turnover-tax rates are in `calc_corporate.sector_turnover_rate`. The filing window is in `rates_by_assessment_year.json`.

## Changing a value (Finance Act, SRO)
1. Read the gazette or SRO. Follow the AGENT.md update procedure. If the new figure differs from the stored one, list both positions in `reference/conflicts_to_confirm.md` until it is confirmed.
2. **Add a new year range; never overwrite an old year.** Old assessment years must still compute with the rates of their time.
3. Fill the Source, Tag and Last Verified columns. The JSON has `source` and `tag` per period.
4. Rebuild the workbook so its hidden Rates sheet and dropdowns pick up the change:

   ```
   python tools/bd_annual/build_intake_workbook.py
   ```

5. Run the scenario package and the tests:

   ```
   python tests/bd_annual/scenario_package/run_package.py --index
   python tests/run_all.py
   ```

   If a core scenario's expected figures change because the law changed, re-check them by hand. Then update its `.expected.json` and say why in `inbox/CHANGES.md`.
6. If a calculation rule changes (not just a rate), change the module in `calc/` **and** the matching formula in `DASH_ROWS` of `build_intake_workbook.py`. `tests/test_bd_annual_dashboard.py` recalculates the workbooks with LibreOffice and fails if the Dashboard and the engine disagree.
