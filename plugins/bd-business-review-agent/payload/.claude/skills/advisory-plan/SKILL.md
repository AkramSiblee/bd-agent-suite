---
name: advisory-plan
description: Plan module of the Chartered Accountants' Advisory Suite (Bangladesh). Use when the user wants a forward-looking financial plan for a client: an annual budget, a rolling forecast, a multi-year projection, a lender package or a new-venture business case built on an industry pack (retail / e-commerce in v1.0). Builds the assumptions register, runs the deterministic projection engine, and stops for the user to confirm assumptions and the forecast-versus-projection classification. Not for reviewing actual results (use business-review-automation) and not for valuation (Value module, later build step).
---

# Plan module (③): forward-looking three-statement plans

**Your job in this module:** turn evidence (the client's history, management's plans, cited benchmarks) into an
**assumptions register**, run the **projection engine**, check it, and explain it. You make the 🧠 judgment
calls. The ⚙ scripts do every calculation. Never type a projected figure yourself.

Read first, every engagement:
- `docs/advisory-suite-design.md` §3, §4, §5, §7: module boundaries, attribution, hand-offs, Plan design.
- `packs/<pack>/reference.md`: the industry pack, its drivers and traps.
- `references/bangladesh/` for every client (frameworks, engagement standards, tax guide).

## What this module does and does not do

