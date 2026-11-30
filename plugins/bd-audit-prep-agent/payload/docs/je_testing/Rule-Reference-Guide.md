# Rule Reference Guide

A quick-reference cheat sheet for the R01–R12 rule catalog: what each rule
measures, what a "good" (no-concern) value looks like numerically, what a
"bad" (flagged) value looks like, and the threshold actually configured in
`src/audit_suite/je_testing/default_config.yaml` for this engagement.

This is a companion to the two source-of-truth documents — it does not
replace them:
- **Logic, standard references, and full false-positive discussion** live in
  `docs/je_testing/Skill-Workflow-Spec.md` Section 6 (Rule Catalog).
- **Exact field names and data contracts** live in `docs/je_testing/IO-Spec.md`.

If a number below ever disagrees with `src/audit_suite/je_testing/default_config.yaml`, the
config file is correct — this table is a snapshot for orientation, not a
config source. Thresholds are firm-configurable per Section 10 of the Skill
Spec; the defaults below are the values this repository ships with.

## Rule catalog

| # | Rule | What it measures | 🟢 Good (no concern) | 🔴 Bad (flags) | Default threshold | Weight |
|---|------|-------------------|----------------------|-----------------|--------------------|--------|
| R01 | Benford's Law — first digit | Chi-square p-value comparing observed leading-digit distribution to Benford's expected distribution, population-wide | p ≥ 0.05 (distribution conforms) | p < 0.05 (distribution deviates — possible fabricated/rounded amounts) | Significance level 0.05; suppressed below 300 entries | 3 |
| R02 | Benford's Law — first two digits | Same test at 00–99 bucket granularity (catches manipulation that survives R01) | p ≥ 0.05 | p < 0.05 | Significance level 0.05; suppressed below 300 entries | 3 |
| R01/R02 (segment) | Benford's Law — per preparer+account | Same chi-square test run within each (preparer, debit account) segment | p ≥ 0.01 | p < 0.01 | Significance level 0.01 (stricter — controls for multiple-comparisons risk); suppressed below 20 entries per segment | 3 |
| R03 | Round-Dollar Entries | Dollar amount and trailing-zero count | Amount doesn't end in 000, **or** amount < $10,000 even if round | Amount ≥ $10,000 ending in ≥3 zeros (e.g. $50,000), or ≥ 5% of performance materiality (if configured) | $10,000 floor, 3 trailing zeros, 5% materiality linkage | 2 |
| R04 | Weekend / After-Hours Posting | Posting timestamp vs. configured business hours (manual entries only) | Posted 07:00–19:00, Mon–Fri | Posted outside 07:00–19:00, or on Sat/Sun | 07:00–19:00 window, weekdays only | 3 |
| R05 | Period-End Clustering | Business days between posting date and period end | > 3 business days before period end | ≤ 3 business days before period end **and** combined with another rule flag | 3-business-day window; low weight alone, +2 bonus when combined | 2 (+2 bonus combined) |
| R06 | Unusual Account Pair | Occurrences of this debit/credit account pair in the trailing 12 months | ≥ 3 occurrences in trailing 12 months (established pairing) | < 3 occurrences (new/rare pairing), unless entity is within its 12-month onboarding grace period | 3-occurrence floor, 12-month lookback, 12-month new-entity grace | 3 |
| R07 | Segregation of Duties Violation | Preparer ID vs. approver ID | Preparer ≠ approver, and approver populated | Preparer == approver, **or** approver blank | Any occurrence (zero tolerance) | 5 (highest — direct control bypass) |
| R08 | Just-Under-Threshold Amount | Amount as % of the applicable client approval limit | Amount < 95% of the limit, or amount exceeds the limit outright | Amount falls within 5% *below* the approval limit | Proximity band: within 5% below the limit | 4 |
| R09 | Reversal Pattern | Business days between an entry and its exact reversal (same amount, opposite direction, same accounts) | No matching reversal, or reversal > 5 business days later | Reversed within 5 business days | 5-business-day window (high standalone false-positive rate — treat as a compounding signal) | 2 |
| R10 | Description Quality | Description content and verbatim-repeat count | Specific, non-generic description; verbatim repeats ≤ 10 times | Blank, generic term ("adjustment," "correction," "misc," "n/a," "reclass"), or repeated verbatim > 10 times across unrelated entries | 10-repeat threshold; recurring/system entries excluded | 2 |
| R11a | Preparer Volume Outlier | Z-score of a preparer's entry volume/value vs. their own history | \|z\| ≤ 2.5 | \|z\| > 2.5 | Z-score threshold 2.5 | 4 |
| R11b | Preparer Outside Normal Role | Preparer's role/department vs. expected JE-posting roles | Role is in the expected posting-role list | Role mismatch (e.g. a sales executive posting to the GL) | Requires client org/role reference | 4 |
| R12 | Manual Entry in Automated Account | Historical % of an account's postings that are system-generated, for an entry posted manually | Account is < 95% historically automated | Account is ≥ 95% historically automated **and** this entry was posted manually | 95% automation-rate threshold | 3 |
| R13 | Related-Party / Intercompany Entry *(v1.1)* | Account, counterparty and description vs. the engagement's related-party list | No configured related-party account, name or phrase involved | Posts to a configured related-party account, names a listed related party, or uses a configured phrase | **Off until configured**: the related-party list is engagement-specific (ISA 550) | 3 |
| R14 | Large Entry Without Document Reference *(v1.1)* | Amount vs. threshold, and whether a supporting-document reference is present | Below threshold, or reference present | At/above threshold with a blank reference | 50,000 (set per engagement); NOT PERFORMED if the export has no document-reference column | 3 |
| R15 | Restricted Account by Unauthorised Role *(v1.1)* | Preparer's roster role vs. accounts only authorised roles may post to | Role is authorised (controller / CFO / accountant), or account not restricted | Restricted account (e.g. Contra-Asset, Equity) posted by any other role, or by a preparer missing from the roster | Categories Contra-Asset, Equity; NOT PERFORMED without a Preparer_Roster | 4 |

