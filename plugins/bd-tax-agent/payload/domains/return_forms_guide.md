---
scope: Filling the main returns - individual IT-11GA (2023) line by line with its schedules and IT-10B / IT-10BB statements, the one-page IT-GHA, company IT-11GHA (2023), other taxpayers IT-11CHA, the quarterly withholding-tax return (s.177), and the VAT return Mushak 9.1 - which engine or calculator figure goes on which line, attachments, and common errors
tax_years: forms of the 2023 series used for AY 2023-24 onward; FA 2026 filing windows (s.170) from AY 2026-27
status: created 2026-11-29; IT-11GA (2023) English form read from nbr.gov.bd/uploads/form/Individual_Return_IT-11Ga(2023)5.pdf on 2026-11-29 [V]; IT-11GHA (2023) and the withholding return form are Bangla legacy-font PDFs that did not extract (need OCR or a Bijoy converter) - their layouts are [verify]; Mushak 9.1 layout [verify]
---
# Return forms guide

Form numbers are those already `[V]` in `returns_tin_psr_deadlines.md` and `vat_core.md`. Deadlines, rebates and late charges: `returns_tin_psr_deadlines.md`. Always state the income year and the assessment year on the return: income year ended 30 Jun 2026 = AY 2026-27.

## 1. Rules
### 1.1 Which form `[V]`
| Taxpayer | Form | Notes |
|---|---|---|
| Individual (full return) | **IT-11GA (2023)** (আইটি-১১গ) | with IT-10B (assets and liabilities) and IT-10BB (life-style expenses) where required |
| Individual (simple cases) | **IT-GHA (2023)** (আইটি-ঘ), one page | eligibility per the form's instructions `[verify conditions]` |
| Company | **IT-11GHA (2023)** (আইটি-১১ঘ) | Bangla form; header asks for BIN, DVS (Document Verification System) number of the audited accounts, incorporation number and date |
| Firms, AOPs, trusts, funds and other taxpayers | **IT-11CHA (2023)** (আইটি-১১চ) | |
| Acknowledgement | **IT-11CHHA (2023)** | the receipt / certificate of return |
| Withholding agents (companies etc.) | **Withholding tax return form (2023)** (উৎসে কর কর্তন রিটার্ন ফরম) | quarterly, s.177(3) |
| VAT-registered manufacturers and service providers | **Mushak 9.1** | traders Mushak 9.1.1 (from 1 Jul 2026); enlisted (turnover-tax) persons Mushak 9.2 |
- s.169: the return must attach the income computation sheet (s.73) and source-tax certificates (FA 2026); s.167: individuals file IT-10B when total assets exceed **BDT 50 lakh** (FA 2024 figure in s.167(1)(a)), or own a motor vehicle, invest in a house/apartment in a city corporation, own assets abroad, or are a shareholder director; s.168: IT-10BB when income exceeds BDT 5 lakh or other s.168(1) triggers apply `[V]`.

