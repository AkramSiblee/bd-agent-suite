---
name: advisory-suite
description: Orchestrator of the Chartered Accountants' Advisory Suite (Bangladesh): the entry point for any client advisory request. Use when the user asks for a business review, budget, rolling forecast, business case, valuation or plan evaluation for a client, asks "what can the agent do", or asks which part of the agent did what. Picks the service, confirms client and scope, runs the modules in order (Intake, Review, Plan, Value, Reporting, QA) with their checkpoints, connects their hand-offs (Review history -> Plan budget -> next Review), and reports who did what. It computes nothing itself.
---

# Advisory Suite Orchestrator (0)

**Your job:** understand what the firm user wants, turn it into one of the services below, confirm client and scope,
then run the modules in order. Each module's own skill holds its method. You never calculate, parse or write a
deliverable yourself. You route, pass hand-offs, stop at checkpoints, and tell the user plainly which part did what.

Design reference: `docs/advisory-suite-design.md` (§3 modules, §4 attribution, §5 hand-offs, §6 services).

## Step 0: every request

1. **Client.** One folder per client under the data root (`config/data-paths.json`). Confirm which client;
   run with `BR_CLIENT=<client>` or update `active_client`. Never mix clients. New client: create
   `<client>/Input` and `<client>/Output`.
2. **Client profile.** `<client>/Client-Profile.json` (template: `config/client-profile.template.json`): company
   category (sets the tax rate), cashless status, turnover-tax category, WPPF, framework (IFRS default; IFRS for SMEs),
   income-year start (July), VAT regime, industry pack(s), and **assurance_client** / PIE / listed. If it is
   missing, ask once for the missing facts and save it. Don't ask again in later engagements.
3. **Setup check.** `python scripts/verify_setup.py`.
4. **Engagement id** (the folder under `Output/`):

   | Service | Id pattern | Example |
   |---|---|---|
   | Business review | period | `2026-Q3`, `2025-FY` |
   | Budget | `<year>-Budget` | `2027-Budget` |
   | Rolling forecast | `<yyyy-mm>-Forecast` | `2026-10-Forecast` |
   | Business case / projection | `<year>-Plan` | `2027-Plan` |
   | Valuation support | uses the Plan engagement it values | `2027-Plan` |

## Service menu

| # | Service (what the user says) | Modules, in order | Hard checkpoints 👤 | Status |
|---|---|---|---|---|
| A | **Business review** ("run this month's / quarter's review") | ① Intake → 👤 → ② Review → ⑤ Reporting → ⑥ QA; then write `history.json` | After the Data Validation Report | ✅ |
| B | **Annual budget** ("build next year's budget") | ② history → ③ Plan (`budget-general` pack) → 👤 → ⑥ verify → 👤 approval → `budget.json` → ⑤ Reporting | Assumptions + forecast/projection class; budget approval | ✅ |
| C | **Rolling forecast** ("re-forecast the rest of the year") | ② latest history → ③ Plan (`budget-general`, start = next month) → 👤 → ⑤ → ⑥ | Material assumption changes | ✅ (same tools as B) |
| D | **13-week cash flow** ("will we have enough cash through Eid and the VAT quarter?") | ③ Plan (`cash13_engine.py`) → 👤 → ⑥ verify → ⑤ `cash13_report.py` → ⑥ | Opening cash, AR collectability, weekly sales/purchases, scheduled payments | ✅ |
| E | **Lender package** ("the bank wants projections") | ② → ③ (with `max_debt_ebitda` + `30_Lender_Brief`) → 👤 → ⑤ `lender_package.py` → ⑥ | Covenant definitions; the request wording | ✅ |
| F | **New-venture business case** ("does this project make sense?") | ③ Plan (industry pack, no history) → 👤 → ④ Value → 👤 → ⑤ → ⑥ | Assumptions; valuation inputs | ✅ for packs that exist |
| H | **Capital project appraisal** ("should we build the new line?", "the bank wants the project's IRR and DSCR") | ③ Plan (`scripts/capex/`: inputs → build → verify) → 👤 → ⑤ `bank_project_proposal.py` → business case (skill `advisory-business-case`: interview → research → narrative → check → build) → 👤 client confirms → ⑥ | Evidence for every input (quotations, offer letter, ramp-up); scenarios; the bank's capital and policy; client confirmation of every narrative section | ✅ |
| I | **Market / sector research** ("how big is the market, who has what share, what are the rules and incentives?") | ③ Plan research (skill `advisory-market-research`: scope → search and read → record → check → report) → 👤 → feeds F / H | The research question and scope; the gaps | ✅ |
| G | **Valuation support / plan evaluation** | independence screen 👤 → ② (if history) → ③ → ④ Value → 👤 → ⑤ → ⑥ | Independence; WACC, weights, range | ✅ |

