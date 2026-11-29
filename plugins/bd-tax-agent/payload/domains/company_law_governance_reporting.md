---
scope: Company law – directors, meetings and resolutions, accounts, audit, annual return (Schedule X), RJSC event filings and deadlines, late fees and fines, Financial Reporting Act 2015 (public interest entities), foreign company reporting, strike-off and winding up
tax_years: not year-based; law as at 11 Nov 2026
status: created 2026-11-11; Companies Act 1994 sections [V] (bdlaws act-788 consolidated Bangla text, read 11 Nov 2026); Financial Reporting Act 2015 ss.2(8), 40 [V] (bdlaws act-1169); RJSC return-filing, fee, strike-off and winding-up pages [V-office]; FRC PIE thresholds [verify]
---
# Company governance and reporting

See `company_law_formation.md` for the law, the RJSC and the Bangla section-letter convention. The filing calendar is in `reference/company_filings_calendar.csv`. `tools/calc_company_law.py` gives deadlines and fees.

## 1. Rules

### 1.1 Directors `[V]`
- **Number**: public company and private subsidiary of a public company ≥ 3; other private ≥ 2; OPC: the sole shareholder, s.90, s.392E. Natural persons only, s.90(3).
- **Appointment**: members elect directors in general meeting; casual vacancies are filled by the board; the subscribers are directors until the first directors are appointed, s.91(1). In a **public** company at least one-third of the directors retire by rotation, s.91(2).
- **Consent**: written consent with the company (s.93(1)) and filed with RJSC within **30 days** (Form IX), otherwise the person may not act, s.93(2). Listing in a prospectus or articles needs prior consent and qualification-share undertaking, s.92 (fine up to BDT 2,000 for listing a non-consenting person).
- **Qualification shares** (if the articles require them): within 60 days of appointment; fine up to BDT 200 a day for acting without them, s.97.
- **Disqualification** (s.94): found of unsound mind by a court; undischarged insolvent; applied to be adjudged insolvent and pending; calls unpaid for 180 days after the last day for payment; minor. The articles may add grounds.
- **Vacation of office** (s.108): qualification shares not taken; unsound mind; adjudged insolvent; calls unpaid within 6 months; holding an office of profit without general-meeting consent (other than MD, manager, legal or technical adviser or banker); absent from three consecutive board meetings or all meetings for three months without leave; taking a loan in breach of s.103; acting in breach of s.105.
- **Removal**: a shareholder-director may be removed before the end of their term by **special resolution**, and another shareholder appointed by ordinary resolution for the rest of the term; the board cannot reappoint the removed director, s.106.
- **Loans to directors** (s.103): a company may not lend to, guarantee or give security for a director, a firm in which a director is partner, a private company in which a director is a director or member, or a public company whose management follows the director's directions. **Exception**: the lender is a bank, a private company that is not a subsidiary of a public company, or a holding company lending to its subsidiary, **and** the loan is sanctioned by the board, approved by the general meeting and shown separately in the balance sheet; in any case the total may not exceed **50% of the paid-up value of the shares held in the director's own name**. Breach: fine up to BDT 5,000 or 6 months' simple imprisonment, joint and several liability to repay, and the director's office falls vacant (s.108(1)(ছ)). `calc_company_law.director_loan_cap()`.
- **Interested directors**: disclose the nature of the interest at the board meeting (or the first meeting after the interest arises), or by a general notice for a named firm or company, s.130(1); fine up to BDT 5,000; contracts entered in a separate register open to members, s.130(3); interested directors may not vote, s.131 `[V heading]`. Board approval needed for certain contracts with directors, s.105 `[V heading]`.
- **Managing director**: a public company (or its private subsidiary) may not appoint as MD a person who is already MD or manager of another company without general-meeting consent; the Government may allow more than two, s.109. No MD term longer than **5 years** at a time; reappointment or extension for up to 5 years each time needs general-meeting consent, s.110. The MD works under the board's supervision, s.2(1)(ঠ).
- **Register of directors, managers and managing agents** at the registered office (full name, former names, address, nationality, occupation, other directorships), s.115(1); return and every change filed in the prescribed form within **14 days**, s.115(2) (Form XII; the RJSC page says 15 days).
- Compensation for loss of office is restricted, ss.111-114 `[V heading]`.

