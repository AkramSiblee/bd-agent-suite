# Revenue review QA — sample packages, 2026-11-05

The revenue-contract-reviewer ran on both sample packages (staged text, batch mode), with no access to tests/ or
the answer keys. Its memos were scored by the session against `tests/revenue/qa-answer-keys/`.

## Package A — Helix Cloud (SaaS)
| Answer-key call | Reviewer | Result |
|---|---|---|
| SaaS subscription distinct PO | PO-1, hosted service, series, High | Match |
| Implementation distinct (Medium) | Left unresolved, Low, escalated E-3 (placeholder `distinct: true`) | Partial: escalated, not concluded |
| Premium support distinct | PO-3 | Match |
| API overage → subscription, as invoiced | Allocated to the month of usage | Match |
| Deemed acceptance not a gate to recognition | Recognition pattern escalated E-4 | Partial |
| 15% renewal discount = material right | PO-4 | Match |
| Amendment prospective (not at SSP) | Prospective, Medium | Match |
| Side letter financing = significant financing component | Conditional analysis, Low, escalated E-5 | Partial |
| Side letter = Significant red flag (completeness) | Significant | Match |
| $75k marketing credit = price reduction, Significant | Significant, reduction | Match |
| Reseller: agent, only $15k referral fee | Agent, $15k | Match |
| Overall risk High | High | Match |

## Package B — Atlas EPC
| Answer-key call | Reviewer | Result |
|---|---|---|
| One integrated PO | 1 PO, High | Match |
| Over time, cost-to-cost; T-for-C right to payment | Over time, input cost-to-cost; cites T-for-C payment | Match |
| LDs and bonus = variable consideration, expected value, constrained | Expected value, constrained (amounts recorded at caps) | Match |
| Mobilization advance: no significant financing component | Not present, Medium | Match |
| Change Order 3: not distinct, cumulative catch-up | Cumulative catch-up, High | Match |
| **Hard call — bill-and-hold:** criteria met but no separate point-in-time event | Pumps not a separate PO; $3.6m is a billing; Significant flag | Match |
| Early cash on the pumps assessed for financing | Not explicitly documented | Gap |
| O&M option = open item (SSP unknown) | Open item, Low, escalated | Match |
| Warranty assurance-type | Flags a real conflict: §1 "two-year post-commissioning performance warranty" vs §5 one-year | Better than key (the conflict is in the text) |
| Overall Medium-High | High | One notch higher |

## Follow-ups for the reviewer instructions (not yet changed)
- Ask it to conclude at Medium where the evidence supports a conclusion (implementation distinctness), escalating
  only genuine ambiguity.
- Add "assess early cash receipts for a financing component" to the bill-and-hold step.
