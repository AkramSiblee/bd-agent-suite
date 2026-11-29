---
scope: Freelancers, IT-enabled services (ITES) and digital content creators - Sixth Schedule ICT exemption and its bank-transfer condition, return and TIN duties, VAT exemption, foreign receipts and remittance channels, non-resident platforms, and the position of crypto / virtual assets
tax_years: AY 2025-26 to AY 2027-28 for the ICT exemption window (income years 1 Jul 2024 - 30 Jun 2027); FA 2026 additions from 1 Jul 2026
status: created 2026-11-29; exemption and VAT rows [V] via reference/sixth_schedule_part1.md and vat_ecommerce_digital.md; foreign-exchange and crypto points [verify] pending Bangladesh Bank circulars (bb.org.bd needs the web-fetch agent)
---
# Freelance, digital and crypto income

## 1. Rules
### 1.1 ICT / ITES exemption - Sixth Schedule Part 1 para 21 `[V]`
- Business income of **resident or non-resident Bangladeshi (NRB) individuals** from listed ICT and IT-enabled services is exempt for income years **1 Jul 2024 - 30 Jun 2027** (AY 2025-26 to AY 2027-28). Listed activities include AI, blockchain-based services, RPO, SaaS, cyber security, data analytics, apps and software, test labs, web services, IT support, GIS, animation, graphics, data entry, e-learning, **freelancing**, call centres and digitisation.
- **FA 2026** adds **freelancing and content creation** expressly (para 21(tha)) - `vat_ecommerce_digital.md`.
- **Condition (Act 89 of 2026)**: **all income** of the business must be received 100% by bank transfer (the earlier text required income, expenditure and investment by bank) - see `reference/sixth_schedule_part1.md` row 21.
- The exemption is for **individuals**; a company running the same business is taxed at its company rate unless another exemption applies `[V by the wording "individuals"; check the companies' row of para 21 if any - verify]`.
- No exemption without a return and only by gazette notification (s.76 as substituted by Act 89 of 2026) `[V]` - the freelancer must still file and show the exempt income.
- After 30 Jun 2027 the income is taxable at slab rates unless the window is extended - watch the Finance Act 2027 `[verify]`.

### 1.2 Tax treatment when the exemption does not apply
- Freelance or creator income is **income from business or profession** (s.45; FA 2026 "business or profession") at the individual slab rates (`pit_rates_thresholds_minimum.md`, `calc_pit`), with expenses deductible under s.49 and the s.55 limits `[V]`.
- Income earned abroad by a Bangladeshi citizen and remitted through legal channels is exempt (Sixth Sch. Part 1 para 17) `[V]` - but services performed **from Bangladesh** for foreign clients are Bangladesh-source income, so para 17 is not the route for a resident freelancer `[verify NBR practice]`.
- Online sales are "electronic sales" for source rules (s.27 Explanation (jha), FA 2026); a non-resident platform with 100,000+ Bangladeshi users has a significant digital presence PE (s.2(92), FA 2026) `[V]` - relevant to platforms, not to the freelancer's own tax.
- Source tax on export proceeds (s.123, 1%) and on remittance-related service income (s.124, 5% from 1 Jul 2026) - whether banks deduct s.123 on freelancers' inward remittances, and whether it is final or creditable for exempt ICT income `[verify]` (`withholding_tds_tcs_ait.md`, `nrb_remittances.md`).

### 1.3 VAT `[V]`
- Services of **content creators and freelancers** are **VAT-exempt** (VAT & SD Act First Schedule Part 2 para 6(cha), FA 2026).
- Foreign digital services bought by Bangladeshi users: 15% reverse charge, deposited by banks/FX dealers when paying (VAT Act s.20, FA 2026) - `vat_ecommerce_digital.md`.

