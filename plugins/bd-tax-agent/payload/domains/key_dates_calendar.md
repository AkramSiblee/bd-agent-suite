---
scope: Key dates for individuals and companies – income tax (returns, advance tax, TDS deposit, withholding returns), VAT returns, payroll (wages, final settlement, WPPF), RJSC annual return – with the weekend and public-holiday shift
tax_years: income years 2025-26 and 2026-27 (AY 2026-27 and 2027-28); holiday list for calendar years 2026-2027
status: created 2026-11-29; statutory periods [V] from the domain files cited per row; public holidays 2026-2027 [S-press] (Ministry of Public Administration lists as reported by The Daily Star and Prothom Alo); shift conventions as tagged
---
# Key dates calendar

## 1. Rules
- **Two years**: the income year (আয়বর্ষ) runs 1 July-30 June; the return for it is filed in the following assessment/tax year (করবর্ষ). Income year 2025-26 -> AY 2026-27; income year 2026-27 -> AY 2027-28.
- **Weekend**: government offices close on **Friday and Saturday**. Private establishments fix their own weekly holiday under Labour Act s.103 (1 day for factories and industry, 1½ days for shops and establishments) – Labour Act "working day" counts use the establishment's own weekend `[V]`.
- **Public holidays**: general holidays and executive-order holidays notified each year by the Ministry of Public Administration; moon-dependent dates can move by a day or two. Executive-order holidays close government offices, so they are treated as non-working days for NBR and RJSC deadlines `[verify]`. The file `reference/public_holidays_bd.csv` holds 2026 (28 holidays) and 2027 (29 holidays) `[S-press]`; replace the rows with the gazette notification when it is read.
- **Shift rules**:
  - Income-tax return due date on a public holiday -> next working day, ITA s.170(3) `[V]`.
  - Advance-tax instalments (s.155), quarterly withholding returns (s.177(3)) and VAT returns (s.64) -> next working day `[V]` (`turnover_tax_advance_final.md`, `returns_tin_psr_deadlines.md`, `vat_core.md`).
  - TDS deposit and RJSC filings: no shift rule in the text read; the next-working-day principle of the General Clauses Act 1897 s.10 is applied `[verify]`.
  - "At least 2 months before the due date" (company early-filing rebate) is a qualifying cut-off: computed from the unshifted due date and not shifted `[verify]`.

### 1.1 Company calendar (30 June year-end; income year 2025-26 -> AY 2026-27)
| Date (statutory) | Item | Law | Tag |
|---|---|---|---|
| 14th of each month (Jul-May deductions: 2 weeks after month-end) | TDS deposit | Withholding Tax Rules 2026 rule 9 | `[V]` rule, `[verify]` shift |
| 15 Sep, 15 Dec, 15 Mar, 15 Jun | Advance-tax instalments for the current income year | ITA s.155 | `[V]` |
| 15 Oct, 15 Jan, 15 Apr, 15 Jul | Quarterly VAT return (20 days for government bodies, banks, insurers, nil filers) | VAT & SD Act s.64 (FA 2026) | `[V]` |
| 25 Oct, 25 Jan, 25 Apr, 25 Jul | Quarterly withholding return (annual salary statement with the October return) | ITA s.177(3) (Act 89 of 2026); rule 13 | `[V]` |
| 15 Jan 2027 | Last day to file for the 5% early rebate (max BDT 25,000) | ITA s.170 (FA 2026) | `[V]` |
| 15 Mar 2027 | Company return due (15th day of the 9th month) | ITA s.170(2) | `[V]`; "15 September if earlier" limb `[verify]` |
| 30 Mar 2027 | WPPF contribution (9 months after year-end; calc_licences convention) | Labour Act s.234 | `[V]` |
| AGM + 21 days | Schedule X annual return | Companies Act s.36(3) | `[V]` |
| AGM each calendar year, within 15 months of the last | AGM | Companies Act s.81 | `[V]` (`company_filings_calendar.csv`) |

### 1.2 Individual calendar (income year 2025-26 -> AY 2026-27)
| Window (tax year from 1 July 2026) | Effect of filing | Law |
|---|---|---|
| 1 Jul-30 Sep 2026 | rebate 5% of tax (max BDT 25,000) | ITA s.170(1) (FA 2026) `[V]` |
| 1 Oct-31 Dec 2026 | no adjustment | same |
| 1 Jan-31 Mar 2027 | +2% (min BDT 3,000) | same |
| 1 Apr-30 Jun 2027 | +5% (min BDT 5,000) | same |
| after 30 Jun 2027 | late return, s.174: 10% or BDT 5,000 (voluntary), 15% or BDT 10,000 (on notice) | ITA s.174 `[V]` |
- Advance tax for individuals with latest total income above BDT 10 lakh: same 4 instalment dates (s.154-155) `[V]`.
- Whether s.170(3) moves the end of each window: not stated `[verify]`.

