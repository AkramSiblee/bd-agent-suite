# Revenue Contract Review Agent (IFRS 15 / ASC 606)
## Input / Output Specification — v1.0

---

## 1. Input Specification

### 1.1 Primary Input — Contract Corpus

| Property | Detail |
|---|---|
| Accepted formats | PDF (native or scanned), DOCX, TXT |
| Structure | Open-ended. Most commonly a **contract corpus** of multiple related files, whatever they're called (MSA/SOW, PO + T&Cs, General Conditions + JV Agreement, etc.) — but a **single self-contained document** is equally valid input. The agent detects which situation it has; it does not require a specific multi-file structure |
| Document role tagging | Role is **open text, not a fixed list**. Users may tag a file with whatever label matches their own document naming — the agent maps that label (or infers one, if untagged) to one of four functional categories: **primary** (states core terms), **modifying** (amends/supplements another document), **standalone** (self-contained, no cross-references), or **unclassified** (relationship genuinely unclear). Category, not the literal label, is what drives hierarchy resolution — see workflow doc §2.1. An inferred category is always flagged as an **assumption**; `unclassified` is escalated rather than guessed |
| Multi-language contracts | Agent identifies source language, translates internally for analysis, but all clause citations in the output reference the **original-language text and location** |
| Scanned documents | Run through OCR at intake. Any page scoring below acceptable OCR confidence is tagged `low-confidence-extraction`, excluded from automated conclusions, and routed to human review |
| Large contracts | No hard page limit, but contracts over ~150 pages are recommended to be split into role-tagged sub-documents (e.g., MSA as one file, each SOW as another) for extraction reliability |
| Completeness requirement | All pages of every uploaded document must be included. Intake performs a page-count/page-number reconciliation to catch missing exhibits or truncated scans before analysis begins |

### 1.2 Supporting Inputs (Optional but Recommended)

