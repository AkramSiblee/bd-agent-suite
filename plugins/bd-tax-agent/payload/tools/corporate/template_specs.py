"""Content of the Bangladesh corporate (RJSC) Word templates in templates/corporate/*.docx.

Edit the text here, then rebuild: python tools/corporate/build_templates.py
Placeholders use {{snake_case}}; tools/corporate/generate.py fills them from the corporate intake workbook.
Law cited is limited to sections tagged [V] in domains/company_law_formation.md,
company_law_governance_reporting.md and company_law_ownership_change.md (Companies Act 1994 as amended to
Act 24 of 2020, Bangla text). RJSC form numbers are the ones on the RJSC return-filing page [V-office].
Anything not confirmed is marked [verify] in a preparer note, never in the operative text.

Block types: ("h", text) heading | ("p", text) paragraph | ("res", text) numbered resolution |
("note", text) preparer note (italic, dropped by the generator unless --keep-notes) |
("table", headers, n_blank_rows) blank table | ("data", headers, source, keys) table filled by the
generator from an intake sheet (source = directors | shareholders | transactions; blank rows in the template) |
("sig", [signer lines]) signature lines | ("check", [items]) checklist | ("break",) page break.
A block may end with {"only": [company types]} (private, public, opc); the generator drops it for other types.
"""

REVIEW_NOTE = ("DRAFT - for review by legal counsel before signing or filing. Prepared from the corporate intake; "
               "check every name, number and date against the company's records.")
FOOTER = ("Proprietary - all rights reserved. Use limited to authorized clients under a signed Client "
          "Licence Agreement. Template version {version}.")

HEAD = [("p", "{{company_name}}"),
        ("p", "Registration No. {{registration_number}} | Registered office: {{registered_office_address}}"),
        ("p", "A {{company_type_text}} incorporated under the Companies Act 1994")]

BOARD_OPEN = [("p", "Minutes of the meeting of the Board of Directors held on {{meeting_date}} at {{meeting_time}} at "
                    "{{meeting_place}}."),
              ("p", "Present: {{director_names}}. In the chair: {{chair_name}}."),
              ("p", "The chair confirmed that a quorum was present under the articles of association and that notice of "
                    "the meeting had been given to every director."),
              ("note", "Board quorum and notice come from the company's articles (Schedule 1 applies where the articles "
                       "do not exclude it, s.18). Check the articles before the meeting.")]
INTEREST = ("p", "Each director declared any interest in the business of the meeting as required by s.130; an "
                 "interested director did not vote on that item.")
CLOSE = ("p", "There being no other business, the meeting closed with a vote of thanks to the chair.")
CHAIR_SIG = ("sig", ["Chairman: {{chair_name}}  Date: {{meeting_date}}"])
DIR_SIG = ("sig", ["{{director_1_name}}", "{{director_2_name}}"])

DIR_HEADS = ["Name", "Former name(s)", "Residential address", "Nationality", "Occupation", "Other directorships",
             "Designation", "Date of appointment"]
DIR_KEYS = ["Name", "Former name", "Residential address", "Nationality", "Occupation", "Other directorships",
            "Designation", "Date of appointment"]
SH_HEADS = ["Folio", "Name", "Address", "Nationality", "Occupation", "Class", "Number of shares", "Amount paid per share"]
SH_KEYS = ["Folio", "Name", "Address", "Nationality", "Occupation", "Class", "Number of shares", "Amount paid per share"]
TX_HEADS = ["Type", "Date", "From", "To", "Class", "Number of shares", "Distinctive nos. from", "Distinctive nos. to",
            "Certificate no.", "Consideration (BDT)"]
TX_KEYS = ["Type", "Date", "From", "To", "Class", "Number of shares", "Distinctive from", "Distinctive to",
           "Certificate no.", "Consideration"]

