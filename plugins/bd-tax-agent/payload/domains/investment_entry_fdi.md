---
scope: Foreign and domestic investment entry – choice of vehicle and zone, Invest Bangladesh Authority services, sector restrictions, foreign commercial offices (branch, liaison, representative, project), visas and work permits, foreign loans, royalty/technical-fee remittances, investment protection, economic-zone incentives, and the 2026 licensing flow (BanglaBiz)
tax_years: law and guidelines as at 12 Nov 2026
status: created 2026-11-12; Invest Bangladesh Act 2026 [V]; Foreign Private Investment (Promotion & Protection) Act 1980 [V] (bdlaws act-597); Invest Bangladesh/BIDA guidelines and guides [V-office] (investbangladesh.gov.bd resources and handbooks, 2025-26); FEID 01/2026 summary [V-office]; Industrial Policy 2022 sector lists [S-office; verify against the policy text]
---
# Investment entry and foreign direct investment

Related files:
- `company_law_formation.md`: incorporating the company.
- `epz_bepza_hitech.md`: EPZs and Hi-Tech Parks.
- `incentives_holidays_zones.md`: tax incentives.
- `forex_fdi_repatriation.md`: Bangladesh Bank rules.
- `nonresident_payments_treaties.md`: withholding tax.

## 1. Rules

### 1.1 Which route?
| Investor wants to | Route | Regulator |
|---|---|---|
| Manufacture or provide services through a Bangladesh company, anywhere in the country | Incorporate at RJSC; register the industrial project with Invest Bangladesh (Act 104 of 2026 s.28) | RJSC, Invest Bangladesh Authority |
| Manufacture in a government or private industrial (former economic) zone | Zone allotment + project registration under the Invest Bangladesh Act; zone incentives by Gazette (ss.16-26) | Invest Bangladesh Authority |
| Export-oriented manufacturing in an EPZ or the BEPZA Economic Zone | BEPZA permission and lease (BEPZA Act 1980) | BEPZA |
| High-tech industry in a Hi-Tech Park | Hi-Tech Park Authority permission | BHTPA |
| Sell, source, represent or provide project services without manufacturing | Branch, liaison, representative or project office permission + RJSC Part X filing | Invest Bangladesh Authority (inter-ministerial committee), RJSC |
| Hire foreign staff | Visa recommendation, then work permit, then security clearance | Invest Bangladesh / BEPZA / BHTPA, Ministry of Home Affairs |

- **Invest Bangladesh Act 2026** (in force 20 Aug 2026) `[V]`:
  - **Merger**: BIDA, BEZA and the PPP Authority became the **Invest Bangladesh Authority**.
  - **Project registration**: private-sector industries register their projects with the Authority. The registration letter sets implementation and production timelines and the Authority's decisions on foreign loans, land, customs clearance times and licences (s.28).
  - **Foreign offices**: unregistered industries must register, and foreign companies need its permission for branch, liaison, representative and project offices (s.29). Registrations and permissions made earlier remain valid (s.29(4)).
  - **Royalties**: royalty, technical and franchise fees payable abroad by an industrial enterprise are dealt with in s.27 `[V heading]`.
  - **Guidelines**: the procedures are to be set by guidelines under the Act (s.28(1)). No new guideline was found on the Authority's website at 12 Nov 2026, so the BIDA-era guidelines below continue under s.66(2) `[verify]`.
  - **Exclusion**: industries under another statutory authority, such as BEPZA, are outside s.28.
- **Online systems**:
  - **Invest Bangladesh one-stop service (OSS) portal**: offices, visas, work permits, security clearance, remittance endorsements, import permits and foreign loans.
  - **BanglaBiz**: launched in 2026 for name clearance, RJSC registration, trade licence, IRC, ERC, environmental clearance and factory licence.

