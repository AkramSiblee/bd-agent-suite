# /pbc-dashboard

Refresh and present the PBC status for an engagement (`$ARGUMENTS` = the engagement folder; set
`AUDIT_SUITE_HOME` to it).

## Steps

1. Run `python -m audit_suite.pbc.cycle --as-of <date>` (the engagement's `as_of`, or today). It rewrites
   `Output/03_PBC_Requests/PBC_Dashboard.xlsx` and `Master_Tracker.xlsx` from the PBC list, the submission log and
   the chase history. It sends nothing and drafts nothing.
2. Present from `PBC_Dashboard.xlsx`, in this order:
   - Summary: % complete, overdue, escalated, disputed, letters to draft, submissions awaiting review.
   - By Entity: call out any component significantly behind the others.
   - Overdue by Materiality: lead with Specific-Risk and Above-Performance-Materiality items; mention
     Below-Performance-Materiality items separately and without urgency.
   - Vendor-Specialist Lane: own lead times; don't compare with client cadence.
   - Disputed Lane: waiting on the Manager, not the client.
   - Privacy: drafts blocked before sending this period.

## Reminders

- Restricted items appear as a count only, never with detail, unless the person asking is the partner.
- Never let a below-materiality overdue item crowd out an above-materiality or specific-risk one.