### 1.2 IT-11GA (2023) - individual, line by line `[V form layout]`
**Page 1 - identity**: 1 name; 2 NID (passport if no NID); 3 TIN; 4 circle and taxes zone; 5 **assessment year**; 6 residential status (183-day test - `pit_residence_scope.md`); 7 status (individual, firm, HUF, others); 8 special-benefit boxes (war-wounded freedom fighter, female, third gender, disabled, 65+, parent of a person with disability - these change the threshold in `calc_pit`); 9 date of birth; 10 spouse and spouse's TIN; 11 address and contacts; 12 employer; 13 organisation and BIN; 14 partners/members (for a firm or AOP).
**Page 2 - statement of income** (income year ended ...):
| Line | Item | Source |
|---|---|---|
| 1 | Employment (Schedule 1) | `calc_salary.employment_income` -> taxable employment income |
| 2 | Rent (Schedule 2) | s.36-38; `pit_house_property_rent.md` |
| 3 | Agriculture (Schedule 3) | `pit_agriculture.md` |
| 4 | Business (Schedule 4) | business or profession income (s.45-56) |
| 5 | Capital gain | `calc_capital_gains`; separate-rate gains are taxed separately but still reported |
| 6 | Financial assets (interest, dividend, securities profit) | dividends taxed at the Seventh Sch. rate - `dividends_listed_securities.md` |
| 7 | Other sources (royalty, licence fees, honorarium, government incentive) | |
| 8 | Share of income from a firm or AOP | |
| 9 | Income of minor or spouse (if not a taxpayer) | |
| 10 | Taxable income from abroad | foreign income remitted under Sixth Sch. Part 1 para 17 is exempt - goes to line 26 |
| 11 | Total income (1-10) | `calc_individual.individual_tax(...)["slab_income"]` plus separate-rate income |
**Tax computation**: 12 gross tax on taxable income (slab tax + separate-rate tax); 13 rebate (Schedule 5; `calc_pit.investment_rebate`, `investment_rebate.md`); 14 net tax (12-13); 15 minimum tax; 16 tax payable = higher of 14 and 15; 17(a) net-wealth surcharge, 17(b) environmental surcharge (`surcharge_wealth_environment.md`); 18 delay interest, penalty or other amounts; 19 total payable (16+17+18).
**Payments**: 20 tax deducted or collected at source (attach certificates); 21 advance tax (s.154-155); 22 refund adjustment (name the AY); 23 tax paid with the return; 24 total paid and adjusted (20-23); 25 excess payment; 26 tax-exempt / tax-free income (attach proof) - e.g. the salary exempt portion, ICT income under para 21 (`freelance_digital_crypto_income.md`), listed-share gains up to 50 lakh.
**Schedule 1 (employment)**: part (a) government pay scale (basic, arrear, special, house rent, medical, conveyance, festival, support staff, leave, honorarium, overtime, Bangla Noboborsho, PF interest, lump grant, gratuity, others); part (b) others: 1 basic, 2 allowances, 3 advance/arrear salary, 4 gratuity/annuity/pension, 5 perquisites, 6 receipts in lieu of salary, 7 employee share scheme, 8 accommodation, 9 transport, 10 other facilities, 11 employer's RPF contribution, 12 others, 13 total, **14 exempted amount** (lower of 1/3 or BDT 5 lakh), 15 income from salary.
**Schedule 2 (rent)**: rent or annual value (higher), advance rent, other benefits, less adjusted advance rent and vacancy allowance = total rental value; deductions (repairs and collection, municipal tax, land revenue, loan interest, insurance, others); net income; taxpayer's share.
**Schedule 3 (agriculture)** and **Schedule 4 (business)**: turnover, gross profit, expenses, (bad debts), net profit; Schedule 4 also a summary balance sheet (cash and bank, inventory, fixed assets, other assets; opening capital, profit, drawings, closing capital, liabilities) - it must tie to IT-10B line 8(a).
**Schedule 5 (rebate)**: life insurance, DPS, government securities / unit certificates / mutual funds / ETFs, listed securities, PF under the PF Act 1925, RPF contributions, superannuation, benevolent fund / group insurance, zakat fund, others - total and rebate.
**IT-10BB** (life-style): food and essentials, housing, transport, utilities, education, travel, festivals, tax paid last year (incl. source tax on sanchaypatra), interest on personal loans.
**IT-10B** (assets): sources of fund (total income, exempt income, gifts) + last year's net wealth - expenses (IT-10BB) and losses = this year's net wealth; personal liabilities; assets by class (business capital, director's shareholdings, firm capital, non-agricultural and agricultural property at cost, financial assets incl. loans given with the borrower's name and NID, vehicles, ornaments, furniture/electronics, other assets, cash and bank outside business, assets abroad).
**Attachments** (form instructions): salary statement, bank and interest certificates, rent agreement and municipal tax receipts, professional income statement, firm accounts, capital-gain documents, dividend warrants, investment proofs, **depreciation chart** and **computation of income** under the Act; separate statements for spouse/minor income and exempt income; firm/partner/director details.

### 1.3 IT-11GHA (2023) - company `[verify layout; read the Bangla form or the e-return screens]`
- Header items visible in the extract: BIN; **DVS number** (Document Verification System - the audited financial statements must be verified through DVS); incorporation number and date; TIN, circle, zone, assessment year.
- Content required by law `[V]`: total income by head, tax at the Schedule 2 company rate (bank-transfer test), the s.163 turnover tax comparison, credits for source tax and advance tax, and attachments - audited financial statements (s.73, all companies), the computation sheet, source-tax certificates (s.169, FA 2026), depreciation schedule (Third Schedule), and the s.22-23 computations for listed companies.
- Engine mapping: every figure comes from `tools/calc_company_annual.py` output (`calculation_results.json`): taxable income, normal tax, turnover tax, liability, credits, balance payable or refund; the due date and filing-window rebate or charge from the same output.

