# QA record — blind run of the Risk Assessment module on the Cascade sample, 2026-11-05

**QA fixture. Never give to a judgment step.**

## How the run was done

- A separate agent with no prior context ran `/generate-risk-memo` on a fresh engagement folder containing only the
  cleaned Cascade inputs (`sample_engagement/Input/01_Risk_Assessment/` after the hint removal of 2026-11-05).
- It was forbidden to read `sample_engagement/`, `tests/`, any answer key, the ISA 240 gap review and git history.
- Team decision given in advance: no Engagement_Settings.xlsx; use the workbook's Engagement Info (Canada, ASPE,
  ISA 315 as stated).
- Firm settings: product defaults (Sample CPA LLP; rating scale "Product default 1.0").
- Scored by the session that wrote `Cascade_ANSWER-KEY.md`.

## Score against `Cascade_ANSWER-KEY.md`

| Area | Expected | Found | Result |
|---|---|---|---|
| Hard gates | HG-A discussion, HG-B Mexico component, HG-C SOC, HG-D going concern | All four (HG-B applied "in substance" and said so) | 4 / 4 |
| Contradictions | C-1 pressure, C-2 allegations, C-3 integration, C-4 ransomware not in questionnaire | All four (C-4 reported as Sub B IT detail present only on the IT tab, provenance unknown) | 4 / 4 |
| Graduated flags | 9 listed | All 9 | 9 / 9 |
| Significant risks | 6 listed | 5 as separate risks; management bias in EBITDA-sensitive estimates handled within management override (R01) and escalation E2 | 5 / 6 — accepted (see the answer key's note) |
| Revenue presumption | Not rebutted | Not rebutted, reasons per entity | Pass |

Found beyond the answer key: Sub A component materiality (USD 3.1M) may exceed group materiality (CAD 4.2M)
depending on the rate; the package uses superseded ISA 600 wording; goodwill conclusion vs margin compression;
a stricter stand-back naming PP&E, income taxes, leases, cash, equity and accruals as unaddressed.

## Output

16 risks, 5 significant; 4 hard gates; 7 escalation items; 29 changelog items; memo 28 pages. The matrix passed the
rating-scale check and recalculated without error cells.

## Tool problems the run reported, and what was done

| Problem | Fix (same day) |
|---|---|
| Module guide referred to `inputs/`, `outputs/`, `requirements.txt`, `_template/` | `src/audit_suite/risk_memo/CLAUDE.md` updated |
| Memo tables could not set column widths | Optional `widths` per table in `build_memo` |
| Group roll-up counted only exact component names | Optional `Match` list per component, plus a "Risks not assigned to any component" control row |
| `soffice --convert-to xlsx` into the same folder overwrites the source | New `python -m audit_suite.risk_memo.recalc` (temporary folder, error-cell check, PDF copy) |
| Skill step 1 unclear when there is no settings file | Skill now says: confirm the Engagement Info with the user, use it, log the gap |
