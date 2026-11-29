---
scope: Income tax of partnership firms, associations of persons (AOP, incl. joint ventures), Hindu undivided families (HUF) and their partners/members – rates, assessment, partner share and average-rate relief, partner remuneration, audit and return requirements, change of constitution, dissolution, firm-to-company conversion
tax_years: AY 2025-26 (income year 2024-25) and AY 2026-27 to 2030-31 (income years 2025-26 to 2029-30)
status: created 2026-11-29; ITA 2023 ss.2(7)-(8), 2(58), 2(69), 31, 55, 73, 80, 166, 187-189, 192, 255-256 read in the NBR Authentic English Text (SRO 404-Law/2025, current to FA 2024) [V]; rates from reference/corporate_rates_by_ay.csv [V]; FA 2026 changes as already recorded in the KB [V]
---
# Partnership firms, AOPs and HUFs – income tax

Partnership law (formation, registration, dissolution under the Partnership Act 1932) is in `business_licences_other_entities.md` §1.2; this file covers the tax side. Calculator: `tools/calc_entities.py`.

## 1. Rules
### 1.1 Who is taxed
- **Firm** = a firm as defined in the Partnership Act 1932 (ITA s.2(58)); "partner" and "partnership" have the Partnership Act meanings, and a minor admitted to the benefits of partnership is a partner (s.2(7)-(8)) `[V]`.
- **Person** (s.2(69)) includes a firm, an association of persons, an HUF and an artificial juridical person `[V]`. FA 2026 added s.2(69ka) defining AOP to include **joint ventures** (`corporate_tax_rates.md`) `[V]`; profit distributed by a joint venture to its partners is now a "dividend" (s.2(81)(u), FA 2026) `[V]`.
- **Company look-through**: after FA 2026 s.2(31), a firm, AOP or AJP whose partner is itself a company is treated as a "company" (`corporate_tax_rates.md`) `[V]`. Check this first: it moves the entity to the company rate and company rules.
- A firm or AOP is **resident** if the control and management of its affairs is situated wholly in Bangladesh in that year (s.2(45)(b)) `[V]`.

### 1.2 Rates (both years always stated)
| Assessment year (income year) | Firm | AOP, artificial juridical person | HUF | Source |
|---|---|---|---|---|
| AY 2025-26 (IY 2024-25) | individual slab table | 27.5%; 25% if all income/receipts, every transaction above BDT 5 lakh and yearly expenses/investment above BDT 36 lakh are by bank transfer | individual slab table | FA 2024 Sch.3 `[V]` |
| AY 2026-27 to 2030-31 (IY 2025-26 to 2029-30) | **27.5%** | **27.5%** | individual slab table | FA 2026 Sch.2 Part 1 `[V]` (effective 1 Jul 2026) |

- FA 2026 has **no bank-transfer reduction** for firms, AOPs, AJPs or trusts (`corporate_tax_rates.md` §4) `[V]`.
- Dividends from a Bangladeshi company are outside these rates and taxed under the Seventh Schedule (`dividends_listed_securities.md`) `[V]`.
- Capital gains of AOPs: 15% (Seventh Schedule para 1 as substituted by Act 89 of 2026) `[V]`; gains of a firm: `[verify]` whether "companies, AOPs and trusts" covers firms (see `capital_gains.md`).
- Turnover tax under s.163(6) applies to firms and AOPs as to companies (`turnover_tax_advance_final.md`) `[V for the section; entity coverage verify]`.

