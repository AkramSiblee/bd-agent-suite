---
scope: VAT and SD Act 2012 core: rates, registration, input tax credit, returns, records
tax_years: FY2026-27 (from 1 Jul 2026)
status: updated 2026-11-08; SRO 125/2026 Rules amendments [V]
---
# VAT core

## 1. Rules
- **Restaurants and hotels** – VAT 5% for ordinary restaurants: the January 2025 rise to 15% was reversed after protests and reports in June 2026 still give 5%, with **catering at 15%** `[S-press: Dhaka Tribune 20 Jun 2026; Observer Jun 2026]`; the VDS Rules 2025 table (restaurants 5%, excluding 3-star-plus hotel restaurants and restaurants/hotels with a bar) is consistent `[V-indirect]`. Supplementary duty 30% applies only to bills where liquor is served or a floor show is held (Act 77 of 2026) `[V]`. After the January 2025 rise, NBR announced (16-17 Jan 2025): restaurants back to **5%**, sweetmeat shops **10%** (15% under the ordinance; 7.5% before), **non-AC hotels 10%** (15%; 7.5% before) `[S-press: bdnews24 16 Jan 2025, Prothom Alo 17 Jan 2025]`. The implementing order is not on NBR's VAT SRO list (Jan-Feb 2025 entries checked 8 Nov 2026) – instrument number `[verify]`. AC hotels and bar restaurants: no current rate confirmed `[verify]`.
- **Trader stage**: `calc_vat.trader_stage_vat(sales, goods)` – 7.5% general, 3% medicines, 2% fuels (Third Schedule para 3, Act 77) `[V]`.
- **Law**: Value Added Tax and Supplementary Duty Act 2012 (Act 47 of 2012) and VAT & SD Rules 2016; authentic English text SRO 440-Law/2025/326-Mushak (13 Nov 2025) `[V-portal; not yet read]`. FA 2026 Chapter 2 (ss.2-22) amendments from 1 Jul 2026 `[V]`.
- **Rate**: standard 15% `[S]` (s.20 sets 15% for imported services `[V]`); reduced and fixed rates in the Third Schedule (see `vat_exemptions_schedules.md`).
- **Tax period** = one calendar month, s.2(30) as substituted by FA 2026 `[V]`.
- **Registration and enlistment**: registration above BDT 5 million turnover; enlistment (turnover tax) band BDT 3-5 million `[S]`. Anyone crossing the enlistment threshold in any 12 months applies on eVAT within 30 days and is enlisted automatically, s.10 as substituted `[V]`.
- **BIN/enlistment proof mandatory** (s.4(3), FA 2026) `[V]` to open/operate current or STD accounts, take bank/NBFI loans, renew trade licences, open MFS merchant accounts, join/renew trade-body membership, get electricity/gas connections, and register business vehicles with BRTA.
- **Input tax**, s.46 (FA 2026 changes) `[V]`: "labour" removed from the negative list (s.2(18ka)); input credit on imported-services treasury challans; excess input on supplies below input cost treated specially (s.46(1)(ga) new); proportionate credit for mixed supplies `[S]`.
- **Value addition on exempt-stage goods** (s.32(6), FA 2026) `[V]`: if goods were exempt at the local production stage, later suppliers pay 15% only on actual value addition, with prior purchase invoices and a declaration.
- **Returns**, s.64 as substituted by FA 2026 `[V]`: quarterly by default, within 15 days after the end of every three tax periods (Government/semi-government/autonomous bodies, banks, insurers and nil-return filers: 20 days); a taxpayer may instead file for each month on any day of the next month; holiday -> next working day; Board may extend without interest/penalty; SD is reported in the VAT return; Board may make e-returns mandatory. Forms: Mushak 9.1 (return), 9.1.1, 4.3, 4.3.1, 2.1, 2.3, 6.3 `[S]`.
- **Records**: ERP or Board-approved VAT software records are valid evidence and may be produced electronically, s.107(2ka) `[V]`.
- **Audit**, s.90(6) (FA 2026) `[V]`: documents within 2 months of the audit notice; audit completed within 1 year; 1-month extension possible, then best-judgment assessment.
- **Penalties**, s.85 table (FA 2026) `[V]`: wrongful increasing/decreasing adjustments 30-50%; tobacco without/with fake stamps or banderols, or stocks outside registered premises: equal to evaded tax up to double; tampering with or sharing data through NBR-approved VAT software: provider and user each liable for evaded tax up to double.
- **Appeals** (FA 2026) `[V]`: first appeal deposit 1% (was 10%), s.121(2); second appeal (non-VAT-officer appellant) 1% of the demand excluding penalty, s.122(2); High Court 2% (was 10%), s.124(4).
- **Arrears settlement** – new s.137ka `[V]`: VAT Act 1991 dues, and 2012 Act dues from before 1 Jul 2022, paid within 6 months from 1 Jul 2026 carry simple interest at 2% a month capped at 24 months.
- Gold/silver/jewellery shops pay fixed VAT per bhori (Third Schedule) – see `vat_exemptions_schedules.md`.
- **VAT & SD Rules 2016, Authentic English Text (SRO 333-Law/2016/1-VAT, amended up to SRO 158-Law/2025/286-VAT, 27 May 2025), https://nbr.gov.bd/uploads/rules/Authentic_English_Text_VAT_Rules_2016.pdf** `[V]`:
  - Threshold test (rule 3): registration/enlistment thresholds are judged on all economic activities of the person together.
  - Advance tax (AT) paid at import is reclaimed by decreasing adjustment in the return for the period in Act s.31(3), or by refund application (rule 19).
  - Returns: Mushak 9.1 (VAT) and 9.2 (turnover tax) (rule 47); late return with Commissioner approval (Mushak 9.3, apply within 7 days after the period; deemed approved if no reply in 7 days): no s.85(1)(f) fine, but s.127 interest; otherwise fine plus interest (rule 48). Amended returns rule 49; refunds Mushak 9.4 (rule 52); tourist VAT refund rule 56.
  - Records rule 40: tax invoice 6.3, credit/debit notes 6.7/6.8, purchase/sales registers; ADR honorarium and procedure rules 99-107.
