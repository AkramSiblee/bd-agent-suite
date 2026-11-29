---
scope: Dividends (rates, TDS), stock dividends, retained-earnings tax, listed securities gains
tax_years: AY 2026-27 onward (FA 2026)
status: updated 2026-11-06; [V] from FA 2026 gazette and ITA English text
---
# Dividends and listed securities

## 1. Rules
- "Dividend" defined in s.2(81); FA 2026 adds profit distributed by a joint venture to its partners (s.2(81)(u)) `[V]`.
- **Rates on dividend income** – Seventh Schedule para 2 as substituted by FA 2026 `[V]`: individuals 15%; all other taxpayers 20%. (FA 2024 text: companies 20%; others at their slab rate.)
- **TDS on dividends** – s.117 as substituted by FA 2026 `[V]`: a Bangladesh company paying a resident shareholder or unit holder deducts 15% (individual) or 20% (other); not applicable to tax-exempt dividends under Sixth Schedule Part 1 para 32 (onward distribution of taxed dividends by a company keeping a separate account).
- Company rates in Schedule 2 exclude dividends from Bangladesh companies (taxed under the Seventh Schedule).
- Non-resident shareholders: s.119 (non-resident rates; DTAA limits) `[V heading; rates verify by treaty]`; tax deducted from a non-resident without a PE is final.
- **Paying companies** – listed companies (except banks, insurers, leasing and finance companies) `[V]`: 10% additional tax on (30% of post-tax profit - dividend) if less than 30% is distributed (s.22); 10% on stock dividends if stock dividend exceeds cash dividend or only stock dividend is declared (s.23).
- **Gains on listed securities**: individuals exempt up to BDT 50 lakh (non-sponsor, non-director, non-placement shares) (Sixth Sch. Part 1 para 36); above that, 15% (Seventh Sch. para 1(b)) `[V]`. TCS on share transfers: ss.134-137 (e.g. stock exchange members 0.05%) `[V headings; rates check]`.

## 2. Calculations
- Dividend tax = 15% (individual) / 20% (other) of dividend; credit the s.117 TDS. Use `calc_withholding.wht_amount("dividend_resident_individual", ...)`.

## 3. Planning
- For individuals the 15% final-style rate is below slab rates above about BDT 1.1 million of income (20%+ bands): dividends can be cheaper than salary for owner-managers – compare total company + personal tax.
- Listed companies: distribute at least 30% in cash and avoid stock-only dividends.

## 4. Traps
- Assuming the historic 10% individual rate.
- Treating the dividend as slab-rate income for individuals after FA 2026.

## 5. Examples
- Individual receives BDT 1,000,000 cash dividend from a Bangladesh company: TDS 150,000 = tax on that income.

## 6. Conflicts
- #18 resolved: 15% individual `[V]`.

## 7. Sources
- Finance Act 2026 ss.23, 28-29, 72, 158 `[V]`; ITA 2023 ss.2(81), 22, 23, 117, 119; Sixth Sch. Part 1 paras 32, 36; Seventh Sch. (Authentic English Text) `[V]`.
- See also: Deemed dividends (s.2(81)(g)) and shareholder loans: `shareholder_related_party_payments.md`; salary vs dividend for owners: `owner_manager_planning.md` and `calc_ownermgr.py`.
