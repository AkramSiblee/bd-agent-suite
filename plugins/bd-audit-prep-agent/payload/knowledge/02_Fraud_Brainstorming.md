# 02 Fraud Brainstorming: knowledge

**Covers:** Fraud brainstorming memo, fraud risk register and escalation log.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- ISA 240 (Redrafted) and ISA 240 (Revised), effective for periods beginning on/after 15 Dec 2026
- PCAOB AS 2401 for US issuers

## Where this knowledge is built into the product
- `src/audit_suite/fraud_risk/topics_catalog.py`: the mandatory discussion topics (single source of truth)
- `framework_terms.py` (ISA vs PCAOB wording), `boilerplate.py` (memo text)
- `docs/fraud_risk/Fraud-Risk-Brainstorming-Documenter_Skill-Workflow-Spec.md` §7

## Open items and recent changes
- **Gap review against ISA 240 (Revised) done 2026-11-05; awaiting partner approval.** See `docs/fraud_risk/ISA-240-Revised-Gap-Review.md`: engagement team discussion (para 29) adds the entity's culture and TCWG oversight, concealment, third-party misappropriation, identification of revenue types (rebuttal only in limited circumstances), and prior-year fraud; the standard no longer contains the 'set aside beliefs' wording (topic A1). New requirements outside the discussion: fraud or suspected fraud (paras 55-57), external reporting (67), KAMs related to fraud for listed entities (60-62), fraud risks are significant risks (39(b)). Until approved, a memo for a period beginning on/after 15 Dec 2026 must say the catalog is not yet updated.

## Firm methodology needed
- Your firm's fraud inquiry list and brainstorming agenda, if they go beyond the standard

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
