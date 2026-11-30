# Bangladesh — what changes for an engagement here

This edition of the product (`bd_Audit_Prep_Agent`) is for audits in Bangladesh. Every judgment step
reads this file after `REGISTER.md` and before its own area file. The status rules are the register's:
everything below is **Unverified** until someone checks it against the official source in
`sources.yaml` (section `national`, country `BD`) and records the edition and date in `REGISTER.md`
section 1c. Firm methodology in `knowledge/firm/` overrides this file.

Started: 2026-11-23. Nothing here has been checked against an official source yet.

## 1. Who sets the rules

| Body | Role for an audit | Status |
|---|---|---|
| Financial Reporting Council (FRC), under the Financial Reporting Act 2015 | Adopts and enforces financial reporting and auditing standards. Oversees auditors of public interest entities (PIEs), enlists them and reviews their work. | Unverified |
| Institute of Chartered Accountants of Bangladesh (ICAB) | Professional body. Historically adopted IFRS as BFRS/BAS and ISA as BSA. Runs the Document Verification System (DVS) for audited financial statements. | Unverified |
| Bangladesh Securities and Exchange Commission (BSEC) | Listed companies: the Corporate Governance Code (2018), financial reporting and auditor rules. | Unverified |
| Bangladesh Bank | Banks (Bank Company Act 1991) and finance companies (Financial Institutions Act 2023): prescribed formats (BRPD / DFIM circulars), provisioning, and its own rules on top of IFRS. | Unverified |
| Insurance Development and Regulatory Authority (IDRA) | Insurers (Insurance Act 2010). | Unverified |
| National Board of Revenue (NBR) | Income tax (Income Tax Act 2023, replacing the Income Tax Ordinance 1984), VAT (VAT and Supplementary Duty Act 2012), customs. | Unverified |
| Registrar of Joint Stock Companies and Firms (RJSC) | Companies Act 1994 filings: annual return, audited accounts. | Unverified |

## 2. Standards

- **Auditing:** the ISAs as adopted in Bangladesh. Cite them as "ISA" (set *Auditing standards* to `ISA` in
  `Engagement_Settings.xlsx`), or name the local label in *Local standards name* if the firm uses one.
  Check whether and from when the revised ISA 240 and ISA 570 (2024-25) apply in Bangladesh before a memo
  relies on them. (Unverified)
- **Financial reporting:** IFRS as adopted in Bangladesh (set *Accounting framework* to `IFRS`). The old
  BFRS/BAS numbering is read as IFRS by the jurisdiction check. Banks, finance companies and insurers
  apply their regulator's requirements as well, and some of those depart from IFRS (for example, loan
  provisioning). Record any such departure as a decision for the team, not as an IFRS finding. (Unverified)
- **IFRS 16 / IFRS 15** apply as issued (leases module, revenue module). (Unverified)

## 3. Law that touches the workpapers

- **Companies Act 1994:** books of account, the annual audit, auditor appointment and the auditor's report
  (the accounts and audit sections, around ss. 181-213). Confirm the section numbers before citing them. (Unverified)
- **Income Tax Act 2023:** the *income year* is generally 1 July to 30 June. Banks, insurers, finance
  companies and some others report on the calendar year. Set the financial year in the settings from the
  client's facts, not from this default. Tax deducted at source (TDS) on payments is a routine recurring
  journal. (Unverified)
- **VAT and Supplementary Duty Act 2012:** output VAT on sales (Mushak invoices), VAT deducted at source
  (VDS) on purchases and rent. Both are high-volume journals that the JE screen should expect. (Unverified)
- **Bangladesh Labour Act 2006:** the Workers' Profit Participation Fund (WPPF) provision, generally 5% of
  net profit for entities in scope. It is a period-end accrual. (Unverified)

## 4. What the product does differently for BD (country code `BD`)

| Topic | Behaviour | Where |
|---|---|---|
| Weekend | **Friday and Saturday** (not Saturday-Sunday): binder JE Rule 7, JE screen R04, confirmation and PBC chase clocks | `core/calendars.py` |
| Public holidays | `knowledge/calendars/BD_public_holidays.csv`. **Incomplete:** fixed-date holidays only. The lunar holidays (both Eids, Shab-e-Barat, Ashura, Durga Puja and others) must be added each year from the Government's holiday notification. Until then the screens say the holiday check is incomplete. | `knowledge/calendars/` |
| Currency | BDT (Taka). Amounts written with lakh grouping (12,34,567.00) or a Tk / BDT / ৳ prefix are read as numbers. 1 lakh = 100,000; 1 crore = 10,000,000. Confirmation exception text names the engagement currency. | `audit_prep/io_utils.py`, `confirmations.py` |
| Year-end | The top-side rule (binder Rule 3a) uses the last four days of the engagement's own year (30 June for most Bangladesh companies), not 28-31 December. | `audit_prep/je_testing.py` |
| Standard citations | Confirmations cite "ISA 505" (not "ISA (UK) 505") unless the engagement names ISA (UK). | `confirmations/rules.py` |
| PBC requests | 31 Bangladesh statutory and regulatory items (RJSC, e-TIN and return of income, AIT, TDS, BIN, Mushak 9.1, VDS, WPPF, PF and gratuity, CIB, ERQ and PRC, LCs, MFS wallets, bond, cash incentive, BSEC, Bangladesh Bank, IDRA, DoE / DIFE). The source is `knowledge/pbc/BD_Statutory_PBC_Items.csv`, from which the audit-program template `templates/03_PBC_Requests/BD_Statutory_Audit_Program.xlsx` is built. All legal bases are Unverified. | `pbc/build_input_templates.py` |
| Bank confirmation letters | No Bangladesh form exists yet, so the module stops and asks rather than using a UK/US/Canada letter. **Firm input needed:** the firm's bank confirmation format. | `confirmations/templates.py` |

## 5. Sample engagement

`sample_engagement_bd/`: Bonolota Knit Composite Ltd (fictional), a knit-garment exporter in Gazipur.
FY 1 July 2024 to 30 June 2025, BDT. It is generated by `scripts/bd_sample/build_bd_sample.py`; re-run the
script rather than editing the workbooks. The planted scenarios (Friday and Saturday postings, Victory Day
and Independence Day postings, Sunday traps, a 30 June top-side entry, a B210 sub-ledger gap, SoD and
confirmation exceptions) are in `tests/audit_prep/fixtures/bd_sample_answer_key.csv`, never in `Input/`.

## 6. Still to adapt (not done yet)

- A Bangladesh bank confirmation letter template, plus confirmations from mobile financial service
  providers (bKash, Nagad, Rocket) where clients hold balances there.
- JE screen allow-list for routine BD journals (TDS, VDS, WPPF accrual), set per client after the first run.
- Fraud and risk catalogues: Bangladesh-specific risk factors (cash-heavy sectors, related-party
  concentration in family groups, regulatory capital pressure at banks). These need partner review.
- The Bangladesh sample engagement (`sample_engagement_bd/`, `audit-suite init <name> --sample bd`) covers
  the binder and the JE screen only. Inputs for risk, fraud, PBC, confirmations, leases and revenue are
  still to build.
- The binder's self-approval check only recognises `JE-nnnn-nnnn` references. Bangladeshi ledgers often
  use voucher numbers (e.g. `PV-2425-0011`), so it needs widening before it is used on a real access log.
