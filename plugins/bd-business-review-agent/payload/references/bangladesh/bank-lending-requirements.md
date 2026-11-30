# What a Bangladeshi bank needs from a borrower (for the lender package)

Research notes for the Plan module's lender package (`scripts/report/lender_package.py`). They come from the
Bangladesh Bank circular texts listed under **Sources**, read on 21 November 2026. Each point says where it comes
from. Points marked **UNVERIFIED** come from news reports only: check them against the circular before relying on
them.

## 1. Internal Credit Risk Rating System (ICRRS)

Source: BRPD Circular No. 16, 30 October 2018, *Guidelines on Internal Credit Risk Rating System for Banks*
(mandatory from 1 July 2019), with amendments by circular letters (latest seen: BRPD Circular Letter No. 18,
19 August 2025).

**Who is rated (para 1.5 b, as substituted by BRPD Circular Letter 05, 6 January 2021):** "all exposures
(irrespective of amount) except consumer loans, small enterprises having total loans exposures less than BDT 50
(fifty) lac and small enterprises in manufacturing having total loans exposures less than BDT 1 (one) crore,
short-term agri loans, micro-credit, and lending to bank, financial institution, insurance company, micro finance
institution, merchant bank, stock brokerage house and non-government organization." Every new, renewal and enhancement proposal is rated, and existing borrowers are re-rated at
least once a year (para 1.6).

**Statements used:**
- The latest audited financial statements (para 1.5 g).
- Audited statements more than 18 months old are "discouraged". They are accepted only with up-to-date unaudited
  statements, and the rating can then be no better than Marginal (para 1.11 c).
- A newly established company with no meaningful statements may be rated on projected statements, again no better
  than Marginal (para 1.11 a).
- A proprietorship or partnership may submit unaudited statements. The bank then checks them against bank
  statements, stock / receivables and peers (para 1.11 e).
- The executive summary shows the key ratios for the last three years (para 3.4).

**Sector:** each borrower is rated on one of 20 sector templates (para 1.7). The template follows the line of
business that earns more than 50% of revenue, otherwise "other industry" or "other service" (paras 1.4 c,
1.11 f). The sectors are:
- **Industry:** RMG, textile, food and allied, pharmaceutical, chemical, fertilizer, cement, ceramic, ship
  building, ship breaking, jute mills, steel engineering, power and gas, other industry.
- **Trade and commerce.**
- **Agro-based and agro-processing.**
- **Service:** housing and construction, hospitals and clinics, telecommunication, other service.

**Weights:** 60% quantitative, 40% qualitative (para 2.1).

**Quantitative indicators** (para 2.2; definitions quoted from the guideline):

| Group (weight) | Ratio | Weight | Definition |
|---|---|---|---|
| Leverage (10) | Debt to tangible net worth (DTN) | 7 | Total interest-bearing liabilities (financial debt) / tangible net worth (total equity − intangible assets) |
| | Debt to total assets (DTA) | 3 | Financial debt / average total assets |
| Liquidity (10) | Current ratio (CR) | 7 | Current assets / current liabilities |
| | Cash ratio | 3 | Cash and easily marketable securities / current liabilities |
| Profitability (10) | Net profit margin (NPM) | 5 | Net profit after tax / net sales |
| | Return on assets (ROA) | 3 | Net profit after tax / average total assets |
| | Operating profit to operating assets (OPOA) | 2 | Operating profit / average operating assets |
| Coverage (15) | Interest coverage (IC) | 3 | EBIT / interest expense |
| | Debt service coverage (DSCR) | 5 | EBITDA / debts to be serviced |
| | Financial debt to operating cash flow (FDOCF) | 4 | Financial debt / operating cash flow |
| | Cash flow coverage (CCR) | 3 | Cash flow from operations / debts to be serviced |
| Operational efficiency (10) | Stock turnover days (STD) | 4 | (Total inventory / cost of goods sold) × 360 |
| | Trade debtor collection days (TDCD) | 3 | (Total accounts receivable / sales) × 360 |
| | Asset turnover (AT) | 3 | Sales / average total assets |
| Earning quality (5) | Operating cash flow to sales (OCFS) | 3 | Operating cash flow / sales |
| | Cash-flow-based accrual ratio (CAR) | 2 | [NI − (CFO + CFI)] / average net operating assets |

