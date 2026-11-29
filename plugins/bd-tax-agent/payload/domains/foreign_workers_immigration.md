---
scope: Employing foreign nationals in Bangladesh – visa types and recommendation, work permit (Invest Bangladesh/BIDA, BEPZA, BEZA, BHTPA, NGO Affairs Bureau), fees, minimum salary benchmarks, security clearance, expatriate income tax (residence, 30% non-resident rate, withholding, departure assessment and tax clearance), salary remittance, cancellation and exit
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; BIDA 2023 Guideline (circular 29 May 2023) Annexures 12-13 read from the scanned PDF [V-office]; ITA 2023 ss.2(45), 86, 193, 243 [V] (NBR English text); FA 2026 Sch.2 Part 1 [V]; Foreign Donations (Voluntary Activities) Regulation Act 2016 s.8 as substituted, and Amendment Act 2026 (Act 54 of 2026) [V] (bdlaws act-1197, act-1683); visa categories [S-office / S-press, verify]
---
# Foreign workers and immigration

Core work-permit rules (ratios, 15-day filing, 1+2-year terms, PI visa thresholds) are in `investment_entry_fdi.md` §1.5. This file adds fees, salary floors, visa categories, NGO and zone permits, tax and exit.

## 1. Rules

### 1.1 Which authority issues the work permit
| Employer | Visa recommendation + work permit | Notes |
|---|---|---|
| Company, branch, liaison or representative office outside zones | Invest Bangladesh Authority (former BIDA) through the OSS portal | 2023 Guideline continues under Invest Bangladesh Act 2026 s.66(2) `[verify]` (#43) |
| EPZ enterprise | BEPZA | `epz_bepza_hitech.md` |
| Economic zone enterprise | BEZA (now within Invest Bangladesh) | `[verify]` post-merger desk |
| Hi-Tech Park enterprise | BHTPA one-stop service | Fee schedule not yet in KB `[verify]` |
| NGO / foreign NGO on a Bureau-approved project | NGO Affairs Bureau (security clearance under FDVAR Act s.8) | §1.6 |
| Government / donor project | Line ministry; A3 visa | `[S-office]` |

### 1.2 Visa categories `[S-office; verify against the current Visa Policy]`
- **E (E2/E3)** – employment with a registered company or office; needs the Authority's visa recommendation. Dependants: **FE**.
- **E1 / EI** – short-term installation, commissioning or inspection of machinery or software; duration tied to the project.
- **PI** – investor. Company foreign equity ≥ **USD 100,000**, investor's own ≥ **USD 40,000**; industrial enterprise ≥ **USD 200,000** at renewal (`calc_fdi.pi_visa_eligible`) `[V-office]`. Dependants: **FPI**.
- **A3** – experts and staff on projects under a Government–development partner agreement. Dependants: **FA3**.
- **Visa on arrival** – limited nationalities, at the immigration officer's discretion. Invest Bangladesh says it can be converted to E or PI once the documents are filed `[S-office]`. Do not plan employment on it.
- Visa extensions and conversions are done by the Department of Immigration and Passports (Dhaka).
- The employer with foreign or joint capital must show **USD 50,000** inward capital (encashment certificate) before an E-visa recommendation `[V-office]`.

### 1.3 Fees – 2023 Guideline Annexure-12 (paid on the OSS portal; VAT extra) `[V-office]`
| Service | BDT |
|---|---|
| Commercial office – new permission (up to 3 years) | 25,000 |
| Commercial office – extension (up to 2 years) | 10,000 |
| Commercial office – amendment of the permission letter | 3,000 |
| Commercial office – cancellation | nil |
| Visa recommendation – new | nil |
| Visa recommendation – amendment | 3,000 |
| Work permit – new (**per year**) | 10,000 |
| Work permit – extension (**per year**) | 10,000 |
| Work permit – amendment | 3,000 |
| Work permit – cancellation | nil |

- The Authority / Inter-Ministerial Committee may revise these at any time, and VAT is payable on top (Annexure-12 notes).
- Some Invest Bangladesh service pages still show **BDT 5,000** for a new permit or extension and BDT 1,000 for an amendment. That conflicts with the Guideline; use the OSS invoice (#46).
- `calc_foreign_workers.work_permit_fees()`, `office_fees()`.

### 1.4 Minimum basic salary – 2023 Guideline Annexure-13 (cl.14.1) `[V-office]`
USD per month, by post level and nationality group:
- **Group A**: South Asian countries, Myanmar, Indonesia, African countries (except South Africa) and other developing countries.
- **Group B**: Malaysia, China, Thailand, Hong Kong, South Korea, South Africa and countries with similar economies.
- **Group C**: USA, UK, Japan, Australia, Singapore, UAE, Saudi Arabia, EU countries, New Zealand and other developed countries.

| Level | Posts (and equivalents) | A | B | C |
|---|---|---|---|---|
| 1 | Technician, medical technologist, pathologist | 1,200 | 1,400 | 1,500 |
| 2 | Senior technician, supervisor, junior quality controller, chef | 1,400 | 1,500 | 1,600 |
| 3 | Teacher/lecturer, junior doctor, junior assistant manager, junior engineer, junior chemist, IT/software programmer, quality controller | 1,500 | 1,600 | 1,700 |
| 4 | Assistant professor, senior doctor, engineer, deputy manager | 1,600 | 1,700 | 1,800 |
| 5 | Associate professor, consultant, senior manager, technical adviser, senior engineer, senior chemist, sports coach | 1,700 | 1,800 | 1,900 |
| 6 | Professor, consultant physician, general manager, head of operations | 2,000 | 2,200 | 2,300 |
| 7 | Vice-chancellor, director, adviser, COO, CFO, CTO, executive director, pilot, aeronautical maintenance engineer | 2,300 | 2,400 | 2,500 |
| 8 | CEO, country manager, managing director, chairman, president, foreign investor | 2,500 | 2,800 | 3,000 |

- These are **basic** salary floors for approval. The permit states the approved salary, which is revised annually. Paying less than the permit, or paying abroad without approval, breaches the permit.
- Canada is not named; treat it as Group C ("other developed countries") `[verify]`.
- `calc_foreign_workers.minimum_salary()`, `salary_meets_minimum()`.

### 1.5 Security clearance
- The Ministry of Home Affairs (Security Services Division) clears every foreign worker after the permit. Normally within **21 working days** `[V-office]`. Annexure-14 of the 2023 Guideline sets the procedure (not transcribed) `[verify]`.
- If clearance is refused, the permit is cancelled and the worker must leave.

### 1.6 NGO and donor-funded staff – FDVAR Act 2016 `[V]`
- No organisation or NGO may run voluntary activities with foreign donations without **registration with the NGO Affairs Bureau** (s.3, substituted by Act 54 of 2026). Registration and renewal last **10 years**. Apply for renewal **6 months** before expiry (s.4(7)-(8)).
- **Foreign advisers, experts or officers** on an approved project: apply to the Director-General for **security clearance** for appointment or extension (s.8(1)). The proposal must stay within the **person-months** in the approved project (s.8(2)). The Bureau sends it to the Ministry of Home Affairs. If the Ministry does not reply in the prescribed time, the DG may approve with reasons (s.8(3)-(5)).
- Other limits:
  - administrative costs may not exceed **20%** of a project's approved cost (s.6(8) as substituted by Act 54 of 2026, deemed from 11 Dec 2025);
  - foreign donations up to **BDT 50 lakh** a year need no Bureau approval, but the Bureau must be told in advance and an audit report filed at the end (s.6(9));
  - all donations go through a single "mother account" at a scheduled bank (s.9).
- The NGO work permit itself and visa practice follow the Bureau's procedures `[verify]`.

### 1.7 Income tax for expatriates `[V]`
- **Residence**, ITA 2023 s.2(45)(a): resident if in Bangladesh **183 days or more** in the income year, or **90+ days** with **365+ days** in the preceding 4 years. `calc_foreign_workers.is_resident()`.
- **Rates**:
  - A resident foreigner pays the normal slab rates on worldwide income (`calc_pit.income_tax`).
  - A non-resident who is not a non-resident Bangladeshi pays a **flat 30%** on Bangladesh-source income, with no threshold (FA 2026 Sch.2 Part 1).
  - Salary for work done in Bangladesh is Bangladesh-source wherever it is paid.
- **Withholding**: the employer deducts tax from salary under **s.86** (`withholding_tds_tcs_ait.md`, `pit_salary.md`). The employer is also liable for unpaid tax if the worker leaves (2023 Guideline) `[V-office]`.
- **Return**: an expatriate with taxable income files a return like any other person (`returns_tin_psr_deadlines.md`); an e-TIN is needed.
- **Leaving Bangladesh**:
  - **s.193**: a person authorised to work here who will leave during or shortly after the year with no intention of returning may be assessed early. A notice of at least **7 days** requires a return for completed years and an estimate up to the departure date.
  - **s.243**: a person not domiciled in Bangladesh may not leave without a **tax clearance certificate**, or an **exemption certificate** if returning (single journey or for a period). A carrier issuing a ticket without it is liable for the tax plus up to **BDT 20,000**. In practice this is applied through NBR exceptions `[verify current Board exceptions]`.
- **Treaties**: a treaty state's resident may get dependent-services relief (183-day test in the DTAA). Use the s.119 certificate route (`nonresident_payments_treaties.md`).
- **Benefits in kind** (housing, car, school fees) are taxable perquisites (`pit_salary.md`).

### 1.8 Salary remittance
- Expatriates may remit part of net salary through their bank: **80%** (Invest Bangladesh FAQ) vs **75%** (EZ list, FE Circular 24/2020) `[verify]` (#42). Leave salary and savings may be remitted in full on final departure, with proof of tax payment `[verify]`.

### 1.9 Cancellation and exit
- Cancel the work permit (no fee) when employment ends; the employer must apply.
- Settle tax first: s.193 assessment or s.243 clearance; final s.86 deduction.
- Visa: the Department of Immigration and Passports cancels or converts it. Overstay fines apply `[verify]`.

## 2. Calculations
- `tools/calc_foreign_workers.py`:
  - `minimum_salary(level, country)`, `salary_meets_minimum()`, `nationality_group()`;
  - `work_permit_fees(years, amendments, new, vat)`, `office_fees(event)`;
  - `is_resident()`, `expatriate_tax_status()`;
  - `permit_timeline(arrival)`: apply by arrival + 15 days; extension at least 2 months before expiry.
- Local-to-foreign ratios: `calc_fdi.foreign_worker_limit()`.

## 3. Planning
- Budget the cycle: visa recommendation (free) → E visa → arrival → permit within 15 days (BDT 10,000/yr + VAT) → security clearance (~21 working days) → e-TIN and s.86 withholding.
- **Set salary above the Annexure-13 floor** for the post and nationality, with headroom for the annual revision.
- Day count: a short-term expert under 183 days is non-resident at 30% flat. Above 183 days, slab rates apply on worldwide income. Model both before fixing assignment length.
- Gross-up clauses: if the employer bears the tax, the tax paid is itself a taxable perquisite. Compute iteratively.
- NGO projects: put expatriate person-months in the project proposal; clearance is capped at them.

## 4. Traps
- Working on a visa on arrival or a business visa without a permit.
- Filing the permit later than 15 days after arrival.
- Approved salary below Annexure-13, or paid partly offshore.
- Treating a foreign national with fewer than 183 days as resident (or the reverse); applying slabs to a non-resident.
- Leaving without tax clearance; the employer then carries the liability.
- Relying on old fee pages (BDT 5,000) or the BIDA Act 2016 after its repeal.

## 5. Examples
- Canadian plant director (level 7, Group C): floor USD 2,500/month basic (`minimum_salary(7, "Canada")`).
- Indian QC chemist (level 3, Group A): USD 1,500.
- Two-year permit extension plus one amendment: BDT 23,000 + 15% VAT = BDT 26,450 (`work_permit_fees(2, 1, new=False)`).
- Arrival 1 Dec 2026: permit application by 16 Dec 2026. A 1-year permit expires 30 Nov 2027; apply to extend by 30 Sep 2027.

## 6. Conflicts
- #42 salary remittance 80% vs 75%.
- #43 BIDA-era guidelines after the Invest Bangladesh Act.
- #46 work permit fee: BDT 10,000/yr (2023 Guideline Annexure-12) vs BDT 5,000 (Invest Bangladesh service pages).

## 7. Sources
- BIDA Guideline 2023 (scanned PDF, investbangladesh.gov.bd), Annexures 11-13, read 12 Nov 2026 `[V-office]`; Invest Bangladesh Visa Quick Reference (2026) and FAQ `[V-office]`.
- Income Tax Act 2023 (NBR Authentic English Text) ss.2(45), 86, 193, 243; Finance Act 2026 Sch.2 `[V]`.
- Foreign Donations (Voluntary Activities) Regulation Act 2016 (act-1197) and Amendment Act 2026 (act-1683) `[V]`.
- Visa categories: Invest Bangladesh page "What type of VISA is available for foreigners…" `[S-office]`; law-firm summaries of the Visa Policy `[S-press]`.
- See also: Payroll for expatriates (s.119 for non-residents, s.86 for residents): `payroll_employer_obligations.md`.
- See also: Tax and accounts of NGOs: `nonprofit_ngo_charities.md`.
