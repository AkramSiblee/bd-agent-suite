---
scope: Customs duty charge, regulatory duty, valuation, exchange rate and rate date, duty stack, assessment, appeals and penalties
tax_years: FY 2026-27 (Customs Act 2023 as amended by the Finance Ordinance 2025 and Finance Act 2026)
status: updated 2026-11-06; Act sections [V] (Authentic English Text SRO 441-Law/2025 dated 9 Nov 2025, includes Finance Ordinance 2025; FA 2026 gazette)
---
# Customs: charge, valuation and assessment

## 1. Rules
- **Law**: Customs Act 2023 (Act 57 of 2023), which replaced the Customs Act 1969. Authentic English Text: SRO 441-Law/2025 dated 9 Nov 2025 (Gazette 13 Nov 2025) – includes Finance Ordinance 2025 (Ord. 28 of 2025) amendments `[V]`. FA 2026 Chapter 4 amendments (ss.161-179) apply from 1 Jul 2026 `[V]`.
- **Charge**, s.18(1) `[V]`: customs duty on imports and exports at First Schedule rates (Bangladesh Customs Tariff). No duty/tax collected on a consignment worth up to **BDT 4,000** (raised from 2,000 by the Finance Ordinance 2025) under Board procedure. FA 2026 replaced the First Schedule with a separately printed tariff (e.g. personal desktop computers and their processing units 0%; certain HS 0801 nuts 25% -> 15%) `[V]`.
- **Regulatory duty (RD)**, s.18(2)-(4) `[V]`: by Government notification, on top of CD, up to twice the highest CD rate in the First Schedule; each RD notification lapses automatically at the end of the financial year in which it is issued.
- Countervailing, anti-dumping and safeguard duties: ss.19-23 (see `customs_trade_agreements_remedies.md`) `[V]`.
- **Valuation**, s.27 (subss.(1)-(2) substituted by the Finance Ordinance 2025) `[V]`: transaction value – the price actually paid or payable, or nearest ascertainable equivalent, for such or like goods sold at arm's length under fully competitive conditions at the time and place of import/export – assessed under the valuation rules. Export value includes transport to the customs station; the Government may fix export values or tariff/minimum values (declared value applies if higher).
- **Exchange rate**, s.27(4) `[V]`: average rate over the 30 days before the last working day of the third week of the month preceding the month of registration of the goods declaration, fixed by the Board.
- **Rate date**, s.30 `[V]`: rates, value, exchange rate, classification and origin as on the date the goods declaration is registered (s.83); warehouse clearances: date of the ex-bond declaration; otherwise date of payment; pre-arrival declarations: date of arrival notification.
- **Landing charge** of 1% of CIF in assessable value: in the valuation rules/practice `[S, verify in Customs Valuation Rules]`.
- **Duty stack** (typical import) `[S]`: CD and RD on AV; SD on AV+CD+RD; VAT 15% on AV+CD+RD+SD; AIT (income tax, ITA s.120) 5% on customs value unless a rule-8 list applies `[V]`; AT (VAT-law advance tax) 7.5%.
- **Assessment**: provisional assessment must be finalised within **120 working days**, s.93(2) as substituted by FA 2026 `[V]`. Bills of entry may be cancelled with recorded reasons, s.86(3) (FA 2026) `[V]`.
- **Penalties** (s.171 table, FA 2026 changes) `[V]`: late goods declaration (ss.81, 82, 84) BDT 5,000-50,000; s.21-type offences: all duties plus a fine of at least BDT 1 lakh up to twice the goods value and confiscation; other items up to BDT 1 lakh and confiscation.
- **Appeals** `[V]`: Commissioner (Appeals) s.220; Appellate Tribunal s.226; appeal deposit **1%** of the disputed duty, tax and penalty, s.223(1) as substituted by FA 2026; High Court Division within 90 days of the Tribunal's order, s.229 as substituted – non-customs appellants deposit **2%**.
- Recovery from third parties and banks holding a defaulter's money, s.238(1)(chha) (FA 2026) `[V]`. Customs agents need a licence for customs stations and FTZs, s.243 (FA 2026) `[V]`.
- FY 2026-27 budget: tariff changes on 261 lines; RD withdrawn on 113 products; EV import incidence (up to USD 25,000) cut from 93% to 64% `[S]`.
- Systems: ASYCUDA World; Bangladesh Single Window (Board may assign BSW work, s.175(2) proviso, FA 2026) `[V]`.
- **Withholding Tax Rules 2026 (SRO 210-Law/Income Tax-1/2026, 8 Jun 2026, in force 1 Jul 2026)** `[V]`:
  - Import AIT under ITA s.120 (rule 8): 5% of customs value by default; 0% (essentials, fertilisers, raw cotton, capital machinery not for commercial import, EV chassis/chargers, aircraft, large ocean vessels, dialysis equipment), 0% for listed imports from Bhutan, 1% (electronics/mobile components, medical aids), 2% (grains, oilseeds, feed inputs, petroleum, ores, steel bars, computers and IT equipment), 3% (raw materials of industrial-IRC VAT-registered manufacturers), 20% (Table 6) and BDT 600 per tonne (Table 7) lists – see `reference/withholding_rules_2026.md`.

## 2. Calculations
- `calc_customs.duty_stack`.

## 3. Planning
- Rate date = goods declaration registration: file promptly when a rate rise is expected (or wait for a cut) – RD notifications lapse each 30 June.
- Compare duty-paid import with the bonded or Free Trade Zone route (`customs_bonded_drawback_ftz_aeo.md`).

## 4. Traps
- Tariff lines and RD change by SRO/notification mid-year.
- Late goods declarations now carry a BDT 5,000-50,000 penalty.
- Using the Customs Act 1969 section numbers.

## 5. Examples
- `scenarios/sc07_import_duty_stack.md`.

## 6. Conflicts
- #16: Customs Act 2023 commencement **6 Jun 2024** confirmed – the 2024 Baggage Rules were made to take effect on that date "as the Customs Act 2023 comes into force" (SRO 203/2024 rule 1(3)) `[V]`; landing charge: 1% of CIF added to reach assessable value under the Customs Valuation Rules 2000 (SRO 57-AIN/2000/1821/Customs, made under the 1969 Act – status under the Customs Act 2023 `[verify]`) per secondary sources `[S]`; NBR's valuation page names the rules only; bangladeshcustoms.gov.bd unreachable 8 Nov 2026`.

## 7. Sources
- Customs Act 2023, Authentic English Text, SRO 441-Law/2025 (https://nbr.gov.bd/uploads/acts/Customs_Act_23_English.pdf) ss.18-23, 27, 30, 86, 93, 171, 220-229, 238, 243 `[V]`; Finance Act 2026 ss.161-179 and Schedule 1 `[V]`; PwC `[S]`.
