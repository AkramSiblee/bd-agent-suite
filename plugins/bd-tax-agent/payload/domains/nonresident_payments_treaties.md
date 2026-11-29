---
scope: Payments to non-residents, withholding, DTAA relief, digital permanent establishment
tax_years: AY 2026-27
status: updated 2026-11-06; section numbers [V] (ITA English text, current to FA 2024) with FA 2026 amendments [V]
---
# Non-resident payments and treaties

## 1. Rules
- **Withholding on payments to non-residents** – ITA s.119 `[V]`: the payer deducts tax at the specified rate, **not exceeding 30%**, on any payment taxable in the non-resident's hands (item rates: Withholding Tax Rules 2026 rule 5 `[V]`, below). The Board may certify, within 30 days of an application with documents, that no tax or a reduced rate applies under a tax treaty or otherwise (s.119(2)). Not applicable to arbitration fees, Hajj remittances, priority-pass payments (s.119(6)).
- **Final tax**: FA 2026 substituted s.119(3): tax deducted from a non-resident with **no PE** in Bangladesh is the payee's final tax, not adjustable (FA 2024 text: "minimum tax") `[V]`. PE and residence of a foreign resident are decided by the DTAA; for non-treaty countries by the Act (s.119(3) Explanation) `[V]`.
- **Capital gains on shares**: the person registering a share transfer for a non-resident must not do so until tax on the gain is paid, s.119(4) `[V]`.
- **Digital PE** (significant digital presence): a non-resident with 100,000 or more Bangladeshi digital/online customers or subscribers has a PE, ITA s.2(92)(da) (FA 2026) `[V]`.
- Non-resident individuals (other than NRBs): 30% flat on income; companies (incl. branches/liaison offices – "company" after FA 2026): company rates `[V]`.
- **DTAA list**: 43 agreements on the NBR page (27/04/2026) `[V]`; rates for key partners in `reference/dtaa_list_and_rates.md` (Netherlands, Hong Kong, UAE, Singapore, Canada, Sri Lanka read from text; others flagged). Treaty power: ITA s.244 `[V]`.
- Imported services: 15% VAT reverse charge (VAT Act s.20, FA 2026) – `vat_vds_imported_services.md` `[V]`. Digital suppliers: `vat_ecommerce_digital.md`.
- **FY 2025-26 regime – Finance (FY2025-26) Act 2026 (Act 89 of 2026, 10 Apr 2026; replaced the Finance Ordinance 2025, Ord. 28 of 2025), bdlaws act-print-1718** `[V]`:
  - s.244(5) NEW: a DTAA prevails over anything else in the Act. s.119(6) carve-out (arbitration fees, Hajj, priority pass) omitted.
- **Withholding Tax Rules 2026 (SRO 210-Law/Income Tax-1/2026, 8 Jun 2026, in force 1 Jul 2026)** `[V]`:
  - Rule 5 rates (s.119): consultancy, professional and technical services 20% (individual) / 10% (others); pre-shipment inspection 20%; design 15%; certification/rating 15%; satellite/airtime/broadcast 20%; legal 20%; management/event 20%; commission 15%; royalty/licence/intangibles 20%; interest 10%; advertisement broadcasting 15%; ad making/digital marketing 10%; shipping/air transport 6%; contracts and supplies 6%; capital gains 15%; insurance premium 5%; equipment rental 7.5%; dividends 20% (company/fund/trust) or 25% (others); artists/sportspersons 30%; salary 30%; petroleum exploration/drilling 5.25%; surveys 15%; bandwidth 10%; courier 10%; any other payment 20%.
  - No deduction (rule 5(3)): payments to foreign government authorities; subscriptions to recognised professional bodies; liaison/branch office expenses; AD-verified tuition fees; international marketing and product development expenses; security deposits; arbitration fees; Hajj; priority pass.
  - Treaty relief: Board certificate within 30 days of a complete application (rule 5(2)); then deduct at nil or the treaty rate.

- Calculator: `calc_withholding.nonresident_rate(domestic_item, country, income, on, qualifying, payee_is_bank, has_board_certificate)` – lower of domestic and treaty cap, only with the s.119(2) certificate; caps in `reference/dtaa_rates.csv`.
- Treaty caps for all main partners, including Japan, Korea, Malaysia, Indonesia, Italy, Belgium and Denmark (read 8 Nov 2026): `reference/dtaa_list_and_rates.md` `[V]`.

## 2. Calculations
- None. Add `treaty_rates.csv` after the treaty texts are read.

## 3. Planning
- Treaty vs domestic rate comparison per payment type; obtain the certificate before payment.

## 4. Traps
- Signed-not-in-force treaties.
- Applying a treaty without the certificate.

## 5. Examples
- Pending.

## 6. Conflicts
- #13, #18.

## 7. Sources
- NBR DTAA page; BOI treaties page; Finance Act 2026; PwC summary.
