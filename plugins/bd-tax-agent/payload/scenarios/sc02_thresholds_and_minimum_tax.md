# Scenario 2: Thresholds and minimum tax

**Facts.** Taxable income BDT 410,000, AY 2026-27. Three taxpayers: a woman, a general taxpayer, a first-time general taxpayer.

**Figures (`calc_pit.income_tax`).**
| Taxpayer | Threshold | Slab tax | Minimum tax applied | Income tax |
|---|---|---|---|---|
| Woman (threshold 450,000) | 450,000.00 | 0.00 | False | 0.00 |
| General (threshold 400,000) | 400,000.00 | 1,000.00 | True | 5,000.00 |
| General, new taxpayer | 400,000.00 | 1,000.00 | False | 1,000.00 |

**Takeaways.** Above the threshold the minimum tax (BDT 5,000; 1,000 for new taxpayers) exceeds the slab tax of BDT 1,000. The minimum tax applies to any individual whose total income exceeds the tax-free threshold (FA 2026 Sch.2 Part 1 para (cha)) `[V]`; re-run 2026-11-08. Bill-stage thresholds (375,000/425,000) would give different results: do not use.
