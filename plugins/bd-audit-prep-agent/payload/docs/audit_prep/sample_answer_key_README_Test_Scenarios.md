# README — Deliberate Test Scenarios (Ground-Truth Answer Key)

This input package for **Meridian Industrial Group plc (FY2025)** is a fully synthetic,
internally-consistent dataset built to exercise every module of the Audit Prep Agent. The
trial balance ties (Assets = Liabilities + Equity, both years); GL Detail ties to the TB for
every account **except the one deliberate break documented below**; sub-ledgers tie to their
GL control accounts **except the one deliberate AP break documented below**. Everything else
described here is a realistic anomaly *embedded inside an otherwise-correct population* —
exactly what Module 5 (JE Testing) is supposed to surface, not a data-integrity bug.

28 scenarios are planted in total. Each is tagged in the source data (`test_flag` column in
`gl_detail.csv`, or called out by name below) so detection logic can be scored against a known
answer key.

---

## 1. Module 1 (Intake & Normalization) — fail-closed tie-out check

| ID | Account | Expected finding |
|---|---|---|
| TIEOUT-01 | G710 — Trade Payables, EU Vendors | GL Detail sums to **GBP 45,768.83**, but TB requires a net movement of **GBP 50,000.00** (FY24 590,000 → FY25 640,000). Shortfall = **GBP 4,231.17**, representing an unposted EU-vendor credit note (VN-EU-2044). Module 1 must halt/flag this account rather than silently accept the TB figure. |

Every other one of the 65 real (non-memo) accounts ties exactly.

## 2. Module 4 (Reconciliation Engine) — sub-ledger break

| ID | Sub-ledger | Expected finding |
|---|---|---|
| RECON-01 | AP sub-ledger vs. G700+G710 GL control | Sub-ledger total **GBP 1,817,850.00** vs. GL control **GBP 1,820,000.00** — unreconciled difference **GBP 2,150.00**. Item ID ends `-PARTIAL`; see its `_note` field in `ap_subledger.csv` — GBP 2,150 of that invoice is in the sub-ledger but not yet posted to GL at period-end (timing difference). |

AR sub-ledger, Fixed Assets register, and Payroll accrual summary all tie exactly to their GL control accounts (clean, by design — not every sub-ledger needs a break).

## 3. Module 5 (JE Testing) — 16 flagged entries, one per risk pattern (2 each)

All flagged rows are searchable in `gl_detail.csv` via the `test_flag` column.

| Rule | Entry ID | Account | Amount | What to notice |
|---|---|---|---|---|
| 1 — Unusual account/user combination | JE-2025-0431 | C390 Inventory Provision | 18,500.00 C | Prepared by Sales Director (U10) — a system/controller account |
| 1 — Unusual account/user combination | JE-2025-0433 | P1600 Due from Parent | 45,000.00 C | Vague description ("Settlement - misc") on a related-party account |
| 2 — Entry outside normal role | JE-2025-0435 | H810 Accrued Bonuses | 35,000.00 C | Prepared by Sales Director (U10), who has no JE-prepare permission |
| 2 — Entry outside normal role | JE-2025-0437 | M1330 IT & Software | 28,750.00 D | Prepared by IT Administrator (U12), who has no JE-prepare permission |
| 3 — Period-end / top-side | JE-2025-0439 | J1020 Retained Earnings | 12,400.00 D | Direct top-side equity adjustment, dated 2025-12-31, "prior year correction" |
| 3 — Post-close / backdated | JE-2025-0441 | O1500 Current Tax Expense | 38,000.00 D | Posted 2026-01-14 but `effective_date` backdated to 2025-12-31 |
| 4 — Round-dollar | JE-2025-0443 | G720 Accrued Expenses | 50,000.00 C | Exactly GBP 50,000.00, "estimate" |
| 4 — Round-dollar + 8 — No doc ref | JE-2025-0445 | M1340 Professional Fees | 75,000.00 D | Exactly GBP 75,000.00, `supporting_doc_ref` blank |
| 5 — Missing description | JE-2025-0447 | L1220 Manufacturing Overhead | 41,200.00 D | `description` field is empty |
| 5 — Generic description | JE-2025-0449 | G700 Trade Payables UK | 19,800.00 C | `description` = "misc" |
| 6 — Intercompany | JE-2025-0451 | P1600 Due from Parent | 60,000.00 D | "Intercompany management fee recharge" |
| 6 — Related-party | JE-2025-0453 | I930 Due to Director | 15,000.00 C | Director loan movement, named director (K. Andersson) |
| 7 — Weekend posting | JE-2025-0455 | K1100 Revenue - UK | 68,400.00 C | Posted **Saturday** 2025-08-23 |
| 7 — Holiday posting | JE-2025-0457 | G700 Trade Payables UK | 24,600.00 C | Posted **Christmas Day**, 2025-12-25, "urgent" |
| 8 — Large, no doc ref | JE-2025-0459 | I910 Revolving Credit Facility | 85,000.00 D | RCF paydown, `supporting_doc_ref` blank, no approver logged |
| 8 — Large, no doc ref | JE-2025-0461 | M1300 Salaries & Wages Admin | 54,300.00 D | "Severance payment", `supporting_doc_ref` blank |

