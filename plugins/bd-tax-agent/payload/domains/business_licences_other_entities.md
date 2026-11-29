---
scope: Non-company business forms (sole proprietorship, partnership, trade organisation, society) and the operating licences most businesses need – trade licence, IRC/ERC, fire licence, environmental clearance, factory licence and plan approval, drug and cosmetics licences; WPPF; renewal cycles
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; Partnership Act 1932 [V] (bdlaws act-157); Companies Act 1994 s.4 [V]; Bangladesh Labour Act 2006 ss.232-234, 326 [V] (act-952, consolidated to the Labour (Amendment) Act 2026); Fire Prevention and Extinguishing Act 2003 s.4 [V] (act-900); Environment Conservation Act 1995 s.12 [V] (act-791); Drugs and Cosmetics Act 2023 [V] (act-1447); RJSC partnership pages and Invest Bangladesh licensing note (Feb 2026) [V-office]; fees and procedure details under rules [verify]
---
# Business forms other than companies, and operating licences

## 1. Rules

### 1.1 Sole proprietorship (একক মালিকানা)
- **What it is**: no statute creates or registers it. The owner and the business are one person, with **unlimited liability**. It exists through its licences:
  - a **trade licence** from the city corporation, pourashava or union parishad;
  - the owner's **e-TIN**;
  - a **VAT BIN or turnover-tax enlistment** (trade licence renewal is refused without one – VAT Act s.4(3), FA 2026) `[V]`.
  - Optional: IRC/ERC for trade, bank account in the business name, and DBID for e-commerce (Digital Business Identity Guideline 2022, Ministry of Commerce/RJSC) `[V-office]`.
- **Tax**: business income is taxed in the owner's individual return at slab rates (`pit_rates_thresholds_minimum.md`, `business_income_deductions.md`). Turnover tax (s.163(6)) and advance tax apply (`turnover_tax_advance_final.md`). The owner files the individual return; there is no separate entity return.
- **Limits**:
  - a proprietorship cannot open a foreign branch/liaison office or employ foreign workers (Invest Bangladesh 2023 Guideline – `investment_entry_fdi.md`) `[V-office]`;
  - it cannot take equity investors;
  - succession and sale are asset transfers, not share transfers (stamp duty, capital gains and VAT on each asset).
- **Closure**: surrender the trade licence, cancel the BIN or enlistment, and file the final return (detailed in batch 4).

### 1.2 Partnership firm – Partnership Act 1932 (Act IX of 1932) `[V]`
- **Nature**:
  - partnership is "the relation between persons who have agreed to share the profits of a business carried on by all or any of them acting for all" (s.4);
  - it arises from contract, not status (s.5);
  - partners' rights are set by the agreement, varied with all partners' consent (s.11);
  - each partner is an agent of the firm (s.18) and binds it for acts in the usual course (s.19);
  - liability is **joint and several and unlimited** (s.25).
- **Size**: 2 to 20 partners. More than 20 for business, or more than 10 for banking, must register as a company (Companies Act s.4) `[V]`. `calc_licences.entity_form_check()`.
- **Registration with RJSC is optional in law but practically necessary**:
  - registration "may be effected at any time" by a statement of firm name, places of business, partners' names, addresses and joining dates, and duration, signed and verified by all partners (s.58);
  - restricted names: Government/State patronage, UN, WHO (s.58(3)-(3B));
  - the Registrar enters it in the Register of Firms (s.59).
  - **An unregistered firm and its partners cannot sue to enforce contract rights** against each other or third parties (s.69). Banks, IRC/ERC and tenders also ask for the registered deed.
  - RJSC fees: registration BDT 5,000 + filing fee BDT 500; changes (Forms II, V, VI) BDT 500 each `[V-office]`.
  - A Partnership (Amendment) Act 2013 is listed by RJSC but not reflected in the bdlaws consolidation `[verify]`.
- **Changes**: alterations of firm name or principal place (s.60, Form II); changes in partners and dissolution are notified (s.63, Forms V/VI). Public notice of a partner's retirement or expulsion, or of dissolution, goes to the Registrar, the Gazette and a local vernacular paper (s.72).
- **Dissolution** (ss.39-44):
  - **by agreement** (s.40);
  - **compulsorily**: insolvency of all or all but one partner, or illegality (s.41);
  - **on contingencies**, subject to contract: end of the fixed term or undertaking, death or insolvency of a partner (s.42);
  - **by notice**, for a partnership at will (s.43);
  - **by the court**: unsound mind, permanent incapacity, misconduct, persistent breach, transfer of interest, continuing losses, or just and equitable grounds (s.44).
  - **Settling accounts** (s.48): losses come first out of profits, then capital, then partners in profit-sharing ratio. Assets go first to third-party debts, then partners' advances, then capital, and the residue in profit-sharing ratio.
