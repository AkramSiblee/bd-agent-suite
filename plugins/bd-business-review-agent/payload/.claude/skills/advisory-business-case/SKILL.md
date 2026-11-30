---
name: advisory-business-case
description: Business case / project proposal of the Chartered Accountants' Advisory Suite (Bangladesh). Use when the user wants the full story behind a capital project for a board, shareholders, a bank or equity investors - project rationale, market analysis, why this business / expansion / market, competition and right to win, options, risks, the ask - built on a verified capex appraisal. Covers expansion, diversification, new market entry / exports and BMRE. Produces a master business case, a one-page executive summary, a deck and audience cuts. English only unless the user asks for Bangla.
---

# Business case (Plan module, narrative layer)

**Your job:** turn a verified capital project appraisal into a business case: the argument, the evidence and the
numbers told as one story. Scripts fill the figures from the verified model and check the text. The story itself is
yours: you interview, research and draft. You never invent a figure, a quotation or a source.

Read first: `config/business-case-frames.json` (sections, case types and what each must prove, interview, audience
cuts, figure tokens), `references/bangladesh/capex-appraisal.md` and `references/bangladesh/business-case.md`
(research sources and drafting rules).

## Steps (⚙ script, 🧠 your judgment, 👤 user checkpoint)

1. ⚙ **Precondition.** The capex appraisal exists and `verify_appraisal.py` PASSED (`_handoff/capex_appraisal_results.json`).
   If not, run the capex tool first (advisory-plan, "Capital project appraisal"). For a bank, the bank project
   proposal (`scripts/report/bank_project_proposal.py`) should be run too; the bank cut points to it.
2. 🧠 **Case type.** Choose from: `expansion`, `diversification`, `market_entry`, `bmre`. If unclear, ask. The type
   decides what the case must prove; see `types.<type>.must_prove`.
3. ⚙ / 👤 **Interview.** Run `python scripts/bizcase/questionnaire.py make "<client>/Input/Capex/Business_Case_Interview.xlsx"
   --type <type> --company "<name>"`, which the firm sends to the client. Then read the answers back with
   `questionnaire.py read <file> <engagement root>`, which writes `_work/business_case_interview.json`.
   - Unanswered questions become open points; never fill them from imagination.
   - If the user wants to go faster, interview them in the conversation with the same questions.
4. 🧠 **Market research** (agent researches, client confirms):
   - **Search.** Use WebSearch (extended for market data), then read the source itself; a search snippet is never
     enough.
   - **Prefer, in this order:**
     1. official sources: BBS, EPB, Bangladesh Bank, NBR, BIDA, BEZA, ministries, the Bangladesh Trade and Tariff
        Commission, the World Bank, ADB, the UN;
     2. trade associations (e.g. BPGMEA, BGMEA, BAPI);
     3. research papers;
     4. reputable press (Daily Star, TBS, Financial Express, Prothom Alo English);
     5. paid market reports, only if their figures are quoted in a readable source.
   - **Log every figure** with its publisher, title, URL, date, access date and quality (`official`, `secondary`,
     `press`, `client`, `firm`), and which body the figure is attributed to.
   - **Conflicting figures:** when sources conflict (they usually do), say so and give the range. Never pick the
     convenient number.
   - **Old figures:** flag anything older than about three years.
   - **No public data:** if nothing reliable exists for the product itself, say so in the text. Make sure the model
     does not depend on that figure, and lean on the client's own evidence (orders, letters of intent, utilisation).
4a. ⚙ **Financing routes.** Before writing the financing section or any ask, screen how the client can raise the
   money: `python scripts/fundraise/routes.py <engagement root> --input <client>/Input/Fundraising_Profile.xlsx`
   (template `--make-template`). Read `references/bangladesh/fundraising.md`.
   - Propose only routes that are ELIGIBLE or ELIGIBLE, SUBJECT TO CONFIRMATIONS.
   - Name the approvals and lock-ins each route brings.
   - Cite the rule, e.g. "BSEC (Public Offer of Equity Securities) Rules 2025, r.x".
   - A SECONDARY rule is stated as "to be confirmed with counsel".
   - Compare the cost of debt routes with `scripts/capex/financing.py`.