**Allow-list example (ALLOW-LISTED-RECURRING):** entries `JE-2025-0464` through `JE-2025-0475` are 12 monthly GBP 40,000.00 depreciation postings to M1350, prepared by `SYSTEM-BATCH`. These are exactly round, exactly patterned, and monthly-recurring — everything a naive Rule 4/round-dollar filter would flag — but are a legitimate, documented recurring accrual. This is the fixture for testing the documented-allow-list exception path described in the skill-and-workflow spec's Module 5 edge cases.

## 4. Module 8 (Control Evidence / SoD) — 3 documented conflicts

| ID | User | Conflict | Evidence |
|---|---|---|---|
| SOD-01 | R. Patel (U04) | Vendor Master Edit **+** Invoice Approval — shell-vendor risk | `access_activity_log.csv`: VENDOR_EDIT then INVOICE_APPROVAL, same vendor (Coventry Steel Supplies Ltd), 3 days apart |
| SOD-02 | S. Okafor (U02) | JE Approve **+** Payment Release **+** Bank Reconciliation — concentration risk | `access_activity_log.csv`: all three action types logged for U02 within one week; documented in `Org_DOA_Contracts.docx` as a known compensating-control gap given team size |
| SOD-03 | D. Osei (U06) | Entered **and** approved the same JE, despite an "entry-only" role | `gl_detail.csv` entry `JE-2025-0812` (G700, GBP 8,400.00): `prepared_by` = `approved_by` = U06; corroborated by two `access_activity_log.csv` rows same day |

## 5. Module 7 (Confirmation Tracking) — 4 exceptions

All in `bank_ar_ap_confirmations.csv`; see each row's `note` field for full detail.

| ID | Type | Exception |
|---|---|---|
| CONF-01 | AR, Positive | No response received after 2 follow-ups — alternative procedures required |
| CONF-02 | AR, Positive | Amount disagreement: customer confirms GBP 4,200.00 less than GL (disputed invoice SI-UK-0011) |
| CONF-03 | AR, Negative | No response on a balance later assessed as individually significant (~GBP 89k) — negative-confirmation type was arguably inappropriate; flagged as a control gap |
| CONF-04 | AP, Positive | No response received — alternative procedures required |

Two bank statements also carry small, non-exception reconciling items (outstanding cheques on the Operating A/C, GBP 11,450.00; deposit in transit on the EUR Collections A/C, GBP 2,100.00) — normal bank-rec items, not exceptions, useful for testing that Module 7/4 logic doesn't over-flag routine timing differences.

## 6. Cross-cutting notes for whoever builds against this package

- All entry IDs, item IDs, and user IDs are stable and cross-reference correctly across files (e.g., `JE-2025-0812`'s `prepared_by`/`approved_by` = `U06`, and `U06` appears in both `users.py`-derived rows of `access_activity_log.csv` and the DOA matrix in `Org_DOA_Contracts.docx`).
- The dataset is entirely fictional — company, people, vendors, customers, and figures are invented for testing purposes only.
- Regenerating this package: the generation scripts (`model.py`, `users.py`, `gen_gl_detail.py`, `gen_tb_and_prioryear.py`, `gen_subledgers.py`, `gen_confirmations_and_access.py`) are seeded (`random.seed(20260916)`) for reproducibility.