### 1.2 Meetings `[V]`
- **AGM** (s.81): one in every **calendar year**, not more than **15 months** after the previous one; the **first AGM within 18 months of incorporation** (no other AGM is then needed in the year of incorporation or the next year). The Registrar may extend the time by up to **90 days, but not beyond 31 December** of that year, on an application made within 30 days after the time expires; no extension for the first AGM. A member may apply to the court to call the AGM, s.81(2). Default: company and every officer at fault up to **BDT 10,000**, plus up to **BDT 250 a day** while it continues, s.82. `calc_company_law.agm_deadline()`.
- **Statutory meeting** (public companies limited by shares or by guarantee with share capital): 30-180 days after entitlement to commence business, with a certified statutory report sent 21 days before and filed with RJSC (Form VII); not for private companies, s.83.
- **Extraordinary general meeting on requisition**: holders of ≥ 1/10 of the paid-up capital carrying voting rights (or 1/10 of voting members if no share capital). If the directors do not take steps within 45 days, the requisitionists may convene the meeting, to be held within 3 months of the requisition; reasonable costs are recovered from defaulting directors' fees, s.84.
- **Notice** (s.85(1)): at least **21 days' written notice** for an AGM and for any meeting to pass a special resolution. Shorter notice needs written consent of all members entitled to attend and vote (AGM), or of members holding ≥ 95% of the voting power (other meetings). The notice states the place, time, date and business. All EGM business is **special business** except dividend, bonus shares, audit report approval, directors' and auditors' reports, rotation of directors and auditors' remuneration; documents supporting special agenda items must be open for inspection, with the time and place stated in the notice. Members holding **≥ 5%** of share capital may propose AGM agenda items. (Items (চ)-(জ) were added by Act 24 of 2020.)
- **Quorum and voting** (s.85(2), unless the articles provide otherwise): private company with ≤ 6 members – 2 members present; > 6 members – 3; other companies – 5. One vote per share; proxies allowed (not for s.28 associations or guarantee companies without share capital); any member may chair if elected. Poll demand: 5 members present, the chair, or holders of ≥ 1/10 of voting capital; in a private company, 1 member if ≤ 7 present, else 2, s.85(1)(গ).
- **Resolutions** (s.87): **extraordinary** – at least three-quarters of votes cast by members present in person or by proxy, at a general meeting whose notice stated the intention; **special** – same majority with at least **21 days' notice** (shorter notice if all members entitled to attend and vote agree). The chair's declaration on a show of hands is conclusive unless a poll is demanded.
- **Filing resolutions**: every special and extraordinary resolution printed or typed and filed with RJSC, certified by an authorised officer, within **15 days** (Form VIII); fine up to BDT 100 a day, s.88.
- **Minutes** of general and board meetings in minute books; signed minutes are evidence; general-meeting minute books at the registered office open to members at least 2 hours a day; copies within 7 days of request at BDT 10 per 100 words, s.89.
- Matters needing a **special resolution** include: change of name (s.11(6)), alteration of objects (s.12, plus court), alteration of articles (s.20), reduction of capital (s.59, plus court), removal of a director (s.106), conversion between private and public (ss.231-232 via the articles), voluntary winding up (s.287 `[V heading]`).

