# 04 Confirmations: knowledge

**Covers:** External confirmation letters, tracking, reconciliation and exceptions.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- ISA 505 (a revision is in progress: drafts discussed Sep 2026)
- PCAOB AS 2310 (fiscal years ending on/after 15 Jun 2025) for US issuers
- ISA 550 for related-party confirmations

## Where this knowledge is built into the product
- `src/audit_suite/confirmations/rules.py` (individually significant threshold, exception patterns)
- `confirmations/templates/` (letter wording)

## Open items and recent changes
- AS 2310 restricts negative confirmations as the sole response and requires alternative procedures when none are received. Check that the chase and alternative-procedure steps match it for US issuer engagements.
- When ISA 505 (Revised) is issued, review the letter templates and the response-tracking rules.

## Firm methodology needed
- Confirmation policy: individually significant threshold, use of negative confirmations, alternative procedures

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
