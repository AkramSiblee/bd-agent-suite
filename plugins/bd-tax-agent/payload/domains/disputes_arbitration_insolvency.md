---
scope: Commercial (non-tax) disputes and insolvency in Bangladesh – choosing the forum (arbitration, the new Commercial Courts, civil courts, Artha Rin courts for bank debt), arbitration procedure and challenge, enforcement of domestic and foreign awards and foreign judgments, cheque dishonour, recovery by banks, winding up by the court, personal and firm bankruptcy. Tax appeals and ADR are in appeals_adr_courts.md
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; Arbitration Act 2001 ss.3, 7A, 42-48, 55 [V]; Commercial Courts Act 2026 (Act 23 of 2026) ss.2-10 [V]; Artha Rin Adalat Ain 2003 ss.12, 22, 34, 41 [V]; Bankruptcy Act 1997 ss.4, 9, 11, 12 [V]; Companies Act 1994 ss.241-245 [V]; Negotiable Instruments (Amendment) Act 2026 [V]; CPC s.44A and CPC (Amendment) Act 2026 [V]; Limitation Act schedule [verify – not in the bdlaws print text]
---
# Commercial disputes, enforcement and insolvency

## 1. Rules

### 1.1 Choosing the forum
| Dispute | Forum | Notes |
|---|---|---|
| Contract with an arbitration clause | Arbitral tribunal (Arbitration Act 2001); courts support | Seat in Bangladesh: the Act applies in full. Seat abroad: only ss.45-47 (foreign award enforcement) apply (s.3) |
| Commercial dispute without arbitration | **Commercial Court** (Commercial Courts Act 2026) | District/Additional District Judges; set up and given territories by notification `[verify which courts are notified]` |
| Bank or financial institution recovering a loan | **Artha Rin Adalat** (exclusive) | Excluded from Commercial Court jurisdiction |
| Dishonoured cheque | Criminal court under NI Act s.138 | Over BDT 5 lakh: Joint Sessions Judge; otherwise Magistrate (s.141(c), 2026) |
| Company insolvency | High Court Division (company bench) – winding up | Companies Act ss.241-245 |
| Individual or firm insolvency | District Judge (Bankruptcy Act 1997) | Bankruptcy Act s.4 |
| Competition, consumer or IP disputes | Commission / IP courts; IP contract claims go to the Commercial Court | `business_restrictions.md`, `intellectual_property.md` |

### 1.2 Commercial Courts Act 2026 (Act 23 of 2026, 10 Apr 2026) `[V]`
- **"Commercial dispute"** (s.2(ঘ)) covers:
  - ordinary transactions of merchants, bankers and financiers, and commercial documents;
  - import/export; aircraft; shipping and carriage; construction and infrastructure contracts and tenders;
  - leases of business property; franchise, distribution, licensing, management, consultancy, joint venture and shareholder agreements;
  - outsourcing and financial-service agreements; agency and partnership; technology development;
  - **IP rights and domain names**; sale of goods and services; natural-resource and spectrum contracts; insurance;
  - **arbitration agreements, proceedings and awards**; payment-systems transactions.
  - Excluded: the HCD's original jurisdiction and Artha Rin matters.
  - A Government party or secured land does not make it non-commercial.
- **Pre-suit mediation** (s.7(1)): required before filing if rules exist and no urgent interim relief is sought. Mediation is also possible after filing by consent (s.7(2)).
- **Procedure**:
  - civil-procedure rules with special provisions (s.9); interest claims must be pleaded in detail;
  - a suit-management hearing after the written statement;
  - at most **3 adjournments**;
  - the **final hearing must finish within 90 days** of the date it is fixed (s.9(6));
  - **summary judgment** on application after summons, heard within **15 days** (s.10).
- **Appeal** (s.6): only against the final judgment (revision and review are available for other orders), to the HCD within **60 days**.

