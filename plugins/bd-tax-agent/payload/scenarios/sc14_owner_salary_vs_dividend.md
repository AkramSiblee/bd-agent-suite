---
scenario: sc14 - owner-manager: salary vs dividend, and share sale vs asset sale
tax_years: income year 2025-26 = assessment year 2026-27
figures: produced by tools/calc_ownermgr.py; checked in tests/test_ownermgr.py
status: created 2026-11-29
---
# sc14 Owner-manager: salary vs dividend

## Facts
- Private (non-listed) company, 100% owned by a resident individual who is also its managing director; no other personal income.
- Income year 2025-26 (assessment year 2026-27). Profit before any owner pay BDT 1 crore (10,000,000); gross receipts BDT 10 crore (100,000,000); ALL transactions by bank transfer, so the company rate is 25% (FA 2026 Sch.2) `[V]`.
- The owner needs BDT 30 lakh (3,000,000) a year, gross.

## Computation (`calc_ownermgr.compare_extraction("2026-27", 10_000_000, 100_000_000, 3_000_000)`)
| Item (BDT) | All salary | All dividend |
|---|---|---|
| Company taxable income | 7,000,000 | 10,000,000 |
| Company tax at 25% | 1,750,000 | 2,500,000 |
| Owner's personal tax | 415,000 (salary: exempt portion 500,000, slab tax via `calc_individual`) | 450,000 (dividend 15%, s.117 / Seventh Sch. para 2) |
| **Total tax** | **2,165,000** | **2,950,000** |
| Cash to owner after tax | 2,585,000 | 2,550,000 |
| Profit left in the company | 5,250,000 | 4,500,000 |
The best salary/dividend mix found by the calculator is all salary. Salary saves BDT 785,000 of total tax this year and leaves BDT 750,000 more in the company.

## Why
- Salary (and a director fee, which is also employment income - s.2(25)(a), s.2(35)(b)) is deductible at the 25% company rate; the owner's marginal slab rate on BDT 30 lakh of salary is lower than the 36.25% combined cost of a dividend (25% company tax + 15% on the 75% distributed).
- Conditions: pay by bank transfer (s.55), deduct s.86 TDS monthly, keep perquisites within BDT 25 lakh (s.55, FA 2026), and check the turnover-tax floor (s.163(6)) - here turnover tax (1% of 10 crore = 1,000,000) is below normal tax in both cases.

## Exit variant (`calc_ownermgr.share_vs_asset_sale`)
Owner bought the shares 8 years ago for their face value of BDT 1 crore; buyer pays BDT 5 crore. The company's assets have a tax base of BDT 2 crore.
| Item (BDT) | Share sale | Asset sale + distribution |
|---|---|---|
| Gain | 40,000,000 (owner) | 30,000,000 (company) |
| Tax | 6,000,000 (15%, held > 5 years); s.134 collection at RJSC also 6,000,000 | company 4,500,000 + dividend tax 6,825,000 |
| **Net to owner** | **44,000,000** | **38,675,000** |
A share sale leaves the owner BDT 5,325,000 more. Stamp duty, VAT on the asset transfer and balancing charges are not included `[verify]`.

## Points to verify
- First assessment year of the 15% individual dividend rate (AY 2026-27 or AY 2027-28) `[verify]`.
- Whether the s.134 payment is creditable against the capital-gains tax `[verify]`.
- Planning applies "for income year 2026-27 onwards" if the 2025-26 income year has closed (it ended 30 Jun 2026).
