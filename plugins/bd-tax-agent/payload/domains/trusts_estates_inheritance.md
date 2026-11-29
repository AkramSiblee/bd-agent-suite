---
scope: Trusts (private, public/charitable, religious), funds, waqf, income of deceased persons and their legal representatives, estates in administration, inheritance (no estate duty; gift tax; capital gains on inherited assets), succession certificates and transfer of a deceased person's shares and securities
tax_years: AY 2025-26 (income year 2024-25) and AY 2026-27 to 2030-31 (income years 2025-26 to 2029-30)
status: created 2026-11-29; ITA 2023 ss.2(9), 2(38), 2(42)-(43), 2(45)(d), 140, 194, 227, 252-253 and Sixth Schedule Part 1 paras 11, 12, 15 read in the NBR Authentic English Text (current to FA 2024) [V]; Trusts Act 1882 s.3, Waqfs Ordinance 1962 ss.47, 52, 56, 71, Succession Act 1925 ss.370, 372, 381 (bdlaws) [V]; rates from reference/corporate_rates_by_ay.csv [V]
---
# Trusts, estates and inheritance

Calculator: `tools/calc_entities.py` (`trust_tax`, `entity_tax("trust"|"fund", ...)`). Gift tax: `gift_tax.md`. Capital gains: `capital_gains.md`. NGOs and charities run as societies or companies: `nonprofit_ngo_charities.md`.

