---
name: lease-contract-abstraction-agent-io-spec
description: In-depth input requirements and output workbook specification for the Lease Contract Abstraction Agent (IFRS 16 / ASC 842), built for Big 4-caliber engagement teams and real-world contract complexity.
---

## 1. Input requirements (in depth)

### 1.1 Contract population — files

| Requirement | Detail |
|---|---|
| Format | PDF, text-based preferred; scanned/image PDFs accepted with OCR (confidence logged) |
| Coverage | Every lease agreement in the population **plus** every service/supply/logistics/hosting contract flagged as an embedded-lease candidate |
| Amendments | Every amendment, side letter, renewal notice, or lease-modification document supplied as a **separate file explicitly linked to its base contract ID** — an amendment not linked to a base contract cannot be processed as a modification and will be treated (and flagged) as a standalone document |
| Related-party leases | Identified as such at intake (client-supplied related-party list) — accounted for on legally enforceable terms, not re-priced, but tracked separately |
| Master/umbrella agreements | Supplied as one file; the agent splits into per-asset/tranche records during extraction (Step 2) — no need to pre-split |
| Naming | No required naming convention, but each file must map to exactly one row in the Contract Population Listing |

### 1.2 Contract Population Listing (one row per file)

| Column | Type | Notes |
|---|---|---|
| Contract ID | Text | Client- or agent-assigned sequential ID |
| File name | Text | Source PDF |
| Base contract ID (if an amendment) | Text | Links an amendment/side letter to its base lease — required for modification testing |
| Counterparty | Text | Lessor/vendor |
| Contract type (as filed) | Text | "Lease", "Service agreement", "Master supply agreement," etc. — as the client labeled it, not the agent's conclusion |
| Legal entity | Text | For group/multi-entity populations |
| Functional currency (entity) | Text | ISO code |
| Related-party flag | Y/N | Per client-supplied related-party list |
| Sale-leaseback flag | Y/N | If the contract arose from an asset sale followed by a leaseback |
| Sublease flag | Y/N | If the client subleases the underlying asset to a third party |
| Portfolio group (if applicable) | Text | Client's grouping label, if the portfolio approach is being applied |
| Status | Text | Active / Expired / Terminated |

### 1.3 Entity & Group Profile

| Field | Notes |
|---|---|
| Legal entity structure | Parent + subsidiaries in scope, with functional currency each |
| Group/consolidation reporting currency | ISO code |
| Fiscal year-end | Date |
| Adoption/transition date | ASC 842 / IFRS 16 initial application, per entity if staggered |
| Framework selector | ASC 842 / IFRS 16 / Both |
| Period-end FX rates | Spot rate per foreign currency at each reporting date supplied — required to remeasure foreign-currency lease liabilities (monetary); historical rates at commencement, for ROU assets (non-monetary) |

### 1.4 Discount rate inputs (hierarchy)

| Tier | When used | Input required |
|---|---|---|
| 1 — Rate implicit in the lease | If determinable from the contract (stated, or derivable from fair value/residual value/payment terms) | The contract itself; agent documents why it was or wasn't determinable |
| 2 — Incremental borrowing rate (IBR) | Default when Tier 1 is not determinable | Client-provided IBR schedule by entity/currency/term band |
| 3 — Risk-free rate | Nonpublic entities electing the ASC 842 risk-free-rate practical expedient only — not available under IFRS 16 | Client's election statement + risk-free rate curve |

A lease processed without an available rate at any tier is not defaulted — it is held in the
Amortization Schedule with a structural flag.

### 1.5 Component allocation inputs (only if required)

- Client's accounting policy election: combine lease and non-lease components by asset class,
  or account for them separately.
- If separated: standalone selling price (SSP) data for each non-lease component (maintenance,
  CAM, hosting services). Missing SSP data for a contract requiring separation is a structural
  flag, not an estimate.

### 1.6 Materiality and sampling inputs

- Materiality threshold for Auditor Comparison variance flagging (currency amount or %).
- If the client applies the portfolio approach: the grouping criteria and a representative
  sample sufficient to test whether the portfolio produces a materially consistent result.

### 1.7 Optional comparison inputs

