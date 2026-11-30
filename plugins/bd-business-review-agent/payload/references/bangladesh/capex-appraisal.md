# Capital project appraisal (factory expansion, bank-financed)

Plan module tool `scripts/capex/`. Use it for an investment decision on a big capital project: a factory expansion, a
new production line, a plant. These are incremental cash flows, from construction through the operating years. For a
whole-company plan use the 5-year model (`scripts/model5y/`) instead.

## Run order

```
python scripts/capex/inputs.py --make-template "<client>/Input/Capex/<project>_Capex_Input.xlsx" --first-fy 2027 \
    [--construction-years 2] [--operating-years 10] [--company-category non_listed_company] [--cashless]
# the firm fills the six input tabs, with a source for every input
python scripts/capex/build_appraisal.py --input <file> --client <client> --engagement <name>
python scripts/capex/verify_appraisal.py <engagement root>      # must PASS before any figure is used
```

Output:
- `<outputs>/<engagement>/3_Plan/<engagement>_Capex_Appraisal_BDT.xlsx`;
- `_handoff/capex_appraisal.json`, with the engine results, the sensitivities and the input issues;
- `_handoff/capex_appraisal_results.json`, with the Excel verification.

Sample:
- `sample-data/capex-test-data/Padma_PET_Expansion_Capex_Input.xlsx`, made by
  `developer/test-cases/capex-factory/make_sample.py`;
- test: `developer/test-cases/capex-factory/check_case.py`.

## Inputs (one workbook, six tabs, which become the model's input tabs)

| Tab | What | Evidence a bank will ask for |
|---|---|---|
| Project | timeline, discount rates, contingency, salvage, operating costs, working-capital days, loan terms, tax settings | WACC build-up; bank's indicative offer letter; payroll plan |
| Capex Inputs | one row per package: amount excl. VAT and duty, import share, import duty, Third Schedule class, book life, phasing | supplier quotations / proforma invoices, civil BoQ, EPC quotation |
| Products | capacity, price and variable cost per unit in the first operating year | price list, purchase orders, raw-material quotes, market study |
| Annual Inputs | capacity utilisation and any tax-holiday exemption per year | ramp-up history of a similar line, order book; SRO for any exemption |
| Tax Rates | corporate, turnover, WPPF and Third Schedule rates, filled from `config/bangladesh-tax-tables.json` with entry IDs | change only with a citation |
| Scenarios | Base / Downside / Upside factors on price, volume, unit cost, capital cost and fixed cost | written rationale for each downside |

An input with no source is a LOW item in the Assumptions Register. The build refuses to run if:
- a package's phasing does not total 100%;
- a tax holiday has no citation;
- the loan runs longer than the operating years;
- a product's variable cost is at or above its price.

## Method

- **Cash flows.** Incremental, nominal, at each fiscal year-end (1 July to 30 June). NPV is discounted to the start of
  construction.
- **Capital cost.** Amount × (1 + contingency) × (1 + import share × duty) × phasing. VAT is excluded on the
  assumption that it is recoverable; enter any VAT or advance tax that is not recoverable as part of the duty rate.
- **Project free cash flow.** EBITDA, less WPPF, less tax on unlevered profit, less capital and maintenance capex, less
  the increase in working capital. The last year adds the salvage value (after tax) and the release of working
  capital.
- **Tax.**
  - Third Schedule depreciation by class, starting in the first year of use (full-year rule).
  - Reducing balance, or straight line for pre-commencement costs, software and R&D.
  - Optional accelerated depreciation of 60% / 40% on plant and machinery, for industrial undertakings outside the
    Dhaka and Chattogram City Corporations. Record the location as the source.
  - WPPF at 5% of net profit where the Labour Act applies.
  - **Group basis** (the default for an expansion inside a tax-paying company): the project's losses reduce the
    company's tax, so tax is negative in a loss year.
  - **Standalone basis:** losses are carried forward, and turnover tax is a floor, with any excess carried forward.