### 1.3 Arbitration Act 2001 `[V]`
- **Scope** (s.3): the whole Act applies to Bangladesh-seated arbitrations; for foreign-seated ones, only the enforcement provisions (ss.45-47).
- **Court support**:
  - s.7: courts must refer parties to arbitration;
  - **s.7A**: interim measures before or during arbitration until enforcement. The **High Court Division** handles international commercial arbitration; the District Judge handles others.
  - Tribunals may also order interim measures (s.21) and rule on their own jurisdiction (s.17); the clause is separable (s.18).
- **Award**: final and binding (s.39).
  - **Set-aside** application within **60 days** of receiving the award (s.42): the District Judge for domestic awards; the HCD for international commercial arbitration seated in Bangladesh. Grounds are Model Law-style (s.43): incapacity, invalidity, no proper notice, excess of jurisdiction, improper composition, non-arbitrability, public policy.
  - After that window, the award is **enforced as a court decree** (s.44).
- **Foreign awards** (ss.45-46): binding and enforceable as a decree on application, refused only on New York Convention-type grounds (s.46). The Government notifies "specified states" (s.47). Bangladesh acceded to the New York Convention in 1992 `[S – verify accession date]`.
- **Appeals** (s.48) to the HCD against set-aside or enforcement decisions. The Limitation Act applies to arbitrations (s.55).
- **Institutions**: Bangladesh International Arbitration Centre (BIAC) in Dhaka; SIAC/ICC are often chosen for foreign-seated arbitration `[S]`.

### 1.4 Foreign court judgments `[V]`
- CPC s.44A: money decrees of **superior courts of Government-notified reciprocating territories** can be executed by a District Court on a certified copy, subject to the s.13 exceptions. The UK was removed from the text in 2003, so the list depends on notification `[verify current list]`.
- Judgments from non-reciprocating countries (e.g. Canada `[verify]`) need a fresh suit on the judgment. **Choose arbitration for cross-border contracts.**

### 1.5 Recovery by banks – Artha Rin Adalat Ain 2003 `[V]`
- Exclusive court for financial institutions' loan recovery.
- The lender must first **sell pledged or lien security** in its possession and adjust the proceeds before suing (s.12).
- **Mediation** after the written statement (s.22).
- **Civil detention of the debtor for up to 6 months** to compel payment (s.34).
- **Appeal** (s.41):
  - decree over **BDT 50 lakh**: HCD within **60 days**; otherwise the District Judge within **30 days**;
  - a defendant must deposit **50%** of the decree (less any 10% already deposited under s.19(3));
  - an FI appellant pays no deposit.
  - `calc_disputes.artha_rin_appeal()`.

### 1.6 Cheque dishonour – NI Act s.138 `[V partly]`
- Trial forum by face value (s.141(c), substituted by the 2026 Act): **over BDT 5 lakh**, Joint Sessions Judge; otherwise Magistrate.
- Notice and filing time limits and penalties under ss.138-141 are not transcribed here `[verify]`.

### 1.7 Winding up by the court – Companies Act 1994 `[V]`
- **Grounds** (s.241) include:
  - a special resolution;
  - failure to file the statutory report or hold the statutory meeting;
  - no business within 1 year of incorporation, or business suspended for 1 year;
  - members below 2 (private) or 7 (public);
  - **inability to pay debts**;
  - just and equitable grounds.
- **Deemed inability to pay** (s.242(1)(a)): a debt **over BDT 5,000** unpaid **3 weeks** after a written demand at the registered office. Also an unsatisfied execution, or proof to the court's satisfaction. `calc_disputes.company_statutory_demand()`.
- **Petitioners** (s.245): the company, creditors (including contingent ones), contributories (with limits) or the Registrar.
- The HCD may send the rest of the proceedings to a District Court (s.243).
- Voluntary winding up: `business_closure_exit.md`.
- **No corporate rescue law** (administration, scheme-based moratorium): schemes of arrangement under the Companies Act and the Bank Resolution Act 2026 (banks only) are the main tools `[verify]`.

