# Knowledge Register

The standards, editions and methodology each area of Audit Prep Agent relies on, where that
knowledge sits in the product, and when it was last checked.

- **Read by:** every judgment step (risk memo, fraud brainstorming, lease abstraction, revenue review,
  PBC chase, JE tuning) before it starts. Where this register and Claude's general knowledge disagree,
  **this register wins**.
- **Kept current by:** `/update-knowledge`, run on a schedule. It updates the status columns below and
  `CHANGELOG.md`, and proposes (never makes) changes to rules, thresholds and templates.
- **Bangladesh edition:** this product is adapted for audits in Bangladesh. For a `BD` engagement, read
  `knowledge/BD_Bangladesh.md` next, then section 1c below, then the area file.
- **Approved by:** the engagement or methodology partner. A change to audit logic only takes effect once
  someone merges it.

Status values: **Current** (checked against the official source on the date shown) · **Changing**
(a new edition is issued or proposed; see the note) · **Unverified** (not yet checked against an official
source; don't rely on it) · **Firm input needed** (only your firm can supply it).

Last full review: **2026-11-04** · Next review due: **2026-12-04**

## 1. Auditing standards (IAASB / PCAOB)

| Standard | Edition relied on | Effective | Status | Note | Areas | Source |
|---|---|---|---|---|---|---|
| ISA 315 — Identifying and assessing the risks of material misstatement | ISA 315 (Revised 2019) | Periods beginning on/after 15 Dec 2021 | Unverified | Long established; confirm against the IAASB handbook at the next review. | 01 | — |
| ISA 240 — Auditor's responsibilities relating to fraud | ISA 240 (Redrafted), plus **ISA 240 (Revised)** for periods beginning on/after 15 Dec 2026 | Revised: periods beginning on/after 15 Dec 2026 (approved Mar 2025, issued Jul 2025) | **Changing** | Gap review done 2026-11-05 against the standard text (paras 19-68): 6 topics to reword, A1 to replace, 4 new topics, 6 product changes. **Proposal awaiting partner approval:** `docs/fraud_risk/ISA-240-Revised-Gap-Review.md`. Until approved, memos for periods beginning on/after 15 Dec 2026 must say the catalog is not yet updated. | 02, 07 | [IAASB](https://www.iaasb.org/publications/isa-240-revised-auditor-s-responsibilities-relating-fraud-audit-financial-statements) |
| ISA 570 — Going concern | ISA 570 (Revised 2024) | Periods beginning on/after 15 Dec 2026 | Changing | Not used by a module yet. Relevant to the risk memo and binder findings. | 01, 08 | [IAASB](https://iaasb.org/publications/isa-570-revised-2024-going-concern) |
| ISA 500 — Audit evidence | ISA 500 | — | Changing | A revision is in progress (not final as of Oct 2026). | 08 | [IAASB projects](https://www.iaasb.org/latest-our-projects) |
| ISA 505 — External confirmations | ISA 505 | — | Changing | IAASB discussed first drafts of ISA 505 (Revised) in Sep 2026. Not final. | 04 | [IAASB projects](https://www.iaasb.org/latest-our-projects) |
| ISA 550 — Related parties | ISA 550 | — | Unverified | Used by JE rule R13 and the confirmations related-party list. | 04, 07 | — |
| ISA 600 — Group audits | ISA 600 (Revised) | Periods beginning on/after 15 Dec 2023 | Unverified | Used by PBC component onboarding and the risk memo for groups. | 01, 03 | — |
| ISA 530 — Audit sampling | ISA 530 | — | Unverified | `audit_prep/sampling.py` uses documented simplifications of the AICPA tables, which must be **replaced by your firm's tables** before use on a real sample size. | 08 | — |
| PCAOB AS 2401 — Consideration of fraud | AS 2401 | — | Unverified | US issuers only. | 02, 07 | — |
| PCAOB AS 2310 — The auditor's use of confirmation | AS 2310 (2023) | Fiscal years ending on/after 15 Jun 2025 | Current | US issuers only. | 04 | [PCAOB](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2310) |
| PCAOB QC 1000 — A firm's system of quality control | QC 1000 | Postponed to 15 Dec 2026 | Current | Firm-level; no module depends on it. | — | [PCAOB](https://pcaobus.org/news-events/news-releases/news-release-detail/pcaob-postpones-effective-date-of-qc-1000-and-related-standards--rules--and-forms) |

## 1b. National variants (each engagement chooses its own)

Each engagement states its jurisdiction in `Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx`:
**Country**, **Auditing standards**, **Local standards name** and **Accounting framework**. Judgment steps
apply the rows below for that jurisdiction, then the international rows above where the national
standard follows them. If the settings don't say, the step asks the user before starting.

| Standard | Edition relied on | Effective | Status | Note | Jurisdiction | Source |
|---|---|---|---|---|---|---|
| CAS (Canadian Auditing Standards), incl. CAS 240 / CAS 570 adoption of the 2024-25 IAASB revisions | — | — | Unverified | Check the AASB's adoption and effective dates for the revised ISA 240 and ISA 570. | CA | — |
| PSAS (Public Sector Accounting Standards) | PS 1202 and the Conceptual Framework | Fiscal years beginning on/after 1 Apr 2026 | Current | See section 2. | CA (public sector) | [IAS Plus](https://www.iasplus.com/en-ca/standards/psas/concepts-and-principles/section-ps-1202-financial-statement-presentation) |
| ASPE (Accounting Standards for Private Enterprises) | — | — | Unverified | Private enterprises in Canada. | CA | — |
| ISA (UK), incl. ISA (UK) 240 and 570 | — | — | Unverified | The sample engagement uses ISA (UK). Check the FRC's versions of the revised ISA 240 and ISA 570. | GB | — |
| FRS 102 (UK GAAP) | — | — | Unverified | Periodic-review amendments to FRS 102 (lease and revenue models) to be checked. | GB | — |
| AICPA AU-C (US non-issuers), incl. AU-C 240 and 570 | — | — | Unverified | US private companies. Issuers use the PCAOB rows above. | US | — |

## 1c. Bangladesh (country code BD)

Detail and product behaviour: `knowledge/BD_Bangladesh.md`. Holiday calendar: `knowledge/calendars/BD_public_holidays.csv`.

| Standard | Edition relied on | Effective | Status | Note | Jurisdiction | Source |
|---|---|---|---|---|---|---|
| ISAs as adopted in Bangladesh (ICAB / FRC) | — | — | Unverified | Confirm the adopted edition and whether the revised ISA 240 and ISA 570 apply, and from when. | BD | — |
| IFRS as adopted in Bangladesh (formerly BFRS / BAS) | — | — | Unverified | Confirm the FRC's adoption notice and any standards carved out or deferred. | BD | — |
| Financial Reporting Act 2015 and FRC rules for public interest entities | — | — | Unverified | Auditor enlistment, PIE definition and audit-quality review. | BD | — |
| Companies Act 1994 (accounts and audit) | — | — | Unverified | Section numbers to be confirmed before a deliverable cites them. | BD | — |
| BSEC Corporate Governance Code 2018 and financial reporting rules | — | — | Unverified | Listed companies only. | BD | — |
| Bangladesh Bank: Bank Company Act 1991, Financial Institutions Act 2023, BRPD / DFIM circulars | — | — | Unverified | Banks and finance companies: formats and provisioning that depart from IFRS. | BD | — |
| Income Tax Act 2023; VAT and Supplementary Duty Act 2012 | — | — | Unverified | Income year (July-June default), TDS and VDS journals. | BD | — |
| Bangladesh Labour Act 2006: Workers' Profit Participation Fund | — | — | Unverified | Period-end WPPF accrual. | BD | — |
| Bangladesh statutory PBC items (`knowledge/pbc/BD_Statutory_PBC_Items.csv`) | 31 items | — | Unverified | Each row names its legal basis. Check them against the official sources before a request letter cites one. | BD | — |
| ICAB Document Verification System (DVS) | — | — | Unverified | Audited statements are registered on DVS. Check the current requirement. | BD | — |
| Bangladesh public holidays (Government annual notification) | 2025, 2026 fixed-date holidays only | — | Unverified | Lunar holidays missing. **Firm input needed** each year. | BD | — |

## 2. Financial reporting frameworks

| Standard | Edition relied on | Effective | Status | Note | Areas | Source |
|---|---|---|---|---|---|---|
| IFRS 15 / ASC 606 — Revenue from contracts with customers | IFRS 15; ASC 606 incl. ASU 2025-04 | IFRS 15: 1 Jan 2018 | Current (IFRS 15); Unverified (ASC 606 updates) | ASU 2025-04 (May 2025) covers share-based consideration payable to a customer. Check that the revenue reviewer handles it. | 06 | [FRAS Canada effective dates](https://www.frascanada.ca/en/ifrsstandards/effective-dates) |
| IFRS 16 / ASC 842 — Leases | IFRS 16 incl. sale-and-leaseback amendment (2024); ASC 842 | IFRS 16 amendment: 1 Jan 2024 | Current (IFRS 16); Unverified (ASC 842) | IASB finished discussing its IFRS 16 post-implementation review feedback in Jul 2026; watch for proposals. | 05 | [BDO IFRS news](https://www.bdo.global/en-gb/news/ifrs-news/iasb-decides-to-propose-amendments-to-ifrs-18-related-to-presentation-of-taxes) |
| IFRS 18 — Presentation and disclosure | IFRS 18 | Annual periods beginning on/after 1 Jan 2027 | Changing | Replaces IAS 1. Affects lead-schedule and binder presentation for IFRS clients. Tax-presentation amendments proposed (ED expected Q4 2026). | 08 | [Grant Thornton 2026](https://www.grantthornton.global/contentassets/cddc21a66d984994934f54c1b4ce8050/25925-gti-navigating-the-changes-report-2026-final2.pdf) |
| IFRS 9 / IFRS 7 — Classification and measurement amendments | 2024 amendments | 1 Jan 2026 | Unverified | Relevant to intercompany and receivable classification observations. | 08 | — |
| Canadian PSAS — Conceptual Framework and PS 1202 Financial statement presentation | PS 1202 (replaces PS 1201) | Fiscal years beginning on/after 1 Apr 2026 | Current | Relevant to public-sector clients (possibly Client_SEP24; to be confirmed). | 08 | [IAS Plus](https://www.iasplus.com/en-ca/standards/psas/concepts-and-principles/section-ps-1202-financial-statement-presentation) |
| Canadian PSAS — PS 3430 Restructuring transactions; PS 3410 Government transfers | — | — | Unverified | Named only as candidates for the Client_SEP24 workpaper. | 08 | — |

## 3. Firm methodology (only your firm can supply this)

| Item | Used by | Status | Where to put it |
|---|---|---|---|
| Materiality benchmarks and percentages | 08, 07, 04, 05 | Firm input needed | `knowledge/firm/` + `Engagement_Settings.xlsx` |
| Sample-size tables (attribute, MUS) | 08 | Firm input needed | `knowledge/firm/` (then `audit_prep/sampling.py` is changed by approved PR) |
| Risk rating scale (likelihood, magnitude, grid, significant-risk criteria) | 01 (02, 08 to follow) | Configurable - product default in use until the firm adopts its own | `knowledge/firm/Risk_Rating_Scale.xlsx` |
| JE testing programme (criteria, high-risk characteristics) | 07, 08 | Firm input needed | `knowledge/firm/` |
| Confirmation policy (individually significant threshold, alternative procedures) | 04 | Firm input needed | `knowledge/firm/` |
| Report and memo templates, sign-off levels | 01 (others to follow) | Configurable - 'Sample CPA LLP' until replaced | `knowledge/firm/Firm_Profile.xlsx` |

## 4. Where each area's knowledge sits in the product

| Area | Knowledge file | Built into |
|---|---|---|
| 01 Risk assessment | `knowledge/01_Risk_Assessment.md` | `.claude/skills/risk-assessment-memo-generator/` |
| 02 Fraud brainstorming | `knowledge/02_Fraud_Brainstorming.md` | `fraud_risk/topics_catalog.py`, `framework_terms.py`, `boilerplate.py` |
| 03 PBC requests | `knowledge/03_PBC_Requests.md` | `pbc/` chase and privacy-gate code, PBC skill |
| 04 Confirmations | `knowledge/04_Confirmations.md` | `confirmations/rules.py`, letter templates |
| 05 Leases | `knowledge/05_Leases.md` | `leases/classification.py`, `discount_rate.py`, `amortization.py`, lease skill |
| 06 Revenue | `knowledge/06_Revenue_Contracts.md` | `.claude/agents/revenue-contract-reviewer.md`, `revenue/schemas/` |
| 07 JE testing | `knowledge/07_JE_Testing.md` | `je_testing/rules/`, `default_config.yaml` |
| 08 Binder | `knowledge/08_Audit_Prep_Binder.md` | `audit_prep/` (sampling, intake tolerances, variance thresholds) |
