# Scenario 5: Company rate, bank-transfer test and turnover floor

**Facts.** Non-listed company, AY 2026-27, taxable income BDT 10,000,000. Turnover BDT 200,000,000 (or 300,000,000 in case C).

**Figures (`calc_corporate.company_tax`).**
| Case | Rate | Normal tax | Turnover tax (1%) | Liability |
|---|---|---|---|---|
| A: all receipts by bank transfer | 25.0% | 2,500,000.00 | 2,000,000.00 | 2,500,000.00 |
| B: bank-transfer condition not met | 27.5% | 2,750,000.00 | 2,000,000.00 | 2,750,000.00 |
| C: A with turnover 300,000,000 | 25.0% | 2,500,000.00 | 3,000,000.00 | 3,000,000.00 |

**Takeaways.** Meeting the condition saves BDT 250,000.00. In case C the 1% turnover tax exceeds normal tax by BDT 500,000, which is carried forward and set against later years' excess of regular tax (NBR Paripatra 2026-27 example 28) `[V]`. The 1% rate applies because receipts exceed BDT 4 crore; receipts of 2-4 crore pay 0.5% and up to 2 crore nothing (SRO 324/2026) `[V]`. Figures re-run with `calc_corporate.company_tax` on 2026-11-08.
