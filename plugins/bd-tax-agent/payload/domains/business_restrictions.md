---
scope: Restrictions on doing business in Bangladesh – reserved and controlled sectors (National Industrial Policy 2022), foreign ownership caps and nationality conditions in regulated sectors, import prohibitions and controls (Import Policy Order 2026-2029), used machinery and vehicle age limits, competition law (anti-competitive agreements, dominance, combinations/mergers), land ownership by foreigners and the agricultural land ceiling
tax_years: law as at 12 Nov 2026
status: created 2026-11-12; Industrial Policy 2022 (Gazette 29 Sep 2022) paras 3.2.14-3.2.15, Appendices 6-7 [V]; Import Policy Order 2026-2029 (SRO 308-Law/2026, 23 Aug 2026, consolidated to 24 Sep 2026) paras 1, 3, 31, 32, Appendix 1 [V]; Competition Act 2012 ss.15-16, 20-22, 29 [V]; Land Reform Act 2023 ss.2, 4, 5 [V]; sector caps: Bank Company Act ss.14A, 14B, 31; Finance Company Act 2023 s.10; Insurance Act 2010 ss.22, 76; Merchant Shipping Ord. s.2(3); Flag Vessels Act 2019 ss.3, 5; Civil Aviation Act s.9(4); Printing Presses Act ss.12, 16; Private Security Services Act ss.7, 9 [V] (updated 2026-11-12); telecom caps [S-press]; foreign land ownership [S-press, verify]
---
# Business restrictions

## 1. Rules

### 1.1 Reserved sectors – Industrial Policy 2022 para 3.2.14, Appendix 6 `[V]`
Reserved for public investment in the interest of national security:
1. Arms, ammunition and other military equipment and machinery
2. Nuclear power
3. Security printing and minting
4. Forestation and mechanised extraction within the boundary of reserved forests

### 1.2 Controlled sectors – para 3.2.15, Appendix 7 `[V]`
Private (including foreign) investment is allowed only with the approval or NOC of the relevant ministry, commission or regulator (e.g. Ministry of Culture, Religious Affairs or Industries, BTRC) (para 3.2.15.1):
1. Deep-sea fishing by mechanised trawlers
2. Private banks and financial institutions
3. Private insurance companies
4. Private power generation, transmission and distribution
5. Natural gas and oil exploration, extraction and supply
6. Coal exploration, extraction and supply
7. Other natural mineral exploration, extraction and supply
8. Large infrastructure (flyover, elevated expressway, monorail, economic zone, inland container depot / container freight station, etc.)
9. Crude oil refinery (as fuel); used lube oil recycling or refining
10. Medium and large industries using domestic natural gas, condensate or other minerals as raw material
11. Telecommunication services (mobile/cellular and land phone)
12. Satellite channels
13. Cargo and passenger airlines
14. Sea-going shipping
15. Sea ports and deep-sea ports
16. VoIP and IP telephone
17. Industries based on heavy minerals from beach sand
18. Explosives manufacturing (including flammable solids, oxidisers and toxic substances)
19. Acid manufacturing
20. Chemical fertiliser manufacturing
21. Industrial sludge and fertiliser or other material made from it
22. Stone crushers

- Outside these lists, 100% foreign ownership is allowed (`investment_entry_fdi.md` §1.2). Sector laws still apply: pharma needs a DGDA licence (`business_licences_other_entities.md`), and banks and insurers have their own foreign-shareholding rules `[verify per sector]`.
- `calc_restrictions.sector_check(activity)` is a keyword screen. A hit means read the list; a miss is not clearance.

### 1.3 Import Policy Order 2026-2029 `[V]`
- **Basis**: SRO 308-Law/2026, 23 Aug 2026, under Imports and Exports (Control) Act 1950 s.3(1). Effective immediately and runs to **31 Dec 2029**, continuing until a new Order (para 1(3)). Amended 24 Sep 2026 (consolidated text on mincom.gov.bd; a further amended version was posted 30 Sep 2026).
- **Structure** (para 3(1)):
  - goods in **Appendix 1 Part Ka (controlled)** may be imported only on meeting the stated conditions;
  - goods in **Part Kha (prohibited)** may not be imported;
  - everything else is freely importable.
  - Controlled goods need permission before the LC is opened (para 3(2)). The description prevails over the HS code if they differ (para 3(3)).
