---
scope: Supplementary duty (SD) on goods and services
tax_years: FY2026-27
status: updated 2026-11-08; tobacco MRP/SD SRO 129/2026 [V]
---
# Supplementary duty

## 1. Rules
- **Act 77 of 2026 (deemed from 9 Jan 2025)** `[V]`: Second Schedule SD changes – import stage: 08.02 30%->45%; fruit headings 08.04-08.10 20%->30%; 20.09 juices 20%->30%; 24.01 unmanufactured tobacco 60%->100%; paints 32.08-32.10 20%->30%; soap 34.01 45%->60%; 34.02 20%->30%. Supply stage: juices 20.09 10%->15%; carbonated beverages (BDS 1123:2013, caffeine ≤ 145 mg/l) **30%**, other-spec drinks 40%, flavoured/electrolyte drinks 30% (carbonated) / 15% (non-carbonated); cigarettes 2402.20.00 66%->67%; paints 5%->10%. Services: hotels/restaurants SD **30% only on bills where liquor is served or a floor show is held**; mobile SIM/RIM services **23%**; ISPs **10%**.
- SD is levied under the VAT & SD Act 2012: import stage (Second Schedule Table 1) and supply stage (Table 2) `[V]`.
- **FA 2026** `[V]`: Table 1 (import-stage SD) replaced in full (gazette pp. 20293-20330; long list by HS code, e.g. LED fittings 60%, lamps 45%, toys 20%, toothbrushes 20%, lighters 20% – use the gazette table, not memory); Table 2 (supply stage): new **nicotine pouches 35%** (retail price set at BDT 500 per 10 g) and **heated tobacco 67%**; cosmetics (33.04) 5% for lip, eye, hand/nail and powder products and 10% for others.
- **Special scheme for SD goods** – s.58 as substituted `[V]`: Board may set maximum retail prices (the VAT/SD value) and require tax stamps, digital banderols, QR/AR codes, RFID or perforation for SD goods.
- Tobacco without stamps/banderols or with fake ones: penalty equal to evaded tax up to double, s.85 (FA 2026) `[V]`.
- Health development surcharge 1% on tobacco: `development_surcharge_levy.md` `[S-press]`.
- FY 2025-26: SD fully withdrawn on 9 items and reduced on 442 `[S-press]`.
- At import, SD is levied on AV + CD + RD and VAT on the SD-inclusive base (`calc_customs`).
- **Tobacco MRP and SD – SRO 129-Law/2026/334-VAT (7 Jun 2026), from 11 Jun 2026** `[V]` (repeals SRO 147/2020): VAT and SD are charged on the MRP at the factory gate; nothing may be sold above MRP.
  | Product (HS) | MRP | SD |
  |---|---|---|
  | Cigarettes (2402.20.00), per 10 sticks – low tier | BDT 62 and above | 67% |
  | medium tier | BDT 92 and above | 67% |
  | high tier | BDT 160 and above | 67% |
  | premium tier | BDT 210 and above | 67% |
  | Hand-made bidi, non-filter (2402.90.00): 8 / 10 / 12 / 25 sticks | BDT 6.00 / 7.50 / 9.00 / 18.00 | 30% |
  | Hand-made bidi, filter: 10 / 20 sticks | BDT 10 / 19 | 40% |
  | Jarda (2403.99.00), per 10 g | BDT 48 | 55% |
  | Gul, per 10 g | BDT 25 | 55% |
  | Nicotine pouch (24.04), per 10 g | BDT 500 | 40% |
  | Heated tobacco, per 10 sticks | BDT 210 | 67% |
  Flavour-capsule cigarettes may not be priced below the medium tier. Bidi pack sizes and colours: SRO 130/2026 (bandroll rules); SD rates mirrored in SRO 131/2026 (amending SRO 155/2020). Health development surcharge also applies (SRO 148/2026, `development_surcharge_levy.md`).

## 2. Calculations
- `calc_customs.duty_stack(..., sd=...)`.

## 3. Planning
- Check the tariff line's SD rate before landed-cost modelling.

## 4. Traps
- Omitting the SD cascade into VAT.

## 5. Examples
- CIF 1,000,000, CD 10%, SD 20%: total taxes 667,000.

## 6. Conflicts
- None logged.

## 7. Sources
- NBR tariff schedule page; PwC WWTS Other taxes.