TEMPLATES = [
 {"id": "01_first_board_meeting_minutes",
  "title": "Minutes of the First Meeting of the Board of Directors",
  "use": "Right after incorporation (company_law_formation 1.7)",
  "blocks": HEAD + BOARD_OPEN + [
   ("h", "1. Certificate of incorporation and constitution"),
   ("res", "The certificate of incorporation dated {{incorporation_date}}, the memorandum and the articles of association "
           "as registered with the Registrar of Joint Stock Companies and Firms (RJSC) were placed before the meeting and noted."),
   ("h", "2. Chairman and managing director"),
   ("res", "{{chair_name}} is elected chairman of the Board, and {{managing_director_name}} is appointed managing director "
           "on the terms to be approved by the Board."),
   ("note", "Public company (or its private subsidiary): a managing director may not be appointed for more than 5 years at a "
            "time (s.110) and holding a second MD post needs general-meeting consent (s.109).", {"only": ["public"]}),
   ("h", "3. Registered office"),
   ("res", "The registered office of the company is confirmed at {{registered_office_address}}. Notice of the situation of the "
           "registered office (Form VI) is to be filed with RJSC within 28 days (s.77(2)), if not filed with the registration documents."),
   ("h", "4. Directors' consents and particulars"),
   ("res", "The written consents of the directors to act (Form IX) and the particulars of directors (Form XII) are confirmed as "
           "filed or to be filed with RJSC: Form IX within 30 days of appointment (s.93(2)) and Form XII within 14 days of any "
           "change (s.115(2))."),
   ("note", "Form XII: the RJSC return-filing page says 15 days; the Act says 14. Use 14 [verify]."),
   ("h", "5. Bank account"),
   ("res", "An account is to be opened in the name of the company with {{bank_name}}, {{bank_branch}} branch; the bank's "
           "account-opening resolution in its own form is adopted; signing authority: {{signing_authority}}."),
   ("h", "6. Share certificates and registers"),
   ("res", "Share certificates in the form annexed are approved and are to be issued to the subscribers within 90 days of "
           "allotment (s.158(1)). The register of members (s.34), the register of directors, managers and managing agents (s.115), "
           "the register of charges (s.174), the minute books (s.89), the register of contracts in which directors are interested "
           "(s.130(3)) and the books of account (s.181) are to be kept at the registered office."),
   ("h", "7. Financial year"),
   ("res", "The financial year of the company ends on {{financial_year_end}} in each year."),
   ("note", "A 30 June year-end matches the income year (ITA 2023). The financial year may not exceed 15 months (s.183(4))."),
   ("h", "8. Auditor"),
   ("res", "{{auditor_name}}, Chartered Accountants, is appointed first auditor of the company to hold office until the "
           "conclusion of the first annual general meeting, at a fee of BDT {{auditor_fee}}, subject to the auditor's written "
           "consent. The company is to notify the auditor within 7 days, and the auditor to file Form 23B with RJSC within 30 days."),
   ("note", "The power of the directors to appoint the first auditor and its time limit are in s.210, which the knowledge base "
            "records only for later appointments [verify s.210(1) wording]. The auditor must be a chartered accountant (s.212)."),
   ("h", "9. Tax and other registrations"),
   ("res", "The managing director is authorised to obtain the company's e-TIN, VAT BIN or turnover-tax enlistment, trade licence "
           "and any other licence the business needs, and to sign the applications."),
   ("h", "10. Statutory meeting", {"only": ["public"]}),
   ("res", "The statutory meeting is to be held between 30 and 180 days after the company becomes entitled to commence business, "
           "with the statutory report sent to members 21 days before and filed with RJSC (Form VII), s.83.", {"only": ["public"]}),
   INTEREST, CLOSE, CHAIR_SIG]},

 {"id": "02_consent_to_act_director",
  "title": "Consent to Act as Director (particulars for RJSC Form IX)",
  "use": "Every new director; filed within 30 days of appointment (s.93(2))",
  "blocks": HEAD + [
   ("p", "To the Board of Directors of {{company_name}}"),
   ("p", "I, {{new_director_name}}, of {{new_director_address}}, nationality {{new_director_nationality}}, occupation "
         "{{new_director_occupation}}, consent to act as a director of the company with effect from {{effective_date}}."),
   ("p", "I confirm that I am a natural person (s.90(3)); that I am not disqualified under s.94 (found of unsound mind by a court, "
         "an undischarged insolvent, an applicant to be adjudged insolvent, in arrears of calls for 180 days, or a minor); and that, "
         "if the articles require qualification shares, I will take them within 60 days of appointment or the shorter time in the "
         "articles (s.97(1))."),
   ("p", "I understand that until this consent is filed with RJSC within 30 days of my appointment I may not act as a director (s.93(2))."),
   ("note", "File through app.roc.gov.bd as Form IX. A directorship is on the PSR list: the new director needs proof of return "
            "submission (ITA s.264, returns_tin_psr_deadlines.md)."),
   ("sig", ["{{new_director_name}}  Date: {{effective_date}}"])]},

 {"id": "03_form_xii_particulars_of_directors",
  "title": "Particulars of Directors, Manager and Managing Agent (data sheet for RJSC Form XII)",
  "use": "At incorporation and within 14 days of any change (s.115(2))",
  "landscape": True,
  "blocks": HEAD + [
   ("p", "Particulars as at {{effective_date}} (register under s.115(1)):"),
   ("data", DIR_HEADS, "directors", DIR_KEYS),
   ("p", "Change reported: {{director_change_text}}"),
   ("note", "Enter the data on app.roc.gov.bd; this sheet is the working copy kept with the minute book. The RJSC page gives 15 days "
            "for Form XII; the Act gives 14 [verify]."),
   ("sig", ["Managing director / director: {{managing_director_name}}"])]},

 {"id": "04_board_resolution_allotment",
  "title": "Resolution of the Board of Directors - Allotment of Shares",
  "use": "Further issue of shares within the authorised capital (company_law_ownership_change 1.2)",
  "blocks": HEAD + BOARD_OPEN + [
   ("h", "Offer to existing members"),
   ("res", "The Board noted that the new shares were offered to all existing members in proportion to the paid-up capital held by "
           "them, by notice dated {{offer_notice_date}} giving at least 15 days to accept, and that the offer was accepted, "
           "declined or waived in writing as recorded (s.155(1))."),
   ("note", "s.155(2) says the shares may also be offered to others 'in any manner'; how it qualifies the rights offer is unsettled. "
            "Get a written waiver from every member before allotting to an outsider [verify]."),
   ("h", "Allotment"),
   ("res", "{{number_of_shares}} {{share_class}} shares of BDT {{nominal_value}} each are allotted to {{allottee_name}} for "
           "{{consideration}}, credited as fully paid on receipt of the consideration, numbered {{distinctive_from}} to "
           "{{distinctive_to}}."),
   ("data", TX_HEADS, "transactions", TX_KEYS),
   ("res", "The name of the allottee is entered in the register of members (s.34), share certificate No. {{certificate_number}} is "
           "to be issued within 90 days of allotment (s.158(1)), and the return of allotment (Form XV) is to be filed with RJSC "
           "within 60 days (s.151(1))."),
   ("note", "Non-cash consideration: file the stamped contract with Form XV (s.151). A non-resident allottee pays through an AD bank "
            "and needs an encashment certificate (forex_fdi_repatriation.md). If the issue exceeds the authorised capital, pass the "
            "capital increase first (template 12)."),
   INTEREST, CLOSE, CHAIR_SIG]},

 {"id": "05_return_of_allotment_particulars",
  "title": "Return of Allotment (data sheet for RJSC Form XV)",
  "use": "Within 60 days of an allotment (s.151(1))",
  "landscape": True,
  "blocks": HEAD + [
   ("p", "Allotment made on {{effective_date}}: number and nominal value of the shares, the names, addresses and nationality of "
         "the allottees, and the amount paid or due on each share (s.151(1))."),
   ("data", TX_HEADS, "transactions", TX_KEYS),
   ("data", SH_HEADS, "shareholders", SH_KEYS),
   ("note", "Non-cash consideration needs the stamped contract and, for immovable property, the sale deed (s.151)."),
   ("sig", ["Director: {{director_1_name}}"])]},

 {"id": "06_members_waiver_of_pre_emption",
  "title": "Waiver of the Right to New Shares (s.155)",
  "use": "Existing member gives up the pro-rata offer so that shares can go to a new investor",
  "blocks": HEAD + [
   ("p", "To the Board of Directors of {{company_name}}"),
   ("p", "I, {{shareholder_1_name}}, the holder of shares in the company, have received the offer dated {{offer_notice_date}} of "
         "new {{share_class}} shares in proportion to my holding (s.155(1)). I decline the offer and agree that the Board may allot "
         "the shares to {{allottee_name}}. I waive the remainder of the 15-day offer period."),
   ("note", "One waiver per existing member; keep the signed waivers with the allotment resolution."),
   ("sig", ["{{shareholder_1_name}}  Date: {{effective_date}}"])]},

 {"id": "07_share_transfer_instrument",
  "title": "Instrument of Transfer of Shares (RJSC Form 117)",
  "use": "Transfer of existing shares (s.38); stamped before registration",
  "blocks": HEAD + [
   ("p", "I, {{transferor_name}}, of {{transferor_address}} (the transferor), in consideration of BDT {{transfer_price}} paid to "
         "me by {{transferee_name}}, of {{transferee_address}} (the transferee), transfer to the transferee {{number_of_shares}} "
         "{{share_class}} shares of BDT {{nominal_value}} each, numbered {{distinctive_from}} to {{distinctive_to}}, in "
         "{{company_name}}, to hold them on the conditions on which I held them; and I, the transferee, agree to take the shares "
         "on those conditions."),
   ("p", "Stamp duty paid: BDT {{stamp_duty_amount}} (1.5% of the consideration, Stamp Act Schedule I)."),
   ("note", "The company may register a transfer only on a proper instrument, duly stamped and executed by both parties, with the "
            "share certificate (s.38(3)). Stamp duty is computed by calc_company_law.share_transfer_costs. The transfer price for "
            "the transferor's capital gain is the higher of the consideration and fair market value (ITA s.58)."),
   ("sig", ["Transferor: {{transferor_name}}  Date: {{effective_date}}", "Witness: name, address",
            "Transferee: {{transferee_name}}  Date: {{effective_date}}", "Witness: name, address"])]},

 {"id": "08_board_resolution_approve_transfer",
  "title": "Resolution of the Board of Directors - Registration of Share Transfer",
  "use": "Board approves and registers a transfer (s.38)",
  "blocks": HEAD + BOARD_OPEN + [
   ("res", "The instrument of transfer dated {{effective_date}} of {{number_of_shares}} {{share_class}} shares numbered "
           "{{distinctive_from}} to {{distinctive_to}} from {{transferor_name}} to {{transferee_name}}, duly stamped and executed "
           "by both parties, together with share certificate No. {{old_certificate_number}}, was placed before the meeting."),
   ("res", "The Board confirmed that the restrictions on transfer in the articles (including any right of pre-emption of existing "
           "members) have been complied with or waived in writing."),
   ("res", "The transfer is approved and registered, subject to completion of the RJSC verification of the transferor's signature "
           "under s.38(3A): the transferor appears in person at RJSC, or, if a foreign national or living abroad, sends the instrument "
           "and affidavit attested by a Bangladesh mission, or the Registrar sends a commission."),
   ("res", "The register of members is updated (s.34), share certificate No. {{certificate_number}} is to be issued to the transferee "
           "within 90 days of registration (s.158(1)), and the transfer is to be shown in the next annual return (s.36)."),
   ("data", TX_HEADS, "transactions", TX_KEYS),
   ("note", "Refusing a transfer: notice to both parties within 30 days of lodging (s.38(4)). Non-resident transferor: the transfer "
            "cannot be registered until the capital gains tax is paid (ITA s.119(4)); FEID Circular 01/2026 fair-value and tax-clearance "
            "steps apply. OPC: shares may go only to one natural person (s.392H)."),
   INTEREST, CLOSE, CHAIR_SIG]},

 {"id": "09_transferor_affidavit",
  "title": "Affidavit of the Transferor (supporting the share transfer, s.38(3A))",
  "use": "Filed at RJSC with the transfer instrument",
  "blocks": HEAD + [
   ("p", "I, {{transferor_name}}, of {{transferor_address}}, solemnly affirm:"),
   ("res", "I am the registered holder of {{number_of_shares}} {{share_class}} shares numbered {{distinctive_from}} to "
           "{{distinctive_to}} in {{company_name}}."),
   ("res", "I have transferred those shares to {{transferee_name}} for BDT {{transfer_price}} by the instrument of transfer dated "
           "{{effective_date}}, which I signed of my own free will."),
   ("res", "The shares are free of any charge, lien or claim known to me, and I have not transferred them to anyone else."),
   ("res", "I will appear before the Registrar to confirm the transfer and re-sign as required by s.38(3A)."),
   ("note", "RJSC prescribes the affidavit content and stamp value in practice; the Act names the affidavit only. Check the current "
            "RJSC format before swearing [verify]. A transferor abroad has it attested by a Bangladesh mission."),
   ("sig", ["Deponent: {{transferor_name}}", "Sworn before: Notary Public / Magistrate, date and seal"])]},

 {"id": "10_director_resignation_and_board_acceptance",
  "title": "Resignation of Director and Board Resolution Accepting it",
  "use": "Director leaves; Form XII within 14 days (s.115(2))",
  "blocks": HEAD + [
   ("h", "Letter of resignation"),
   ("p", "To the Board of Directors of {{company_name}}: I, {{resigning_director_name}}, resign as a director of the company with "
         "effect from {{resignation_date}}."),
   ("sig", ["{{resigning_director_name}}"]),
   ("break",)] + BOARD_OPEN + [
   ("h", "Resolution"),
   ("res", "The resignation of {{resigning_director_name}} as a director with effect from {{resignation_date}} is accepted, and the "
           "register of directors is updated (s.115(1))."),
   ("res", "Particulars of the change (Form XII) are to be filed with RJSC within 14 days (s.115(2)), and the company's bank and "
           "other counterparties are to be told of the change in signatories."),
   ("note", "Resignation follows the articles. Check that the board still meets the minimum number of directors (private 2, public 3, "
            "s.90). Removing a director against their will needs a special resolution in general meeting (s.106)."),
   CLOSE, CHAIR_SIG]},

 {"id": "11_notice_of_general_meeting",
  "title": "Notice of Extraordinary General Meeting (special resolution)",
  "use": "Calling an EGM to pass a special resolution (ss.85, 87)",
  "blocks": HEAD + [
   ("p", "Notice is given that an extraordinary general meeting of the members of {{company_name}} will be held on "
         "{{meeting_date}} at {{meeting_time}} at {{meeting_place}} to consider and, if thought fit, pass the following resolution "
         "as a special resolution:"),
   ("p", "\"{{special_resolution_text}}\""),
   ("p", "A member entitled to attend and vote may appoint a proxy to attend and vote instead of them. Documents relating to the "
         "business of the meeting may be inspected at the registered office during business hours until the meeting."),
   ("p", "By order of the Board. Date of notice: {{notice_date}}."),
   ("note", "At least 21 days' written notice is needed for a special resolution (s.85(1), s.87); shorter notice only with the "
            "written consent of members holding at least 95% of the voting power (all members for an AGM). All EGM business is "
            "special business; quorum: private company with 6 or fewer members - 2, more than 6 - 3, other companies - 5 "
            "(s.85(2), unless the articles say otherwise)."),
   ("sig", ["{{company_secretary_name}}, for the Board"])]},

 {"id": "12_special_resolution",
  "title": "Special Resolution of the Members",
  "use": "Alteration of articles (s.20), change of name (s.11(6)), other special business; Form VIII within 15 days (s.88)",
  "blocks": HEAD + [
   ("p", "At the extraordinary general meeting of the members of {{company_name}} held on {{meeting_date}} at {{meeting_place}}, "
         "of which not less than 21 days' notice specifying the intention to propose the resolution as a special resolution was "
         "duly given, the following special resolution was passed by not less than three-fourths of the members entitled to vote "
         "who voted in person or by proxy (s.87):"),
   ("res", "{{special_resolution_text}}"),
   ("p", "Certified true copy. A printed or typed copy of this resolution is to be filed with RJSC (Form VIII) within 15 days of "
         "its passing (s.88(1))."),
   ("note", "Change of name: special resolution plus the Registrar's written approval; a new certificate of incorporation follows "
            "(s.11(6)-(8)). Alteration of objects in the memorandum: special resolution plus court confirmation (s.12). Increase of "
            "authorised capital is by resolution in general meeting as the articles allow (s.53), with Form IV within 15 days (s.56) - "
            "use template 13. Removal of a director: special resolution (s.106)."),
   ("sig", ["Chairman of the meeting: {{chair_name}}", "Certified by: {{company_secretary_name}}"])]},

 {"id": "13_resolution_increase_authorised_capital",
  "title": "Resolution of the Members - Increase of Authorised Share Capital",
  "use": "Capital increase (s.53); notice to RJSC on Form IV within 15 days (s.56)",
  "blocks": HEAD + [
   ("p", "At the general meeting of the members of {{company_name}} held on {{meeting_date}} at {{meeting_place}}, the following "
         "resolution was passed:"),
   ("res", "The authorised share capital of the company is increased from BDT {{authorised_capital_old}} to BDT "
           "{{authorised_capital_new}} by the creation of additional shares of BDT {{nominal_value}} each, ranking equally with the "
           "existing shares, and clause V of the memorandum of association and the corresponding article are altered accordingly."),
   ("note", "s.53 allows the increase by resolution in general meeting if the articles authorise it. The kind of resolution the "
            "articles require (ordinary or special) and the change to the capital clause of the memorandum should be checked; a "
            "special resolution also needs Form VIII. RJSC charges a fee on the increase [verify RJSC practice]; articles stamp "
            "duty may rise with the band (calc_company_law.articles_stamp_duty) [verify]."),
   ("p", "Notice of the increase is to be filed with RJSC on Form IV within 15 days (s.56(1)); fine up to BDT 200 a day (s.56(3))."),
   ("sig", ["Chairman of the meeting: {{chair_name}}"])]},

 {"id": "14_agm_notice",
  "title": "Notice of Annual General Meeting",
  "use": "Every AGM (s.81); 21 days' notice (s.85(1))",
  "blocks": HEAD + [
   ("p", "Notice is given that the {{agm_number}} annual general meeting of {{company_name}} will be held on {{meeting_date}} at "
         "{{meeting_time}} at {{meeting_place}} to transact the following business:"),
   ("res", "To receive, consider and adopt the audited financial statements for the year ended {{accounts_period_end}}, together "
           "with the reports of the directors and the auditors."),
   ("res", "To declare a dividend: {{dividend_text}}."),
   ("res", "To elect directors in place of those retiring by rotation.", {"only": ["public"]}),
   ("res", "To elect or re-elect directors as the articles require.", {"only": ["private"]}),
   ("res", "To appoint auditors for the year ending {{next_period_end}} and fix their remuneration."),
   ("res", "To transact any other business with the permission of the chair."),
   ("p", "A member entitled to attend and vote may appoint a proxy. By order of the Board. Date of notice: {{notice_date}}."),
   ("note", "AGM once in every calendar year, not more than 15 months after the last one; the first within 18 months of "
            "incorporation (s.81). Accounts must run to a date not more than 9 months before the AGM (s.183(2)). Shorter notice "
            "needs the written consent of all members (s.85(1)). Members holding at least 5% of the capital may propose agenda items. "
            "Deadline: calc_company_law.agm_deadline."),
   ("sig", ["{{company_secretary_name}}, for the Board"])]},

 {"id": "15_agm_minutes",
  "title": "Minutes of the Annual General Meeting",
  "use": "Record of the AGM; feeds the Schedule X return and the accounts filing",
  "blocks": HEAD + [
   ("p", "Minutes of the {{agm_number}} annual general meeting held on {{meeting_date}} at {{meeting_time}} at {{meeting_place}}."),
   ("p", "Present: the members listed in the attendance register, in person or by proxy. In the chair: {{chair_name}}. The chair "
         "declared that a quorum was present and that the notice had been duly given."),
   ("res", "The audited financial statements for the year ended {{accounts_period_end}}, with the directors' report and the "
           "auditors' report (which was read at the meeting, s.183(3)), were received, considered and adopted."),
   ("res", "Dividend: {{dividend_text}}."),
   ("res", "Directors: {{director_election_text}}."),
   ("res", "{{auditor_name}}, Chartered Accountants, were appointed auditors until the conclusion of the next AGM at a fee of BDT "
           "{{auditor_fee}}. The company is to notify them within 7 days and they are to file Form 23B with RJSC within 30 days (s.210)."),
   ("p", "Follow-up filings: annual return (Schedule X) within 21 days of this meeting (s.36); three copies of the audited balance "
         "sheet and profit and loss account within 30 days (s.190(1))."),
   ("note", "A retiring auditor is reappointed unless disqualified, unwilling or replaced by a resolution with special notice; removal "
            "only for death, incapacity, disqualification or dishonesty (s.210(3) proviso)."),
   CLOSE, CHAIR_SIG]},

 {"id": "16_schedule_x_annual_return_particulars",
  "title": "Annual Return - Schedule X (data sheet)",
  "use": "Within 21 days after the AGM (s.36); first within 18 months of incorporation",
  "landscape": True,
  "blocks": HEAD + [
   ("p", "Annual return made up to the date of the annual general meeting held on {{meeting_date}}."),
   ("h", "Summary of share capital"),
   ("p", "Authorised capital: BDT {{authorised_capital_new}}. Shares taken up and amount called and paid: as per the register "
         "of members below. Date the last AGM should have been held: {{last_agm_due_date}}; held on: {{last_agm_date}}."),
   ("h", "List of members (past and present since the last return)"),
   ("data", SH_HEADS, "shareholders", SH_KEYS),
   ("h", "Transfers since the last return"),
   ("data", TX_HEADS, "transactions", TX_KEYS),
   ("h", "Directors, manager and auditors"),
   ("data", DIR_HEADS, "directors", DIR_KEYS),
   ("p", "Auditors: {{auditor_name}}. Debts secured by registrable charges: {{charges_text}}."),
   ("p", "Certificate: the company has not, since the date of the last return, issued any invitation to the public to subscribe "
         "for its shares or debentures, and, if the number of members exceeds 50, the excess consists of employees.",
    {"only": ["private"]}),
   ("note", "Signed by the managing director and one director (or a director and the manager or secretary), s.36(3). Fine up to "
            "BDT 200 a day (s.36(5)). A missed AGM shows on the return (s.36(2))."),
   ("sig", ["Managing director: {{managing_director_name}}", "Director: {{director_2_name}}"])]},

 {"id": "17_share_certificate",
  "title": "Share Certificate",
  "use": "Within 90 days of allotment or registration of a transfer (s.158(1))",
  "blocks": [
   ("p", "{{company_name}}"),
   ("p", "Incorporated under the Companies Act 1994 | Registration No. {{registration_number}}"),
   ("h", "Certificate No. {{certificate_number}}"),
   ("p", "This is to certify that {{holder_name}} is the registered holder of {{number_of_shares}} fully paid {{share_class}} "
         "shares of BDT {{nominal_value}} each, numbered {{distinctive_from}} to {{distinctive_to}} inclusive, in the above-named "
         "company, subject to its memorandum and articles of association."),
   ("p", "Given on {{effective_date}}."),
   ("note", "A common seal is no longer required (Companies (Amendment) Act 2020); sign as the articles provide, usually two directors."),
   DIR_SIG]},

 {"id": "18_statutory_registers",
  "title": "Statutory Registers",
  "use": "Kept at the registered office (ss.34, 115, 174, 89, 130(3))",
  "landscape": True,
  "blocks": HEAD + [
   ("h", "Register of members (s.34)"),
   ("data", SH_HEADS, "shareholders", SH_KEYS),
   ("h", "Register of share allotments and transfers"),
   ("data", TX_HEADS, "transactions", TX_KEYS),
   ("h", "Register of directors, managers and managing agents (s.115)"),
   ("data", DIR_HEADS, "directors", DIR_KEYS),
   ("h", "Register of charges (s.174)"),
   ("table", ["Date created", "Description of property charged", "Amount secured (BDT)", "Charge holder",
              "Form XVIII filed on", "Date satisfied / Form XXVIII"], 5),
   ("h", "Register of contracts in which directors are interested (s.130(3))"),
   ("table", ["Date", "Director", "Nature of interest", "Contract", "Board approval date"], 4),
   ("note", "Charges not filed within 21 days of creation are void against the liquidator and creditors (s.159(1)). Members may "
            "inspect the minute books of general meetings (s.89).")]},

 {"id": "19_opc_nominee_consent",
  "title": "Consent of Nominee (One Person Company)",
  "use": "OPC formation or change of nominee (s.392B)",
  "blocks": HEAD + [
   ("p", "I, {{nominee_name}}, of {{nominee_address}}, consent to be named as nominee of {{sole_member_name}}, the sole member of "
         "{{company_name}}, and to become the member of the company on the death, incapacity or unsoundness of mind of the member "
         "(s.392B(3))."),
   ("p", "I understand that my consent is recorded in the memorandum, the articles and the register, and that I may withdraw it "
         "and the member may change the nominee, with notice to the Registrar (s.392B)."),
   ("note", "OPC limits: paid-up capital BDT 25 lakh to 5 crore and preceding-year turnover BDT 1 crore to 50 crore (s.392C; "
            "calc_company_law.opc_check). One OPC per person (s.392B(2))."),
   ("sig", ["Nominee: {{nominee_name}}  Date: {{effective_date}}", "Sole member: {{sole_member_name}}"])]},

 {"id": "20_board_resolution_registered_office_change",
  "title": "Resolution of the Board of Directors - Change of Registered Office",
  "use": "Move within Bangladesh; Form VI within 28 days (s.77(2))",
  "blocks": HEAD + BOARD_OPEN + [
   ("res", "The registered office of the company is moved from {{registered_office_address}} to {{new_registered_office_address}} "
           "with effect from {{effective_date}}."),
   ("res", "Notice of the change (Form VI) is to be filed with RJSC within 28 days (s.77(2)); the trade licence, VAT BIN, e-TIN "
           "records, bank and letterhead are to be updated."),
   ("note", "Fine up to BDT 200 a day for default (s.77(4)). Updating the address on the VAT and income-tax registrations has its "
            "own NBR procedure (vat_turnover_tax_enlistment.md, returns_tin_psr_deadlines.md)."),
   CLOSE, CHAIR_SIG]},

 {"id": "21_closing_checklists",
  "title": "Closing Checklists",
  "use": "Step list for each transaction; tick before closing the file",
  "blocks": HEAD + [
   ("h", "Incorporation (private company)"),
   ("check", ["Name clearance obtained (valid 30 days) - BDT 500 per name", "Memorandum and articles in the RJSC format; stamp duty paid",
              "Forms I, VI, IX, X and XII filed with the registration application", "Certificate of incorporation received",
              "First board meeting held (template 01)", "Share certificates issued within 90 days (s.158)",
              "Statutory registers opened (template 18)", "e-TIN, VAT BIN / enlistment, trade licence, bank account",
              "First AGM diarised within 18 months of incorporation (s.81)"], {"only": ["private", "public"]}),
   ("check", ["Statutory meeting and report diarised (s.83, Form VII)", "Form XIV / prospectus requirements before commencing business (s.150) [verify]"],
    {"only": ["public"]}),
   ("h", "Incorporation (one person company)", {"only": ["opc"]}),
   ("check", ["Name with 'One Person Company' or 'OPC' (s.11A)", "Nominee consent (template 19)",
              "Paid-up capital within BDT 25 lakh - 5 crore (s.392C)", "Forms I, VI, IX and XII filed",
              "Board meeting diarised at least once in each half calendar year (s.392F)",
              "Accounts to RJSC within 180 days of the year-end (s.392I)"], {"only": ["opc"]}),
   ("h", "Allotment of shares"),
   ("check", ["Authorised capital sufficient (else template 13 and Form IV within 15 days)",
              "Pro-rata offer to members with 15 days, or written waivers (s.155; template 06)",
              "Consideration received (AD bank encashment certificate for a non-resident)", "Board resolution (template 04)",
              "Form XV within 60 days (s.151)", "Certificates within 90 days (s.158)", "Register of members updated"]),
   ("h", "Share transfer"),
   ("check", ["Articles: pre-emption and board consent checked", "Instrument (Form 117) executed by both parties and stamped at 1.5%",
              "Transferor's capital gains computed (calc_company_law.share_transfer_costs)",
              "Non-resident: FEID 01/2026 valuation, tax clearance, s.119(4) tax paid", "RJSC filing with affidavit; transferor "
              "re-signs in person or by embassy attestation (s.38(3A))", "Board resolution (template 08)",
              "New certificate within 90 days", "Director changes: Form IX (30 days) and Form XII (14 days)", "Shown in the next Schedule X"]),
   ("h", "Annual cycle"),
   ("check", ["Audit completed by a chartered accountant", "AGM within the calendar year and 15 months of the last (s.81)",
              "Accounts period not more than 9 months before the AGM (s.183(2))", "Schedule X within 21 days of the AGM (s.36)",
              "Audited accounts (3 copies) within 30 days of the AGM (s.190)", "Auditor appointed; Form 23B within 30 days",
              "Company income-tax return by the 15th day of the 9th month after year-end (ITA s.170(2))"]),
   ("note", "Late RJSC filings: BDT 500 per year or part up to 3 years, 700 per year beyond (calc_company_law.filing_fee) - the late "
            "fee does not remove the fine (s.350).")]},
]
