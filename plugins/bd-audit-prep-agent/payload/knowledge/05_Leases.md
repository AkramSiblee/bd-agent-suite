# 05 Leases: knowledge

**Covers:** Lease abstraction, classification, discount rates and amortisation.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- IFRS 16, including the 2024 sale-and-leaseback amendment
- ASC 842
- ISA 540 (Revised) for estimates (discount rate, lease term)

## Where this knowledge is built into the product
- `src/audit_suite/leases/classification.py`, `discount_rate.py`, `amortization.py` (deterministic Phase 2)
- `.claude/skills/lease-contract-abstraction/SKILL.md` (Phase 1 reading of contracts)
- `docs/leases/`

## Open items and recent changes
- The IASB completed its IFRS 16 post-implementation review discussions in Jul 2026. Watch for proposed amendments.
- ASC 842 updates since adoption are not yet verified in this register.

## Firm methodology needed
- Incremental borrowing rate method
- Lease materiality and portfolio approach policy

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-04: first version, from the product's code and an official-source check.
