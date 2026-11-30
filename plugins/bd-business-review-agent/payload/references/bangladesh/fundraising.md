# Raising money in Bangladesh: routes, rules and the eligibility screen

The agent's knowledge of how a Bangladeshi company can raise money (equity, debt, foreign money) and the corporate,
banking and tax law around it. Read this before drafting any fund-raising material (investor deck, information
memorandum, bank proposal, bond pack, business case "financing" section).

## Where the rules live

| File | Covers | Read from |
|---|---|---|
| `config/bd-fundraising-rules.json` | equity (IPO, QIO / SME, direct listing, rights, private offer, PE / VC, preference shares), other debt (commercial paper, syndicated and term loans, rescheduling, EDF, green and CMSME refinance, Islamic, NBFI lease), foreign money (FDI, repatriation, foreign loans, trade credit, offshore banking, NRB, portfolio, outward), corporate / banking / AML / securities law and tax on raising money | Gazette, BSEC, Bangladesh Bank, bdlaws, NBR texts |
| `config/bsec-debt-rules.json` | bonds and sukuk (private offer, public issue) | Debt Securities Rules 2021 + 7 Apr 2026 amendment; Investment Sukuk Rules 2019 |
| `config/bd-bank-rules.json` | bank exposure limits, credit application, ESRM, DoE | BRPD circulars |
| `config/bd-fx-rules.json` | export / import FX rules | FEPD-1 circulars 2026 |
| `config/bangladesh-tax-tables.json` | every tax rate (never take a rate from this guide or from memory) | Finance Act 2026, ITA 2023, NBR |

Every rule in `bd-fundraising-rules.json` has a `cite` (source ID + rule / section / paragraph) and a `status`:
**PRIMARY** (read from the legal text) or **SECONDARY** (only from a professional summary or press: confirm before a
client relies on it). `gaps` lists what has not been read. Check the rules file: `python scripts/fundraise/routes.py --audit`.

## Rule kinds (how the screen reads a rule)

- **eligibility**: must pass (paid-up capital, track record, rating, company type).
- **exclusion**: rules the route out when true (reserved sectors for FDI; trading firms for parent short-term loans).
- **caution**: true means the firm confirms (a low-priority sector for foreign loans).
- **approval**: an extra approval when the condition is (or is not) met: e.g. BSEC consent above the private-offer
  exemption, Bangladesh Bank approval for a non-resident share sale above Tk 100 crore, the Invest Bangladesh
  Authority Scrutiny Committee for a medium / long-term foreign loan.
- **case**: applies to one sub-case of a route (premium pricing, a parent loan, a goods type for usance credit);
  shown with its result but does not decide the route.
A rule with no numeric test is **CONFIRM**: the firm ticks it (board approval, use of proceeds, documents).

## Running the screen

```
python scripts/fundraise/routes.py --make-template <client>/Input/Fundraising_Profile.xlsx
python scripts/fundraise/routes.py <engagement root> --input <client>/Input/Fundraising_Profile.xlsx
```
Output: `3_Plan/<eng>_Fundraising_Routes.xlsx` (Routes, Conditions, Approvals and costs, Sources) and
`_handoff/fundraising_routes.json`. Status per route: ELIGIBLE / ELIGIBLE, SUBJECT TO CONFIRMATIONS / CHECK DATA /
NOT ELIGIBLE, with the failed rule and its source. It is a **screening aid**: the client's lawyers, the issue manager
and the regulator confirm eligibility. Use the eligible routes in the business case financing section and compare
the costs with `scripts/capex/financing.py`.

## Changes in 2025-2026 the agent must know

- **IPOs:** the BSEC (Public Offer of Equity Securities) Rules 2025 (notification 28 Dec 2025, Gazette 30 Dec 2025)
  **repealed the Public Issue Rules 2015** (rule 23). Pre-IPO paid-up capital at least Tk 30 crore, post-IPO at least
  Tk 50 crore; offer at least 10% (5% under book building for Tk 500 crore+ companies); sponsors and directors 30%;
  fixed price only up to Tk 125 crore post-IPO capital; book building needs 3 years' operation, 2 profitable years
  with positive operating cash flow and an A rating. A draft amendment of 18 Oct 2026 (hybrid IPO + offer for sale)
  is **not in force**.
