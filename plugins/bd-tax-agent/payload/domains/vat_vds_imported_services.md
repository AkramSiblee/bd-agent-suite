---
scope: VAT deduction at source (VDS), imported services reverse charge, VAT on rent
tax_years: FY2026-27
status: updated 2026-11-08; VDS Rules 2025 + SRO 140/2026 [V]
---
# VDS and imported services

## 1. Rules
- **Imported services** – s.20 as substituted by FA 2026 `[V]`: every service imported into Bangladesh is a taxable supply at **15%**, except First Schedule exempt services; value per s.32; the **recipient** pays (reverse charge). A person operating inside and outside Bangladesh is treated as separate persons: services received from the overseas part are imports. When a bank, FI or authorised FX dealer pays for an imported service, it deposits the VAT by treasury challan under the importer's circle and economic code and gives the importer a copy, which serves as the tax invoice; the importer may claim input tax on it if the service is an input (s.20(4)-(5), s.46) `[V]`.
- **VDS Rules 2025** (উৎসে মূল্য সংযোজন কর কর্তন ও আদায় বিধিমালা, ২০২৫), SRO 182-Law/2025/310-VAT (27 May 2025), in force 1 Jul 2025, repealing the 2021 Rules; amended by SRO 140-Law/2026/345-VAT (7 Jun 2026) from 1 Jul 2026 `[V]`:
  - **Withholding entity** (rule 2(1)(kha)): government ministries, divisions and offices; semi-government and autonomous bodies; state-owned enterprises; local authorities and councils; NGOs approved by the NGO Affairs Bureau or the Department of Social Services; banks, insurers and similar FIs; secondary-level-and-above educational institutions; **every limited company**; and any person or entity with **annual turnover above BDT 10 crore**.
  - **Rates by service code** (rule 3(1) table; deducted whether or not a 6.3 invoice exists): full table in `reference/vds_rates_2025.csv`. Mostly 15%. 10% for non-AC hotels, garages/workshops, construction firms and procurement providers; 5% for restaurants, ITES and petroleum transport; 7.5% furniture; 2% land developers and flats up to 1,600 sq ft (4.5% above; 2% re-registration). SRO 140/2026 adds S083.00 semiconductor assembly, testing and packaging at 15%.
  - **Procurement provider (jogandar)** (rule 4): anyone other than a registered manufacturer who supplies goods or services to a withholding entity under a tender, contract or work order (10%), except services with their own definition. From 1 Jul 2026 a trader supplying goods on Mushak 6.3 at 15% is **not** a procurement provider (SRO 140).
  - **No VDS** (rule 5): manufacturer's goods on 6.3 at 15%, a reduced rate or a specific rate; trader's goods on 6.3 at 15% with the last-year return-filing certificate; services not in the table supplied on 6.3; fuel, gas, WASA, electricity, telephone and mobile bills; First Schedule exempt and zero-rated supplies; advertising and broadcast programme suppliers with a 6.3 certified by the local VAT officer; furniture manufacturers showing 15% on a certified 6.3; EFD/SDC/PKI/POS receipts with the buyer's name and BIN; domestic medicine bought from traders; and, from 1 Jul 2026, any supply by a **registered startup** (SRO 140; SRO 147/2026 para 4).
  - **Imported services**: unregistered importer – the paying bank collects 15% (rule 3(2)); registered importer – deposits 15% by treasury challan before remittance, otherwise the bank deducts (rule 3(3)). From 1 Jul 2026 (new rule 3(3ka)) the registered importer shows the amount as output and input tax in that period's return and the challan amount at Part 9 note 58; no input tax where s.46 bars credit.
  - **Licences and permits** (rule 3(4)): government, autonomous and local authorities collect 15% on licence, registration and permit fees, and on revenue sharing, royalty, commission, charges or fees under them.
  - **Rent of space and premises** (rule 3(5)): to 30 Jun 2026 a registered tenant paid 15% by increasing adjustment and an unregistered tenant by e-challan; **from 1 Jul 2026 every tenant pays 15% on rent by e-challan or e-payment** and shows the proof in the treasury-deposit part of the return (SRO 140).
  - **Deposit and certificates** (rule 6): no payment or acceptance without a 6.3 invoice (except First Schedule supplies). A registered entity makes an increasing adjustment and issues Mushak 6.6 within 3 working days of filing the return; an unregistered entity deposits within 15 days of payment and issues 6.6 within 3 working days; on bills paid through the Accounts Officer, the Accounts Officer deducts. Keep copies 5 years.
  - **Supplier** (rule 7): decreasing adjustment in that period or within the next 6 tax periods; after that the claim lapses.
  - **Liability** (rule 8): entity and supplier are jointly and severally liable; action under Act s.85(1ka) and s.127 against the deductor, the deposit officer and the executive head. Branches deposit through the central registration; mixed supplies are split by component (rule 9).
- **VAT & SD Rules 2016, Authentic English Text (SRO 333-Law/2016/1-VAT, amended up to SRO 158-Law/2025/286-VAT, 27 May 2025), https://nbr.gov.bd/uploads/rules/Authentic_English_Text_VAT_Rules_2016.pdf** `[V]`:
  - VDS mechanics: a supplier to a withholding entity issues a tax invoice in Mushak 6.3 (rule 40(1)(f)(i)). Registered withholding entities/recipients account for the VAT withheld as an increasing adjustment in that period's return and issue the VDS certificate (Mushak 6.6) within 3 working days of filing the return – original to the VAT circle office, one copy to the supplier, one kept 5 years (rule 40(1)(f)(ii), from 1 Jul 2025). Unregistered withholding entities deposit within 15 days of paying and certify within 3 working days of deposit (rule 37, 40(1)(f)(iii)); where the Accounts Officer settles the bill, the Accounts Officer deducts and deposits and the entity certifies within 3 working days of being informed (rule 38). No 6.6 certificate if the supplier is unregistered or gave no 6.3 invoice (rule 40(1)(f)(vi)).
  - Supplier side: decreasing adjustment for VAT deducted at source in the return of the relevant tax period or within the following 6 tax periods (rule 39).

## 2. Calculations
- `calc_vat.vds_rate(code, condition, on_date)` and `calc_vat.vds_amount(value, code, ..., exclusion=)` read `reference/vds_rates_2025.csv`; `calc_vat.net_vat(..., vds_credit=...)` reduces net VAT by VDS credit.

## 3. Planning
- Reconcile VDS certificates monthly; claim credit in the return.

## 4. Traps
- Missing certificate = lost credit; the supplier's adjustment lapses after 6 tax periods.
- Turnover above BDT 10 crore makes any business a withholding entity.
- From 1 Jul 2026 registered tenants pay rent VAT by e-challan, not by return adjustment alone.
- Paying a supplier who gave no 6.3 invoice is barred (rule 6(1)).
- `vds_amount` cannot see the supplier's invoice: pass `exclusion=` (e.g. `trader_6_3_15pct`, `manufacturer_6_3`) when rule 5 applies, or it will over-deduct.

## 5. Examples
- Consultancy fee BDT 10,00,000 paid by a limited company: VDS 15% = BDT 1,50,000 (`vds_amount`).

## 6. Conflicts
- None logged.

## 7. Sources
- SRO 182-Law/2025/310-VAT, https://nbr.gov.bd/uploads/sros/VATSRO-1822.pdf `[V]`; SRO 140-Law/2026/345-VAT, https://nbr.gov.bd/uploads/sros/VAT_SRO-140.pdf `[V]`; SRO 147-Law/2026/352-VAT `[V]`; NBR VAT Rules page; PwC summary.
