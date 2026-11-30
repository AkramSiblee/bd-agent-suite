# Lease Contract Abstraction Agent — Input Package

Comprehensive test population for the workflow defined in `workflow-skill.md` / `io-spec.md`.
This is the package an engagement team would hand the agent — not the agent's output.

## Contents

- `contracts/` — 26 contract, amendment, and notice PDFs (25 with a text layer; one rendered as a
  scanned image with no text layer, to exercise the OCR path)
- `Lease_Input_Package_Ancillary_Data.xlsx` — everything that isn't inside a contract PDF:
  entity/group profile, the full contract population listing (with amendment linkage and
  related-party/sale-leaseback/sublease flags), the discount-rate hierarchy inputs (IBR table,
  risk-free rate curve, implicit-rate notes), FX period-end rates, standalone-selling-price data
  for component allocation, the related-party register, the portfolio grouping criteria and
  sample, the materiality/sampling inputs, and the client-prepared lease schedule for the
  Auditor Comparison step (Step 10 — hold this back until the independent abstraction is done)

## Population coverage

26 contracts/documents spanning: standalone real-estate and equipment leases; a modification vs.
separate-contract pair; a duplicate upload; an orphaned, unlinked amendment; a matched pair of
embedded-lease candidates with opposite expected conclusions; a sale-leaseback pair (one
qualifying as a sale, one not); a head lease with a sublease; a related-party lease; a
multi-asset master lease with staggered delivery; a 5-lease portfolio-approach group (2 supplied
in full, 3 as summary only); two contracts bundling lease and non-lease components (one with SSP
data, one without); a foreign-currency lease with a residual value guarantee; a lease with a
determinable implicit rate; a nonpublic-entity risk-free-rate election; a short-term candidate; a
low-value candidate; and a flagship lease with an ambiguous renewal clause plus a follow-on
subsequent-event memo relevant to the renewal conclusion.

Run the population through the workflow independently — Steps 1–9 — before opening the
Client-Prepared Schedule tab for Step 10.
