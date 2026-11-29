# Scenario 1: Salaried individual, AY 2026-27

**Facts.** Resident employee, no special category, taxable salary BDT 1,800,000 for income year 2025-26 (AY 2026-27). Eligible investment BDT 300,000. Choice: file 15 Sep 2026 or 10 Feb 2027.

**Issues.** Slab tax, investment rebate (lowest of 3% of taxable income, 10% of investment, BDT 750,000), filing-window effect.

**Figures (tools: `calc_pit.income_tax`).**
| Case | Slab tax | Rebate | Income tax | Filing adjustment | Payable |
|---|---|---|---|---|---|
| Invest 300,000, file 15 Sep 2026 | 240,000.00 | 30,000.00 | 210,000.00 | -10,500.00 | 199,500.00 |
| Invest 300,000, file 10 Feb 2027 | 240,000.00 | 30,000.00 | 210,000.00 | 4,200.00 | 214,200.00 |
| No investment, file 15 Sep 2026 | 240,000.00 | 0.00 | 240,000.00 | -12,000.00 | 228,000.00 |

**Takeaways.** The 10%-of-investment limit (BDT 30,000) is below 3% of income (BDT 54,000), so investment is the binding cap: more investment up to BDT 540,000 would raise the rebate. Filing early (1 Jul-30 Sep) earns a 5% rebate capped at BDT 25,000; filing in Jan-Mar adds 2% (minimum BDT 3,000); Apr-Jun 5% (minimum BDT 5,000) – ITA s.170(1) as substituted by FA 2026 `[V]`. Rebate = lowest of 3% of taxable income, 10% of eligible investment, BDT 7.5 lakh (FA 2026 Sch.2) `[V]`. Figures re-run with `calc_pit.income_tax` on 2026-11-08.

**Planning pattern.** Size investment to the lowest of the three limits; file in 1 Jul-30 Sep.
