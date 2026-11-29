---
scope: Anti-money laundering and beneficial ownership for businesses in Bangladesh – who is a reporting organisation, KYC, record-keeping and suspicious-transaction reporting duties, penalties and officers' liability, BFIU; beneficial-ownership disclosure (company register status, bank/KYC collection, nominee and benami rules)
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; Money Laundering Prevention Act 2012 ss.2(ব), 2(য), 4, 25, 27 [V] (bdlaws act-1088, consolidated); Bank Company Act s.14A(2)-(3) [V]; Land Reform Act 2023 s.5 [V]; Companies Act 1994 s.37 [V heading]; draft Companies (Third Amendment) Act 2026 [S-press]; Anti-Terrorism Act 2009 and its 2026 amendment, MLP Rules and BFIU circulars not yet read [verify]
---
# Anti-money laundering and beneficial ownership

## 1. Rules

### 1.1 Reporting organisations – MLPA 2012 s.2(ব) `[V]`
- Banks; financial institutions; insurers; money changers; money or value remitters; other Bangladesh Bank-licensed businesses.
- Stock dealers and brokers, portfolio managers and merchant bankers, custodians, asset managers.
- Non-profit organisations, NGOs, and cooperative societies that take deposits or lend.
- **Real estate developers and agents** (s.2(ভ)); **dealers in precious metals or stones**; **trust and company service providers**.
- **Lawyers, notaries, other legal professionals and accountants**.
- Any other body Bangladesh Bank notifies with Government approval.
- An ordinary manufacturer (e.g. pharma) is **not** a reporting organisation. Its banks, insurers, auditors and lawyers are, and they will run KYC on it. Its own NGO or foundation, a real-estate arm or a jewellery business would be.

### 1.2 Duties of reporting organisations – s.25(1) `[V]`
- Keep accurate and complete **customer identification (KYC)** information while the account runs.
- Keep account and transaction records for at least **5 years after the account closes**.
- Provide records to the **Bangladesh Financial Intelligence Unit (BFIU)** on request.
- Report **suspicious transactions** (s.2(য)) to BFIU promptly on their own initiative. A suspicious transaction is one that deviates from the normal pattern, may involve proceeds of crime or terrorist financing, or is described in Bangladesh Bank instructions.
- Further duties under rules and BFIU circulars: customer due diligence, beneficial-owner identification, PEP screening, cash transaction reports `[verify thresholds in BFIU circulars]`.

### 1.3 Penalties `[V]`
- **Money-laundering offence** (s.4(2)): **4-12 years'** imprisonment plus a fine of **twice the value of the property** or **BDT 10 lakh**, whichever is higher. Attempt, abetment and conspiracy are covered. `calc_ip.ml_offence_fine()`.
- **Reporting organisation in breach** (s.25(2)): BFIU or the regulator may fine **BDT 50,000 to 25 lakh** and cancel or suspend the licence of the organisation, a branch or an agent, or refer it to the licensing authority. The regulator shares liability for supervisory failure (s.25(4)).
- **Entities** (s.27): every owner, director (including partners and board members), manager, secretary, officer or representative **directly involved** is deemed guilty unless they prove lack of knowledge or due diligence.
- Other offences: breaching a freeze or attachment order (s.5), tipping off (s.6), obstructing an investigation (s.7), false information (s.8). Offences are cognisable, non-compoundable and non-bailable (s.11). Property may be frozen, attached and confiscated (ss.14-17).

### 1.4 Beneficial ownership (BO)
- **Company register**:
  - The Companies Act 1994 has **no beneficial-ownership register in force**. Trusts are not entered on the members' register (s.37).
  - The **draft Companies (Third Amendment) Act 2026** (consultation Aug 2026) proposes BO disclosure to RJSC, information sharing with law enforcement, mandatory company secretaries for large companies and higher penalties `[S-press]` (#52).
  - Some online guides claim a 14-day RJSC BO filing already applies. That is wrong as at Nov 2026 (`company_law_ownership_change.md`).
- **In practice BO is collected through KYC**: banks, AD banks (for FDI inflows, share transfers to non-residents and dividend remittance) and Invest Bangladesh ask for the ultimate beneficial owners, usually at a **10% or 20%** threshold per BFIU guidance `[verify current threshold]`.
- **Sector rules that already bite**:
  - bank share buyers must declare they are not nominees or benami, and a false declaration forfeits the shares to Bangladesh Bank (Bank Company Act s.14A(2)-(3));
  - **benami** transactions in immovable property are prohibited (Land Reform Act 2023 s.5);
  - finance companies apply related-party aggregation under s.10.
- **Tax**: individuals file wealth statements (IT-10B) listing shareholdings. Nominee holdings belong to the beneficial owner for tax `[verify]` (`surcharge_wealth_environment.md`).

### 1.5 Related laws not yet in the KB
- Anti-Terrorism Act 2009 (with the 2026 amendment, act-1657): terrorist financing and UN sanctions screening.
- MLP Rules 2019 and BFIU Master Circulars (sector KYC, CTR thresholds).
- Personal Data Protection Act 2026 (act-1692) and Cyber Security Act 2026 (act-1710): affect KYC data handling.

## 2. Calculations
- `calc_ip.ml_offence_fine(property_value)`, `calc_ip.reporting_org_fine_range()`.

## 3. Planning
- **Onboarding the investor**: prepare a BO chart up to natural persons, with certified constitutional documents, passports and source-of-funds evidence for the AD bank, Invest Bangladesh and RJSC. Expect to repeat this for every bank account and for FX remittances.
- **Group policy**: if the group includes a reporting organisation (NGO or foundation, real estate, a captive finance arm), appoint a compliance officer and set up KYC, STR and 5-year record-keeping.
- **Board protection** (s.27): minute AML due diligence. A director's defence is lack of knowledge or reasonable efforts.
- Track the Third Amendment: once enacted, existing companies will likely have to file BO details within a set period.

## 4. Traps
- Nominee shareholders hiding the real owner: banks may refuse or close accounts, and for banks and land the holding is void or forfeited.
- Cash-heavy transactions and round-tripping of FDI: suspicious-transaction reporting and freezing.
- Assuming an RJSC BO filing is due now (it isn't), or ignoring it once the amendment passes.

## 5. Examples
- Laundered property of BDT 3 lakh: minimum fine BDT 10 lakh (`ml_offence_fine(300_000)`). Property of BDT 50 lakh: fine BDT 1 crore.
- A real-estate subsidiary that misses STR filing: BFIU fine BDT 50,000-25 lakh plus licence action.

## 6. Conflicts
- #52 Beneficial-ownership filing at RJSC: none in force (Companies Act; draft Third Amendment 2026 not enacted) vs online guides claiming a current 14-day filing `[S-press]`.

## 7. Sources
- Money Laundering Prevention Act 2012 (bdlaws act-1088, consolidated) `[V]`; Bank Company Act 1991 s.14A; Land Reform Act 2023 s.5 `[V]`.
- Financial Express on the draft Companies (Third Amendment) Act 2026; Open Ownership country page `[S-press]`.
