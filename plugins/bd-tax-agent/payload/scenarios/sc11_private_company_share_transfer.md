# Scenario 11: Share transfer in a private company (change of ownership)

**Facts.** A resident individual (Shareholder A) sells 40% of the shares of a private limited company to a resident individual (Buyer B) on 15 Dec 2026, in income year 2026-27 (assessment year 2027-28):
- consideration BDT 5,000,000;
- fair market value of the shares at transfer BDT 6,000,000 (NAV-based);
- Shareholder A's cost BDT 1,000,000;
- Shareholder A also resigns as director and Buyer B is appointed.

**Figures (`calc_company_law.share_transfer_costs`, run 2026-11-11).**
| Item | Held > 5 years (7) | Held ≤ 5 years (3) |
|---|---|---|
| Transfer price used (higher of consideration and FMV, ITA s.58) | 6,000,000.00 | 6,000,000.00 |
| Capital gain | 5,000,000.00 | 5,000,000.00 |
| Capital gains tax | 750,000.00 (15%, separate rate) | gain added to total income (slab rates) |
| Stamp duty on the transfer instrument (1.5% of consideration) | 75,000.00 | 75,000.00 |

**Company-law steps and dates (`calc_company_law.filing_deadline`).**
| Step | Law | Deadline for a transfer and board change on 15 Dec 2026 |
|---|---|---|
| Articles: pre-emption offer to other members and board approval | articles; s.38(7) | before execution |
| Stamped instrument (Form 117) executed by both parties, with the share certificate | s.38(3) | – |
| RJSC package: list of directors, annual capital return, instrument and affidavit; A re-signs in person at RJSC (or the embassy attests if A is abroad) | s.38(3A) | – |
| Register the transfer; new certificate for B | s.34, s.158 | certificate within 90 days of registration |
| Buyer B's director consent (Form IX) | s.93(2) | 14 Jan 2027 |
| Director change particulars (Form XII) | s.115(2) | 29 Dec 2026 (14 days; RJSC page says 15) |
| Transfers shown in the next annual return (Schedule X) | s.36(2)(b) | 21 days after the 2027 AGM |
| PSR for B as a new director | ITA s.264 | at appointment |

**Variant – non-resident buyer.** Bangladesh Bank FEID Circular 01/2026 applies. The deal value is BDT 5,000,000, below BDT 1 crore, so no independent valuation is needed; the parties sign a price-justification statement instead. The price must still be fair value. Under FEID 01 the non-resident pays capital gains tax and stamp duty, and the company may not pay them. A tax clearance certificate and the NBR tax computation go with the AD bank or Bangladesh Bank application. If the **seller** is the non-resident, ITA s.119(4) bars registration of the transfer until the capital gains tax is paid `[V]`.

**Takeaways.**
- The tax is charged on the higher of the consideration and FMV, so a price BDT 1,000,000 below FMV does not reduce the gain.
- Stamp duty is charged on the consideration (`calc_land.stamp_duty("share_transfer")`). Whether RJSC asks for stamp duty on FMV when the price is lower is not stated `[verify]`.
- Holding more than 5 years caps the gain at a flat 15%.
- Section references: `domains/company_law_ownership_change.md`, `domains/capital_gains.md`, `domains/forex_fdi_repatriation.md`.