### 1.4 Foreign exchange and receipts
- Earnings must come through a bank or authorised payment channel to count as "by bank transfer" for the exemption; Bangladesh Bank allows freelancers' foreign-currency accounts and inward-remittance routes through payment service providers `[verify current FEPD circulars]` - `forex_fdi_repatriation.md`.
- The Government's **2.5% cash incentive** on inward remittances through formal channels `[S-press - confirm the current FEPD circular]` (`nrb_remittances.md`); a separate cash incentive for ICT/software export earnings has existed `[verify rate and eligibility for individual freelancers]`.

### 1.5 Crypto and virtual assets `[verify]`
- Bangladesh Bank has repeatedly cautioned the public that **virtual currencies are not legal tender** and that dealing in them may breach the Foreign Exchange Regulation Act 1947, the Money Laundering Prevention Act 2012 and the Anti-Terrorism Act 2009 `[verify - Bangladesh Bank public notices; not yet read for this KB]`. Treat crypto trading, mining and payment in crypto as **not permitted** until a current Bangladesh Bank instrument says otherwise.
- The Income Tax Act 2023 has no crypto-specific charge; any gain or income is still within total income (s.26 scope) and undisclosed holdings risk s.21 (offshore assets) and s.67 (unexplained investments) `[V for those sections; application to crypto - verify]`.
- "Blockchain-based services" in para 21 are an ICT **service** exemption - they do not cover crypto trading gains `[V wording; NBR view - verify]`.
- AML: MLPA 2012 reporting obligations - `aml_beneficial_ownership.md`.

## 2. Calculations
- Exempt ICT income: no tax, but include it in the return (and in the asset statement where s.167 applies).
- Taxable case: business income = receipts - allowable expenses; tax via `calc_pit.income_tax(ay, taxable)` or `calc_individual.individual_tax(ay, business=...)`.
- Cash incentive (if confirmed): remittance x 2.5% - not taxable income only if a Sixth Schedule item says so `[verify]`.

## 3. Planning
- Receive **every** payment through a bank or approved channel into the freelancer's own account in the income year - one cash receipt can break the 100% bank-transfer condition for the whole business income (Act 89 wording).
- Keep freelance-marketplace and video/ad-platform payout statements, bank encashment certificates and invoices as evidence of the ICT activity and the channel.
- Get a TIN and file the return even when all income is exempt; plan for the exemption ending on 30 Jun 2027.
- Large creators with staff and equipment: compare staying an individual (exempt to 30 Jun 2027) with incorporating (company rate) after the window.

## 4. Traps
- Assuming para 17 (foreign income remitted) covers a resident freelancer working from Bangladesh.
- Mixing personal and business receipts through mobile wallets or cash: risks the bank-transfer condition.
- Treating crypto earnings as tax-free or legal: unauthorised, and still reportable income.
- Forgetting the VAT exemption is for freelancers' and creators' services, not for goods they sell online.

## 5. Examples
- Resident graphic designer, income year 2025-26 (AY 2026-27), receipts BDT 30 lakh from foreign clients, all via bank: exempt under para 21 - file the return showing BDT 3,000,000 exempt ICT income.
- Same designer receives BDT 2 lakh of the year's fees in cash: the "all income by bank transfer" condition fails `[verify whether NBR denies the whole exemption or only the cash part]`; on the taxable basis the business income goes through `calc_pit`.

## 6. Conflicts
- Whether a partial cash receipt denies the whole para 21 exemption `[verify]`.
- s.123/s.124 deduction on freelancers' inward remittances and its credit `[verify]`.
- Bangladesh Bank crypto notices and the current freelancer remittance and incentive circulars `[verify]`.

## 7. Sources
- Income Tax Act 2023 ss.2(92), 21, 26, 27, 45, 49, 55, 67, 76, 123, 124, 167; Sixth Schedule Part 1 paras 17, 21 (Authentic English Text, SRO 404-Law/2025) `[V]`; Finance (FY2025-26) Act 2026 (Act 89 of 2026) para 21 proviso `[V]`; Finance Act 2026 (Act 96 of 2026) para 21(tha) and VAT First Schedule Part 2 para 6(cha) `[V]`; Bangladesh Bank virtual-currency notices and FEPD circulars `[verify]`.