## 1. Rules
### 1.1 What a trust is
- **Trust law**: a trust is "an obligation annexed to the ownership of property, and arising out of a confidence reposed in and accepted by the owner, or declared and accepted by him, for the benefit of another, or of another and the owner"; the parties are the author, trustee and beneficiary, and the document is the instrument of trust (Trusts Act 1882 s.3) `[V]`. Public charitable and religious trusts: Charitable Endowments Act 1890 and Charitable and Religious Trusts Act 1920 (bdlaws act-63, act-119) `[V titles; provisions not read – verify]`. Many statutory welfare trusts exist under their own Acts (e.g. Prime Minister's Education Assistance Trust Act 2012) `[V titles]`.
- **Tax definition**: "trust" = a trust under the Trusts Act 1882, including a trust as defined in the Specific Relief Act 1877; but where a trust is set up as a prerequisite for forming or managing a company or fund, the **company or fund is the taxable entity, not the trust** (s.2(38)) `[V]`. "Fund" = a fund created or recognised under any Act or rule (s.2(42)) `[V]`.
- **Person and residence**: a trust or fund is a "person" (artificial juridical person, s.2(69)) and is resident if created under a Bangladeshi Act or controlled and managed wholly in Bangladesh (s.2(45)(d)) `[V]`.
- **Charitable purpose** (s.2(43)) `[V]`: relief of the poor, education relief, medical relief; and advancement of any other object of general public utility only if approved by the Commissioner of Taxes **and** not engaged in trade, commerce or business, or in rendering services for consideration above **BDT 1 crore** a year (FA 2024 raised this from 20 lakh).

### 1.2 How a trust is taxed
- **Rate**: AY 2026-27 to 2030-31 (income years 2025-26 to 2029-30) – **27.5%**, no bank-transfer reduction (FA 2026 Sch.2 Part 1, row `trust_aop_firm`) `[V]`. AY 2025-26 (income year 2024-25) – trusts and funds 27.5%, or 25% with full bank transfers (FA 2024 Sch.3) `[V]`. Capital gains of trusts: 15% (Seventh Schedule, Act 89 of 2026) `[V]`. Dividends paid to trusts: 20% withholding (Withholding Tax Rules 2026 rule 5 item 21) `[V]`.
- **Representative assessment** (s.252) `[V]`: trustees appointed under a written instrument (testamentary or otherwise), **including a valid deed of waqf**, who receive income for the benefit of any person, are the "representative" for that income – subject to the same duties as if they received it beneficially, assessable in their own name and deemed the assessee (s.252(1), (4)(c)). Guardians and trustees for minors or persons of unsound mind, the Administrator-General, the Official Trustee and court receivers are also representatives (s.252(4)(a)-(b)). The beneficiary can still be assessed directly (s.252(3)), but not twice on the same income (s.252(2)).
- **Which rate on a private trust** – the flat trust rate, or the beneficiary's position under the "as if received beneficially" rule in s.252(1)(a) – is not settled in the KB `[verify NBR practice]`. The calculator uses the flat trust rate.
- **Exclusions (Sixth Schedule Part 1)** `[V]`:
  - para 11 – income from house property held under trust **wholly for charitable or religious purposes** (not private bodies registered with the NGO Affairs Bureau), if applied to those purposes, or accumulated for up to 10 years and invested in Government securities, Post Office savings or banks at least 51% Government-owned;
  - para 12 – donations and grants received by approved religious or charitable institutions and spent on those purposes, or by persons approved by the NGO Affairs Bureau;
  - para 15 – a beneficiary's **share of trust or fund income already taxed** in the trust or fund;
  - para 6-7 – recognised/approved provident, superannuation, pension and gratuity funds (Second Schedule approval; `employment_benefits_funds.md`); para 10 – BSEC-recognised mutual funds, AIFs, REITs and ETFs.
- **Returns and withholding**: trusts and funds file **IT-11CHA (2023)** (`returns_tin_psr_deadlines.md`) `[V]`; they are "specified persons" that must withhold tax at source (s.140(3)(a)) `[V]`. A charitable institution with only exempt income is outside the s.166(1)(d) "exempt income" return trigger (s.166(1)(d) excludes institutions established solely for charitable purposes) `[V]`; other triggers in s.166 still apply.
- **Audit**: trusts with gross receipts above BDT 5 crore – audited statements (AY 2025-26 text); from the FA 2026 s.73 substitution trusts read as AJPs: audit above BDT 10 crore turnover or 5 crore capital, otherwise a certified computation sheet `[verify how trusts are classed]` – `calc_entities.audit_requirement()`.

### 1.3 Waqf
- **Waqfs Ordinance 1962** (bdlaws act-326) `[V]`:
  - every waqf must be **enrolled** with the Administrator of Waqfs; the mutawalli applies with the waqf deed and particulars of properties, gross annual income and amounts set apart for religious and charitable purposes (s.47);
  - annual **accounts** to the Administrator before 15 July for the year to 30 June (first statement before 15 September after enrolment) (s.52); audit (s.53);
  - **5% annual contribution** of net available income to the Administrator's office (s.71(1)), reducible or remissible if income falls (s.71(2)), a first charge recoverable as a public demand (s.71(4));
  - no sale, gift, mortgage, exchange or lease over 5 years of waqf immovable property without the Administrator's prior sanction; otherwise voidable within 4 months of knowledge or 3 years, whichever is later (s.56).
- **Tax**: a mutawalli under a valid waqf deed is a representative assessee (s.252(4)(c)) `[V]`; a waqf wholly for religious or charitable purposes uses Sixth Schedule para 11/12 `[V]`. A waqf-al-al-aulad (family waqf) is taxed like a private trust `[verify]`.

### 1.4 Death: the deceased's income and the legal representative
- **Legal representative** = as in CPC 1908 s.2(11) (s.2(9)); for s.194 it includes an executor, administrator and anyone administering the estate (s.194(4)) `[V]`.
- **s.194** `[V]`: the legal representative must pay any tax the deceased would have paid, in the same way, and is deemed an assessee after a DCT notice; proceedings against the deceased continue against the representative from the stage reached, and new proceedings can be started; liability is **limited to the estate** (s.194(3)).
- **Refunds** due to a deceased person are claimed by the legal representative (s.227) `[V]`.
- **Dissolved or discontinued firms**: the legal representative of a deceased partner is jointly and severally liable with the other partners (s.256) `[V]`.
- **Return for the year of death**: file for the deceased's income up to the date of death in the deceased's TIN; income of the estate after death belongs to the estate/heirs `[verify NBR practice on the estate's TIN]`.
- **Losses**: a successor may use a predecessor's business losses on inheritance (s.70 as amended by FA 2026) `[V]`.

### 1.5 Inheritance and gifts
- **No estate or inheritance duty**: no estate-duty law appears on the bdlaws index of laws in force (checked 2026-11-29) `[verify repeal instrument of the Estate Duty Act 1950]`.
- **Inheritance is not income**: since FA 2024, "income" includes the acquisition of an asset (s.2(13)(g)), except an asset that is natural, self-created, obtained by foreclosure, **acquired by inheritance, will, bequest or trust**, or by exchange or purchase `[V]`. Keep the succession papers to prove the source.
- **Gift tax**: gifts by **will** and gifts in contemplation of death are exempt (Gift Tax Act 1990 s.4(1)) `[V]` – see `gift_tax.md`. Lifetime transfers of property into a trust may be gifts `[verify]`.
- **Assets received by inheritance**: in the heir's return as assets (wealth statement) with the source shown as inheritance `[verify form line]`; gifts from spouse, parents, children and (A89) full siblings shown in both returns are excluded (Sixth Schedule para 35) `[V]`.
- **Capital gains on later sale**: cost = **fair market value on the date the heir acquired the asset** – applies to assets acquired under a gift, bequest or will, by succession, inheritance or devolution, under a revocable or irrevocable trust, on a liquidation or on a partition of a firm, AOP or HUF (s.58, `capital_gains.md`) `[V]`. Whether passing an asset by inheritance is itself a "transfer" for capital gains is not addressed in the KB `[verify s.2 "transfer"]`.
- **Land and stamp**: mutation (namjari) into the heirs' names; an heir-to-heir **heba** between close relatives pays stamp duty BDT 1,000 (`land_stamp_registration.md`) `[V]`.

### 1.6 Succession certificates (debts and securities)
- **Succession Act 1925 Part X** (bdlaws act-138) `[V]`: a **succession certificate** from the **District Judge** is needed to collect a deceased person's **debts and securities** – Government securities, shares and debentures of a company, local-authority securities (s.370). The petition states the date of death, residence, family and near relatives, the petitioner's right, absence of impediment, and the debts and securities claimed (s.372). The certificate is conclusive against debtors and companies, and gives them full indemnity for payments in good faith (s.381).
- **Shares in a company**: the company registers the transmission to the legal representative or heirs (Companies Act; `company_law_ownership_change.md`) on the succession certificate, probate or letters of administration `[V for the transmission rule in that file]`. Banks and BO accounts ask for the same.

## 2. Calculations
- `calc_entities.trust_tax(ay, gross_income, charitable_house_property_applied, donations_spent_by_approved_institution)` – excludes paras 11-12 and taxes the rest at the trust rate.
- `calc_entities.entity_tax("trust"|"fund"|"ajp", ay, income)` – flat rate by year.
- Capital gain on an inherited asset: `calc_capital_gains.gain(consideration, cost=FMV at inheritance)` then `capital_gains_tax`.
- Gift tax on lifetime gifts: `calc_gift.gift_tax`.
- Waqf contribution: 5% x net available income (arithmetic; no calculator).

## 3. Planning
- Choose the vehicle by purpose: a charitable trust or waqf for property-based charity (para 11), a society or s.28 company for an operating NGO (`nonprofit_ngo_charities.md`), a company for anything trading.
- Charitable status needs Commissioner approval for "general public utility" objects and stops if service receipts exceed BDT 1 crore a year (s.2(43)).
- Accumulating charitable property income: keep it within 10 years and in the listed Government instruments (para 11).
- Estates: record FMV of every asset at the date of death (valuation report) – it becomes the heirs' cost for capital gains.
- Shares and securities: start the succession certificate early; companies and banks will not transfer without it (or probate/letters of administration).

## 4. Traps
- Treating a trust behind a company or fund (s.2(38) proviso) as a separate taxpayer.
- Assuming "charitable" covers any public-utility object without Commissioner approval or with large fee income.
- Transferring waqf land without the Administrator's sanction – voidable (Waqfs Ordinance s.56).
- Missing the waqf 15 July accounts or the 5% contribution – a first charge recoverable as public demand.
- Using the deceased's original cost as the heir's capital-gains cost (it is FMV at inheritance).
- Assuming the legal representative is personally liable beyond the estate (s.194(3) limits it).

## 5. Examples
- Trust, AY 2026-27 (income year 2025-26): gross income BDT 5,000,000 of which 1,200,000 is para 11 charitable house-property income applied -> taxable 3,800,000; tax 1,045,000 (27.5%). Beneficiaries exclude their share of the taxed balance (para 15).
- Waqf with net available income BDT 800,000 -> contribution 40,000 (5%).

## 6. Conflicts
- Private trust rate: flat 27.5% (Sch.2 row) vs the beneficiary-based reading of s.252(1)(a) `[verify]`.
- Estate Duty Act 1950: not on the bdlaws index – repeal instrument not identified `[verify]`.

## 7. Sources
- Income Tax Act 2023, Authentic English Text (SRO 404-Law/2025, current to FA 2024): ss.2(9), 2(38), 2(42)-(43), 2(45), 140, 166, 194, 227, 252-253, Sixth Schedule Part 1 – nbr.gov.bd (read 2026-11-29) `[V]`.
- Trusts Act 1882 s.3 (bdlaws act-47); Waqfs Ordinance 1962 ss.47, 52, 56, 71 (act-326); Succession Act 1925 ss.370, 372, 381 (act-138) – bdlaws, read 2026-11-29 `[V]`.
- Gift Tax Act 1990 – `gift_tax.md` `[V]`.
