---
scope: Partnership firm – firm-level tax, s.187 after-tax allocation, partners' s.80 average-rate relief, s.73 certification
tax_years: AY 2026-27 (income year 2025-26); AY 2025-26 comparison
status: created 2026-11-29; figures from tools/calc_entities.py (tests/test_entities.py)
---
# sc13 – Partnership firm and its two partners

## Facts
- Registered partnership firm (two individual partners, profit ratio 60:40), resident, income year 2025-26 (1 Jul 2025 - 30 Jun 2026) = **assessment year 2026-27**.
- Firm total income BDT 6,000,000 (60 lakh), after disallowing BDT 900,000 of "partner salaries" under s.55(b).
- Turnover BDT 9 crore (90,000,000), capital BDT 2 crore (20,000,000); no long-term contracts.
- Partner A: other slab income BDT 1,500,000. Partner B: other slab income BDT 800,000. Both general category, no rebate investment.

## Computation (calculators)
| Step | Rule | Result (BDT) |
|---|---|---|
| Firm tax | 27.5% flat, FA 2026 Sch.2 (no bank-transfer reduction) `[V]` – `entity_tax` | 1,650,000 |
| After-tax income | 6,000,000 - 1,650,000 | 4,350,000 |
| Allocation | s.187(b), 60:40 `[V]` – `allocate_after_tax_income` | A 2,610,000; B 1,740,000 |
| Partner A: tax on total income A | C = 1,500,000 + 2,610,000 = 4,110,000; `calc_pit.income_tax` | 843,000 |
| Partner A: s.80 relief T | 843,000 x 2,610,000 / 4,110,000 `[V formula]` | 535,335.77 |
| Partner A: tax payable | 843,000 - 535,335.77 | 307,664.23 |
| Partner B: tax on total income | C = 2,540,000 | 425,000 |
| Partner B: s.80 relief | 425,000 x 1,740,000 / 2,540,000 | 291,141.73 |
| Partner B: tax payable | | 133,858.27 |
| **Total tax (firm + partners)** | `firm_computation` | **2,091,522.50** |

- Without the share, A would pay 170,000 and B 45,000 on their other income. The share is relieved at the average rate, but it pushes the other income into higher slabs: A pays 137,664.23 more and B 88,858.27 more.
- **AY 2025-26 comparison** (income year 2024-25): firms were on the individual slab table – the same BDT 6,000,000 would have cost the firm 1,365,000 (FA 2024 Sch.3) `[V]`.
- **s.73**: turnover 9 crore (not above 10 crore) and capital 2 crore (not above 5 crore) -> income computation sheet certified by a CA, CMA or income tax practitioner, not a full audit (FA 2026 substitution; start year `[verify]`). Return form IT-11CHA (2023) for the firm; each partner files IT-11GA (every partner must file, s.166(1)(c)).

## Points to tell the client
1. The "partner salaries" are not deductible (s.55(b)); pay them as profit share.
2. Each partner includes the share in their own return (s.31(1)(a)) and claims s.80 relief; it is not exempt.
3. Profit-ratio changes during the year are a change of constitution (s.188): amend the deed before 1 July.

## Assumptions and [verify]
- B in s.80 is the after-tax share allocated under s.187(b) `[verify NBR practice]`.
- Surcharge and filing-window adjustments for the partners are left out (use `calc_individual`).
- Neither partner is a company (otherwise the firm is a "company" under FA 2026 s.2(31)).
