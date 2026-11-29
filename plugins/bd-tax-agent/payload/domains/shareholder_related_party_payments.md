---
scope: Payments between a company and its shareholders, directors and related parties - deemed dividends (loans and advances to shareholders), director remuneration and perquisites, commission to shareholder directors, related-party interest (12% floor), rent paid to directors, TDS and return duties of shareholder directors
tax_years: AY 2026-27 onward (FA 2026 changes from 1 Jul 2026); ITA 2023 text current to FA 2024 for the base rules
status: created 2026-11-29; [V] from the ITA 2023 Authentic English Text (SRO 404-Law/2025, current to FA 2024) and FA 2026 provisions already recorded in the KB; Bangla text prevails
---
# Shareholder, director and related-party payments

Both years: income year 2025-26 = assessment year (tax year) 2026-27. FA 2026 changes apply from 1 Jul 2026 unless stated.

## 1. Rules
### 1.1 Deemed dividend - loans, advances and payments for shareholders `[V]`
- "Dividend" (ITA s.2(81)) includes **(g)** any payment by a company, by way of **advance or loan to a shareholder**, or any payment **on behalf of, or for the individual benefit of, a shareholder**, to the extent the company possesses **accumulated profits**. FA 2024 s.15(j)(a) deleted the word "private" (from 1 Jul 2024), so the rule now covers **every company**, listed or not (English text, current to FA 2024).
- Exclusions (s.2(81) proviso): (ii) a loan or advance to a shareholder in the **ordinary course of business** where **lending money is a substantial part of the company's business** (banks, finance companies); (iii) a later dividend that the company **sets off** against an amount already treated as a deemed dividend under (g) - to the extent of the set-off, it is not taxed again; (iv) bonus shares.
- "Accumulated profits" includes any reserve made up of allowances, deductions or exemptions under the Act (Explanation (a)).
- Other distributions that count as dividends (s.2(81)(a)-(f)): distributions of accumulated profits that release assets; debentures or deposit certificates issued to shareholders out of accumulated profits; liquidation distributions out of accumulated profits; capital-reduction distributions out of accumulated profits; profit remitted abroad by a foreign company (branch); fund distributions; FA 2026 adds profit distributed by a joint venture to its partners (s.2(81)(u)) - see `dividends_listed_securities.md`.
- "Shareholder" includes a preference shareholder (s.2(82)).
- Tax consequence: the deemed dividend is dividend income of the shareholder (individual 15%, others 20% - Seventh Sch. para 2, FA 2026) and the company must deduct tax under **s.117** as for any dividend `[V for the rate; whether s.117 TDS is applied by NBR on a deemed dividend in practice - verify]`.

### 1.2 Directors as employees `[V]`
- A director or managing director of a company is an **"employee"** (s.2(25)(a)), and any directorship is **"employment"** (s.2(35)(b)). Board-meeting fees, remuneration and bonus of a director are therefore **income from employment** (s.32), with TDS under **s.86** (see `pit_salary.md`, `withholding_tds_tcs_ait.md`).
- The s.32(2) exclusion for medical costs of heart, kidney, eye, liver, brain and cancer operations does **not** apply to a **shareholder director** (s.32(2)(a)/(ka)).
- Perquisites (s.32, valuation s.33) paid to any employee, directors included, above the s.55 per-employee cap are **inadmissible for the company**: BDT 25 lakh from FA 2026 (20 lakh under Act 89 of 2026; 10 lakh in the FA 2024 text) - `business_income_deductions.md`.
- **Commission or discount** paid by a company to its **shareholder director** is not deductible (s.55(c)); Act 89 widened it to sponsor, director and placement shareholders.
- Salary not paid by bank transfer is inadmissible (s.55; `business_income_deductions.md`).

### 1.3 Related-party interest and loans `[V]`
- Interest **received** from an **associate enterprise** below **12%** a year (lender not a bank, finance company or leasing company): the shortfall to 12% is deemed business income, s.46(11ka) (FA 2026).
- Interest **paid** by a resident (not a bank/FC/leasing company) on loans from an associate is deductible under s.53 as substituted (FA 2026); interest on borrowed funds lent on to associates is deductible subject to s.46(11ka), s.52(2) proviso.
- "Associated enterprise" for transfer pricing (s.233(2)): common management, control or capital; more than **25%** of voting power held directly or indirectly; more than half the board appointed by the other; common executive director; practical ability to control, etc. FA 2026 adds a general definition (s.2(86ka)) - see `transfer_pricing_thin_cap.md`.
- Loans **from** shareholders or directors: a non-individual receiving advances, loans or deposits other than by crossed cheque or bank transfer has deemed income (s.67(11), Act 89 of 2026); unexplained loans are deemed income under s.67 - `capital_gains.md`.

