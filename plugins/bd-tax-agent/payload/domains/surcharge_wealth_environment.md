---
scope: Net-wealth surcharge, tobacco and education surcharges, environmental surcharge on cars, statement of assets and liabilities
tax_years: AY 2026-27 to AY 2030-31 (Finance Act 2026 Schedule 2 Parts 2-3)
status: updated 2026-11-06; rates [V] from the FA 2026 gazette
---
# Surcharge (net wealth, tobacco, education) and environmental surcharge

## 1. Rules
- "Surcharge" includes environmental surcharge, tobacco surcharge and other surcharges, ITA s.2(86kha) inserted by FA 2026 `[V]`. Surcharge is also within "tax", s.2(21) as substituted `[V]`.
- **Net-wealth surcharge on individuals** (FA 2026 Sch. 2 Part 2 Anuchhed-ka; AY 2026-27 to 2030-31) `[V]`: a percentage of the income tax computed at the Schedule 2 slab rates, based on net assets shown in the statement of assets and liabilities under ITA s.167:

| Net wealth / trigger | Surcharge on tax |
|---|---|
| Up to BDT 4 crore (40 million) | nil |
| Over 4 crore up to 10 crore; OR more than one motor car in own name; OR house property over 8,000 sq ft in total | 10% |
| Over 10 crore up to 20 crore | 20% |
| Over 20 crore up to 50 crore | 30% |
| Over 50 crore | 35% |

- **Other surcharges** (Anuchhed-kha) `[V]`: 2.5% of income from manufacturing cigarettes, bidi, zarda, gul or any tobacco product; 2.5% of the income of any school, college, university or other educational institution that does not provide accessibility for persons with disabilities as required by law.
- **Environmental surcharge** (Sch. 2 Part 3) `[V]`: an individual with more than one motor car pays for each car other than the one with the lowest charge:

| Engine | BDT per car per year |
|---|---|
| up to 1,500 cc | 25,000 |
| 1,500-2,000 cc | 50,000 |
| 2,000-2,500 cc | 75,000 |
| 2,500-3,000 cc | 150,000 |
| 3,000-3,500 cc | 200,000 |
| over 3,500 cc | 350,000 |

  Collected at source by the registration/fitness authority at registration or fitness renewal; multi-year renewals: later years due by 30 June of each year (arrears = unpaid amount + current year); if unpaid, the DCT collects at return processing or assessment; not refundable and not adjustable against any other tax. "Motor car" excludes bus, minibus, coaster, prime mover, truck, lorry, tank lorry, pickup van, human hauler, auto-rickshaw and motorcycle.
- **Statement of assets and liabilities**: s.167; DCT may demand it for any year by notice, failure makes the return incomplete (s.167(7)-(8) as amended by FA 2026) `[V]`. Life-style expenditure statement: s.168 (same) `[V]`.
- Separately, advance income tax on private cars (s.153, adjustable) – see `travel_vehicle_levies.md`.

## 2. Calculations
- `calc_pit.surcharge_rate(net_wealth, extra_trigger)` and `income_tax(..., net_wealth=...)`; `calc_pit.environmental_surcharge([cc, cc, ...])`.
- Test: net wealth 50m, tax 75,000 -> surcharge 7,500 (10%). Three cars 1,300/2,200/3,200 cc -> environmental surcharge 275,000.

## 3. Planning
- The second car or a house above 8,000 sq ft triggers the 10% surcharge even below BDT 4 crore of net wealth: weigh this when registering a car in an individual's name versus a company's.
- Asset valuation in the statement (cost basis) drives the bracket; consistency across years matters for life-style audits.

## 4. Traps
- Ignoring the car/house triggers below 4 crore.
- Assuming the environmental surcharge can be set off against income tax (it cannot).

## 5. Examples
- Net wealth BDT 50m with tax 75,000 -> surcharge 7,500 (10%).
- Two cars, 1,500 cc and 2,400 cc: environmental surcharge 75,000 on the 2,400 cc car; the 1,500 cc car is exempt.

## 6. Conflicts
- `conflicts_to_confirm.md` #19: resolved by the gazette `[V]`.

## 7. Sources
- Finance Act 2026 (Act 96 of 2026) s.160(5) and Schedule 2 Parts 2-3, Gazette 30 Jun 2026 pp. 20429-20431 `[V]`; ITA ss.2(21), 2(86kha), 167, 168 `[V]`.