**Not in the PDF:** the sector benchmarks that turn each ratio into a score. They live in Bangladesh Bank's
protected Excel model (ICRRS.xlsx), which is sent to banks only. So the agent computes the ratios and does not
claim a score. The firm can type the bank's bands in if the bank shares them.

**Data the bank keys in** (para 3.2):
- **Current portion of long-term loans:** must be shown separately. It drives the DSCR. If it is not on the face
  of the balance sheet, the analyst works it out from the notes or asks the borrower.
- **Financial (interest) expense:** must be shown separately.
- **Header data** (para 3.1): bank, branch, borrower, group, sector and industry code, ownership type,
  registration / trade licence number, CIB status, audit status, name of the audit firm, date of financials.

**Qualitative indicators (40 points; para 2.3 and the scoring in para 3.3):**

| Area (points) | Item (points) | Scoring |
|---|---|---|
| Performance behaviour (10) | Times adversely classified (SS / DF / BL) in last 3 years (5) | 0 = 5, 1 = 4, 2 = 3, 3 = 1, >3 = 0 |
| | Times rescheduled / restructured in last 3 years (4) | 0 = 4, 1 = 3, 2 = 2, 3 = 1, >3 = 0 |
| | Paid suppliers / creditors regularly in the last year (1) | Yes 1 / No 0 |
| Business and industry (7) | Sales growth (2) | >10% = 2, 5–10% = 1, <5% = 0 |
| | Age of business (2) | >10 years 2; 7–10 1.5; 5–7 1; 4–5 0.5; <4 0 |
| | Industry prospects, 5 years (1) | growing, low volatility 1; stable 0.75; growing, high volatility 0.5; declining 0 |
| | Long-term external credit rating (2) | BB grade 1 = 2; 2 or 3 = 1.5; >3 = 0.5; unrated 0 |
| Management (7) | Senior management experience (2) | >10 years 2; 5–10 1; <5 0 |
| | Succession plan (2) | capable successor 2; questionable 1; none 0 |
| | Auditing firm (2) | recognised (BSEC-listed) auditor 2; other auditor 1; unaudited 0 |
| | Change of external auditor in the last 4 years (1) | as printed: Yes 1 / No 0 |
| Security (11) | Primary security (2) | fully pledged 2; registered hypothecation 1st / pari passu 1.5; 2nd charge 1; none 0 |
| | Collateral (2) | mortgage, city corporation / prime area 2; pourashava / semi-urban / union 1.5; equitable mortgage or plant and machinery 1; none 0 |
| | Eligible collateral / total loans (5) | >100% 5; 80–100% 4; 70–80% 3; 50–70% 2; <50% 0 |
| | Type of guarantee (2) | Government / bank 2; strong corporate (BB grade 1–2) 1.5; personal or weaker corporate 1; none 0 |
| Relationship (3) | Account conduct (3) | >3 years faultless 3; <3 years faultless 2; some late payments 1; frequent past dues 0 |
| Compliance (2) | Environmental rules and covenants (1); corporate governance (1) | Yes 1 / No 0 |

The guideline prints the auditor-change item as "Yes 1 / No 0". That reads like a misprint, so the agent shows
the fact and does not score it.

**Grades and what follows from each** (para 1.8 and 1.10 d as substituted by BRPD Circular Letter 14, 23 February
2021; read 23 Nov 2026):

| Grade | Aggregate score |
|---|---|
| Excellent | ≥ 75% |
| Good | ≥ 65% and < 75% |
| Marginal | ≥ 55% and < 65% |
| Unacceptable | < 55% |

- **Quantitative floor:** a quantitative score below 45% makes the rating Unacceptable, whatever the
  qualitative score (para 1.10 d).
- **Temporary relief, now lapsed:** BRPD Circular Letter 07 (23 February 2022) set Marginal at ≥ 50% and the
  quantitative floor at 40%. It ran to 31 December 2023, was extended by CL 02 (3 January 2024) to 31 December 2024
  and by CL 60 (31 December 2024) to 30 June 2025. No later extension was found in the circular index (checked
  23 Nov 2026), so the CL 14/2021 bands above apply. The original 2018 bands (80 / 70 / 60, floor 50%) no longer
  apply. Confirm with the client's bank, because a bank may use its own stricter bands.
