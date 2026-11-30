---
name: advisory-market-research
description: Deep market and sector research for the Chartered Accountants' Advisory Suite (Bangladesh). Use when the user wants research on a market, sector or segment - size and growth, market share of companies, competitive landscape, value chain, demand drivers, prospects, challenges, opportunities, government rules and regulations, incentives - for a client, a business case, a bank or an investor. Every finding is sourced, graded High / Medium / Low, conflicts and gaps are reported; output is a professional Word / PDF research report and a hand-off the business case can use. English only unless the user asks for Bangla.
---

# Market and sector research (Plan module, research tool)

**Your job:** answer a research question about a market with evidence a banker, investor or board would accept.
You search, read the sources themselves, record each finding with its sources and an honest confidence grade, and
say what you could not find. Scripts check the discipline and build the report. You never invent a figure, a market
share or a source. When sources disagree, you show the disagreement.

Read first: `config/research-frames.json` (dimensions, source qualities, confidence rules, Bangladesh source
hierarchy) and the schema at the top of `scripts/research/research.py`.
`developer/test-cases/market-research/research_cement.json` is a complete example (Bangladesh cement, researched on
23 Nov 2026).

## Steps

1. 👤 **Scope.** Agree three things with the user:
   - the question: what decision the research serves;
   - the sector definition: products, HS / BSIC codes, and whether exports are in;
   - the geography and period.

   Narrow scopes give better answers. "PET preforms for beverages" beats "plastics".
1a. ⚙ **Start from the knowledge base.**
   - Run `python scripts/research/kb.py status`. If the industry is in `knowledge/industries/<id>.json` (registry:
     `config/industries.json`), run `kb.py seed <id> <engagement root> --question "..."`. This starts the research
     file from the verified baseline. Findings past their review date come in as LOW and are flagged STALE:
     re-verify them.
   - The industry's `source_map` says where the evidence lives and which sites refuse automated access.
   - If the industry is not in the registry, start empty and add it to the registry when done.
2. 🧠 **Plan the research.** Work through every dimension in `research-frames.json`:
   - size;
   - segments;
   - share;
   - value chain;
   - demand;
   - prospects;
   - challenges;
   - opportunities;
   - regulation;
   - incentives.

   For each, list the likely sources from the Bangladesh hierarchy:
   - BBS, EPB, Bangladesh Bank, NBR, BTTC, ministries / BIDA / BEZA;
   - laws on bdlaws.minlaw.gov.bd and dpp.gov.bd;
   - DSE / CSE annual reports for market share;
   - rating agencies, associations, press, and multilaterals.
3. 🧠 **Search wide, then read deep.**
   - **Search:** run WebSearch queries in parallel, using "extended" mode for market data, in English and Bangla.
   - **Read:** read every source you will cite.
     - Web pages: through the web-fetch agent.
     - PDFs: if the agent cannot read them, copy the saved file (or `curl` it) into an isolated scratch folder and
       extract it with pdfplumber under `python -I`.
     - Bangla gazettes (SutonnyMJ or CID fonts): render the pages to images and read them.
   - **Never cite a search snippet** or a source you could not open; put it under `gaps` instead.
   - **Market share:** use listed companies' annual reports (sales volume, revenue, capacity, the company's own
     market-share estimate) against an industry total from an official source or the association. Unlisted leaders
     rarely publish volumes, so say so.
   - **Laws and incentives:** read the legal text (Act section, SRO, circular). Check the consolidated text on
     bdlaws for later amendments: a later ordinance or Finance Act can change a rate that a guide still shows.
4. 🧠 **Record** `<engagement>/_work/market_research.json`.
   - **Each finding** is one claim, with:
     - its `subject` (what the figure measures);
     - value, unit and year;
     - the source ids;
     - the confidence grade;
     - a note (definition, method, your own arithmetic marked).
   - **Grading:**
     - HIGH needs two independent publishers, one of them official or a company filing. A source that only repeats
       another is marked `quoted_from` and does not count.
     - MEDIUM needs one official / filing / association source, or two independent sources.
     - Everything else is LOW.
   - **Market-share tables:** one metric and one year per table, with an "Others" row.
   - **Conflicts:** record every conflict and why the sources differ (definition, period, plants vs companies). Record
     every gap.
   - **Prospects, challenges and opportunities** each cite the findings they rest on.
   - **Summary:** five to eight sentences a reader must know.
5. ⚙ **Check:** `python scripts/research/research.py check <engagement root>`. Fix every FAIL. Report WARNs to the
   user, such as stale figures and regulations not read from an official text.
6. ⚙ **Build:** `python scripts/research/build_report.py <engagement root>`. It writes:
   - the Word and PDF report: cover, summary, scope and confidence chart, a section per dimension with charts and
     findings tables, regulations and incentives, prospects / challenges / opportunities, conflicts and gaps, and the
     sources appendix;
   - `_handoff/market_research.json`.

   Render the PDF and look at it before showing the user.
7. 👤 **Report.**
   - Lead with the answer to the question and its confidence.
   - Name the biggest gaps and how to close them, for example the client's own sales data, a paid report, or an
     association request.
7a. ⚙ **Feed the knowledge base.**
    - Run `python scripts/research/kb.py absorb <engagement root> <id>`. It only accepts checked research. Newer
      evidence replaces older on the same subject and year, and new sources are added.
    - Update the industry's `source_map` with what you learned about where data lives.
    - The next engagement in that industry then starts further ahead.
8. **Business case.** The research hand-off feeds the business case: reuse its sources (S#) in
   `business_case_narrative.json` and its graded findings in the market and competition sections.

## Boundaries

| Does | Does NOT |
|---|---|
| Desk research from published sources, read in full, graded and dated | Invent figures, shares, competitors or quotes; cite snippets or unread sources |
| Show conflicting figures and explain why they differ | Average conflicting figures or pick the convenient one |
| Present policy targets as targets | Present targets, hopes or lobbying positions as forecasts |
| State gaps and how to close them | Hide a gap behind a vague sentence |

## Test
`python developer/test-cases/market-research/check_case.py`. It runs the real cement research, plants eleven faults
the checker must catch, checks that the report refuses while FAILs remain, and checks the report contents, the PDF
and attribution.