### 1.2 Sector restrictions `[V]` (Industrial Policy 2022 Appendices 6-7, read in Bangla)
- **Reserved (4 items, public investment only)**: arms, ammunition and military equipment; nuclear power; security printing and minting; forestation and mechanised extraction in reserved forests.
- **Controlled (22 items)** need the line ministry's or regulator's approval or NOC: e.g. banks/FIs, insurance, power, oil/gas/coal/minerals, large infrastructure, refineries, telecoms, satellite channels, airlines, shipping, ports, VoIP, explosives, acid, chemical fertiliser, stone crushers. Full lists, sector ownership caps (banks 10%, finance companies 15%, shipping >50% local, newspapers citizens only, telecoms 85/65/49%), import bans, competition law and land limits: `business_restrictions.md`.
- **Ownership**: 100% foreign ownership is otherwise allowed and there is no ceiling on foreign content (Industrial Policy 2022; Invest Bangladesh EZ incentives list). Check the sector's own law before advising on a controlled sector.
- **Thrust/priority sectors**: Industrial Policy 2022 lists many, including pharmaceuticals, IT, light engineering, agro-processing, leather and plastics. Invest Bangladesh publishes sector profiles for pharma/API, medical devices, semiconductors, renewables and others.

### 1.3 Investment protection – Foreign Private Investment (Promotion & Protection) Act 1980 (Act XI of 1980) `[V]`
- Fair and equitable treatment and full protection and security (s.4).
- Sanction terms cannot be changed unilaterally to the investor's disadvantage, and treatment no less favourable than for citizens' investment (s.5).
- Losses from civil commotion, insurrection or riot are compensated as for citizens (s.6).
- **No expropriation or nationalisation** except for a public purpose against adequate compensation at **market value immediately before**, paid promptly and freely transferable (s.7).
- **Repatriation guaranteed** for capital, returns and liquidation proceeds, subject to Government action in exceptional financial difficulty under the applicable laws (s.8).
- Bilateral investment treaties and treaty-based dispute settlement: Invest Bangladesh lists ICSID membership and WIPO protection `[V-office]`. The BIT list is not yet in the KB `[verify]`.

### 1.4 Foreign commercial offices (2023 Guideline) `[V-office]`
- **Types**:
  - **Branch office**: buying and selling representation, technical or financial support, professional and contracting services within the parent's scope, after-sales service, airline and shipping agency, import/export with approvals. **No direct production.** A branch engaged in production must set up an industry within **10 years**, after which renewal is refused.
  - **Liaison / representative office**: liaison and information only. No sales or purchases for profit, no value addition, all costs met by inward remittance, and only the residual brought-in foreign exchange may be repatriated.
  - **Project office**: for a contractor or JVCA on a public or private project, on the implementing agency's recommendation (Public Procurement Rules rule 54). It ends when the work ends.
- **Eligibility**:
  - Proprietorships cannot open any foreign office.
  - A branch needs one of: profits in each of the last 3 years and net assets ≥ **USD 100,000**; accumulated profits and net assets ≥ **USD 1 million**; or an associate's solvency undertaking ≥ **USD 10 million**.
  - Foreign banks and financial institutions need a Bangladesh Bank licence.
  - `calc_fdi.branch_office_eligible()`.
- **After permission**:
  - notify Bangladesh Bank through the AD bank within **30 days** (FERA 1947 s.18(b));
  - bring in at least **USD 50,000** through banks within **2 months**, plus 5% of USD 50,000 for each month of delay (`calc_fdi.office_inward_remittance()`);
  - file the parent's documents at RJSC under Companies Act s.379 (within 30 days per the FAQ) and tell the Authority within **7 days** of filing;
  - obtain an e-TIN, trade licence and BIN.
- **Ongoing duties**:
  - activities strictly within the permission; prior approval for any change or new activity;
  - prior permission for each foreign worker;
  - all money through Bangladesh bank accounts;
  - **quarterly statements** of foreign-currency income and expenditure to Bangladesh Bank, NBR and the Authority;
  - withhold income tax and VAT;
  - separate accounts and audit per office, under **IFRS**, audited by a Bangladesh CA firm;
  - liaison offices may bank sale proceeds of old assets only with permission.
- **Term**: initially **3 years**, extendable up to **2 years** at a time.
- **Profit remittance and closure**:
  - Branch profits may be remitted after tax from retained earnings in audited accounts. Loan repayments to head office and residual funds on closure follow FX rules.
  - Before remitting, publish a notice in **two newspapers** (one English) inviting creditors' claims within **2 months**. Deposit unclaimed sums with a designated bank; claims unpaid **3 years** after closure go to the Government (Limitation Act).
  - Detailed closure steps: `business_closure_exit.md` §1.7.