## Composite score → severity band

Every triggered rule adds its weight to the entry's Risk Score
(`Σ weight × flag`, plus the R05 combination bonus where applicable). The
score is then banded:

| Severity | Score range | Numeric meaning |
|---|---|---|
| 🔴 High | ≥ 8, **or** any R07 hit regardless of aggregate score | Multiple corroborating flags, or a direct control bypass (SoD) |
| 🟡 Medium | 4–7 | A moderate cluster of lower-weight flags, or one mid/high-weight flag alone |
| 🟢 Low | 1–3 | A single low-weight flag — worth a look, not urgent |
| — | 0 | Not flagged |

Default review cutoff is the top 5% of the population by score
(`review_population_pct` in config), or all entries above the severity
floor, whichever produces the larger review set.

## Reading the Benford's Law rows specifically

Benford's Law expects the leading digit of naturally occurring transaction
amounts to follow a logarithmic distribution (digit "1" appears ~30% of the
time, "9" appears ~4.6% of the time) — **not** a uniform ~11% each. The
chi-square test compares your population's actual digit frequencies against
that expected curve:

- **p ≥ threshold** → no statistically significant difference from the
  expected curve → the population "conforms" → no flag.
- **p < threshold** → the observed distribution is unlikely to have arisen
  by chance under Benford's expected curve → the population "deviates" →
  flagged for follow-up (this is a population/segment-level signal, not
  proof of any specific entry being wrong).

This test is statistically meaningless below the configured minimum
population (300 population-wide, 20 per segment) and is automatically
suppressed below those sizes — see `src/audit_suite/je_testing/rules/r01_r02_benford.py` for the
full reasoning, including why a narrow-banded subset (e.g. fixed monthly
rent) is also excluded regardless of size.

## Common false-positive drivers (quick list)

| Rule | Typically false-flags on |
|---|---|
| R01/R02 | Naturally round client pricing by design; small populations |
| R03 | Legitimate intercompany funding, standard accruals |
| R04 | Shift work, month-end close teams, global time zones, misclassified batch jobs |
| R05 | Normal close-process adjusting entries |
| R06 | New account structure, new business line, chart-of-accounts restructuring |
| R07 | Small-client environments with a documented, risk-assessed lack of segregation |
| R08 | Stale or inaccurate client approval-limit tables |
| R09 | Legitimate correcting entries (very common — expect noise here alone) |
| R10 | System-generated entries with templated descriptions by design |
| R11 | Role changes, temporary coverage during staff turnover |
| R12 | Legitimate manual corrections to an otherwise automated sub-ledger |

See `docs/je_testing/Skill-Workflow-Spec.md` Section 6 for the full narrative
discussion behind each of these, and Section 9 for the two architectural
gaps (R06 and R11a baselines) noted in `README.md`'s Known Limitations.