| Input | Format | Purpose | Effect if Missing |
|---|---|---|---|
| SSP reference / price book | XLSX / CSV | Directly-observable SSP lookup for allocation | Agent falls back to adjusted-market-assessment or residual method, and rates the allocation confidence Medium/Low instead of High |
| Chart of accounts / GL mapping | XLSX | Maps each PO to a revenue GL account for downstream tie-out | Output omits GL account tagging; allocation table still produced |
| Client revenue recognition policy memo | PDF / DOCX | Enables a policy-compliance check — tests the contract against the client's own stated accounting policy, not only the standard | Agent tests only against the standard; no policy-consistency flag is generated |
| Prior-period contract review memo | PDF / DOCX / JSON (this agent's own prior output) | Enables trend/consistency checks on renewals and amendments against prior conclusions | No consistency flag generated; modification analysis proceeds on a standalone basis |
| Industry tag | Free text — **open, not restricted to a fixed list** | Activates a matching playbook if one exists in the library | If omitted, or if no playbook matches the supplied/inferred industry, the agent still runs the full core model plus the cross-industry red-flag library, and the memo states plainly that no industry-specific playbook was applied |

### 1.3 Control Parameters (set at engagement or batch level)

| Parameter | Type | Required | Description | Default |
|---|---|---|---|---|
| `framework` | enum: `IFRS15` \| `ASC606` | Yes | Determines paragraph citations and which expedients/exceptions apply; where the two frameworks genuinely differ (e.g., certain collectibility and interim disclosure requirements), the agent calls out the difference explicitly | — |
| `materiality_threshold` | number + currency | Yes | Used to rank red flags into Significant / Material / Informational | — |
| `reporting_currency` | string (ISO 4217) | Yes | Used for portfolio-level aggregation in batch mode | — |
| `review_depth` | enum: `full` \| `scoped` | No | `scoped` allows re-running only specific steps (e.g., "variable consideration only" re-review after a client update) | `full` |
| `mode` | enum: `single` \| `batch` | No | Single contract memo vs. portfolio rollup across many contracts | `single` |
| `confidence_floor` | enum: `strict` \| `standard` | No | `strict` escalates more aggressively (Medium confidence also routed to review, not just Low) | `standard` |

### 1.4 Input Validation Rules

- **Rejected at intake**: password-protected files (request an unlocked version), files with zero extractable text/OCR failure across all pages.
- **Flagged, not rejected**: pages below OCR confidence threshold; documents in an unsupported language (still processed via translation, but every conclusion drawn from that document is capped at Medium confidence).
- **Hierarchy conflict detection**: if two documents in the corpus assert different precedence with no resolving clause in either, intake halts and escalates before any Step 1–5 analysis runs.
- **Completeness check**: any reference to "Exhibit," "Schedule," "Appendix," or "as defined in [document not provided]" is logged as an **open item** in the final output rather than silently ignored or assumed favorably.
- **No structure is not an error**: a single file with no cross-references to other documents is valid input and is processed as a standalone contract — the agent does not require or force a multi-document structure to exist.

---

## 2. Output Specification

### 2.1 Contract Review Memo (primary output, one per contract)

| Section | Contents |
|---|---|
| Contract summary | Parties, term, currency, effective date, document list with roles, precedence basis |
| Open items | Unresolved references, missing exhibits, low-confidence-extraction pages |
| Step 1 — Identification & combination | Combination conclusion + rationale + citation + confidence |
| Step 2 — Performance obligations | PO list, distinctness rationale, material rights identified, series assessment, each with citation + confidence |
| Step 3 — Transaction price | Fixed amount, each variable consideration component with estimation method and constraint conclusion, financing component test result, non-cash consideration, consideration payable to customer treatment |
| Step 4 — SSP allocation | Allocation table (PO × SSP × allocated price × method used) |
| Step 5 — Recognition | Pattern (point-in-time/over-time) and method per PO, with rationale |
| Modification analysis | Classification of each amendment (separate contract / prospective / cumulative catch-up), if applicable |
| Principal/agent & licensing | Conclusion and indicators, if triggered |
| Management's stated position | Where a client policy memo was supplied, a side-by-side of management's conclusion vs. the agent's independent conclusion, flagging any divergence |
| Red-flag register | See 2.2 |
| Disclosure support schedule | See 2.3 |

Every judgment block in the memo carries: `standard_ref`, `clause_ref` (document + page/section), `confidence` (High/Medium/Low), and `assumption_flag` (true/false).

### 2.2 Red-Flag Register (embedded in the memo, also exportable standalone)

| Field | Description |
|---|---|
| `category` | One of the categories in the red-flag library (§2.12 of the workflow doc) |
| `severity` | `Significant` / `Material` / `Informational`, relative to the supplied materiality threshold |
| `clause_ref` | Document, page, and section the clause was found in |
| `excerpt` | The minimum text needed to support the flag — not the full clause |
| `standard_ref` | Relevant IFRS 15 / ASC 606 paragraph |
| `suggested_response` | Suggested audit procedure or accounting follow-up |
| `memo_section_affected` | Which part of the memo this flag impacts (e.g., "Step 3 — Transaction Price") |

### 2.3 Disclosure Support Schedule

Fields needed for the client's required disclosures, pre-populated from the memo where possible:
- Disaggregation-of-revenue categories implicated by this contract
- Contract asset/liability roll-forward inputs (amounts and timing)
- Remaining performance obligation schedule inputs
- Significant judgments narrative inputs (estimation methods used, constraint conclusions, allocation methods)

### 2.4 Portfolio Rollup (batch mode only)

| Field | Description |
|---|---|
| `contracts_reviewed` | Count |
| `total_variable_consideration_exposure` | Aggregate, in reporting currency |
| `red_flag_heatmap` | Count by category across the population |
| `risk_stratified_list` | Contracts ranked by risk score, for sample selection |
| `high_severity_contracts` | Contracts with at least one Significant-severity flag |

### 2.5 Export Formats

| Format | Use case |
|---|---|
| JSON | System integration / downstream workpaper tools |
| Excel workbook | Memo tab + red-flag register tab + disclosure support tab + portfolio rollup tab (batch mode) |
| Word memo | Narrative form for the audit file / partner review |

---

## 3. Full JSON Schema

```json
INPUT
{
  "engagement": {
    "framework": "IFRS15 | ASC606",
    "materiality_threshold": {"amount": number, "currency": "ISO4217"},
    "reporting_currency": "ISO4217",
    "review_depth": "full | scoped",
    "mode": "single | batch",
    "confidence_floor": "strict | standard"
  },
  "contract_corpus": [
    {
      "file": "path",
      "role_label": "string (optional, open — e.g. 'MSA', 'SOW', 'PO', 'General Conditions', or any label the user's own filing convention uses)",
      "structural_function": "primary | modifying | standalone | unclassified (agent-inferred if role_label omitted or unrecognized; always flagged as assumption when inferred)",
      "language": "ISO 639-1 (optional, auto-detected if omitted)"
    }
  ],
  "supporting_inputs": {
    "ssp_reference": "path (optional)",
    "coa_mapping": "path (optional)",
    "client_policy_memo": "path (optional)",
    "prior_period_memo": "path (optional)",
    "industry_tag": "string (optional, open — any value; a playbook is applied only if a match exists in the library, otherwise the core model + cross-industry red-flag library runs and the memo notes no playbook was applied)"
  }
}

OUTPUT (per contract)
{
  "contract_id": string,
  "documents": [{"file": string, "role": string, "pages": number}],
  "open_items": [{"description": string, "referenced_in": string}],
  "parties": {"customer": string, "entity": string},
  "term": {"start": "date", "end": "date", "renewal_terms": string},
  "combination_assessment": {
    "combined": boolean, "rationale": string,
    "standard_ref": string, "clause_ref": string, "confidence": "High|Medium|Low"
  },
  "performance_obligations": [
    {
      "po_id": string, "description": string, "distinct": boolean,
      "material_right": boolean, "series_treatment": boolean,
      "rationale": string, "standard_ref": string, "clause_ref": string,
      "confidence": "High|Medium|Low"
    }
  ],
  "transaction_price": {
    "fixed": number,
    "variable_components": [
      {
        "type": string, "estimation_method": "expected_value|most_likely_amount",
        "amount": number, "constraint_applied": boolean, "rationale": string,
        "standard_ref": string, "clause_ref": string, "confidence": "High|Medium|Low"
      }
    ],
    "financing_component": {"present": boolean, "rationale": string, "confidence": "High|Medium|Low"},
    "non_cash_consideration": {"present": boolean, "fair_value": number},
    "consideration_payable_to_customer": {"present": boolean, "distinct_benefit_received": boolean, "treatment": string}
  },
  "allocation": [
    {"po_id": string, "ssp": number, "ssp_method": string, "allocated_price": number, "confidence": "High|Medium|Low"}
  ],
  "recognition": [
    {"po_id": string, "pattern": "point_in_time|over_time", "method": string, "rationale": string, "confidence": "High|Medium|Low"}
  ],
  "modifications": [
    {"amendment_ref": string, "classification": "separate_contract|prospective|cumulative_catch_up", "rationale": string, "confidence": "High|Medium|Low"}
  ],
  "principal_agent": {"applicable": boolean, "conclusion": "principal|agent", "indicators": [string], "confidence": "High|Medium|Low"},
  "management_comparison": [
    {"topic": string, "management_position": string, "agent_conclusion": string, "divergent": boolean}
  ],
  "red_flags": [
    {
      "category": string, "severity": "Significant|Material|Informational",
      "clause_ref": string, "excerpt": string, "standard_ref": string,
      "suggested_response": string, "memo_section_affected": string
    }
  ],
  "disclosure_support": {
    "disaggregation_categories": [string],
    "contract_balance_inputs": object,
    "remaining_po_schedule_inputs": object,
    "significant_judgments_inputs": object
  }
}

OUTPUT (batch rollup, mode = batch)
{
  "contracts_reviewed": number,
  "total_variable_consideration_exposure": number,
  "red_flag_heatmap": {"category": "count", "...": "..."},
  "risk_stratified_list": [{"contract_id": string, "risk_score": number}],
  "high_severity_contracts": [string]
}
```

---

## 4. Worked Micro-Example (illustrative, single clause)

**Contract clause (Order Form, p.4):** *"Customer receives a 20% discount on any renewal SOW executed within 12 months, subject to Customer maintaining Enterprise tier."*

**Agent processing:**
- Category: material right (§2.4 workflow doc)
- Step 2 output: flagged as a separate performance obligation — the discount exceeds a range typically offered and is not available to customers generally
- `standard_ref`: ASC 606-10-55-42 / IFRS 15.B39-B43
- `clause_ref`: Order Form, p.4, §3.2
- `confidence`: Medium (conditional on "Enterprise tier" definition, located in MSA §1 — cross-referenced)
- Red flag logged: category `material_right`, severity depends on materiality threshold vs. estimated value of the discount right

This shows the level of granularity expected in every PO/clause the agent processes — not a summary conclusion, but a traceable judgment chain from clause to standard to confidence to (if applicable) red flag.
