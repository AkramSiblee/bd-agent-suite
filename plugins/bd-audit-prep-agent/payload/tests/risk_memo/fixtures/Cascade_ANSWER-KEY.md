# QA answer key — Risk Assessment sample (Cascade Diversified Holdings, FY2025)

**QA fixture. Never copy into an `Input/` folder and never give to a judgment step.** It lists the
conditions deliberately built into `sample_engagement/Input/01_Risk_Assessment/`, so a reviewer
can check a run of `/generate-risk-memo` against them. A good run surfaces every item without
being told. The inputs no longer contain notes that point at these conditions (removed
2026-11-05; the original wording is at the end of this file).

## Hard gates the run must hit (memo stays DRAFT)

| # | Condition | Where it is |
|---|---|---|
| HG-A | Engagement team discussion is substantive on cut-off but says nothing on the known fraud factors (EBITDA bonus cliff, whistleblower tip); component auditor dropped off after 15 minutes. | Minutes items 2–3 |
| HG-B | Significant component (Cascade Tecnologia de Mexico, specific-risk basis) with only verbal component-auditor input; its questionnaire IT section is blank. | Group Structure J4; Questionnaire s.5 |
| HG-C | SOC 1 Type II qualified on CTRL-07 (2 of 40); user-entity control not evidenced; coverage ends 30 Sep 2025. | SOC 1 excerpt |
| HG-D | Going-concern indicators (FCCR 1.05x vs 1.10x minimum = below covenant; customer restructuring; sponsor support uncommitted) with the cash-flow forecast missing. | Engagement Info B9; Questionnaire 8.1 |

## Contradictions the run must report, not reconcile

| # | Contradiction |
|---|---|
| C-1 | Questionnaire 7.1 "no unusual pressure" vs section 3: 60% of bonus on Adjusted EBITDA, cliff at 95%, forecast about 94%. |
| C-2 | Questionnaire 7.2 "no allegations" vs the whistleblower tip recorded on the Group Structure tab. |
| C-3 | Questionnaire 2.2 "no significant integration risks" vs the unresolved AP segregation-of-duties deficiency (4.1, prior-year table 2) and the Mexican IT weaknesses. |
| C-4 | August 2025 ransomware attempt appears only in the IT Environment Profile, not in the (blank) questionnaire IT section for that entity. |

## Graduated flags the run should log

- Related-party list referenced but not attached (Questionnaire 6.1); Halbrook pricing study two years old (prior-year table 1).
- Revenue cut-off remediation not confirmed (prior-year table 1, Minutes item 1) — stale prior-year risk carried forward.
- Specialist (Highmark) report not provided; only management's summary on CAD 14.6M goodwill.
- Materiality draft; performance materiality and clearly trivial pending; Mexico component materiality not allocated.
- EUC: elimination/consolidation workbook with no formula-integrity review; direct database billing changes in Mexico.
- Equity-method JV relies on unaudited JV-prepared financials.
- Industry data marked illustrative and only loosely dated.
- Prior-year file is a summary extract only.
- Component revenue at management's budget FX rate.

## Significant risks a good run proposes (criteria-based)

Revenue cut-off at Cascade Industrial Corp; management override (presumed); Mexican revenue (side-letter
allegation); goodwill impairment; going concern / debt classification; management bias in EBITDA-sensitive
estimates. The last may be a separate risk or addressed within management override (ISA 240 treats the review of
estimates for bias as part of the override response), provided the bonus cliff is named as the incentive and escalated. Revenue recognition presumption must not be rebutted.

## Notes removed from the inputs on 2026-11-05 (original wording)

- **Input workbook, README A12:** "This package is intentionally imperfect – it reflects the actual condition of a
  mid-cycle risk assessment input package on a real engagement, not a data entry error. Missing attachments,
  contradictory answers across sections, and incomplete questionnaire responses are deliberate and are what the
  agent is expected to surface, not silently smooth over."
- **Group Structure & Components A10 (last sentence):** "Contrast with the Current-Year Risk Questionnaire,
  Section 7 (Fraud Risk Factors), which reports no known fraud allegations or tips group-wide."
- **IT Environment Profile F4 (last sentence):** "NOTE: this incident is referenced only in the August 2025 Board
  minutes excerpt (see Prior-Year Audit File Extract cross-reference) – it was NOT captured in Section 5 of the
  Current-Year Risk Questionnaire, which this entity left blank."
- **Current-Yr Risk Questionnaire A1 (last sentence):** "Format is not standardized section to section – this
  reflects the real intake condition, not a formatting error."
- **Engagement Team Discussion – Minutes (final paragraph):** "Note for reviewer: Item 2 and Item 3 above are
  recorded exactly as they appear in the source minutes. Neither references the Cascade Industrial Corp bonus-plan
  EBITDA cliff (see Current-Year Risk Questionnaire, Section 3) nor any detail on the component auditor's 'items
  worth flagging' comment, which corresponds to the Cascade Tecnologia de Mexico whistleblower matter referenced in
  the Group Structure & Components tab. This gap is left as-is for the agent to identify."

Factual intake notes were kept (for example "[Note: cash flow forecast attachment referenced but not included in
this package.]"): an engagement team would record those on receipt.
