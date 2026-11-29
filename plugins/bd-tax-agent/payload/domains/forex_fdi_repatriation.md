---
scope: Foreign exchange, FDI, dividend repatriation, remittance, interaction with tax
tax_years: 2026
status: updated 2026-11-08; tax provisions [V]; Bangladesh Bank FEID circulars 01, 02, 04 of 2026 and FEPD-2 Circular 09/2026 [V]; GFET-2018 base text [S]
---
# Foreign exchange, FDI and repatriation

## 1. Rules
- **Law**: Foreign Exchange Regulation Act 1947; Bangladesh Bank Guidelines for Foreign Exchange Transactions (GFET-2018, Vols 1-2) as modified by circulars `[S]`. FEPD Circular No. 37 (30 Sep 2025) consolidated the rules on outward remittances for current-account items other than imports and transport, stating that GFET-2018 and later circulars stand repealed for those matters (monthly reporting in GFET Vol-2 excepted) `[S: circular text seen via secondary host; confirm on bb.org.bd]`.
- **Investment and repatriation**: non-resident portfolio and direct investors hold proceeds in a Non-resident Investor's Taka Account (NITA); dividends, interest and sale proceeds are repatriated through NITA by AD banks `[S: Bangladesh Bank FEID portal]`. FEID circular of 20 May 2026 amended GFET Chapter 14 para 24(v): share-sale proceeds may be repatriated from NITA only after capital gains tax is withheld `[S-press/secondary; verify]`. FEID Circular No. 04 (3 Nov 2026) on repatriation `[V per Phase 1]`.
- **Tax interplay** `[V]`: dividends to non-residents – withholding 20% (company/fund/trust) or 25% (others) under Withholding Tax Rules 2026 rule 5, subject to treaty caps (`nonresident_payments_treaties.md`); share transfers by non-residents cannot be registered until capital gains tax is paid (ITA s.119(4)); DTAAs prevail over the Act (s.244(5)).
- **Payments for foreign services**: 15% VAT reverse charge collected by the bank at remittance (VAT Act s.20, FA 2026) `[V]` plus s.119 income tax withholding `[V]`; tuition fees verified by an AD bank under GFET are outside s.119 withholding (rule 5(3)) `[V]`.
- Inward remittance service fee withholding 5% from 1 Jul 2026 (s.124) `[V]`.
- **Bangladesh Bank circulars read 8 Nov 2026** (GFET-2018 Vol. 1 still the base text – the 2026 circulars amend and refer to it) `[V]`:
  - **FEID Circular 01, 8 Mar 2026 – master circular on transfer of shares of unlisted (private/public) companies to and from non-residents and repatriation of sale proceeds**: transfers at **fair value**; no valuation report needed if the deal value is ≤ BDT 1 crore (buyer and seller sign a statement justifying the price) or does not exceed NAV per the latest audited accounts (with DVC, NAV signed by the company and countersigned by its auditor); otherwise an independent valuer using the prescribed methods (DCF with WACC/terminal value, P/E of peers, NAV – worked examples in the annex). Non-residents pay **capital gains tax and stamp duty** under existing law with funds brought in through banks – **the target company may not pay any of it**. Fair-value sale proceeds may be remitted or credited **net of tax** to the shareholder's FCY account. Documents for Bangladesh Bank approval include the income tax computation filed with NBR, a **tax clearance certificate**, CIB report and board resolution. Transfers from non-residents to residents above the AD's delegated limits need Bangladesh Bank approval.
  - **FEID 01/2026 compared with the 2018/2020 circulars** (Invest Bangladesh summary) `[V-office]`:
    - AD banks now handle most cases without Bangladesh Bank approval;
    - no valuation up to BDT 1 crore (joint declaration);
    - AD banks process deals up to **BDT 100 crore** with an independent valuation (DCF, P/E or NAV), and directly where the price does not exceed NAV in the audited accounts;
    - **timelines**: share transfer within **45 days** and repatriation within **5 working days** of complete documents;
    - AD banks set up internal review committees and report post facto to Bangladesh Bank within **14 days**.
    - `calc_fdi.share_transfer_route()`.
  - **FEID Circular 02, 20 May 2026 – NITA sale proceeds**: GFET Vol.1 ch.14 para 24(v) substituted – sale proceeds of shares/securities bought through a NITA are credited **directly** to the NITA; the AD deducts/withholds tax on any capital gain **before repatriation** (previously tax had to be withheld, with an auditor's certificate, before crediting the NITA). Effective immediately.
  - **FEID Circular 04, 3 Nov 2026 – preference shares for non-residents**: issued only against foreign currency remitted through banks, at par (no valuation unless convertible – then FEID 01 fair value sets the ratio); no Bangladesh Bank approval if the dividend rate is ≤ **5% of face value** (otherwise apply through the AD); AD reports issuance within 14 days; dividends and redemption proceeds remitted by the AD **without prior approval**, subject to **deduction and payment of applicable taxes**, through the same AD and to the country the investment came from; redemption instalments reported post facto within 30 days; the AD keeps the **auditor's certificate on TDS** and the amount eligible for repatriation, and any **NBR document for DTAA benefits** (the s.119(2) certificate); fully convertible and irredeemable preference shares are equity. Effective immediately.
  - **FEPD-2 Circular 09, 29 Oct 2026 – consolidated circular on foreign exchange management and operations** (hedging, FX accounts, AD operations): transactions must include deduction and payment of applicable tax/VAT; no separate tax rate in it.
  - Tax link: AD banks withhold under ITA s.119/s.117 before remitting; treaty rates need the Board certificate (`nonresident_payments_treaties.md`, `reference/dtaa_list_and_rates.md`).

## 2. Calculations
- None.

## 3. Planning
- **Entry and remittance rules**: offices, work permits, foreign loans, and the 6% royalty/technical-fee cap are in `investment_entry_fdi.md`.
- Tax clearance and withholding before repatriation; treaty relief certificate.

## 4. Traps
- Circulars replace each other quickly.

## 5. Examples
- Pending.

## 6. Conflicts
- None.

## 7. Sources
- Bangladesh Bank FEID Circulars 01 (8 Mar 2026), 02 (20 May 2026), 04 (3 Nov 2026); FEPD-2 Circular 09 (29 Oct 2026), bb.org.bd/mediaroom/circulars `[V]`.
