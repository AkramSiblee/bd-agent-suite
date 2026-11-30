---
name: risk-assessment-memo-io-spec
description: Data schemas, output specs, rating framework, and pre-delivery checklist for the Risk Assessment Memo Generator (ISA 315), scaled for group-audit and complex-engagement scenarios
---

## Input schemas

A blank client workbook with these tabs, a full ISA 315 questionnaire and a documents checklist is at `templates/01_Risk_Assessment/Risk_Assessment_Input_Package.xlsx` (built by `python -m audit_suite.risk_memo.build_input_template`). Clients may still send their own formats: map them semantically, as below.

**1. Engagement team discussion notes** (MANDATORY, ISA 315.16 / 240.15) — minutes or free notes. Extraction targets: fraud/error susceptibility points raised, "what could go wrong" scenarios, dissenting views. A missing or absent-of-content discussion is a hard gate, regardless of engagement size.

**2. Prior-year audit file** — unstructured (PDF/Word/Excel). Extraction targets: prior significant risks, prior deficiencies (design/operating, severity), prior misstatements (corrected/uncorrected, amount, cause), prior risk ratings.

**3. Current-year risk questionnaire** — flexible/client-defined, no fixed template. Semantic mapping to the 8 ISA 315 categories (entity & environment; objectives/strategies/business risks; financial performance measurement; internal control components; IT environment; related parties; fraud risk factors; going concern). Missing category = hard flag.

**4. Jurisdiction(s)** — one per entity/component. Group engagements may span multiple; each is resolved independently, and divergence from the group's primary framework is flagged.

**5. Industry/sector data** — uploaded excerpt or web-sourced, dated and cited. Recency threshold: flag if >18 months old.

**6. Group structure & component data** *(conditional — required if group audit)* — entity list, ownership %, functional currency, allocated component materiality, significant-component designation (per ISA 600: individual financial significance OR specific risk likelihood), component auditor risk assessment summaries where available.

**7. IT environment profile** — ERP system(s) per entity/component, interfaces/integrations, EUC/spreadsheet reliance areas in financial reporting, IT change log for the period, cyber incident log.

**8. Service organization reports** *(conditional)* — SOC 1/SOC 2, coverage period, complementary user-entity controls (CUECs) noted, any qualified opinions or carve-outs.

**9. Specialist/expert reports** *(conditional)* — used by client management (e.g. actuary, valuer). Extraction targets: competence/objectivity indicators, data and assumptions used, whether management reviewed the specialist's work.

**10. Materiality** *(optional)* — if absent, ratings are qualitative and the gap is logged.

## Rating framework (replaces flat H/M/L)

**The firm's scale governs.** Read `knowledge/firm/Risk_Rating_Scale.xlsx` (load it with `audit_suite.core.firm.load_scale()`): its likelihood and magnitude levels and definitions, its grid and its significant-risk criteria replace the defaults below wherever they differ. Use its exact level names; `build_matrix` refuses any row whose combined rating is not the grid's rating for that likelihood and magnitude. The memo states the scale version automatically. The defaults below are what the file ships with.

Each identified risk is scored against the **five ISA 315 (Revised) Appendix 2 inherent risk factors**:
- Complexity
- Subjectivity
- Change
- Uncertainty
- Susceptibility to misstatement due to management bias or fraud

Combined into a **likelihood × magnitude grid**:

| | Magnitude: Immaterial | Magnitude: Moderate | Magnitude: Material |
|---|---|---|---|
| Likelihood: Remote | Low | Low | Moderate |
| Likelihood: Possible | Low | Moderate | Elevated |
| Likelihood: Probable | Moderate | Elevated | Significant |

**Significant risk** is never assigned from the grid alone — it requires meeting at least one explicit criterion: new/unusual transaction, judgment-intensive/high estimation uncertainty, fraud-related, related-party, non-routine, or a presumed-fraud area (revenue recognition, management override). The grid informs the case; the criteria decide it.

## Sample input excerpt (illustrative, imperfect by design — group/complex scenario)

| Source | Content |
|---|---|
| Questionnaire Q4 (fraud) | "No unusual pressure on management to meet targets noted." |
| Questionnaire Q7 (IT) | *(left blank)* |
| Questionnaire Q9 (related parties) | "Same as last year" *(prior-year list not attached)* |
| Questionnaire Q12 (going concern) | "Cash flow tight in Q4 due to customer loss — see attached." *(attachment missing)* |
| Group structure | 3 components: Parent (Canada), Sub A (US, significant — 40% of consolidated revenue), Sub B (Mexico, not individually significant but flagged for specific fraud risk per component auditor) |
| IT profile | Parent on SAP; Sub A on legacy system feeding a manual Excel consolidation workbook (EUC) for intercompany elimination |
| SOC report | SOC 1 Type II for payroll processor — one exception noted in Q3, no client-side compensating control documented |
| Specialist report | External valuation report referenced for goodwill impairment test — report itself not provided, only management's summary conclusion |
| Engagement team discussion | Notes mention "revenue cutoff at Sub A flagged as a recurring pain point" but no formal fraud brainstorm content beyond that one line |

