# Retail / e-commerce pack (v1.0)

**Owner:** ③ Plan module. **Used for:** online retailers, multi-store retailers and hybrids, in budgets,
rolling forecasts, lender packages and business cases. Valuation defaults and the go / no-go scorecard: `valuation.json` (Value module).

## How the business model works

```
Online:  sessions × seasonality × conversion = orders
         orders × average order value = gross online sales;  less returns  = online net revenue
Stores:  stores open × sales per store × seasonality                        = store net revenue
Cost of sales = product cost (% of net revenue) + fulfilment per order + payment fees (% of gross online)
Operating costs = marketing (% revenue) + payroll (store FTE + head office) + rent + platform fees + other G&A
Capex = new-store fit-out (each increase in store count) + maintenance (% revenue) + IT
```

The engine adds working capital, debt, Bangladesh tax (regular tax vs turnover tax, WPPF) and the three statements (`scripts/plan/projection_engine.py`).

## The drivers that move the answer most

In order of typical impact (the engine's sensitivity tab confirms it for each client):
1. **Product cost %.** Supplier prices, FX on imported goods, tariffs, and promotional mix. One point of margin usually outweighs any opex line.
2. **Traffic × conversion.** Online sessions and conversion; usually the most uncertain inputs.
3. **Return rate.** Apparel and footwear run high; electronics low. Returns reduce revenue *and* add reverse-logistics cost (in fulfilment).
4. **Marketing % of revenue.** Watch whether the traffic assumption is consistent with the marketing spend.
5. **Inventory days by month.** The pre-holiday build is the main driver of the autumn revolver draw.

## Data to ask the client for (source tag in brackets)
- E-commerce analytics export, 12 months: sessions, conversion, AOV, returns. (CLIENT-DATA)
- GL for the last fiscal year: product cost, fulfilment, payment fees, rent, payroll. (CLIENT-DATA)
- Store list: open dates, sales per store, leases. (CLIENT-DATA)
- Management's plan: new stores, traffic growth, price changes, hires. (MANAGEMENT; record who and when)
- Debt agreements: amortization, rates, revolver limit, covenant definitions. (CLIENT-DATA)
- Inventory by month (or at least peak and trough), and supplier payment terms. (CLIENT-DATA)

## Bangladesh specifics
- **Framework:** IFRS by default (IFRS for SMEs where the client uses it). Rent is in opex: engine v1.0 does not
  capitalise leases under IFRS 16 and logs a LOW item for IFRS clients. For tax, the ITA 2023 deducts the rent paid,
  so taxable income is the same either way.
- **Tax:** the company category rate (non-listed 27.5%, or 25% if every transaction goes through a bank) against
  turnover tax on gross receipts, whichever is higher, from the tax table. Store fit-out, furniture and fixtures in
  Third Schedule class FURN, IT hardware class COMP, full rate in the first year. WPPF at 5% of profit where the
  Labour Act applies.
- **VAT:** not revenue. A retailer usually charges VAT at the standard rate with input credit, or trade VAT
  without credit; its cash timing matters in the 13-week cash flow (quarterly returns within 15 days).
  Imported goods also carry advance tax at the port, creditable against output VAT.
- **Lender norms:** Bangladeshi banks commonly test a debt service coverage ratio and debt / EBITDA, and lend
  against stock and receivables (hypothecation). The fiscal year runs July to June, so the Eid and winter seasons
  fall inside one year.
- **Covenants:** Use the client's facility definitions; the engine's DSCR definition is (EBITDA − cash taxes) /
  (interest + scheduled principal), trailing 12 months at quarter-ends. Change it if the agreement differs, and log it.

## Common traps
- **Benchmarks without a source.** "Industry average return rate 18%" with no citation is a PLACEHOLDER, not a
  BENCHMARK. The engine downgrades it automatically; ask the client for their own data instead.
- **Seasonality applied twice.** If the client's monthly traffic plan already includes seasonality, set the
  seasonality index to 1.00 for every month.
- **Store count and capex.** Fit-out capex triggers on an *increase* in store count. A store opening must be
  entered as a change in `store_count` from the month it opens.
- **Inventory days on a seasonal cost base.** Inventory = monthly product cost × days ÷ (365/12). In the peak
  month this produces the highest balance. Check the peak against the client's actual peak inventory.
- **Hypothetical openings make it a projection.** If a store opening has no signed lease, the plan is a
  **projection** (design spec §7.4), and distribution is restricted.

## Test case
`developer/test-cases/retail-ecommerce/`: Padma Provisions Ltd. (fictional), with planted issues and an
independent answer key. Run it after any change to this pack or the engine.
