"""Content of the client communication templates (Bangladesh). Edit here, then rebuild:

    python tools/communications/build_communications.py

Each document is a dict: file, title, use, blocks. Block kinds:
  ("h2", text)                    section heading
  ("p", text)                     paragraph
  ("note", text)                  preparer note, shown in italics, deleted before sending
  ("check", [items])              tick-box list
  ("form", [questions])           two-column table: question | blank answer cell
  ("table", [headers], n_rows)    blank table with headers
  ("sig", [lines])                signature block
  ("email", subject, [paragraphs]) one email template
Placeholders use {{double_braces}}. Deadlines quoted here come from domains/returns_tin_psr_deadlines.md,
domains/vat_core.md, domains/withholding_tds_tcs_ait.md and domains/company_law_governance_reporting.md
(Income Tax Act 2023 s.170 as substituted by the Finance Act 2026; VAT and SD Act 2012 s.64; ITA s.177(3);
Companies Act 1994 ss.36, 81, 190) and must be checked against those files when the law changes.
"""

VERSION = "2026-11-29"

SIGN_OFF = ["Kind regards,", "{{preparer_name}}", "{{firm_name}} | {{preparer_email}} | {{preparer_phone}}"]

PRIVACY = ("Please do not send national ID (NID), passport, bank statements or other identity documents by ordinary "
           "email. Upload them through our secure link: {{secure_upload_link}}.")

INTAKE = {
    "file": "01_client_intake_questionnaire.docx",
    "title": "Client Intake Questionnaire - Tax, VAT and Company Services",
    "use": "First step of every engagement; feeds the company intake (templates/company_intake_example.json or the intake workbook) and the individual computation",
    "blocks": [
        ("p", "Client: {{client_name}}    Date sent: {{date_sent}}    Please return by: {{response_due_date}}"),
        ("note", "Send with the engagement letter. Parts A-C and H for every client; Part D for individuals; Part E for "
                 "companies and other entities; Part F for VAT; Part G for company-law (RJSC) work. State both the "
                 "income year and the assessment (tax) year for every yearly figure."),
        ("h2", "Part A. Contact and identification"),
        ("form", ["Full name of the taxpayer (as on the TIN certificate)",
                  "Taxpayer type (individual / company / firm / association of persons / trust / other)",
                  "12-digit e-TIN",
                  "Taxes zone and circle",
                  "BIN (VAT registration) or turnover-tax enlistment number, if any",
                  "Main contact: role, email, mobile",
                  "Other people we may speak with (role)",
                  "Preferred way to receive and sign documents"]),
        ("h2", "Part B. What do you need?"),
        ("check", ["Individual income tax return", "Company / firm income tax return", "Tax planning advice",
                   "Advance tax instalment calculation", "Withholding (TDS) compliance and quarterly withholding returns",
                   "VAT registration, returns (Mushak 9.1 / 9.1.1 / 9.2) or VDS", "Customs or import duty question",
                   "Tax notice, assessment, audit or appeal", "RJSC filings (annual return, AGM, changes)",
                   "Company formation, share transfer or other change", "Other: ______________________"]),
        ("h2", "Part C. Years"),
        ("form", ["Income year(s) concerned (e.g. 1 July 2025 - 30 June 2026)",
                  "Assessment (tax) year(s) concerned (e.g. 2026-27)",
                  "Date the last return was filed and the method (self-assessment / normal)",
                  "Any return not yet filed for earlier years?"]),
        ("h2", "Part D. Individuals"),
        ("form", ["Residential status for the income year: days in Bangladesh in the income year (183-day test)",
                  "Non-resident Bangladeshi? Country and period abroad",
                  "Category for the tax-free threshold: woman, aged 65 or over, third gender, person with disability, gazetted war-wounded freedom fighter or gazetted injured July fighter",
                  "Employer(s) and salary statement for the income year",
                  "House property: rent received, location, owner's share",
                  "Agricultural income",
                  "Business or professional income (trade name, turnover)",
                  "Capital gains: property, listed shares, other assets sold",
                  "Financial assets: savings certificates, bank interest, dividends (with source-tax certificates)",
                  "Other income (including foreign income and remittances)",
                  "Investments and donations made during the income year (for the investment rebate)",
                  "Assets and liabilities at the end of the income year (for the statement of assets and liabilities)",
                  "Family expenditure for the income year (for the life-style statement)",
                  "Source tax and advance tax already paid (certificates or challans)"]),
        ("h2", "Part E. Companies, firms and other entities"),
        ("form", ["Registered name, RJSC registration number and date of incorporation",
                  "Entity type (private company / public listed / one person company / firm / AOP / trust / cooperative / branch of a foreign company)",
                  "Income year end date",
                  "Business activity and sector (manufacturing, trading, services, tobacco, beverage, mobile operator, other)",
                  "Located in an export processing zone, economic zone or hi-tech park? Any tax holiday or reduced rate claimed?",
                  "Gross receipts (turnover) for the income year",
                  "Audited financial statements: audit firm and date of the audit report",
                  "Were ALL transactions in the income year (receipts and payments) made through bank transfer?",
                  "Brought-forward business losses by assessment year",
                  "Excess turnover tax or minimum tax brought forward",
                  "Fixed asset register with tax written-down values",
                  "Related-party transactions and foreign associated enterprises (transfer pricing)",
                  "Dividends declared (cash and stock) and, if listed, post-tax profit",
                  "Source tax deducted from the entity's receipts and advance tax paid",
                  "Directors and shareholders with percentage held"]),
        ("h2", "Part F. VAT and supplementary duty"),
        ("form", ["BIN or enlistment number and registration date",
                  "Return filing frequency (quarterly / monthly)",
                  "Main supplies and their VAT rate (standard, reduced, exempt, zero-rated)",
                  "Imports and imported services during the period",
                  "Is the client a VAT deduction at source (VDS) entity?",
                  "Last return filed (period and Mushak form)",
                  "Open VAT audits, demands or show-cause notices"]),
        ("h2", "Part G. Company law (RJSC)"),
        ("form", ["Date of the last AGM and the next AGM planned",
                  "Last annual return (Schedule X) filed: date",
                  "Last accounts filed with RJSC: date",
                  "Changes since the last return: directors, shareholders, share capital, registered office, name, auditors",
                  "Planned changes (share transfer, new issue, conversion, winding up)"]),
        ("h2", "Part H. Confirmation"),
        ("p", "I confirm the information above is complete and accurate, and I consent to its use to prepare the returns, "
              "computations and documents described in our engagement letter."),
        ("sig", ["{{client_name}}", "Authorised signatory and date"]),
    ],
}