### 1.8 Bankruptcy Act 1997 (individuals and firms) `[V]`
- Bankruptcy court: the District Judge (s.4).
- **Acts of bankruptcy** (s.9) include transferring property (including benami holdings in the names of spouse or children) to defeat creditors.
- **Who is covered** (s.11): residents, people with a principal business office in Bangladesh, or those who lived or worked here in the last year. Government bodies are excluded (s.11(2)).
- **Creditor's petition** (s.12): debt **at least BDT 5 lakh** (jointly for several creditors) **and** an act of bankruptcy within the **year before** filing. Secured creditors must state the security's value.
- Companies are wound up under the Companies Act, not this Act.

### 1.9 Civil Procedure Code (Amendment) Act 2026 (effective retrospectively from 8 May 2025) `[V]`
- Plaint facts must be proved by **affidavit** (s.26(2)).
- Compensatory costs for false or vexatious claims raised (s.35A "twenty" → "fifty") `[verify amount basis]`.
- Courts can direct law enforcement to assist execution (new s.94A). Summons may be served by **SMS, voice call or instant messaging** (O.V r.9(3)).

### 1.10 Limitation
- The Limitation Act 1908 schedule sets the periods: contract claims are generally 3 years; execution of decrees 12 years `[verify – schedule not in the bdlaws print text]`.

## 2. Calculations
- `tools/calc_disputes.py`:
  - `award_set_aside_deadline()`, `arbitration_forum()`;
  - `commercial_court_appeal_deadline()`, `artha_rin_appeal()`;
  - `company_statutory_demand()`, `bankruptcy_creditor_petition()`, `cheque_case_court()`.

## 3. Planning
- **Cross-border contracts** (supply, licence, JV, shareholder agreements): use arbitration with a clear seat. A foreign seat (Singapore, London) gives enforcement in Bangladesh under s.45. A Bangladesh seat keeps s.7A interim relief from the HCD. Name institutional rules, the language and the number of arbitrators.
- **Local disputes**: the Commercial Court with mediation first; plead interest in detail; use summary judgment for unpaid invoices.
- **Credit control**: get post-dated cheques and personal guarantees. A cheque case over BDT 5 lakh goes to the Joint Sessions Judge. Serve a s.242 demand (over BDT 5,000, 3 weeks) as leverage before a winding-up petition.
- **Security**: lenders must realise pledged security before an Artha Rin suit. Plan collateral packages accordingly.

## 4. Traps
- Missing the 60-day set-aside window: the award becomes enforceable as a decree.
- Relying on a foreign court judgment from a non-reciprocating country.
- Suing in the Commercial Court on a bank loan (Artha Rin is exclusive).
- Skipping pre-suit mediation where rules require it.
- Using the Bankruptcy Act against a company, or for a debt below BDT 5 lakh.
- Appealing an Artha Rin decree without the 50% deposit.

## 5. Examples
- Award received 1 Jan 2027: set-aside deadline 2 Mar 2027.
- Artha Rin decree BDT 80 lakh against a borrower: appeal to the HCD in 60 days with a BDT 40 lakh deposit.
- Unpaid customer invoice BDT 10,000, demand served 4 Jan 2027: the company is deemed unable to pay from 25 Jan 2027.

## 6. Conflicts
- None new. Open checks: Commercial Court notifications and mediation rules; reciprocating-territory list; New York Convention specified-states notification; Limitation Act periods.

## 7. Sources
- bdlaws: Arbitration Act 2001 (act-850); Commercial Courts Act 2026 (act-1652); Artha Rin Adalat Ain 2003 (act-901); Bankruptcy Act 1997 (act-812); Companies Act 1994 (act-788); Negotiable Instruments (Amendment) Act 2026 (act-1694); Code of Civil Procedure 1908 (act-86) and Amendment Act 2026 (act-1665); Limitation Act 1908 (act-88) `[V]`.