- **Tax**: a firm is a separate taxpayer at 27.5% (`corporate_tax_rates.md`). Partners include their share of firm income (s.31(1)(a)) and get average-rate relief (s.80) `[V]` – see `partnership_firm_aop_taxation.md` (conflict #56). Conversion of a firm into a company has a capital-gains relief (ITA s.61(4)-(6) – `capital_gains.md`).

### 1.3 Trade organisations and societies (brief)
- **Trade organisations** (chambers, associations): Trade Organisations Act 2022 (amended 2023) and Trade Organisations Rules 2025 – Ministry of Commerce licence, then RJSC registration under Companies Act s.28 `[V-listing; detail not read]`. RJSC fees: filing BDT 400 per document; registration fee by membership BDT 1,000-7,500 `[V-office]`.
- **Societies** (non-profit, educational, charitable): Societies Registration Act 1860. RJSC registration fee BDT 15,000; name clearance BDT 2,000 per name; annual list of the managing body within 14 days of the AGM (or in January) `[V-office]`.

### 1.4 Operating licences – what, who, when
| Licence | Law / authority | Who needs it | Validity / renewal | Fees (Invest Bangladesh, Feb 2026) `[V-office]` |
|---|---|---|---|---|
| **Trade licence** | Local Government (City Corporation) Act 2009, Pourashava Act 2009, Union Parishad Act 2009 (model tax schedules); city corporation/pourashava | Every business, any form | Annual (fiscal year) renewal `[verify local schedule]`; BIN/enlistment proof needed; AIT collected at issue/renewal (ITA s.131) `[V]` | DNCC: application BDT 10-50, stamp BDT 150-300, licence fee BDT 200-50,000 by category |
| **Import registration certificate (IRC)** | Imports and Exports (Control) Act 1950; Importers, Exporters and Indentors (Registration) Order `[verify]`; Office of the Chief Controller of Imports and Exports (CCI&E) | Any importer; ad hoc IRC for industrial raw materials on the sponsoring authority's recommendation | Annual renewal `[verify]` | BDT 5,000-80,000 by import limit |
| **Export registration certificate (ERC)** | same; CCI&E | Exporters | Annual renewal `[verify]` | BDT 10,000-50,000 |
| **Fire licence** | Fire Prevention and Extinguishing Act 2003 s.4 `[V]`; Fire Service and Civil Defence | Any building used as a **warehouse** (storing, pressing or trading combustibles) or **workshop/factory** | Per rules `[verify]` | Per rules `[verify]` |
| **Environmental clearance (ECC)** | Environment Conservation Act 1995 s.12 `[V]`; Environment Conservation Rules 2023; Department of Environment | No industrial unit or project may be set up – or **expanded** – without it (s.12(1), (3)) | Per rules (category-based) `[verify]` | BDT 3,000-15 lakh by investment; Green / Yellow / Orange (IEE) / Red (EIA and site clearance) |
| **Factory plan approval and licence** | Bangladesh Labour Act 2006 s.326 `[V]`; Department of Inspection for Factories and Establishments (DIFE) | Prior written permission (with approved structural design and layout) to build or expand a factory; licence for factories and establishments | Licence **renewed every 5 years**; contractor agencies every year (s.326(1)(b)). No order within 3 months of a plan application → appeal to Government within 30 days (s.326(2)) | Factories BDT 500-18,000; commercial institutions BDT 500-10,000; banks and insurers BDT 5,000-20,000; contractors BDT 20,000-1,00,000 (by headcount) |
| **Drug manufacturing licence** | Drugs and Cosmetics Act 2023 s.14-17 `[V]`; Directorate General of Drug Administration (DGDA) | Making, selling, stocking or distributing drugs (including online, s.14(2)); **new drug projects or expansions need prior approval** (s.14(1) proviso) | **2 years**; apply for renewal within 90 days before expiry (s.15); premises inspection (s.16) | By rules / Gazette (s.14(4)) `[verify]` |
| **Drug registration and marketing authorisation** | same s.22-24 `[V]` | Every drug manufactured, imported, exported or sold; registration needs the Drug Control Committee's recommendation; marketing authorisation before distribution | **5 years**; renew within 90 days before expiry (s.23) | s.24 `[verify]` |
| **Boiler registration** | Boiler Act 2022 `[verify]` | Factories with boilers | Annual inspection `[verify]` | – |
| **BSTI certification** | BSTI Act 2018 `[verify]` | Mandatory-certification products (food, cosmetics, electricals etc.) | – | – |

- **Drug manufacturing specifics (Drugs and Cosmetics Act 2023)** `[V]`:
  - Allopathic drugs may be made only under the direct supervision of **two qualified persons**: a pharmacist, and a graduate in chemistry, biochemistry, microbiology, pharmacology, pharmacy, medicine, genetic or chemical engineering (s.44).
  - A foreign manufacturer may be allowed to make drugs in Bangladesh under a **licence agreement with a Bangladeshi manufacturer**, if the drug is registered under the same brand in a recognised reference country (s.20).
  - The DGDA can order changes to licence agreements with foreign firms that are against the national interest, and cancel the licence if ignored (s.21).
  - The DGDA sets prices for drugs and raw materials (s.30).
  - There are a drug court and mobile courts for offences (ss.62-63).
- **Workers' Profit Participation Fund (WPPF)** – Labour Act ss.232-234 `[V]`:
  - **Who**: applies to a company or establishment with **paid-up capital ≥ BDT 1 crore or fixed assets ≥ BDT 2 crore** at the year-end.
  - **How**: set up a participation fund and a welfare fund within 1 month of the Chapter applying. Pay **5% of the previous year's net profit within 9 months of the year-end**, split **80:10:10** (participation fund, welfare fund, Bangladesh Labour Welfare Foundation).
  - **Export sectors**: 100% export-oriented and FX-investment sectors use sector-wise central funds under rules (s.232(3)).
  - `calc_licences.wppf()`. Tax deductibility of the contribution and taxation of payouts: `employment_benefits_funds.md` (s.88 withholding on payouts 10% – `withholding_tds_tcs_ait.md`) `[deduction verify]`.

### 1.5 BanglaBiz
Since 2026 the Government's BanglaBiz portal handles name clearance, RJSC registration, trade licence (DNCC), IRC, ERC, environmental clearance and factory licence through one application. It pre-fills Forms I and IX and needs entity, capital, board, subscriber, promoter and bank information `[V-office]` (`investment_entry_fdi.md` §1.9).

## 2. Calculations
- `tools/calc_licences.py`: `wppf()`, `factory_licence_renewal()`, `drug_licence_dates()`, `entity_form_check()`.

## 3. Planning
- **Proprietorship vs partnership vs company**:
  - A proprietorship is cheapest to start, but has unlimited liability, slab tax rates (up to 30%, more from AY 2028-29) and cannot bring in investors or foreign staff.
  - A partnership adds partners but keeps unlimited liability. It pays 27.5% at firm level, and must register to sue.
  - A private company limits liability, pays 25% (if all transactions are banked) or 27.5%, and can take investors. It carries RJSC filings and audit, plus WPPF once over the thresholds.
- **Converting a growing firm**: firm-to-company conversion relief (ITA s.61(4)-(6)) needs all assets and liabilities transferred, shares in the same proportion and 50% voting kept for 5 years.
- **Licence calendar**: track trade licence (annual), factory licence (5-year), drug licence (2-year), drug registrations (5-year), ECC, fire licence and IRC/ERC renewals. A lapsed licence can stop imports, exports or production.
- **New plant or expansion**: ECC (s.12(3)), DIFE plan approval (s.326) and DGDA prior approval (DCA s.14) are all needed **before** expanding.

## 4. Traps
- Running a partnership unregistered: it cannot sue a customer for unpaid invoices (s.69).
- More than 20 partners in an unincorporated business is unlawful; members are personally liable and fined (Companies Act s.4).
- Trade licence renewal is refused without a BIN or enlistment (FA 2026).
- WPPF unpaid for years becomes a large labour-court and audit issue. It is due within 9 months of each year-end once the thresholds are crossed.
- Building a factory before DIFE plan approval and ECC risks closure and penalties (ECA 1995 penalty schedule).

## 5. Examples
- Company with net profit BDT 20 crore, paid-up BDT 5 crore and fixed assets BDT 30 crore, year to 30 Jun 2026: WPPF BDT 1 crore, of which BDT 80 lakh goes to the participation fund and BDT 10 lakh to each of the other two, due by 30 Mar 2027 (`wppf(...)`).
- Drug manufacturing licence issued 1 Mar 2026: expires 1 Mar 2028; renewal window opens 2 Dec 2027.

## 6. Conflicts
- #44 Partnership (Amendment) Act 2013 – listed by RJSC, not visible in the bdlaws consolidation of the 1932 Act `[verify]`.

## 7. Sources
- bdlaws: Partnership Act 1932 (act-157); Companies Act 1994 s.4 (act-788); Bangladesh Labour Act 2006 (act-952); Fire Prevention and Extinguishing Act 2003 (act-900); Environment Conservation Act 1995 (act-791); Drugs and Cosmetics Act 2023 (act-1447); Imports and Exports (Control) Act 1950 (act-236, listed) `[V]`.
- RJSC fee and return-filing pages (partnerships, societies, trade organisations) `[V-office]`.
- Invest Bangladesh "Key Information on Licensing Requirements (post BanglaBiz)" (Feb 2026) `[V-office]`.
- See also: Societies, s.28 companies and NGOs – tax and NGO rules: `nonprofit_ngo_charities.md`.