ENGAGEMENT = {
    "file": "02_engagement_letter.docx",
    "title": "Engagement Letter - Tax, VAT and Advisory Services",
    "use": "Signed before work starts",
    "blocks": [
        ("p", "{{date_sent}}"),
        ("p", "{{client_name}}\n{{client_address}}"),
        ("p", "Dear {{client_contact_name}},"),
        ("p", "Re: {{engagement_description}} - income year {{income_year}} (assessment year {{assessment_year}})"),
        ("p", "Thank you for asking {{firm_name}} to act for you. This letter sets out the services we will provide, what we "
              "need from you, our fees and the terms of the engagement."),
        ("h2", "1. Scope of services"),
        ("p", "We will provide the services ticked below for the years stated above:"),
        ("check", ["Prepare and file the income tax return and supporting schedules",
                   "Tax planning advice on the matters set out in Schedule A",
                   "Calculate advance tax instalments for the next income year",
                   "Prepare VAT returns (Mushak 9.1 / 9.1.1 / 9.2) for the periods {{vat_periods}}",
                   "Prepare quarterly withholding tax returns for the periods {{withholding_periods}}",
                   "Prepare RJSC filings (annual return, accounts filing, event filings) listed in Schedule A",
                   "Represent you before the tax or VAT authority on the matters set out in Schedule A"]),
        ("p", "Out of scope unless agreed in writing: the statutory audit of your financial statements, legal advice, "
              "drafting of agreements, litigation, and any year or matter not listed above."),
        ("note", "If the firm also audits the client's financial statements, check the firm's independence policy and the "
                 "professional standards that apply before accepting tax or advisory work for the same client."),
        ("h2", "2. Your responsibilities"),
        ("p", "You are responsible for the accuracy and completeness of the information and documents you give us, for "
              "keeping proper books and records, for approving every return before it is filed, and for paying tax, VAT "
              "and fees on time. Returns are filed in your name and you remain responsible for their contents."),
        ("h2", "3. Our responsibilities and the basis of our advice"),
        ("p", "We will carry out the work with reasonable skill and care, in line with the professional standards that "
              "apply to us. Our advice is based on the law and the National Board of Revenue (NBR) position at the date we "
              "give it and on the facts you provide. Law, rates and NBR instructions can change, including by SRO during the "
              "year; we are not responsible for updating advice after it is given unless you ask us to."),
        ("h2", "4. Deadlines"),
        ("p", "To meet the filing deadline of {{filing_deadline}} we need the documents in our request list by "
              "{{documents_due_date}}. If documents arrive late we will do our best but cannot guarantee filing on time; "
              "additional tax, interest or penalties caused by late information are your responsibility."),
        ("h2", "5. Fees"),
        ("p", "Professional fees: {{fee_terms}}. VAT on our fees is charged at the applicable rate. Government fees, "
              "stamp duty, RJSC fees and courier charges are billed at cost. Invoices are payable within {{payment_days}} "
              "days. We may deduct or account for tax at source on our fees as the law requires and will provide the "
              "certificate you need for your records."),
        ("h2", "6. Confidentiality and personal information"),
        ("p", "We keep your information confidential and use it only for this engagement, except where the law requires "
              "disclosure. Please send identity documents and bank statements only through our secure upload link."),
        ("h2", "7. Records, termination and acceptance"),
        ("p", "Your original records are returned at the end of the engagement; we keep copies of our working papers for "
              "{{retention_period}}. Either of us may end this engagement by written notice; fees for work done up to that "
              "date remain payable. This letter remains in force for later years until replaced."),
        ("p", "Please sign and return a copy of this letter to confirm."),
        ("p", "Yours sincerely,"),
        ("sig", ["{{preparer_name}}, {{firm_name}}"]),
        ("p", "Accepted and agreed on behalf of {{client_name}}:"),
        ("sig", ["{{client_contact_name}}, authorised signatory"]),
        ("h2", "Schedule A - Services, filings and target dates"),
        ("table", ["Service or filing", "Form", "Year / period", "Filed with", "Target date"], 6),
    ],
}

