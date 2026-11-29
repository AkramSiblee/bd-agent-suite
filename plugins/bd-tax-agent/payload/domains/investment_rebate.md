---
scope: General tax rebate for investments and expenditure (s.78, Sixth Schedule Part 3); employer rebate for inclusive hiring
tax_years: AY 2023-24 onward; FA 2026 formula from AY 2026-27
status: updated 2026-11-06; [V] from ITA text and FA 2026 gazette
---
# Investment rebate

## 1. Rules
- **Section 78** (general tax rebate for certain investments and expenditure) `[V]`: a resident individual or a non-resident Bangladeshi gets a rebate from tax on total income, subject to Sixth Schedule Part 3.
- **Formula after FA 2026** (FA 2026 s.61 amending s.78(b) and (c)) `[V]`: rebate = lowest of
  - 3% x A, where A = total income excluding tax-exempt income, reduced-rate income and minimum-tax income;
  - 10% x B, where B = eligible investment and expenditure in the income year (Sixth Sch. Part 3);
  - BDT 750,000.
- Before FA 2026 (AY 2023-24 to 2025-26): 3% / 15% / BDT 1,000,000 `[V: English text, FA 2024]`.
- **Eligible items**: Sixth Schedule Part 3 (includes government securities up to BDT 5 lakh, approved funds, PF contributions, life insurance premium, etc.) `[V list exists; read the full list before advising]`. FA 2026 changed para 7(kha) from "not exceeding BDT 5 lakh" to "new investment", and added a proviso to para 7(gha): if an investment is encashed before its full term, the rebate taken is payable as additional tax in that year `[V]`.
- Rebate cannot exceed tax payable (implicit) `[verify wording]`.
- **Employer rebate for inclusive hiring** (Finance Act 2026 Sch. 2 Part 4, from the tax year starting 1 Jul 2026) `[V]`: an employer whose workforce is at least 10% persons with disabilities, or has more than 25 such employees, gets a rebate of the lower of 5% of tax payable or 75% of salary paid to them; the same rule applies separately to third-gender employees.
- **Sixth Schedule Part 3 – eligible investments and expenditure (ITA English text, FA 2024; later changes noted)** `[V]`:
  - Applies to resident individuals and non-resident Bangladeshi individuals (para 1).
  - (1) life insurance/deferred annuity premiums on self, spouse or minor child – premium counted up to 10% of the sum assured; (2) HUF life insurance; (3) Government salary deductions for deferred annuity/family provision – up to one-fifth of salary; (4) contributions to Provident Fund Act 1925 funds; (5) employee and employer contributions to a recognised PF (within Second Schedule Part 3 limits); (6) contributions to an approved superannuation fund.
  - (7) investments in the year: (a) Government securities up to BDT 5 lakh (FA 2026: 'new investment' wording replaces the cap in (kha) – read para 7 as amended); (b) unit certificates/mutual fund/ETF/joint investment scheme units up to BDT 5 lakh; (c) deposit pension schemes up to BDT 1.2 lakh; (d) Universal Pension Scheme contributions. Early encashment claws back the rebate (FA 2026).
  - (8) securities listed on a stock exchange (Act 89: 'new' securities only); (9) donations to Board-approved charitable hospitals outside city corporations (established 1 year+); (10) donations to Board-approved organisations for persons with intellectual disability; (11) Zakat to the Zakat Fund / funds under the Zakat Fund Management Act 2023; (12) Board-approved benevolent fund or group insurance premiums for dependants (Act 89: approval by the Board); (13) donations to Government-approved philanthropic or educational institutions; (14) donations to national liberation-war memorial institutions.
- **Donation rebate list** – SRO 213-Law/Income Tax-4/2026 (8 Jun 2026), 1 Jul 2026 to 30 Jun 2030 `[V]`: under Sixth Schedule Part 3 para 2(13), donations by individuals to these are rebate-eligible: ASHIC Foundation for Childhood Cancer; Bangladesh Cancer Aid Trust (BANCAT); Al-Markazul Islami; Disabled Child Foundation; Sherpur Diabetic Samity; Mawna Diabetic Association; Bangladesh Thalassaemia Samity; Autism Welfare Foundation; BRAC; Ramakrishna Math and Mission, Dhaka; Chattogram Maa-O-Shishu Hospital.

## 2. Calculations
- `calc_pit.investment_rebate(ay, taxable_income, eligible_investment, gross_tax)` uses 3% / 10% / 750,000 for AY 2026-27 onward. Tested: TI 1,000,000, investment 200,000 -> rebate 20,000.

## 3. Planning
- The binding limit is usually 3% of income: investment above (3% x A) / 10% = 30% of income earns nothing extra. Example: income 2,000,000 -> 3% cap 60,000 -> invest 600,000 at most.
- Hold eligible investments to term: early encashment claws the rebate back (FA 2026).
- Pair with filing in 1 Jul-30 Sep (5% filing rebate, max 25,000).

## 4. Traps
- Using the old 15% / BDT 1m formula for AY 2026-27 onward.
- Counting exempt or reduced-rate income in "A".
- Encashing a savings instrument early.

## 5. Examples
- `scenarios/sc01_salaried_individual_ay2026_27.md`.

## 6. Conflicts
- `conflicts_to_confirm.md` #20: resolved by FA 2026 s.61 `[V]`.

## 7. Sources
- Income Tax Act 2023 s.78 and Sixth Schedule Part 3 (Authentic English Text) `[V]`; Finance Act 2026 ss.61, 157 and Sch. 2 Part 4 `[V]`.
