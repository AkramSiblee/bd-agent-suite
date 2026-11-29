# Intake collection

The engine takes one intake per company and assessment year, in either form:

- **Excel**: `templates/Company_Intake_Workbook.xlsx`, the form for clients and staff. Copy it, fill the yellow cells and save it in `input/`.
- **JSON**: `templates/company_intake_example.json` (minimal) or `company_intake_full_example.json` (every block). Use it for quick runs or fixtures.

The workbook is read into the same dict as the JSON, by `intake/excel_reader.py`. Both are checked by `intake/schema.py`. A JSON intake converts to a workbook with:

```
python tools/bd_annual/build_intake_workbook.py --fill input/x.json --out input/x.xlsx
```

## Why lookup is by label
The reader finds each field by its label in column A, not by a fixed cell, so a reviewer can insert rows or notes without breaking it. Tables are read from the header row down; blank rows are skipped. Labels live in one place (`intake/schema.py`), shared by the reader, the workbook builder and this page. Change a label there, never in the workbook by hand.

## Required vs optional
Required fields:
- company name
- assessment year
- rate category
- turnover
- accounting profit

Everything else is optional: leave it blank if the client did not give it. **Never put 0 for "unknown"**, because 0 is a real figure. The only conditional rule: once a fixed-asset schedule is entered, the accounting depreciation is required, because book depreciation is replaced by the tax allowance.

If anything is missing or invalid, the validator raises one `IntakeError` that names every problem. Ask the user for all of them in one message.

Optional JSON-only field `as_of` (a date, default today): the date used to flag advance-tax instalments that are already past.

## Sheets
| Sheet | Fields | Law |
|---|---|---|
| 1. Company | name, TIN (12 digits), assessment year, income-year end, rate category, turnover-tax sector, first-3-years industrial undertaking, bank-transfer test, filing date | FA 2026 Sch.2; s.163(6); s.170 |
| 2. Profit and Loss | turnover, accounting profit before tax, accounting depreciation | |
| 3. Adjustments | manual add-backs and deductions (type, description, amount) | ss.49-56 |
| 4. s.55 Expenses | entertainment, promotion, overseas travel, royalty/technical fees, payments other than salary/rent/raw materials and the non-bank part; perquisites per employee | s.55 |
| 5. Fixed Assets | per asset or pool: class, opening tax WDV, additions, first year, passenger car, disposed and proceeds, accelerated year and original cost | Third Schedule Part 1 |
| 6. Losses b-f | assessment year of the loss, unabsorbed amount (oldest first) | s.70 |
| 7. Credits and Dividends | source tax, advance tax, excess turnover tax b/f, unabsorbed depreciation b/f, post-tax profit, cash and stock dividends | ss.154-155, 163, 22-23 |

## Questions to ask the client
- **Rate category.** Listed (with the IPO float), bank or financial institution, mobile operator, tobacco, cooperative or other company? One-person companies have no separate rate from AY 2026-27 in the rate table: use `non_listed_company` and confirm `[verify]`.
- **Bank-transfer test.** Were ALL types of transactions in the income year, both receipts and payments, made by bank transfer?
- **Expenses.** For each s.55 expense, ask for the amount charged in the accounts. Do not ask for the disallowed amount; the engine computes it.
- **Fixed assets.** Ask for the tax WDV, which is the last return's depreciation schedule, not the book values.
- **Losses.** Ask for losses from the last six assessment years, and confirm none came from exempt, reduced-rate or final-tax sources.
- **Prior year.** Ask for any excess turnover tax brought forward from last year's return.
