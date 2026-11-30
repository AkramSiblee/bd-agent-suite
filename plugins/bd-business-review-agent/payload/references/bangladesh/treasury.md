# Treasury module (corporate treasury for the client's own cash)

Corporate treasury here means the client company's cash, funding and financial risk, not a bank's treasury. The
module is built one feature at a time; each one says what it reads, what it checks and which Bangladesh rules it
encodes (with the source, verified against the source document before it is used).

| # | Feature | Status |
|---|---|---|
**Running the whole module for a client** (each step reads the earlier steps' hand-offs, so run them in this order):

| Step | Script | Input in `<client>/Input/Treasury/` |
|---|---|---|
| 1 | `cash_position.py` | `Treasury_Setup.xlsx`, `statements/` |
| 2 | `fx_exposure.py` | `FX_Exposures.xlsx` |
| 3 | `trade_finance.py` | `Trade_Finance.xlsx` |
| 4 | `debt_calendar.py` | `Debt_Register.xlsx` |
| 5 | `surplus_investment.py` | `Investments.xlsx` |
| 6 | `rate_sensitivity.py` | `Rate_Sensitivity.xlsx` |
| 7 | `controls.py` | `Payments.xlsx`, `Treasury_Policy.xlsx` |
| 8 | `bank_costs.py` | `Bank_Costs.xlsx` |
| 9 | `tds_vds_calendar.py` | `Withholding.xlsx` |

Each has `--make-template` for its blank input. All outputs go to `<outputs>/Treasury-<as_of>/6_Treasury/`, with
JSON hand-offs in `_handoff/`. Every workbook uses formulas and carries the Treasury module stamp
(`check_attribution.py`).

| 1 | Cash position from bank statements; actual vs the 13-week forecast | Done (`scripts/treasury/cash_position.py`) |
| 2 | Foreign-exchange exposure (imports / exports, open position, taka depreciation stress) | Done (`scripts/treasury/fx_exposure.py`) |
| 3 | Trade-finance tracker (LCs, acceptances, UPAS, export proceeds against the repatriation deadline, guarantees) | Done (`scripts/treasury/trade_finance.py`) |
| 4 | Debt and covenant calendar | Done (`scripts/treasury/debt_calendar.py`) |
| 5 | Surplus-cash investment plan (FDR / T-bills / bonds, after-tax yield) | Done (`scripts/treasury/surplus_investment.py`) |
| 6 | Interest-rate sensitivity | Done (`scripts/treasury/rate_sensitivity.py`) |
| 7 | Treasury policy and controls check (incl. cash-payment limits) | Done (`scripts/treasury/controls.py`) |
| 8 | Bank-cost review | Done (`scripts/treasury/bank_costs.py`) |
| 9 | TDS / VDS payment calendar | Done (`scripts/treasury/tds_vds_calendar.py`) |

## 1. Cash position (`cash_position.py`)
**Inputs** (`<client>/Input/Treasury/`, separate from the Review's one file per cycle):
- `Treasury_Setup.xlsx` (blank: `python scripts/treasury/cash_position.py --make-template <path>`):
  - Accounts tab: every bank account, with bank, type (CD, SND, FDR, LC margin, OD/CC, FC/ERQ), the last four
    digits, currency, and whether it is restricted (margin, lien, FDR under lien);
  - FX_Rates tab: the rate to BDT with its date and source;
  - Settings tab: the as-of date, minimum cash, bank-concentration limit, idle-cash days, and which 13-week forecast
    to compare with.
- `statements/`: each bank's export (Excel, CSV or text PDF). Ask for the Excel or CSV export where the bank offers
  one. A scanned PDF or a photo (PNG / JPG / TIFF) is read by OCR (`scripts/ocr.py`, Tesseract): the running-balance
  check proves the amounts, and an OCR check (REVIEW) lists the low-confidence figures to tick; if the balance does not
  prove, the check is FAIL and the bank's export is needed. Check a scan quickly with `python scripts/ocr.py <file>`.
- `_categories.json` (optional): narration corrections, {"MISC ADJ 4471": "Rent and occupancy"}.

**Checks**
- **Running balance:** checked on every row. A break means a missing row or page, or a mis-read amount, and is a
  FAIL.
- **Statements join:** consecutive statements for an account must join, closing to opening.
- **Coverage:** a statement that ends before the as-of date is flagged.
- **Account match:** each statement must match an account in the register.
- **FX:** every currency held needs a rate.
- **Minimum cash:** available cash must be at or above the minimum.
- **Bank concentration:** flagged when one bank holds more than the limit of available cash. If that bank froze
  payments, the company could not pay its bills.
- **Idle cash:** cash in current accounts beyond N days of payments; it could earn interest in an SND account or a
  short FDR.
- **Categories:** narrations with no keyword are listed for correction.
- **Forecast vs actual:** overall, and the worst single week.

**Categories** (`config/treasury-categories.json`):
- Bangladeshi narrations: BEFTN, RTGS, NPSB, bKash / Nagad settlements, A-Challan for VAT and income tax, excise
  duty, source tax on interest, LC margin.
- They map to the 13-week cash flow's categories. Two pairs are compared as one line each, because a statement
  cannot tell an old invoice from a new one: opening and new collections ("Customer collections"), and opening and
  new supplier payments ("Supplier payments").
- Transfers between the client's own accounts are matched (same amount, within a day) and excluded.

**Output**
- `<outputs>/Treasury-<as_of>/6_Treasury/…_Cash_Position_BDT.xlsx`: Position, Checks, Transactions and
  Forecast_vs_Actual tabs, with formulas for every conversion, total, share and variance.
- `_handoff/treasury_position.json`.

**After a large forecast miss:** roll the 13-week forecast forward from the actual cash, not the old opening
balance.

## 2. Foreign-exchange exposure (`fx_exposure.py`)
**Inputs**
- `Input/Treasury/FX_Exposures.xlsx` (blank: `--make-template`), one row per:
  - import bill or LC;
  - export bill or confirmed order;
  - foreign loan;
  - 30-day-pool balance.

  Each row has its currency, amount, document date, due date, usance category, and any forward cover (amount and
  rate).
- Settings: the exporter's retention category, the cash conversion cycle, the stress percentages, and budget rates.
- Spot rates come from the Treasury_Setup FX_Rates tab.
- Foreign-currency bank balances (ERQ / FCAD) come from the latest cash position.

**Output**
- **Position:** the net open position per currency by due date, as SUMIFS over the register.
- **BDT value and stress:** the BDT value of the position, and the effect of a 5% / 10% / 15% weaker taka.
- **Budget comparison:** what the spot rate already costs against the plan's budget rate.
- **Retention:** the export retention (ERQ) the export bills will earn.
- **Checks:** each item against the rules below.

**Rules** (`config/bd-fx-rules.json`), read from the circular text on 22 Nov 2026:
- Bangladesh Bank FEPD-1 Circular No. 26 (30 Jul 2026, exports):
  - export proceeds within **4 months** of shipment (raw jute and jute goods: 360 days), or the exporter faces action
    under the FER Act 1947;
  - export retention quota: **30%** of FOB for high domestic value-added goods, **15%** for high import content,
    **50%** for ICT services, **30%** for other services, **10%** for agents' commission;
  - foreign currency–taka swaps against 30-day-pool balances: **30 days** at most.
- FEPD-1 Circular No. 30 (13 Aug 2026, imports):
  - deferred-payment (usance) limits: industrial raw materials **270 days or the cash conversion cycle, whichever is
    earlier**; spares, API and steel inputs **360 days**; life-saving drugs **180 days**; back-to-back LCs **180
    days**; capital machinery **3 years**; commercial imports without LC **60 days**;
  - all-in usance interest at most **benchmark (e.g. SOFR) + 3.00%**;
  - above-quota pool balances not used for imports within **30 days** must be encashed;
  - an unhedged import bill is retired at the rate on the day it is lodged.
- Both consolidated circulars are valid for one year. Check for newer FEPD-1 circulars before relying on a value,
  and update `verified_on`.

**Not covered yet:** commodity-price hedging (FEPD-1 Circular No. 34, 13 Sep 2026, needs the bank to have
Bangladesh Bank's approval) and forward rate agreements (interest-rate hedging), which belong to feature 6.

## 3. Trade-finance tracker (`trade_finance.py`)
**Inputs**
- `Input/Treasury/Trade_Finance.xlsx` (blank: `--make-template`):
  - Instruments tab: import LCs (sight / usance), back-to-back LCs (linked to their master export LC), export LCs
    and bills, and bank guarantees, with their dates (issue, latest shipment, expiry, shipment, documents presented,
    acceptance, maturity, settled, bill of entry, EXP submitted) and margin;
  - Facilities tab: LC and guarantee limits per bank, with expiry.

**Deadlines checked** (`config/bd-fx-rules.json`)

| Deadline | Rule |
|---|---|
| Documents presented within 21 days of shipment and before LC expiry | UCP 600 art. 14(c) |
| Customs bill of entry to the bank within 4 months of payment (usance: of acceptance); extensions only from Bangladesh Bank FEOD | FEPD-1 Circular 30/2026 paras 14–15 |
| Back-to-back LC usance at most 180 days, maturing no later than the master export proceeds | FEPD-1 Circular 30/2026 |
| EXP Form and certified Bill of Export to the bank within 14 days of shipment | FEPD-1 Circular 26/2026 Part-A |
| Export proceeds within 4 months of shipment | FEPD-1 Circular 26/2026 Part-A 8 |
| Acceptances unpaid at maturity (a forced loan and an overdue for the bank), unshipped LCs near expiry, expired guarantees not returned | LC / guarantee terms |

**Limits and margin**
- Facility use per bank (at today's rate) against the limit: FAIL over 100%, REVIEW over 90%.
- Facility renewal within 60 days (the bank will want audited statements and the ICRRS data).
- LC margin on open instruments reconciled to the bank's restricted margin accounts from the cash position.

**Output:** Checks, a 90-day Calendar (overdue items in red), Instruments, and Facilities (SUMIFS use and margin
reconciliation); `_handoff/trade_finance.json`, whose calendar feeds the debt and covenant calendar (feature 4).

## 4. Debt and covenant calendar (`debt_calendar.py`)
**Inputs**
- `Input/Treasury/Debt_Register.xlsx` (blank: `--make-template`):
  - Loans tab: term loans, OD / CC, time loans / LTR, foreign loans and leases, with limit, outstanding, rate,
    repayment type (equal principal, EMI, interest only, bullet, revolving), frequency, next due date, maturity,
    renewal date, and any overdue amount with its date;
  - Covenants tab: measure, minimum / maximum, threshold, test frequency, next test, latest value.

**Output**
- One calendar for the next 12 months (and anything overdue): every instalment and interest payment, renewal and
  covenant test, merged with the trade-finance calendar.
- Debt service by month (SUMIFS by date), the register with BDT values and utilisation, and covenant headroom.

**Checks**
- **Overdue instalments:** mapped to the loan class (BRPD Circular 15/2024 para 6; provisions para 8), with the date
  it moves to the next class. For a fixed-term loan with an instalment amount, the class uses the smaller of the time
  overdue and the instalments actually past due (BRPD Circular 05/2025: e.g. three monthly or one quarterly instalment
  past due = SS):

  | Class | Overdue for | Provision |
  |---|---|---|
  | STD-1 | from 1 day | 1% |
  | STD-2 | 1 month | 1% |
  | SMA | 2 months | 5% |
  | SS | 3 months | 20% |
  | DF | 6 months | 50% |
  | B/L | 12 months | 100% |

  SMA and worse are a FAIL, because SS, DF and B/L are non-performing loans reported to the CIB.
- **Lines over the limit:** the excess is overdue at once.
- **Expired OD / CC lines:** overdue from the next day.
- **Renewals within 60 days.**
- **Covenants:**
  - breached on the latest test: FAIL;
  - less than 10% headroom: REVIEW;
  - DSCR or funded debt / EBITDA breached in the Plan module's projection at its next four test dates (Base case):
    FAIL, so the client can talk to the bank before the breach.

## 5. Surplus-cash investment plan (`surplus_investment.py`)
**Inputs**
- `Input/Treasury/Investments.xlsx` (blank: `--make-template`):
  - Options tab: bank FDR / SND and treasury-bill quotes, with rate, tenor, minimum amount, bank rating and quote
    date;
  - Holdings tab: existing FDRs and T-bills, with maturity, lien and auto-renewal;
  - Settings tab: minimum cash, company category, bank limit, minimum rating, quote age, short-tranche weeks.
- Available cash comes from the cash position; the forward path from the latest 13-week forecast.

**Method**
- **Path:** available operating cash rolled forward with each later forecast week's net cash flow (Base).
- **Tranches** (formulas in the workbook):
  - not needed for the whole forecast = the lowest point less the minimum cash;
  - not needed for 4 weeks = the lowest point over 4 weeks, less the minimum and less the first tranche;
  - the rest stays liquid.
- **Yields:** each option after the tax withheld at source (cash in hand) and after the corporate rate (the economic
  yield). Rates come from the tax table: `wht_interest_deposit` (20% for companies) and `wht_interest_securities`
  (for a company 15% from 6 Oct 2025, others 10%: ITA 2023 s.106 as substituted by the Finance (2025-26) Act 2026), plus the company-category corporate rate. Both
  withholding rates are verified from the NBR / Gazette texts (see section 9).
- **Allocation:** the best after-tax option whose tenor fits the tranche, whose bank meets the minimum rating and
  whose quote is fresh, with each bank kept at or below the limit. Anything that cannot be placed is reported, not
  forced.
- **Holdings:** maturities in the next 90 days (renew or redeem). FDRs under lien are excluded.

**Not modelled:** excise duty on bank balances, and the deposit-protection cover. Companies' deposits are far above
the Tk 2 lakh per depositor limit of the 2025 Deposit Protection Ordinance (news reports; not checked against the
ordinance text), so bank credit quality is screened through the rating instead.

## 6. Interest-rate sensitivity (`rate_sensitivity.py`)
**Exposures** (from the earlier steps):
- every loan in the debt register: floating unless its rate basis says "fixed"; OD / CC lines always reprice;
- deferred-payment import credit with a usance rate (FX exposure): floating on the benchmark for the days left;
- operating deposits: these earn more when rates rise, at a pass-through share.

**Scenarios** (Settings in `Input/Treasury/Rate_Sensitivity.xlsx`):
- taka +1 / +2 / +3 / −1 point;
- SOFR +1 / +2 / −1;
- both together.

**Results:** the effect on profit before and after corporate tax. The DSCR for the next 12 months is EBITDA (typed,
or the Plan's first 12 months) over debt service (from the debt calendar), shown before and after each shock, with
the taka rise at which the DSCR covenant breaks. Under 1 point is a FAIL, under 2 points a REVIEW. A bullet repayment
due within 12 months makes the DSCR look weak; say whether it will be refinanced.

**Forward Rate Agreements** (FEPD-1 Circular 30/2026 Part-N, from Circular No. 16 of 2 Jul 2026):
- Importers can fix the floating SOFR part of supplier's / buyer's credit through their AD bank.
- The notional can be at most the credit, and the tenor must equal the remaining interest period.
- No speculation is allowed, and the bank's spread is at most 10 bp.
- Eligible credits are listed. Other foreign loans are not covered by this permission.

## 7. Treasury policy and payment controls (`controls.py`)
**Inputs** (blank: `--make-template <Input/Treasury folder>`)
- `Payments.xlsx`: a payments register, e.g. Tally payment vouchers, with category, mode, VAT, preparer and approver;
  an Approval_Matrix tab; and Settings (company category, whether the cashless rate is claimed).
- `Treasury_Policy.xlsx`: 16 points of a model treasury policy for a Bangladeshi SME, answered yes / partly / no.

**Payment tests** (`config/bd-payment-rules.json`)

| Payment not by bank transfer | Effect | Source |
|---|---|---|
| Salary, any amount | not deductible | ITA 2023 s.55(k) |
| Rent, any amount | not deductible | s.55(l) |
| Raw materials over Tk 5 lakh | not deductible | s.55(m) |
| Any other payment over Tk 50,000 | not deductible | s.55(n) |
| VAT-able supply over Tk 1,00,000 not paid fully through a bank or MFS channel (same-ownership suppliers excepted) | input VAT credit lost | VAT Act 2012 s.46(1)(a), substituted 2022 |

- **Tax cost:** shown at the corporate rate.
- **Source quality:** read from English reproductions of the NBR texts (SRO 404-Law/2025 and SRO 440-Law/2025);
  secondary until checked against the Gazette and the Finance Act 2026.
- **Cheques:** account-payee cheques and pay orders are treated as the bank channel. MFS salary or rent is flagged,
  because s.55 says "bank transfer".
- **Split payments:** cash payments to one payee on one day, each under a threshold but together over it.
- **Cashless rate:** at risk if the client claims it but pays in cash.
- **Approvals:** maker-checker (same preparer and approver) and the approval matrix limits.

**Policy score**
- Yes = 1, partly = ½, no or unanswered = 0.
- A "yes" contradicted by the data from the treasury steps scores 0 and is a FAIL. Examples: self-approval found, s.55
  / s.46 breaches, bank concentration over the limit, missed trade-finance deadlines, overdue loans.

## 8. Bank-cost review (`bank_costs.py`)
**Inputs:** `Input/Treasury/Bank_Costs.xlsx` (blank: `--make-template`), each bank's tariff or quotes (loan and
OD / CC rates, LC / acceptance / guarantee commission per quarter, rate paid on margin, SND rate, maintenance fee);
plus the earlier treasury outputs.

**What each bank costs a year** (By_Bank tab; total and shares are formulas):
- charges and duties from the statements, annualised;
- loan interest (debt register);
- LC and guarantee commission on open instruments (trade-finance register × tariff × 4 quarters);
- the cost of LC margin money: margin × (the company's average borrowing rate − the rate the margin earns);
- less SND interest earned.

**Negotiation list:** for each priced item, the saving if the company's volume with a bank were priced at the best
quote among its banks, largest first.

**Checks**
- **Duplicate charges:** the same account, day, amount and text.
- **Missing tariff:** a bank that charges but has no tariff on file. Ask for its schedule of charges.
- **Excise duty:** shown separately. It is a statutory duty on balances, not a bank fee.

## 9. TDS / VDS deduction check and calendar (`tds_vds_calendar.py`)
**Input:** `Input/Treasury/Withholding.xlsx` (blank: `--make-template`), one row per payment, with:
- the TDS category (`wht_rate`), the value excluding VAT (the base for both deductions), payee PSR, TDS deducted and
  the date deposited;
- the VDS service code (`vds_rate`, or `none`), VAT on the invoice, whether the invoice came from PKI / POS, VDS
  deducted and the date paid;
- the date the Mushak 6.6 was issued.

Settings: VAT-registered, **withholding entity**, and the VAT-return frequency.

**Rules, read from the NBR texts on 22 Nov 2026** (tax-table entries with source_quality "official")

| Rule | Source |
|---|---|
| **TDS deposit:** July–May within 2 weeks after the month-end; June 1–20 within 7 days; other June days the next day; the last working day of June the same day; by A-challan or e-payment | Tax at Source Rules 2026 (SRO 273, Gazette 5 Jul 2026, in force 1 Jul 2026; it repealed SRO 210 of 8 Jun 2026, which had replaced the 2024 Rules), rule 9; same deadlines as the 2024 Rules |
| **Who must deduct VAT at source:** government bodies, NGOs, banks, insurers and financial institutions, secondary and higher education institutions, **every limited company**, and anyone with turnover above Tk 10 crore | VDS Rules 2025 (SRO 182, 27 May 2025, in force 1 Jul 2025), rule 2(1)(b) |
| **VDS applies only to the 52 entries in the rule 3(1) schedule** (44 services plus the 2026 additions; e.g. audit and accounting firm S034.00 15%, construction firm S004.00 10%, ITES S099.10 5%, restaurants S001.20 5%, land developer 2%), and to procurement providers (S037.00, 10%) | rules 3–4; SRO 140 (7 Jun 2026, in force 1 Jul 2026) added S083.00 |
| **No VDS:** other services with Mushak 6.3; goods from a manufacturer with Mushak 6.3; a trader at 15% with the eVAT certificate; utilities (fuel, gas, water, electricity, phone); exempt and zero-rated supplies; EFD / SDC / PKI / POS invoices showing the buyer's BIN; medicines from traders; registered start-ups (from 1 Jul 2026) | rule 5, as amended |
| **Registered withholder:** VDS goes into its own VAT return for the period of payment; Mushak 6.6 within 3 working days of filing, kept 5 years. **Unregistered:** deposit within 15 days of payment, Mushak 6.6 within 3 working days | rule 6 |
| **Rent:** every tenant pays 15% VAT on rent; from 1 Jul 2026 by A-challan / e-payment, shown in the return | rule 3(5), as substituted by SRO 140 |
| **Withholding-tax returns:** quarterly, by 25 Oct, 25 Jan, 25 Apr and 25 Jul (next working day if a holiday) | ITA 2023 s.177(3), as substituted by Act 89 of 2026 |
| **VAT returns:** from 1 Oct 2026 a return for every month within 15 days of the month-end (20 days for government bodies, banks, insurers and nil returns); Jul-Sep 2026 quarterly was allowed. The tool applies the rule in force on each payment date (tax-table `vat_filing_rules`) | VAT Act 2012 s.64 as substituted by the VAT and SD (Amendment) Act 2026 (Act 113 of 2026, first Ordinance 38 of 2026); before that, the Finance Act 2026 |

**Checks**
- Expected vs actual deductions. Short deductions are a FAIL, because the company is liable for what it should have
  deducted. Deductions by a company that is not a withholding entity are flagged.
- Deposit and Mushak 6.6 due dates. A Friday or Saturday moves a July–May deadline to Sunday; public holidays are not
  modelled.
- Late items show indicative interest: 2% a month for TDS (secondary source, open item), 1% for VAT.

**Interest rates checked at the same time** (used by the surplus-cash plan)
- **ITA 2023 s.106** (government securities, T-bills, bonds and BSEC-approved securities): **15% for a company, 10%
  for others**, from 6 October 2025. The history:
  - 5% in the Act as enacted;
  - 10% for everyone from 1 July 2025 (Finance Ordinance 2025, s.68);
  - the 15% / 10% table from the Finance-related Laws (Second Amendment) Ordinance 2025 (No. 52), enacted by s.69
    of the Finance (2025-26) Act 2026 (Act No. 89 of 2026). The current text was read on bdlaws on
    23 November 2026.

  The tax table has dated entries for each period. Correction: on 22 November this was closed at 10%, which missed
  the October change.
- **s.102** (deposit interest): **20%** for companies, trusts and AoPs, 10% for others (Finance Act 2024;
  Ordinance s.66).
