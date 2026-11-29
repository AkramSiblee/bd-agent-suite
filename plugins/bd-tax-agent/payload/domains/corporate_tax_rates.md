---
scope: Company and other non-individual income tax rates, bank-transfer condition, retained-earnings and stock-dividend taxes, definitions of company/person
tax_years: AY 2026-27 to AY 2030-31 (Finance Act 2026 Schedule 2 Part 1 Anuchhed-gha)
status: updated 2026-11-06; rates [V] from the FA 2026 gazette
---
# Corporate and non-individual tax rates

## 1. Rules
- **Legal basis**: Finance Act 2026 s.160(1) and Schedule 2 Part 1 Anuchhed-gha, "for five years" AY 2026-27 to AY 2030-31 `[V]` (Gazette 30 Jun 2026 pp. 20427-20429). Rates apply to all income other than dividends received from a company with its registered office in Bangladesh (taxed under the Seventh Schedule, `dividends_listed_securities.md`).

| Taxpayer | Rate | Rate if ALL transactions in the income year are by bank transfer |
|---|---|---|
| Publicly traded company, at least 10% of paid-up capital transferred through IPO, direct listing, rights issue or RPO | 22.5% | 20% |
| Publicly traded company, under 10% so transferred | 25% | 22.5% |
| Any other company (ITA s.2(31)) | 27.5% | 25% |
| Publicly traded bank, insurer or finance company (except merchant banks) | 37.5% | – |
| Bank, insurer or finance company not publicly traded | 40% | – |
| Company manufacturing cigarettes, bidi, zarda, gul, any tobacco product | 45% (+2.5% surcharge on that income) | – |
| Mobile phone operator company | 45% | – |
| Mobile operator converted to publicly traded (at least 10% of paid-up capital through the stock exchange, pre-IPO placement at most 5%) | 40% (further 10% rebate on tax in the year of transfer if at least 20% goes through IPO) | – |
| Firm, AOP, artificial juridical person, trust | 27.5% | – |
| Cooperative society (Cooperative Societies Act 2001) | 20% | – |
| Private university, private medical/dental/engineering college, private college teaching only IT | 5% | – |
| Non-resident other than company/firm/AOP and other than an NRB | 30% | – |
| Non-company tobacco manufacturer (on that income) | 45% | – |

- **Bank-transfer condition** – the Bangla text: "বিবেচ্য আয়বর্ষে সকল ধরনের লেনদেন ব্যাংক ট্রান্সফারের মাধ্যমে সম্পন্ন করিলে" = if **all types of transactions** in the income year are made by bank transfer `[V]`. This is wider than "all income received by bank transfer": payments count too.
- **"Publicly traded company"** = a public limited company registered under the Companies Act 1994 whose shares are listed on a stock exchange before the end of the income year for which it is assessed `[V]`.
- **"Company"** (ITA s.2(31) substituted by FA 2026) `[V]` includes: liaison, representative and branch offices and PEs of foreign entities; entities registered under foreign law; any entity in banking, insurance, leasing or finance; NGOs registered with the NGO Affairs Bureau or the Microcredit Regulatory Authority; a firm/AOP/AJP partner that is itself a company; state-owned commercial bodies; foreign associations declared by the Board.
- **"Person"** (s.2(69)) = individual, firm, company, HUF, AOP, artificial juridical person (incl. private institutes, trusts, funds, religious/charitable bodies, endowments); AOP defined in s.2(69ka) incl. joint ventures `[V]`.
- **Retained earnings tax** – s.22 as substituted by FA 2026 `[V]`: a listed company (not a bank, insurer, leasing or finance company) that distributes less than 30% of post-tax net profit as dividend pays 10% on (30% of post-tax net profit - dividend distributed).
- **Stock dividend tax** – s.23 as substituted `[V]`: same listed companies; if stock dividend exceeds cash dividend, or only stock dividend is declared, 10% of the stock dividend.
- Charge of tax on the difference of investment, import and export: s.20; tax on undisclosed offshore assets (penalty) s.21; additional tax s.19 `[V headings]`.
- **FY 2025-26 regime – Finance (FY2025-26) Act 2026 (Act 89 of 2026, 10 Apr 2026; replaced the Finance Ordinance 2025, Ord. 28 of 2025), bdlaws act-print-1718** `[V]`:
  - s.22 (Act 89 version, superseded by FA 2026): listed companies transferring more than 70% of post-tax profit to retained earnings/reserves paid 10% on the amount transferred. s.20 omitted.
  - AY 2025-26 company rates (Finance Act 2024 Sch.3) `[V]`: listed >10% IPO 22.5% / 20%; listed <=10% 25% / 22.5%; one-person company 22.5% / 20%; other companies 27.5% / 25%; trusts, funds, AOPs 27.5% / 25%; banks etc. 37.5% (listed) / 40%; merchant banks 37.5%; tobacco 45%; mobile 45% (40% if listed); cooperatives 20%; private universities etc. 15%. Lower rates required all income and receipts, every single transaction above BDT 5 lakh, and annual expenses/investment above BDT 36 lakh to be by bank transfer. Partnership firms were on the individual slab table.

## 2. Calculations
- Annual engine (`tools/calc_company_annual.py input/<file>.json`): now applies the company filing window when the intake has `income_year_end` and `filing_date` – due date 15th day of the 9th month after year-end (30 Jun -> 15 Mar); filed 2+ months early: rebate 5% capped at BDT 25,000; late: +2%, minimum BDT 25,000 `[V]`.
- `calc_corporate.company_rate` / `company_tax` (rates from `reference/corporate_rates_by_ay.csv`, [V]); earlier years are refused.

## 3. Planning
- The 2.5-point reduction requires every transaction (receipts and payments) to go through banks: one cash transaction can forfeit it. Quantify `bank_transfer_saving_vs_standard` against the cost of full banking.
- Listing with at least 10% free float lowers the rate to 22.5% / 20%.
- Listed companies: pay at least 30% of post-tax profit as cash dividend, and do not let stock dividends exceed cash dividends, to avoid the 10% charges.

## 4. Traps
- Quoting AY 2025-26 rates for AY 2026-27.
- Applying the bank-transfer rate to banks, tobacco, mobile operators, firms or trusts (none in the Act).
- Assuming a liaison office or NGO is outside the "company" rate after FA 2026.

## 5. Examples
- `scenarios/sc05_company_rate_and_turnover_floor.md`.

## 6. Conflicts
- `conflicts_to_confirm.md` #5, #7: rates now `[V]`.

## 7. Sources
- Finance Act 2026 (Act 96 of 2026) s.160 and Schedule 2 Part 1 Anuchhed-gha; ss.23, 28-29 (ITA ss.2, 22, 23) `[V]`.
- PwC Bangladesh, Finance Act 2026 Key Amendments `[S]` (consistent).
- See also: Firms, AOPs and trusts in detail: `partnership_firm_aop_taxation.md`, `trusts_estates_inheritance.md`; NGOs: `nonprofit_ngo_charities.md`.