- **Financing.**
  - The term loan is drawn in proportion to the capital cost.
  - Interest during construction is charged on the opening balance plus half the year's drawings. The sponsors pay
    it, and it is capitalised under IAS 23 together with the fees and written off over the financing-cost life.
  - After the grace period the loan is repaid in equal principal instalments.
  - The cash-credit line is a share of net working capital and is repaid at the end of the appraisal.
- **Returns.**
  - NPV, IRR, MIRR (finance and reinvestment rates both equal to the discount rate), profitability index, payback
    and discounted payback.
  - Equity NPV and equity IRR.
- **Lender metrics.**
  - CFADS: EBITDA less WPPF, tax, maintenance capex and the increase in working capital, plus the cash credit drawn,
    less its interest.
  - DSCR by year, with the minimum and average.
  - LLCR at the start of operations.
  - Break-even capacity utilisation in the normal year, with fixed costs including depreciation and interest (the
    measure Bangladeshi banks use), plus a cash break-even.
- **Risk.**
  - Tornado (±10% on each driver).
  - Breakevens: the price, volume, unit-cost and capital-cost changes at which NPV = 0, and the price and volume
    falls at which the minimum DSCR = 1.00x.
  - Three scenarios.

## How the figures are proven

`verify_appraisal.py` checks the workbook in four ways:
1. **No typed numbers.** There are no typed numbers or hidden constants outside the input tabs.
2. **Scenarios.** For each scenario it recalculates the workbook in desktop Excel and compares 20 measures and 24
   yearly series with an independent Python engine (`engine.py`). The Checks tab must read ALL OK; OK, REVIEW is
   accepted with a note.
3. **Tornado.** It re-runs every tornado shock in Excel.
4. **Breakevens.** It sets each breakeven multiplier in Excel and confirms that NPV is nil, or that the minimum DSCR
   is 1.00x.

The proof covers the arithmetic only. Whether the inputs hold depends on the evidence: say so in every report.

## Limits (state them when they matter)

- Annual periods; one product mix ramp-up; the timeline (construction and operating years) is fixed when the model
  is built.
- Tax rates are those of the first operating year, held flat.
- Losses are not expired after six years. The Checks tab gives a REVIEW, because business losses lapse but
  unabsorbed depreciation does not.
- One turnover-tax category for all years.
- Salvage value is entered after tax.
- The tax treatment of capitalised interest during construction should be confirmed with the client's tax adviser.
- The business case (narrative, summary, deck, audience cuts) is the `advisory-business-case` skill.

## Financing options: bank loan, bonds, sukuk (step 4)

After the appraisal is verified:

```
python scripts/capex/financing.py <engagement root> --make-template "<client>/Input/Capex/Financing_Options.xlsx"
# Issuer tab: indicative rating, SME, public limited, equity, debt, tangible assets, CIB, auditor, Shari'ah, green
# Options tab: one row per option (bank_loan, bond_private, bond_public, sukuk_private, green_bond_private) with
#   rate, tenor, grace, repayment (equal_principal / annuity / bullet), drawdown (with_capex / upfront), costs, source
python scripts/capex/financing.py <engagement root> --input <file>
python scripts/report/bond_pack.py <engagement root> [--option "<name>"]
```

Outputs:
- `3_Plan/<eng>_Financing_Options_BDT.xlsx`: the comparison, with a schedule and eligibility for each option;
- the financing-options memo (Word / PDF): recommendation, comparison, costs chart, debt-service profiles,
  eligibility, process and timetable;
- a draft information memorandum (Word / PDF) in the order of BSEC Schedule B. Every part the firm cannot fill from
  verified data is marked "[to be completed]".

Method:
- Every option raises the same amount for the same project, on the appraisal's timeline.
- **Two costs are reported:**
  - **Cost of the instrument:** money raised against coupon, principal and fees. It is never below the coupon.
  - **Effective cost on the funds used:** money counted when the project spends it, with interest earned on unspent
    proceeds credited. Options are ranked on this, after tax.

  A bond raised in full at the start of a long build carries the coupon on idle cash. That is why a cheaper coupon
  can still lose to a bank loan drawn as needed. Test tranches by setting the bond's drawdown to with_capex.