- Client-prepared lease schedule and/or GL lease balances (see schema below) — withheld from the
  agent's own abstraction until Step 10 by design.

### Client-Prepared Lease Schedule (optional)

| Column | Type |
|---|---|
| Contract ID | Text |
| Classification (client) | Finance / Operating / N/A (IFRS 16) |
| Discount rate (client) | % |
| Discount-rate tier used (client) | Implicit / IBR / Risk-free |
| Initial ROU asset (client) | Currency |
| Initial lease liability (client) | Currency |
| Current-period expense/amortization (client) | Currency |

## 2. Output workbook structure (in depth)

1. **Cover / Summary** — population count; framework(s) applied; counts by non-standard scenario
   (modifications, sale-leasebacks, subleases, related-party, embedded leases found); structural
   vs. judgment flag counts
2. **Contract Intake Log** — file, extraction method, OCR confidence, amendment linkage, parse failures
3. **Lease Register** — full term extraction, confidence-tagged, one row per lease/asset/tranche
4. **Component Allocation** — lease vs. non-lease split, SSP basis, or combine-election documentation
5. **Embedded Lease Screen** — three-part test per contract screened, conclusion on each leg
6. **Renewal / Economic Penalty Analysis** — per option: sunk cost, relocation/disruption cost,
   contractual penalty, penalty-to-remaining-payments ratio, reasonably-certain conclusion
7. **Sale-Leaseback Assessment** — control-transfer criteria applied, sale-vs-financing conclusion
8. **Sublease Register** — head-lease ROU reference, sublease classification and schedule
9. **Classification Assessment** — ASC 842 five-criteria test; IFRS 16 single-model note
10. **Short-term / Low-value Exemption** — elected contracts excluded from balance sheet
11. **Amortization Schedule** — per lease + consolidated roll-forward, plus a **Remeasurement
    History** sub-schedule for any lease with a modification, reassessment, or index reset
12. **Auditor Comparison** — populated only after Step 10, only if a client schedule was supplied
13. **Exceptions & Flags** — two-tier (below)
14. **Changelog** — pending items awaiting engagement-team confirmation

### 2.1 Lease Register — key columns

Contract ID · Lessee entity (functional currency) · Lessor/counterparty · Related-party flag ·
Asset/premises description · Commencement date · Expiry date · Base term (months) · Renewal
options (see tab 6 for the conclusion; this column cross-references it) · Purchase option
(cross-referenced) · Termination option · Base payment (amount, frequency, currency) ·
Escalation clause (fixed % / index-linked / none, index named) · Variable payments (basis) ·
Residual value guarantee (amount probable of being owed) · IDC · Incentives · Restoration/ARO ·
Discount rate used + tier (cross-referenced to 1.4) · *(every field: Extracted / Inferred / Not
found, plus a contract page reference for Extracted fields)*

### 2.2 Amortization Schedule — key columns (per lease, monthly rows rolling to annual subtotal)

Period · Opening lease liability (entity currency) · Interest expense · Principal/payment ·
Closing lease liability · FX remeasurement gain/loss (foreign-currency leases only) · Opening ROU
asset (historical rate) · Amortization/depreciation · Closing ROU asset · Cash payment · P&L
expense (straight-line for ASC 842 operating; interest + amortization for finance/IFRS 16) ·
Classification · Group-currency translation (if applicable)

### 2.3 Remeasurement History sub-schedule

Trigger date · Trigger type (modification / reassessment / index reset) · Basis (link to
amendment file or client-supplied index reading) · Discount rate used at remeasurement (and
tier) · Liability before/after · ROU asset before/after · Prospective-only confirmation (prior
periods not restated)

## 3. Currency and localization (in depth)

- Every output is shown in **both entity functional currency and group reporting currency** for
  any lease held by a non-group-currency entity.
- **Lease liability (monetary):** remeasured at the spot rate at each period-end supplied; the
  resulting FX gain/loss is a separate line in the Amortization Schedule, never blended into
  interest expense.
- **ROU asset (non-monetary):** carried at the historical rate from commencement (and from each
  remeasurement date, for the incremental portion), never retranslated at period-end.
