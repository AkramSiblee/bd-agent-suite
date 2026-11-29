# Bangladesh Tax Knowledge Base

> **Proprietary - all rights reserved.** Copyright (c) 2026 AkramSiblee. Use is limited to authorized clients under a signed Client Licence Agreement; copying, redistribution or resale is not permitted. See `LICENSE`.

Topic-organized knowledge base for a Bangladesh tax-planning agent (income tax, VAT and supplementary duty, customs, excise, land/stamp/local levies, foreign-exchange interaction, company law). Built to mirror the Canadian agent: same rules file, same 7-section domain format, same tags, same calculators/tests/source-monitor pattern.

**Clients:** updates arrive automatically through the BD Agent Suite plugin; see `UPDATING.md`.

## Layout
- `docs/USER_GUIDE.md` – one-page guide for users: what the agent covers, how to ask, tags, reports, updates, limits.
- `AGENT.md` – answer rules, update procedure, monitoring, request handling, annual company engine, report standards. `CLAUDE.md` points to it.
- `domains/` – 61 topic files (rules, calculations, planning, traps, examples, conflicts, sources)
- `scenarios/` – 14 worked scenarios whose figures are produced by the calculators
- `reference/` – `withholding_rules_2026.md`, `dtaa_list_and_rates.md`, `rates_by_assessment_year.json`, rate/threshold/withholding/excise/customs CSVs, `corporate_rates_by_ay.csv`, `company_filings_calendar.csv` (RJSC filings, deadlines, fees), `depreciation_rates_third_schedule.csv` and `deduction_limits_by_ay.json` (engine: Third Schedule rates, s.55 caps by year), `public_holidays_bd.csv` (2026-2027, press-reported), `ita2023_section_index.md` (all 345 sections of the Income Tax Act 2023), `glossary_bn_en.md`, `conflicts_to_confirm.md`
- `tools/` – calculators (`tax_calcs.py` index + `calc_<topic>.py`); `bd_annual/` – annual company engine (calc/, intake/, reporting/, docs/, workbook builder with Dashboard); `corporate/` – RJSC document generator; `communications/` – client letter and email builder; `update/` – source monitor; `io/` – input extractor and 4-format report builder
- `templates/` – `Company_Intake_Workbook.xlsx` and JSON intakes (`company_intake_example.json`, `company_intake_full_example.json`) for the annual engine; `Corporate_Intake_Workbook.xlsx`, `corporate/` (21 RJSC Word templates) and `corporate/communications/`; `communications/` (intake questionnaire, engagement letter, document request lists, 12 emails)
- `tests/` – `python3 tests/run_all.py` (also runs under pytest); `tests/bd_annual/scenario_package/` (engine core scenarios, category sweep, data-defect cases)
- `docs/` – build notes, the Phase 1 research summary and `phase2_research_log.md` (primary-source reading notes)
- `input/`, `output/`, `inbox/` – client inputs, deliverables, staged source updates

## Status (2026-11-07)
- **v0.2 – Phase 2 primary-source review (6-7 Nov 2026).** Read directly from NBR, bdlaws and the Ministry of Land:
  - Income Tax Act 2023 Authentic English Text (SRO 404-Law/2025, current to FA 2024) – full section index; section numbers in the income-tax domains are now `[V]`.
  - **Finance Act 2026 (Act 96 of 2026), Bangla gazette 30 Jun 2026** – income tax chapter (ss.23-160), Schedule 2 rates for AY 2026-27 to 2030-31, VAT/SD chapter (ss.2-22), Customs chapter (ss.161-179) – `[V]`.
  - Customs Act 2023 English text (SRO 441-Law/2025, includes Finance Ordinance 2025); Gift Tax Act 1990; Travel Tax Act 2003; Development Surcharge and Levy Act 2015; Land Development Tax Act 2023 and the 2015 LDT rate notification; Union Parishad and Pourashava Acts 2009 (tax sections).