### 1.3 Accounts and audit `[V]`
- **Books of account** at the registered office (or elsewhere in Bangladesh for up to 6 months by board decision, notice to RJSC within 7 days): money received and spent, sales and purchases, assets and liabilities, and cost records for manufacturing, mining and similar companies; they must give a true and fair view. Branches keep their own books and send summaries at least every 3 months. **Keep books and vouchers for 12 years**, s.181.
- **Financial statements at the AGM**: balance sheet and profit and loss account (income and expenditure account for non-profits), audited, with the auditors' report read at the meeting, s.183(1), (3). The accounts period ends not more than **9 months before the AGM** (12 months if the company has business or interests abroad); the Registrar may extend by up to 3 months, s.183(2). The financial year may not exceed **15 months** (longer only with the Registrar's special permission), s.183(4). Form and content: Schedule 11 Part I (or a Government-approved form), true and fair view, s.185. `calc_company_law.accounts_period_ok()`.
- **Directors' report** attached to the balance sheet: state of affairs, transfers to reserves, recommended dividend, material changes after the year-end, changes in the nature of business, and **full explanations for every reservation, qualification or adverse remark in the auditors' report**; signed by the chairman if authorised, else by the directors who sign the balance sheet, s.184.
- **Filing**: three copies of the signed balance sheet and profit and loss account, with attachments, within **30 days of the AGM** (or of the last date on which the AGM should have been held), s.190(1). A private company files the balance sheet and profit and loss account separately, and outsiders may not inspect a private (non-subsidiary) company's profit and loss account. If the AGM did not approve the accounts or was not held, a statement of reasons is attached, s.190(2).
- **Auditors** (ss.210-219): appointed at each AGM until the next AGM; written consent needed; the company notifies the auditor within 7 days; the auditor tells RJSC within **30 days** whether they accept (Form 23B). A retiring auditor is reappointed unless disqualified, unwilling, or a resolution with special notice (s.211) appoints someone else – and removal is allowed only for death, incapacity, disqualification or dishonesty. If no auditor is appointed, the Government may appoint, and the company must notify the Government within 7 days (fine up to BDT 1,000), s.210(4)-(5). Only a **chartered accountant** (Bangladesh Chartered Accountants Order 1973) or a firm whose partners in Bangladesh all qualify; disqualified: officers and employees, their partners and employees, persons owing the company more than BDT 1,000 or guaranteeing such debt, and persons linked to a managing agent, s.212. Cost audit for prescribed industries, s.220 `[V heading]`.
- **Public interest entities** – Financial Reporting Act 2015 (Act 16 of 2015) `[V]`: s.2(8) defines a PIE as (a) a bank company, an issuer reporting to BSEC, a financial institution, a microcredit institution, an insurer, an entity whose annual revenue exceeded the threshold set by FRC gazette notification in the previous year, or an entity meeting two of: employees ≥ the number set by regulation, total assets above the FRC threshold, or total liabilities (excluding equity) above the FRC threshold; and (b) state-owned companies, statutory authorities and private-sector voluntary organisations meeting those criteria. **FRC thresholds** were set by notification (2020, with later changes); figures reported by the press differ, so do not use a number without reading the current notification `[verify]`. Under s.40, FRC issues financial reporting standards in line with IFRS/IAS and auditing standards in line with ISA; FRC may set a simplified framework for SMEs, s.40(4). **A PIE's financial statements may not be filed with RJSC unless prepared under the FRC standards**, Companies Act s.190(1A). RJSC and Bangladesh Bank do not accept a PIE's statements without a report from an **FRC-enlisted auditor** (FRA s.60, inserting s.38(1B) into the Bank Company Act) `[V]`.
- **OPC**: statements filed within 180 days of year-end, signed by the sole shareholder-director, s.392I; audit applies, s.392J.

### 1.4 Annual return (Schedule X) `[V]`
- Every company with share capital makes a list of members (past and present: names, addresses, nationality, occupation, shares held, transfers since the last return) and a summary (capital, shares taken up, calls, commissions, forfeited shares, share warrants, date the last AGM should have been held and whether it was, directors/manager/auditors with changes, and debts secured by registrable charges), in the Schedule 10 form ("Schedule X"), **within 21 days after the first or only general meeting of the year**, and files a signed copy with RJSC. The first return falls due within 18 months of incorporation, s.36(1)-(3).
- Signed by the MD and one director (or a director and the managing agent, manager or secretary), with a certificate that it is correct, s.36(3). A **private company** adds a certificate that it has not invited the public to subscribe and, if it has more than 50 members, that the excess are employees, s.36(4).
- Fine up to **BDT 200 a day** on the company and each knowing officer, s.36(5).

