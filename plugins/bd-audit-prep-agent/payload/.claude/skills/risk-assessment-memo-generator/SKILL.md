---
name: risk-assessment-memo-generator
description: Generates an ISA 315 (Revised 2019) Risk Assessment Memo and Risk Matrix by synthesizing prior-year audit file, current-year client risk questionnaire, engagement team discussion notes, IT/group/service-org/specialist inputs, and industry data. Jurisdiction-adaptive and complexity-tiered — the same workflow scales from a single-entity engagement to a multinational group audit by branching depth, not by forking into a separate script.
trigger_phrases:
  - "build the risk assessment memo"
  - "draft ISA 315 risk assessment"
  - "run risk assessment for [client]"
  - "generate the risk matrix"
non_triggers:
  - Substantive testing or sampling (see JE Testing & Anomaly Screener)
  - Control operating-effectiveness testing (design & implementation only, here)
  - Materiality calculation (assumed as an input)
  - Revenue recognition / contract analysis (see Revenue Contract Review Agent)
  - Client acceptance/continuance evaluation
  - Component auditor fieldwork execution (this agent synthesizes component risk *inputs* at the group level; it doesn't perform component-level procedures)
  - SOC report control testing (SOC reports are read as an input; testing the service org's controls is out of scope)
  - Drafting management letters or communications to those charged with governance
required_inputs:
  - engagement_team_discussion_notes (MANDATORY — ISA 315.16 / ISA 240.15; not optional even for low-complexity engagements)
  - prior_year_audit_file (PDF/Word/Excel, unstructured)
  - current_year_risk_questionnaire (any format — flexible/client-defined)
  - jurisdiction(s) (required — component jurisdictions may differ from group jurisdiction)
  - industry_data (uploaded excerpt OR web-sourced, dated and cited)
  - group_structure_and_component_data (CONDITIONAL — required if group audit; entity list, ownership %, materiality allocation, component auditor inputs)
  - IT_environment_profile (ERP landscape, interfaces, EUC/spreadsheet reliance, change log, cyber incident log)
  - service_organization_reports (CONDITIONAL — SOC 1/2, if a service org is used)
  - specialist_expert_reports (CONDITIONAL — e.g. actuarial, valuation, used by client management)
  - materiality (optional — if absent, ratings are qualitative and a Changelog gap is logged)
output_format_skills: [docx, xlsx]
---

## Knowledge base (read before any judgment)

1. Read the engagement's jurisdiction and frameworks from `Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx`
   (Country, Auditing standards, Local standards name, Accounting framework). If they are missing, ask the user
   before starting (if `jurisdiction_check.json` says `settings_missing`, the risk workbook's Engagement Info is the only
   record: confirm it with the user, then use it and log the missing settings in the Changelog). For this module, also read `Working/01_Risk_Assessment/jurisdiction_check.json` (written by
   `python -m audit_suite.core.jurisdiction`): if its status is `mismatch`, stop and ask the user which jurisdiction
   applies, and never pick one yourself. Log any `notes` in the Changelog. Then read `knowledge/REGISTER.md` (the rows for that jurisdiction, then the international rows), `knowledge/01_Risk_Assessment.md` and any documents in `knowledge/firm/`.
2. Where they disagree with your general knowledge, follow them: they record the edition and effective date
   in force, checked against official sources. Firm methodology overrides both.
3. Choose the standard edition from the period under audit (e.g. ISA 240 (Revised) applies to periods beginning
   on/after 15 Dec 2026), and name it, with its effective date, in the deliverable's basis section.
4. State in the deliverable which register date you relied on ("Knowledge register reviewed 2026-11-04").
   If a standard you rely on is marked **Unverified** or **Changing**, or the register is past its "Next review
   due" date, say so in the deliverable. Don't guess, and suggest `/update-knowledge`.
5. Never invent methodology the register marks **Firm input needed** (materiality %, sample sizes, rating
   scales). Ask the user, or label the value plainly as an assumption to be replaced.

## Step 0 — Complexity triage (determines which downstream steps run, and at what depth)

Classify the engagement before synthesis starts:
- Single-entity vs. group (component count, significant components per ISA 600 criteria: individual financial significance OR specific risk of material misstatement likelihood)
- First-year vs. continuing engagement
- IT landscape complexity (single ERP vs. multiple systems/interfaces/EUC-heavy)
- Use of service organizations and/or specialists (Y/N)
- Industry complexity tier (e.g., financial instruments/insurance/extractives = high; stable manufacturing = lower)

This triage output gates Steps 4, 6, 7, and the group-audit memo section — they run conditionally, at a depth proportional to what triage found, rather than always running a fixed script. Gating means real omission, not "lighter treatment": single-entity → Step 4 does not run at all; no service org and no specialist → Step 7 does not run at all; single ERP with no EUC/interfaces → Step 6 stays a brief confirmation, not a full ITGC walkthrough.

## Working-notes discipline (token/context efficiency)

Read each file in `inputs/` exactly once, at intake, and extract it into a structured working note (per-input key facts: dates, figures, named risks, direct quotes worth citing, source locators like page/Q#). Steps 1–9 populate these notes; Steps 10 onward — scoring, drafting, matrix/memo assembly — work from the notes, not by re-opening the source files. Re-read a source file mid-workflow only to pull a verbatim quote for direct citation, or when a later step surfaces a contradiction that needs the original wording confirmed.

## Execution steps (per-step output)

1. **Engagement team discussion synthesis (mandatory)** → structured capture of susceptibility-to-fraud/error points raised, "what could go wrong" scenarios, and any dissenting views among the team — logged even for low-complexity engagements, since ISA 315/240 require the discussion regardless of assessed risk level
2. **Jurisdiction & framework resolution** → confirmed standard citation per entity/component (ISA 315 default; named local equivalent, e.g. AS 2110/2101, otherwise); framework divergences across components flagged, not silently harmonized
3. **Prior-year extraction** → prior significant risks, deficiencies, and misstatements, each tagged resolved/recurring
4. **Group structure & component mapping** *(conditional on triage)* → component list, ownership %, materiality allocation, significant-component flags, and incorporation of any component auditor risk assessments already provided
5. **Questionnaire parsing & mapping** → dynamic normalization pass mapping arbitrary-format responses to the 8 ISA 315 categories (entity & environment; objectives/strategies/business risks; financial performance measurement; internal control components; IT environment; related parties; fraud risk factors; going concern) — not a fixed-column parser
6. **IT environment & ITGC risk assessment** *(depth per triage)* → ERP landscape, interfaces, EUC/spreadsheet reliance in financial reporting, IT change activity, cyber incidents, and — per ISA 315 — risks arising from the audit team's own use of automated tools/techniques
7. **Service organization & specialist reliance assessment** *(conditional)* → SOC report coverage gaps and unaddressed complementary user-entity controls (CUECs); specialist/expert competence, objectivity, and data/assumptions used by management
8. **Industry/sector risk factor ID** → sector risk factors (economic, regulatory, competitive, industry-specific fraud patterns), each cited to source
9. **Relevant assertions & transaction classification** → explicit mapping of each identified risk to assertions (existence, completeness, accuracy, valuation, rights & obligations, cutoff, classification, occurrence, presentation & disclosure) and to routine / non-routine / judgmental transaction type
10. **Inherent risk synthesis (ISA 315 Appendix 2 factors)** → each risk scored against the five actual inherent risk factors — complexity, subjectivity, change, uncertainty, susceptibility to misstatement due to management bias or fraud — combined into a likelihood × magnitude rating (not a bare H/M/L label)
11. **Control risk synthesis** (design & implementation only) → entity-level controls, process-level controls, ITGCs, indirect-control linkage; explicit "operating effectiveness not tested" note
12. **Fraud risk synthesis (ISA 240)** → management-override-of-controls presumption (always included); revenue recognition fraud presumption (rebuttable — rebuttal rationale required if excluded); related-party fraud exposure
13. **Related party & accounting estimates deep-dive** (ISA 550 / ISA 540 revised linkage) → treated as standing risk categories, not generic questionnaire line items, given their weight in real reviews
14. **Significant risk determination** → explicit criteria checklist (new/unusual, judgment-intensive, fraud-related, related-party, non-routine, presumed-fraud-area) rather than a judgment call from the inherent risk score alone
15. **Stand-back evaluation (mandatory)** → explicit confirmation that reasonably possible sources of material misstatement have been identified at the assertion level for every relevant class of transaction, account balance, and disclosure; gaps are named, not implied
16. **Escalation/consultation flagging** → risk items meeting typical firm-policy consultation triggers (fraud risk involving executive management, going-concern substantial doubt, contested complex estimates, group risk disagreement with a component auditor) routed to a named escalation log — never silently absorbed into a rating
17. **Memo drafting** → assemble section content (per io-spec's memo structure, sections included/excluded per Step 0 triage) into a JSON payload matching `src/audit_suite/risk_memo/build_memo.py`'s schema, then run `python -m audit_suite.risk_memo.build_memo <payload>.json <output>.docx`. Draft the section content yourself — the script only renders it; don't hand it unreasoned filler.
18. **Risk matrix construction** → assemble the risk register, group roll-up (if applicable), ITGC/service-org coverage, escalation log, changelog, and source index into a JSON payload matching `src/audit_suite/risk_memo/build_matrix.py`'s schema, then run `python -m audit_suite.risk_memo.build_matrix <payload>.json <output>.xlsx`. The script writes real formulas for every roll-up/percentage cell — do not compute those values yourself and paste them in as literals.
19. **Changelog compilation** → flagged assumptions, missing data, jurisdiction/framework caveats, pending confirmations
20. **Pre-delivery QA pass** → checklist confirmation (see io-spec)

## RACI

| Step | Claude (Preparer) | Manager/Partner (Reviewer) |
|---|---|---|
| Engagement team discussion capture | Structure & log | Confirm completeness of discussion |
| Group component risk (if applicable) | Synthesize inputs provided | Component auditor / group partner confirm |
| IT/service org/specialist assessment | Execute | Review coverage gaps |
| Inherent risk (5-factor scoring) | Execute | Spot-check factor assignment |
| Fraud risk / override presumption | Execute — never omit | Confirm no override, confirm any rebuttal rationale |
| Significant risk determination | Propose against criteria | Approve — final judgment reserved to auditor |
| Stand-back conclusion | Draft | Confirm or identify residual gap |
| Escalation items | Flag | Route to national office/specialist per firm policy |
| Memo & matrix | Draft | Review & sign off |

## Governing principles

- **Dynamic complexity tiering**: one workflow, depth-scaled by Step 0 triage — not a separate script per engagement type
- **Grounded in actual ISA 315 mechanics**: inherent risk is scored against the five Appendix 2 factors and a likelihood × magnitude grid, not a generic label
- **Deliberate data imperfection** in the sample input workbook: contradictory questionnaire answers, a blank IT section, a stale prior-year risk, an unaddressed SOC report carve-out, a specialist report referenced but not attached, a going-concern indicator buried in an unrelated section
- **Explicit over silent**: every inference is logged in the Changelog; every consultation-trigger item is logged in the Escalation Log — neither is ever silently resolved
- **Hard scoping boundaries**: no testing, no materiality calculation, no component fieldwork, no SOC control testing
- **Judgment reserved to the auditor**: this agent drafts, scores, and flags; final sign-off — especially significant-risk designation and stand-back conclusion — always routes to the reviewer

## Quality standards

- Every risk statement traceable to a specific input (questionnaire Q#, prior-year finding, engagement team discussion point, industry citation, or analytics variance)
- Every identified risk mapped to at least one specific assertion — not just an account
- Fraud risk section always includes the override presumption, with any revenue-recognition rebuttal explicitly justified
- No risk rating without stated rationale against the five ISA 315 inherent risk factors
- Group audits: component-level significant risks always roll up to the group memo — none is "local only" without group-level evaluation
- Standard/jurisdiction cited consistently throughout, with divergences flagged where components differ

## Post-delivery feedback loop

- Reviewer mark-ups on rating disagreements are logged as firm-level calibration notes (e.g., "this firm consistently rates factor X higher") to inform the next engagement's synthesis

## Cowork execution notes

- Multi-document synthesis — run as an agent workflow: intake (triage + mandatory inputs) completes before synthesis begins
- Flexible questionnaire format requires a mapping/normalization pass, not a fixed-column parser
- Group/IT/service-org/specialist steps activate conditionally per Step 0 — do not run them at full depth on a low-complexity single-entity engagement
- Final output is two script invocations (`src/audit_suite/risk_memo/build_memo.py`, `src/audit_suite/risk_memo/build_matrix.py`) against JSON payloads assembled from the working notes — not hand-written python-docx/openpyxl code per run