**5-year integrated model (use first for an industry business plan):** `scripts/model5y/` — retail-ecommerce, solar-pv,
oil-gas, utility-electric, manufacturing, construction, real-estate, restaurants, healthcare-dental, professional-services, saas. One formatted input file
(`python scripts/model5y/make_input.py --industry <id> --first-fy <YYYY> [--company-category <cat>] [--cashless]
[--turnover-category <cat>] [--no-wppf] --out <file>`; FY2028 = 1 Jul 2027 to 30 Jun 2028), then
`build_model.py --input <file> --client <client>`, `verify_model.py <engagement root>`, then the memo and deck with
`python scripts/report/model5y_report.py <engagement root>` (figures read from the Excel-recalculated results only). Each industry file's
OVERVIEW explains the business, the key drivers and what is not modelled; the model's Industry tab shows it.

**Monthly packs (monthly budgets, 13-week cash flow, project finance):** `retail-ecommerce`, `solar-pv` (single-project finance; the Value module uses `scripts/value/project_valuation.py`)
and `budget-general`. Each has a `reference.md` with
the data to ask for, Bangladesh specifics and traps: read it before a plan. If a business fits none, use `budget-general`
(history-based) and say so. **Never improvise a pack.**

## How to run each module

- **① Intake + ② Review:** follow `.claude/skills/business-review-automation/SKILL.md` exactly (Phases 0-9). Phases
  1-2.5 run in a fresh `general-purpose` agent and pause at the Data Validation Report. At the end of the review,
  write the history hand-off:
  - single entity, single currency: `python scripts/review/export_history.py --input <file> --period <id>`;
  - consolidated groups: the cycle model writes `_handoff/history.json` in the same schema.
- **③ Plan:** follow `.claude/skills/advisory-plan/SKILL.md`. For a budget or forecast from history:
  `python scripts/plan/plan_from_history.py --history <Output>/<review id> --engagement <id> --start <yyyy-mm> --periods N
  --min-cash .. --revolver-limit .. --min-dscr ..` → 👤 put management's answers in an answers file (`--answers`;
  every answer has a source and citation) → `projection_engine.py` → `verify_plan.py`.
- **Budget approval 👤 (B, C):** only after the user (or the named client approver) approves:
  `python scripts/plan/export_budget.py <Output>/<id> --approved-by "<name, role>" --approved-on <date>`.
  The next Review cycle finds this budget automatically when the client's file has no budget tab
  (`profile_inputs.py` marks it Present from the Plan module; cycle scripts read it with `brlib.plan_budget_rows`).
  A budget tab in the client's own file always takes precedence.
- **13-week cash flow (D):** blank input `python scripts/plan/make_cash13_template.py --out <client>/Input/<id>_13W_Input.xlsx`
  (example: `sample-data/plan-test-data/Padma_13W_Input_2026-11.xlsx`). Fill every row with a source tag:
  - AR with collectability (anything doubtful at 0% with a note);
  - AP with payment dates;
  - weekly sales and purchases with lags;
  - scheduled payments (including advance income tax on 15 Sep / Dec / Mar / Jun);
  - VAT owing at the start.

  Then run `python scripts/plan/cash13_engine.py --input <file> --client <client>` and
  `python scripts/plan/verify_cash13.py <root>`. VAT payments and due dates come from the tax table (VAT Act s.64:
  from 1 October 2026 a monthly return (Mushak 9.1) for every tax period, with the net VAT paid, within 15 days after
  the month-end, i.e. by the 15th of the following month; quarterly returns were allowed only for July-September 2026;
  a Friday-Saturday due date moves to the next working day). Supplementary duty, advance
  tax on imports and public holidays are not modelled; say so when material.
