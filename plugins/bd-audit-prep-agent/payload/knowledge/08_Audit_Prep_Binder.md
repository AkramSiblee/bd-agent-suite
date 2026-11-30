# 08 Audit Prep Binder: knowledge

**Covers:** Tie-out, lead schedules, reconciliations, sampling, SoD, variances and the evidence binder.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- ISA 500 (revision in progress)
- ISA 520 for analytical procedures (variances)
- ISA 530 for sampling
- The client's reporting framework (IFRS incl. IFRS 18 from 1 Jan 2027; or PSAS incl. PS 1202 from 1 Apr 2026; or other)

## Where this knowledge is built into the product
- `src/audit_suite/audit_prep/sampling.py` (sample sizes)
- `intake.py` (tie-out tolerance, fail-closed)
- `variance_narrative.py` (flagging thresholds)
- `Engagement_Settings.xlsx` per engagement (materiality and thresholds)

## Open items and recent changes
- `sampling.py` uses documented simplifications of the AICPA tables. **Replace them with your firm's tables** before relying on a real sample size.
- IFRS 18 replaces IAS 1 from 1 Jan 2027. Lead-schedule groupings for IFRS clients will need the new operating, investing and financing categories.

## Firm methodology needed
- Materiality method
- Sample-size tables
- Variance investigation thresholds

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