- **Direct listing:** BSEC Direct Listing Rules 2026 (Gazette 18 Oct 2026) replace the DSE / CSE regulations on it.
- **Invest Bangladesh Authority (IBA):** BIDA and BEZA were merged into the IBA in 2026; Bangladesh Bank's 2026 FE
  circulars refer to loans "approved by the Invest Bangladesh Authority". Medium / long-term foreign loans of IBA
  enterprises go to the IBA Scrutiny Committee; EPZ / Hi-Tech Park enterprises not registered with IBA go to
  Bangladesh Bank.
- **Foreign-exchange rules:** most of GFET 2018 Vol. 1 is now replaced by one-year consolidated FEPD circulars
  (2025-2026); check for the next year's circular before relying on a value. Trade-credit all-in cost cap SOFR /
  Euribor + 3.00% from 11 May 2026.
- **Bank lending:** market-based rates (BRPD 10/2024, within +-1% of each bank's declared rate); penal rate on
  overdue loans 0.5% (BRPD-1 CL 17/2026); the special 15-year rescheduling window for Tk 1,000 crore+ groups closed
  to new applications on 30 Sep 2026.
- **Finance companies:** the Finance Company Act 2023 replaced the Financial Institutions Act 1993.
- **Bonds:** BSEC (Debt Securities) Rules 2021 amended 7 Apr 2026 (see `bsec-debt-rules.json`).
  - **Instrument routes:** sukuk (private / public, Investment Sukuk Rules 2019), green / social / sustainability bonds,
    sustainability-linked bonds (new in the 2026 amendment), perpetual, convertible, zero-coupon (the most common
    corporate private offer), bank subordinated / Mudaraba bonds, asset-backed securities (ABS Rules 2004), BSEC
    commercial paper and debt listing.
  - **Trustee:** the trustee fee is capped at 0.30% a year of the amount outstanding (r.14(8)). The trustee's
    registration fee is Tk 1,00,000 (r.13(5)); Tk 50,000 is the application fee (corrected in
    `bsec-debt-rules.json`).
  - **Listing:** a BSEC order of 12 Nov 2026 moves all ATB-listed debt securities to the Main Board (applications by
    30 Nov 2026).
- **Private placement of shares (correction):** BSEC Order of 20 Jun 2019 (Gazette 1 Aug 2019) exempts **every issuer
  except issuers of listed equity securities** from consent under SE Ordinance s.2A(2)(a) for raising capital through
  equity, of any amount. It repealed the 2001 / 2004 / 2016 / 2018 limits (Tk 1 crore public / Tk 10 crore private).
  - The 2011 private-offer conditions (100 investors, information memorandum, lock-in, 30% sponsors) apply only
    when consent is actually needed, i.e. listed issuers, and possibly preference shares (open point).
  - A BSEC draft on "public interest companies" (press, Mar 2026) would reverse this; it is not published.
- **IPO details:** loan repayment from IPO / RPO proceeds is capped at 30% (POES Annexure-H (27)(1)), and only for
  unclassified project / BMRE loans.
  - "Investment grade" = BBB (long term) / ST-3 (short term). One mandatory rating scale for all agencies (CRC Rules
    2022 Form-XI).
  - The 18 Oct 2026 POES amendment is still a draft. Single-window IPO review through the exchange was decided on
    10 Nov 2026; there is no directive yet.
- **Islamic equity:** BSEC has no Islamic-equity offer rules. An Islamic IPO follows POES 2025 and discloses its
  Shariah board. The Mudaraba Companies Ordinance 1980 is Pakistani law and does not apply in Bangladesh.
- **International:** the Invest Bangladesh Act 2026 (Act 104, in force 20 Aug 2026) repeals the BIDA Act 2016, EZ
  Act 2010, PPP Act 2015 and OSS Act 2018, but not the FPIPPA 1980.
  - Registration of every private industrial project with the IBA is mandatory; the IBA sets foreign-loan terms at
    registration and must approve changes of ownership.
  - Debt raised in capital markets abroad (Eurobonds, sukuk, green bonds) needs prior IBA authorisation (FEPD-1
    Circular 32/2026 para 28).
  - The 1998 loan notification and 2021 royalty guideline continue under the savings clause.
- **Non-resident withholding** (Tax at Source Rules 2026, SRO 273, in the tax table as `BD-WHT-NONRESIDENT`):
  - interest 10%;
  - dividends 20% to a company, fund or trust and 25% to others;
  - royalty 20%;
  - technical and professional fees 10% for companies, 20% for individuals;
  - capital gains 15%.
  Treaty relief needs an NBR certificate.

## Corporate, banking and tax law (`corporate_rules`)

Each rule lists the route families it applies to (`ipo`, `bond`, `bank_loan`, `private_placement`, `rights_issue`,
`foreign_loan`, `fdi_equity`); the screen adds it to those routes.
- **Companies Act 1994** (to Act 24 of 2020):
  - private company: at most 50 members, share transfers restricted, no invitation to the public; one-person
    company (s.392A-T);
  - members and directors: at least 2 members for a private company and 7 for a public one; at least 2 directors
    for a private company and 3 for a public one;
  - shares and capital: rights offer to members (s.155); redeemable preference shares (s.154); buy-back is
    prohibited (s.58);
  - prospectus or statement in lieu;
  - charges are registered within 21 days (s.159);
  - loans to directors are restricted (s.103).
- **Bank Company Act 1991** (incl. 2023):
  - wilful defaulter (s.27Kha): listed and barred from further credit and from raising money;
  - no credit to defaulters;
  - limits on loans to related parties and directors;
  - a bank's capital-market exposure is capped at 25% (s.26Ka).
  - **Finance Company Act 2023:** 30% single-borrower cap, Tk 10 lakh unsecured cap, no credit to defaulters.
  - **Bank Resolution Ordinance 2025:** enacted as Act 88 of 2026.
- **Securities and Exchange Ordinance 1969 s.2A / 2B:** BSEC consent for any issue of capital or public offer;
  s.12-14 beneficial-owner returns; s.17-19B fraud and insider rules. **AML (MLPA 2012 s.25):** customer
  identification and 5-year records.
- **Tax** (rates always from `config/bangladesh-tax-tables.json`):
  - dividends: withholding 15% for individuals and 20% for others (ITA s.117 as substituted by Finance Act 2026 s.72);
  - interest on securities: 15% for companies, 10% for others (s.106);
  - capital gains: 15% for companies and on listed securities; an individual's listed-share gains up to Tk 50 lakh
    are exempt;
  - share transfers: sponsor and placement transfers 15% (s.135); unlisted share transfers 15% (s.134);
  - non-resident withholding up to 30% (s.119);
  - listed companies: a payout below 30% means 10% tax on the shortfall (s.22); stock dividend above cash dividend
    is taxed at 10% (s.23);
  - cash received as paid-up capital (unlisted company) or as a loan is deemed income (s.67(10)/(11));
  - a VAT BIN is needed to open a bank account or take a loan (VAT Act s.4(3), from 1 Jul 2026).
- **Stamp Act Schedule I** (as substituted 2022):
  - share certificate Tk 50;
  - share transfer 1.5% (listed shares and company bonds exempt);
  - debenture 0.1% (cap Tk 10 lakh);
  - bank mortgage Tk 2,000 / 5,000 + 0.1% above Tk 1 crore;
  - hypothecation 0.5% (cap Tk 3 crore) or 0.3% (cap Tk 1 crore).
  Later Finance Act changes were not checked.

## More findings (gap-closing rounds, Nov 2026)

- **Sector foreign-ownership caps:**
  - telecom mobile operators 85% (at least 15% local), infrastructure 65%, international connectivity 49%
    (Telecommunication Network and Licensing Policy 2025);
  - banks: no person or family over 10%, Bangladesh Bank approval above 5% (Bank Company Act s.14Ka / 14Kha);
  - Bangladesh-flag ships need more than 50% citizen ownership (Merchant Shipping Ordinance s.2(3));
  - insurance foreign cap is set by Government (Insurance Act s.22; the 60% figure is press only).
- **Non-residents:** may buy Treasury bonds and Government sukuk through NFCA / NITA (T-bills are for residents
  only). No residency test was found for corporate bonds or sukuk.
  - Listed shares may be bought and sold without Bangladesh Bank approval, and the proceeds repatriated (GFET
    ch.9).
- **Multilateral lenders:** interest to IFC, ADB, IBRD / IDA and IsDB is exempt under their Bangladeshi Acts / Orders,
  and AIIB under its treaty. Get the NBR certificate before paying gross. Murabaha mark-up paid abroad is
  "interest" (ITA s.2(88)), so the 10% rate applies.
- **Banks' capital bonds** (Basel III, BRPD 18/2014 Annex 4):
  - AT1: perpetual, call only after 10 years, non-cumulative coupons, conversion or write-down at a trigger.
  - Tier 2: at least 5 years, CAMELS 1-2, rated grade 3 or better, amortised 20% a year in the last 5 years.
- **Islamic:**
  - DSEX Shariah screens: debt < 33%, receivables < 49%, cash + interest-bearing securities < 33% of the 36-month
    average market value; non-permissible income < 5%. S&P moved to 30% in Sep 2026; whether DSE has followed is a
    regulator question.
  - Issuers must follow the BSEC Shari'ah Advisory Council's pronouncements.
  - Sukuk stamp duty: art.26 or art.63 (0.1%, cap Tk 10 lakh). Transfers of receivables to an SPV are exempt.
- **Fees:**
  - RJSC (2023 notification), capital registration: nil to Tk 10 lakh, Tk 80 per lakh to Tk 50 lakh, Tk 130 per
    lakh above.
  - RJSC charge registration: Tk 250 to Tk 5 lakh, then Tk 200 / Tk 100 per Tk 5 lakh.
  - Mortgage registration fee: Registration Act s.78A(c).
- **Credit rating agencies registered with BSEC:** CRISL, CRAB, NCR, ECRL, ARGUS, WASO, Alpha, BDRAL. All use one
  mandatory scale.

## Bank loans, rescheduling and refinance (Nov 2026 round)

- **Exit and rescheduling:**
  - Normal exit: down payment at least 5% in cash (BRPD CL 05/2025 para 2(গ)); management may approve exits up to
    Tk 20 lakh; an exit loan can never be rescheduled again.
  - Special support (BRPD 07/2025): applications must be decided within 3 months (BRPD-1 CL 16/2026); the Tk 300
    crore+ selection committee was repealed.
  - A separate one-time special exit for Bad / Loss loans as at 30 Jun 2026 runs to 31 Dec 2026 (BRPD-1 CL 23 and
    39 of 2026).
  - Suits against the Government, Bangladesh Bank or the bank must be withdrawn first (BRPD-1 CL 25/2026).
  - Large Loan Restructuring (BRPD 04/2015) was a one-time 2015 window; it binds only loans restructured under it.
- **Refinance windows** (each its own route; rate = the most the borrower pays):

  | Scheme | Rate | Cap and terms |
  |---|---|---|
  | GTF Taka (SFD 07/2022) | 5% | Tk 200 crore per borrower, 70:30, 5-10 years, energy audit |
  | GTF USD / EUR | 5% | |
  | Green products (SFD 02/2023) | 5% (solar pumps 3%) | |
  | Export diversification (SFD 02/2026) | 7% | |
  | ICT (SFD 04/2026) | 4% | Tk 50 crore, 80:20 |
  | Pre-shipment | 6% for new loans from 1 Oct 2026 | Tk 200 crore outstanding per group; revived Apr 2026 after lapsing in 2025 |

- **CMSME:** the small trading enterprise loan cap is Tk 8 crore (SMESPD 01/2025); loans from all lenders together
  stay within the category maximum.
- **Rating grades:**
  - Bangladesh Bank grade mapping (`bb_rating_grade_mapping`): AAA to AA- = 1, A = 2, BBB = 3, BB = 4, B = 5,
    C / D = 6.
  - Corporate risk weights 20 / 50 / 100 / 100 / 150 / 150%, unrated 125% (BRPD 18/2014, BDRAL added by BRPD
    20/2021).
- **Finance-company borrowers:** finance companies may give the bank special rescheduling terms (2% cash down
  payment, up to 10 years incl. 2 years grace; FCRPD Circular 05/2026). Their window stays open to **31 Dec 2026**
  (FCRPD CL 19/2026), after the bank window closed on 30 Sep 2026. The finance-company special exit (FCRPD 04/2026)
  needs full payment at once, allows no principal waiver, and requires an internal-audit / HICC check.
- **Banks' investment in redeemable preference shares (DOS 04/2019):** non-listed, non-convertible, cumulative,
  up to 5 years. It counts within the single-borrower limit and is reported to the CIB as a loan; it is outside
  capital-market exposure. Provisioning since 30 Jun 2023 (DOS 01/2023) is on principal only: 25% / +25% / 100%
  as dividends stay unpaid for 1 / 2 / 3 consecutive years. Unpaid dividend is provided 50% at 6-12 months and 100%
  at 12 months or more (BRPD 04/2022).

## Loan security, recovery and the market framework (map review, Nov 2026)

- **Security over movables:** Secured Transactions (Movable Property) Act 2023 (Act 49 of 2023, in force 1 Aug 2024).
  - Registration / possession / control; priority by registration.
  - Self-help only with both parties' consent.
  - Charges registered at RJSC under CA s.159 are deemed registered.
  - The registry authority is not yet confirmed operational (FID question).
- **Charges:** register with RJSC within 21 days (CA s.159).
  - Registrar's certificate is conclusive (s.165); modifications in 21 days (s.167(3)); satisfaction in 21 days
    (s.172); court extension (s.171); foreign companies (s.391).
  - Return of allotment within 60 days (s.151); share / debenture certificates within 90 days (s.158(1));
    "debenture" includes bonds (s.2(1)(cha)).
- **Recovery:** Artha Rin Adalat Ain 2003.
  - s.12: sell pledged / mortgaged property before suing.
  - In-suit (s.22) and appeal (s.44A) mediation only.
  - Lenders include IFC, ADB, IsDB, IBRD, IDA and CDC.
  - Other recovery tools: NI Act s.138 (dishonoured cheques; above Tk 5 lakh to the Joint Sessions Judge since
    2026); Contract Act guarantees (ss.124-141) and pledge (ss.172-178).
- **Loan classification:** BRPD 15/2024 master (1 Apr 2025; Sub-standard at 3 months overdue).
  - BRPD 05/2025: term-loan past-due rule and reporting forms.
  - Unclassified CMS / short-term agri provision 0.50% to 31 Dec 2026 (CL 29/2025).
- **Zones:** the BEPZA Act 1980 still applies. The Private EPZ Act 1996 was repealed from 2 Feb 2026. Zone-enterprise
  borrowing: FEPD-1 32/2026 Part B.
- **Market framework:**
  - Securities and Exchange Rules 2020 r.13-15: issuer reporting, panel auditor, audit in 120 days.
  - Mutual Fund Rules 2025 (in force 12 Nov 2025). REIT Rules 2024 (minimum fund Tk 200 crore, sponsors 20%, 90%
    payout). Exchange Traded Derivatives Rules 2019 (nothing traded yet).
  - Public Debt Act 2022 (repealed the 1944 Act).
  - Whistleblower Protection Rules 2026 in force (Gazette 24 May 2026).
  - Z-category directive 20 May 2024: 2 years without a dividend, AGM default, etc.; sponsors frozen.
  - No GDR / ADR framework.
- **Press-only claims** (SECONDARY, confirm with BSEC / MoF before relying on them):
  - IPO proceeds to be used within five years;
  - the Finance Ministry letter of 5 Oct 2026 lifting the 2010 direct-listing bar.
- `map_review_2026_11` in the rules file lists every point where a secondary reference map differed from the primary
  texts, and which text won.

## Last research round (Nov 2026)

- **Public interest entities (FRA 2015, official Bangla text; FRC notices 2023):** a company is a PIE if, for the
  previous year:
  - its revenue was above Tk 50 crore, **or**
  - it met 2 of 3 tests: at least 50 staff, assets above Tk 30 crore, liabilities above Tk 10 crore.

  A PIE needs an FRC-enlisted auditor, whether or not it raises money; this catches many unlisted mid-size
  companies.
- **Mutual funds as investors (Mutual Fund Rules 2025):**
  - they may buy only main-board / SME-platform shares, IPO / QIO / RPO / rights subscriptions, government
    securities, and listed debt or sukuk rated at least A;
  - no unlisted securities or ATB equity;
  - one fund at most 10% of a company's paid-up capital, and one asset manager's funds together at most 25%.

  So a private placement cannot be sold to mutual funds.
- **Margin eligibility (Margin Rules 2025, amended Aug 2026):** not marginable are:
  - G / N / Z categories, and SME / ATB / OTC boards;
  - P/E above 40 or negative EPS;
  - a going-concern qualification.

  A new listing is not marginable until it moves to category A or B. Margin loans cannot fund IPO or rights
  subscriptions.
- **Finance companies' provisioning (DFIM 03/2025):**
  - listed securities at market value;
  - unlisted preference shares / bonds 25% / 50% / 100% at successive year-ends with the cash return unpaid;
  - commercial paper 20% / 50% / 100% by classification.
- **Loans:**
  - continuous-loan renewal rules BRPD-1 Circular 05/2026 (valid to 31 Dec 2027);
  - Bangladesh Bank now numbers BRPD circulars as BRPD-1 / 2 / 3 (2026).
- **Secured Transactions Act Schedule:** 16 classes of movables; items 7, 8, 9 and 14 await rules.
- **Pre-suit mediation:** the Commercial Courts Act 2026 needs rules not yet made. Cheque cases up to Tk 3 lakh go
  first to district Legal Aid mediation in notified districts (Legal Aid (Amendment) Act 2026).
- **Mediation institutions (BRPD-2 Circular 04/2026, read 23 Nov 2026):** Bangladesh Bank enlists ADR mediation
  institutions for defaulted bank and finance-company loans (3-year enlistment; panels of at least 5 mediators incl. an
  accountant and a lawyer). Voluntary, alongside the Artha Rin route.
- **Bangladesh Bank circulars to 23 Nov 2026** were checked in a browser (bb.org.bd blocks scripts). New rules:
  - the Tk 20,000 crore closed-industry refinance scheme (BRPD-1 Circular 13/2026 as amended by CL 37): working
    capital for large closed / under-used industries and services, at most Tk 200 crore per borrower or group,
    1-year continuous loan, borrower rate at most 7% with 6 months' interest grace;
  - the JICA-funded FDIPP credit line (FEID Circular 01/2017 and letters to FDIPP CL 01/2026): FDI-linked companies
    and Bangladeshi suppliers to Japanese firms, borrower rate at most 5%, at least 30% own funds;
  - the CMSME size table (SMESPD 01/2025) is in rule `cmsme_size_table_2025`.
  No manual downloads remain.

## Known limits

All research gaps from the source texts are closed (Nov 2026). What remains cannot be answered from a published text
the agent can reach, and is listed in the rules file (and on the "Open points" sheet of every route screen):
- `manual_downloads`: a circular that exists but must be downloaded by hand (bb.org.bd blocks automated access).
- `regulator_questions`: the exact question to put to BSEC, Bangladesh Bank, the IBA, NBR, RJSC, the exchanges or
  the Department of Registration.
- `watch_list`: drafts not yet in force (public-interest-company rules, Islamic Banking Act, Companies (Third
  Amendment) Act).
- `no_rule_exists`: confirmed absence of a rule (syndicated loans, debt-equity norm, minimum bond size).
- `out_of_scope_gaps`: bank-loan / refinance points left for a later round.
- `closed_gaps`: what was resolved, how and from which text.
Re-check the one-year Bangladesh Bank consolidated FE circulars and the BSEC laws page before relying on a rule after
the `verified_on` date.