- **Tax**: offices are "companies" for income tax (ITA s.2(31)). A branch is taxed on profits attributable to it (`corporate_tax_rates.md`, `nonresident_payments_treaties.md`). Liaison offices are generally not taxed on income because they earn none, but must withhold and file `[verify]`.

### 1.5 Foreign workers (2023 Guideline) `[V-office]`
- **Visa recommendation**:
  - **E visa**: employees. Requires an advertised recruitment (2 national dailies + job portals, at least 15 days) and an evaluation report.
  - **E-1 visa**: machinery or software installation and inspection.
  - **PI visa**: investors. Company foreign equity ≥ **USD 100,000**, of which ≥ **USD 40,000** is the investor's own. An industrial enterprise needs ≥ **USD 200,000** total investment at renewal (`calc_fdi.pi_visa_eligible()`).
  - Employers with joint or foreign capital must show **USD 50,000** capital by encashment certificate.
- **Work permit**:
  - **When**: apply online within **15 days of arrival**, for an initial **1 year**, extendable up to **2 years** at a time. Apply for extension at least **2 months** before expiry. Stays beyond 5 years need a succession and training plan.
  - **Who cannot be employed**: no foreign worker in a proprietorship, and no nationals of countries without diplomatic or commercial relations.
  - **Which posts**: specialised posts only; none for junior engineering or technical posts.
  - **Local-to-foreign ratios** (investors excluded): industrial 10:1 during implementation and **20:1** in production; non-industrial 5:1 before and 10:1 after commencement. Ratios may be relaxed only for highly technical or senior managerial posts (`calc_fdi.foreign_worker_limit()`).
  - **Pay**: salary as approved, revised annually; benchmark minimum salaries (Annexure 13) are also the floor for tax. Pay is made in Bangladesh unless approved.
  - **Knowledge transfer**: a 5-year knowledge-transfer plan is required.