## Output artifact structure

**Word memo:**
1. Cover / engagement info (incl. group structure summary if applicable)
2. Executive summary
3. Engagement team discussion summary (fraud/error susceptibility)
4. Entity & environment understanding (incl. IT environment, service organizations, specialists used)
5. Group audit considerations *(conditional section)* — component materiality, significant components, component auditor risk input, cross-jurisdiction framework notes
6. Relevant assertions & inherent risk (scored against the five Appendix 2 factors)
7. Control risk (entity-level, process-level, ITGCs — design & implementation only)
8. Fraud risk (ISA 240 — override presumption, revenue recognition rebuttable presumption, related-party fraud exposure)
9. Related party transactions (ISA 550 linkage)
10. Accounting estimates (ISA 540 revised linkage, especially complex/subjective ones — e.g. the goodwill impairment valuation)
11. Significant risks (criteria-based determination, not grid-only)
12. Stand-back conclusion — explicit statement that assertion-level risk identification is complete, or named residual gaps
13. High-level linkage to planned response
14. Escalation/consultation items flagged
15. Appendix: Changelog

**Excel risk matrix — tabs:**
- Risk Register: Entity/Component | Account | Assertion | Transaction type (routine/non-routine/judgmental) | Inherent risk factor(s) triggered | Likelihood | Magnitude | Combined rating | Control risk | Combined RMM | Significant risk (Y/N + criterion met) | Rationale | Source
- Group Roll-up *(conditional)*: component-level risks rolled to group significance
- ITGC & Service Org Coverage Map
- Escalation Log: item, trigger type, consultation required, status
- Changelog
- Source Index (cross-ref to questionnaire Q# / prior-year page / industry citation / component auditor input)

## Two-tier flagging framework

**Hard gates** (block memo finalization until resolved):
- Missing or contentless engagement team discussion documentation
- Missing jurisdiction for any entity/component
- Fraud-risk section of questionnaire entirely missing
- Prior-year file unavailable on a continuing engagement
- Significant component with no risk input at all
- SOC report exception/carve-out with no compensating procedure noted
- Going-concern indicator raised with no linked estimate/disclosure follow-up

**Graduated flags** (documented, don't block):
- Ambiguous questionnaire answer
- Stale prior-year risk carried forward without current-year evidence
- Partial industry data coverage
- No materiality provided (rating done qualitatively)
- EUC/spreadsheet reliance without a compensating control noted
- Specialist report referenced but underlying report/data not reviewed
- Stale group structure data

## Formatting & audit trail

- Every rating in the Excel matrix links to a rationale + source cross-reference
- Word memo footnotes cite questionnaire Q# / prior-year page / industry source / component auditor input
- Firm-neutral tone in the text. Letterhead, logo, footer and sign-off lines come from `knowledge/firm/Firm_Profile.xlsx` and are added by `build_memo`; never type a firm name into the payload

## Pre-delivery checklist

- [ ] Engagement team discussion documented and substantively populated (not a placeholder line)
- [ ] Jurisdiction(s) confirmed and standard cited consistently, divergences flagged
- [ ] All 8 ISA 315 questionnaire categories mapped or explicitly flagged missing
- [ ] Group component risks rolled up to group significance (if applicable)
- [ ] ITGC, service organization, and specialist coverage explicitly addressed
- [ ] Fraud risk override presumption present regardless of questionnaire inputs
- [ ] Every risk rating scored against the five inherent risk factors, with rationale + source
- [ ] Significant risks list determined against explicit criteria, not the grid alone
- [ ] Stand-back conclusion explicit — no implied completeness
- [ ] Escalation items logged and routed, none silently absorbed
- [ ] Changelog complete — no silent assumptions
- [ ] Matrix and memo cross-references match

## Changelog table structure

| Item | Description | Status (Pending/Resolved) | Impact if unresolved |
|---|---|---|---|

## Escalation Log table structure

| Item | Trigger type (fraud/going concern/estimate dispute/group disagreement) | Consultation required | Status |
|---|---|---|---|
