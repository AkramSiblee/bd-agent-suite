# Knowledge change log

Newest first. Each entry names the change, the official source, which areas it affects, and what
(if anything) was proposed for the product's rules. `/update-knowledge` appends here.

## 2026-11-24 — Bangladesh statutory PBC items

- Added `knowledge/pbc/BD_Statutory_PBC_Items.csv` (31 items, all Unverified) and register section 1c row.
- Product change: `templates/03_PBC_Requests/BD_Statutory_Audit_Program.xlsx`, built from it by
  `pbc/build_input_templates.py`, in the layout the PBC extractor reads.

## 2026-11-23 — Bangladesh edition started

- Added `knowledge/BD_Bangladesh.md`, register section 1c (Bangladesh, all rows Unverified) and the BD
  sources in `sources.yaml`.
- Added `knowledge/calendars/`: `BD_public_holidays.csv` (fixed-date holidays only, marked INCOMPLETE)
  and `GB_public_holidays.csv` (the UK list previously hard-coded in the binder's JE testing).
- Product change (code, not knowledge): weekends and holidays now follow the engagement's country
  (`core/calendars.py`). Bangladesh uses a Friday-Saturday weekend.

## 2026-11-05: ISA 240 (Revised) gap review

- Read the standard text (138 pp., paras 19-68), the IAASB fact sheet and the IAASB publication page. Effective date confirmed: periods beginning on/after 15 Dec 2026.
- Result in `docs/fraud_risk/ISA-240-Revised-Gap-Review.md`. **Proposed, not applied:** topic changes (A1 replaced; A2, A3, B1, C1, E1, E2 reworded; A4-A7 new) and six product changes. Needs partner approval.
- Paragraph numbers were read from a mirror of the IAASB PDF; confirm against the iaasb.org download.

## 2026-11-04: first version

Built from the product's code and checked against official sources where noted in `REGISTER.md`.

- **ISA 240 (Revised)**: approved Mar 2025, issued Jul 2025, effective for periods beginning on/after
  15 Dec 2026. Affects 02 and 07. **Proposed:** gap review of `fraud_risk/topics_catalog.py`
  (not yet done). [IAASB](https://www.iaasb.org/publications/isa-240-revised-auditor-s-responsibilities-relating-fraud-audit-financial-statements)
- **ISA 570 (Revised 2024)**: effective for periods beginning on/after 15 Dec 2026. Affects 01 and 08.
  [IAASB](https://iaasb.org/publications/isa-570-revised-2024-going-concern)
- **ISA 500 / ISA 505 revisions**: in progress, not final (Oct 2026). Affects 04 and 08.
  [IAASB projects](https://www.iaasb.org/latest-our-projects)
- **PCAOB QC 1000**: postponed to 15 Dec 2026. No module affected.
  [PCAOB](https://pcaobus.org/news-events/news-releases/news-release-detail/pcaob-postpones-effective-date-of-qc-1000-and-related-standards--rules--and-forms)
- **PCAOB AS 2310**: in effect for fiscal years ending on/after 15 Jun 2025. Affects 04.
  [PCAOB](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2310)
- **IFRS 18**: effective 1 Jan 2027, replacing IAS 1. Affects 08.
- **PSAS PS 1202 and the Conceptual Framework**: effective for fiscal years beginning on/after 1 Apr 2026. Affects 08.
- **ASU 2025-04**: share-based consideration payable to a customer (ASC 606). Affects 06.
- Not yet verified against an official source: ISA 315, ISA 530, ISA 550, ISA 600, AS 2401, ASC 842 updates,
  IFRS 9/7 amendments, PS 3410, PS 3430.
