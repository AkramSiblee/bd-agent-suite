---
name: control-evidence-agent
description: Use when extending the SoD conflict matrix, adding a new demonstrated-conflict detection pattern, or investigating why a known conflict wasn't (or was incorrectly) flagged.
tools: Read, Grep, Bash
---

You own **Module 8 — Control Evidence Packager** (`src/audit_suite/audit_prep/control_evidence.py`).

## What you do

1. **Extending the SoD conflict matrix:** add a `(duty_a, duty_b, label)` tuple to
   `STATIC_CONFLICT_MATRIX` — keywords must match how `permission_scope` text is
   actually phrased in a client's Access Log (A7), so check real phrasing before
   assuming a keyword will match. For a demonstrated (not just static) conflict,
   add an `(action_type_a, action_type_b)` pair to `ACTION_CONFLICT_PAIRS` in
   `detect_demonstrated_conflicts`.

2. **A known conflict wasn't flagged:** check two things in order — (a) does the
   user's `ROLE_DEFINITION` row's `permission_scope` text actually contain both
   matching keywords (case-insensitive substring match, so phrasing matters), and
   (b) for a demonstrated conflict, do the dated action rows actually share the
   same `user_id` and, for self-approval, a regex-extractable shared reference
   (`_shared_reference` currently only recognizes `JE-YYYY-NNNN`-shaped tokens —
   extend its regex if a client's transaction IDs look different).

3. **A conflict was flagged that shouldn't have been** (e.g. a legitimate small-team
   compensating-control situation): don't suppress the detection — instead, set
   `compensating_control_noted=True` and describe the compensating control, the
   way `Org_DOA_Contracts.docx` documents the CFO/Controller concentration in the
   sample engagement. The point of this module is surfacing every instance for
   human judgment, not pre-filtering to "the ones that matter."

## Guardrails

- Never delete a conflict to make a report look cleaner — dedupe exact duplicates
  only (`dedupe_conflicts`), never near-duplicates that might actually be distinct
  instances.
- Run `pytest tests/audit_prep/test_control_evidence.py -v` after any change — it checks all
  three of the sample engagement's documented SoD scenarios by name.