| Does | Does NOT |
|---|---|
| Build and document the assumptions register, run the engine, check, explain | Value the business (④ Value) |
| Classify the plan as a forecast or a projection (with the user) | Write the memo or deck (⑤ Reporting) |
| Send material uncertainties back to the user as questions | Sign off the plan (⑥ QA and the firm's reviewer) |
| Read Review history from `_handoff/history.json` when it exists | Change actual (historical) figures |

## Steps (⚙ = script, 🧠 = your judgment, 👤 = user checkpoint)

1. 🧠 **Scope.**
   - Confirm client, engagement id (e.g. `2027-Plan`), pack, horizon (months) and purpose (budget / lender / business case).
   - Read `Client-Profile.json` if it exists (company category, cashless status, turnover-tax category, WPPF, framework,
     income-year start, VAT regime). Otherwise ask once, and save it from `config/client-profile.template.json`.
   - Bangladesh income year: 1 July to 30 June. A plan normally starts in July (`fiscal_year_start_month` 7); a plan
     that starts mid-year is allowed, but the first year's WPPF and turnover-tax comparison then covers only the planned months.
2. ⚙ **From Review history (budget / rolling forecast).** If the client has a Review engagement with
   `_handoff/history.json`, start from it instead of a blank template:
   `python scripts/plan/plan_from_history.py --history <Output>/<review id> --engagement <id> --start <yyyy-mm> --periods N
   --min-cash .. --revolver-limit .. --min-dscr ..` (pack `budget-general`). Opening balance sheet, last year's
   months and ledger ratios arrive as CLIENT-DATA. Growth, interest rates and dividends arrive as PLACEHOLDER for the
   checkpoint. Apply answers with `--answers <json>`, never by editing figures by hand.
   **Or a blank template** (business case, no history):
   `python scripts/plan/make_plan_template.py --pack <pack> --out <client>/Input/<engagement>_Plan_Input.xlsx`
3. 🧠 **Fill the input workbook.** Every driver row needs Value, Source, Citation and Confidence:
   - **CLIENT-DATA:** from the client's records or the Review history. The citation names the document.
   - **MANAGEMENT:** stated by the client. The citation names who and when.
   - **BENCHMARK:** external data. **Citation required** (publisher, title, date, URL). Never from memory.
     An uncited benchmark is automatically downgraded to PLACEHOLDER by the engine. Don't fight that; ask for data.
   - **PLACEHOLDER:** no basis yet. Allowed, but it goes on the open-items list and in the sensitivity table.
   - **Scenarios:** Downside and Upside rows list only what differs from Base, and every override needs a reason in Notes.
   - **Opening balance sheet:** from the latest Review balance sheet or the client's year-end trial balance. It must balance.
4. ⚙ **Run the engine.**
   `python scripts/plan/projection_engine.py --input <file> --client <client> [--engagement <id>]`
   It writes `<client>/Output/<engagement>/3_Plan/<engagement>_Plan_Model_<CCY>.xlsx`, plus
   `_handoff/projection.json`, `_handoff/assumptions.json` and a manifest entry. Exit 1 = a FAIL: fix the input, not the engine.
5. ⚙ **Verify.**
   `python scripts/plan/verify_plan.py <client>/Output/<engagement>`. Excel recalculation must equal the engine
   in every scenario. Exit 3 = no desktop Excel: say so and check a sample of formulas by hand.
6. 🧠 **Interpret.** Read the engine's checks and the Scenarios tab:
   - balance sheet and cash checks (must PASS);
   - months below minimum cash with the revolver at its limit (a funding gap);
   - covenant tests per scenario;
   - the top sensitivity drivers.

   Then draft 3–5 findings in plain words, ranked: liquidity and covenant first, then margin, then growth.
   State going-concern-type indicators factually, with no conclusion.
7. 👤 **Checkpoint (unconditional).** Present to the user in one round:
   - **the forecast-versus-projection classification:** a projection if any material assumption is hypothetical
     (e.g. an unsigned lease or an unfunded expansion);
   - every PLACEHOLDER and every MEDIUM / LOW driver that the sensitivity table marks material;
   - the findings from step 6, and any covenant breach or funding gap.

   Wait for confirmation or corrections. Apply corrections in the input workbook (never in the model), re-run
   steps 4–5, and log each change in the register's Notes ("changed at checkpoint <date>: …").
8. 👤 + ⚙ **Budget approval (budgets and forecasts only).** After the user (or the client's named approver) approves:
   `python scripts/plan/export_budget.py <Output>/<id> --approved-by "<name, role>" --approved-on <date>`.
   This writes `_handoff/budget.json` (05_Budget_Forecast rows per the pack's `budget_map`), which the next Review
   cycle picks up automatically. Never export an unapproved plan as a budget.
9. ⚙ **Hand off.** `projection.json` and `assumptions.json` in `_handoff/` are this module's output. ④ Value
   and ⑤ Reporting read them. Don't produce a memo or deck here.

## 13-week cash flow (direct method, weekly)
- **Separate engine:** `scripts/plan/cash13_engine.py`. Every receipt and payment is a row of the Schedule tab;
  the Weekly tab is SUMIFS formulas plus the revolver. Verify with `verify_cash13.py`.
- 🧠 **Your judgment calls:**
  - collectability of each receivable (anything doubtful at 0%, with the reason);
  - payment timing for each payable (planned stretch is a MANAGEMENT decision, cited);
  - the weekly sales pattern;
  - the stress %.
- **VAT** is computed by the engine (output VAT less creditable input VAT per return period) and paid on the VAT Act
  due date from the tax table: quarterly returns within 15 days of the quarter-end by default (monthly if the profile
  says so), moved to the next working day when it falls on the Friday-Saturday weekend. Under the trade, turnover or
  exempt regimes input VAT is not creditable. Never type VAT payments by hand. Enter only VAT owing at the start (tab 05).
- **Advance income tax** goes in the scheduled payments (category `Advance income tax`) on 15 Sep, 15 Dec, 15 Mar and
  15 Jun, from the client's advance-tax computation.
- **Report:** `python scripts/report/cash13_report.py <root>` (one-page landscape memo plus a 3-slide deck).

## Engine features packs can use (v1.0)
- **Expressions:** `x[-k]` (value k months earlier) and `^` (power). Never write `-x ^ y` (Excel and Python disagree on
  precedence).
- **Optional drivers** (default 0): `term_draw` (construction or new debt), `deferred_days` (deferred revenue on the
  pack's `deferred_base`).
- **Optional balance-sheet maps** in pack.json (default 0): `deferred_rev_expr` (a line that is the contract-liability
  balance, e.g. construction overbillings), `retention_in` / `retention_out` (retention receivable), `land_in` (land
  purchased; land is never depreciated). Opening `retention` and `land` go in 01_Opening_Balance_Sheet.
- **Rate base:** a pack line may use `ppe_net[-1]` (last month's net PP&E), as the utility pack does.
- **Capex keys are Third Schedule classes** from the tax table (`python scripts/qa/tax_tables.py --categories`):
  e.g. `FURN` furniture and fittings 10%, `PM` plant and machinery 10%, `COMP` computers 25%, `BLDG` buildings 5%,
  `MED` medical equipment 20%; `SWBD` / `SWFOR` / `RD` / `PRECOM` are straight-line amortisation classes. Reducing
  balance on the written-down value, full rate in the first year of use (no half-year rule).
- **Tax:** for each income year, tax payable = the higher of regular tax (company-category rate × taxable income,
  after losses brought forward and the turnover-tax credit) and turnover tax on gross receipts; excess turnover tax is
  carried forward. WPPF (5% of profit before WPPF and tax) is charged before tax when the Labour Act applies and paid
  in the 9th month after the year-end. Deferred tax is always on (IFRS / IFRS for SMEs). Rates beyond the income year
  ending 30 June 2030 are held at the last enacted level and flagged. A table entry on a secondary source produces a warning.
- **Unknown names** in pack expressions stop the run with the line and name (declare every driver in `drivers`).
- **Per class:**
  - `assistance` (a government grant) reduces cost and the tax written-down value;
  - it is collected through the pack's `recv_out` (e.g. `assist_total[-12]`) as an investing inflow.
- **`tax_drivers` in pack.json:** values the engine looks up from the tax table by date, switched by a setup flag (e.g.
  the solar power income exemption, `tax_exempt_share`, switched by `solar_exemption_eligible`). A pack exemption
  relieves regular tax, turnover tax and deferred tax in proportion.
- **`covenant_first_test`** (YYYY-MM) in 00_Plan_Setup: covenants are tested from then (default: month 12). Projects
  use about 12 months after commercial operation.

## Lender covenants
- Set `min_dscr` and `max_debt_ebitda` in `00_Plan_Setup` from the facility agreement (CLIENT-DATA). The engine
  tests both at every quarter-end on trailing 12 months. Funded debt / EBITDA is shown as "n/m" (and counts as a
  breach) when trailing EBITDA is not positive.
- If the agreement defines a covenant differently, say so in the package and log it.

## Attribution (required)
- Everything this module writes is stamped `Prepared by: Plan module v1.0 …` (the engine does this). The
  register's `module` column reads `Plan`. Engine-generated rows (tax table, calendar) are typed `⚙ Script`.
- When you report to the user, say which part did what. For example: "The engine (⚙) computed …; I (🧠)
  classified it as a projection because …; you (👤) confirmed …".

## Bank loan applications (Bangladeshi banks)
When the plan supports a bank loan, fill the optional `31_Audited_History` (last three audited years from the signed
statements, with each year's ICAB DVC) and `32_Bank_Credit` tabs, run the engine, then
`python scripts/report/bank_credit_pack.py <engagement>` and `lender_package.py`. Read
`references/bangladesh/bank-lending-requirements.md` first. Say plainly that the bank, not the firm, rates the
borrower: the pack gives the ICRRS data and ratios, an indicative qualitative score, and flags (the firm's screening
levels, not Bangladesh Bank benchmarks). Every FAIL is a point the bank will raise; every flagged ratio needs the
engagement team's written explanation (ICRRS para 1.10 c). If the request is a term loan, put its drawdown and
repayments into the plan first, or the projected DSCR does not include it.

## Capital project appraisal (factory expansion, bank-financed)
For an investment decision on a capital project, use `scripts/capex/` and read
`references/bangladesh/capex-appraisal.md` first. This covers incremental cash flows from construction to the end of
operations: NPV, IRR, MIRR, payback, equity IRR, DSCR, LLCR, break-even capacity, tornado, breakevens and
scenarios. Run `inputs.py --make-template`, have the firm fill it with a source for every input, then run
`build_appraisal.py` and `verify_appraisal.py`. Use no figure before the verification PASSes. Choose the group tax
basis for an expansion inside a tax-paying company and standalone for a new company. Accelerated depreciation needs
the location recorded as its source. Report the breakevens: the price fall that takes the minimum DSCR to 1.00x is
the number the bank will focus on. For the bank, run `scripts/report/bank_project_proposal.py` with the
Proposal Info file. Every FAIL must be fixed before the proposal goes to the bank. The most common FAIL is the
single-borrower limit at a small bank: the check gives the most this bank can lend alone, and the rest is
syndicated. Bangladesh Bank sets no debt : equity ratio for domestic project loans; take it from the bank's term
sheet.

To see every way the client can raise the money (equity: IPO, QIO, private offer, PE / VC; debt: bank, CP,
refinance, bonds; foreign loans and FDI), run the route screen first: `python scripts/fundraise/routes.py <engagement
root> --input <Fundraising_Profile.xlsx>`. It uses `config/bd-fundraising-rules.json` and the guide is
`references/bangladesh/fundraising.md`.

For raising the debt through bonds or sukuk, run `scripts/capex/financing.py` (template, then build) and
`scripts/report/bond_pack.py`. Rank on the effective cost on the funds used, not the coupon: a bond raised in full
before a long build pays the coupon on idle cash. Say plainly which options the company cannot use yet (for example,
a public bond needs a public limited company) and what would open them. The firm drafts the IM; the issuer and issue
manager own it and BSEC approves it.

## Engine v1.0 limits (say so when they matter)
- Monthly periods. WPPF, losses and the regular-versus-turnover-tax comparison are computed on income-year-to-date
  totals, so each income year's total is exact; the monthly split of tax is an allocation. Income tax is paid the
  month after it accrues (advance-tax instalments are modelled in the 13-week engine). Log this once per engagement
  as MEDIUM. The 6-year loss limit is not tracked by vintage: exclude expired losses from the opening pool.
- No IFRS 16 lease capitalization (LOW item for IFRS clients; the ITA 2023 deducts rent paid). Tax holidays
  other than a pack exemption are not modelled. VAT cash timing is modelled only in the 13-week engine.
- Accelerated depreciation (60% / 40%) is modelled per class when the setup asks for it (setup keys in
  `references/bangladesh/tax-guide.md` section 3; an ineligible claim stops the run). In the monthly engine the 60%
  falls in the month of the addition and the 40% is spread over the next income year, so each income year's total
  is exact. Ask the client for NBR approval evidence before switching it on.
- One term loan and one revolver; DSCR = (EBITDA − cash taxes) / (interest + scheduled principal), TTM at
  quarter-ends. If the client's facility defines it differently, say so and log it.

## Test before trusting a change
After any change to the engine or a pack, run the pack's test case (`developer/test-cases/<pack>/README.md`).
All checks must PASS.
