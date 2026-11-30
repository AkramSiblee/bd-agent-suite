# Applying Bangladesh tax in the Plan and Value modules

All rates and thresholds come from `config/bangladesh-tax-tables.json` via `scripts/qa/tax_tables.py`
(`lookup`, `corp_rate`, `turnover_rate`, `vat_rate`, `dep_class`). This file explains **how** to apply them. It
contains no rates on purpose, so it can never disagree with the table.

## 1. The income year
- Companies use the **income year 1 July to 30 June**; the matching **assessment year** (AY) starts the next
  1 July. Banks and finance companies use the calendar year. A projection's "FY2027" is the income year
  1 July 2026 to 30 June 2027 (AY2027/28).
- Entries marked `basis: "income year start"` apply to whole income years; look them up on a date inside the
  client's income year (the engines use the first day). Do not prorate.

## 2. Corporate income tax
- **Rate:** call `corp_rate(category, date, cashless=...)`. The category comes from `Client-Profile.json`
  (`company_category`, e.g. `non_listed_company`, `listed_company_10pct_float`, `bank_insurance_fi_other`). Write
  the entry IDs it returns into the assumptions register, as source `BENCHMARK` with the table citation.
- **Cashless reduction:** the 2.5% reduction applies only if **every** receipt and payment goes through a bank
  (`cashless: true` in the profile). Default is **false**; claiming it without evidence is a LOW item.
- **Years beyond the enacted rates:** the Finance Act 2026 fixed rates to the income year ending 30 June 2030.
  For later projection years the engines call the table with `hold_last=True`, keep the last enacted rate, and
  print "rate held at the last enacted level" in the register and on the Tax tab.
- **Turnover tax (replaced minimum tax under the Finance Act 2026):** each year the company pays the **higher**
  of regular tax and turnover tax (`turnover_rate(category, date)` × gross receipts excluding VAT and SD).
  - The excess of turnover tax over regular tax is carried forward and set against future regular tax above the
    turnover tax (the engines keep a "turnover tax credit" pool).
  - New manufacturers get the reduced rate for their first three income years of commercial production; the
    profile records the production start date (`commercial_production_start`).
  - Businesses with exempt or reduced-rate income get proportionate relief: model it with the
    `exempt_income_share` input, logged MEDIUM, and an open item to confirm the SRO.
- **Losses:** business losses carry forward **six** income years; unabsorbed depreciation carries forward
  indefinitely; no carry-back. The engines keep one loss pool; because plans run five years or less, losses
  created inside the plan cannot expire within it. Opening losses older than six years must be excluded from the
  opening pool (Intake asks for the year each opening loss arose).
- **Deferred tax:** IFRS and IFRS for SMEs both require it. Deferred tax = rate × (book NBV − tax written-down
  value), plus any loss pool where recoverability is supported. Turnover tax is a current tax only.

## 3. Tax depreciation (Third Schedule)
- **Class per asset:** each capex line carries a Third Schedule class (`dep_class(cls)` gives the rate and method):
  reducing balance on the written-down value (WDV) for physical assets; straight-line amortisation for software,
  R&D and pre-commencement costs. Book depreciation stays separate (framework policy); the difference drives
  deferred tax.
- **First year:** the full normal rate applies in the income year the asset is first used
  (`dep_first_year_rule`, factor 1.0; Third Schedule Part 1 has no proration, and gives no allowance in the year of
  sale). The Schedule also gives an **initial allowance** in the first year of use (10% of cost for new buildings, 25%
  for new plant and machinery first used in Bangladesh). The engines do not model it, which understates the first-year
  deduction. If it matters to a client's cash tax, say so in the register (MEDIUM).