### 1.3 Payroll dates – Labour Act 2006 `[V]`
- Wages: by the **7th working day** after the wage period (s.123(1)); wage period not over one month (s.122).
- Final settlement after any separation: within **30 working days** (s.123(2)).
- Maternity benefit: within 3 working days of the certificate / proof of delivery (s.47(4)).
- Detail: `payroll_employer_obligations.md`.

## 2. Calculations
- `tools/calc_keydates.py`:
  - `is_working_day`, `next_working_day`, `add_working_days` (weekend and holiday file; `weekend=(4,)` for a Friday-only establishment);
  - `company_return_due(income_year_end)` (with `early_rebate_cutoff`), `individual_return_windows(ay)`, `advance_tax_dates(income_year)`, `withholding_return_dates(income_year)`, `tds_deposit_due(deduction_date)`, `vat_return_due(period_end, monthly=False)`;
  - `wage_payment_due`, `final_settlement_due`, `wppf_due`, `rjsc_annual_return_due`;
  - `company_calendar(income_year_end, agm_date)` – every recurring date for the year, sorted, each with income year and assessment year.
- Each result gives the statutory date, the shifted due date, the rule and its tag. Years outside the holiday file are flagged (weekends only).
- Other date helpers: `calc_company_law.py` (RJSC filings and AGM window), `calc_closure.py` (winding up, discontinuance), `calc_licences.py` (licence renewals).

## 3. Planning
- Diary the company early-filing cut-off (15 January for a June year-end): the rebate is up to BDT 25,000.
- The Eid holiday blocks (5-6 days plus weekends) push May and March deadlines by up to a week – and push wage payment dates; pay wages before Eid where the 7th working day falls after it.
- Use one combined calendar per client each July (`company_calendar`) and add the VAT and RJSC events.

## 4. Traps
- Counting Labour Act "working days" with the government weekend when the factory's weekly holiday is Friday only.
- Moon-dependent holidays: re-check the week before a deadline.
- Relying on an NBR extension: the general power to extend return dates was replaced by a narrow pandemic/disaster/war power (s.334 as substituted by FA 2026) `[V]`.
- Shifting the early-rebate cut-off forward over a weekend: file before it instead.

## 5. Examples
- Company with a 30 June 2026 year-end (income year 2025-26, AY 2026-27): return due Monday 15 March 2027; early-rebate cut-off 15 January 2027 (a Friday: file by Thursday 14 January, since the cut-off is not shifted `[verify]`); VAT return for Oct-Dec 2026 falls on Friday 15 January 2027 -> due Sunday 17 January 2027 (`calc_keydates.vat_return_due`).
- TDS deducted in April 2027: statutory 14 May 2027 (Friday), then Saturday and the Eid-ul-Azha block 15-20 May and the next weekend -> due Sunday 23 May 2027 `[verify shift]`.
- Wages for March 2026: due by Thursday 9 April 2026 with a Friday-Saturday weekend; 8 April with a Friday-only weekend.

## 6. Conflicts
- Holiday dates are from press reports of the MoPA notifications `[S-press]`; confirm against the gazette (Bangladesh Gazette / mopa.gov.bd) `[verify]`.
- Company return "15 September if earlier" limb: not modelled `[verify]`.
- TDS deposit rule 9 last limb partly garbled in the source text `[verify]`.

## 7. Sources
- ITA 2023 ss.155, 170, 174, 177 and VAT & SD Act s.64 – through `turnover_tax_advance_final.md`, `returns_tin_psr_deadlines.md`, `vat_core.md` `[V]`; Withholding Tax Rules 2026 rule 9 (`reference/withholding_rules_2026.md`) `[V]`.
- Bangladesh Labour Act 2006 ss.103, 122-123, 234 (bdlaws act-952, consolidated to Act 43 of 2026, read 2026-11-29) `[V]`; Companies Act 1994 ss.36, 81 (`reference/company_filings_calendar.csv`) `[V]`.
- 2026 holidays: Ministry of Public Administration notification as reported by The Daily Star, 10 Nov 2025 (updated 12 Jan 2026) `[S-press]`; 2027 holidays: Cabinet approval of 2 Nov 2026 and gazette as reported by Prothom Alo `[S-press]`.
- General Clauses Act 1897 s.10 – not yet read `[verify]`.
