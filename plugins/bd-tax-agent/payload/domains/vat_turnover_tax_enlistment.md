---
scope: VAT turnover tax regime and enlistment
tax_years: FY2026-27
status: updated 2026-11-06; FA 2026 amendments [V] (gazette 30 Jun 2026); base-Act section numbers from FA 2026 references [V]
---
# VAT turnover tax and enlistment

## 1. Rules
- **Turnover tax** – s.63(1) as substituted by FA 2026 `[V]`: the Government may fix sector-specific fixed turnover-tax amounts by area (up to BDT 2 lakh); until it does, enlisted (or enlistable) persons pay **4%** of turnover. Recovery powers extend to turnover tax, s.126(1) `[V]`.
- **Enlistment** – s.10 as substituted `[V]`: crossing the enlistment threshold (but not the registration threshold) in any 12 months -> apply on eVAT within 30 days; automatic enlistment certificate. Cancellation on stopping business, s.11(1) `[V]`.
- Thresholds: **BDT 30 lakh (enlistment) and BDT 50 lakh (registration)** – s.2(48) and s.2(57) as amended by the VAT & SD (Amendment) Act 2026 (Act 77 of 2026, 10 Apr 2026, deemed effective 9 Jan 2025, replacing Ordinance 1 of 2025) `[V]`; before 9 Jan 2025 BDT 50 lakh / 3 crore; the Bill's removal of the enlistment threshold was not enacted `[S]`. Return Mushak 9.2 `[S]`.
- Enlistment certificate or BIN needed for bank accounts, loans, trade licence renewal etc., s.4(3) (FA 2026) `[V]`.

## 2. Calculations
- `calc_vat.regime_for_turnover`, `turnover_tax_payable`, `compare_vat_vs_turnover`.

## 3. Planning
- A business at BDT 4.8 million turnover: compare 4% turnover tax with standard VAT given its input VAT.

## 4. Traps
- Turnover-tax payers cannot claim input credit `[verify]`.

## 5. Examples
- Turnover 4,000,000 -> turnover tax 160,000.

## 6. Conflicts
- #10.

## 7. Sources
- PwC WWTS Other taxes; Finance Act 2026.
