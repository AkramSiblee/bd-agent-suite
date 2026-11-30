# General budget pack (v1.0)

**Owner:** ③ Plan module. **Used for:** an annual budget or rolling forecast for any business that has been through
a Review, when no industry pack fits or the client simply wants "last year plus growth". Built from the Review
module's `history.json` by `scripts/plan/plan_from_history.py`.

## How it works

```
Revenue        = revenue, same month last year × (1 + revenue growth) × seasonality (1.00: last year's months carry it)
Cost of sales  = revenue × cost-of-sales %   (last 12 months' ratio from the ledger)
S&M, R&D, G&A  = same month last year × (1 + growth)   (G&A excludes depreciation; the engine adds book depreciation)
Capex          = monthly run-rate from the ledger (Third Schedule class PM), IT capex class COMP
```

The lines use the Review module's own categories (Revenue, COGS, S&M, R&D, G&A). The approved budget therefore
maps one-to-one onto the next review's budget-vs-actual (`budget_map`: G&A budget = G&A + depreciation, as in the GL).

## What comes from where

| Input | Source tag | Who decides |
|---|---|---|
| Last year's monthly figures, opening balance sheet, cost-of-sales %, working-capital days, capex run-rate, term-loan amortization | CLIENT-DATA (cited to the review's `history.json`) | ⚙ derived from the ledger |
| Growth rates, interest rates, dividends, share issues | PLACEHOLDER until answered | 👤 management, at the Plan checkpoint (`--answers`) |
| Opening tax written-down value by Third Schedule class | set to NBV as a placeholder | 👤 replace with the closing written-down value from the last income tax return's depreciation schedule |

## Traps
- **Seasonality twice:** leave the seasonality index at 1.00; last year's months already carry the season.
- **One-off items last year:** if the review flagged one-time items (restructuring, write-downs), last year's month
  includes them. Normalize the `*_py` value for that month (answer with a MANAGEMENT row and a reason), or the budget
  repeats them.
- **Pre-close trial balances:** the history export closes current-year earnings to retained earnings automatically.
  Check the closing balance sheet balances (export_history.py reports it).
