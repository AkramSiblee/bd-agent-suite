# What's new in the BD Tax Agent

## 0.2.2
- Dashboard: "New company intake file" now gives you the Excel intake workbook (with its live Dashboard tab) instead of
  the old JSON file; the task list and descriptions now cover company documents, payroll, firms and trusts and the other
  new topics.
- The agent now stops and asks for a licence key if the licence is not valid, as the other suite agents do.

## 0.2.1
- Annual company tax: when credits exceed the tax, a late-filing charge (or early-filing rebate) is now netted against
  the refund; the report's key figures show the refund; overdue advance-tax instalments are flagged; the workbook
  Dashboard now includes the due date and the filing rebate or charge.
- Company documents: each transaction now has its own folder, `output/<company>/<transaction>/`, so an AGM and a share
  allotment for the same company no longer overwrite each other's deadlines.
- Reports: table columns are sized to their contents, so figures no longer wrap.

## 0.2.0
- **Annual company tax, rebuilt**: fill the new Excel intake (`templates/Company_Intake_Workbook.xlsx`, with a live
  Dashboard tab) and the agent now works out tax depreciation (Third Schedule), the s.55 expense limits, losses brought
  forward (6 years), excess turnover tax brought forward, the tobacco surcharge, the listed-company dividend taxes and
  next year's advance-tax instalments, then writes a results workbook and a Word report.
- **Company secretarial documents**: fill `templates/Corporate_Intake_Workbook.xlsx` and say "process corporate input"
  to get draft RJSC documents (board and allotment resolutions, Forms IX, XII, XV, 117, VIII, IV, VI particulars, AGM
  notice and minutes, Schedule X sheet, share certificate, registers, checklists), with deadlines and fees.
- **Client letters**: intake questionnaire, engagement letter, document request lists and 12 email templates in
  `templates/communications/`.
- **Better reports**: cover page, contents, your firm's colours, page headers and footers, redesigned slides.
- **New topics**: payroll and employer duties, key dates, partnership firms and AOPs, trusts and inheritance, NGOs and
  charities, payments to shareholders and directors, salary vs dividend for owners, mergers and reorganisations,
  freelancers and crypto, and a line-by-line guide to the return forms.

## 0.1.0
- First release as a plugin of the BD Agent Suite. Installs into its own folder with `/bd-tax-agent:setup`; updates
  to the knowledge base, rates and calculators now arrive automatically instead of by `git pull`.
- Covers income tax (individual, business, corporate), VAT and supplementary duty, customs, excise, land/stamp/local
  levies, foreign exchange, company law (Companies Act 1994, RJSC) and the annual company tax computation.
