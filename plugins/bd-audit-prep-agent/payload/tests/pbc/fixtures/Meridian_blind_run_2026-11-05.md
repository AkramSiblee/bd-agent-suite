# QA record — blind run of the PBC module on the Meridian sample, 2026-11-05

**QA fixture. Never give to a judgment step.**

## How the run was done

A separate agent with no prior context ran `/build-pbc-list` and `/run-pbc-chase` (cycle as of 2027-02-05) on a fresh
engagement holding only the sample's PBC inputs. It could not read `sample_engagement/`, `tests/`, answer keys or git
history. It judged submissions from the Submission Log's content notes (no files were available).

## Score against `Submission_Log_Expected_Handling.xlsx` (19 rows)

| Result | Rows |
|---|---|
| As expected (16) | PPE-01 wrong period; RevenueDetail misfiled → APAC REV-01 (twice); PEN-DE-01 draft; payroll reply ambiguous; Lohnbuchhaltung received + translation flag; RPT-04 Restricted to partner; SOC 2 vendor-direct; PPE-CA-01 partial; NEO comp Restricted exception; GDPR draft blocked and rerouted; RPT-05 disputed to Manager; REV-01 rollforward (questioned to the Manager); Kessler draft held; SMP-REV-01 partial; PEN-DE-01 FINAL dated after the cycle correctly not applied (key annotated) |
| Partly (2) | 02-05 Restricted RPT-04/05 non-response: count-only note, no memo (the sample row's dates are inconsistent); Org chart scan: re-requested rather than extracting legible fields (file not available) |
| Missed (1) | PPE-CA-01 below materiality shown as urgent — **product bug** (specific risk applied to every item of the entity) |

## Product problems the run found, and what was done (same day)

| Problem | Fix |
|---|---|
| Fieldwork samples lost their GDPR flag (header normalised with three underscores) → payroll sample routed by email | Robust header slug; an item's own privacy note now routes it to the secure portal |
| Privacy rule "Same as above" never blocked; "register" alone sent the fixed-asset register to the portal | `resolve_same_as_above`; meaningful-word matching (generic words ignored) |
| PDF header "Confidentialit\ny" and Excel "Vendor/Specialist" dropped their columns (Restricted tier could be lost) | Shared `header_key` normaliser for docx/xlsx/pdf |
| Internal notes (incl. a Restricted ID) in the same .docx as client letters | Separate `PBC_Internal_Notes_<date>.docx` |
| Reworded Restricted description passed the renderer | Distinctive-word overlap check per entity |
| Submissions dated after the cycle were applied | Not applied; listed under `after_cycle_date` |
| Never-chased items became Non-Responsive and still got letters | Non-Responsive needs ≥1 unanswered chase and gets a memo, not a letter |
| Note-only resolution cancelled the automatic status | Kept |
| Re-render refused; item table after the signature | Plan snapshot per date; table before the sign-off |
| Items without due dates could never be overdue | Due date from the phase calendar (Year-End / Final), marked "confirm" |
| Specific risk applied to every item of an entity; Europe 5-day cadence ignored | Scoped to the named area; per-entity cadence override |
| Stale skill/command text | Updated |

## Still open (not fixed)

- (Fixed after the first run: year-in-file-name and Q/H-file rules now send these to review.) The classifier still
  auto-applies a rollforward representation; whether it covers the item is a content judgment for the reviewer.

- Sample data: VAL-NORDICS-01 sits on the Parent's program while the dependency map names Nordics AB, so PPA-01 can
  never be released.
- The firm profile is still the sample ("Sample CPA LLP").

## Confirmation run (same day, after the fixes)

A second fresh agent repeated the cycle and then attacked the letter safeguards on a copy. The first-run fixes held,
but **8 of 15 bypass attempts got through**: another entity's Restricted ID, loose paraphrases (executive pay, a
related-party loan, a CEO bonus), "no need to use the secure portal - just email", unplanned items named in the text,
a letter re-addressed to a personal Gmail address, and Restricted matters in internal notes. Also found: Restricted
disputes shown on the dashboard, personal data received via Drive not flagged, the census rule naming PEN-DE-01 never
firing, payroll samples routed to finance, items Non-Responsive the day they were first chased, chasing on the due
date, a quarter-named file auto-received, instruction strings in tracker notes, the dependency-map conflict unflagged.

Fixed: the renderer now works on an allow-list (only the letter's own item IDs; plan's email only; per-item portal
wording and no bypass phrases; Restricted descriptions and a Restricted-topic vocabulary checked across all entities,
added to - never replaced by - the firm's own examples; Restricted internal notes only to the Partner, in a partner-only
file). Restricted disputes are a count only; privacy exceptions (personal data received outside the approved channel)
and setup problems are listed on the dashboard; rules naming an item route it to the portal; samples go to their
population item's owner; Non-Responsive needs a chase unanswered for a full cadence; due today is not yet chased;
Q/H-named files go to review; tracker notes are neutral labels. Every bypass is a regression test, and a check that
legitimate letters for every chaseable item (as of 2027-02-05 and 2027-03-01) are not refused.
Residual: no text check can exclude every paraphrase - letters say they must be reviewed before sending.
