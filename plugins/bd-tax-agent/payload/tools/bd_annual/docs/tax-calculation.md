# Tax calculation

The orchestrator is `engine.py`, which calls the modules in `calc/`. Each step lists its law and tag. Conventions tagged `[verify]` are also written into the flags of every run that uses them.

| # | Step | Module | Law | Tag |
|---|---|---|---|---|
| 1 | Accounting profit + manual add-backs - manual deductions | engine | ss.49-56 | - |
| 2 | Book depreciation added back; Third Schedule allowance deducted (WDV; initial 10% buildings / 25% machinery in the first year; accelerated 60/40 from AY 2026-27, 50/30/20 before; car cost cap BDT 60 lakh from AY 2026-27, 30 lakh before; no allowance in the year of disposal) | `calc/depreciation.py` | Third Schedule paras 3-7 | [V] rates; start year of the FA 2026 changes [verify] |
| 3 | s.55 caps: entertainment 4% of income before entertainment; promotion 1% of turnover (0.5% before AY 2026-27); overseas travel 0.5%; royalty lower of 6% of turnover / 15% of net profit; perquisites above BDT 25 lakh per employee (20 lakh before); 25% of non-bank payments when more than 50% are non-bank | `calc/disallowances.py` | s.55 | [V]; royalty wording and entertainment base [verify] |
| 4 | Brought-forward business losses, oldest first, 6 assessment years | `calc/losses.py` | s.70 | [V] |
| 5 | Company rate (bank-transfer test) vs turnover tax; liability = higher | `calc_corporate.company_tax` | FA 2026 Sch.2; s.163(6); SRO 324/2026 | [V] |
| 6 | Excess turnover tax b/f used, but only down to this year's turnover tax | engine | s.163(6) | convention [verify] |
| 7 | Tobacco 2.5% surcharge on taxable income | engine | FA 2026 Sch.2 | [V]; whole income treated as tobacco income [verify] |
| 8 | Listed companies: s.22 10% of (30% of post-tax profit - cash dividend); s.23 10% of a stock dividend above the cash dividend | `calc/distributions.py` | ss.22-23 (FA 2026) | [V]; applied from AY 2026-27 [verify] |
| 9 | Credits (source tax + advance tax); filing-window rebate 5% (max 25,000) or charge 2% (min 25,000) | engine | ss.163, 170 | [V] |
| 10 | Advance tax for the next income year: 4 instalments on 15 Sep, 15 Dec, 15 Mar and 15 Jun if total income exceeds BDT 10 lakh | `calc/advance_tax.py` | ss.154-155 | [V]; estimate = this year's tax less this year's source tax [verify] |

## Not modelled (state when relevant)
- Balancing gains or losses on disposals.
- s.71 unabsorbed depreciation (collected only).
- Transfer-pricing adjustments.
- Tax-holiday, exempt and reduced-rate sources, including the proportional reduction of turnover tax for them.
- Net-wealth surcharge (not relevant to companies).
- Income Tax Ordinance years (AY 2022-23 and earlier), which are refused.

## Results
`calculation_results.json` holds:
- every figure;
- the schedules: `depreciation_schedule`, `disallowance_items`, `loss_schedule`, `advance_tax_plan`;
- the flags.

`figures_for_recommendations.md` lists the only BDT figures the recommendations may quote.