- **Lender package (E):** run the Plan with the facility's covenants in `00_Plan_Setup` (`min_dscr`, `max_debt_ebitda`)
  and the request in `30_Lender_Brief` (🧠 drafted with the user, 👤 confirmed). Then
  `python scripts/report/lender_package.py <root>`. It adds the latest 13-week cash flow for the client automatically.
  Historical statements are attached by the firm; the package says so if no Review history exists.
- **④ Value:** follow `.claude/skills/advisory-value/SKILL.md`. Packs whose `valuation.json` says `"approach": "project"`
  (solar) run `python scripts/value/project_valuation.py --input <file> --engagement-root <root>` instead of
  `valuation_engine.py`. The independence screen runs first. Do not ask the
  engine to skip it.
- **⑤ Reporting:** Review memo and deck come from the cycle builders (shared kits). Plan: `python scripts/report/plan_report.py <root>`.
  Value: `python scripts/report/value_report.py <root>`. Then `render_deck.py` and look at every slide.
- **⑥ QA (every service, before delivery):**
  - `final_qa.py --period <id> --currency <CCY> --module <Review|Plan|Value>` (add `--allow PLACEHOLDER` for Plan and Value);
  - the module's verify script;
  - `python scripts/qa/xlsx_audit.py <Output>/<id>`: every Excel output formula-driven (typed numbers only for input
    data; no constants inside formulas). The module verify scripts already run it; run it on the whole folder too;
  - `python scripts/qa/check_attribution.py <Output>/<id>`.

  A FAIL goes back to the module that owns it. Never deliver around it.

## Telling the user who did what (every service)

At the end, run `python scripts/qa/engagement_summary.py <Output>/<id>` (or `--client <client>` for a multi-engagement
service like B→next A). Report in plain words, using three labels:
- **⚙ scripts** computed: "The Plan engine built the three statements; Excel recalculation matched it."
- **🧠 judgment (you)** decided: "I classified it as a forecast because…; I proposed 3% G&A growth because…"
- **👤 the user / client** approved: "You approved the budget on 15 Jun; the Managing Director is recorded as approver."

Point to the deliverables by folder: `1_Validation`, `2_Review`, `3_Plan`, `4_Value`, `5_Signoff`.

## Rules that never bend
- One client at a time; inputs are never modified.
- Every figure comes from a module's output. Never retype or estimate one in conversation.
- Market data and benchmarks need citations (D2). Tax rates come only from `config/bangladesh-tax-tables.json`.
- Checkpoints marked 👤 are unconditional, even if everything is HIGH confidence.
- Standards wording (IFRS / IFRS for SMEs, ISRS 4410, ISAE 3400 forecast / projection, IVS, ICAB Code independence)
  comes from `config/firm-profile.json` and `references/bangladesh/`. The suite never asserts compliance on the firm's behalf.

## Tests (run after changing any module)
- Review: the Bangladesh practice client (`TEST-BD-Sample-FY2026`, worked build `scripts/reference/bd_sample_fy2026/`;
  `developer/test-cases/bd-sample/check_case.py`, 9 checks) and Meridian (`TEST-Meridian-FY2025`): `final_qa`,
  `check_attribution`.
- Plan / Value: `developer/test-cases/retail-ecommerce/` (30 + 16 checks).
- Review → Plan → Review loop: `python developer/test-cases/review-plan-loop/run_loop.py` (14 checks).
- 13-week cash flow: `developer/test-cases/cash13/` (13 checks). Lender package: `check_lender_case.py` (11 checks).
- Monthly packs: `developer/test-cases/solar-pv/pack_test.py` (28), against `developer/test-cases/_shared/ref_model.py` (runner `_shared/pack_harness.py`).
- 5-year model: `developer/test-cases/model5y-<industry>/check_case.py` (retail 14, solar 17, oil-gas 17, utility 17,
  manufacturing 16, construction 16, real-estate 15, restaurants 15, healthcare-dental 16, professional-services 16, saas 16), against `_shared/ref5y.py`;
  memo and deck for all eleven: `python developer/test-cases/model5y-reports.py` (11).
