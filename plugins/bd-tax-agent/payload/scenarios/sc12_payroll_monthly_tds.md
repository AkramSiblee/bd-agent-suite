# Scenario 12: Employer's monthly salary TDS, income year 2026-27 (AY 2027-28)

**Facts.** A private company employs a manager (outside the Labour Act "worker" definition, s.2(49)(kha)) on basic BDT 100,000 and allowances BDT 50,000 a month, plus two festival bonuses totalling BDT 200,000 in the income year 1 Jul 2026-30 Jun 2027. No car or housing. In July the employee declares a rebate investment of BDT 300,000. The payroll team deducted only BDT 60,000 in July-December.

**Issues.** s.86 average-rate deduction on estimated income; the s.86(4) true-up after under-deduction; deposit and return dates; the effect of the investment declaration.

**Figures (tools: `calc_payroll.monthly_tds`, which uses `calc_salary.salary_tax` and the AY 2027-28 rate block; `calc_keydates`).**
| Item | BDT |
|---|---|
| Gross employment income (150,000 x 12 + 200,000) | 2,000,000.00 |
| Exempt portion (lower of 1/3 or 500,000) | 500,000.00 |
| Taxable income | 1,500,000.00 |
| Rebate (lowest of 3% x 1,500,000, 10% x 300,000, 750,000) | 30,000.00 |
| Annual tax | 140,000.00 |
| Average rate | 9.33% |
| Monthly TDS from July (140,000 / 12) | 11,666.67 |
| Monthly TDS from January after only 60,000 deducted ((140,000 - 60,000) / 6) | 13,333.33 |
| Annual tax if no investment is declared | 170,000.00 |
| Monthly TDS from July without the declaration | 14,166.67 |

| Date | Event | Law |
|---|---|---|
| 16 Aug 2026 (statutory 14 Aug, a Friday) | Deposit of July's TDS | Withholding Tax Rules 2026 rule 9 `[V]`; shift `[verify]` |
| 25 Oct 2026 | Withholding return for Jul-Sep with the annual salary statement | ITA s.177(3); rule 13 `[V]` |
| 11 Aug 2026 | Latest July wage date for Labour Act workers on the same payroll (7th working day; 5 Aug holiday) – the manager's own contract governs his or her pay date | Labour Act s.123(1) `[V]` |

**Takeaways.** s.86(1) requires the average rate on the employee's estimated income for the year; s.86(4) lets the employer recover an earlier shortfall in the remaining months, so the January re-estimate raises the deduction to BDT 13,333.33 – not a lump deduction in June. The investment declaration is worth BDT 30,000 of tax (BDT 2,500 a month), but the employer should ask for evidence before the year-end: if the investment is not made, the employee owes the difference on the return. From 1 Jul 2026 an employer that under-deducts pays the shortfall plus 50% (s.56 as substituted by FA 2026) `[V]`. Salary must be paid by bank transfer to stay deductible for the company (s.55) `[V]`. Figures run with `calc_payroll.monthly_tds` and `calc_keydates` on 2026-11-29; tests in `tests/test_payroll.py`.

**Planning pattern.** Estimate in July, re-estimate in January (or whenever pay changes), keep the employee's investment evidence, and deposit by the rule 9 date.
