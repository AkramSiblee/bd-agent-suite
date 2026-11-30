# Input Package — What Each File Is For

This describes the ten files that make up `sample_engagement/Input/08_Audit_Prep_Binder/` (and any
new engagement folder you build the same way). Full field-level specs live
in `docs/audit_prep/io-spec.md` (input codes A1–A9); this is the plain-language version.

Each entry covers: **what it is**, **why the audit needs it**, and **how the
pipeline uses it**.

## Which files do I need, and who provides them?

The pipeline reads 7 files. Only 3 are required; the rest can be added
whenever they're available, and the run adapts. The last 3 files in the sample
folder are for people to read, not the pipeline.

**Required — the run stops with a clear error if any is missing**

| File | Who usually provides it |
|---|---|
| Trial Balance + GL Detail (`A1_A2_TrialBalance_and_GLDetail.xlsx`) | **Client** — exported from their accounting system |
| PBC request list (`PBC_Request_List.txt (or .docx)`) | **Audit team** |
| Engagement settings (`Engagement_Settings.xlsx` *or* `engagement_config.yaml`) | **Audit team** — see section 6 |

**Optional — the run continues without it, and says what it skipped**

| File | Who usually provides it | If it's missing |
|---|---|---|
| Sub-ledgers (`A3_SubLedgers.xlsx`) — AP, AR, Fixed Assets, Payroll | **Client** — from their accounting system | Those reconciliations aren't performed, and each missing sub-ledger is listed in the Run Manifest. Any single sub-ledger tab can also be missing on its own. AR sampling needs the AR sub-ledger. |
| Prior-year workpapers (`A5_PriorYear_Workpapers.xlsx`) | **Audit team** — from last year's file | Typical for a first-year audit. Variances are still measured (the trial balance has a prior-period column), but no prior-year explanations are carried forward, so each flagged variance needs a fresh explanation. |
| Confirmations (`A6_Bank_AR_AP_Confirmations.xlsx`) | **Audit team** — built from bank, customer and supplier replies | Confirmation testing is marked **NOT PERFORMED**. Re-run once the replies are in. (Or use scanned replies instead — `--confirmation-source documents`.) |
| System access log (`A7_Access_Activity_Log.xlsx`) | **Client's IT team** | Segregation-of-duties testing is marked **NOT PERFORMED**, and JE-testing Rules 1 and 2 (which need to know each user's role) are skipped. The other JE-testing rules still run. |

A skipped step is never shown as a clean result. The binder tab says
**NOT PERFORMED** and why, in red, and so do the Run Manifest and the findings
summary — "no conflicts found" and "not tested" must never look the same.

**Not read by the pipeline — reference only**