- **Security clearance**: the Ministry of Home Affairs (Security Services Division) issues it, normally within **21 working days**; the visa is extended to match the permit.
- **Tax on exit**:
  - The employer must settle the worker's tax before cancellation or departure, and is liable if the worker leaves without paying.
  - Expatriates may remit **80%** of net monthly salary (FAQ) – the EZ list says **75%** `[verify]` (#42).
- **Zones**: BEPZA and BHTPA issue their own permits (`epz_bepza_hitech.md`).
- **Fees, Annexure-13 salary floors, visa categories, NGO staff and expatriate tax**: `foreign_workers_immigration.md`. Work permit BDT 10,000 a year + VAT; visa recommendation free.

### 1.6 Royalty, technical and franchise fees (2020 Guideline, issued Mar 2021) `[V-office]`
IP registration, recordal of licences (trademark registered user, patent licence s.31) and the pharma patent exclusion: `intellectual_property.md`.
- **Who is eligible**: private industrial enterprises registered with the Authority. The transaction must add value and be at arm's length.
- **Endorsement first**: the agreement is endorsed once, via the OSS immediately after signing and before any remittance. Remittances within the endorsed limits then go through the AD bank without further approval. Re-endorse after any amendment. Remittance requires a service-completion certificate from the beneficiary.
- **Limits** (`calc_fdi.royalty_fee_cap()`):
  - before commercial operation: **6% of the accumulated C&F value of imported machinery**;
  - in operation: **6% of the previous year's sales (excluding VAT)** per the tax return;
  - contractors' recurring fees: 6% of sales.
  - Above these limits, prior approval is needed, considered for economic impact, linkages, jobs, skills, technology transfer or diversification.
- **Franchise fees** above USD 0.1m: paid 50% / 30% / 20% over 3 years.
- **Advance fees**: up to **USD 10,000** per agreement per year with approval and a guarantee, adjusted within 2 years of starting operations.
- **Tax and VAT on the payment**:
  - withholding to a non-resident: royalty 20%; technical fee 10% for a company, 20% for an individual; treaty caps apply with the s.119(2) certificate;
  - VAT reverse charge 15% at the bank;
  - the income-tax deduction is capped by ITA s.55(e): the lower of 6% of turnover or 15% of net profit (`business_income_deductions.md`).
  - The FX ceiling and the tax-deduction ceiling are separate tests.

### 1.7 Capital, loans and imports `[V-office]`
- **Equity**: remit through an AD bank and obtain the encashment certificate (a temporary account may be opened before incorporation). Allot shares and file Form XV within 60 days.
- **Foreign loans**: Authority approval through the Scrutiny Committee on Foreign Loan / Supplier's Credit for commercial loans, buyer's and supplier's credit **to import capital goods** (new, replacement, expansion). **Not for working capital alone.** Bangladesh Bank rules apply (`forex_fdi_repatriation.md`).
- **Import permit**: needed to bring in capital machinery as equity without a letter of credit (3 days).
- **Duty on capital machinery for registered industries** (FAQ, Aug 2025):
  - 1% for export-oriented industries (plus duty-free spares up to 10% of machinery value every 2 years);
  - 3% for others;
  - VAT exempt.
  - Current rates by HS code and concession SRO `[verify]` (`customs_valuation_assessment.md`). The FAQ's 50/30/20 accelerated depreciation is out of date: FA 2026 sets 60/40, outside Dhaka and Chattogram city corporations only (`depreciation_allowances.md`).

### 1.8 Economic (industrial) zone incentives – list published by Invest Bangladesh `[V-office; SRO texts not read]`
**Tax incentives for unit investors (leasing land or space in any economic zone):**
- **Income tax holiday, 10 years**: 100% for years 1-3, then 80%, 70%, 60%, 50%, 40%, 30%, 20%. It excludes edible oil, sugar, flour, cement and iron products, and is conditional. Basis: **SRO 244-Law/2024/38/Income Tax (27 Jun 2024)**, issued under ITA 2023.
- **Dividends, capital gains on share transfers, and royalty/technical fees**: exempt for 10 years (SRO 299/2015).
- **Expatriates**: 50% income-tax exemption for 3 years (SRO 298/2015).

**Customs, VAT and local taxes:**
- Duty-free capital machinery and construction materials, with exclusions (SRO 184/2024, amended by SRO 249/2024).
- Bonded warehouse status, home-consumption bond and a dedicated customs procedure.
- Domestic sales up to **20%** of last year's exports; sub-contracting with domestic firms allowed.
- Two duty-free vehicles (SRO 186/2024).
- VAT exemption on utilities for production (SRO 190/2019).
- Exempt from land development tax (Ministry of Land SRO 05/2016) and from Union and Upazila Parishad taxes; **50%** stamp duty exemption on lease registration (SRO 06/2016).

**Foreign exchange** (GFET chapter 20; FE Circular 21/2017):
- full foreign-currency accounts;
- external loans allowed;
- dividends repatriated without Bangladesh Bank permission;
- royalties up to 6%;
- expatriates may remit 75% of current income.

**Status after 20 Aug 2026:** the Economic Zones Act 2010 is repealed. These incentives continue through the Invest Bangladesh Act s.66(2) and s.26 Gazettes `[verify]`. For the NBR-side status see `incentives_holidays_zones.md` (#36). The SRO 244/2024 basis also shows that income-tax zone holidays have been re-issued under ITA 2023, which is relevant to the EPZ question (#39).

### 1.9 Licensing after BanglaBiz (Invest Bangladesh, Feb 2026) `[V-office]`
- **Name clearance**: BDT 500 per name.
- **RJSC registration**: stamp fee BDT 1,000-10,000 and registration fee BDT 1,200-4,500 by type and capital. These ranges differ from the RJSC fee page (`company_law_formation.md`) – use RJSC's calculator `[verify]` (#41).
- **Trade licence** (DNCC): application fee BDT 10-50, stamp duty BDT 150-300 and city corporation fee BDT 200-50,000. Needs proof of capital, the premises document, holding-tax receipt, neighbours' no-objection and a fire licence for factories.
- **Import registration certificate (IRC)**: BDT 5,000-80,000 by import limit.
- **Export registration certificate (ERC)**: BDT 10,000-50,000.
- **Environmental clearance**: fee BDT 3,000-15 lakh by investment size. Categories are Green, Yellow, Orange and Red; Orange needs an IEE and Red needs an EIA.
- **Factory licence** (labour inspectorate): BDT 500-18,000 by headcount for factories.

## 2. Calculations
- `tools/calc_fdi.py`: `royalty_fee_cap`, `franchise_fee_schedule`, `branch_office_eligible`, `office_inward_remittance`, `pi_visa_eligible`, `foreign_worker_limit`, `share_transfer_route`.

## 3. Planning
- **Subsidiary vs branch**: a branch cannot manufacture and must convert to an industry within 10 years if engaged in production. It needs USD 50,000 inward within 2 months and quarterly FX reporting. A subsidiary gives full operating freedom, dividend repatriation without prior approval, and zone incentives.
- **Zone choice**:
  - **Economic (industrial) zone**: 10-year holiday under SRO 244/2024, 20% domestic sales, local-tax and land-development-tax exemptions, but sector exclusions.
  - **EPZ**: 5-10-year holiday as advertised, 10% domestic sales.
  - **Domestic site**: 60/40 accelerated depreciation outside Dhaka and Chattogram, full market access.
- **Royalty planning**: set technology agreements at or below 6% of sales so the FX endorsement covers them, and check the s.55(e) tax cap. Above 6%, show technology transfer and linkages to get approval.
- **Expatriate staffing**: plan the 20:1 ratio in production and budget for the work-permit cycle (visa recommendation → arrival → permit within 15 days → security clearance).

## 4. Traps
- The office guidelines still refer to the BIDA Act 2016 (repealed 20 Aug 2026). Cite the Invest Bangladesh Act and s.66(2) continuity.
- Paying an expatriate more than the permit states, or abroad without approval, breaches the permit and FX rules. The approved salary is also the tax floor.
- Foreign loans for working capital only are not approved.
- Liaison offices cannot earn income or repatriate more than they brought in.
- The FAQ (Aug 2025) and older handbooks pre-date FA 2026 and the Invest Bangladesh Act. Check each figure against the current Act, SRO or circular.

## 5. Examples
- Pharma subsidiary with BDT 1,200 crore sales: royalty to the parent within BDT 72 crore (6%) needs only an endorsed agreement (`royalty_fee_cap("operation", 12_000_000_000)`); deduction capped under s.55(e).
- Factory with 200 local staff in production: up to 10 foreign workers (`foreign_worker_limit(200)`).
- Sale of a 30% stake for BDT 50 crore to a non-resident with no NAV cover: AD bank with independent valuation (`share_transfer_route(500_000_000)`).

## 6. Conflicts
- #41 RJSC registration fees: Invest Bangladesh licensing note (BDT 1,000-10,000 stamp; 1,200-4,500 registration) vs the RJSC fee page (articles stamp up to BDT 50,000; capital fee up to BDT 130 per lakh).
- #42 Expatriate salary remittance 80% (FAQ) vs 75% (EZ incentives, FE Circular 24/2020).
- #43 BIDA-era guidelines after the BIDA Act repeal – continuity via Invest Bangladesh Act s.66(2) until new guidelines under s.28 `[verify]`.
- #46 work-permit fee (Guideline Annexure-12 BDT 10,000/yr vs service pages BDT 5,000).

## 7. Sources
- Invest Bangladesh Act 2026 (bdlaws act-1733); Foreign Private Investment (Promotion & Protection) Act 1980 (act-597) `[V]`.
- investbangladesh.gov.bd:
  - "Setting Up a Foreign Office, Hiring Foreign Workers & Repatriating Payments" (2026);
  - Visa Quick Reference (2026);
  - "Key Information on Licensing Requirements (post BanglaBiz)" (Feb 2026);
  - "Repatriation – Comparison of 2018 and 2020 Circulars with the 2026 Master Circular";
  - "Incentives for Economic Zones";
  - "Sector-wise Incentives & De-regulation Initiatives" (Aug 2026);
  - BIDA FAQ (Aug 2025).
  
  All `[V-office]`. The scanned 2023 Guideline was read page by page for Annexures 11-13 (12 Nov 2026). The 2020 royalty Guideline PDF is image-only and not yet read.
- National Industrial Policy 2022 (Gazette 29 Sep 2022) Appendices 6-7 `[V]`.
- Exit options note on the same site is KPMG-authored `[S]` – used in batch 4.