- **Debt service cover:** uses the appraisal's cash flow available for debt service, adjusted for the tax effect of
  each option's interest. A bullet's redemption is shown separately, with the refinancing need and the sinking fund
  it implies.
- **BSEC fees are added automatically:** the application fee is Tk 10,000 (SME Tk 5,000) and the consent fee is
  0.10% (0.03% for sustainable bonds). Arranger, trustee, rating and legal costs are market quotes and are inputs.

Rules (`config/bsec-debt-rules.json`, read from the gazette texts on 23 Nov 2026):
- Sources: BSEC (Debt Securities) Rules 2021 (Gazette 31 May 2021) as amended on 7 April 2026 (Gazette 5 May 2026),
  and the Investment Sukuk Rules 2019.
- **Every issue:**
  - a BSEC-registered rating of at least BBB (SME one notch lower);
  - a registered, independent trustee;
  - a charge over assets;
  - IFRS / ISA statements;
  - board approval;
  - clean CIB for the company, directors, sponsors and CEO;
  - no lending to group companies.
- **Public issue** (rule 3(2)):
  - a public limited company with equity of at least Tk 30 crore (SME Tk 5 crore);
  - debt no more than 70% of tangible assets after the issue;
  - 90% of earlier funds already used;
  - a panel auditor;
  - a parent guarantee for a subsidiary;
  - a rating of at least A (SME BBB);
  - at least 20% firm underwriting;
  - issue management fee up to 0.50% and underwriting fee up to 0.10%.
- **Private offer:**
  - an issue manager is optional up to Tk 100 crore;
  - subscription runs 30-180 days.
- **Sukuk:** a Shari'ah pronouncement and the Investment Sukuk Rules 2019.
- **Green / sustainable bonds:** an eligible project (Schedule E), a framework, an external reviewer and impact
  reporting.
- **Investor tax:** the issuer deducts tax at source on coupons, 15% for company investors and 10% for others (ITA
  2023 s.106 from October 2025).

## Bank project proposal (step 2)

After `verify_appraisal.py` PASSes:

```
python scripts/report/bank_project_proposal.py --make-template "<client>/Input/Capex/Proposal_Info.xlsx"
# the firm fills: applicant and sponsors, the request and security, market / customers / suppliers, technical and
# implementation, the lending bank's capital and policy (minimum equity, minimum DSCR, share if syndicated), and the
# environmental status (DoE category, location clearance, ECC, fire licence, ESDD rating)
python scripts/report/bank_project_proposal.py <engagement root> --info <Proposal_Info.xlsx>
```

Output:
- `3_Plan/<engagement>_Bank_Project_Proposal_BDT.docx`, in 15 sections:
  1. summary;
  2. borrower and sponsors;
  3. project and rationale;
  4. market, customers and suppliers;
  5. technical and implementation;
  6. cost of project and means of finance;
  7. projections with CFADS and DSCR;
  8. drawdown and repayment schedule;
  9. returns by scenario;
  10. sensitivity and break-even;
  11. risks and mitigants;
  12. security, insurance and environmental status;
  13. regulatory and bank-policy checks;
  14. documents for the credit file;
  15. basis of preparation.
- `_handoff/bank_proposal.json`, which holds the checks.

The proposal refuses to run before the appraisal's Excel verification passes, and it calculates no new projection
figures.

Checks are run from `config/bd-bank-rules.json`, which holds the rules read from the circular texts. Background and
citations are in `bank-lending-requirements.md` section 5. The checks cover:
- the single-borrower and large-loan limits (with the amount this bank alone can lend, if the limit is exceeded);
- the funded 15% limit from 1 July 2028;
- whether cash flow is enough to service the loan (CRM), and the bank's own minimum DSCR and equity share;
- tenor against asset life;
- three years of audited statements;
- the CIB status;
- concentration (economic interdependence);
- ESRM due diligence and the approval level for the ESDD rating;
- the DoE location clearance and ECC;
- insurance;
- taka depreciation on imported machinery;
- whether every input has evidence.
