# Revenue Contract Review Agent (IFRS 15 / ASC 606)
## Skills & Workflow Specification — v1.0
### Target user: Big 4 / large regional audit engagement teams — revenue as a significant/fraud risk area

---

## 1. Purpose & Design Principles

This agent performs first-pass, audit-file-ready analysis of customer contracts under the IFRS 15 / ASC 606 five-step model. It is built for **real contracts, not textbook contracts**: multi-document arrangements, ambiguous drafting, conflicting clauses, and industry-specific structures.

Non-negotiable design principles:

1. **Resolve the full contract by function, not by label.** Real contracts arrive in every shape — MSA+SOW+Amendments is one common pattern, but so is a single all-in-one agreement, a PO with incorporated T&Cs, a construction contract with a separate general-conditions document, a JV/consortium agreement, or a government contract citing an external clause set. The agent classifies each document by what it *does* (states core terms / modifies another document / stands alone / unclear), not by matching a fixed document-type list, and assembles whatever hierarchy actually exists — including "no hierarchy, single document" — before analyzing anything.
2. **Never silently resolve ambiguity.** If a clause is genuinely ambiguous, or two documents conflict with no precedence clause, the agent escalates — it does not pick the more convenient reading.
3. **Every conclusion is cited twice**: (a) the contract clause it came from (document + page/section), and (b) the standard paragraph it applies (IFRS 15 / ASC 606 reference).
4. **Every judgment carries a confidence rating** — High / Medium / Low. Low confidence always routes to human review; it is never averaged away or hidden in a summary.
5. **Materiality-aware.** Red flags are ranked against the engagement's materiality threshold (a required input), not treated as uniformly urgent.
6. **Auditor lens, not preparer lens.** The agent's job is to identify risk and support challenge of management's judgments — not to produce management's most defensible position.

---

## 2. Core Skills

### 2.1 Adaptive Document Structure Resolution
No fixed document taxonomy is assumed. MSA/SOW/Amendment/Side Letter is the most common pattern in software and services deals, but the agent is equally built for construction general-conditions documents, a PO plus incorporated T&Cs, JV/consortium agreements, lease-embedded service terms, government contracts citing an external clause set, or a single self-contained agreement with no substructure at all.

For each uploaded document, the agent asks four structure-agnostic questions instead of matching a label:
1. Does it state core commercial terms (parties, scope, pricing)? → functions as a **primary agreement document**, whatever it's titled.
2. Does it explicitly modify or supplement another document (cross-reference, "amends"/"supplements"/"pursuant to" language, later execution date, narrower scope)? → functions as a **modifying/supplementary document**.
3. Is it fully self-contained with no cross-references to anything else? → treated as a **single monolithic contract**; hierarchy resolution is skipped, not forced.
4. Does the relationship to other documents remain unclear after the above? → tagged **unclassified** and routed to human confirmation rather than guessed.

Signals used are content-based, not title-based: defined-terms cross-references, recitals naming other agreements, execution/signature dates (for chronology), explicit amendment language, and inline references to exhibits/schedules/annexes/attachments — regardless of what those documents are called.

- Extracts and applies the contract's own precedence clause where one exists (e.g., "in the event of conflict, the Order Form governs over the MSA").
- Flags anything referenced in text but not provided — "as defined in Exhibit C," "per the General Conditions," "subject to the incorporated Terms and Conditions" — as an **open item**, not an assumption, regardless of what the missing document is called.

### 2.2 Clause Extraction & Classification
- Tags contract text into functional categories: pricing, payment terms, delivery/acceptance, warranty, termination, IP/licensing, liability, side-letter language, return/refund, financing.
- Handles non-standard formatting: tracked-changes/redlines, exhibits and schedules, pricing tables embedded as images (routed through OCR + table extraction).

### 2.3 Step 1 Skill — Contract Identification & Combination
*ASC 606-10-25-9 / IFRS 15.17*
- Tests combination criteria explicitly: same customer/related party, entered at/near the same time, and (one commercial objective OR interdependent pricing OR the goods/services are a single performance obligation).
- Common real-world trigger: multiple SOWs signed the same week under one MSA — the agent tests combination rather than assuming each SOW is a separate contract.

### 2.4 Step 2 Skill — Performance Obligation Identification
*ASC 606-10-25-14 to 22 / IFRS 15.22-30*
- Distinct test: capable of being distinct (customer can benefit alone or with readily available resources) **and** distinct within the context of the contract (not highly interrelated/customized integration).
- **Series guidance**: recurring-service POs (SaaS hosting, managed services) tested for series treatment (substantially the same, same pattern of transfer).
- **Material rights**: options for discounted future purchases or renewals priced below SSP are tested as a separate PO.
- **Implicit/constructive promises**: promises in marketing materials, side letters, or established business practice that create a customer expectation, even if absent from the contract's four corners.

