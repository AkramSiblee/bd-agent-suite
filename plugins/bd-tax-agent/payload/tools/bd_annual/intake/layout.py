"""Sheet names and table headers of the Company Intake Workbook. Shared by the builder and the reader so the
two can never drift apart. Label-based lookup: the reader finds a field by its label in column A, so rows can be
moved or inserted without breaking it."""
from .schema import COMPANY_FIELDS, CREDIT_FIELDS, DIVIDEND_FIELDS, EXPENSE_FIELDS, PL_FIELDS

SH_README = "README"
SH_DASH = "Dashboard"
SH_COMPANY = "1. Company"
SH_PL = "2. Profit and Loss"
SH_ADJ = "3. Adjustments"
SH_EXP = "4. s.55 Expenses"
SH_FA = "5. Fixed Assets"
SH_LOSS = "6. Losses b-f"
SH_CRED = "7. Credits and Dividends"
SH_RATES = "Rates"
SH_LISTS = "Lists"

FIELD_SHEETS = [(SH_COMPANY, COMPANY_FIELDS), (SH_PL, PL_FIELDS), (SH_EXP, EXPENSE_FIELDS),
                (SH_CRED, CREDIT_FIELDS + DIVIDEND_FIELDS)]
FIRST_FIELD_ROW = 4          # rows 1-3: title, note, header
TABLE_HEADER_ROW = 4         # tables: header on row 4, data from row 5
TABLE_ROWS = 30              # data rows offered in each table

ADJ_HEADERS = ["Type", "Description", "Amount (BDT)"]
PERQ_HEADERS = ["Employee (role or code)", "Perquisites in the year (BDT)", "Above cap (formula)"]
FA_HEADERS = ["Description", "Asset class", "Opening tax WDV", "Additions (cost)", "First year of use?",
              "Passenger car?", "Disposed this year?", "Disposal proceeds", "Accelerated year (1/2)", "Original cost",
              "Rate (formula)", "Initial (formula)", "Normal (formula)", "Accelerated (formula)", "Allowance (formula)"]
LOSS_HEADERS = ["Assessment year of loss", "Unabsorbed amount (BDT)", "Start year (formula)", "Expired? (formula)",
                "Used this year (formula)", "Carried forward (formula)"]
PERQ_START_COL = 6           # perquisite table sits to the right of the s.55 fields (column F)