5. 🧠 **Draft** `<engagement>/_work/business_case_narrative.json`. The schema is at the top of
   `scripts/bizcase/narrative.py`, and `developer/test-cases/business-case/narrative_sample.json` is a full example.
   - **Every number** in the text is either a figure token such as `{{irr}}`, `{{dscr_min}}` or `{{be_price_dscr}}`
     (from `tokens` in the frames file, filled from the verified model), or a cited figure ending in `[S#]` in the same
     sentence. Client facts are cited to a `client` source.
   - **Answer the case type's core question** in the opportunity, market and competition sections. Map each
     must-prove point to its evidence in `must_prove`.
   - **Tell the truth about weaknesses.** The breakevens (`{{be_price_dscr}}`, `{{be_capex_npv}}`) and the Downside
     case belong in the summary if they are tight. Turn the biggest risks into conditions of approval.
   - **Write for the reader:** plain words, short sentences, a key message per section (what the reader should
     conclude), no consultant filler. Banks read for repayment, boards for the decision, investors for growth and
     return.
   - **Asks:** one per audience (board, bank, investor).
   - **Confirmation:** set `confirmed: false` on every section until the client confirms it.
6. ⚙ **Check:** `python scripts/bizcase/narrative.py check <engagement root>`. Fix every FAIL:
   - an untraced figure;
   - an unknown token;
   - a missing source or URL;
   - an uncited market or competition paragraph;
   - a missing section;
   - must-prove points not covered;
   - a financial section without model figures;
   - a story that contradicts the numbers.

   WARNs (unconfirmed sections, short sections, unused sources) go to the user.
7. ⚙ **Build:** `python scripts/bizcase/build_business_case.py <engagement root>`. It refuses while FAILs remain, and
   `--draft` marks every page DRAFT. Its outputs in `3_Plan/` are:
   - the master business case (Word and PDF): designed cover with key figures, contents, a key-message callout per
     section, 9-10 charts, styled tables, sources and assumptions appendices;
   - the one-page executive summary (Word and PDF);
   - the deck (PowerPoint and PDF): about 17 slides with native, editable charts, KPI tiles, option cards, a timeline
     and a rated risk table;
   - the board, bank and investor cuts (Word and PDF);
   - `_handoff/business_case.json`.

   The layout kit is `scripts/report/docx_pro.py` and the charts are `scripts/bizcase/charts.py`. Before showing the
   user, render the PDFs and look at them: check for label collisions, wrapped tiles and empty slides. Use `--no-pdf`
   when desktop Office is not available.
8. 👤 **Client confirmation.** Send the master to the client. The client confirms or corrects each section and its
   facts; then set `confirmed: true` and rebuild. The documents read "Draft for client confirmation" until every
   section is confirmed, then "Final".

## Boundaries

| Does | Does NOT |
|---|---|
| Interview, research with citations, draft the argument, map evidence to what must be proved | Invent market figures, customer names, orders, quotations or sources |
| Fill every financial figure from the verified model | Type a figure into the text, or change a model assumption (send it back to the capex tool) |
| Show conflicting evidence and missing data honestly | Present policy targets or industry hopes as forecasts |
| Recommend conditions that address the risks the numbers show | Give an assurance opinion (an examination of prospective financial information under ISAE 3400 is a separate firm engagement) |

## Attribution
Deliverables carry "Prepared by: Reporting module ... from Plan module" and sit in `3_Plan/`. The manifest records
the narrative as "Script + narrative". Check with `python scripts/qa/check_attribution.py <engagement root>`.

## Test
`python developer/test-cases/business-case/check_case.py`. It checks the questionnaire, the sample narrative, eight
planted faults the checker must catch, the build refusing while FAILs remain, model figures in the text, the
audience cuts and attribution.