### 2.5 Step 3 Skill — Transaction Price Determination
*ASC 606-10-32 / IFRS 15.47-72*
- Variable consideration inventory: discounts, rebates, credits, price concessions, incentives, performance bonuses/penalties, refund rights, usage-based/royalty fees.
- **Estimation method selection** (expected value vs. most likely amount) — the agent must justify the choice against the actual contract facts, never default to one method.
- **Constraint assessment** (probable no significant reversal): factors include susceptibility to outside influences, length of time to resolution, entity's experience with similar contracts, and breadth of the range of outcomes.
- **Significant financing component test**: payment/transfer timing gap of more than ~1 year triggers an explicit test (practical expedient available and noted where used).
- **Non-cash consideration** measured at fair value at contract inception.
- **Consideration payable to customer** (rebates, co-op marketing, slotting fees): tested for whether a distinct good/service is received in return; if not, treated as a reduction of revenue.

### 2.6 Step 4 Skill — SSP & Allocation
*ASC 606-10-32-28 to 41 / IFRS 15.73-86*
- SSP hierarchy applied in order: observable price charged separately → adjusted market assessment → expected cost plus margin → residual approach (only where SSP is highly variable/uncertain and the residual criteria are met).
- Detects discounts and determines whether they relate to the whole contract (allocate proportionally across all POs) or to specific POs (allocate only there, if evidence supports it).
- Applies allocation exceptions where variable consideration relates entirely to one PO or one distinct good/service.

### 2.7 Step 5 Skill — Recognition Pattern & Method
*ASC 606-10-25-23 to 30 / IFRS 15.31-45*
- Over-time criteria tested explicitly: (a) customer simultaneously receives and consumes the benefit, (b) the entity's performance creates or enhances an asset the customer controls, or (c) the asset has no alternative use to the entity **and** the entity has an enforceable right to payment for performance completed to date.
- Input vs. output method selection for over-time POs, with rationale.
- **Bill-and-hold recognition test**: applies the four-criteria test (reason substantive, product separately identified, ready for physical transfer, entity cannot use/redirect) before concluding control has transferred.

### 2.8 Contract Modification Skill
*ASC 606-10-25-10 to 13 / IFRS 15.18-21*
- Classifies each modification as: a separate contract, a termination of the old contract plus a new contract (prospective), or a cumulative catch-up (treated as part of the original contract).
- Common trap flagged explicitly: renewal "amendments" that actually add distinct goods/services at standalone price should be treated as a separate contract, not blended into the original.

### 2.9 Principal vs. Agent Skill
*ASC 606-10-55-36 to 40 / IFRS 15.B34-38*
- Control indicators tested: primary responsibility for fulfillment, inventory risk before transfer, pricing discretion, credit risk exposure.
- Common triggers: marketplace/platform business models, drop-ship arrangements, freight/logistics pass-through.

### 2.10 Licensing Skill
*ASC 606-10-55-54 to 65 / IFRS 15.B52-63*
- Right-to-use (point in time) vs. right-to-access (over time) — turns on whether the IP is "functional" or whether the entity's ongoing activities significantly affect the IP the customer has rights to.
- Applies the sales/usage-based royalty exception where relevant (recognize at the later of usage/sale or satisfaction of the related PO).

### 2.11 Contract Cost Skill
*ASC 340-40 / IFRS 15.91-104*
- Incremental costs to obtain a contract (e.g., sales commissions): capitalize if recoverable; notes availability of the ≤1-year amortization practical expedient.
- Costs to fulfill: capitalize if they relate directly to a contract, generate or enhance resources used to satisfy the contract, and are expected to be recovered.

### 2.12 Non-Standard / Red-Flag Clause Detection Library
Runs across the **entire corpus**, not just the pricing section — side-letter and bill-and-hold language routinely sits in boilerplate or schedules:
- Side letters / verbal side agreements referenced but not in the main file
- Bill-and-hold arrangements
- Right of return, stock rotation, or price protection clauses
- Consignment terms
- Subjective/undefined customer acceptance criteria
- Refund/rebate clauses lacking a clear estimation basis
- Termination-for-convenience clauses that shorten the enforceable contract term
- Significant financing components
- Warranty type ambiguity (assurance-type vs. service-type)
- Principal vs. agent indicators
- Material rights / renewal options priced below SSP
- Consideration payable to customer without a clear distinct benefit received
- Multi-element software/SaaS bundles (license + PCS + hosting + professional services) lacking SSP support
- Contract language inconsistent with the client's own stated revenue recognition policy memo
- Related-party or non-arm's-length pricing indicators

### 2.13 Disclosure Support Skill
*ASC 606-10-50 / IFRS 15.110-129*
- Flags the data needed for: disaggregation of revenue, contract asset/liability roll-forward, remaining performance obligation schedule, and the significant judgments narrative.