- **VAT & SD Rules 2016 amended by SRO 125-Law/2026/330-VAT (7 Jun 2026), from 1 Jul 2026** `[V]`:
  - Rule 3: whether the registration threshold is crossed is judged on the person's **whole economic activity**.
  - Rule 4: apply within **15 days** of the need arising (Mushak 2.1 resident, 2.2 non-resident) through eVAT, a service centre or a Board fair. A valid eVAT application gets the BIN certificate (Mushak 2.3) **instantly by email** and is effective from issue; the revenue officer then checks on site. If irregularities are found: show-cause notice, then the registration can be suspended or limited after a hearing; if not decided before the next return due date, the suspension lapses automatically. Importers/exporters not required to register can get a temporary BIN via the customs system.
  - Rule 5: turnover-tax enlistment by the same instant eVAT process (Mushak 2.1 → 2.3).
  - Rule 7: the divisional officer can register or enlist a person on his own initiative, effective from the date the obligation arose, with tax and arrears payable from then.
  - Rule 8: cancellation (Mushak 2.4) if activity never starts, stops, becomes exempt, or turnover stays below the registration threshold for 2 years in a row (then converted to turnover-tax enlistment if above the enlistment threshold); show-cause replies within 15 working days; final return within 15 days of suspension; cancellation within 15 days of the final return. Dues and offences found later are still pursued.
  - Rule 12: report changes (details, business lines, bank accounts, branches) within **15 days**.
  - Rule 21: input-output coefficient (Mushak 4.3) filed after production/before supply via eVAT; new Mushak 4.3.1 price declaration for s.32(6) traders before first supply; service providers and 100% exporters (for export goods) exempt.
  - Rule 40: Mushak 6.3 may be electronic or hard copy; mobile-banking online notifications/statements count as invoices.
  - Rule 47: returns – manufacturers and service providers **Mushak 9.1**; **registered traders new Mushak 9.1.1**; enlisted persons Mushak 9.2 (turnover tax).
  - Rule 57: refund powers also given to Directors General; rule 99: ADR applications for cases pending before the Commissioner (Appeals), Tribunal or Supreme Court on Mushak 17.1 in 3 copies; rule 111(uma): figure 5,000 → 1,000 `[verify what it governs]`.

## 2. Calculations
- `calc_vat.net_vat`, `proportionate_itc`, `regime_for_turnover`, `compare_vat_vs_turnover`.

## 3. Planning
- Registration vs turnover-tax election near the BDT 3-5 million band.
- Maintain the e-VAT account (https://vat.gov.bd) and sales data controllers where required `[verify]`.

## 4. Traps
- The Bill's monthly one-third advance deposit and enlistment removal were NOT enacted.
- Mixed supplies: apportion input VAT.

## 5. Examples
- Taxable sales 1,000,000, exempt 250,000, input VAT 100,000: output 150,000, ITC 80,000, net 70,000 (`scenarios/sc06_vat_mixed_supplies.md`).

## 6. Conflicts
- #9, #10, #15.

## 7. Sources
- NBR VAT Acts and Rules pages; PwC Key Amendments; NBR VAT Instruction 2026-27 (PDF).
- See also: Return due dates with the holiday shift: `calc_keydates.vat_return_due`.
