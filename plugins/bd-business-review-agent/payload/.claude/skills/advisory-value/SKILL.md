---
name: advisory-value
description: Value module of the Chartered Accountants' Advisory Suite (Bangladesh). Use when the user wants valuation-support analysis or a go / no-go evaluation of a client's plan or business case: DCF, capitalized cash flow (Third Schedule tax-shield method), market multiples, a weighted indicated range and a scorecard. Runs only on a verified Plan module projection, screens independence first, and frames everything as supporting analysis for the firm's qualified valuer, never as a valuation conclusion. Not for building the projection (advisory-plan) or reviewing actuals (business-review-automation).
---

# Value module (④): valuation support and go / no-go evaluation

**Your job in this module:** choose and document the valuation inputs (🧠), run the deterministic engine (⚙),
verify it, interpret the range and the scorecard, and stop for the user (👤). You never change a Plan
assumption. If an assumption drives the answer, send a request back to the Plan module and the user.

Read first: `docs/advisory-suite-design.md` §8 and §10.3–10.4, `references/bangladesh/engagement-standards.md`
(International Valuation Standards; ICAB Code of Ethics and BSEC Corporate Governance Code on independence), and
`packs/<pack>/valuation.json`.

## Boundaries

| Does | Does NOT |
|---|---|
| Discount-rate build, method choice and weights, normalization adjustments, comparables selection | Change projection drivers (③ Plan owns them) |
| DCF, CCF, market approach, indicated EV and equity range, sensitivity, scorecard | Issue a valuation report, opinion or conclusion (the firm's qualified valuer does) |
| Independence screen before any work | Decide whether an independence threat is acceptable (a partner does) |

## Steps (⚙ script, 🧠 judgment, 👤 checkpoint)

1. ⚙ **Precondition.** `_handoff/projection.json` exists and the Plan run passed `verify_plan.py`. If not, stop
   and run the Plan module first.
2. ⚙ / 👤 **Independence screen.** The engine reads `Client-Profile.json` (`assurance_client`) or the
   `10_Value_Setup` tab. For an assurance client with no `partner_approval` recorded, it stops (exit 2) and
   writes STOPPED to the manifest, citing the ICAB Code valuation-services provisions (and the BSEC Corporate
   Governance Code for a listed client). Tell the user plainly why. Continue only after a named partner records approval.
3. 🧠 **Fill the Value tabs** of the engagement input workbook: `10_Value_Setup`, `11_Discount_Rate`,
   `12_Comparables`, `13_Normalization`.
   - **Market inputs** (risk-free rate: the 10-year Bangladesh Government Treasury Bond yield; equity risk premium,
     size premium, comparables, e.g. DSE-listed peers): BENCHMARK with a full
     citation (publisher, title, date, URL), or supplied by the firm. Never from memory. Uncited inputs are
     downgraded to PLACEHOLDER; an uncited comparable is excluded. Fewer than 3 cited comparables means the
     market approach is excluded and its weight is redistributed.
   - **Judgment inputs** (beta, company-specific premium, private-company discount, terminal growth, weights): source
     MANAGEMENT, with the citation naming the valuer or partner and the date. These are the valuer's calls;
     propose them, don't decide them.
   - **Normalization:** only adjustments with evidence (e.g. owner compensation above market, related-party rent,
     non-recurring items). One row each, with source.
   - **Sustaining capex** (the capex needed to keep the existing business going, not expansion) and its Third Schedule class.
4. ⚙ **Run.** `python scripts/value/valuation_engine.py --input <input.xlsx> --engagement-root <client>/Output/<engagement>`
   It writes `4_Value/<engagement>_Value_Model_<CCY>.xlsx`, `_handoff/valuation.json` and a manifest entry.
5. ⚙ **Verify.** `python scripts/value/verify_value.py <engagement_root>`. Excel must equal the engine on every
   mapped cell (~100, including both live sensitivity grids). Exit 3 = no desktop Excel: say so.
6. 🧠 **Interpret.**
   - Do the methods tell a consistent story? A wide gap between DCF and CCF usually means a non-recurring item in
     the plan years or the terminal year. Explain it.
   - What share of the DCF is terminal value?
   - What does the implied EV/EBITDA look like against the comparables?
   - Which scorecard criteria failed, and what would fix them?
   - Rank findings: funding and covenant first, then value drivers.
7. 👤 **Checkpoint (unconditional).** Present:
   - the WACC build;
   - method weights;
   - the indicated EV and equity range (never a single number);
   - the scorecard verdict with each failed criterion and its fix;
   - every PLACEHOLDER;
   - the framing sentence.

   Wait for the user (and, for the valuer's calls, the firm's qualified valuer) to confirm or change. Changes go into the
   input tabs and the engine is re-run.
8. ⚙ **Hand off.** `_handoff/valuation.json` is the module's output, for ⑤ Reporting and ⑥ QA.

## Professional framing (always)
- Every output carries: "Supporting analysis prepared for use in a valuation engagement of <scope> scope
  (International Valuation Standards, IVS 101). It is not a valuation report and expresses no valuation conclusion…"
  `report_level` (Calculation / Limited scope / Full scope) is the scope of work the firm's valuer intends.
- Present value as a **range**, with the point of the range explained, never as "the value".
- The scorecard evaluates whether **the plan as structured** is supportable (GO / GO WITH CONDITIONS / NO-GO AS
  STRUCTURED). It is not investment advice. Say what would change the verdict.

## Engine v1.0 method notes (disclose when relevant)
- **DCF:**
  - FCFF deducts WPPF (5% of normalized EBIT, when the Labour Act applies) and notional tax on EBIT after WPPF at the
    company-category rate from the tax table. Turnover tax is a floor the valuation does not model: say so when the
    plan shows turnover tax binding.
  - Mid-year discounting.
  - Terminal year normalized: final-year EBITDA less WPPF, after tax, less sustaining capex net of its tax shield,
    less working-capital growth at g. Expansion capex is excluded.
- **CCF:**
  - Maintainable EBITDA defaults to the plan-year average plus normalization (override available).
  - Capitalized at WACC − g.
  - Less WPPF; plus the PV of the tax shield on the opening tax written-down values (WDV × t × d ÷ (k + d)).
    Sustaining capex is net of its tax shield (reducing balance, full rate in the first year).
- **Net debt:** term loan + revolver − cash above the minimum operating cash, at the valuation date.
- **Not modelled yet:** discounts for lack of control or marketability beyond the market-multiple discount;
  redundant assets other than a single input. Project-finance IRR / NPV / LCOE: `scripts/value/project_valuation.py`
  (solar pack).

## Test before trusting a change
`developer/test-cases/retail-ecommerce/check_value_case.py` (16 checks) after `build_value_answer_key.py`. All must PASS.
