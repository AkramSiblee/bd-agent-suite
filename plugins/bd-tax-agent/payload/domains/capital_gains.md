---
scope: Capital gains (ss.57-61), capital asset definition, rates (Seventh Schedule), landowner-developer gains, firm-to-company conversion, tax collected at property registration
tax_years: AY 2023-24 onward; FA 2026 changes from 1 Jul 2026
status: updated 2026-11-06; [V] from ITA English text (current to FA 2024, with SRO 383-Law/2024) and FA 2026 gazette
---
# Capital gains

## 1. Rules
- **Charge**: profits on transfer of ownership of capital assets are capital gains, s.57; notional fair-value gains under IAS/IFRS on assets not transferred are not capital gains `[V]`.
- **Capital asset** – s.2(77) as substituted by FA 2026 `[V]`: any property held by a taxpayer; a business/undertaking as a whole or a unit; any security; and personal gold, silver, jewellery, gems, metal coins, precious metals, paintings, antiques and club memberships. Excluded: stock-in-trade, consumables and raw materials held for business; personal effects (clothes, furniture, fixtures, appliances, vehicles) used only personally by the taxpayer or dependants.
- **Computation**, s.58 `[V]`: gain = open-market transfer price - cost of acquisition. Transfer price = the higher of the consideration and FMV at transfer. Cost = purchase price + transfer-related expenses + development cost (not already allowed under ss.38, 42, 49, 50 or 64). Assets acquired by gift, will, inheritance, trust transfer, liquidation distribution or partition: cost = FMV on the date the transferee acquired it.
- Gain taxed in the income year of transfer, s.59; expenses subject to TDS deductible only if TDS was paid, s.60 `[V]`.
- **Valuation powers**, s.61 `[V]`: if FMV exceeds declared consideration by more than 15%, the DCT may fix FMV (with Inspecting Joint Commissioner approval); if FMV exceeds declared acquisition value by more than 25%, the DCT may offer to buy the asset at the declared value.
- **Rates** – Seventh Schedule para 1 (substituted by SRO 383-Law/Income-tax-52/2024, 4 Nov 2024) `[V]`:
  - company, fund, trust: 15%;
  - others, on listed securities: 15%;
  - others, other assets held for 5 years or less: added to total income at the regular slab rates;
  - others, other assets held for more than 5 years: 15%;
  - **FA 2026 added para 1(uma)**: gains on personal gold, silver, jewellery, gems, metal coins and precious metals (not business goods): **5%** `[V]`.
- **Listed-share exemption** – Sixth Schedule Part 1 para 36 `[V]`: an individual's capital gain up to BDT 50 lakh from listed company shares or fund units is exempt, except sponsor, director or placement-holder shares.
- **Landowner under a development agreement** – s.58(3) (FA 2026) `[V]`: tax = (value of all benefits received from the developer under a specified contract, incl. cash and flats - acquisition cost of the land) x 15%; may be paid in equal instalments over that tax year and the next 2.
- **Firm to company**: transfer of a firm's capital/intangible assets to a company is exempt if all assets and liabilities pass, partners get shares in the same proportion and no other benefit, and partners keep at least 50% of votes for 5 years; otherwise taxable in the successor company; losses and unabsorbed depreciation pass across, s.61(4)-(6) (FA 2026) `[V]`. Earlier rule (FA 2024 text): s.61(3) exemption when consideration is invested in the new company's equity.
- **Business restructuring**: amalgamation and demerger gains are not taxed if consideration is shares only (Eighth Schedule Part 1) `[V]`.
- Agricultural assets: gains above cost are capital gains, s.41 `[V]`.
- **Tax collected at property registration**: s.125 (rates in the Act/Rules by area) collected by the registering officer by e-challan per deed; gift tax under the Gift Tax Act 1990 is collected at the same time, s.125(2ka) (FA 2026) `[V]`. Developers: s.126. Rates by area: `land_stamp_registration.md` (same table from 1 Jul 2025, SRO 269/2025, and from 1 Jul 2026, SRO 210/2026) `[V]`.
- Unexplained investments and deemed income: s.67 (e.g. undisclosed loans; family loans waived and shown in both returns are not deemed income, s.67(8)(ga), FA 2026) `[V]`.
- **FY 2025-26 regime – Finance (FY2025-26) Act 2026 (Act 89 of 2026, 10 Apr 2026; replaced the Finance Ordinance 2025, Ord. 28 of 2025), bdlaws act-print-1718** `[V]`:
  - Seventh Schedule para 1 substituted (Act 89 s.136): companies, AOPs and trusts 15%; others on listed securities 15%; others on other assets: held up to 5 years at regular rates, over 5 years 15%; NEW (gha): money received above the deed value on a transfer of land/buildings is capital gain taxed at these rates (must be supported by bank statements). Para 4 omitted.
  - Sixth Schedule Part 1 para 36: listed-share exemption (BDT 50 lakh) extended to units of BSEC-recognised funds; para 35 gift exemption extended to full brothers and sisters.

## 2. Calculations
- No calculator yet (`calc_capital_gains.py` planned): gain = max(consideration, FMV) - cost; apply 15% / slab / 5% by taxpayer type, asset and holding period; listed-share exemption up to 50 lakh for individuals.

## 3. Planning
- Individuals: hold non-listed assets for more than 5 years to get 15% instead of slab rates (up to 30%/35%).
- Listed shares: gains up to BDT 50 lakh exempt for non-sponsor individuals.
- Personal gold/jewellery: 5% on gains; keep purchase evidence (the cost basis).
- Landowners: spread the 15% tax over 3 years.
- Cost records: purchase deed, registration costs, improvements; for inherited assets, FMV at inheritance.

## 4. Traps
- Declaring a low consideration: FMV substitution above a 15% gap; NBR may offer to buy above 25%.
- Mouza (government) value vs market value at registration.
- Assuming family transfers are free of tax: gift tax applies unless exempt under the Gift Tax Act (see `gift_tax.md`).

## 5. Examples
- Individual sells land held 7 years: consideration 2 crore (FMV 2.1 crore), cost 80 lakh -> gain 1.3 crore at 15% = 19.5 lakh.
- Same land held 3 years: gain added to total income at slab rates.

## 6. Conflicts
- None logged.

## 7. Sources
- Income Tax Act 2023 ss.2(77), 41, 57-61, 67, 125-126; Sixth Schedule Part 1 para 36; Seventh Schedule para 1; Eighth Schedule Part 1 (Authentic English Text) `[V]`; Finance Act 2026 ss.23, 51-52, 54, 76, 158 `[V]`.
- See also: Amalgamation and demerger tests (75% continuity, non-share consideration, loss carry-over, WDV cap): `reorganisations_amalgamation.md`; share vs asset sale on exit: `owner_manager_planning.md`.
- See also: Cost of inherited assets: `trusts_estates_inheritance.md` §1.5.
