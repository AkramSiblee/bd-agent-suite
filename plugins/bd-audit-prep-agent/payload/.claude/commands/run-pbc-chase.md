# /run-pbc-chase

Run one PBC monitoring and chase cycle for an engagement (`$ARGUMENTS` = the engagement folder; set
`AUDIT_SUITE_HOME` to it for every command below). Draft-only: nothing is ever sent.

## The split (non-negotiable)

- **Code decides** statuses, who may be chased, for which items, by which channel, and what is blocked:
  `python -m audit_suite.pbc.cycle` writes `Working/03_PBC_Requests/chase_plan.json`, the tracker and the dashboard.
- **You draft** the letters from that plan (analyst-led). Never chase an item the plan doesn't list.
- **The renderer checks and writes** them: `python -m audit_suite.pbc.render_chase` works on an allow-list. A letter
  may name only its own planned items (plus the population item a sample came from), goes only to the plan's contact
  and email address, must ask for each secure-portal item through the portal where it asks for it (and never tell
  the client to bypass it), and must not touch a Restricted item or topic (executive pay, litigation, related-party
  loans and fees, deal economics, or the firm's own Restricted examples) unless its own items do. Internal notes
  touching Restricted matters must be addressed to the Partner; they go to a separate partner-only file. No text
  check can rule out every paraphrase: the team reviews every letter before sending.

## Steps

1. **New submissions.** Add what the client sent since the last cycle to
   `Input/03_PBC_Requests/submissions/Submission_Log.xlsx` (one row per file or email; keep the header row). If this
   session has Gmail/Drive access, list them from there instead; never send anything.
2. Run `python -m audit_suite.pbc.match_submissions`, then `python -m audit_suite.pbc.cycle --as-of <date>`
   (the engagement's `as_of` in suite.yaml, or today).
3. **Review queue.** Open `chase_plan.json` → `review_queue` (also the Review Queue tab of the tracker). For each
   submission, decide from the actual file or message content (wrong period, wrong entity, ambiguous reply, scan
   quality, draft vs final, dispute) and record it in `Working/03_PBC_Requests/review_resolutions.json`:
   `[{"date": "...", "filename": "...", "item_id": "...", "entity": "...", "status": "<tracker status>", "note": "why"}]`.
   Status must be one of the tracker statuses (`audit_suite.pbc.cycle.STATUSES`); leave `status` out to keep the
   item as it is and only add the note. Restricted items: note "routed to partner" and never describe them.
   Then re-run the cycle.
4. **Draft the letters** in `Working/03_PBC_Requests/chase_drafts.json` (shape in `render_chase.py`):
   one letter per `letters_to_draft` entry — same `entity` and `contact_name` — covering its `item_ids`.
   - Name every item by its ID and say what is needed and by when; plain, courteous, firm. Tone by chase number:
     first chase is a reminder; second notes the delay; third and later name the consequence for the timetable.
   - Items with `channel: "secure_portal"`: ask for upload **through the secure portal**, quoting
     `channel_instruction`; never ask for them by email.
   - Lead with Specific-Risk and Above-Performance-Materiality items; mention Below-Performance-Materiality items
     without urgency.
   - "CONTACT TO CONFIRM" groups: draft the letter, and tell the user the contact must be confirmed first.
   - Internal notes go in `internal`: escalations (`escalations`), non-response memos (`non_response_memos_due`),
     disputes for the Manager (`disputed_for_manager`), and the Restricted count for the partner (count only).
5. Run `python -m audit_suite.pbc.render_chase`. If it prints NOT WRITTEN, fix the drafts and re-run. On success it
   writes `Output/03_PBC_Requests/Chase_Letters_<date>.docx`, logs each chase and refreshes the tracker and dashboard.
6. Also report the dashboard's Privacy Exceptions (personal data received outside the approved channel) and Setup
   Problems (e.g. a dependency pointing at an item the PBC list doesn't have).
7. Report: % complete, letters drafted (to whom, how many items), items via secure portal, review-queue decisions,
   escalations, non-response memos, disputes for the Manager, and the Restricted count for the partner.