REQUESTS = {
    "file": "03_document_request_lists.docx",
    "title": "Document Request Lists",
    "use": "Sent after the engagement letter, one list per service",
    "blocks": [
        ("p", "Client: {{client_name}}    Matter: {{engagement_description}}    Please provide by: {{response_due_date}}"),
        ("p", PRIVACY),
        ("note", "Delete the lists that do not apply. Every yearly item refers to income year {{income_year}} "
                 "(assessment year {{assessment_year}})."),
        ("h2", "1. Individual income tax return"),
        ("check", ["e-TIN certificate and last year's return with acknowledgement slip",
                   "Salary statement from each employer and the employer's source-tax certificate",
                   "Bank statements and interest certificates for all accounts (with source-tax deducted)",
                   "Savings certificate, bond and deposit encashment and interest statements",
                   "Dividend warrants and brokerage statements for listed shares",
                   "Rental agreements, rent received and municipal tax / land development tax receipts",
                   "Business or professional income records (receipts, expenses, bank statements)",
                   "Deeds and costs for property or other assets bought or sold",
                   "Investment and donation evidence for the rebate (DPS, life insurance, savings certificates, listed securities, approved donations)",
                   "Advance tax and other tax payment challans or e-payment receipts",
                   "Assets and liabilities at the end of the income year (land, buildings, vehicles, investments, cash, loans)",
                   "Family expenditure for the life-style statement",
                   "Vehicle registration and advance tax paid on vehicles"]),
        ("h2", "2. Company income tax return"),
        ("check", ["Audited financial statements and the audit report signed by a chartered accountant",
                   "Trial balance and general ledger for the income year",
                   "Fixed asset register with tax written-down values brought forward",
                   "Last year's return, assessment order and computation",
                   "Source-tax certificates for tax deducted from the company's receipts; import-stage advance income tax documents",
                   "Advance tax challans (instalments paid on 15 September, 15 December, 15 March and 15 June)",
                   "Evidence that receipts and payments were made through bank transfer (for the reduced company rate and s.55 limits)",
                   "Schedules of entertainment, promotion, overseas travel, perquisites per employee and royalty / technical fees",
                   "Related-party transaction details and transfer-pricing documentation, if any",
                   "Brought-forward losses and excess turnover tax by assessment year",
                   "Dividends declared (cash and stock) and board minutes",
                   "Withholding tax returns filed for the year (for reconciliation)",
                   "Tax holiday, zone or exemption approvals, if claimed"]),
        ("h2", "3. VAT returns (Mushak 9.1 / 9.1.1 / 9.2)"),
        ("check", ["BIN certificate (Mushak 2.3) or enlistment certificate",
                   "Sales register and tax invoices (Mushak 6.3) for the period",
                   "Purchase register and purchase invoices with the supplier's BIN",
                   "Sales register and stock records",
                   "Bills of entry for imports and the VAT / AT paid at import",
                   "VDS certificates (Mushak 6.6) received and issued",
                   "Credit and debit notes (Mushak 6.7 / 6.8)",
                   "Treasury challans or e-payment receipts for VAT and SD paid",
                   "Price declarations (Mushak 4.3) for manufactured goods, if applicable"]),
        ("h2", "4. Withholding tax (TDS) returns"),
        ("check", ["List of payments subject to deduction for the quarter (payee, TIN, nature, amount, rate, tax deducted)",
                   "Challans or e-payment receipts for tax deposited",
                   "Certificates issued to payees",
                   "Salary payment details and employee TINs",
                   "Payments to non-residents and any treaty-relief claims",
                   "Withholding entity registration details for the e-TDS portal"]),
        ("h2", "5. RJSC filings"),
        ("check", ["Certificate of incorporation, memorandum and articles of association",
                   "RJSC login and the company's registration number",
                   "Notice and minutes of the AGM (date held), and the audited accounts adopted",
                   "Register of members and share transfers since the last annual return",
                   "Register of directors and any changes (consents, resignations)",
                   "Auditor appointment and consent",
                   "Details of charges (mortgages) registered or satisfied",
                   "Board or shareholder resolutions for any change to file"]),
    ],
}


