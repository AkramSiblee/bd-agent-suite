# What's new in the BD Business Review Agent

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