- **Accelerated depreciation** (Third Schedule para 6 as substituted by the Finance Act 2026: machinery or plant of
  manufacturing, tourism or sports undertakings outside Dhaka and Chattogram City Corporations, 60% / 40%; the rates
  and eligible classes are in the table as `accelerated_depreciation`): **modelled per class** in both engines.
  Additions get 60% of cost in the income year they are made and 40% in the next; they never enter the normal
  reducing-balance pool, and older assets in the class keep the normal rate.
  - The law counts the two years from the year **commercial production starts**, so the option fits a new
    undertaking (or one in its first two years). For an existing plant's expansion, confirm with the client's tax
    adviser before switching it on.
  - Income years that began before 1 July 2026 used the old rule (50% / 30% / 20% over three years, any industrial
    undertaking in Bangladesh, application within 6 months). The engines do not model the old rule.
  - Plan engine (`00_Plan_Setup`): `accelerated_depreciation_classes` (e.g. `PM`), `accelerated_undertaking`
    (manufacturing / tourism / sports), `outside_dhaka_chattogram` (yes), and `accelerated_prior_year_additions_class_PM`
    (last income year's accelerated additions, 40% still to claim). An ineligible claim stops the run (FAIL).
  - 5-year model (Tax tab): "Accelerated?" = Yes on the class row, and last year's accelerated additions beside it.
  - Either way the engine logs a MEDIUM item: confirm eligibility and that the client applied to NBR within 12 months.
    Without NBR approval, leave the option off.
- **Motor vehicles:** cost for depreciation is capped (`motor_vehicle_cost_cap`); buses carrying staff are exempt from the cap.
- **Land** is never depreciated. Gains on disposal: capital gains at the table rate; recaptured depreciation is
  business income. Not modelled unless the plan contains a disposal.

## 4. Workers' Profit Participation Fund (WPPF)
- Applies when the Labour Act thresholds are met (`wppf` entry: paid-up capital or fixed assets). The profile
  records `wppf_applies` (default true for a company over the thresholds).
- The engines charge 5% of profit before WPPF and tax as an operating expense, paid within nine months of the
  year-end, and treat it as deductible for tax (ITA 2023 s.49(1)(pa): deductible up to 5% of the net business profit).

## 5. VAT in working capital
- VAT is not revenue or expense for a registered supplier with input credit. It matters to the **13-week cash
  flow** and to working capital:
  - collected on sales at the regime's rate (`vat_rate(regime, date)`: standard, trade, turnover or exempt);
  - input VAT recovered on purchases only under the **standard** regime (trade VAT and the VAT-Act turnover tax
    give no input credit, so input VAT is a cost);
  - net paid with the return (`vat_filing_rules`): from 1 Oct 2026 **monthly**, within 15 days after each month
    (VAT Act s.64 as substituted by Act 113 of 2026; 20 days for banks, insurers, government bodies and nil returns).
    Quarterly returns (15 days after the quarter) applied only to Jul-Sep 2026; a 'quarterly' setting for later
    dates is switched to monthly with a warning.
- **Blocked input credit** (vehicles, entertainment, buildings, furniture, office equipment, rent and others in the
  table conditions): treat VAT on these purchases as part of the cost.
- **Advance tax on imports** is creditable against output VAT; model it as a timing item for importers.
- **Supplementary duty** is a cost or a price component for the listed goods; it is outside the Wave 1 packs.

## 6. Advance income tax and withholding
- Quarterly advance income tax falls due on 15 Sep, 15 Dec, 15 Mar and 15 Jun of the income year
  (`advance_tax_instalments`), a quarter of the estimated liability each; tax withheld at source by customers is
  set against the instalments. The 13-week cash flow schedules the instalments on those dates; the balance is
  paid with the return (`return_due_rule`: 15 March after a June year-end).
- Withholding taxes on supplies, services, rent and salaries are significant for cash flow but rate-specific to
  each payment type. They are a client input (`tds_on_receipts_pct`), not a table lookup, and are logged MEDIUM.

## 7. What the deliverables must state
- The tax table's `verified_on` date and the entries used (Plan workbook, Tax tab, footer note).
- Any secondary-source, held or proposed entry used, in the assumptions register and on the sign-off file's open items.
- "Tax figures are planning estimates, not a tax provision or filing position." Exact wording comes from the
  firm's disclaimer library.