### 1.5 Event filings with RJSC
| Event | Form | Time limit | Section |
|---|---|---|---|
| Registered office situation or change | VI | 28 days | s.77(2) |
| Special/extraordinary resolution (name, objects, articles, conversion) | VIII | 15 days | s.88(1) |
| Increase in share capital or members | IV | 15 days of the resolution | s.56(1) |
| Consolidation, sub-division, conversion into stock | III | 15 days | s.54 (RJSC page) |
| Director's consent | IX | 30 days of appointment | s.93(2) |
| Directors, manager, managing agent – particulars or change | XII | 14 days (RJSC page: 15) | s.115(2) |
| Return of allotment | XV | 60 days | s.151(1) |
| Mortgage or charge created | XVIII | 21 days of creation | s.159(1) |
| Modification of a charge | XIX | 21 days | s.167(3) (RJSC page) |
| Satisfaction of a charge | XXVIII | 21 days | RJSC page `[verify section]` |
| Share transfer | 117 (instrument of transfer) | with the documents in s.38(3A) | s.38 |
| Auditor's acceptance | 23B | 30 days of notice of appointment | s.210(2) |
| Statutory report (public) | VII | before the statutory meeting | s.83 |
| Prospectus | – | before allotment (at least 3 days per RJSC page) | ss.138, 141 |
| Annual return | Schedule X | 21 days after the AGM | s.36 |
| Audited accounts (3 copies) | – | 30 days after the AGM | s.190 |
| OPC accounts | – | 180 days after year-end | s.392I |

- **Unregistered charges** over debentures, uncalled capital, immovable property, book debts, movables (other than stock in trade) or floating charges are **void against the liquidator and creditors** if not filed within **21 days**; the secured money becomes immediately repayable, s.159(1) `[V]`.
- RJSC also needs a **digital copy of the original memorandum and articles** with return filings `[V-office]`.

### 1.6 Fees, late fees and fines
- **Filing fee** BDT 200 per document filed in time (trade organisations 400, foreign companies 500) `[V-office]`.
- **Late filing** is allowed on payment of the late fee, but the late fee does **not** waive liability for the default, s.350 `[V]`. RJSC late fee: **BDT 500 per year or part** for a delay of up to 3 years, and **BDT 700 per year** for a delay beyond 3 years `[V-office]` (whether years 1-3 stay at 500 when the delay exceeds 3 years is not stated – the calculator charges 700 for every year `[verify]`).
- **Charges**: BDT 250 up to 5 lakh secured; + 200 per 5 lakh (or part) to 50 lakh; + 100 per 5 lakh above (foreign companies 400 / 300 / 200); inspection of the charge register BDT 500; registration of a receiver BDT 500 `[V-office]`. `calc_company_law.charge_filing_fee()`.
- **Fines** in the Act are per day of default for most filings (e.g. register of members BDT 100, s.34(2); annual return 200, s.36(5); capital increase notice 200, s.56(3); registered office 200, s.77(4); resolutions 100, s.88(4); share certificates 500, s.158(2); refusal notice 100, s.38(5)). Offences are tried by a magistrate of the first class and are non-cognizable; the Registrar need not appear in person when he is the complainant, s.393 `[V]`.

### 1.7 Foreign companies (Part X) `[V]`
- Within **30 days** of establishing a place of business in Bangladesh: certified charter/memorandum/articles (with Bangla or English translation), registered/principal office address, list of directors and secretary, names and addresses of persons resident in Bangladesh authorised to accept service, and the address of the principal place of business in Bangladesh, s.379(1). Changes: return within the prescribed time, s.379(3).
- **Every calendar year**: balance sheet and profit and loss account (and group accounts for a holding company) in the form required for a Bangladesh company, plus a profit and loss account for the Bangladesh business; **3 copies** filed with RJSC, s.380 (the Government may exempt or modify). Name, country of incorporation and limited liability shown at each place of business and on documents, s.381 `[V heading]`.

### 1.8 Strike-off and winding up
Full closure checklist across RJSC, NBR, labour, Bangladesh Bank and licences: `business_closure_exit.md`.
- **Strike-off of defunct companies** (s.346) `[V]`: if the Registrar has reasonable cause to believe a company is not carrying on business (for example, long-unfiled annual returns `[V-office]`), the Registrar writes to it. If there is no reply within 30 days, a registered letter follows within 14 days warning of Gazette notice. If the company replies that it is not operating, or does not reply within 30 days of the second letter, the Registrar publishes a Gazette notice that the name will be struck off and the company dissolved after **90 days** unless cause is shown. Separately, the court may declare a dissolution void, s.340 `[V heading]`.
- **Winding up** (Part V) `[V]`: by the court (ss.241-285; petition by the company, creditors, contributories or the Registrar; the order is filed with RJSC within 30 days per the RJSC page), **voluntary** (ss.286-315) or voluntary under court supervision (ss.316-321).
  - **Members' voluntary winding up**: before the resolution the directors make a **declaration of solvency** (debts paid within at most 3 years per the RJSC page) and file it with RJSC (s.290).
  - **Creditors' voluntary winding up**: no declaration; a creditors' meeting is held (s.298).
  - Notice of the resolution in the Gazette and a newspaper within 10 days `[V-office]`. The liquidator files the final account and the return of the final meeting within a week. The company is dissolved **3 months after the return is registered**, unless the court extends `[V-office; ss.296, 305 headings V]`.