### 1.4 Rent paid to directors or shareholders
- Rent paid by a company for premises owned by a director or shareholder is deductible on general principles (s.49) if paid by bank transfer (s.55, rent not by bank inadmissible) and at an arm's-length level; the company deducts tax at source under **s.109** (rent; warehouses added by FA 2026) `[V for s.109; rates in reference/withholding_rules_2026.md]`.
- The landlord director reports the rent under "income from rent" (s.36-38) and credits the s.109 TDS.
- No specific rule caps rent to a related party; an excessive rent can be challenged as a non-business expense (s.55) or, for associated enterprises in scope, under transfer pricing (Chapter on transfer pricing, s.233 onward) `[verify whether domestic related-party transactions are in scope]`.

### 1.5 Return and disclosure duties `[V]`
- A **shareholder director** or **shareholder employee** of a company must file a return (s.166(1)(c)) and a **statement of assets and liabilities** (s.167(1)(e)), and a life-style expense statement (s.168(1)(d)).
- Directors are jointly liable for **unrecoverable tax of a private company** (s.257) - see `business_closure_exit.md`.
- A directorship is a PSR item (s.264(3) list) - `returns_tin_psr_deadlines.md`.

## 2. Calculations
- Deemed dividend = min(loan or payment to the shareholder, accumulated profits at the time) - amounts excluded by proviso (ii)-(iv). Tax = deemed dividend x 15% (individual) / 20% (other) via `calc_withholding.wht_amount("dividend_resident_individual", ...)`.
- Related-party interest top-up: deemed income = loan x 12% x period - interest actually charged.
- Owner salary vs dividend: `calc_ownermgr.compare_extraction` (see `owner_manager_planning.md`).

## 3. Planning
- Repay or properly document any shareholder current account before the company has accumulated profits, or declare a dividend and set it off (proviso (iii)) so the same money is not taxed twice.
- Pay directors' remuneration by bank transfer, deduct s.86 TDS monthly, and keep perquisites per director within the s.55 cap.
- Charge at least 12% on loans to associated companies, or accept the deemed income in the lender.
- Pay rent to a director at a documented market rent, by bank, with s.109 TDS.

## 4. Traps
- Treating a director's drawings as a "loan" when the company has accumulated profits: it is a dividend (s.2(81)(g)) and was taxable when paid.
- Paying commission to a shareholder director: not deductible (s.55(c)).
- Assuming the deemed-dividend rule is only for private companies: "private" was deleted by FA 2024.
- Shareholder directors who skip the statement of assets and liabilities (s.167).

## 5. Examples
- Private company, accumulated profits BDT 80 lakh, lends its director-shareholder BDT 50 lakh in income year 2025-26 (AY 2026-27): deemed dividend 50,00,000 (BDT 5,000,000); shareholder's tax at 15% = 750,000 `[rate start year for AY 2026-27 - verify]`. If the company later declares a BDT 5,000,000 dividend and sets it off against the loan, that dividend is not taxed again (proviso (iii)).
- Company lends BDT 1 crore to an associated company at 6% for a full year: deemed interest income 10,000,000 x (12% - 6%) = 600,000 (s.46(11ka)).

## 6. Conflicts
- None logged. Open: whether s.117 TDS applies at the time of a deemed-dividend loan `[verify]`; whether domestic related-party transactions fall within the transfer-pricing chapter `[verify]`.

## 7. Sources
- Income Tax Act 2023 ss.2(25), 2(35), 2(81)-(82), 32, 33, 36-38, 46, 52-53, 55, 67, 86, 109, 117, 166-168, 233, 257 (Authentic English Text, SRO 404-Law/2025, current to FA 2024) `[V]`; Finance Act 2024 s.15(j)(a) `[V]`; Finance Act 2026 changes as recorded in `business_income_deductions.md` and `dividends_listed_securities.md` `[V]`.
