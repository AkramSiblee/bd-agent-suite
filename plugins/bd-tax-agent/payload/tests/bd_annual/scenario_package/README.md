# Engine scenario package

Run: `python tests/bd_annual/scenario_package/run_package.py --index`. It also runs inside `tests/run_all.py` via `tests/test_bd_annual_package.py`. `--index` writes `Package_Index.xlsx`, with one row per case.

## 1. Core scenarios (`1_core_scenarios/`)
Each case is an intake plus `.expected.json`. The figures were checked by hand when each case was added. All cases are AY 2026-27, income year 2025-26.

| Case | What it tests | Hand check |
|---|---|---|
| c01 basic, bank transfer | reduced rate 25% | 38.0m x 25% = 9.5m; credits 7.5m -> 2.0m payable |
| c02 turnover tax governs | 1% band over 4 crore | normal 8m x 27.5% = 2.2m < turnover 1bn x 1% = 10m |
| c03 loss year | 0.2% first-3-years band; loss b/f kept | 30m x 0.2% = 60,000; 2m loss carried forward |
| c04 listed dividends | ss.22-23 | 150m x 20% = 30m; s.22 10% x (36m - 20m) = 1.6m; s.23 10% x 30m = 3m |
| c05 tobacco | 45% vs 3% and the 2.5% surcharge | 27m vs 27m; surcharge 1.5m |
| c06 accelerated depreciation | 60% year 1 | 100m x 60% + 6m x 10% = 60.6m; taxable 39.4m |
| c07 s.55 non-bank and perquisites | 25% of non-bank when over 50% | 24m x 25% = 6m; perquisite 4m - 2.5m = 1.5m |
| c08 late filing, turnover tax b/f | 2% charge; b/f used | 1.65m - 0.2m = 1.45m; 2% = 29,000 |
| c09 comprehensive | every intake block; credits exceed tax; late-filing charge netted against the refund | depreciation 74,817,500; s.55 38,396,825; losses 19.5m (AY 2019-20 expired); 86,429,325 x 27.5% = 23,768,064.38 - 1.1m b/f; credits 26.6m; charge 2% = 453,361.29; refund 3,478,574.33 |

## 2. Category sweep (generated)
Every category and assessment year in `reference/corporate_rates_by_ay.csv`, with and without the bank-transfer test. The rate applied must equal the table.

## 3. Data-defect tests (`3_data_defect_tests/`)
Each intake must be refused with an `IntakeError` containing the stated text:
- missing turnover;
- unknown category;
- one-person company with no AY 2026-27 rate;
- an Ordinance year;
- unknown asset class;
- a loss dated in a future year;
- non-bank payments larger than the total;
- a bad TIN or date.
