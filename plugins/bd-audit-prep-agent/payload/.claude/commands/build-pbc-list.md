# /build-pbc-list

Build (or rebuild) the PBC list and initialize the Master Tracker for this
engagement.

## Steps

1. If `<engagement>/Input/03_PBC_Requests/engagement_setup/Engagement_Setup_Package.xlsx` has changed
   since `<engagement>/Working/03_PBC_Requests/config/*.json` was last generated, run:
   ```
   python -m audit_suite.pbc.generate_config
   ```
2. Run:
   ```
   python -m audit_suite.pbc.extract_pbc_items
   ```
3. Open `<engagement>/Working/03_PBC_Requests/extracted_items.json`. For every item with `needs_review: true`:
   - Read its `raw_context` (for narrative-only items) or check
     `missing_fields` (for structured items missing a due date, etc.)
   - Resolve it in `extracted_items.json`: correct the entity/description/owner/due date, delete it if it is
     not a real request (e.g. a cross-reference to another entity's item), and set `needs_review` to false only
     when resolved. Record why in a `review_note` field on the item; for a deleted item, add an entry to
     `Working/03_PBC_Requests/extraction_review_log.json` (`[{"item_id", "entity", "action": "removed", "review_note"}]`).
     Unresolved items are never chased.
4. Present the reviewed, entity-grouped list to the user for confirmation.
   Do not proceed past this point without confirmation — this mirrors
   `docs/pbc/skill-workflow.md` Step 3 (Manager/Partner sign-off, especially for
   Restricted-tier routing).
5. Once confirmed, run:
   ```
   python -m audit_suite.pbc.cycle --as-of <date>
   ```
6. Report the result: the item count, items held as "Not Yet Requested" and why (per
   `Working/03_PBC_Requests/config/dependency_map.json`), and due dates taken from the phase calendar.

## Notes

- If this is a new component being added mid-engagement (e.g. a business
  combination), see `/add-component` first — the entity needs to exist in
  `<engagement>/Working/03_PBC_Requests/config/entity_roster.json`, `<engagement>/Working/03_PBC_Requests/config/contact_matrix.json`, and
  `<engagement>/Working/03_PBC_Requests/config/materiality_thresholds.json` before its items are extracted here.
