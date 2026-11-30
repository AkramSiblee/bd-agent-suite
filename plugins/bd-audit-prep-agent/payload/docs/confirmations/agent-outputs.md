# Agent Outputs — Audit Confirmations

As of Sep 23, 2026

## Overview

The agent produces four kinds of output: Gmail drafts, files on Google Drive, run summaries in the terminal, and one Excel workpaper per engagement. Everything it produces is for the audit team to review. It sends nothing and concludes nothing.

| Output | Where it goes | Status |
| --- | --- | --- |
| Confirmation request drafts (bank, AR, legal, intercompany) | Gmail drafts in the audit-team mailbox | Built |
| Chase (follow-up) drafts | Gmail drafts | Planned |
| Letter files | Google Drive | Built |
| Received response copies | Google Drive | Planned |
| Intake, drafting and dispatch summaries | Terminal | Built |
| Confirmation workpaper (10 tabs) | `<engagement>/Output/04_Confirmations/<EngagementCode>_Confirmation_Workpaper.xlsx` | Planned |

Without the `--live` flag, the agent does a dry run. It prints what it would create but makes no Gmail or Drive calls.

## 1. Email drafts (Gmail)

Each request is created as a draft in the audit-team mailbox. A team member reviews it and presses Send, which keeps the confirmation process under the auditor's control.

| Draft | One per | Letter used | Why | Status |
| --- | --- | --- | --- | --- |
| Bank confirmation request | Bank relationship | US, UK or Canadian letter; standard or expanded | Confirms balances and, for expanded forms, loans, guarantees, derivatives and collateral | Built |
| AR confirmation request | Selected customer | Positive-standard, positive-blank or negative | Customer confirms what they owe | Built |
| Legal letter | Law firm and matter | Standard | Counsel confirms litigation, claims and unpaid fees | Built |
| Legal bring-down letter | Matter still open after the cutoff date | Short update letter | Covers developments between the first reply and the audit report date | Built |
| Intercompany agreement request | Pair of group entities | Data request | Both entities agree the balance before consolidation | Built |
| Chase email | Overdue positive or legal request | Follow-up | Sent at the 1st and 2nd reminder points (default 10 and 20 business days), then flagged for escalation at 30. Never for negative confirmations | Planned |

## 2. Files on Google Drive

Every letter and response is stored as its own file and linked from the workpaper by Drive ID, not pasted into the workbook. A reviewer can open the exact document behind any tracker row.

| File | One per | Why | Status |
| --- | --- | --- | --- |
| Letter file (`<record reference>.txt`) | Drafted letter | Permanent copy of exactly what was requested | Built |
| Response copy | Reply received | Evidence of what the counterparty confirmed, kept with its sender details for the fraud checks | Planned |

## 3. Run summaries (terminal)

Each run prints a report after every step, so the operator can spot problems before anything reaches Gmail. All three are built.

| Summary | What it shows | Why |
| --- | --- | --- |
| Intake report | Records loaded per tab, validation failures, flags raised (missing emails, related-party list matches, look-alike domains, near-duplicate names) | Catches bad input before any letter is drafted |
| Drafting report | Template chosen for each record; records held back and why | Confirms each counterparty gets the right letter for its country and type |
| Dispatch report | Drafts and Drive files created, or that would be created in a dry run | Shows what the team needs to review in Gmail |

## 4. Confirmation workpaper (Excel)

One workbook per engagement, saved as `<engagement>/Output/04_Confirmations/<EngagementCode>_Confirmation_Workpaper.xlsx`. It is the audit evidence for the confirmation process. Status: planned.

| # | Tab | Contents | Why |
| --- | --- | --- | --- |
| 1 | Cover / Engagement Summary | Client, period-end, confirmation dates, framework per entity, response rate by type, overall status | One-page view of where the confirmation process stands |
| 2 | Bank Tracker | One row per bank: template used, status, sent / chased / received dates, chase count, Drive links | Tracks every bank request from draft to reply |
| 3 | AR Tracker | Same as Bank, plus confirmation type | Negative confirmations show "Delivered / No Reply (Expected)", never "Outstanding" |
| 4 | Legal Tracker | Response type (full, limited, no comment, none), substantive-attention flag, unbilled fees, bring-down status | Shows how complete each lawyer's reply is |
| 5 | Intercompany Matching | Both sides' balances, translated amounts with FX source cited, variance, suggested likely cause | Surfaces intercompany differences before eliminations |
| 6 | Exception Schedule | Every flag across all types, by tier, with the standard it relates to | Single list of what the team must investigate |
| 7 | Reconciliation Detail | Confirmed vs book balance, local currency first then translated, rollforward gap, variance. Built with formulas | Lets a reviewer trace every variance back to its inputs |
| 8 | Unconfirmed / Alternative Procedures | Positive and legal requests with no reply by the cutoff | Items the team must cover with other audit procedures |
| 9 | Chase Log | Every chase drafted: date, recipient, reminder number | Proves follow-ups were made on schedule |
| 10 | Changelog | Every assumption the agent made, with status (Pending / Accepted / Overridden), reviewer and date | Records sign-off on defaults the agent applied |

For group audits, each entity gets its own set of tabs plus a roll-up summary tab. Entities are never mixed into one flat list.

Every row keeps a timestamp for each status change, and every translated amount cites its FX rate source.

## 5. Flags, statuses and the Cannot Send queue

Every flag falls into one of three tiers. A flag always means "investigate"; it never states that there is an error.

| Tier | Meaning | Examples | Effect |
| --- | --- | --- | --- |
| Tier 0 | Possible fraud; escalate immediately | Reply from a look-alike domain; reply routed through a client-controlled channel; signs of alteration | Distinct high-visibility marker; not held for end-of-cycle reporting |
| Tier 1 | Structural gap | Missing email or balance; invalid currency; missing component materiality or FX source | Blocks that item until fixed or overridden |
| Tier 2 | Investigate | Variance over tolerance; no reply after final chase; related party found on the independent list; near-duplicate name; limited legal reply | Listed by severity; does not block |

Status colours in the trackers:

| Status | Colour |
| --- | --- |
| Outstanding | Amber |
| Received — Clean | Green |
| Exception | Red |
| Suspense / Unmatched | Grey |
| Negative — Delivered / No Reply (Expected) | Neutral blue |

The **Cannot Send queue** holds records that could not be drafted, mainly those with a missing contact email or balance. It appears in the workpaper and must be empty, or explicitly accepted by the team, before delivery.

## 6. What the agent never produces

- **Sent emails.** Every email is a draft. The agent has no code path that sends.
- **Audit conclusions.** No output says "error" or "misstatement". Whether evidence is sufficient and how to resolve an exception stay with the engagement team.
- **Merged records.** Near-duplicate customers and look-alike domains are proposed as possible matches with a similarity score. The team decides whether they are the same.
- **Sample selections or strategy.** The agent works on the items the team selected. It never chooses them.
- **Chases for negative confirmations.** No reply is the expected result, so none are drafted or logged.
- **Unsourced translated amounts.** A translated figure without its FX rate source is treated as a defect.
- **Workpapers in the code repository.** Generated workbooks contain client data. They stay in `<engagement>/Output/04_Confirmations/` (not tracked by Git) and the firm's Drive or document management system.
