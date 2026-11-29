---
scope: Income from business or profession, allowable and inadmissible deductions, bank-transfer rules, related-party interest, deemed income, accounts and audit
tax_years: AY 2023-24 onward; FA 2026 changes from 1 Jul 2026
status: updated 2026-11-06; [V] from ITA English text (current to FA 2024) and FA 2026 gazette
---
# Business or profession: income and deductions

## 1. Rules
- **Head**: income from business, now "business or profession" throughout (FA 2026), s.45; special areas of business income s.46; special business computations s.47 (Fourth Schedule insurance, Fifth Schedule petroleum); speculation business separate, s.48 `[V]`. Services rendered by a business/professional body to non-members are business income, s.45(kha) (FA 2026) `[V]`.
- **Deductions**: general s.49, special s.50, bad debts s.51 (approval), interest s.52-53, general conditions s.54, inadmissible s.55, special business income s.56 `[V]`.
- **Inadmissible (s.55)** – key items, English text with FA 2026 changes `[V]`:
  - Partner salary/interest/commission paid by a firm or AOP (b); commission/discount to a shareholder director (c).
  - Perquisites above **BDT 25 lakh** per employee (d) (10 lakh in the FA 2024 text; 25 lakh after FA 2026 s.48(ga)); wage-board perquisites excepted.
  - Royalty/technical/licence fees above 10% of net profit (e); head-office/intra-group charges of a non-Bangladeshi company above 10% of net profit (f); overseas travel above 0.5% of turnover (g) (with exceptions).
  - Entertainment: amount above the lower of 4% of business income before entertainment, or the claim (h, substituted by FA 2026).
  - Free samples (i): pharmaceutical (FA 2026): 2% of turnover up to 10 crore, 1.5% 10-20 crore, 1% above 20 crore, or the claim, lower; food/cosmetics/toiletries 1% / 0.5% / 0.25% and others 0.5% / 0.25% / 0.1% by the 5 crore / 10 crore bands (FA 2024 text).
  - Promotional expense other than advertising above **1%** of turnover (j) (0.5% before FA 2026).
  - Payments of salary (k) or rent (l) other than by bank transfer; raw-material purchases above BDT 5 lakh (m) or any other payment above BDT 50,000 (n) other than by bank transfer.
  - Payments to persons who must show PSR but did not (o); capital/personal expenditure (p); unidentified liabilities (q); non-business expenses (r); IFRS 16 right-of-use depreciation/interest (rent actually paid is allowed) (s); impairment loss (t); contributions to unapproved funds (u); unsupported expenses where accounts are not kept as prescribed (v).
  - FA 2026: clause (a) (non-compliance with Part 7 TDS) deleted from s.55 and moved to s.56: see next point. s.55 now applies notwithstanding ss.49-54.
