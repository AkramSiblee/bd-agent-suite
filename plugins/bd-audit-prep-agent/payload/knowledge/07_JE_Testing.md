# 07 JE Testing: knowledge

**Covers:** Journal entry screen (15 rules).

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- ISA 240 (and ISA 240 (Revised) from periods beginning on/after 15 Dec 2026): management override
- PCAOB AS 2401 for US issuers
- ISA 550 for the related-party rule R13

## Where this knowledge is built into the product
- `src/audit_suite/je_testing/rules/` (one file per rule)
- `src/audit_suite/je_testing/default_config.yaml` (thresholds)
- `docs/je_testing/Rule-Reference-Guide.md`

## Open items and recent changes
- Known measurement gap: on single-sided GL extracts the screen over-flags (see `src/audit_suite/je_testing/CLAUDE.md`). The binder's built-in JE testing remains the system of record.
- Review the rule set against ISA 240 (Revised)'s journal-entry requirements.

## Firm methodology needed
- The firm's JE testing programme: high-risk criteria, period-end window, thresholds

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
