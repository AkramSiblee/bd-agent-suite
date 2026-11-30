---
name: lease-contract-abstraction
description: Phase 1 of the IFRS 16 / ASC 842 lease module. Reads lease contracts (raw text and PDFs) and writes one structured, reasoned LeaseRecord JSON per contract, or records in abstraction_log.json why a document needs no record of its own, so the deterministic Phase 2 can recalculate. Use when the suite reports leases AWAITING ANALYST, or for "abstract these leases", "Phase 1 for <engagement>", "add lease records for <contract ids>". Not for changing the amortisation engine (see src/audit_suite/leases/CLAUDE.md).
---

# Lease contract abstraction (Phase 1)

Read `src/audit_suite/leases/CLAUDE.md` first. It is authoritative. The method is in `docs/leases/skills/workflow-skill.md` (execution steps), and the data contract is `src/audit_suite/leases/schema.py` (`LeaseRecord`). This skill is the operating sequence. It doesn't restate them.

**Division of labour:** you extract facts and make the judgment calls, each with a `reasoning` string. You never compute amortisation, present values or classifications from numbers yourself. Phase 2 (`step3_run_pipeline`) does that.

## Knowledge base (read before any judgment)

1. Read the engagement's jurisdiction and frameworks from `Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx`
   (Country, Auditing standards, Local standards name, Accounting framework). If they are missing, ask the user
   before starting. Then read `knowledge/REGISTER.md` (the rows for that jurisdiction, then the international rows), `knowledge/05_Leases.md` and any documents in `knowledge/firm/`.
2. Where they disagree with your general knowledge, follow them: they record the edition and effective date
   in force, checked against official sources. Firm methodology overrides both.
3. Choose the standard edition from the period under audit (e.g. ISA 240 (Revised) applies to periods beginning
   on/after 15 Dec 2026), and name it, with its effective date, in the deliverable's basis section.
4. State in the deliverable which register date you relied on ("Knowledge register reviewed 2026-11-04").
   If a standard you rely on is marked **Unverified** or **Changing**, or the register is past its "Next review
   due" date, say so in the deliverable. Don't guess, and suggest `/update-knowledge`.
5. Never invent methodology the register marks **Firm input needed** (materiality %, sample sizes, rating
   scales). Ask the user, or label the value plainly as an assumption to be replaced.

## Where things are (`<engagement>` = the engagement folder; the demo is `sample_engagement/`)

- `<engagement>/Input/05_Leases/contracts/*.pdf`: the population. `contract_id` is the file-name prefix before the first `_`.
- `<engagement>/Working/05_Leases/raw_text/<id>.txt` and `_manifest.json`. Step 1 wrote these. Check `needs_manual_rekey` / `ocr_confidence`. If OCR confidence is low, read the PDF itself and never guess past an unreadable figure.
- `<engagement>/Working/05_Leases/validation_flags.json`, from Step 2: duplicates, orphan amendments, status conflicts. Resolve these **before** abstracting. Ask the user which ID carries through for a duplicate. An orphan amendment can't be processed until its base contract is identified, so ask.
- The engagement's ancillary Excel in `<engagement>/Input/05_Leases/`: IBR table, FX rates, SSP data, related-party list, portfolio criteria, materiality.
- The pending list: the `pending` ids in the leases module's `next_action` in `Working/00_Suite_Index/suite_status.json`, if one was given.

## For each pending contract

1. Read the raw text (and the PDF where needed) end to end, including schedules and amendments.
2. Decide what the document is:
   - **A lease, or a contract containing one.** Write `<engagement>/Working/05_Leases/lease_records/<contract_id>.json` per `LeaseRecord`. Run the workflow's embedded-lease three-part test, economic-penalty / option analysis, modification test, sale-and-leaseback control assessment and component allocation where relevant. Every `*_conclusion` / `*_analysis` block needs a `reasoning` string citing the clause.
   - **A document that changes another lease** (CPI/index notice, amendment, reassessment event). Add it to the base record (`index_reset_events`, `reassessment_events`, `modification_test` ...). Then record the document in `Working/05_Leases/abstraction_log.json`, e.g. `"RE-002-CPI-NOTICE": "Index reset folded into RE-002.index_reset_events (notice dated ..., clause ...)"`.
   - **Not a lease at all**, or a duplicate the team chose not to carry. Record why in `abstraction_log.json` (`{contract_id: reason}`). If it is in scope but must not be amortised, write a record with `exclude_from_amortization: true` and an `exclusion_reason`.
3. Use `sample_engagement/Working/05_Leases/lease_records/RE-001.json` as the worked example of shape and depth.
4. Money carries its currency and the `is_thousands` flag. Never assume units.
5. If a fact isn't in the document, leave the field to the schema's absent/unknown form and add a `judgment_flags` entry. Don't fill gaps from general knowledge.

## Validate, then hand back to the engine

```bash
python -m audit_suite.leases.validate_record --all   # must end "N/N records valid"
audit-suite run --home <engagement> --modules leases   # Phase 2 recalculation -> Output/05_Leases/
```

Fix every `FAIL` line before re-running. After the run, the module should read COMPLETED, or AWAITING only for contracts you deliberately left for the user's decision.

## Report

List which contracts you abstracted, folded into another record, or excluded (and why). List the judgment calls you were least sure of, with clause references, for reviewer attention. List the decisions you need from the team.
