---
scope: Individual slab rates, tax-free thresholds by category, minimum tax, rate schedule by assessment year
tax_years: AY 2025-26 (baseline), AY 2026-27 to AY 2030-31 (five-year schedule)
status: updated 2026-11-08; AY 2025-26 [V] (Finance Act 2024 Sch.3); AY 2026-27 to 2030-31 [V] (Finance Act 2026 Sch.2)
---
# Personal income tax: rates, thresholds, minimum tax

## 1. Rules
- **Legal basis.** Finance Act 2026 (Act 96 of 2026, assented 30 Jun 2026, effective 1 Jul 2026), section 160 and Schedule 2 (তফসিল-২) Part 1, set the income tax rates for five assessment years, AY 2026-27 to AY 2030-31 `[V]` (Gazette Extraordinary 30 Jun 2026, pp. 20424-20426). Rates apply to individuals, including non-resident Bangladeshis, and Hindu undivided families (HUF).
- **Who is outside the slab table.** A non-resident who is not a non-resident Bangladeshi pays a flat 30% on total income (Sch. 2 Part 1, Anuchhed-gha para 2) `[V]`. A non-company tobacco manufacturer pays 45% on that business income (para 3) `[V]`.

| Band (after the tax-free threshold) | AY 2026-27, 2027-28 | AY 2028-29, 2029-30 | AY 2030-31 |
|---|---|---|---|
| Tax-free threshold (general) | 400,000 | 450,000 | 500,000 |
| Next 300,000 | 10% | 10% | 10% |
| Next 400,000 | 15% | 15% | 15% |
| Next 500,000 | 20% | 20% | 20% |
| Next 2,000,000 | 25% | 25% | 25% |
| Next band | rest at 30% | next 26,350,000 at 30% | next 26,300,000 at 30% |
| Remainder | – | 35% | 35% |

- **Category thresholds** `[V]`:

| Category | AY 2026-27, 2027-28 | AY 2028-29, 2029-30 | AY 2030-31 |
|---|---|---|---|
| Woman, or aged 65 or over | 450,000 | 500,000 | 550,000 |
| Third gender, or person with disability | 525,000 | 575,000 | 625,000 |
| Gazetted war-wounded freedom fighter; gazetted "July fighter" injured in the July 2024 uprising | 550,000 | 600,000 | 650,000 |

- Parent or legal guardian of a person with disability: threshold +50,000 for each such child or ward; if both parents are taxpayers only one claims it `[V]`.
- **Minimum tax** (individual whose total income exceeds the tax-free threshold): BDT 5,000; BDT 1,000 for a new taxpayer `[V]` (Sch. 2 Part 1 para (cha) of each Anuchhed). The location tiers used up to AY 2025-26 (3,000-5,000) no longer apply.
- Net-wealth surcharge, environmental surcharge and the rebate are in `surcharge_wealth_environment.md` and `investment_rebate.md`.
- The Finance Bill 2026 proposed a BDT 375,000 threshold; the Act enacted 400,000. Any source quoting 375,000 for AY 2026-27 is quoting the Bill.
- **AY 2025-26** (income year 2024-25) – Finance Act 2024 Schedule 3 (rates for the tax year starting 1 Jul 2025) `[V]`: nil to 350,000; next 100,000 at 5%; next 400,000 at 10%; next 500,000 at 15%; next 500,000 at 20%; next 2,000,000 at 25%; rest 30%. Thresholds: woman/65+ 400,000; disability/third gender 475,000; gazetted war-wounded freedom fighter 500,000; parent of a disabled child +50,000. Minimum tax by location: Dhaka North/South and Chattogram city corporations 5,000; other city corporations 4,000; elsewhere 3,000. The slab table also covered partnership firms that year.
- **How the years line up** `[V]`: each finance law sets income tax rates for the *next* tax year. Ord. 28 of 2025 / Act 89 of 2026 Schedule 2 set AY 2026-27 (threshold 375,000) and Schedule 3 set AY 2027-28; the Finance Act 2026 then replaced both with the five-year schedule above (threshold 400,000).

## 2. Calculations
- **All heads together**: `calc_individual.individual_tax(ay, salary=..., house_property=..., business=..., agricultural=..., other_slab=..., capital_gains=[...], eligible_investment=..., net_wealth=..., cars_cc=..., filing_date=..., tds_paid=..., advance_tax_paid=...)` – employment income, slab tax, rebate, minimum tax, filing window, separate-rate capital gains, net-wealth and environmental surcharges, credits and balance. Final-tax sources (e.g. savings-certificate profit) stay outside slab income.
- `calc_pit.slab_tax(ay, ti, category, parent_of_disabled_child)` and `calc_pit.income_tax(...)` cover AY 2025-26 to AY 2030-31; AY 2031-32 and later are refused (not legislated).
- Test seeds: AY 2026-27 BDT 1,000,000 -> 75,000; AY 2028-29 BDT 1,000,000 -> 67,500; AY 2028-29 BDT 40,000,000 -> 12,095,000; AY 2030-31 BDT 30,000,000 -> 8,580,000.

## 3. Planning
- The five-year schedule is known in advance: income that can be timed (bonuses, capital receipts, property sales) can be compared across years with `income_tax`; from AY 2028-29 a 35% band applies to total income above BDT 30 million (30,000,000 for a general taxpayer in both AY 2028-29 and AY 2030-31; the band widths are set so the 35% start point stays at 30 million), so very large one-off income is cheaper before AY 2028-29.
- Use category thresholds: keep the evidence (age, disability certificate, gazette notification for freedom fighters / July fighters).
- Parents of a child with disability: decide which parent claims the 50,000 add-on (only one may).

## 4. Traps
- Applying the old 5% slab to AY 2026-27 or later.
- Using the Bill thresholds.
- Forgetting the minimum tax once total income exceeds the threshold.
- Applying the slab table to a non-resident foreign national (flat 30%).

## 5. Examples
- See `scenarios/sc01_salaried_individual_ay2026_27.md` and `scenarios/sc02_thresholds_and_minimum_tax.md`.

## 6. Conflicts
- `conflicts_to_confirm.md` #1-#6: Bill vs Act thresholds are resolved in favour of the Act `[V]`.

## 7. Sources
- Finance Act 2026 (Act 96 of 2026), s.160 and Schedule 2 Part 1, Bangladesh Gazette Extraordinary 30 Jun 2026 (NBR: https://nbr.gov.bd/uploads/acts/Finance_Act_2026.pdf) `[V]`.
- PwC Bangladesh, Finance Act 2026: Key Amendments (Jun 2026) `[S]` – consistent with the Act for AY 2026-27.
