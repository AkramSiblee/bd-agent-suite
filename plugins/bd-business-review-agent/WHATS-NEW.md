# What's new in the BD Business Review Agent

## 0.1.2
- New Bangladeshi practice client, `SAMPLE-BD-Client`: Kashful Foods Group, a fictional food-processing group (factory
  near Dhaka, Chattogram distributor, EPZ export unit) for the income year 1 July 2025 - 30 June 2026, in BDT under IFRS
  as adopted in Bangladesh. It is the active client after installation: ask "Run this month's business review". It
  contains 13 planted issues for the review to find (VAT arrears, a missing WPPF provision, a minimum-tax shortfall,
  advance income tax build-up, a cash credit hiding negative operating cash flow, FX loss on USD LCs and more) and two
  traps it should not flag (Eid bonus months, a USD export retention account). The answer key is in
  `sample-data/answer-keys/`.
- Bangladeshi reviews now start from a Bangladeshi worked example: a review workbook with a Statutory & Tax (BD) tab,
  memo, board deck and sign-off.
- The intake check reads day/month dates consistently within each entity.
- Existing firms: the new practice client is added to `data/`; your own clients and settings are not changed.

## 0.1.1
- The intake check now uses the client's own year: the July-June income year from the client profile (or July by
  default for Bangladesh, which it asks you to confirm), so a July-June ledger is reviewed as a full year, not as a
  calendar quarter.
- The intake check also catches bookings dated after the period, a second currency in one entity's bank tab, the exact
  cell of a #REF! error, and hidden or "Copy of" tabs (no longer used as the source when a proper tab exists).
- TDS/VDS calendar: "overdue" is now only the unpaid balance, with Deposited and Outstanding columns.
- The 13-week cash flow report states the monthly VAT (Mushak 9.1) due date correctly: the 15th of the following month.
- Reports: the Plan memo shows percentages and Tk amounts, the 5-year memo names only the covenant actually breached,
  and the Bangla 5-year report no longer stops on some Windows consoles.
- Clearer messages for a blank Engagement ID, a missing sign-off file and Excel errors during the quality check.

## 0.1.0
- First release as a plugin of the BD Agent Suite. Installs into its own folder with `/bd-business-review-agent:setup`;
  updates arrive automatically.
- Business review from one period workbook: formula-driven review workbook, memo, board deck and sign-off file.
- Advisory modules: 5-year plans for 11 industries with valuation support, budgets from history, 13-week cash flow,
  treasury (cash position, debt calendar, FX, rate sensitivity, TDS/VDS calendar, payment controls), business cases,
  capex appraisal, bank credit packs and project proposals, and capital raising (bank loan, private equity, bond,
  public issue). Reports in English or Bangla.
- Practice clients: `SAMPLE-Client` (a full synthetic period workbook) and `SAMPLE-5Y-Manufacturing` (a 5-year plan).