| File | Who provides it | Purpose |
|---|---|---|
| *(retired)* `Engagement_Configuration.md` | Audit team | Replaced by `Engagement_Settings.xlsx`, which is both the settings and the readable sign-off copy |
| `Org_DOA_Contracts.docx` | Client | Org chart and approval limits, for the reviewer to check approvals by hand |
| docs/audit_prep/sample_answer_key_README_Test_Scenarios.md` | — | Answer key for the sample data only; a real engagement doesn't need it |

## Excel or CSV/TXT — either works

Every data file above can be supplied as **Excel (.xlsx)** or as **delimited
text (.csv, .txt or .tsv)**. With text there's one file per sheet, named
after the sheet:

| Instead of this workbook… | …supply these text files |
|---|---|
| `A1_A2_TrialBalance_and_GLDetail.xlsx` | `A1_Trial_Balance.csv` **and** `A2_GL_Detail.csv` (both required) |
| `A3_SubLedgers.xlsx` | `AP_SubLedger.csv`, `AR_SubLedger.csv`, `FixedAssets_Register.csv`, `Payroll_SubLedger.csv` (any you have) |
| `A5_PriorYear_Workpapers.xlsx` | `A5_PriorYear_Workpapers.csv` |
| `A6_Bank_AR_AP_Confirmations.xlsx` | `A6_Confirmations.csv` |
| `A7_Access_Activity_Log.xlsx` | `A7_Access_Activity_Log.csv` |

The PBC request list can be `.md` or `.txt`.

- **Different file names:** if the client's file is called something else,
  either rename it or put its full filename (e.g. `gl_export.txt`) in the
  matching sheet setting (e.g. `gl_detail_sheet`) on the Input Files tab of
  `Engagement_Settings.xlsx` (or under `input_files` in `engagement_config.yaml`).
- **Separators:** commas, tabs, pipes (`|`) or semicolons, detected from the
  header row. Values containing the separator must be in double quotes.
- **Encoding:** UTF-8, or Excel's "Unicode Text" export. Other encodings are
  refused. In Excel, use *Save As → CSV UTF-8 (Comma delimited)*.
- **Dates:** `2025-12-31` or `31 Dec 2025`. As with Excel, `31/12/2025` is
  refused because it means different days in UK and US formats.
- **Amounts:** `1,234.56`, `£1,234.56`, `(1,234.56)` and `1234.56-` are all
  fine. A decimal comma (`1234,56`) is refused rather than read as 123,456.

The run stops with an error naming the file and row rather than guessing in
these cases:
- a row has more values than there are columns (usually an unquoted comma in
  a description);
- the same input is supplied both as Excel and as text;
- one sheet has two text files (e.g. `A2_GL_Detail.csv` and `A2_GL_Detail.txt`);
- `A1_Trial_Balance` is present but `A2_GL_Detail` is missing.

Text files are fingerprinted in the Run Manifest just like workbooks.

---

### 1. `A1_A2_TrialBalance_and_GLDetail.xlsx`
Bundles two required inputs into one workbook, one per sheet:
- **A1 – Trial Balance**: one row per GL account at period-end (account
  number, name, type, ending balance, prior-period balance, currency).
- **A2 – GL Detail**: every individual posted transaction for the period
  (entry ID, account, date, amount, prepared-by/approved-by).

**Why:** These are the two foundational records any audit starts from. The
trial balance is management's own summary of account balances; the GL detail
is the transaction-level support behind it. An auditor can't accept the
summary at face value — they need to prove it reconciles to the underlying
detail, and they need transaction-level data to test for anomalies. Without
this file, nothing else in the pipeline has anything to work from.

**How it's used:** Module 1 sums A2 by account and compares it to A1's
ending balances — any mismatch halts the pipeline by default (fail-closed).
Module 3 builds every lead schedule from A1. Module 5 (JE Testing) scans
every row of A2 against the 8 fraud-risk rules.

---

### 2. `A3_SubLedgers.xlsx`
The detail behind the balance-sheet control accounts — AP, AR, Fixed Assets,
Payroll, each on its own sheet. Every row is one item (invoice, asset tag,
employee) with an amount, date, and the GL control account it rolls up to.

**Why:** A control account balance is only as reliable as the sub-ledger
supporting it. An unreconciled difference between a sub-ledger total and its
GL control account is a classic indicator of a misstatement — a missed
invoice, a duplicate posting, an unrecorded liability — so auditors always
test this tie-out, not just assume it holds.

**How it's used:** Module 4 sums each sub-ledger and compares it to the
matching GL balance from A1, flagging any unreconciled difference. Optional
per sub-ledger type — the pipeline degrades gracefully and logs the gap if
one's missing, but at least one must be present for reconciliation to run on
that account.

---

### 3. `A5_PriorYear_Workpapers.xlsx`
Prior-year comparative data: one row per account with its prior-period ending
balance, plus (optionally) last year's variance narrative.

**Why:** Auditors are required to evaluate the current year in the context
of the prior year — unexplained swings between periods are exactly what
analytical review is designed to catch. Carrying forward last year's
narrative also means the pipeline doesn't force a re-investigation of a
variance that was already explained and accepted last year.

**How it's used:** Enables roll-forward columns (this-year vs. last-year
balance) in the lead schedules, and feeds Module 9 (Variance Narrative),
which flags accounts whose balance moved past the configured threshold and
drafts an explanation using last year's narrative as context. Optional
(there's nothing to provide on a first-year audit) but recommended when it
exists — without it, every flagged variance needs a fresh explanation.

---

### 4. `A6_Bank_AR_AP_Confirmations.xlsx`
Third-party confirmation responses — bank statements, AR confirmations, AP
confirmations — one row per confirmation with document type, counterparty,
confirmed balance vs. book balance, and any noted exception.

**Why:** Confirmations are independent, third-party evidence — the gold
standard in audit evidence hierarchy, because they aren't self-reported by
the client. They're what corroborates that a cash or receivable/payable
balance is real, not just recorded.

**How it's used:** Module 7 flags any discrepancy between the book balance
and the confirmed balance, and separately tracks anything above the
engagement's "individually significant" threshold for extra scrutiny.
Optional: if it isn't in the folder, confirmation testing is reported as
NOT PERFORMED (useful early in the audit, before replies are back) — re-run
once it's available if confirmation testing is in scope. In a real
engagement this can also be sourced from scanned/PDF confirmation documents
via the LLM-assisted extraction extension point instead of this structured
workbook.

---

### 5. `A7_Access_Activity_Log.xlsx`
Access-control and activity data — role definitions (who has which
permissions, e.g. "vendor master edit," "JE approve," "payment release")
plus a log of actual actions taken.

**Why:** Segregation of duties is a core internal-control requirement
(COSO). One person controlling both the "doing" and the "approving" of a
transaction is a fraud risk regardless of whether it's ever actually
misused — auditors have to test for the *possibility*, not just look for
proven abuse.

**How it's used:** Module 8 checks two ways: **static** conflicts (a single
user's granted permissions combine into a toxic pair, even if never
exercised) and **demonstrated** conflicts (the log shows the same user
actually performing both sides of a conflicting duty), matched against the
COSO-aligned conflict matrix in `control_evidence.py`. Module 5 (JE Testing)
also uses the role definitions to spot entries posted by someone without
posting permission.

Optional: if the client can't provide one, SoD testing and JE-testing Rules
1–2 are reported as NOT PERFORMED rather than run against an empty roster
(which would wrongly flag every entry).

---

### 6. `Engagement_Settings.xlsx` *or* `engagement_config.yaml`
The settings file every module reads — engagement identity,
materiality, and every module-specific threshold (JE-testing rules, sampling
parameters, confirmation significance threshold, variance-flagging
thresholds).

**Why:** Materiality and testing thresholds are professional judgments the
audit team sets *for this specific engagement* — they vary by client, risk
profile, and firm methodology, and that judgment itself needs to be
documented and auditable. Hard-coding a number into the source code would
hide that judgment and force a code change for every new client.

**How it's used:** Every module reads this at the start of a run. A new
engagement means a new copy of this file with different numbers, never a
code change — this is `CLAUDE.md` principle 4 in practice.

**Two formats, same result — use whichever suits you:**

- **`Engagement_Settings.xlsx` (recommended for most users).** An ordinary
  Excel workbook: one row per setting, a plain-English explanation beside
  each, dropdowns for fixed choices, and yellow cells to fill in. Copy
  `templates/08_Audit_Prep_Binder/Engagement_Settings.xlsx` into the engagement folder, fill in the
  `Settings` tab, and save. `templates/08_Audit_Prep_Binder/Engagement_Settings_EXAMPLE_Meridian.xlsx`
  shows a completed one (the sample engagement's values). If anything is
  missing or unreadable, the run stops and lists every row to fix.
- **`engagement_config.yaml`** — the same settings as a text file, for
  technical users. The sample engagement uses this format.

Keep only **one** of the two in an engagement folder — the run refuses to
start if both are present, so there's never doubt about which materiality
figures were used. To turn an existing YAML file into a workbook:
`python -m audit_suite.audit_prep.engagement_settings --from-yaml <folder>/engagement_config.yaml --out <folder>/Engagement_Settings.xlsx`
(then delete the YAML).

---

### 7. `Engagement_Configuration.md`
The human-readable narrative companion to `engagement_config.yaml` — same
facts, written as prose/tables instead of YAML.

**Why:** A reviewer signing off on the engagement setup shouldn't have to
read YAML to confirm materiality and scope were set correctly. This exists
purely so a human can review and approve those numbers in plain language.

**How it's used:** Not read by any module — reference/review only.

---

### 8. `Org_DOA_Contracts.docx` (Input A8)
Org chart, Delegation-of-Authority (DOA) matrix, and key contracts — who
reports to whom, and who's authorized to approve spend/JEs at each dollar
threshold.

**Why:** A JE Testing or SoD finding ("this entry was approved by X") is
only meaningful if you know whether X was actually authorized to approve an
amount that size. Without the DOA matrix, a reviewer has no way to judge
whether an approval chain the pipeline surfaced was appropriate or itself a
red flag.

**How it's used:** Not machine-parsed by any module — it's context a human
reviewer cross-references manually when reading the JE Testing and SoD
findings.

---

### 9. `PBC_Request_List.txt (or .docx)` (Input A4)
The audit firm's "Prepared-By-Client" request list — the raw, free-text list
of everything the auditor is asking the client to provide, with item
numbers, due dates, and workpaper-index references.

**Why:** This is effectively the terms of what the client owes the audit
team, and tracking fulfillment against it is both a project-management need
and an audit requirement (an audit can't be signed off with outstanding PBC
items). It's deliberately unstructured because every audit firm formats
their request list differently — there's no universal template to enforce.

**How it's used:** Module 2's `RegexPBCParser` parses this raw text into
structured items and cross-links each one to whatever evidence the pipeline
actually produced, surfacing fulfillment status per request. One of the
three LLM-extension-point seams — firms whose list format doesn't fit the
shipped regex parser can swap in an LLM-based parser instead.

---

### 10. docs/audit_prep/sample_answer_key_README_Test_Scenarios.md`
The answer key for the sample engagement — a plain-language list of all 28
deliberately planted anomalies (the tie-out break, JE-testing trip-wires,
SoD conflicts, confirmation exceptions, variance flags) and which
module/rule is supposed to catch each one.