### 1.3 Assessment and the partner's share
- **s.187** `[V]`: the firm/AOP's total income is determined and taxed first; the **after-tax income is then distributed proportionately** among the partners/members.
- **s.31(1)(a)** `[V]`: a partner's or member's share in the income of the firm/AOP is **included** in their own total income.
- **s.80 averaging** `[V]`: tax at the average rate is not payable on that share. Relief **T = A x (B / C)**, where A = tax on total income including the share, B = share of income from the firm/AOP, C = total income including the share. The share is therefore not "exempt": it raises the partner's slab rate on other income but is itself relieved at the average rate.
- **Earlier KB wording** (`business_licences_other_entities.md` §1.2: "partners' share is exempt in their hands (Sixth Schedule) [verify para]") is superseded by s.31 + s.80: no Sixth Schedule paragraph exempts a partner's share; para 16 covers HUF members only. See §6.
- **HUF members**: sums received out of family income are excluded (Sixth Schedule Part 1 para 16) `[V]`.
- **Partner remuneration**: interest, salary, commission or remuneration paid by a firm or AOP to a partner/member is **not deductible** (s.55(b)) `[V]`. It is an allocation of profit, so pay it as profit share.
- **Return obligation**: every firm and every partner of a firm must file a return, whatever the income (s.166(1)(c)) `[V]`. Form **IT-11CHA (2023)** for firms, AOPs and trusts (`returns_tin_psr_deadlines.md`) `[V]`. Due date for non-individuals: see `returns_tin_psr_deadlines.md`.
- **Withholding agent**: firms, AOPs, trusts and funds are "specified persons" that must deduct tax at source under Part 7 (s.140(3)(a)) `[V]`.

### 1.4 Accounts, audit and certification (s.73)
- **AY 2025-26** (FA 2024 / Act 89 text) `[V]`: every person other than an individual or HUF files audited statements (IAS/IFRS, ISA, CA certificate), except firms, trusts, AOPs, foundations, societies and cooperatives with gross receipts up to **BDT 5 crore** (50,000,000) and primary/pre-primary schools.
- **From the FA 2026 substitution** `[V text; first assessment year verify]`: audited financial statements for all companies, and for firms/AOP/HUF/AJP with turnover over **BDT 10 crore** (100,000,000) or capital over **BDT 5 crore** (50,000,000), or with long-term contract income; otherwise an **income computation sheet certified by a CA, CMA or income tax practitioner** for every firm/AOP/HUF/AJP (`business_income_deductions.md`). Records kept 6 years (s.72ka) `[V]`. `calc_entities.audit_requirement()`.

### 1.5 Changes of constitution, succession and dissolution
- **Change of constitution** (s.188) `[V]`: a change in profit shares, or the exit or admission of partners while some continue, is a change of constitution; the firm as newly constituted is assessed, and the income is apportioned among the partners entitled to it in the income year. Tax a partner cannot pay is recovered from the firm as constituted at assessment.
- **Successor firm** (s.189) `[V]`: if a new firm succeeds the old one and s.188 does not apply, separate assessments are made on predecessor and successor under s.190 (succession otherwise than on death).
- **HUF partition** (s.192) `[V heading and sub-ss.(1)-(2)]`: an HUF stays an HUF until a finding of partition is recorded after an enquiry of all members.
- **Unrecoverable partner tax** (s.255) `[V heading]` and **discontinued or dissolved firm** (s.256) `[V]`: every person who was a partner at discontinuance or dissolution (and the legal representative of a deceased partner) is jointly and severally liable; assessment continues as if no dissolution happened (`business_closure_exit.md`).
- **Losses**: only on death or an Eighth Schedule Part 1 reorganisation can a successor use a predecessor's losses (s.70 as amended by FA 2026) `[V]`.

### 1.6 Converting a firm into a company
- Capital-gains relief on transferring a firm's capital/intangible assets to a new company: all assets and liabilities pass, partners get shares in the same proportion and no other benefit, and keep at least 50% of the votes for 5 years (ITA s.61(4)-(6)) `[V]` – rules and traps in `capital_gains.md` and `business_licences_other_entities.md` §3. Company law steps: `company_law_formation.md`. Above 20 partners (10 for banking) a business must be a company (Companies Act s.4) `[V]`.

