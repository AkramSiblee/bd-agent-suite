# Blind QA run: External Confirmations (Meridian sample), 2026-11-05

A fresh reviewer agent ran module 04 on a clean copy of the sample engagement. It was not allowed to read tests/,
sample_engagement/, answer keys or git history. It compared the outputs with what a competent senior would expect
from the input workbook and Response Log alone, then tried to break the module's non-negotiables with 9 adversarial
variants and one non-sample (Australian) client built from templates/04_Confirmations/.

## Held up
- Draft-only: no send path.
- Negative AR confirmations were never chased in any variant.
- The Tier 0 sender check caught every trick tried: look-alike domain, gmail, typosquat, subdomain trick, blank
  sender, client-domain forward. Held balances never reached reconciliation.
- Missing required fields block drafting.
- FX translation fails closed when a rate is missing.
- No conclusion wording appears in the outputs.

## Findings and disposition (regressions: test_blind_run_fixes.py)
| # | Sev | Finding | Fix |
|---|---|---|---|
| 1 | High | Related-party cross-check was exact-name only; legal matters were not checked | `matching.related_party_match`; legal descriptions scanned |
| 2 | High | Prior Year Exceptions tab was loaded but never used | `prior_year_followups`; open items are Tier 1 and EQCR call-outs |
| 3 | High | Letters had no auditor reply address and were signed by the partner although written in the client's name | Reply details plus client signatory; 4 new Engagement Setup fields |
| 4 | High | A phone reply, and a platform reply with no evidence, showed as Clean | Written-reply rule (Tier 1, balance not used) |
| 5 | High | A negative reply with a different balance showed as Clean | Treated as a disagreement |
| 6 | Med-High | Translations cited the blanket setup text, not each rate's own source | Per-rate source; a rate without a source is not used |
| 7 | Med-High | A population vs GL currency mismatch was not detected | Tier 1, letter blocked; currency upper-cased |
| 8 | Med-High | Dispatch date defaulted to the run date on every run, so nothing was ever chased | Remembered per engagement; `dispatch_date` in suite.yaml; sample set to 2025-12-15 |
| 9 | Med | Legal letters were thin: ABA cited everywhere, no evaluation request, raw amounts, bring-down dated at the original date, blank assessment rendered as "Unable to estimate" | Rewritten; policy by framework; unasserted paragraph for US only; amounts formatted; bring-down dated at the cutoff; visible placeholders |
| 10 | Med | Bank wording: "No reply to us directly satisfies…", "Dear Sirs", Audit Practices Board, "enclosed envelope"; LOC read as letters of credit; guarantee direction | Fixed. A blank Expanded paragraph keeps its visible placeholder (a Tier 2 flag by design) |
| 11 | Med | A request with no form for its jurisdiction appeared only on the console | Tier 1 in the Exception Schedule, in plain language |
| 12 | Med | Request differed from GL but the tracker said Clean | Exception status |
| 13 | Med | An unsolicited reply was only Tier 2 | Tier 0 (possible unrecorded account) |
| 14 | Med | Template file name differed from suite.yaml; no dropdowns; FY2024 header; Record Reference format unexplained | Input found under any name; dropdowns; generic header; note in the Response Log |
| 15 | Low | Python tuples in blocking messages | Fixed. The response-rate formula is formatted as % (it only looked raw when read without recalculation) |

## Not built (judgement items, reported to the user)
- One legal letter per law firm instead of one per matter.
- Holidays in business-day counts.
- Flagging a confirmation address at a related party's own mailbox (e.g. the owner's personal address).
- Rollforward-vouching prompts for large movements.
- Platform-managed banks still get an email draft.