- **Key corrections**: residence test is 183 days (not 182); Gift Tax Act 1990 is in force (gift tax now collected at deed registration); bank-transfer company rate needs ALL transactions by bank; FA 2026 replaced minimum tax with an advance/final/turnover tax regime (turnover tax 1% / 1.5% / 2.5% / 3%); individual bands for AY 2028-29 to 2030-31 (35% top rate above BDT 30 million) now in the calculator.
- **New domains**: `gift_tax.md`, `development_surcharge_levy.md`. Rewritten: all income-tax domains, customs, VAT/SD, land, local government, travel/vehicle levies.
- Calculators: `calc_pit` (AY 2025-26 to 2030-31; surcharge and environmental surcharge `[V]`), `calc_corporate` (`[V]` rates; s.163(6) sector turnover tax with carry-forward), `calc_vat`, `calc_customs`, `calc_excise`, `calc_withholding` (rows tagged per source), `calc_gift` (Gift Tax Act schedule), `calc_land` (land development tax; s.125 transfer tax), `calc_salary`, `calc_capital_gains`, `calc_individual` (all heads), `calc_common`, `calc_company_annual` (CLI). Tests: 50 passing.
- Governing law: Income Tax Act 2023; VAT & SD Act 2012; Customs Act 2023; Excise and Salt Act 1944; Finance Act 2026 (Act 96 of 2026, effective 1 Jul 2026); Finance (FY2025-26) Act 2026 (Act 89 of 2026). NBR split ordinances lapsed (Apr 2026); a restructuring bill may reach Parliament in Nov 2026 `[S-press]`.
- **Phase 3 (8 Nov 2026)**: Finance (FY2025-26) Act 2026 (Act 89, bdlaws Unicode text) and Finance Act 2024 Schedule 3 read: AY 2025-26 individual bands corrected (10% band is 400,000, not 300,000; parent add-on 50,000), AY 2025-26 company rates added `[V]`, salary exemption 500,000 confirmed, FY 2025-26 minimum-tax regime, withholding changes (rent 10%), PSR list, concealment penalty, tax-holiday schedule deleted. Tests: 52 passing.
- **Withholding Tax Rules 2026** (SRO 210, in force 1 Jul 2026) read: full tables in `reference/withholding_rules_2026.md` (contractors, services, non-residents, imports, property transfers, developers); `calc_land.land_transfer_tax` added. VAT & SD Rules 2016 English text (to SRO 158/2025) read for VDS, AT refund and return rules. Tests: 54 passing.
- **Batch 5 (8 Nov 2026)**: ITA Sixth Schedule Parts 2-4 (donation deductions, rebate investment list, old tax-holiday scheme) added; DTAA list (43 treaties) and treaty caps for India, UK, USA, Netherlands, Hong Kong, UAE, Singapore, Canada, Sri Lanka in `reference/dtaa_list_and_rates.md`; NRB and forex domains rewritten (ITA provisions [V], Bangladesh Bank circulars [S]). Excise schedule not on bdlaws print page (still [S]).
- **Batch 6 (8 Nov 2026)**: NBR Income Tax Paripatra 2026-27 read: new s.163 applies from tax year 2026-27 (conflict #7 resolved) and SRO 324/2026 turnover-tax bands (0% up to 2 crore, 0.5% 2-4 crore, 1% above) added to `calc_corporate`; NBR gift-tax clarification no. 89 (gift deeds: gift tax only, no source tax); new calculators `calc_salary` and `calc_capital_gains`; VAT Instruction 2026-27 identified as Bill-stage. Tests: 60 passing.
- **Phase 7 (8 Nov 2026)**: VDS Rules 2025 (SRO 182/2025) and SRO 140/2026 read – full service-code rate table `reference/vds_rates_2025.csv`, withholding-entity definition, exclusions, rent and imported-service changes from 1 Jul 2026; `calc_vat.vds_rate` / `vds_amount`. Budget SROs read: excise bank-account exemption BDT 4 lakh (SRO 126) `[V]`; health surcharge on nicotine pouches and heated tobacco (SRO 148); startup VAT exemption (SRO 147); solar and edible-oil income tax exemptions (SRO 211, 212); donation rebate list (SRO 213). Tests: 64 passing.
- **Phase 8 (8 Nov 2026) – group 1**: remaining June 2026 budget SROs read (VAT master exemption SRO 127 with all five tables; Rules 2016 amendments SRO 125 – instant eVAT BIN, trader return Mushak 9.1.1; tobacco MRP/SD SRO 129-131; vehicle, mobile-phone, appliance, gas, zone, vessel and AT exemptions SRO 134-146). FY 2025-26 withholding tables (SRO 157/2025, corrected by SRO 269/2025; SRO 362, 379, 317 of 2025) with 19 dated CSV rows. Advance-tax instalments (s.155), return forms and quarterly withholding-return dates. `reference/sixth_schedule_part1.md` consolidates the exemption schedule with Act 89 s.135 changes. Tests: 64 passing.
- **Phase 9 (8 Nov 2026) – group 2**: Stamp Act Schedule I (FA 2022 substitution) read from bdlaws – conveyance 1.5% (max 2 crore), heba between close relatives BDT 1,000, bank mortgages 2,000-5,000 + 0.1%; `calc_land.stamp_duty`. LDT 2015 rates confirmed as the latest on the Ministry of Land page. Mutation fee 1,170 working figure. Registration fee 1% and local-government transfer tax still from press and out-of-date sub-registry pages.
- **Phase 10 (8 Nov 2026) – consistency pass and group 3**: stale turnover-tax year and scenario tags fixed (sc01-sc05 re-run, unchanged figures). Baggage Rules 2025 (SRO 261/2025) read; Customs Act 2023 commencement 6 Jun 2024 confirmed; bank-balance excise slabs completed to BDT 50,000 (FA 2022 top rate [V], middle slabs press) – calculator no longer refuses; air-ticket excise conflict logged (#29); health surcharge 1% and 2023 travel-tax proposal recorded as press. Tests: 70 passing.
- **Phase 11 (8 Nov 2026) – group 4**: the 7 scanned treaties (Japan, Korea, Malaysia, Indonesia, Italy, Belgium, Denmark) read by OCR – dividend/interest/royalty caps and signature dates added to `reference/dtaa_list_and_rates.md`. Bangladesh Bank FEID 01/02/04 and FEPD-2 09 of 2026 read (share-transfer valuation, NITA, preference-share dividends, tax before repatriation).
- **Testing (8 Nov 2026)**: 10 end-to-end questions – see `docs/test_report_2026-11-08.md`; one calculator bug fixed (stamp duty on gifts to close relatives), treaty-rate helper added. Tests: 73 passing.
- **Combined individual computation (8 Nov 2026)**: `tools/calc_individual.py` – one call for all heads; 3 tests (incl. the testing manager case). Tests: 76 passing.
- **Source monitor (8 Nov 2026)**: `tools/update/update_check.py` rewritten – new-row reporting with PDF links, watch-list, suspect-page detection; 45 active sources baselined; daily Windows task at 09:00; report `inbox/UPDATE_REPORT.md`. Tests: 83 passing.
- **Ordinance batch (8 Nov 2026)**: the January 2025 VAT and excise ordinances were re-enacted as Acts 77 and 76 of 2026 (deemed from 9 Jan 2025) – VAT thresholds 50 lakh / 30 lakh, trader-stage VAT 7.5%, SD changes, air-ticket excise 700/4,000 now `[V]`; Finance Act 2023 travel-tax rates `[V]` with `calc_excise.travel_tax`; Ordinance 57 lapsed. Conflicts #15, #28-#30 resolved.
- **Testing round 2 (8 Nov 2026)**: VAT, company and customs questions – trader-stage VAT function and company filing window added; stale engine flags fixed; restaurant VAT documented. Tests: 87 passing.
- **Withholding Rules gazette check (8 Nov 2026)**: gazette text of 5 Jul 2026 compared with SRO 210 (rules 3-7); rule 4 item 5 (catering, events, PR, training, courier) is **2%**, not 4%, and media agencies sit in item 4 (1% / 10% of commission). KB and CSV corrected.
- **Report output (8 Nov 2026)**: report builder rebuilt (KPI cards, callout, fitted styled tables, page numbers, 16:9 slides, xlsx formats); company report fixes (allowed figures, flags, bold, limitations); date-check rule in AGENT.md; samples regenerated. Tests: 89 passing.
- **Restaurant VAT and customs batch (8 Nov 2026)**: restaurant 5% / sweetmeat 10% / non-AC hotel 10% recorded (press; instrument not on NBR list); Express Consignment Rules 2024 (SRO 207/2024) read – courier categories and penalties; landing-charge source identified (Valuation Rules 2000, text not reachable).
- **Zones and de minimis (8 Nov 2026)**: de minimis limit BDT 4,000 (SRO 228/2025) with calculator; Hi-Tech Park and private-zone income-tax position (KPMG, Daily Star); customs SROs 188/2024 (HTP developers), 172/2026 and 237/2026 (EPZ). Tests: 90 passing.
- **Company law (11 Nov 2026)**: Companies Act 1994 read from the bdlaws consolidated Bangla text (current to Act 24 of 2020; no later amending Act on bdlaws), Financial Reporting Act 2015 (PIE definition, FRC standards) and the RJSC procedure and fee pages. Three new domains – formation (vehicles, names, registration documents, fees and stamp duty, one person companies, foreign branches), governance and reporting (directors, meetings and resolutions, accounts, audit, Schedule X, event filings, late fees and fines, PIEs, strike-off and winding up) and change of ownership (share transfers with the s.38(3A) RJSC verification, new issues and pre-emption, capital changes, conversions, schemes and squeeze-out, foreign buyers under FEID 01/2026, stamp duty and capital gains). `calc_company_law.py` (RJSC fees, filing deadlines, AGM window, OPC limits, share-transfer costs), scenario sc11, filings calendar. Draft Companies (Third Amendment) Act 2026 recorded as press only. Tests: 101 passing.
- **EPZs and Hi-Tech Parks (12 Nov 2026)**: the following were read:
  - the BEPZA Act 1980, the EPZ Labour Act 2019 and the Hi-Tech Park Authority Act 2010 (bdlaws);
  - BEPZA's investor compilation, citizen charter and Dec 2025 brochure;
  - the repeal of the Private EPZ Act 1996 (Ordinance 20 of 2026).
  The new `domains/epz_bepza_hitech.md` covers investor types, permission and lease, customs, the domestic-sales cap, tax holidays, FX, work permits, labour separation rules, BEPZA NOCs for share and asset transfers and amalgamation, exit routes and Hi-Tech Park rules. `calc_epz.py` covers the holiday scale, the domestic-sales cap and separation benefits. Tests: 106 passing.
- **Investment entry and FDI (12 Nov 2026)**: the following were read:
  - Invest Bangladesh Act 2026 and Foreign Private Investment Act 1980 (bdlaws);
  - Invest Bangladesh's 2026 guides on foreign offices, visas, work permits and royalty remittances, the visa quick reference, licensing after BanglaBiz, the 2026 repatriation circular comparison, the economic-zone incentives list, the Aug 2026 sector incentives and the FAQ.
  The new `domains/investment_entry_fdi.md` covers routes, sector restrictions, investment protection, branch/liaison/project offices, visas and work permits, royalty and technical-fee caps, foreign loans, zone incentives and licensing. `calc_fdi.py` covers royalty caps, franchise instalments, office eligibility and inward remittance, PI visa, worker ratio and the FEID 01 valuation route. Tests: 109 passing.
- **Other business forms and operating licences (12 Nov 2026)**: the following were read on bdlaws:
  - Partnership Act 1932;
  - Labour Act 2006 (WPPF; factory licence);
  - Fire Act 2003; Environment Conservation Act 1995 s.12;
  - Drugs and Cosmetics Act 2023 (licences, registration, qualified persons, foreign licence agreements).
  The new `domains/business_licences_other_entities.md` covers proprietorships, partnerships, trade organisations, societies, the licence table, WPPF and BanglaBiz. `calc_licences.py` covers WPPF, licence renewals and the entity-size check. Tests: 111 passing.
- **Business closure and exit (12 Nov 2026)**: the following were read:
  - Companies Act voluntary winding-up sections; ITA 2023 ss.190-191, 256-258, 262 (NBR English text); VAT Act s.9, s.11; Labour Act ss.2(10), 12, 20, 26-28;
  - KPMG exit guide (hosted by Invest Bangladesh).
  The new `domains/business_closure_exit.md` covers exit routes, members' voluntary winding up step by step, closure tax, VAT and customs, employees, foreign-investor repatriation, foreign office closure, EPZ exit, licence surrender and an 18-step master sequence. `calc_closure.py` covers winding-up, discontinuance and office-closure dates and Labour Act separation. Tests: 114 passing.
- **Foreign workers and business restrictions (12 Nov 2026)**: the following were read:
  - BIDA 2023 Guideline Annexures 12-13 (scanned);
  - ITA 2023 ss.193, 243;
  - FDVAR Act 2016 with its 2026 amendment;
  - Industrial Policy 2022 Appendices 6-7 (Bangla gazette);
  - Import Policy Order 2026-2029 (SRO 308-Law/2026);
  - Competition Act 2012; Land Reform Act 2023.
  The new `domains/foreign_workers_immigration.md` covers fees, salary floors, visas, NGO staff, expatriate tax and exit. The new `domains/business_restrictions.md` covers reserved/controlled sectors, import bans, used-machinery limits, competition law and land. New calculators: `calc_foreign_workers.py`, `calc_restrictions.py`. Tests: 119 passing.
- **Sector ownership caps (12 Nov 2026)**: read the Bank Company Act, Finance Company Act 2023, Insurance Act 2010, Merchant Shipping Ordinance, Flag Vessels Act 2019, Civil Aviation Act 2017 + 2026 Ordinance, Printing Presses Act and Private Security Services Act. New §1.6 in `business_restrictions.md`; telecom caps from press `[S-press]`; conflicts #49-50.
- **IP, AML and beneficial ownership (12 Nov 2026)**: the following were read:
  - Trademarks Act 2009; Patent Act 2023; Industrial Design Act 2023; Copyright Act 2023;
  - Money Laundering Prevention Act 2012.
  The new `domains/intellectual_property.md` and `domains/aml_beneficial_ownership.md` and `tools/calc_ip.py` cover these. Key point: pharma product patents remain excluded (s.6(2)) until LDC graduation, deferred to 24 Nov 2029 `[S-press]`. No RJSC beneficial-ownership filing is in force (draft Third Amendment 2026). Tests: 123 passing.
- **Disputes and insolvency (12 Nov 2026)**: the following were read:
  - Arbitration Act 2001; Commercial Courts Act 2026; Artha Rin Adalat Ain 2003;
  - Bankruptcy Act 1997; Companies Act ss.241-245; NI and CPC Amendment Acts 2026; CPC s.44A.
  The new `domains/disputes_arbitration_insolvency.md` and `tools/calc_disputes.py` cover these. Tests: 126 passing.
- **Next steps**: GFET-2018 consolidated text and the remittance-incentive circular; treaty entry-into-force dates; group 3 remainder – Express Consignment Rules 2024 text; landing charge; trade-agreement origin rules; BEPZA/BEZA/Hi-Tech Park rules; VAT Ord. 57 of 2025 status; enactment of the 2023 travel-tax rates; the Jan 2025 air-ticket excise instrument. Group 4 – 7 scanned treaties and in-force status; Bangladesh Bank FX circulars. Open property items: registration-fee and LGD transfer-tax notifications, Model Tax Schedules, Registration (Second Amendment) Ordinance 2026 status. Ongoing: SRO 255/2026 (VAT exemption amendment).
- Open conflicts: `reference/conflicts_to_confirm.md` (11 open, 24 resolved).
- Tags: `[V]` confirmed against a primary source, `[S]` Big 4 / planning guidance, `[S-press]` press report, `[verify]` unconfirmed.

## Domains
### Individual income tax
- `domains/pit_residence_scope.md` – residence, scope, NRB, treaty residence
- `domains/pit_rates_thresholds_minimum.md` – slabs, category thresholds, minimum tax (AY 2025-26 to 2030-31)
- `domains/pit_salary.md` – employment income, perquisites, TDS on salary
- `domains/pit_house_property_rent.md` – house property and rent
- `domains/pit_agriculture.md` – agricultural income
- `domains/capital_gains.md` – capital gains, expanded asset definition, developer/landowner
- `domains/investment_rebate.md` – rebate formula and planning
- `domains/surcharge_wealth_environment.md` – net-wealth and environmental surcharge
- `domains/returns_tin_psr_deadlines.md` – TIN, e-return, windows, PSR
- `domains/dividends_listed_securities.md` – dividends and securities
### Business and corporate income tax
- `domains/business_income_deductions.md`, `domains/depreciation_allowances.md`, `domains/corporate_tax_rates.md`, `domains/turnover_tax_advance_final.md`, `domains/withholding_tds_tcs_ait.md`, `domains/nonresident_payments_treaties.md`, `domains/transfer_pricing_thin_cap.md`, `domains/incentives_holidays_zones.md`, `domains/assessment_audit_penalties.md`, `domains/appeals_adr_courts.md`
### VAT and supplementary duty
- `domains/vat_core.md`, `domains/vat_vds_imported_services.md`, `domains/vat_turnover_tax_enlistment.md`, `domains/vat_exemptions_schedules.md`, `domains/supplementary_duty.md`, `domains/vat_ecommerce_digital.md`
### Customs and excise
- `domains/customs_valuation_assessment.md`, `domains/customs_bonded_drawback_ftz_aeo.md`, `domains/customs_trade_agreements_remedies.md`, `domains/customs_baggage_courier.md`, `domains/excise_duty.md`
### Company law
- `domains/company_law_formation.md` – business vehicles, name clearance, memorandum/articles, RJSC registration documents and fees, one person companies, foreign company branch/liaison, post-incorporation duties
- `domains/company_law_governance_reporting.md` – directors, meetings and resolutions, accounts and audit, Schedule X, RJSC event filings and deadlines, late fees and fines, Financial Reporting Act 2015 (PIEs), foreign company reporting, strike-off and winding up
- `domains/company_law_ownership_change.md` – share transfers and RJSC verification, new issues and pre-emption, capital increase/reduction, conversions, schemes and squeeze-out, foreign buyers/sellers (FEID 01/2026, ITA s.119(4)), stamp duty and capital gains
### Investment zones
- `domains/disputes_arbitration_insolvency.md`: forum choice, Commercial Courts 2026, arbitration and award enforcement, foreign judgments, Artha Rin, cheque cases, court winding up, bankruptcy
- `domains/intellectual_property.md`: trademarks, patents (pharma exclusion, compulsory licences), designs, copyright, GI, royalty tax/FX
- `domains/aml_beneficial_ownership.md`: reporting organisations, KYC/STR duties, MLPA penalties, officers' liability, beneficial-ownership status
- `domains/foreign_workers_immigration.md`: visa types, work permit fees, Annexure-13 minimum salaries, security clearance, NGO staff, expatriate tax, exit
- `domains/business_restrictions.md`: reserved/controlled sectors, Import Policy Order 2026-29 bans and age limits, Competition Act, land ownership and ceiling
- `domains/business_closure_exit.md`: exit routes, voluntary winding up, tax/VAT/customs closure, employees, repatriation, foreign office closure, licences, master closure sequence
- `domains/business_licences_other_entities.md`: sole proprietorship, partnership (registration, dissolution), trade organisations and societies, operating licences (trade, IRC/ERC, fire, ECC, factory, drug), WPPF
- `domains/investment_entry_fdi.md`: investment routes, Invest Bangladesh services, sector restrictions, FPI Act protection, foreign offices, visas and work permits, royalty remittances, foreign loans, zone incentives, BanglaBiz licensing
- `domains/epz_bepza_hitech.md`: BEPZA EPZs and BEPZA Economic Zone, private EPZs (repeal), Hi-Tech Parks – set-up, operation, EPZ Labour Act 2019, ownership changes, exit
### Other levies and cross-cutting
- `domains/land_stamp_registration.md` (land development tax, mutation, registration taxes), `domains/local_government_taxes.md`, `domains/gift_tax.md`, `domains/development_surcharge_levy.md`, `domains/forex_fdi_repatriation.md`, `domains/nrb_remittances.md`, `domains/employment_benefits_funds.md`, `domains/travel_vehicle_levies.md`
- **Canadian-agent parity build (29 Nov 2026)**: every capability of the Canadian Tax Planning Agent that BD lacked, rebuilt for Bangladesh law. Tests: 198 passing.
  - **Annual company engine v2** (`tools/bd_annual/`): Excel intake workbook with dropdowns and a Dashboard tab whose formulas mirror the engine (checked by LibreOffice recalculation); Third Schedule depreciation (WDV, initial, accelerated 60/40, car cost cap); s.55 caps (entertainment, promotion, overseas travel, royalty, perquisites, non-bank payments); s.70 losses (6 years); excess turnover tax b/f; tobacco 2.5% surcharge; listed-company ss.22-23 taxes; s.155 advance-tax plan; multi-sheet results workbook and formatted Word report; engine docs; scenario package (8 hand-checked cases, every rate category, 8 data-defect cases). OPC has no AY 2026-27 rate row – logged.
  - **Corporate documents module**: `templates/Corporate_Intake_Workbook.xlsx`, 21 RJSC Word templates (board and allotment resolutions, Forms IX, XII, XV, 117, VIII, IV, VI particulars, AGM notice and minutes, Schedule X sheet, share certificate, registers, closing checklists), `tools/corporate/generate.py` (drafts, `deadlines.md`, `_missing_fields.md`), `tools/calc_corporate_filings.py`.
  - **Client communications**: `templates/communications/` – intake questionnaire, engagement letter, document request lists, 12 emails.
  - **Report builder**: cover page, table of contents, colour theme, running header and "Page X of Y" footer, redesigned 16:9 slides, formatted workbook with charts (`"cover"`/`"toc"` switches).
  - **New domains (10)**: payroll and employer obligations (Labour Act to Act 43 of 2026: maternity 60 + 60 days, festival leave 13 days), key dates calendar, partnership/AOP/HUF taxation, trusts/estates/inheritance, non-profits/NGOs/charities, shareholder and related-party payments, owner-manager planning, reorganisations and amalgamation, freelance/digital/crypto income, return-forms guide. New calculators: `calc_payroll`, `calc_keydates`, `calc_entities`, `calc_ownermgr`, `calc_corporate_filings`. Scenarios sc12-sc14.
  - **Corrections**: partner's share of firm income is included with s.80 relief, not exempt (conflict #56); FDVAR admin-cost cap and 50 lakh rule are s.6(8)-(9) after Act 54 of 2026 (#57); IT-10B form threshold 40 lakh vs Act 50 lakh (#53); maternity period (#55). About 40 conventions and open items are listed `[verify]` in `reference/conflicts_to_confirm.md` section 3.
