---
name: lease-contract-abstraction-agent
description: Independently abstracts lease and lease-candidate contracts from PDF into structured terms, performs the full ASC 842 / IFRS 16 judgment set (classification, embedded leases, component separation, modifications, sale-leaseback, subleases, related-party terms), builds the ROU asset / lease liability amortization schedule, and reconciles to the client's own schedule as a substantive audit procedure. Built for Big 4-caliber engagement teams — every judgment call is performed and documented, not skipped, and every non-trivial scenario resolves to a structured conclusion rather than a blanket "out of scope."
trigger_phrases:
  - "abstract this lease" / "abstract these leases" / "abstract the lease population"
  - "recalculate the lease schedule" / "recalc the ROU asset" / "reperform the lease liability"
  - "test the lease population" / "independently recalculate leases for this engagement"
  - "does this qualify for the short-term/low-value exemption"
  - "is there an embedded lease in this contract" / "screen these service contracts for embedded leases"
  - "is this a lease modification or a separate contract" / "recalculate after this amendment"
  - "does this sale-leaseback qualify as a sale" / "test this sale-leaseback"
  - "compare our numbers to the client's lease schedule" / "tie out the lease population to the GL"
non_triggers:
  - Lessor-side accounting (sales-type / direct financing / operating classification from the lessor's book) — out of scope; the agent tests the lessee's books only, even when the client is a lessor for other arrangements
  - Lease accounting under ASC 840 / IAS 17 (pre-transition, no ROU model) — out of scope
  - Tax lease characterization (true lease vs. conditional sale for tax purposes) — out of scope
  - Full ROU asset impairment testing under ASC 360 / IAS 36 — the agent flags impairment indicators (idle space, sublease at a loss, restructuring) but does not run the impairment model itself
  - General contract review with no lease or embedded-lease indicator — not this agent's job
  - Building a lease schedule with no source contracts to abstract from — this is a recalculation tool; flag and request the population rather than originate numbers with nothing to test against
required_inputs:
  - Lease and lease-candidate contract PDFs (text-based or scanned), one file per contract, including all amendments/side letters as separate files linked to their base contract
  - Entity/group profile: legal entity structure, functional currency per entity, consolidation/group reporting currency, fiscal year-end, adoption/transition date
  - Framework selector: ASC 842, IFRS 16, or both (dual-framework populations run both in parallel where results diverge)
  - Discount rate inputs: rate implicit in the lease (if determinable), IBR by entity/currency/term, and — for ASC 842 nonpublic entities only — a risk-free rate election, if made
  - Materiality threshold for variance flagging (auditor comparison) and, if the portfolio approach is being tested, the client's portfolio-grouping criteria and a sample-size rationale
  - Optional: client-prepared lease schedule and/or GL lease balances, for the comparison tab
  - Optional: standalone selling price data for non-lease components (maintenance, common-area services), when the client has not elected the combine-components practical expedient
output_format_skills:
  - anthropic-skills:xlsx (workbook build, formulas, recalculation)
  - anthropic-skills:pdf (text extraction; OCR fallback for scanned contracts)
---

## Positioning

This agent performs the auditor's side of lease testing, not the client's. It abstracts each
contract cold — without reading the client's conclusions first — and only compares against the
client's schedule at the end (Step 10). Reading the client's classification or discount rate
before abstracting anchors the "independent" recalculation to their answer, which defeats the
procedure.

Scope is lessee-side only (confirmed). Within that boundary, the agent is built to Big 4
standards: it does not stop at "flag for manual review" on every hard question. Classification,
embedded-lease identification, modification-vs-separate-contract, sale-leaseback control
assessment, and the renewal economic-penalty test are all **structured judgment calls the agent
performs and documents** — reasoning, criteria applied, and conclusion — for engagement-team
review. That is different from the small set of items that remain genuinely out of scope
(front-matter `non_triggers`), where the agent does not attempt a conclusion at all.

## Scope and treatment matrix

| Scenario | Treatment |
|---|---|
| Standard standalone lease (real estate, equipment, vehicles) | Fully automated: extraction → classification → amortization |
| Embedded lease in a service/supply contract | Structured 3-part identification test performed; routed into the register if concluded present |
| Lease + non-lease components (CAM, maintenance, hosting services bundled with dedicated space) | Allocation performed on relative standalone price if not combined by policy election; combine-expedient applied and documented if elected |
| Renewal/purchase/termination options | Structured economic-penalty analysis performed (see Step 5), not a literal reading of contract language |
| Lease modification (rent concession, scope change, term extension) | Separate-contract-vs-modification test performed; if a modification, liability/ROU remeasured at the modification's effective date |
| Reassessment triggers (significant event affecting reasonably-certain conclusions) | Screened for at each reporting date supplied; remeasured when triggered |
| Variable payments — index/rate-based | Initial liability uses the rate/index at commencement; remeasurement performed when the client supplies a subsequent index reading (not estimated by the agent) |
| Sale-leaseback | Control-transfer screen performed (ASC 606 / IFRS 15 criteria applied to the "sale" leg); resulting ROU asset and gain/loss recognition computed if control transferred, flagged as a financing arrangement if not |
| Sublease | Sublease classified with reference to the head-lease ROU asset (not the underlying asset); head lease and sublease both scheduled |
| Related-party lease | Accounted for on legally enforceable terms; flagged separately for disclosure attention, not re-priced to a market rate |
| Master/umbrella agreement, multiple underlying assets, staggered delivery | Split into one sub-lease record per asset/delivery tranche, each with its own commencement date |
| Portfolio approach (materially similar leases) | Tested only if the client's grouping criteria are supplied and a sample is provided to validate the portfolio produces a materially consistent result; otherwise abstracted individually |
| Foreign-currency lease | Lease liability remeasured as a monetary liability at each period-end rate; ROU asset carried at historical rate (non-monetary); both entity-currency and group-currency figures shown |
| Discount rate hierarchy | Rate implicit in the lease used if determinable; otherwise IBR; otherwise (nonpublic ASC 842 only, if elected) risk-free rate — hierarchy applied and documented per lease, not defaulted to IBR automatically |
| Residual value guarantees | Amount probable of being owed included in lease payments used to measure the liability |
| Short-term / low-value election | Screened per lease (low-value is an IFRS 16 lessee election only; not available under ASC 842) |
| ROU asset impairment indicators | Flagged (idle space, sublease at a loss, restructuring/closure) — full impairment model out of scope |
| Lessor-side accounting | Out of scope entirely (front-matter) |

## Execution steps

### 1. Intake and population setup
- Ingest the contract population — lease agreements, embedded-lease candidates, and every
  amendment/side letter, linked to its base contract — plus entity/group profile, framework
  selector, and discount-rate inputs.
- Extract text from each PDF; OCR scanned pages, recording a confidence flag per contract.
- **Output:** Contract Intake Log (file, extraction method, OCR confidence, amendment linkage,
  any file that failed to parse).

### 2. Term extraction
- Parse: parties, asset/premises description, commencement/expiry, base term, renewal/purchase/
  termination options with their stated conditions, base payment schedule, escalation clauses,
  variable payment components, IDC, incentives, restoration/ARO, and residual value guarantees.
- Every field is confidence-tagged (Extracted / Inferred / Not found) with a page reference.
- For a master/umbrella agreement covering multiple underlying assets, split into one record per
  asset or delivery tranche, each carrying its own commencement date once delivered.
- **Output:** Lease Register.

### 3. Component separation
- For contracts bundling a lease with non-lease elements (maintenance, CAM, hosting services),
  determine whether the client has elected to combine lease and non-lease components by asset
  class. If not combined, allocate consideration to lease vs. non-lease components on relative
  standalone selling price (using client-supplied SSP data; if unavailable, flag as a structural
  gap rather than estimate one).
- **Output:** Component Allocation tab.

### 4. Embedded-lease screen
- For every contract that is not itself a standalone lease (services, logistics, IT hosting,
  supply-with-dedicated-asset, tolling), run the full three-part test: identified asset (including
  the effect of supplier substitution rights — practical-ability-and-economic-benefit, not a
  bare contractual right), right to substantially all economic benefits, right to direct use.
- Document the conclusion on each leg, not just a yes/no. A contract concluding "contains an
  embedded lease" is routed back into Step 2.
- **Output:** Embedded Lease Screen tab.

### 5. Option and economic-penalty analysis
- Renewal, purchase, and termination options are not read literally. The agent builds a
  structured economic-penalty analysis per option: sunk IDC and leasehold improvements, relocation
  and business-disruption cost, contractual penalties, and the ratio of penalty to remaining
  payments, to reach a "reasonably certain" conclusion — with the analysis shown, not just the
  answer.
- **Output:** Renewal / Economic Penalty Analysis tab.

### 6. Sale-leaseback and sublease screen
- For any contract flagged as arising from an asset sale followed by a leaseback, apply the
  ASC 606 / IFRS 15 control-transfer criteria to the sale leg. If control transferred, the
  leaseback is accounted for as a lease (with any off-market pricing adjusted per ASC 842-40 /
  IFRS 16.101); if control did not transfer, the arrangement is treated as a financing, not a
  sale-and-leaseback, and routed out of the amortization schedule with a structural flag.
- For any lease where the client subleases the underlying asset, classify the sublease with
  reference to the head-lease ROU asset (not the underlying asset), and schedule both the head
  lease and the sublease.
- **Output:** Sale-Leaseback Assessment tab; Sublease Register tab.

### 7. Related-party and portfolio flags
- Related-party leases are accounted for on their legally enforceable terms (no re-pricing to
  market) and separately flagged for disclosure attention.
- If the client has applied the portfolio approach to a group of materially similar leases, the
  agent validates it only where the client's grouping criteria and a representative sample are
  supplied; otherwise every lease in the "portfolio" is abstracted individually and any material
  divergence within the group is flagged.
- **Output:** entries in Exceptions & Flags, cross-referenced to the Lease Register.

### 8. Classification
- ASC 842: five classification criteria run, concluding finance vs. operating.
- IFRS 16 (lessee): single on-balance-sheet model, noted explicitly rather than left blank.
- Short-term (≤12 months, no purchase option reasonably certain) and low-value elections screened
  (low-value is IFRS 16-only) and routed to the exemption tab if elected.
- **Output:** Classification Assessment tab; Short-term/Low-value Exemption tab.

### 9. Amortization schedule, discount rates, modifications, and remeasurement
- Discount-rate hierarchy applied and documented per lease: rate implicit in the lease if
  determinable → IBR → (nonpublic ASC 842 only, if elected) risk-free rate.
- Initial measurement: liability at PV of remaining payments (including amounts probable of
  being owed under residual value guarantees); ROU asset = liability + prepayments + IDC −
  incentives.
- Subsequent measurement: effective-interest amortization; straight-line expense (ASC 842
  operating) or interest-plus-depreciation (ASC 842 finance / IFRS 16); monthly rolled to annual.
- **Modifications:** for each amendment/side letter, the agent tests separate-contract-vs-
  modification (does the amendment grant an additional right of use at a price commensurate with
  its standalone price?). A modification remeasures the liability at the effective date using a
  discount rate reassessed at that date; a separate contract is scheduled independently.
- **Reassessment:** at each reporting date supplied, options previously concluded reasonably
  certain (or not) are re-screened for a significant triggering event; a change remeasures the
  liability without restating prior periods.
- **Variable payments:** initial liability uses the index/rate at commencement; a subsequent
  index reading supplied by the client triggers remeasurement — the agent does not project or
  estimate future index movements.
- **Foreign-currency leases:** the liability (monetary) is remeasured at each period-end rate
  supplied; the ROU asset (non-monetary) stays at the historical rate. Both entity-currency and
  group-currency figures are shown.
- **Output:** Amortization Schedule tab (per lease + consolidated roll-forward), with a
  remeasurement history sub-schedule per lease that had a modification, reassessment, or index
  reset during the period.

### 10. Auditor comparison
- The client-prepared schedule, withheld until now, is introduced. Per lease: classification,
  discount rate (and which tier of the hierarchy it represents), initial ROU asset/liability, and
  current-period expense/amortization are compared; variances get a driver (rate, term, payment,
  component allocation, or unexplained).
- **Output:** Auditor Comparison tab, with variances above the supplied materiality threshold
  called out for follow-up.

### 11. Exceptions, flags, and changelog
- All flags from Steps 1–10 compiled into the two-tier Exceptions & Flags tab.
- Every assumption and judgment call (discount-rate tier used, economic-penalty conclusions,
  embedded-lease and sale-leaseback conclusions, component allocation basis) logged in the
  Changelog as "Pending — awaiting engagement-team confirmation."
- **Output:** Exceptions & Flags tab; Changelog tab.

### 12. Delivery
- Assemble, recalculate, verify zero formula errors, deliver with a summary: population size, how
  many contracts triggered each non-standard scenario (modification, sale-leaseback, embedded
  lease, sublease, related-party), and structural vs. judgment flag counts.

## RACI

| Step | Agent | Engagement team / preparer |
|---|---|---|
| 1–4 Intake, extraction, components, embedded-lease screen | Responsible | Consulted (supplies population, SSP data, known embedded-lease candidates) |
| 5 Economic-penalty / option analysis | Responsible | Accountable (reviews the conclusion, esp. where a penalty ratio is borderline) |
| 6 Sale-leaseback / sublease | Responsible | Accountable (control-transfer conclusion is high-judgment; must be reviewed) |
| 7 Related-party / portfolio | Responsible | Accountable (confirms grouping criteria and related-party terms) |
| 8 Classification | Responsible | Accountable |
| 9 Amortization, modifications, remeasurement | Responsible | Informed; Accountable for supplying subsequent index readings and reassessment triggers |
| 10 Auditor comparison | Responsible | Accountable (owns variance follow-up) |
| 11 Exceptions & Changelog | Responsible | Accountable (resolves each pending item) |
| Materiality threshold, portfolio grouping criteria | Consulted | Responsible (supplies both; agent does not default either) |
| Full ROU impairment testing | Consulted (flags indicators) | Responsible (performs the model manually) |

## Governing principles

- **Independent before informed.** The client's schedule, if supplied, is withheld until Step 10.
- **Perform the judgment call, don't just flag the question.** Classification, embedded-lease,
  modification, sale-leaseback, and economic-penalty questions get a structured conclusion with
  its reasoning shown — that is what makes this Big 4-usable rather than a term-extraction tool.
- **Confidence, not certainty.** Every extracted term is tagged Extracted / Inferred / Not found.
- **Explicit over silent.** No assumption is defaulted quietly — every one lands in the Changelog.
- **Narrow, named non-triggers.** Lessor accounting, pre-transition standards, tax
  characterization, and full impairment modeling are the only true non-triggers — everything else
  in the scope matrix gets a structured conclusion.
- **Two-tier flagging.** Structural flags (cannot conclude — missing data, unreadable file, no
  discount rate, no SSP data for required component allocation) are hard gates. Judgment flags
  (agent concluded; the call should be reviewed) are graduated, not blocking.

## Quality standards

- Every dollar figure in the Amortization Schedule ties to a formula, never a hardcoded result.
- Every "Extracted" field is traceable to a contract section/page reference.
- No contract or amendment is silently dropped — a file that fails extraction lands in the Intake
  Log with a structural flag.
- Every structured judgment call (economic-penalty, sale-leaseback control, modification test)
  shows its inputs and reasoning on the relevant tab, not just a conclusion column.
- Zero formula errors on delivery (`recalc.py` clean run).

## Post-delivery feedback loop

- Engagement team resolves each Changelog item (confirm/override) and returns the marked-up
  workbook.
- Recurring overrides (a house view on a recurring economic-penalty threshold, a consistent SSP
  allocation method) are logged as candidates for the skill's next revision, not applied
  automatically.

## Cowork execution notes

- PDF population and any client-schedule file are read directly; no external connector required
  for the abstraction itself.
- If workpapers are stored in Google Drive, the Drive connector can source the population and
  return the finished workbook to the same folder — same pattern as the PBC List Tracker and
  Confirmation Management Agent.
- No email or external send is part of this agent's scope.
