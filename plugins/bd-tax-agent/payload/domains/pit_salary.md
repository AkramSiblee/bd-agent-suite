---
scope: Income from employment (salary), perquisites, valuation of benefits, exempt portion, TDS on salary
tax_years: AY 2023-24 onward; FA 2026 changes for AY 2026-27 onward
status: updated 2026-11-06; sections [V] (ITA English text current to FA 2024 + FA 2026 gazette)
---
# Salary (income from employment)

## 1. Rules
- **Head of income**: income from employment, s.32 (heads of income listed in s.30) `[V]`. Includes monetary receipts, salaries and benefits; employee share scheme income (valued under s.34); untaxed arrear salary; amounts from past or future employers, s.32(1) `[V]`.
- **"Salary"** (s.32 Explanation (a)) covers pay, wages, allowances, leave allowance, leave encashment, bonus, fees, commission, overtime, advance salary, gratuity, annuity, pension, perquisites, and profit in lieu of salary (termination compensation, employer PF contributions beyond the employee's own, FMV of benefits on joining or contract changes) `[V]`.
- **Perquisite** = any payment or benefit (incl. incentive bonus) other than basic salary, arrears, advance salary, festival allowance, leave encashment, overtime, and contributions to recognised PF / approved pension, gratuity or superannuation funds `[V]`.
- **Not employment income**, s.32(2) as amended by FA 2026 `[V]`: medical costs for heart, kidney, eye, liver and cancer operations of a non-shareholder-director employee; conveyance/travel/daily allowance wholly spent on duties; and (FA 2026, s.32(2)(ga)) **group insurance premium paid by a company for employees and medical reimbursements under the group policy**. Group insurance receipts by employees are also exempt (Sixth Sch. Part 1 para 37, FA 2026) `[V]`.
- **Valuation of benefits**, s.33 `[V]`: rent-free accommodation = annual cost (reduced-rent: the difference); **car provided (Act 89 s.41, from FY 2025-26): BDT 15,000 a month up to 1,500 cc; 20,000 for 1,500-2,000 cc; 30,000 for 2,000-2,500 cc; 50,000 above 2,500 cc** (FA 2024 text: 10,000 / 25,000); other benefits at monetary or fair market value.
- **Exempt portion**: one-third of income from employment or **BDT 500,000**, whichever is less – Sixth Schedule Part 1 para 27 as amended by Act 89 of 2026 s.135(ka)(7) (was 450,000 in the FA 2024 text); FA 2026 did not change it `[V]`.
- **Employer side**: perquisites paid to an employee above the s.55 limit are inadmissible for the employer; FA 2026 changed the s.55(gha) figure from 20 to 25 (lakh, i.e. BDT 2.5 million) `[V figure; check unit in Bangla text]`.
- **TDS**: employer deducts at source under s.86 at the average rate on estimated income `[V heading]`; Members of Parliament honorarium s.87 `[V]`. TDS Rules: Tax Deducted at Source Rules 2026 issued with the FA 2026 `[S]`.
- Recognised PF, gratuity, superannuation and pension funds: Second Schedule Parts 1-3 (approval conditions) – see `employment_benefits_funds.md`.
- **FY 2025-26 regime – Finance (FY2025-26) Act 2026 (Act 89 of 2026, 10 Apr 2026; replaced the Finance Ordinance 2025, Ord. 28 of 2025), bdlaws act-print-1718** `[V]`:
  - s.32(2)(ka): medical costs for heart, kidney, eye, liver and **brain** operations, prosthetic limbs and cancer treatment of non-shareholder-director employees are not employment income; s.32(2)(ga): employer-paid group insurance premium excluded.
  - s.34: employee share schemes may issue shares or share rights, including through a trust.

## 2. Calculations
- Taxable salary = salary + valued perquisites - exempt items - exempt portion (lower of 1/3 or 500,000 `[V]`); then `calc_pit.income_tax`.

## 3. Planning
- Group health/life insurance through a company group policy is now neither taxable to the employee nor a perquisite (FA 2026).
- Car benefit is a fixed monthly value per car: a 1,800 cc car adds BDT 240,000 a year to taxable salary.
- Structure towards recognised funds (excluded from "perquisite").

## 4. Traps
- Treating the English Act's exemption figure as necessarily current (check the 2025-26 amending texts).
- Employer TDS not matched in the employer's withholding return: the employee's credit may be challenged.
- Shareholder directors do not get the medical-operation exclusion.

## 5. Examples
- `scenarios/sc01_salaried_individual_ay2026_27.md`.

## 6. Conflicts
- Resolved: BDT 500,000 from FY 2025-26 (Act 89 of 2026) `[V]`; 450,000 applied before.

## 7. Sources
- Income Tax Act 2023 ss.30, 32-34, 86-87; Sixth Schedule Part 1 para 27 (Authentic English Text, SRO 404-Law/2025) `[V]`.
- Finance Act 2026 ss.32, 48, 157 `[V]`.
- NBR Income Tax Guide 2026-27 (Bangla) – not yet read.
- See also: Employer monthly deduction: `calc_payroll.monthly_tds` (s.86 average rate with the s.86(4) true-up) – `payroll_employer_obligations.md`.
- See also: Directors are employees (s.2(25)(a)); owner salary planning: `owner_manager_planning.md`.
