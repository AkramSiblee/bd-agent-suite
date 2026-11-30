# 03 PBC Requests: knowledge

**Covers:** PBC list, receipt tracking and client chase drafts.

Read `knowledge/REGISTER.md` first: it records the edition, effective date and verification status of every standard below. Where this file or the register disagrees with general knowledge, follow this file and the register.

## Standards relied on
- No single standard. Requests follow the audit programs you supply (`Input/03_PBC_Requests/audit_programs/`)
- ISA 600 (Revised) for component requests
- Data-protection law for the client's jurisdiction (privacy gate)

## Bangladesh engagements
- Add the Bangladesh statutory and regulatory requests to the firm's area programs: copy
  `templates/03_PBC_Requests/BD_Statutory_Audit_Program.xlsx` to `Input/03_PBC_Requests/audit_programs/`, named
  `<Entity>_BD_Statutory_Audit_Program.xlsx` (the entity comes from the file name). Delete the rows that don't
  apply (each row's Notes say who it applies to), set due dates from the phase calendar, then run `/build-pbc-list`.
  Rows with no due date are held for review, not chased.
- The item list is `knowledge/pbc/BD_Statutory_PBC_Items.csv`. Edit it there and rebuild the template with
  `python -m audit_suite.pbc.build_input_templates`. Each row's legal basis is Unverified until checked against the
  official source (register section 1c).
- Payroll, WPPF, provident fund, tax disputes and legal cases are Sensitive. Related parties and bank, finance
  company and insurer regulator reports are Restricted, so they are never chased automatically.

## Where this knowledge is built into the product
- `src/audit_suite/pbc/` (extraction, matching, chase timing, privacy gate)
- `.claude/skills/pbc-list-tracker-client-chase-agent/`

## Open items and recent changes
- The audit programs are the knowledge here. Keep the firm's current programs in `knowledge/firm/` and give the client folder the version used for that engagement.

## Firm methodology needed
- Standard audit programs by area
- Chase tone and escalation policy

Put the firm's documents in `knowledge/firm/` and list them in the register (section 3).

## Change history
- 2026-11-24: Bangladesh statutory PBC items and audit-program template added.
- 2026-11-04: first version, from the product's code and an official-source check.