def _email(subject, paras):
    return ("email", subject, paras + SIGN_OFF)


EMAILS = {
    "file": "04_email_templates.docx",
    "title": "Email Templates - Tax, VAT and Company Services",
    "use": "Copy into email at each stage; keep identity documents out of email",
    "blocks": [
        ("note", "Check every date against the law for the year before sending (Income Tax Act 2023 s.170 as substituted "
                 "by the Finance Act 2026; VAT and SD Act 2012 s.64; Income Tax Act 2023 s.177(3); Companies Act 1994 "
                 "ss.36, 81, 190). A due date on a public holiday moves to the next working day."),
        ("h2", "1. Kickoff and document request"),
        _email("{{client_name}} - getting started on {{engagement_description}}",
               ["Dear {{client_contact_name}},",
                "Thank you for choosing us for {{engagement_description}} for income year {{income_year}} (assessment year "
                "{{assessment_year}}). Attached are our engagement letter, the intake questionnaire and the document "
                "request list.",
                "Next steps: (1) sign and return the engagement letter; (2) complete the questionnaire and send the "
                "documents by {{response_due_date}}. " + PRIVACY,
                "Once we have these, we expect to send the draft for your review by {{target_review_date}}."]),
        ("h2", "2. Information still needed"),
        _email("{{client_name}} - information we still need",
               ["Dear {{client_contact_name}},",
                "Thank you for the information so far. To keep to the timetable we still need: {{outstanding_items}}.",
                "Could you send these by {{response_due_date}}? " + PRIVACY]),
        ("h2", "3. Deadline reminder - individual return"),
        _email("Reminder: income tax return for assessment year {{assessment_year}}",
               ["Dear {{client_contact_name}},",
                "Individuals can file the return for assessment year {{assessment_year}} at any time in the tax year. The "
                "timing changes the tax payable: filed from 1 July to 30 September - a rebate of 5% of the tax payable or "
                "BDT 25,000, whichever is less; 1 October to 31 December - no adjustment; 1 January to 31 March - "
                "additional tax of 2% or BDT 3,000, whichever is higher; 1 April to 30 June - additional tax of 5% or "
                "BDT 5,000, whichever is higher.",
                "To file in the window that suits you, please send the outstanding items by {{response_due_date}}: "
                "{{outstanding_items}}."]),
        ("h2", "4. Deadline reminder - company return"),
        _email("Reminder: {{client_name}} income tax return due {{filing_deadline}}",
               ["Dear {{client_contact_name}},",
                "The company's return for income year {{income_year}} (assessment year {{assessment_year}}) is due on "
                "{{filing_deadline}} (the 15th day of the ninth month after the income year ends; 15 March for a 30 June "
                "year end). Filing at least two months before the due date earns a rebate of 5% of the tax payable or "
                "BDT 25,000, whichever is less; filing after the due date adds 2% or BDT 25,000, whichever is higher.",
                "To file by {{target_filing_date}} we need the signed audited financial statements and {{outstanding_items}} "
                "by {{response_due_date}}."]),
        ("h2", "5. Deadline reminder - advance tax instalment"),
        _email("Reminder: advance tax instalment due {{instalment_due_date}}",
               ["Dear {{client_contact_name}},",
                "The next advance tax instalment of BDT {{instalment_amount}} is due on {{instalment_due_date}}. Instalments "
                "fall due on 15 September, 15 December, 15 March and 15 June. An unpaid instalment is added to the next one "
                "and interest may apply.",
                "Please send us the payment receipt once paid so we can credit it in the return."]),
        ("h2", "6. Deadline reminder - VAT return"),
        _email("Reminder: VAT return for {{vat_period}} due {{vat_return_due_date}}",
               ["Dear {{client_contact_name}},",
                "The VAT return ({{vat_form}}) for {{vat_period}} is due on {{vat_return_due_date}}. Quarterly returns are "
                "due within 15 days after the end of the quarter (20 days for government bodies, banks, insurers and nil "
                "returns); a monthly filer files on any day of the following month.",
                "Please send the sales and purchase registers, invoices, VDS certificates and import documents for the "
                "period by {{response_due_date}}."]),
        ("h2", "7. Deadline reminder - withholding tax return"),
        _email("Reminder: withholding tax return for {{withholding_quarter}} due {{withholding_return_due_date}}",
               ["Dear {{client_contact_name}},",
                "The quarterly withholding tax return for {{withholding_quarter}} is due on {{withholding_return_due_date}} "
                "(25 October, 25 January, 25 April and 25 July for the quarters ending September, December, March and June).",
                "Please send the payment list, challans and certificates issued for the quarter by {{response_due_date}}."]),
        ("h2", "8. Deadline reminder - RJSC annual filings"),
        _email("Reminder: {{client_name}} AGM and RJSC filings",
               ["Dear {{client_contact_name}},",
                "The company must hold its AGM by {{agm_due_date}} (one in every calendar year and not more than 15 months "
                "after the previous one). After the AGM, the annual return (Schedule X) is filed within 21 days and the "
                "audited accounts within 30 days.",
                "Please confirm the AGM date and send the register of members and any changes in directors or shares since "
                "the last return by {{response_due_date}}."]),
        ("h2", "9. Draft ready for review"),
        _email("{{client_name}} - draft {{document_list}} for your review",
               ["Dear {{client_contact_name}},",
                "Attached is the draft {{document_list}} for income year {{income_year}} (assessment year "
                "{{assessment_year}}). Tax payable: BDT {{tax_payable}}; already paid at source and in advance: BDT "
                "{{tax_paid}}; balance: BDT {{balance_payable}}.",
                "Please review it and let us have your approval or comments by {{review_due_date}}. We will file once "
                "you approve."]),
        ("h2", "10. Return filed"),
        _email("{{client_name}} - return filed for assessment year {{assessment_year}}",
               ["Dear {{client_contact_name}},",
                "We filed the {{document_list}} on {{filing_date}}. The acknowledgement slip and the filed copy are attached; "
                "please keep them with your records.",
                "Next dates to note: {{follow_up_deadlines}}."]),
        ("h2", "11. Notice received"),
        _email("{{client_name}} - notice from {{authority_name}}",
               ["Dear {{client_contact_name}},",
                "Thank you for sending the notice dated {{notice_date}} from {{authority_name}} about {{notice_subject}}. "
                "It requires a response by {{notice_response_due_date}}.",
                "What it means: {{notice_summary}}. What we need from you: {{outstanding_items}}, by {{response_due_date}}.",
                "Please do not reply to the authority directly before we have discussed it. Our fee for this work is "
                "{{fee_terms}}."]),
        ("h2", "12. Fee note"),
        _email("{{firm_name}} - fee note {{invoice_number}}",
               ["Dear {{client_contact_name}},",
                "Please find attached our fee note {{invoice_number}} for {{engagement_description}}: professional fee "
                "BDT {{fee_amount}}, VAT BDT {{vat_on_fee}}, total BDT {{invoice_total}}, payable by {{payment_due_date}}.",
                "Payment by bank transfer to: {{bank_details}}. If you deduct tax at source from this payment, please send "
                "us the certificate."]),
    ],
}

DOCUMENTS = [INTAKE, ENGAGEMENT, REQUESTS, EMAILS]