- **Industrial inputs**: no other law may obstruct import of goods and raw materials for industry on the sponsoring authority's recommendation, except a public-health ban notified by the Ministry of Commerce (para 3(4)).
- **Prohibited list (Part Kha, 28 items)**, in summary:
  - maps not showing Bangladesh's boundary per the Survey Department;
  - horror comics and obscene or subversive literature and media; items offending religious belief;
  - sub-standard, used, reconditioned, factory-rejected, job-lot or stock-lot goods (unless the Order provides otherwise);
  - reconditioned office equipment, used computers and used electronics;
  - live swine and swine products;
  - industrial sludge; all waste (unless provided otherwise);
  - horns above the Noise Pollution (Control) Rules 2025 limit;
  - Stockholm Convention POPs pesticides and chemicals (DDT, PCBs, lindane, PFOS, PFOA, etc.);
  - casino and gambling equipment;
  - raw poppy seed; ganja and bhang;
  - wine lees and argol;
  - petroleum gases other than LNG/LPG components; petroleum oil residues other than coke and bitumen;
  - sodium cyclamate; artificial mustard oil;
  - polypropylene and polyethylene bags;
  - two-stroke three-wheelers and their chassis;
  - gas syringes;
  - used motorcycles;
  - meat and bone meal;
  - all used electric vehicles;
  - all gill (current) nets.
- **Controlled examples (Part Ka)**:
  - opium is banned, and other HS 13.02 inputs need DGDA or sponsor approval;
  - furnace oil and bitumen conditions;
  - listed pesticides banned;
  - motorcycles above 165 cc banned (police excepted);
  - revolvers and pistols with Home Ministry permission;
  - air guns banned except for sport;
  - drones under the 2020 drone policy; lead chromate needs Commerce Ministry permission.
- **Medicines** (para 30): only medicines on DGDA's gazetted importable list, with prior DGDA approval stating quantity, trade/generic name, price, registration number and dates. No medicine without DGDA/Government approval under the Drugs and Cosmetics Act 2023 may be imported.
- **Machinery and vehicles** (paras 31-32):
  - **Capital machinery**: approved industries may import it without an IRC to set up the industry (substituted 24 Sep 2026). Foreign shareholders and investors may import machinery, parts and raw materials as equity on the sponsor's recommendation.
  - **Used plant and machinery**: at most **10 years** old, with no value limit, and a certificate of at least 10 years' remaining economic life from an internationally recognised surveyor with the bill of lading.
  - Ships at most 15 years old; mid-water trawlers 5 years; long-line or purse-seine trawlers 20 years; hydraulic cranes 5 years; reconditioned generators 5 years.
  - **Cars, motor cars and trucks**: at most **5 years** old. **No used EVs.** A vehicle that breaches these limits is confiscated and auctioned as scrap.
  - `calc_restrictions.used_machinery_importable()`, `import_check()`.

### 1.4 Competition Act 2012 `[V]`
- **Anti-competitive agreements** (s.15):
  - No agreement or collusion on production, supply, distribution, storage or acquisition that adversely affects competition or creates a monopoly or oligopoly.
  - Presumed adverse: price fixing, bid rigging, limiting output, markets, technical development or investment, and market sharing.
  - Also caught if adverse: tie-ins, exclusive supply, exclusive distribution, refusal to deal and resale price maintenance (unless lower resale prices are allowed).
  - Reasonable conditions to protect IP rights and export rights are preserved (s.15(4)).
- **Abuse of dominance** (s.16):
  - unfair or discriminatory conditions or prices, and predatory pricing (below cost to eliminate competition);
  - limiting production or technical development; barriers to entry;
  - unrelated supplementary obligations; leveraging into another market.
