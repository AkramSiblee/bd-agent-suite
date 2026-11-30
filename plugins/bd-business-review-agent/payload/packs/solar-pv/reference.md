# Solar PV project pack (v1.0): project finance

**Used for:** ground-mount, rooftop or community solar projects from construction through operations. The Value module
uses the **project approach** (`valuation.json` "approach": "project"): project and equity IRR, NPV, LCOE and a scorecard.

```
Generation (MWh) = MW × 730 h × capacity factor × monthly resource index × availability × operating flag
                   × (1 - degradation) ^ operating years
Revenue          = generation × price (PPA, then merchant) × (1 + escalator) ^ operating years
Costs            = O&M per MW-year (cost of operations) + land lease, insurance, land development / holding tax,
                   asset management (escalating)
Capex            = construction spend, Third Schedule class PM (plant and machinery, reducing balance)
Debt             = construction draws (term_draw), then amortization (term_amort); DSCR tested from covenant_first_test
```

**Bangladesh tax (all from `config/bangladesh-tax-tables.json`):**
- **Income exemption:** income from the supply of power by solar projects under the sponsor's own financing and
  management is exempt from 1 July 2026 to 30 June 2035 (SRO 211/2026; net-metering approval and a PPA required). Set `solar_exemption_eligible` = yes in
  00_Plan_Setup only when the conditions are documented; turnover tax is relieved in the same proportion. After the
  exemption ends, the company category rate (or turnover tax, if higher) applies.
- **Class PM:** 10% reducing balance, full rate in the first year of use.
- **Engine v1.0 simplification:** tax depreciation is claimed from the month of the spend. If construction spans a
  year-end before the plant is in use, model the spend in the year of first use and say so.

**Data to ask for:**
- **CLIENT-DATA:**
  - energy yield assessment (P50 / P90);
  - power purchase agreement with BPDB or a distribution company (tariff, term, escalation, take-or-pay terms);
  - EPC contract and draw schedule;
  - O&M contract, land lease, insurance quote;
  - debt term sheet (draws, amortization, rate, DSCR covenant and first test date).
- **MANAGEMENT:** merchant price after the contract, which needs a cited forecast or it stays a PLACEHOLDER.

**Traps:**
- **Covenant timing:** lenders test DSCR from about 12 months after the commercial operation date. Set
  `covenant_first_test`, or construction months will "breach".
- **Exemption conditions:** the exemption depends on own financing and management; if the project is financed or
  operated in a way that fails the conditions, run the downside with `solar_exemption_eligible` = no.
- **No terminal value:** the project ends with its useful life. Decommissioning and salvage are not modelled; disclose
  them, or add a decommissioning cost row.
- **Distributions:** equity IRR measures cash available to equity. Distributions as declared need the waterfall
  (reserve accounts, lock-up tests), which is not modelled in v1.0.

**Test case:** `developer/test-cases/solar-pv/pack_test.py` (Teesta Solar Power Ltd., 10 MW, Rangpur; fictional).