### 1.4 Withholding tax return (s.177) `[V rules; form layout verify]`
- Filed **quarterly** by every company (except government ministries/departments and MPO institutions) and other s.177(1) persons: due 25 Oct (Jul-Sep), 25 Jan (Oct-Dec), 25 Apr (Jan-Mar), 25 Jul (Apr-Jun); next working day if a holiday (s.177(3), Act 89 s.102) - `returns_tin_psr_deadlines.md`.
- Content: for each section (s.86 salary, s.89 contractors, s.90 services, s.109 rent, s.117 dividends, s.119 non-residents etc.) the payee, TIN, amount paid, rate, tax deducted, challan number and date. File on the e-TDS portal (https://etds.gov.bd) `[V per withholding_tds_tcs_ait.md]`.
- Reconcile the four quarterly returns with the annual company return and the expense ledger: unmatched deductions put the payee's credit at risk and short deduction costs the shortfall + 50% (s.56, FA 2026; `calc_withholding.psr_default_uplift`). Audit of withholding returns: s.186.

### 1.5 VAT return - Mushak 9.1 `[V form name and due dates; part structure verify]`
- Due: quarterly by default, within 15 days after the end of every three tax periods (20 days for Government bodies, banks, insurers and nil filers), or monthly by choice (VAT Act s.64 as substituted by FA 2026); SD reported in the same return; late return with Commissioner approval on Mushak 9.3 (rule 48) - `vat_core.md`.
- Content `[verify against the current form in the VAT Online system]`: taxpayer details; supplies by rate (standard 15%, reduced, fixed, exempt, zero-rated exports) with output tax and SD; purchases with input tax (and non-creditable purchases); increasing adjustments (VAT the taxpayer withheld as a withholding entity, then certified on Mushak 6.6 within 3 working days of filing - rule 40(1)(f)(ii), `vat_vds_imported_services.md`; debit notes) and decreasing adjustments (VAT withheld from the taxpayer's supplies, backed by the buyer's Mushak 6.6; AT paid at import - rule 19; credit notes); net tax payable or carried forward; treasury challan details by account code; refund claim (Mushak 9.4, rule 52).
- Feeds: `calc_vat` for output and input tax, VDS rates `reference/vds_rates_2025.csv`, `calc_vat.vds_amount`.

## 2. Calculations
- Individual: `calc_individual.individual_tax(ay, salary=..., house_property=..., business=..., capital_gains=[...], eligible_investment=..., net_wealth=..., tds_paid=..., advance_tax_paid=..., filing_date=...)` gives lines 11-25 (slab income, rebate, minimum tax, surcharges, credits, balance).
- Company: `python tools/calc_company_annual.py input/<file>` gives the IT-11GHA figures.
- Filing-window effect: individuals `calc_pit.filing_adjustment`; companies `bd_annual.engine.filing_adjustment`.

## 3. Planning
- Prepare IT-10B from the opening net wealth of last year's return: the wealth reconciliation (line 5) must work, or the DCT will treat the gap as unexplained (s.67).
- Put exempt income on line 26 with proof - an exemption is lost if not claimed in a return (s.76) and most exemptions are lost in a late return (s.174).
- Companies: get the DVS number for the audited accounts before the filing date; file 2 months early for the 5% rebate (max BDT 25,000).

## 4. Traps
- Using the IT-10B threshold printed on the 2023 form (BDT 40 lakh): the Act now says **BDT 50 lakh** (s.167(1)(a) as amended by FA 2024) - follow the Act.
- Reporting a separate-rate dividend or capital gain inside the slab tax.
- Omitting a shareholder director's IT-10B (mandatory regardless of the asset level).
- Withholding returns that do not agree with the TDS certificates issued.
- Filing Mushak 9.1 without the VDS certificates for decreasing adjustments.

## 5. Examples
- Salaried individual, AY 2026-27, scenario `scenarios/sc01_salaried_individual_ay2026_27.md`: Schedule 1(b) lines 1-13 -> line 14 exempt amount -> line 1 of page 2; lines 12-19 from `calc_individual`; TDS certificates on line 20.
- Company, sample intake `templates/company_intake_example.json`: IT-11GHA taxable income 39,500,000, tax 9,875,000, credits 7,500,000, balance 2,375,000 (from `tests/test_company_engine.py`).

## 6. Conflicts
- IT-10B threshold: form (2023) BDT 40 lakh vs Act s.167(1)(a) BDT 50 lakh (FA 2024) - follow the Act `[V]`; check whether NBR has reissued the form `[verify]`.
- IT-11GHA, withholding return and Mushak 9.1 layouts not read in this KB `[verify]`.

## 7. Sources
- NBR income-tax forms page https://nbr.gov.bd/form/income-tax/eng (retrieved 2026-11-29): IT-11GA (2023) English PDF `[V]`; IT-11GHA (2023) and the withholding return form (Bangla PDFs, not extracted) `[verify]`. Income Tax Act 2023 ss.73, 76, 166-170, 174, 177, 186 (Authentic English Text, SRO 404-Law/2025) `[V]`; VAT & SD Act 2012 s.64 (FA 2026) and VAT & SD Rules 2016 rules 47-52 `[V via vat_core.md]`.
