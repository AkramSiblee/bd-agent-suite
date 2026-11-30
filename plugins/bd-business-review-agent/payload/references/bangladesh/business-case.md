# Business case: research sources and drafting rules (Bangladesh)

Used by the `advisory-business-case` skill. The business case tells the story behind a verified capex appraisal:
- why this project;
- why now;
- why this market;
- why us;
- what else was considered;
- what it returns;
- what could go wrong;
- what we ask.

## Where market evidence comes from

| Need | First places to look | Notes |
|---|---|---|
| Production, consumption, prices, CPI | Bangladesh Bureau of Statistics (bbs.gov.bd): Statistical Yearbook, Survey of Manufacturing Industries, CPI | official |
| Exports by product and market | Export Promotion Bureau (epb.gov.bd) annual export statistics | official |
| Imports of raw materials / machinery | Bangladesh Bank import payments; NBR customs data; Bangladesh Trade and Tariff Commission sector studies | official; BTTC studies cover sectors such as plastics, steel and paper |
| Sector policy, incentives, targets | Ministry of Industries policies (e.g. Plastic Industry Development Policy 2023), BIDA sector pages, BEZA | targets are not forecasts: say so |
| Industry size and structure | trade associations (BPGMEA plastics, BGMEA / BKMEA garments, BAPI pharmaceuticals, BSMA steel), their published figures as quoted in reputable press | attribute the figure to the association |
| Development context | World Bank (Bangladesh Development Update, sector reports), ADB, UN agencies | official |
| Competitors | listed companies' annual reports (DSE / CSE), press, the client's own survey | the client's survey is a `client` source |
| Customers, orders, utilisation | the client's records, letters of intent, contracts | the strongest evidence for an expansion |

Some sites block automated access or serve their PDFs badly (BIDA, IDLC research). When that happens, say what could
not be read and use another source; never cite what you could not read.

## Drafting rules

1. **Lead with the decision.** The executive summary states the ask, the return against the hurdle, the cover, and
   the main risk with its condition.
2. **One figure, one origin.**
   - Financial figures are `{{tokens}}` from the verified model.
   - Market figures carry `[S#]`.
   - Client facts are cited to a `client` source.
   - The checker rejects anything else.
3. **Show the range when sources disagree.** For example, Bangladesh plastics growth is reported anywhere from about
   4.5% to 20% a year, depending on source and definition. Never choose the convenient number.
4. **Separate targets from forecasts.** "The policy aims for X by 2028" is not "the market will be X".
5. **Make the model independent of weak data.** If product-level market data is missing, size volumes from capacity
   and customer evidence, and say so.
6. **Put the weaknesses in the summary.** A tight DSCR breakeven or a negative Downside NPV is stated, with the
   condition that addresses it.
7. **Write for each audience.**
   - The bank: repayment, security, sponsors' commitment.
   - The board: strategic fit, options, value.
   - Investors: growth, right to win, equity return, management.
8. **Use plain English.** Short sentences, a key message per section, no unexplained jargon, and the currency, period
   and basis stated on every document.
9. **Keep it a draft until confirmed.** Every section is confirmed by the client before the documents read "Final".

## Sample

`developer/test-cases/business-case/narrative_sample.json` is the Padma Polymer PET line (an expansion), researched on
22 Nov 2026. Its sources are:
- World Bank 2021: urban per-capita plastic consumption of 3.0 kg (2005) and 9.0 kg (2020), and 977,000 tons consumed
  in 2020;
- Daily Star 2023: a market of about $4 bn (BPGMEA), 83.4% supplied locally, and the policy target of $10 bn by 2028;
- TBS 2021: BIDA's count of 5,030 factories, 98% of them SMEs;
- BUET / RUET IEOM 2024: about 100,000 tons a year of PET bottle raw material imported (citing BTTC);
- sample client data.

No reliable public figure for PET preform demand was found. The sample says so, and its volumes rest on capacity and
customers.