**Why:** This file exists only to validate the *agent itself*, not for a
real engagement. Detection logic needs to be checked against a known ground
truth before it's trusted on real client data — a passing test suite alone
doesn't prove coverage against every planted scenario.

**How it's used:** Not a pipeline input — no module reads it. Used manually:
per `CLAUDE.md`'s "Before you change a module" section, any change to
detection logic should be re-checked against this list, not just against
whichever unit tests happen to already exist.

---

## Quick recap

| File | Why it exists | Used by |
|---|---|---|
| A1/A2 TB + GL Detail *(required)* | The foundational balances + transactions everything else is tested against | Modules 1, 3, 5 |
| A3 Sub-Ledgers *(optional)* | Proves control account balances are supported, not just asserted | Module 4 |
| A5 Prior-Year Workpapers *(optional)* | Carries forward last year's variance explanations | Module 9 |
| A6 Confirmations *(optional)* | Independent third-party evidence, the strongest evidence class | Module 7 |
| A7 Access/Activity Log *(optional)* | Tests for SoD risk per COSO, whether or not it was exploited | Modules 5, 8 |
| Engagement_Settings.xlsx / engagement_config.yaml *(required)* | Documents the engagement's own materiality/threshold judgments | Every module |
| Engagement_Settings.xlsx | The engagement settings, readable for sign-off | Every module |
| Org_DOA_Contracts.docx | Lets a reviewer judge whether an approval was actually authorized | Manual review only |
| PBC_Request_List.txt (or .docx) *(required)* | The client's actual deliverable obligations to the audit team | Module 2 |
| docs/audit_prep/sample_answer_key_README_Test_Scenarios.md | Ground truth to validate detection logic against | Manual QA only |