- RJSC fee schedule for winding up: see the RJSC page "অবসায়নের জন্যে ফি" `[not read]`.

## 2. Calculations
- `calc_company_law.agm_deadline`, `accounts_period_ok`, `filing_deadline`, `filing_fee`, `charge_filing_fee`, `director_loan_cap`.

## 3. Planning
- **Year-end and AGM**: with a 30 June year-end (matching the income year), the AGM must fall by 31 March to meet the 9-month rule (s.183(2)) and within the calendar year (s.81). The company income-tax return date (ITA s.170(2): 15th day of the 9th month after year-end, or 15 September if earlier – `returns_tin_psr_deadlines.md`) usually forces the audit to finish first, so plan the AGM soon after the audit.
- **Director loans**: in a private company, keep any director loan within 50% of the paid-up value of their shares, with board sanction, general-meeting approval and balance-sheet disclosure (s.103). The income-tax side (deemed income, the loan PSR rule) is in `business_income_deductions.md` and `returns_tin_psr_deadlines.md` `[verify cross-reference]`.
- **Charges**: lenders insist on Form XVIII within 21 days; diarise it; after 21 days the charge is void against the liquidator and creditors (s.159), and rectification of the register goes through s.171 `[V heading; procedure verify]`.
- **PIE status**: check revenue, assets, liabilities and headcount against the current FRC notification each year. PIEs need FRC-enlisted auditors and full IFRS.

## 4. Traps
- Holding the AGM in January for the previous calendar year does not count; the AGM belongs to the calendar year in which it is held (s.81(1)).
- Late fees do not cure the offence (s.350); RJSC may still prosecute.
- Schedule X must state the date the last AGM should have been held and whether it was held (s.36(2)(c)(10)), so a missed AGM shows on the public record.
- Removing an auditor at an AGM is limited to death, incapacity, disqualification or dishonesty (s.210(3) proviso).
- Directors who miss three consecutive board meetings without leave vacate office automatically (s.108(1)(চ)).

## 5. Examples
- Last AGM 30 Nov 2025 → the 2026 AGM must be held by 31 Dec 2026 (15 months would allow 28 Feb 2027, but the calendar-year rule controls) – `agm_deadline("…", "2025-11-30", year=2026)`.
- Accounts to 30 Jun 2026 may be laid at an AGM up to 30 Mar 2027 (9 months); an AGM on 15 Apr 2027 needs a Registrar extension – `accounts_period_ok`.
- Schedule X filed 2 years late: BDT 200 filing fee + BDT 1,000 late fee (`filing_fee(400)`), with the s.36(5) fine still possible.

## 6. Conflicts
- Form XII: 14 days in s.115(2) vs 15 days on the RJSC page `[verify]`.
- Late-fee reading for delays above 3 years `[verify]`.
- FRC PIE thresholds: press figures differ (e.g. a revenue threshold of BDT 5 crore, and a liabilities threshold of BDT 1 crore in one report); the notification text has not been read `[verify]`.
- Draft Third Amendment (Aug 2026) would extend several filing deadlines and allow electronic registers `[S-press; not law]`.

## 7. Sources
- Companies Act 1994 (bdlaws act-788, 11 Nov 2026): ss.34, 36, 81-89, 90-97, 103, 106, 108-110, 115, 130, 151, 158-159, 181, 183-185, 190, 210, 212, 346, 350, 379-380, 392I-392J, 393 `[V]`.
- Financial Reporting Act 2015 (bdlaws act-1169): ss.2(8), 40, 60 `[V]`.
- RJSC (roc.gov.bd): return-filing page (13 Aug 2015 update), return-filing fee page (26 Jul 2023), strike-off page, winding-up page (8 Sep 2015) `[V-office]`.
