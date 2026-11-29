---
scope: Travel tax (Travel Tax Act 2003), advance income tax on private cars, commercial vehicles, aircraft and firearms, environmental surcharge
tax_years: FY 2026-27 onward
status: updated 2026-11-06; Travel Tax Act text [V] (bdlaws compiled text, amendments to 2006 shown); ITA vehicle tables [V] (FA 2026)
---
# Travel and vehicle levies

## 1. Rules
- **Travel tax – Travel Tax Act 2003 s.3 as substituted by Finance Act 2023 s.12** (bdlaws act-print-1431) `[V]`, per passenger: by air to North/South America, Europe, Africa, Australia, New Zealand, China, Japan, Hong Kong, North Korea, Vietnam, Laos, Cambodia or Taiwan **BDT 6,000**; by air to a SAARC country **2,000**; by air to any other country **4,000**; **domestic flights 200**; by land or water to any country **1,000**. Passengers aged 12 or under pay half. Exempt (s.4): children 5 or under, Hajj pilgrims, blind persons, cancer patients and stretcher-bound disabled persons, UN officials and families, diplomatic members of missions, and other listed categories. Collectors failing to deposit pay the tax plus **2% a month**; review by NBR (apply within 30 days, decided in 60). Calculator: `calc_excise.travel_tax(route, age, exempt)`.
### Travel tax
- **Travel Tax Act 2003** (ভ্রমণ কর আইন, Act 5 of 2003, 27 Feb 2003) `[V]`: tax on every passenger leaving Bangladesh for another country by air, land or water; ceiling BDT 10,000 per passenger, s.3(1); the Government may set rates by rules, s.3(2).
- **Default rates in the Act** (apply until rates are set by rules), s.3(3) `[V]`: by air to North/South America, Europe, Africa, Australia, New Zealand or the Far East BDT 2,500; SAARC countries BDT 800; other countries by air BDT 1,800; by land BDT 500; by water BDT 800; passengers aged 12 or under pay half. Current rates may have been changed by rules or Finance Acts `[verify]` (air tickets also carry excise duty – `excise_duty.md`).
- Collected per prescribed procedure (usually in the ticket price) and deposited within the set time; late deposit: 2% a month penalty; NBR may freeze accounts or stop an airline's flights for non-deposit, ss.3(5)-(6), 3ka `[V]`.
- **Exempt** (s.4(2)) `[V]`: children aged 5 or under; cancer patients; blind persons; wheelchair users; flight crew on duty; diplomats and families; UN officials and families; Hajj/Umrah pilgrims to Saudi Arabia; visa-free transit passengers staying up to 72 hours; Bangladeshi airline staff on free/concession tickets. Further exemptions by Government notification, s.4(1).
### Advance income tax on vehicles, aircraft, firearms (ITA as amended by FA 2026)
- **Private cars**, s.153 (adjustable against income tax) `[V]`, per car per year at registration/fitness renewal:

| Engine | BDT |
|---|---|
| up to 1,500 cc | 25,000 |
| 1,500-2,000 cc | 50,000 |
| 2,000-2,500 cc | 75,000 |
| 2,500-3,000 cc | 200,000 |
| 3,000-3,500 cc | 250,000 |
| 3,500-4,500 cc | 400,000 |
| over 4,500 cc | 500,000 |
| microbus or double-cabin pickup | 40,000 |
| EV up to 200 kW / 200-300 / 300-400 / over 400 kW | 25,000 / 50,000 / 75,000 / 100,000 |

- **Commercial vehicles**, s.138 (final tax) `[V]`: buses BDT 20,000-50,000; minibus/coaster 12,500-25,000; trucks/lorries 7,500-50,000 by payload; pickup, human hauler, tractor, maxi, auto-rickshaw 7,500; cranes/excavators/heavy and special-purpose vehicles 50,000; taxicabs 7,500 (non-AC) or 15,000 (AC). Multi-year registration: later years due by 30 June; arrears added. Exempt: Government, Government/local government projects, diplomats/UN, development partners, persons exempt from filing, Board-certified entities.
- **Civil aircraft**, s.138ka (new): helicopter/chopper BDT 10 lakh a year `[V]`.
- **Firearms**, s.153ka (new): gun, shotgun or rifle BDT 50,000; pistol or revolver BDT 100,000, at licence issue/renewal `[V]`.
- **Environmental surcharge** on second and further cars: BDT 25,000-350,000 by cc – `surcharge_wealth_environment.md` `[V]`.
- PSR needed for registration/ownership change/fitness of cars, three-wheelers and 150 cc+ motorcycles, s.264 `[V]`.
- Import duties on vehicles (CD, SD, VAT, AIT, AT): `customs_valuation_assessment.md`; EV import incidence cut to 64% `[S]`.

## 2. Calculations
- `calc_pit.environmental_surcharge([cc, ...])`; `duty_stack` for imports. Car advance tax: table lookup.

## 3. Planning
- An individual with a 2,600 cc car pays BDT 200,000 advance tax a year (creditable) and, if it is a second car, a further BDT 150,000 environmental surcharge (not creditable) plus the 10% wealth surcharge trigger.

## 4. Traps
- s.153 private-car tax is adjustable; s.138 commercial-vehicle tax is final.
- Environmental surcharge is neither refundable nor adjustable.

## 5. Examples
- Family of three flying Dhaka-London (two adults, one 10-year-old): travel tax 6,000 + 6,000 + 3,000 = **BDT 15,000** (`calc_excise.travel_tax`); air-ticket excise on top (Europe BDT 4,000 a ticket).

## 6. Conflicts
- Travel tax rates: settled – Finance Act 2023 enacted them (see Rules) `[V]`; separate from the excise duty on air tickets (`excise_duty.md`).

## 7. Sources
- Travel Tax Act 2003, compiled Bangla text hosted at https://nbr.gov.bd/uploads/acts/23.pdf `[V]`.
- Finance Act 2026 ss.81-82, 85-86 (ITA ss.138, 138ka, 153, 153ka), Sch. 2 Part 3 `[V]`.
