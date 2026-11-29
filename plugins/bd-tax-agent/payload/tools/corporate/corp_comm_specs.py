"""Client communication templates for corporate (RJSC) work (named corp_comm_specs to stay distinct from tools/communications/comm_specs.py): templates/corporate/communications/*.docx.

Edit here, then rebuild: python tools/corporate/build_templates.py
Same block types as template_specs.py, plus ("qa", [questions]) two-column form and
("email", name, subject, [body paragraphs]). Deadlines quoted come from domains/company_law_*.md.
"""

COMM_NOTE = ("TEMPLATE - adapt to the client and engagement before sending. Not legal advice; corporate documents are "
             "reviewed by legal counsel.")

SIGNOFF = ["Kind regards,", "{{preparer_name}}", "{{firm_name}} | {{preparer_email}} | {{preparer_phone}}"]
SECURE = ("Please do not send NID or passport copies, TINs or home addresses by ordinary email. Upload them through "
          "{{secure_upload_link}}.")

COMM_TEMPLATES = [
 {"id": "01_corporate_intake_questionnaire",
  "title": "Corporate Services - Client Intake Questionnaire",
  "use": "First step of every RJSC engagement; feeds the corporate intake workbook",
  "blocks": [
   ("p", "Client: {{client_name}}    Date sent: {{date_sent}}    Return by: {{response_due_date}}"),
   ("note", "Collect personal information (sections D-E) through the secure upload link only."),
   ("h", "A. What do you need?"),
   ("check", ["New private limited company", "New one person company (OPC)", "New public limited company",
              "Issue of new shares (allotment)", "Transfer of shares", "New director / director leaving",
              "Change of name, articles or registered office", "Increase of authorised capital",
              "AGM, annual return (Schedule X) and accounts filing", "Other: ______________________"]),
   ("h", "B. Company"),
   ("qa", ["Proposed or registered name (up to 3 choices for a new company)", "RJSC registration number (existing company)",
           "Registered office address", "Main business activities (objects)", "Authorised capital and nominal value per share",
           "Financial year-end", "Bank and branch for the company account", "Auditor (chartered accountant firm)"]),
   ("h", "C. Transaction"),
   ("qa", ["Effective date", "Shares involved: class, number, distinctive numbers, certificate numbers",
           "Price or consideration, and how it is paid (bank transfer, inward remittance)",
           "Is any party a non-resident or foreign national?", "Does the transferor live abroad (embassy attestation needed)?"]),
   ("h", "D. Directors (one row each)"),
   ("table", ["Full name", "Former names", "Residential address", "Nationality", "Occupation", "Other directorships", "TIN"], 4),
   ("h", "E. Shareholders (one row each)"),
   ("table", ["Full name", "Address", "Nationality", "Occupation", "Class", "Number of shares", "Amount paid per share"], 4),
   ("p", SECURE)]},

 {"id": "02_document_request_lists",
  "title": "Corporate Services - Document Request Lists",
  "use": "Sent with the questionnaire; one list per transaction",
  "blocks": [
   ("p", "Client: {{client_name}}    Transaction: {{transaction_label}}"),
   ("h", "New company"),
   ("check", ["NID or passport and photograph of each subscriber and director", "TIN certificate of each director",
              "Proof of the registered office (rent agreement or ownership papers)",
              "Non-resident subscriber: passport, address proof and the bank encashment certificate for the capital remitted",
              "Corporate subscriber: board resolution and certificate of incorporation"]),
   ("h", "Allotment of shares"),
   ("check", ["Latest memorandum and articles", "Register of members", "Bank statement or encashment certificate for the consideration",
              "Signed waivers from existing members (if the offer is not taken up)", "Valuation (non-resident investor) [verify need]"]),
   ("h", "Share transfer"),
   ("check", ["Original share certificate(s)", "Price agreement and proof of payment", "Transferor's NID/passport and TIN",
              "Transferee's NID/passport and TIN", "Non-resident party: valuation under FEID Circular 01/2026, tax clearance, "
              "AD bank documents", "Last audited accounts (for the fair-value check)"]),
   ("h", "Annual cycle"),
   ("check", ["Audited financial statements and auditors' report", "Directors' report", "Register of members as at the AGM",
              "Particulars of charges", "Date of the last AGM"]),
   ("p", SECURE)]},

 {"id": "03_email_templates",
  "title": "Corporate Services - Email Templates",
  "use": "Standard emails for each stage of an RJSC engagement",
  "blocks": [
   ("email", "Engagement start", "{{company_name}} - next steps for {{transaction_label}}",
    ["Dear {{client_name}},", "Thank you for asking us to handle {{transaction_label}}. Please return the attached questionnaire and "
     "documents by {{response_due_date}}.", SECURE] + SIGNOFF),
   ("email", "Signing pack", "{{company_name}} - documents for signature",
    ["Dear {{client_name}},", "The documents for {{transaction_label}} are attached for signature. They are drafts reviewed by legal "
     "counsel; please check names, numbers and dates before signing.", "Filing deadlines: {{follow_up_deadlines}}."] + SIGNOFF),
   ("email", "Transferor's RJSC appearance", "{{company_name}} - RJSC verification of your share transfer",
    ["Dear {{transferor_name}},", "Under section 38(3A) of the Companies Act 1994, RJSC asks the person transferring shares to "
     "confirm the transfer in person and re-sign. If you live abroad, the instrument and affidavit can instead be attested at a "
     "Bangladesh mission. Please tell us which applies so we can book the appointment."] + SIGNOFF),
   ("email", "Filed with RJSC", "{{company_name}} - filing completed",
    ["Dear {{client_name}},", "We have filed {{transaction_label}} with RJSC. The acknowledgement is attached. The next dates to "
     "diarise are: {{follow_up_deadlines}}."] + SIGNOFF),
   ("email", "Annual reminder", "{{company_name}} - AGM, annual return and accounts",
    ["Dear {{client_name}},", "The company's AGM must be held in this calendar year and within 15 months of the last one. After "
     "the AGM, the annual return (Schedule X) is due within 21 days and the audited accounts within 30 days. Please send the audited "
     "statements and confirm the AGM date."] + SIGNOFF)]},
]