- **Marginal:** the bank lends with caution: future prospects, extra collateral, closer monitoring.
- **Unacceptable (2018 rule):** no new loan unless 100% cash-covered, guaranteed by the Government or an MDB, or
  to a state-owned organisation. At most two renewals or enhancements are allowed.
- **Unacceptable (2025 relaxation):** BRPD Circular Letter No. 18 (19 August 2025, Bangla) lets the bank's board
  approve, renew, enhance or reduce such loans. Conditions:
  - enhanced due diligence;
  - assessment of repayment capacity (cash flow) and adequate collateral, with stronger monitoring;
  - board conditions met before disbursement;
  - the quantitative and qualitative indicators used must be stated in the bank's own appraisal report;
  - such loans listed separately and reported monthly to BRPD.
- **Weak individual criteria:** any criterion rated Marginal or Unacceptable needs a written mitigation by the
  relationship manager (para 1.10 c). The lender package should explain each weak ratio in advance.

**Amendment trail** (all titled "Guidelines on Internal Credit Risk Rating System"; read 23 Nov 2026 unless noted):
- CL 12 (20 Jun 2019): not on the bb.org.bd index, not read; CL 14/2021 later replaced the same paragraphs.
- CL 05 (6 Jan 2021): para 1.5 b scope (above).
- CL 14 (23 Feb 2021): grade bands 75 / 65 / 55 and the 45% quantitative floor; 2021 ratings could use the 2019
  or 2020 audited statements.
- CL 07 (23 Feb 2022), CL 02 (3 Jan 2024), CL 60 (31 Dec 2024): the temporary 50% / 40% relief, ended 30 Jun 2025.
- CL 18 (19 Aug 2025): board approval of Unacceptable-rated loans (above).
- The news report of a cut from 55% to 50% described the temporary relief, not a permanent change.

## 2. Loan classification and provisioning

Source: BRPD Circular No. 15, 27 November 2024, *Master Circular: Loan Classification and Provisioning*, in
force from 1 April 2025.

**Overdue:** a loan is overdue from the day after its expiry date or due date. For a fixed-term loan, an unpaid
instalment is overdue from the day after its due date. The entire loan is then classified by the period overdue:

| Class | Period overdue | Provision |
|---|---|---|
| STD-0 | none | 1% (general) |
| STD-1 | ≥ 1 day, < 1 month | 1% (general) |
| STD-2 | ≥ 1, < 2 months | 1% (general) |
| SMA | ≥ 2, < 3 months | 5% (general) |
| SS | ≥ 3, < 6 months | 20% of the base for provision |
| DF | ≥ 6, < 12 months | 50% of the base for provision |
| B/L | ≥ 12 months | 100% of the base for provision |

- **Non-performing:** SS, DF and B/L are non-performing loans (NPL).
- **Qualitative judgment can make the class worse, never better.** For example, "cash flow less than repayment of
  principal and interest" caps the class at SS, and "complete absence of faith in financial statements" caps it at
  DF.
- **What this means for a plan:** a projection showing cash flow below scheduled debt service tells the bank the
  loan is at best SS. The 13-week cash flow and the DSCR test are the borrower's evidence against that.
- **Later amendments (read from the circular texts in the fund-raising research, Nov 2026):**
  - BRPD Circular 05 (25 June 2025, immediate effect): unpaid instalments of a fixed-term loan are "past due"; the
    whole loan is classified under BRPD 15/2024 para 6(a)(3) only when the past-due amount is at least the
    instalments due within the period. For example, three monthly instalments (or one quarterly) past due make the
    loan SS. New CL-1 to CL-5 forms apply from the quarter ending 30 September 2025.
  - BRPD Circular Letter 29 (21 December 2025; repeals CL 22 of 13 October 2025, which had set 1%): unclassified
    (STD and SMA) short-term agricultural credit and cottage, micro and small enterprise credit carry a 0.50%
    provision until 31 December 2026. Medium enterprises and other loans keep 1% / 5%. Watch for expiry or
    extension in January 2027.

