---
scope: Intellectual property in Bangladesh – trademarks, patents (including the pharmaceutical exclusion and compulsory licences), industrial designs, copyright, geographical indications; registration timelines and terms, licensing and recordal, enforcement, and the tax/FX treatment of royalties
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; Trademarks Act 2009 ss.18, 20, 22, 24, 29, 42, 44-45 [V]; Bangladesh Patent Act 2023 ss.6, 28, 31, 36-41 [V]; Bangladesh Industrial Design Act 2023 s.15 [V]; Copyright Act 2023 s.22 [V]; Geographical Indication Products (Registration and Protection) Act 2013 [V title only]; LDC graduation deferral to 24 Nov 2029 [S-press]
---
# Intellectual property

## 1. Rules

### 1.1 Authorities
- **Department of Patents, Designs and Trademarks (DPDT)**, Ministry of Industries: trademarks, patents, designs, geographical indications.
- **Copyright Office**, Ministry of Cultural Affairs: copyright registration (optional – copyright arises automatically).
- Foreign owners file through a local agent (trademark or patent agent). Bangladesh is a Paris Convention member. The Madrid Protocol and PCT status is not yet in the KB `[verify]`.

### 1.2 Trademarks – Trademarks Act 2009 `[V]`
- **Registration**:
  - Covers goods or service classes (s.5).
  - The application is examined, then advertised (s.17).
  - **Opposition within 2 months** of advertisement (s.18(1)). The applicant must counter-state within 2 months of receiving the notice, or the application is treated as abandoned (s.18(2)).
  - Registration takes effect **from the application date**. The certificate is due within **150 working days** of filing if there are no defects or opposition (s.20).
- **Term** (s.22): **7 years**, then renewable for **10 years** at a time. A mark removed for non-payment can be restored within **1 year** of expiry.
- **Rights and validity**:
  - Registration gives exclusive use and infringement remedies (s.25).
  - **No infringement action on an unregistered mark** (s.24); only passing off.
  - After **7 years** from registration, validity is conclusive except for fraud, a s.8 bar or loss of distinctiveness (s.29).
- **Non-use**: a mark can be removed if not used in good faith for **5 years** after registration (s.42(1)(b)). Use by a **registered user** counts as the owner's use (s.44(2)).
- **Licensing**: register the licensee as a registered user (ss.44-45). The Government may refuse registered-user entries that lack anti-trafficking conditions (s.44(1) proviso). Assignments must be registered (s.40).
- **Pharma trap**: a mark may not use the name of a chemical element or compound (s.9). Drug brand names also go through DGDA approval.

### 1.3 Patents – Bangladesh Patent Act 2023 (Act 53 of 2023) `[V]`
- **Term** (s.28): **20 years** from the filing or priority date, kept alive by **annual fees**; restoration is possible for late fees.
- **Excluded subject matter** (s.6(1)), including:
  - discoveries; business methods, mental acts and **computer programs or algorithms as such**; methods of treatment and diagnosis;
  - plants and animals and biological material (except man-made micro-organisms); traditional knowledge;
  - **new forms or new uses of known substances** unless at least one new ingredient results. Salts, esters, ethers, polymorphs, metabolites, pure forms, particle sizes, isomers and their mixtures and complexes are deemed the **same substance**. This is the anti-evergreening rule.
  - Nuclear-energy inventions are not patentable (s.7).
- **Pharmaceutical and agrochemical products – s.6(2)**:
  - These are **excluded from patent protection** for as long as the TRIPS Council waiver for LDCs applies to Bangladesh. The Government may shorten or extend the period by gazette.
  - The WTO waiver runs to **1 Jan 2033** for LDCs, but ends for Bangladesh on graduation. The UN General Assembly **deferred Bangladesh's LDC graduation to 24 Nov 2029** (decision of 29 Oct 2026) `[S-press]` (#51).
  - **Planning date: pharma product patents cannot be enforced in Bangladesh before 24 Nov 2029** unless the Government notifies otherwise. Process patents and other fields are patentable now.
  - `calc_ip.pharma_product_patentable()`.
- **Procedure**: publication (s.17); pre-grant opposition (s.19) and post-grant opposition (s.20); request for examination (s.21); grant (s.24).
- **Assignments and licences** (s.31): must be in writing and **recorded** with the DG. They are **not effective against third parties until recorded**. Some restrictive licence conditions are void (s.31(4)).
- **Compulsory licences** (ss.36-41):
  - Grounds include public interest, anti-competitive practice, non-working or insufficient supply, refusal to license on reasonable terms, and essential facilities, which **include producing and marketing fixed-dose combination medicines**.
  - Government-use licences can be granted by notification (s.38).
  - **Compulsory licences to export patented pharmaceutical products** (s.39) follow the TRIPS Art. 31bis mechanism.
- **Cancellation** (s.32), **revocation** (s.33) and **withdrawal in the public interest** by Government gazette (s.34) `[V heading]`.