- **TDS failures** – s.56 as substituted by FA 2026 `[V]`: if Part 7 withholding was not complied with, the payer pays the shortfall **plus 50% additional tax** (or the shortfall + 50% after s.143 action) instead of losing the deduction; s.55 inadmissible amounts are taxed as business income. s.56ka (new): same rule for capital assets acquired without TDS.
- **Unpaid interest**: interest/profit claimed as an expense but unpaid by the end of the 3rd year after the year of claim is income in the following year; deductible again when paid, s.46(6ka) (FA 2026) `[V]`.
- **Related-party loans** (FA 2026) `[V]`: interest received from an associate enterprise below 12% a year (lender not a bank/FC/leasing company) – the shortfall to 12% is deemed business income, s.46(11ka); interest paid by a resident (not bank/FC/leasing) on loans from an associate is deductible, s.53 as substituted; interest on borrowed funds lent on to associates is deductible subject to s.46(11ka), s.52(2) proviso. Associate enterprise: s.2(86ka) – see `transfer_pricing_thin_cap.md`.
- **Accounts and audit** – s.73 as substituted by FA 2026 `[V]`: audited financial statements (by a registered chartered accountant) required for all companies and for firms/AOP/HUF/AJP with turnover over BDT 10 crore or capital over BDT 5 crore and long-term contract income; an income computation sheet prepared and certified by a CA, CMA or income tax practitioner for all firms/AOP/HUF/AJP, gold/jewellery dealers and manufacturers/importers/distributors selling to retailers; developers follow IFRS 15. Records kept 6 years, s.72ka `[V]`. Method of accounting s.72; long-term contracts s.74 (accrual); incomplete accounts s.75 `[V]`.
- **Loss set-off/carry-forward**: s.70 – business losses carried forward 6 years; no set-off of losses from exempt, reduced-rate or final-tax sources; no inheritance of a predecessor's losses except on death or an Eighth Schedule Part 1 reorganisation (FA 2026) `[V]`. Unabsorbed depreciation: s.71 `[V heading]`.
- Deemed income from unexplained credits, loans and investments: s.67 (other sources) – see `capital_gains.md` / `returns_tin_psr_deadlines.md`.
- **FY 2025-26 regime – Finance (FY2025-26) Act 2026 (Act 89 of 2026, 10 Apr 2026; replaced the Finance Ordinance 2025, Ord. 28 of 2025), bdlaws act-print-1718** `[V]`:
  - s.55(c): commission/discount to sponsor, director or placement shareholders inadmissible; s.55(d) perquisite limit 10 -> 20 lakh (FA 2026 then 25 lakh); s.55(e) royalty/technical fees limited to the lower of 6% of turnover or 15% of net profit (was 10% of net profit); s.55(da) substituted: if more than 50% of total payments (other than salary, rent and raw materials) are made outside banking channels, 25% of the non-bank amount is disallowed; s.55(dha) omitted; s.55(na) PSR list items updated.
  - s.51(2)(ka): bad debts written off per IAS/IFRS and banking rules. s.46(10): capital shortfall shown within 5 years after a self-assessed return = business income. s.67(11): non-individuals receiving advances/loans/deposits other than by crossed cheque or bank transfer – deemed income.
  - s.72(4): IFRS for SMEs recognised. s.73 (Act 89 version, later replaced by FA 2026): audited statements for all non-individuals except firms/trusts/AOPs/foundations/societies/cooperatives with gross receipts up to BDT 5 crore and primary-only schools.
  - s.76 substituted: exemptions only by Government gazette notification; exemptions under other laws ineffective unless notified; no retrospective exemptions; no exemption without a return; no repeat exemption for the same source (incl. after mergers/demergers); s.55 inadmissibles taxed under s.56 even for exempt sources.

## 2. Calculations
- `calc_corporate.company_tax` takes taxable income as given; the add-backs/deductions are entered in the intake of `calc_company_annual.py`.
- Entertainment cap = min(4% x business income before entertainment, claimed). Promotion cap = 1% x turnover.

## 3. Planning
- Bank-transfer discipline protects deductions (s.55(k)-(n)) and the 2.5-point company-rate reduction (which needs ALL transactions by bank transfer – `corporate_tax_rates.md`).
- Price intra-group loans at 12% or more, or accept deemed income.
- Pay accrued interest within 3 years of the claim year.
- A TDS failure now costs 150% of the shortfall rather than the whole deduction: still fix withholding before year end.

## 4. Traps
- Using the FA 2024 figures (perquisite 10 lakh, promotion 0.5%, entertainment 4%/2% bands).
- Paying partners a "salary" and deducting it (s.55(b)).
- Cash payments above BDT 50,000 or raw materials above BDT 5 lakh.
- IFRS 16 depreciation/interest claims (add back; deduct rent paid).

## 5. Examples
- Business income before entertainment 20,000,000; entertainment claimed 1,000,000 -> cap 800,000 (4%); add back 200,000.
- Turnover 300,000,000; promotional (non-advertising) 4,000,000 -> cap 3,000,000 (1%); add back 1,000,000.

## 6. Conflicts
- FA 2025 ordinance values between the FA 2024 text and FA 2026 (e.g. perquisite 20 lakh) are inferred from the FA 2026 amending words `[verify in Ordinance 28 of 2025]`.

## 7. Sources
- Income Tax Act 2023 ss.45-56, 67, 70-75 (Authentic English Text) `[V]`; Finance Act 2026 ss.41-50, 56, 58-59 `[V]`.
- See also: Partner remuneration (s.55(b)) and the s.73 audit test for firms: `partnership_firm_aop_taxation.md`.