## 3. Audited statements and the ICAB Document Verification System (DVS)

Source: news reports of Bangladesh Bank circulars (2021–2022) (**UNVERIFIED** against circular text).
- Banks must keep an up-to-date statutory audit report, audited by chartered accountants, on file before approving
  or renewing a loan to a company.
- Banks must verify audited statements through ICAB's DVS. The auditor generates a Document Verification Code
  (DVC) that is printed on the signed statements. The code is tied to key figures (turnover, profit, total assets,
  liabilities).
- **For the lender package:** show the DVC of each audited year used. Use the same audited figures that the DVC
  certifies, never re-cast ones.

## 4. CMSME definitions

Source: Bangladesh Bank's CMSME master circular (SMESPD Circular No. 01, 17 March 2025, para 2.1 table; read
23 Nov 2026). Fixed assets exclude land and factory buildings but include replacement cost. Turnover applies to
trading only. Amounts in Tk.

| Category | Sub-sector | Fixed assets | Workers | Turnover (trading) | Maximum loan |
|---|---|---|---|---|---|
| Informal / marginal | any | under 5 lakh | up to 10 incl. family | – | 5 lakh |
| Cottage | manufacturing | under 10 lakh | up to 15 incl. family | – | 20 lakh |
| Micro | manufacturing | 10 lakh to under 75 lakh | up to 25 | – | 2 crore |
| Micro | service | under 10 lakh | up to 15 | – | 50 lakh |
| Micro | trading | up to 15 lakh | up to 10 | up to 2 crore | 75 lakh |
| Small | manufacturing | 75 lakh to under 15 crore | 26–120 | – | 25 crore |
| Small | service | 10 lakh to under 2 crore | 16–50 | – | 8 crore |
| Small | trading | 15 lakh to under 2 crore | 11–30 | over 2 crore to 20 crore | 8 crore |
| Medium | manufacturing | 15 crore to 50 crore | 121–300 (RMG / labour-intensive up to 1,000) | – | 100 crore |
| Medium | service | 2 crore to 30 crore | 51–120 | – | 75 crore |
| Medium | trading | 2 crore to under 15 crore | 31–100 | over 20 crore to 50 crore | 10 crore (as printed) |

- If any one test puts the enterprise in a higher category, the higher category applies (para 2.1).
- A member of a group that is not CMSME as a whole is not CMSME either (para 2.2).
- Total funded CMSME loans from all banks and finance companies must stay within the maximum; the bank checks the
  CIB report (para 2.3).
- The lender package still asks the firm to enter the category, because it depends on facts the accounts do not
  show (head count, replacement cost). The category matters for ICRRS: cottage, micro and small enterprises are
  outside ICRRS below Tk 50 lakh of total exposure (Tk 1 crore in manufacturing).

## 5. Project term loans (bank project proposal)

These rules were read from the circular texts on 22 November 2026. They are encoded in `config/bd-bank-rules.json`
and used by `scripts/report/bank_project_proposal.py`.

- **Single borrower / group limit** (BRPD Circular 01, 16 Jan 2022, para 2A):
  - Funded plus non-funded exposure must not exceed **25% of the bank's capital**. Capital means capital under the
    Bank Company Act 1991 s.13(1).
  - Funded exposure alone must not exceed **15%**. BRPD-1 Circular Letter 18 (14 May 2026) postpones this test until
    **30 June 2028**.
  - Non-funded exposure counts at a **conversion factor of 0.25 until 30 June 2027**. Banks then raise it to 0.30 by
    31 Dec 2027, 0.40 by 31 Dec 2028 and 0.50 by 31 Dec 2029; from 1 Jan 2030 the original 0.50 applies.
  - The large-loan portfolio ceiling is temporarily linked to the bank's classified-loan ratio, with a cap of 600% of
    capital until 31 Dec 2027.
  - Under a syndicated loan, each bank's share is tested against its own limit (para 4F).
  - Credit to the government, or against a government or AAA-rated MDB guarantee, is exempt (para 3A).
- **Group** (para 1E): includes **economic interdependence**, for example when 50% or more of a firm's receipts,
  expenditure or output is with one counterparty.