### 1.4 Industrial designs – Bangladesh Industrial Design Act 2023 `[V]`
- Registration of new or original designs (s.5).
- **Term** (s.15): **10 years** from the filing or priority date, renewable for **5 years up to 3 times**, so 25 years at most. `calc_ip.design_dates()`.
- Licences and assignments are recorded (ss.19-20). Infringement attracts administrative compensation (s.22) and court remedies (ss.23-26). The Act repealed the Patents and Designs Act 1911.

### 1.5 Copyright – Copyright Act 2023 `[V]`
- Arises automatically; registration with the Copyright Office is evidence.
- **Term**: published literary, dramatic, musical and artistic works last for the **author's life + 60 years** (s.22(1)). Other categories (films, sound recordings, photographs, works with a corporate author) have their own terms in ss.22-31 `[verify per category]`.
- Licences by the owner (s.45). Compulsory licences exist for unpublished or withheld works, translations and the visually impaired (ss.46-51).
- Software is protected as a literary work. Assign rights in employee and contractor agreements.

### 1.6 Geographical indications – GI Act 2013
- GIs are registered with DPDT (e.g. Jamdani, Hilsa). Foreign GIs are protected if registered `[verify detail]`.

### 1.7 Tax and foreign exchange on IP
- **Royalty and technical fee remittance**: a 6% cap per the 2020 royalty guideline, endorsement by Invest Bangladesh or the AD bank, and franchise fees paid over 3 years (`investment_entry_fdi.md` §1.6; `calc_fdi.royalty_fee_cap`).
- **Withholding** on royalties to non-residents (ITA s.119) and treaty caps (`nonresident_payments_treaties.md`). The deduction for royalties paid is capped under **s.55(e)** (`business_income_deductions.md`).
- **VAT**: royalties and technical services from abroad are imported services. The recipient pays VAT under reverse charge (`vat_vds_imported_services.md`).
- **Recordal matters for tax and FX**: banks and NBR ask for the registered licence or recordal. Patent licences are not effective against third parties until recorded (s.31).
- **Transfer pricing**: royalties to related parties fall under ITA transfer-pricing rules (`transfer_pricing_thin_cap.md`).

## 2. Calculations
- `tools/calc_ip.py`:
  - `trademark_dates(application_date, renewals)`, `trademark_opposition_deadline(adv_date)`;
  - `patent_expiry(date)`, `pharma_product_patentable(on_date, ldc_graduation)`;
  - `design_dates(date, renewals)`, `copyright_expiry_year(death_year)`.

## 3. Planning
- **File trademarks before launch**: the registration date is the filing date and there is no action on unregistered marks. File in every relevant class, including house marks and drug brand names, early, because DGDA brand approval and the trademark can diverge.
- **Pharma investor**:
  - product patents give no protection in Bangladesh until at least **24 Nov 2029**, so local generics of the investor's molecules are legal until then;
  - protect through trademarks, trade secrets, know-how licences, regulatory data and process patents;
  - file product applications now so they are ready after the waiver ends (check with patent counsel how pending pharma applications are handled);
  - the s.6(1) anti-evergreening rule limits secondary patents (salts, polymorphs).
- **Licensing to the Bangladesh subsidiary**: record the trademark registered user and the patent licence, keep the royalty at or below 6% of sales for FX endorsement, and align it with transfer pricing and the s.55(e) cap.
- **Renewal diary**: trademarks at 7 years, then every 10; designs at 10, 15, 20 and 25; patent annual fees.

## 4. Traps
- Using a mark for 5 years without registration: no infringement action is available.
- An unrecorded licence or assignment is not effective against third parties, and the bank or NBR may question royalty payments.
- Non-use for 5 years leads to removal. Make sure the licensee is a registered user.
- Assuming pharma product patents are enforceable after Nov 2026: graduation was deferred to Nov 2029.
- Claiming new salts, polymorphs or new uses as new inventions.

## 5. Examples
- Trademark filed 1 Dec 2026: protected from that date; renewal due by 1 Dec 2033, with restoration possible until 1 Dec 2034 (`trademark_dates("2026-12-01")`).
- Advertisement 31 Jan 2027: oppositions close 31 Mar 2027.
- Process patent filed 15 Mar 2027: expires 15 Mar 2047 if annual fees are paid.
- Design filed 1 Jan 2027 with 3 renewals: protected to 1 Jan 2052.

## 6. Conflicts
- #51 Pharma patent exclusion end date: s.6(2) ties it to the TRIPS LDC waiver (WTO: 1 Jan 2033 for LDCs). It ends on graduation, deferred to 24 Nov 2029 per press reports of the UNGA decision `[S-press]`. Confirm the UN resolution and any Government gazette under s.6(2) proviso.

## 7. Sources
- bdlaws: Trademarks Act 2009 (act-1010), Bangladesh Patent Act 2023 (act-1472), Bangladesh Industrial Design Act 2023 (act-1439), Copyright Act 2023 (act-1452), Geographical Indication Products Act 2013 (act-1136) `[V]`.
- LDC graduation deferral: BSS, bdnews24, Xinhua (29-30 Oct 2026) `[S-press]`. TRIPS transition commentary: SSRN, Journal of World Intellectual Property, TBS `[S-press]`.
