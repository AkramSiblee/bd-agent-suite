# 01 Risk Assessment: knowledge

**Covers:** Risk assessment memo and risk matrix.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- ISA 315 (Revised 2019)
- ISA 570 (Revised 2024) for periods beginning on/after 15 Dec 2026 (going-concern indicators)
- ISA 600 (Revised) for group engagements
- ISA 240 (Revised): the fraud risks the memo carries forward from area 02

## Where this knowledge is built into the product
- `.claude/skills/risk-assessment-memo-generator/SKILL.md` (workflow and memo structure)
- `src/audit_suite/risk_memo/build_memo.py`, `build_matrix.py` (layout only, no audit logic)

## Open items and recent changes
- The memo covers design and implementation of controls only; operating effectiveness is out of scope.
- From periods beginning on/after 15 Dec 2026, check the memo's going-concern and fraud sections against ISA 570 (Revised 2024) and ISA 240 (Revised).

## Firm methodology needed
- Risk rating scale (likelihood x magnitude, and what 'significant risk' means at your firm)
- Memo template and sign-off levels

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