- **Penalties** (s.20):
  - up to **10% of average turnover of the last 3 financial years**;
  - for a cartel, **3× the profit** from the agreement or 10% of average turnover, whichever is higher;
  - up to **BDT 1 lakh per day** for failure to pay;
  - in dominance cases, orders including splitting the business.
  - Breach of a Commission order (s.24): up to 1 year's imprisonment or BDT 1 lakh per day.
  - `calc_restrictions.competition_penalty_cap()`.
- **Combinations** (s.21):
  - Acquisitions, taking control, amalgamations and mergers (s.2 definition) that adversely affect competition are prohibited.
  - The Commission may approve a non-harmful combination on application. Regulations are to say which combinations need approval.
  - **No notification thresholds are in force** as at Nov 2026; draft Combination Regulations have been reported `[S-press]` (#47). Assess any deal with a material Bangladesh market share.
- **Extraterritorial** (s.22): conduct abroad that affects a Bangladesh market can be investigated.
- **Review and appeal** (s.29): within **30 days** of the order.
  - Review by the Commission needs **10%** of the penalty deposited; appeal to the Government needs **25%**.
  - Decided within 60 days; the decision is final.
  - Interim orders (s.19) last up to 60 + 60 days; appeal within 30 days.

### 1.5 Land ownership and land limits
- **Foreigners**:
  - No Bangladesh statute read so far bars a foreign-owned **Bangladesh company** from buying land. FERA 1947 has no immovable-property bar on non-residents' holdings in Bangladesh (s.19 concerns residents' assets abroad) `[V negative finding; verify]`.
  - In practice foreign investors hold land through a locally incorporated company (100% foreign ownership allowed) or lease it. Zone plots (EPZ, EZ, Hi-Tech Park) are **leased**, not sold `[S-press]`.
  - Reports say RAJUK does not sell plots to foreign nationals and that individual foreigners face registration-office scrutiny `[S-press]` (#48).
- **Agricultural land ceiling** (Land Reform Act 2023):
  - **s.4(1)**: no owner or family may acquire agricultural land beyond **60 standard bighas** (1 standard bigha = 33 decimals, so 1,980 decimals). Excess acquired by transfer is forfeited to Government without compensation (inheritance, gift and will excepted).
  - **Relaxations by rules**: cooperatives; tea, coffee, rubber and fruit gardens; an industry's own raw-material land; 100% export-oriented agro-processing or specialised industry; industrial set-up or expansion; public-welfare bodies, all with Government approval; waqf and debottar.
  - **s.5**: **benami** transactions in immovable property are prohibited.
  - `calc_restrictions.agricultural_land_ceiling()`.
- Registration, stamp duty and transfer tax: `land_stamp_registration.md`. Lifetime-usufruct gifts (TPA s.122A, 2026): `gift_tax.md`.

### 1.6 Foreign ownership caps and nationality conditions in regulated sectors
Outside these sectors there is no general foreign-equity cap. Where a law sets a limit, it usually caps **every** shareholder (local or foreign) or leaves the foreign limit to the regulator.

| Sector | Ownership / nationality rule | Source | Tag |
|---|---|---|---|
| Banks | No person, company or family may buy **more than 10%** of a bank's shares, directly or indirectly (s.14A(1)); a nominee/benami declaration is required, and a false one forfeits the shares to Bangladesh Bank (s.14A(2)-(3)). Holding **more than 5%** ("significant shareholder") needs Bangladesh Bank's **prior approval** (s.14B). Banking business needs a Bangladesh Bank licence (s.31). Foreign banks in practice operate as licensed **branches** | Bank Company Act 1991 (act-751, consolidated to 2023 amendment) | `[V]`; post-2023 amendments and Bank Resolution Act 2026 `[verify]` |
| Finance companies (former NBFIs) | No person, related party or family may buy **more than 15%**. **Bangladesh Bank sets the maximum foreign shareholding** and the number of directors for foreign shareholders (s.10(1)) | Finance Company Act 2023 (act-1478) | `[V]`; BB's foreign limit `[verify]` |
| Insurance | A **foreign sponsor** may buy and hold shares subject to rules, up to the **maximum set by Government** (s.22). The board has at most 20 directors: 12 sponsor, 6 public-shareholder and 2 independent (s.76). The figure for the foreign limit was not found (#49). Press: sponsors must hold 60% together; 10% per person or family `[S-press]` | Insurance Act 2010 (act-1037) | `[V]` s.22; limit `[verify]` |
| Telecoms | Telecommunications Network and Licensing Policy 2025 (gazetted Sep 2025): foreign ownership up to **85%** for access/mobile network operators (at least 15% local), **65%** for national infrastructure and **49%** for international connectivity. IGW, ICX, IIG and NIX licences are phased out on expiry. A 2026 revision is reportedly in draft (#50) | BTRC / Posts & Telecom Division | `[S-press]` – gazette not read |
| Shipping (Bangladesh-flag ship) | A ship may be a Bangladesh ship only if owned by citizens or by a company with its principal place of business in Bangladesh, **more than 50%** of shares or votes held by citizens, a **majority of directors** citizens, and the **chairman or MD** a citizen. Leased-in foreign ships with transfer of ownership also qualify (s.2(3)) | Merchant Shipping Ordinance 1983 (act-642) | `[V]` |
| Sea cargo | At least **50%** of seaborne foreign-trade cargo must be carried by Bangladesh-flag ships, with exceptions and waivers (s.3). Foreign ships may not carry coastal cargo without an exemption (s.5) | Bangladesh Flag Vessels (Protection) Act 2019 (act-1296) | `[V]` |
| Airlines | A **foreign air operator** must open its own office in Bangladesh or appoint general sales agent(s) **100% owned by Bangladeshi citizens** and registered in Bangladesh (s.9(4) as substituted by the 2026 Ordinance; the 2017 text required a single such agent). Ownership rules for domestic airlines are not in the Act; they come from the AOC rules and the aviation policy | Civil Aviation Act 2017 (act-1218); Civil Aviation (Amendment) Ordinance 2026 (act-1595) | `[V]`; Ordinance status and domestic-airline ownership `[verify]` |
| Newspapers / periodicals | Proprietor, printer and publisher must be **citizens of Bangladesh**; the declaration is cancelled if any of them ceases to be one (ss.12, 16) | Printing Presses and Publications Act 1973 (act-437) | `[V]` |
| Private security services | A licensed company must be registered in Bangladesh; an individual licensee and every guard must be a Bangladeshi citizen (ss.7, 9) | Private Security Services Act 2006 (act-935) | `[V]` |
| Satellite / TV channels, radio | Licensed by the Ministry of Information; nationality conditions are in the licence policy | – | `[verify]` |
| Power generation | Private and IPP generation is open to 100% foreign ownership, with BERC/Power Division licence | Electricity Act 2018 (act-1228) has no ownership cap | `[V negative]`; policy `[S-office]` |
| Capital-market intermediaries, private universities | Regulator approval; foreign shareholding rules are in BSEC rules and the Private University Act 2010 | – | `[verify]` (not read) |

- `calc_restrictions.ownership_rule(sector)` returns the row; `bank_shareholding_check(pct)` and `finance_company_shareholding_check(pct)` test the caps.
- Pharma: no sector ownership cap. The DGDA manufacturing licence and product registration are the gate (`business_licences_other_entities.md`).

## 2. Calculations
- `tools/calc_restrictions.py`:
  - `sector_check()`, `import_check()`, `used_machinery_importable()`;
  - `competition_penalty_cap()`, `agricultural_land_ceiling()`, `ipo_valid_until()`;
  - `ownership_rule(sector)`, `bank_shareholding_check(pct)`, `finance_company_shareholding_check(pct)`.

## 3. Planning
- Screen the activity against Appendices 6-7 first. A controlled sector adds a ministry or regulator approval to the critical path: line it up before land and machinery commitments.
- Pharma: the activity is open, but drug imports are controlled (DGDA list and approval). API and excipient imports for industry use the sponsor (DGDA) recommendation under para 3(4).
- Used production lines: get the surveyor's remaining-life certificate before shipment; lines over 10 years old are not importable.
- Exclusive distribution, tie-ins and RPM: draft them as non-exclusive or show no adverse effect. Keep IP-protection clauses within s.15(4).
- Acquisitions of a competitor: document the competition analysis and consider a voluntary s.21 application while thresholds are absent.
- Bank or finance company stake: plan for 10% (bank) or 15% (finance company) per investor group, with Bangladesh Bank pre-approval above 5% for a bank. Control needs a licensed branch or a regulator-approved structure.
- Shipping or newspapers: a JV needs Bangladeshi majority or citizen ownership. Use a local partner and protect the investor with shareholder-agreement rights rather than equity.
- Hold land in the Bangladesh subsidiary; check the agricultural land ceiling for greenfield rural sites and get Government approval for the industrial exemption.

## 4. Traps
- Assuming "100% foreign ownership" means no licence: controlled sectors need approval.
- Importing used computers or electronics, used EVs or stock-lot goods (prohibited).
- Using the HS code when the description says otherwise (the description prevails).
- Resale price maintenance in distribution agreements.
- Agricultural land purchases that cross 60 standard bighas without an exemption: the excess is forfeited without compensation.
- Benami holding through nominees.
- Splitting a bank stake among related companies to dodge the 10% cap: the cap covers direct, indirect and joint holdings, and a false declaration forfeits the shares.
- Relying on the April 2025 telecom draft (49%/70%) instead of the gazetted 2025 policy.

## 5. Examples
- "Private insurance company" → controlled (item 3): IDRA licence and approval. "Pharmaceutical formulation plant" → open, with sector licences.
- Used blister-packing machine, 8 years old: importable with the surveyor's certificate; 12 years old: not.
- Average turnover BDT 100 crore: maximum s.20 penalty BDT 10 crore. A cartel with BDT 5 crore profit: BDT 15 crore.
- A company holding 1,500 decimals buys 600 more agricultural decimals: 120 decimals over the ceiling, unless the industrial exemption is approved.

## 6. Conflicts
- #47 Merger (combination) notification thresholds: none in force (Act s.21 leaves them to regulations) vs press reports of draft rules `[verify]`.
- #49 Insurance foreign-sponsor maximum (s.22) – figure not found.
- #50 Telecom foreign-ownership caps – press figures from the 2025 policy; official gazette and 2026 revision not read.
- #48 Foreign land ownership: no statutory bar found vs secondary sources claiming a 51% local-ownership rule or a ban `[verify]`.

## 7. Sources
- National Industrial Policy 2022 (জাতীয় শিল্পনীতি ২০২২), Gazette Extraordinary 29 Sep 2022, moind.gov.bd policies page `[V]`.
- Import Policy Order 2026-2029, SRO 308-Law/2026, consolidated to 24 Sep 2026, mincom.gov.bd policies page `[V]`.
- Competition Act 2012 (bdlaws act-1098) `[V]`. Land Reform Act 2023 (act-1455); FERA 1947 (act-218) `[V]`.
- Bank Company Act 1991 (act-751); Finance Company Act 2023 (act-1478); Insurance Act 2010 (act-1037); Merchant Shipping Ordinance 1983 (act-642); Bangladesh Flag Vessels (Protection) Act 2019 (act-1296); Civil Aviation Act 2017 (act-1218) and Amendment Ordinance 2026 (act-1595); Printing Presses and Publications Act 1973 (act-437); Private Security Services Act 2006 (act-935); Electricity Act 2018 (act-1228) `[V]`.
- Telecom policy 2025: The Daily Star, BSS `[S-press]`. Insurance sponsor holdings: TBS, Insurance News BD `[S-press]`.
- Press and law-firm summaries on mergers and land (Chambers, TBS) `[S-press]`.
