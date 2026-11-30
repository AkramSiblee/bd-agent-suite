---
description: Check official standard-setter sources for changes and update the knowledge base (proposes, never applies, changes to audit logic)
---

# /update-knowledge

Keeps `knowledge/` current. Runs on a schedule (monthly) or on request. `$ARGUMENTS` may name one
area (e.g. `02_Fraud_Brainstorming`) or one standard (e.g. `ISA 240`); empty means everything.

## What you may change, and what you may not

- **May edit directly:** `knowledge/REGISTER.md` (status, edition, effective date, note, source, review dates),
  `knowledge/<NN_Area>.md` ("Open items and recent changes" and "Change history" sections), and
  `knowledge/CHANGELOG.md`.
- **Must not edit:** any code under `src/`, any rule, threshold, catalog, template, skill or agent file,
  `knowledge/firm/`, or anything under `engagements/`. A change there is a *proposal*: describe it
  in the pull request (step 6) and leave it for a person to make and approve.
- Never mark a row **Current** without an official source (standard setter or regulator page) that you
  actually read this run. Press, firm and CPE summaries may only point you to a change.
- Never delete history. Superseded rows get a note and a date, not removal.

## Steps

1. Read `knowledge/REGISTER.md`, `knowledge/sources.yaml` and `knowledge/CHANGELOG.md` (to see what was
   already found).
2. For each source in `sources.yaml`, including every national source (or the one area/standard asked for), search for: newly issued or
   approved standards and amendments, effective dates, exposure drafts and consultations closing soon,
   postponements, and regulator inspection themes. Use web search; read the official page itself.
3. Compare with the register. For each difference decide: new edition, changed effective date, newly
   proposed, or confirmed unchanged. Also re-check any row marked **Unverified**, oldest first (at least five per run).
4. Update the register rows, the "Last full review" and "Next review due" dates (next = +1 month), and the
   affected area files. Write one CHANGELOG entry dated today listing every change with its official link.
5. For each change, work out the product impact by reading the "Built into" files the register names for that
   area: which topic, rule, threshold or template would need to change, and from which period.
6. Commit to a new branch `knowledge/update-YYYY-MM-DD` and open a pull request titled
   `Knowledge update YYYY-MM-DD: <n> changes`. The body has:
   - **Changes found**: each with its source link and the effective date.
   - **Proposed product changes (not made)**: file, what would change, why, and from which period. Mark
     each "needs partner approval".
   - **Rows still unverified.**
   If nothing changed, still open the PR with the review-date update and "no changes found", so there is a
   record that the check ran.
7. Report in one short paragraph: what changed, what needs a decision, and the PR link.