- **Large loan:** exposure of **10% or more of capital** (para 1B(iii)). It needs:
  - the CIB report (required for every loan);
  - the ICRRS rating;
  - repayment capacity assessed including liabilities to other banks;
  - examination of the audited statements;
  - **Board approval** (paras 4A–4E).
- **Credit application contents** (CRM guidelines 2005 s.1.2.1, whose principles are kept in the BRPD Circular
  04/2016 revision):
  - amount, purpose, structure and security;
  - borrower, industry and supplier / buyer analysis;
  - at least 3 years of historical statements;
  - for term loans, projections showing the cash flow is enough to service the debt: *"Loans should not be granted if
    projected cash flow is insufficient to repay debts"*;
  - account conduct, adherence to the bank's lending guidelines, and mitigants;
  - tenor justified by purpose;
  - security valuation and insurance;
  - no name lending.

  The 2016 Annexure-1 lists the general and term-loan documents.
- **Debt : equity:** Bangladesh Bank sets **no** ratio for a domestic project term loan. It is the bank's credit
  policy or term sheet, which is an input. The 60:40 rule in the foreign-exchange circulars applies to foreign-owned
  companies' taka term loans and is not used here.
- **Environmental and social** (ESRM Guidelines, Sustainable Finance Department, June 2022):
  - Large manufacturing and service enterprises need the exclusion-list screen and the **ESDD checklist** (s.3.5).
    Infrastructure projects also need a third-party **ESIA** (s.3.6).
  - The checklist gives a High / Medium / Low rating. Low is approved at the usual tier, Medium by the Credit Risk
    Management Committee, and High by the **Board** after the MD's review.
  - Medium and High ratings need a corrective action plan and E&S covenants.
  - The loan file holds the checklist and permits (DoE clearance, fire licence). Valid permits are typical conditions
    precedent to disbursement.
- **DoE clearance** (Environment Conservation Rules 2023, SRO 53 of 5 Mar 2023). The categories (rule 5) and the
  consequences of running without clearance (rule 23: show cause, then electricity, water and gas disconnected, and
  compensation) are confirmed from the DoE's own Enforcement Guidelines (Dec 2023, English paraphrase). The points
  below on the location-clearance sequence and IEE / EIA are still from secondary sources:
  - categories Green, Yellow, Orange and Red;
  - Yellow, Orange and Red need location clearance before the ECC;
  - Orange needs an IEE and Red an EIA;
  - utilities are not connected to a new Yellow / Orange / Red unit without location clearance.

## Sources
- BRPD Circular No. 16 (30 Oct 2018), ICRRS guidelines: https://www.bb.org.bd/aboutus/regulationguideline/brpd/icrr_30oct2018.pdf
- BRPD Circular Letter No. 18 (19 Aug 2025): https://www.bb.org.bd/mediaroom/circulars/brpd/aug192025brpdl18e.pdf
- BRPD Circular No. 15 (27 Nov 2024): https://www.bb.org.bd/mediaroom/circulars/brpd/nov272024brpd15e.pdf
- BRPD Circular No. 01 (16 Jan 2022), exposure limits: https://www.bb.org.bd/mediaroom/circulars/brpd/jan162022brpd01e.pdf
- BRPD-1 Circular Letter No. 18 (14 May 2026): https://www.bb.org.bd/mediaroom/circulars/brpd/may142026brpd-1l18e.pdf
- CRM guidelines (BRPD Circular No. 04, 8 Mar 2016): https://www.bb.org.bd/mediaroom/circulars/brpd/mar082016brpd04.pdf ;
  2005 edition: https://www.bb.org.bd/aboutus/regulationguideline/corerisks/creditrisks_old.pdf
- ESRM Guidelines (June 2022): https://data.sbfnetwork.org/sites/default/files/jun262022sfd03e.pdf
- Circular listing: https://www.bb.org.bd/en/index.php/mediaroom/circular
- DVS (news): https://www.tbsnews.net/economy/banking/use-icab-verify-borrowers-info-regulator-asks-banks-271219
- Classification amendments (news): https://www.newagebd.net/post/banking/268343/central-bank-tightens-loan-classification-rules
