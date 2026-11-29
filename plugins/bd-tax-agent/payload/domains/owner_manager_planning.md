---
scope: Owner-manager planning for a Bangladesh private company - salary vs director fee vs dividend vs retaining profit, combined company + personal tax, cash to the owner, selling shares vs selling the business assets, exit by winding up
tax_years: AY 2026-27 onward (company rates FA 2026 Sch.2; personal bands rates_by_assessment_year.json; dividend 15% FA 2026)
status: created 2026-11-29; figures from tools/calc_ownermgr.py (which reads calc_corporate, calc_individual, calc_withholding, calc_capital_gains); law [V] unless tagged
---
# Owner-manager planning (private company)

Both years: income year 2025-26 = assessment year 2026-27. Always compare total tax **now and later** and cash flow (AGENT.md).

## 1. Rules
- **Salary and director fees are the same alternative for tax**: a director is an employee (s.2(25)(a)), a directorship is employment (s.2(35)(b)); both are income from employment (s.32) with the exempt portion (lower of 1/3 or BDT 5 lakh - `pit_salary.md`), slab rates, and s.86 TDS `[V]`.
- **Company side** `[V]`: salary is deductible if paid by bank transfer (s.55); perquisites above BDT 25 lakh per employee (FA 2026) are inadmissible; commission to a shareholder director is inadmissible (s.55(c)). The company pays tax at its Schedule 2 rate - private (non-listed) company 27.5%, or 25% if ALL transactions in the income year are by bank transfer (`corporate_tax_rates.md`), subject to the s.163(6) turnover tax floor (`turnover_tax_advance_final.md`).
- **Dividend** `[V]`: paid out of post-tax profit (not deductible); individual shareholders pay **15%** on dividend income (Seventh Sch. para 2 as substituted by FA 2026), deducted at source by the company under s.117; start year of the 15% for AY 2026-27 per `dividends_listed_securities.md` `[verify first year]`. Dividend income is outside the slab computation.
- **Retaining profit** `[V]`: the 10% retained-earnings tax (s.22) and stock-dividend tax (s.23) apply only to **listed** companies - a private company can retain profit without an extra charge. But loans, advances or payments for a shareholder out of accumulated profits are **deemed dividends** (s.2(81)(g)) - see `shareholder_related_party_payments.md`.
- **Selling shares** `[V]`: gain on unlisted shares held > 5 years taxed at 15%; held 5 years or less, added to total income at slab rates (Seventh Sch. para 1 as substituted by Act 89 s.136 - `capital_gains.md`). Before RJSC registers the transfer, the transferor pays tax of **15% on (fair value - face value)** (s.134, fair value by a Bangladesh Bank/BSEC-approved valuer, FA 2024 text). RJSC transfer verification and stamp duty: `company_law_ownership_change.md`; foreign buyer: FEID 01/2026 fair value.
- **Selling the business assets**: the company pays 15% on capital gains (Seventh Sch. para 1, companies) `[V]`; distributing the proceeds is a dividend to the extent of accumulated profits (s.2(81)(a)/(c)) `[V]`; balancing charges on depreciable assets, VAT and stamp duty on the asset transfer are separate `[verify]`.
- **Winding up**: liquidation distributions out of accumulated profits are dividends (s.2(81)(c)); a return of paid-up capital is not `[V]`. Procedure, discontinuance notice (s.191) and clearance: `business_closure_exit.md`.

## 2. Calculations
- `calc_ownermgr.extraction_option(ay, profit_before_owner_pay, turnover, salary, dividend, category=..., bank_transfer_compliant=...)` - company tax, personal tax on the extraction (salary tax at the margin above other income + dividend tax), total tax, cash to the owner, profit retained.
- `calc_ownermgr.compare_extraction(ay, profit, turnover, owner_cash_need)` - all salary vs all dividend vs best salary/dividend mix (searched in BDT 100,000 steps), ranked by total tax.
- `calc_ownermgr.share_vs_asset_sale(ay, share_price=, share_cost=, share_face_value=, holding_years=, asset_price=, asset_tax_base=)` - net to the owner each way, with the s.134 collection.
- Rule of thumb from the calculator (AY 2026-27, bank-compliant private company): each BDT 100 paid as salary saves BDT 25 of company tax and costs the owner at most the top slab rate (30% for AY 2026-27); each BDT 100 of pre-tax profit paid as dividend bears 25 + 75 x 15% = BDT 36.25. Salary is cheaper whenever the owner's marginal slab rate is below about 36% - check the bands for AY 2028-29 onward (35% top rate) with the calculator.

## 3. Planning
- Pay the owner a documented, bank-paid salary up to the level needed; it is usually cheaper than a dividend while the company rate exceeds the owner's marginal personal rate after the dividend tax.
- Keep the company **bank-transfer compliant**: the 2.5-point reduction (27.5% -> 25%) changes the comparison; non-compliance also disallows salary or rent paid other than by bank.
- Retain profit for reinvestment rather than lending it to the owner: a shareholder loan out of accumulated profits is a dividend anyway.
- Exit: compare a share sale (one layer of 15% for shares held > 5 years) with an asset sale (company 15% + dividend 15% on distribution); a share sale is usually cheaper unless the buyer insists on assets.
- Timing: deadlines and rebate investments must fall inside the income year; for an income year that has ended the mix is fixed - plan "for income year X onwards".

## 4. Traps
- Paying salary in cash (inadmissible for the company, s.55) or perquisites above the cap.
- Treating a director fee as non-salary "professional fee": it is employment income (s.2(35)(b)).
- Declaring a dividend the company cannot cover from post-tax or accumulated profits (Companies Act - `company_law_governance_reporting.md`).
- Forgetting the turnover-tax floor: when turnover tax governs, a salary deduction saves no company tax that year (the calculator flags `turnover_tax_governs`).
- Ignoring s.134 on a share sale: RJSC will not register the transfer without the challan.

## 5. Examples
- Scenario `scenarios/sc14_owner_salary_vs_dividend.md`: private company, profit before owner pay BDT 1 crore (10,000,000), turnover BDT 10 crore, owner needs BDT 30 lakh (3,000,000), AY 2026-27, bank-transfer compliant. All salary: company tax 1,750,000 + owner's tax 415,000 = 2,165,000. All dividend: company tax 2,500,000 + dividend tax 450,000 = 2,950,000. Salary saves BDT 785,000.
- Sale of a company (owner paid BDT 1 crore for shares of face value BDT 1 crore 8 years ago), price BDT 5 crore: share sale tax 6,000,000 (s.134 collection also 6,000,000), net 44,000,000; asset sale for 5 crore with tax base 2 crore: company tax 4,500,000, dividend tax 6,825,000, net 38,675,000 (`calc_ownermgr.share_vs_asset_sale`).

## 6. Conflicts
- Whether the s.134 payment is a final tax or a credit against the capital-gains tax `[verify]`; the calculator takes the higher of the two as the tax borne.
- First assessment year of the 15% individual dividend rate (AY 2026-27 or AY 2027-28) `[verify]` - see `dividends_listed_securities.md`.

## 7. Sources
- Income Tax Act 2023 ss.2(25), 2(35), 2(81), 22-23, 32, 55, 86, 117, 134, 163, 191; Seventh Schedule paras 1-2 (Authentic English Text, SRO 404-Law/2025) `[V]`; Finance Act 2026 Sch.2 and ss.48, 72 `[V]`; Finance (FY2025-26) Act 2026 s.136 `[V]`. Figures: `tools/calc_ownermgr.py`, tests `tests/test_ownermgr.py`.