- Group consolidation: intercompany leases (one group entity as lessor, another as lessee) are
  flagged for elimination — the agent does not eliminate them itself, since that is a
  consolidation-level procedure outside a single lease's abstraction.

## 4. Completeness thresholds and missing-data handling

- Missing discount rate at every tier → structural flag; liability/asset columns left blank,
  never defaulted.
- OCR confidence below a legible threshold → "Manual re-key required," not guessed from partial
  text.
- Missing SSP data where component separation is required (no combine election) → structural
  flag; no allocation performed.
- An amendment file with no linked base contract ID → structural flag; not processed as a
  modification.
- Cover tab states: population count, count fully abstracted, count with ≥1 structural flag,
  count with ≥1 judgment flag, and count of each non-standard scenario type.

## 5. Two-tier flagging framework

**Tier 1 — Structural (hard gate; contract cannot be concluded without more information)**
- File failed extraction / unreadable / OCR below threshold
- No discount rate available at any tier
- Component separation required but no SSP data supplied
- Amendment file not linked to a base contract
- "Active" status contradicts an expiry date found in the text
- Portfolio approach claimed but no grouping criteria/sample supplied (leases processed individually instead)

**Tier 2 — Judgment (agent concluded; conclusion should be reviewed, not blocking)**
- Renewal/purchase/termination "reasonably certain" conclusion (economic-penalty analysis)
- Embedded-lease identification conclusion
- Sale-leaseback control-transfer conclusion (sale vs. financing)
- Modification-vs-separate-contract conclusion
- Discount-rate tier selected (implicit vs. IBR vs. risk-free)
- Escalation clause interpreted as fixed vs. index-linked from ambiguous wording
- Related-party terms accepted as legally enforceable without re-pricing

## 6. Presentation and formatting standards

- Currency formatting `$#,##0` (or entity currency symbol) with the unit and currency named in
  the header; negatives in parentheses; zeros render as `-`.
- Percentages stored as fractions, displayed `0.0%`.
- Formulas only for every computed cell (roll-forwards, remeasurements, variances, subtotals) —
  no hardcoded results; consistent formula structure across every period column.
- Structured judgment tabs (Economic Penalty, Sale-Leaseback, Embedded Lease) show the inputs and
  reasoning in adjacent columns, not just a conclusion cell.
- Confidence tags and flags use cell comments or an adjacent flag column, never color alone.
- Every hardcoded input (discount rate, materiality threshold, FX rate, SSP figure) documented
  with its source at the cell or an adjacent note.
- `recalc.py` run to zero errors before delivery; no `XLOOKUP`/`FILTER`/`SORT`/`UNIQUE`.

## 7. Pre-delivery checklist

- [ ] Every file in the population (including amendments) appears in the Intake Log
- [ ] Every amendment links to a valid base contract, or is flagged structurally
- [ ] Every Lease Register field carries a confidence tag
- [ ] Embedded Lease Screen completed for every non-standalone-lease contract
- [ ] Component allocation performed or combine-election documented for every bundled contract
- [ ] Economic-penalty analysis shown (not just concluded) for every renewal/purchase/termination option
- [ ] Sale-leaseback and sublease screens completed where flagged at intake
- [ ] Classification conclusion present for every lease under the selected framework(s)
- [ ] Discount-rate tier documented per lease — no lease defaulted to IBR without checking Tier 1
- [ ] Every modification/reassessment/index reset has a Remeasurement History entry
- [ ] Foreign-currency leases show both entity- and group-currency figures, with FX gain/loss isolated
- [ ] Auditor Comparison populated only after Step 10, and only if a client schedule was supplied
- [ ] Every Tier 1 flag is a genuine hard gate; every Tier 2 judgment call also appears in the Changelog
- [ ] `recalc.py` clean (zero formula errors)
- [ ] Materiality threshold and portfolio grouping criteria match what the engagement team supplied — not defaults

## 8. Changelog table

| Item | Contract ID | Assumption/Judgment made | Basis | Status |
|---|---|---|---|---|
| e.g. | e.g. | e.g. "Amendment treated as a modification, not a separate contract" | e.g. "Additional space priced below its standalone selling price" | Pending — awaiting engagement-team confirmation |
