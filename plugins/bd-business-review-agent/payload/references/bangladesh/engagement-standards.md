# Bangladeshi engagement standards relevant to the suite

**Status of this file:** researched 20 Nov 2026 from public sources (listed at the end). It orients the agent
and the firm; it is **not** the authoritative text. Items marked ⚠ need confirmation by the firm's
quality-control partner against the standards currently adopted by the Financial Reporting Council (FRC) and the
Institute of Chartered Accountants of Bangladesh (ICAB) before first use.

Bangladesh follows the international standards: the FRC adopted ISA without modification in 2021, and ICAB
members apply the IAASB's related-services and assurance standards and an IESBA-based Code of Ethics. ⚠

## 1. Compilation of historical information: ISRS 4410 (Review deliverables)

- **ISRS 4410 (Revised), Compilation Engagements** is the international standard for compiling financial
  information. ⚠ (confirm ICAB adoption and effective date)
- **Relevance:** the Review module's financial statements and workbook are management-information tools.
  They become a *compilation engagement* only if the firm chooses to issue them as one.
- **Suite behaviour:** the firm profile sets `review_engagement_type` to one of:
  - `management_information` (default): no compilation report, with a "prepared for management's use" footer from the disclaimer library;
  - `isrs_4410_compilation`: the Reporting module adds the firm's compilation engagement report template
    and a description of the basis of accounting. The firm, not the agent, issues and signs it.

## 2. Prospective financial information (Plan deliverables)

- **Forecast or projection:** ISAE 3400, *The Examination of Prospective Financial Information*, defines the
  two kinds the suite uses:
  - a **forecast** reflects management's best-estimate assumptions about events expected to take place;
  - a **projection** rests on one or more hypothetical assumptions about future events.
  - Every Plan output is classified at its checkpoint (design spec §7.4), and the classification is printed in
    every stamp and disclaimer.
- **Examination vs compilation:** an *examination* under ISAE 3400 gives negative assurance on the assumptions
  and is a separate, partner-led engagement the suite does not perform. A *compilation* of prospective
  information is done under ISRS 4410. ⚠
- **Lender and listing use:** plans given to Bangladeshi banks for credit appraisal, or included in a
  prospectus under the BSEC (Public Offer of Equity Securities) Rules 2025 (which repealed the Public Issue Rules
  2015; see `config/bd-fundraising-rules.json`), follow the bank's or BSEC's own format and attestation
  requirements on top of the above. ⚠
- **Suite behaviour:**
  - The firm profile sets `fofi_engagement_type` to `management_information` (default) or `compilation`.
  - For a compilation, the Reporting module inserts the firm's compilation report template.
  - Projections always carry a restriction on distribution, as set out in the firm's template.
  - Benchmarks and placeholders are disclosed in the significant-assumptions note, because the suite's
    assumptions register (§7.3) maps directly to it.

## 3. Valuation (Value deliverables): International Valuation Standards

- **Framework:** Bangladesh has no national valuation-standards body equivalent to a chartered business
  valuators' institute. Valuations for regulatory purposes are typically prepared by chartered accountants or
  registered valuers, and the **International Valuation Standards (IVS)** issued by the IVSC are the reference
  framework. ⚠
- **Scope of work:** IVS 101 (*Scope of Work*) requires the valuer and client to agree the scope; the suite
  records the scope the firm's valuer intends (full, limited or calculation) instead of a national "report level".
- **Regulatory valuations:** valuations used in a public issue, a merger scheme under the Companies Act 1994,
  or a share transfer subject to tax follow the BSEC, court or NBR requirements in addition. ⚠
- **Suite behaviour:**
  - The Value module produces **analysis supporting a valuation**. It never issues a valuation conclusion or
    a valuation report.
  - Its output is labelled for the firm's qualified valuer to adopt, at the scope the valuer and client agree.
  - The default label is "supporting analysis prepared for a limited-scope valuation engagement", configurable per engagement.
  - The Value workbook keeps the evidence a reviewer needs regardless of scope: the scope of work performed,
    sources, assumptions, methods considered and rejected, and the sensitivity of the conclusion.

## 4. Quality management: ISQM 1

- **What it requires:** ISQM 1 requires firms to design, implement and operate a system of quality management. ⚠
  (confirm ICAB/FRC effective date)
- **Suite behaviour:** the suite supplies the evidence trail that system needs:
  - the module manifest (who and what ran, in what order);
  - the Assumptions & Judgment Log with a Module column;
  - the checkpoint approvals;
  - the three-role sign-off (preparer, reviewer, partner).

  It does not replace the firm's own quality management policies.

## 5. Independence: ICAB Code of Ethics and the BSEC Corporate Governance Code

- **ICAB Code of Ethics (IESBA-based):** the valuation-services provisions (IESBA Code section 603) apply to
  audit clients. For a **public interest entity**, a valuation that would have a material effect on the
  financial statements the firm audits is prohibited. For other audit clients, it is prohibited if the valuation
  is material and involves a significant degree of subjectivity. ⚠
- **Listed companies:** the BSEC Corporate Governance Code (2018) bars a listed company's statutory auditor from
  providing appraisal or valuation services or fairness opinions to that company. ⚠
- **Suite behaviour (design spec §10.4):**
  - `Client-Profile.json` records `assurance_client` (yes / no), `public_interest_entity` (yes / no) and
    `listed` (yes / no).
  - If a Value-module service is requested for an assurance client, the Orchestrator stops, cites the ICAB Code
    valuation-services provisions (and the BSEC Code for a listed client), and continues only after a named
    partner records approval in the engagement manifest.
  - The agent does not judge whether the threats can be reduced to an acceptable level. That is the
    partner's decision.

## Sources (research 20 Nov 2026)
- FRC Bangladesh presentation to the IFRS Emerging Economies Group (Nov 2025; IFRS adopted 2020, ISA 2021): https://www.ifrs.org/content/dam/ifrs/meetings/2025/november/eeg/ap7-frc-bangladesh-presentation.pdf
- IFAC member profile, ICAB: https://www.ifac.org/about-ifac/membership/profile/bangladesh
- IAASB handbook (ISRS 4410, ISAE 3400, ISQM 1): https://www.iaasb.org/publications
- IESBA Code, section 603 Valuation Services: https://www.ethicsboard.org/iesba-code
- International Valuation Standards Council: https://www.ivsc.org/standards/