### 2.14 Audit Risk & Materiality Skill
- Ranks red flags against the engagement's materiality threshold: **Significant / Material / Informational**.
- Professional-skepticism prompts embedded in the analysis, e.g.: "Is this variable consideration estimate consistent with the entity's actual historical experience on similar contracts?" / "Does this discount pattern suggest an undisclosed side agreement?"
- In batch mode, produces a risk score per contract to support the engagement team's sample selection.

---

## 3. Workflow — Execution Pipeline

| Phase | Step | Key Output | Escalation Trigger |
|---|---|---|---|
| 0 | Intake & hierarchy resolution | Linked corpus + precedence map | Unresolved document conflict; missing referenced exhibit |
| 1 | Contract identification & combination test | Combination conclusion | Combination criteria borderline (Medium/Low confidence) |
| 2 | PO extraction & distinctness test | PO list with rationale | Distinctness judgment Low confidence |
| 3 | Transaction price build (fixed + variable + financing + non-cash + payable-to-customer) | Transaction price schedule | Constraint assessment unclear; estimation method contested |
| 4 | SSP allocation | Allocation table | SSP not observable and no reasonable proxy available |
| 5 | Recognition pattern assignment | Recognition schedule per PO | Over-time criteria borderline; bill-and-hold criteria not clearly met |
| 6 | Modification analysis (if amendments present) | Modification classification | Separate-contract vs. cumulative-catch-up ambiguous |
| 7 | Principal/agent & licensing determination (if triggered) | Gross/net + license type conclusion | Control indicators conflict |
| 8 | Red-flag scan (full corpus) | Red-flag register | Any "Significant" severity flag |
| 9 | Confidence scoring & escalation routing | Escalation list | Any Low-confidence judgment |
| 10 | Memo assembly (single contract) | Contract Review Memo | — |
| 11 | Portfolio rollup & risk stratification (batch mode) | Rollup workbook | — |

**Self-check pass (mandatory before finalizing any memo):** the agent re-scans the red-flag register against 100% of provided pages, reconciling page/exhibit counts, to catch clauses missed on the first pass through boilerplate or schedules.

---

## 4. Industry Coverage — Core Model First, Playbooks as Enrichment

The five-step model (§2.3–2.7) and the red-flag library (§2.12) are **industry-neutral by design** — that's the point of a converged standard — and run in full regardless of industry. The playbooks below are optional enrichment overlays that add known patterns for faster, deeper review. They never gate or restrict the core analysis, and the library is meant to keep growing.

| Industry | Focus areas |
|---|---|
| Software / SaaS | License + PCS + hosting + professional-services bundles; usage-based fees; term vs. perpetual licensing |
| Construction / Real Estate | Over-time input methods; retentions; liquidated damages; variable consideration from change orders |
| Telecom | Multi-element device + service bundles; material rights on upgrades; contract cost capitalization (commissions) |
| Healthcare | Third-party payor variable consideration (contractual allowances, denials, payor mix) |
| Manufacturing / Distribution | Bill-and-hold, consignment, rebate programs, freight/incoterms, channel stuffing indicators |

**When the contract's industry doesn't match any built playbook** (agriculture, mining/extractives, media/licensing-heavy deals, professional services, financial services fee arrangements, JV/consortium structures, or anything else not yet in the library):
- The agent still runs the full five-step model and the cross-industry red-flag library unchanged — nothing about the core analysis depends on the industry match.
- Industry is inferred from contract content (product/service descriptions, terminology, regulatory references cited) rather than requiring an upfront tag; a supplied tag is a hint, not a gate.
- The memo states explicitly: *"No industry-specific playbook applied — analysis based on the core model and cross-industry red-flag library."* This tells the reviewer where to apply extra scrutiny and flags a candidate for the playbook library to be extended.
- New playbooks are purely additive — they plug into the same core engine and never require changing how Steps 1–5 or the red-flag scan work.

---

## 5. Escalation / Human-in-the-Loop Triggers (summary)

- Conflicting hierarchy documents with no precedence clause
- Any Step 2–5 judgment at Low confidence
- Any red flag rated "Significant" against the materiality threshold
- Contract in an unsupported language or with heavily illegible OCR
- Modification type ambiguous between separate contract and cumulative catch-up
- Referenced exhibit/schedule not provided
- Document role tagged `unclassified` after structural inference (§2.1) — relationship to other documents in the corpus genuinely unclear
- Industry inferred with no matching playbook — informational escalation only; the core model still runs, but this is flagged for playbook-library expansion

---

## 6. Quality Controls

- Every output judgment carries: clause citation + standard paragraph citation + confidence level.
- Mandatory self-check pass (see Phase 8/Workflow) before any memo ships.
- No memo is finalized until the page/exhibit reconciliation check passes — an agent that hasn't "seen" every page cannot conclude on the full contract.
