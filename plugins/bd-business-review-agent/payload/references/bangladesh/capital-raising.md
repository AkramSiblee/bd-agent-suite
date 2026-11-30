# Capital-raising documents (scripts/capital/)

One engine, four document families. Built in this order: **bank loan** (done), private equity, bond, public issue
(full draft prospectus). English only.

## How it works

| Piece | File | What it does |
|---|---|---|
| Deal facts | `scripts/capital/deal_facts.py` | One Excel input per engagement (`--make-template`): company, shareholders, directors, management, security, existing debt, customers / suppliers, legal matters, approvals, advisers, bank and environment facts, and one offer sheet per instrument. Every answer has a "Source / evidence" column. |
| Fact base | `scripts/capital/factbase.py` | Every number a document prints goes through it: verified-model tokens, derived figures and deal facts. It keeps the figure register (key, text as printed, source). |
| Design | `scripts/capital/design.py` | `CapitalDoc` (on `docx_pro.ProDoc`): cover, contents, confidential header, numbered checklist sections, highlights panel, term-sheet table, risk matrix, disclaimers, sign-off, figure-register annex. |
| QA | `scripts/capital/qa.py` | Runs on every document: model verified; narrative checker; required sections (`config/capital-docs.json`); **every number traced** to the register, the checked narrative or the deal facts; route open (`scripts/fundraise/routes.py` hand-off); deal facts complete and evidenced; disclaimers, sign-off and attribution stamp. FAIL blocks release. |
| Checklists | `config/capital-docs.json` | Families, documents, required sections and the rule behind each section; disclaimer keys. |
| Disclaimers | `config/firm-profile.json` | `capital_general`, `credit_memo`, `bond_im`, `pe_cim`, `ipo_draft` (DRAFT until the quality-control partner approves them). |

## Bank loan (family 1)

```
python scripts/capital/deal_facts.py --make-template <client>/Input/Deal_Facts.xlsx      # fill it in
python scripts/capital/bank_loan.py <engagement root> --facts <Deal_Facts.xlsx> [--routes <fundraising_routes.json>]
```

Needs a capex appraisal that passed `verify_appraisal.py` (it refuses otherwise) and, for the story, the business-case
narrative (`_work/business_case_narrative.json`). Output in `<engagement>/7_Capital/`:
- **Credit Memorandum and Loan Application** (Word + PDF), 13 sections: transaction summary; credit strengths;
  borrower (profile, shareholders, board, management, existing debt and CIB); project; market; project cost and means
  of finance; financials; repayment capacity, DSCR and sensitivity; security and collateral cover (forced sale value);
  Bangladesh Bank and environmental checks (`bank_project_proposal.run_checks`: single-borrower limits, DSCR, equity
  share, ESRM / DoE, audited years); risks; term sheet; figure-register annex.
- **Indicative Term Sheet** (Word + PDF).
- **Credit Committee Presentation** (PowerPoint + PDF), 9 slides.
- A QA workbook per document; `_handoff/capital_bank_loan.json`; `_work/capital_bank_loan_figures.json`.

Rules built into the text:
- A strength is claimed only when the figures support it: if the Downside case does not cover debt service, the memo
  says so in "What the bank must weigh" instead of listing downside resilience.
- Narrative section references ("see section 11") are removed, because the memo's numbering differs.
- Facts left blank print "to be confirmed" and appear as QA REVIEW items; client tables without evidence too.

Test: `developer/test-cases/capital-raising/check_case.py` (sample facts: `make_facts.py`, Padma Polymer Ltd).

## Private equity (family 2)

```
python scripts/capital/private_equity.py <engagement root> --facts <Deal_Facts.xlsx> [--no-pdf]
```

Needs a 5-year model that passed `verify_model.py` (freshness enforced) and the equity story
`_work/capital_equity_narrative.json` (sections teaser, exec_summary, thesis, business, operations, market, strategy,
management, esg, projections, valuation, transaction, process, mdna; risks; sources). The agent drafts it from the
interview and the research; every figure is a model token (`{{rev_fy5}}`) or cited (`[S#]`); `FactBase.check_narrative`
enforces this. Output: anonymous **Teaser** (codename from `Offer_PE.codename`; QA fails if the company is named),
**Confidential Information Memorandum** (16 sections incl. assumption register, valuation as supporting analysis only,
regulatory route table), **Indicative Term Sheet** (pre / post-money, implied stake, standard investor rights) and the
**Investor Presentation** (10 slides).

## Bond / sukuk (family 3)

```
python scripts/capex/financing.py <engagement root> ...          # first: the bond option and its debt service
python scripts/capital/bond.py <engagement root> --facts <Deal_Facts.xlsx> [--option "<option name>"] [--no-pdf]
```

Uses the financing-options hand-off (first eligible non-bank option unless `--option`), `Offer_Bond` facts and
`config/bsec-debt-rules.json`. Output: **Information Memorandum** in the order of Schedule B of the BSEC (Debt
Securities) Rules 2021 (offer summary; the 13 Schedule B 2(3) risk headings each with management's view, marked "to be
provided by the issuer" where the business case is silent; use of proceeds; features; debt service and cover; rights and
obligations; the issuer; the project; rating, trustee and security; investor tax under ITA 2023 s.106; subscription;
figure annex), **Indicative Term Sheet** and the **Investor Presentation** (7 slides). The headline is the bond's own
(the business case speaks of the bank's term loan). If the public-issue route is not open (private limited company, no
BSEC panel auditor) the IM says so.

## Public issue (family 4)

```
python scripts/capital/public_issue.py <engagement root> --facts <Deal_Facts.xlsx> [--no-pdf]
```

Same inputs as private equity plus `Offer_IPO` and the tables Capital_History, Related_Parties, Property,
Exec_Compensation, Material_Contracts. Output:
- **IPO Readiness Assessment**: verdict per board (main board fixed price / book building, SME platform QIO), every
  eligibility test with PASS / FAIL / MISSING / CONFIRM, gaps with actions (incl. the paid-up capital gap against
  retained earnings in the plan, panel auditor, independent directors), timetable. Post-listing rules (margin financing,
  exchange category) are not listed as pre-IPO gaps.
- **Draft Prospectus**: WORKING DRAFT in the order of the 33 items of Annexure-H of the BSEC (Public Offer of Equity
  Securities) Rules 2025, filled from verified figures and evidenced facts; everything the issuer, issue manager or
  auditor must supply is marked "[To be completed ...]" with what the item requires. Projections are labelled as such;
  audited figures must replace them before filing.
- **Roadshow Presentation** (7 slides, draft).
When no board is open the route check is REVIEW (not FAIL), because the readiness assessment documents the gaps.

Test (families 2-4): `developer/test-cases/capital-raising/check_families.py` (Padma for the bond; Karnaphuli
Precision Components Ltd., `make_facts_karnaphuli.py` and `equity_narrative_karnaphuli.json`, for PE and the IPO).
