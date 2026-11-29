---
scope: Excise duty on bank balances, air tickets and other items
tax_years: FY2025-26, FY2026-27
status: SRO 126/2026 [V]; slabs [S]
---
# Excise duty

## 1. Rules
- Excise and Salt Act 1944 schedule, amended annually by the Finance Act `[verify]`.
- Bank-balance excise (annual, per account, on the highest balance at any time in the calendar year): nil up to BDT 400,000 from 1 Jul 2026 (SRO 126/2026 `[V]`; BDT 300,000 from 2025, BDT 100,000 before); BDT 150 up to 5 lakh; BDT 500 up to 10 lakh; BDT 3,000 up to 50 lakh `[S: PwC]`; BDT 5,000 up to 1 crore; BDT 10,000 up to 2 crore; BDT 20,000 up to 5 crore `[S-press: Prothom Alo 23 Oct 2025]`; **BDT 50,000 above 5 crore** (Finance Act 2022 s.4, top rate raised from 40,000) `[V]`. Applies to savings, current, FDR, DPS and salary accounts; each account charged separately.
- **Air tickets** – Excises and Salt (Amendment) Act 2026 (Act 76 of 2026, 10 Apr 2026, deemed effective **9 Jan 2025**, replacing Ordinance 2 of 2025) `[V]`: First Schedule Part II E033.00 para (a) BDT 300 -> **700**, para (b) BDT 3,000 -> **4,000**. Resulting rates as reported: domestic **700**, SAARC **1,000**, other Asia **2,500**, Europe/America **4,000** `[S-press: Prothom Alo 14 Jan 2025 – route split]`. Earlier PwC figures (500/500/2,000/3,000) are pre-2025.
- **SRO 126-Law/2026/331-Excise** (7 Jun 2026, from 1 Jul 2026) `[V]`: amends exemption SRO 136-Law/2024/242-Excise for service code E032.00 (bank accounts) – exemption limit raised from **BDT 3 lakh to BDT 4 lakh**; in Islamic banking, where one or more Deal accounts are opened against a Loan account, excise is charged **once a year on the main Loan account only**.

## 2. Calculations
- `calc_excise.bank_balance_excise` (all slabs) and `air_ticket_excise` (2025 figures).

## 3. Planning
- Spread balances across accounts only if the excise basis is per account `[verify]`.

## 4. Traps
- Wrong FY exemption level.

## 5. Examples
- Balance 450,000 -> BDT 150.

## 6. Conflicts
- Resolved #29: Act 76 of 2026 confirms the January 2025 increase.

## 7. Sources
- PwC Finance Act 2026 Key Amendments; PwC WWTS Other taxes.