## 2. Calculations
- `calc_entities.entity_tax(entity_type, ay, total_income, bank_transfer_compliant=False)` – firm/AOP/trust/fund/AJP at the `trust_aop_firm` rate; firm (AY 2025-26 only) and HUF on the slab table (`calc_pit.slab_tax`).
- `calc_entities.allocate_after_tax_income(total_income, tax, shares)` – s.187(b) split.
- `calc_entities.partner_tax_with_average_rate_relief(ay, other_income, share)` – s.80; A uses `calc_pit.income_tax` (rebate and minimum tax).
- `calc_entities.firm_computation(...)` – all three in one call (scenario sc13).
- `calc_entities.audit_requirement(ay, entity_type, turnover, capital)` – s.73.
- Business income of the firm itself: `business_income_deductions.md` rules (no deduction for partner pay, s.55(b)).

## 3. Planning
- **Firm vs company from AY 2026-27**: both pay 27.5% on profit, but only a company can reach 25% through full bank transfers, and a company's after-tax profit reaches owners as dividends taxed again (`owner_manager_planning.md`), while a firm's partners get s.80 relief on their share. Model both with the calculators before advising.
- **Partners with large other income**: the share pushes up the slab rate on other income even though the share itself is relieved; compare A with and without the share.
- **Profit-share changes**: document them in a deed amendment dated before the income year starts; a mid-year change is a change of constitution (s.188) and apportionment follows entitlement in the year.
- **Turnover above BDT 10 crore or capital above 5 crore**: budget for a full audit; below that, a certified computation sheet is enough (from the FA 2026 rule).
- **Joint ventures**: an unincorporated JV is an AOP taxed at 27.5%, and its profit distributions are dividends (FA 2026). Consider whether a JV company or a JV contract without a separate entity suits better.

## 4. Traps
- Deducting "partner salary", interest on partner capital or commission – disallowed (s.55(b)).
- Treating the partner's share as exempt and leaving it out of the partner's return – it is included (s.31) and relieved (s.80).
- Using AY 2025-26 slab treatment for a firm in AY 2026-27 (flat 27.5% from FA 2026).
- Claiming the 25% bank-transfer rate for a firm or AOP in AY 2026-27 – not in the Act.
- A partner that is a company: the firm becomes a "company" for tax (FA 2026).
- Unregistered firm: valid for tax, but cannot sue (Partnership Act s.69) and banks/tenders ask for the registered deed.
- Dissolving without settling tax: all partners remain jointly and severally liable (s.256).

## 5. Examples
- `scenarios/sc13_partnership_firm.md`: firm total income BDT 6,000,000 (60 lakh), AY 2026-27 (income year 2025-26) – firm tax 1,650,000; after-tax shares 2,610,000 / 1,740,000; partners' tax after s.80 relief 307,664.23 / 133,858.27.
- AY 2025-26 (income year 2024-25): the same firm on the slab table – tax 1,365,000.

## 6. Conflicts
- **Partner's share – exempt or relieved?** `business_licences_other_entities.md` §1.2 says exempt under the Sixth Schedule `[verify para]`; the ITA English text (current to FA 2024) has s.31(1)(a) inclusion and s.80 average-rate relief `[V]`, and no Sixth Schedule paragraph for firm shares. Follow s.31 + s.80 unless a later amendment says otherwise `[verify FA 2026 / Act 89 text of s.80]`. Proposed for `reference/conflicts_to_confirm.md`.
- **s.80 base**: whether B is the gross share of the firm's total income or the after-tax share allocated under s.187(b) – the calculator uses the after-tax share `[verify NBR practice / Paripatra]`.
- **s.73 FA 2026 start year**: applied here from AY 2026-27 `[verify]`.

## 7. Sources
- Income Tax Act 2023, Authentic English Text, SRO 404-Law/2025 (current to FA 2024), ss.2, 31, 55, 73, 80, 140, 166, 187-192, 255-256 – https://nbr.gov.bd/uploads/acts/Income_tax_act_2023.pdf (read 2026-11-29) `[V]`.
- Finance Act 2026 (Act 96 of 2026) Sch.2 Part 1; Finance Act 2024 Sch.3 – via `reference/corporate_rates_by_ay.csv` `[V]`.
- Partnership Act 1932 (bdlaws act-157) `[V]`.
