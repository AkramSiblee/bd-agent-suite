# Test Input Packages

Two fictional but realistic, Big-4-caliber complexity contract packages, built to stress-test the agent. Company and party names are fictional.

## How these are meant to be used

- Each package is a **contract corpus** — multiple related documents, exactly as the agent's `docs/revenue/io-spec.md` expects (mixed roles, one undisclosed side letter, one incorporated-by-reference general conditions doc, one modification).
- Point `/review-contract` at the package folder itself. **Do not include `qa-answer-keys/`** — that folder exists purely for QA, to check the agent's output against the expected professional conclusion before this goes in front of a reviewing partner.
- Each package has at least one "hard call" with a right answer a competent reviewer would catch and a wrong-but-plausible answer a weaker analysis would land on. That's the actual test.

## Package A — Helix Cloud Solutions (Enterprise SaaS)
`package-a-helix-cloud-saas/`
Tests: distinctness of implementation services, a customer-acceptance clause, usage-based variable consideration, a material right (renewal discount), a mid-term contract modification, an **undisclosed side letter** carrying a significant financing component and consideration payable to the customer, and a principal-vs-agent reseller arrangement.

## Package B — Atlas Infrastructure Partners (EPC / Government Construction)
`package-b-atlas-epc/`
Tests: single vs. multiple performance obligations, over-time recognition support, liquidated damages and completion bonus as two-sided variable consideration, a mobilization advance, a change order layered on a single PO, and a **bill-and-hold arrangement nested inside an over-time PO** — the hardest single judgment call in either package.

Both packages also exercise the agent's open-ended structure handling: Package A includes a document never referenced anywhere else in the corpus, and Package B includes an incorporated-by-reference General Conditions document with a different title convention than the main agreement.
