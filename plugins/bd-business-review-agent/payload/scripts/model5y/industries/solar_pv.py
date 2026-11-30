"""Solar PV / renewable power producer — industry definition for the 5-year integrated model.

A company that owns and operates solar farms under long-term power purchase agreements (PPAs) and adds new
capacity. Holds no figures: the explanation, the drivers the client fills in, and the operating build (formulas).
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "qa"))

ID = "solar-pv"
NAME = "Solar PV / renewable power producer"

HAS_INVENTORY = False
HAS_ASSIST = False
EXEMPTION_KEY = "solar_power_project"   # Finance Act 2026 income exemption (tax table), pre-filled on the Tax tab
EXEMPTION_SWITCH = "solar_exemption_eligible"
TERMINAL = "finite"                    # solar farms have a finite life: no perpetuity
METHODS = ("dcf", "market")            # capitalized cash flow assumes a perpetual business: not used
AR_LABEL, AP_LABEL = "revenue", "plant operating costs"

COMPANY_EXTRA = [
    ("solar_exemption_eligible", "Solar power income exemption conditions met (own financing and management)?", "text",
     ["Yes", "No"], "Yes = income from supply of power exempt 1 Jul 2026 - 30 Jun 2035 (SRO 211/2026); No = taxed"),
    ("fleet_index_open", "Output index of the existing fleet at the start (1.00 = new modules)", "factor", None,
     "Cumulative degradation to date, from the operator's performance reports"),
]

VALUATION_EXTRA = [("remaining_life", "Remaining useful life of the fleet after FY5 (years)", "num2")]


OVERVIEW = [
    "## What this business is",
    "An independent power producer that owns solar farms and sells their electricity under long-term contracts (power "
    "purchase agreements with the Bangladesh Power Development Board or a distribution company). Revenue is mostly contracted, so "
    "the business behaves like infrastructure: high margins, heavy upfront capital, long-life assets and project debt. "
    "Growth comes from building new capacity; value comes from the cash the fleet generates over its remaining life.",
    "## How it makes money (the driver tree)",
    "Energy (MWh)   =  average MW installed  ×  net yield per MW (P50)  ×  availability  ×  (1 − curtailment)  ×  fleet output index",
    "Revenue        =  energy  ×  (contracted tariff per MWh  +  other revenue per MWh, e.g. carbon credits)",
    "Plant margin   =  revenue  −  O&M, land lease, land development / holding tax and insurance (all per MW)",
    "EBITDA         =  plant margin  −  asset management (per MW)  −  corporate G&A",
    "Cash           =  EBITDA  −  tax (nil while the solar exemption applies)  −  new-build and inverter capex  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. Net yield (the solar resource): use the independent engineer's P50 for the Base and P90 for the Downside. A 10% "
    "lower yield cuts EBITDA by roughly 12-15% because costs are fixed.",
    "2. Contracted tariff per MWh and contract expiry: older PPAs pay more than recent tenders, so the blended tariff "
    "falls as new capacity is added. Payment delays by the off-taker are a working-capital risk.",
    "3. New capacity and build cost per MW: drives capex, debt draws and future revenue; new MW is assumed to start "
    "operating mid-year.",
    "4. Tax exemption: income from the supply of power by solar projects under own financing and management is exempt "
    "from 1 July 2026 to 30 June 2035 (SRO 211/2026: needs net-metering approval and a PPA); turnover tax is relieved in "
    "the same proportion. After June 2035 the category rate applies.",
    "5. Degradation and availability: modules lose about 0.5% of output a year; downtime and grid curtailment cut volume.",
    "6. Debt terms: project debt is sized on the debt service coverage ratio (typically 1.20-1.40x on P50).",
    "## Bangladesh specifics built into the model",
    "Solar generating plant is Third Schedule class PM (10%, reducing balance), full rate in the first year. The income "
    "exemption share is pre-filled on the Tax tab from the tax table and applies only if the Company tab says the "
    "conditions are met; regular tax, turnover tax and deferred tax are all relieved by it. WPPF at 5% of profit where "
    "the Labour Act applies (it is not exempt). Land is leased, not owned. Tariffs exclude VAT.",
    "## Not modelled (state in the memo when material)",
    "Asset retirement (decommissioning) obligations, merchant revenue after contract expiry, hedging, the P50/P90 "
    "monthly profile (the model is annual), and project-level debt reserve accounts.",
    "## Risks a lender or investor will ask about",
    "Resource (a poor solar year), curtailment by the grid operator, inverter failures and replacement timing, module "
    "degradation faster than warranted, interest-rate risk on refinancing, construction cost overruns and delays on "
    "new projects, off-taker payment delays, and loss of the tax exemption if the financing or management conditions "
    "are not met.",
]

SECTIONS = [
    ("Capacity", [
        dict(key="mw_end", label="Installed capacity at year-end (MW AC)", unit="MW", fmt="num2", opening=True),
    ]),
    ("Generation", [
        dict(key="net_yield", label="Net energy yield per MW (MWh per MW per year, P50)", unit="MWh/MW", fmt="count"),
        dict(key="availability", label="Plant availability", unit="%", fmt="pct"),
        dict(key="curtailment", label="Curtailment by the grid operator", unit="%", fmt="pct"),
        dict(key="degradation", label="Module degradation per year", unit="%", fmt="pct2"),
    ]),
    ("Prices", [
        dict(key="ppa_price", label="Blended contracted tariff per MWh", unit="CCY/MWh", fmt="money2"),
        dict(key="rec_price", label="Other revenue per MWh (e.g. carbon credits)", unit="CCY/MWh", fmt="money2"),
    ]),
    ("Plant operating costs (per MW of average capacity)", [
        dict(key="om_per_mw", label="Operations and maintenance per MW per year", unit="CCY", fmt="money"),
        dict(key="land_per_mw", label="Land lease per MW per year", unit="CCY", fmt="money"),
        dict(key="ptax_per_mw", label="Land development and holding tax per MW per year", unit="CCY", fmt="money"),
        dict(key="ins_per_mw", label="Insurance per MW per year", unit="CCY", fmt="money"),
    ]),
    ("Overheads", [
        dict(key="am_per_mw", label="Asset management per MW per year", unit="CCY", fmt="money"),
        dict(key="corporate_ga", label="Corporate G&A per year", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure (Third Schedule PM)", [
        dict(key="build_cost_per_mw", label="Build cost per new MW (all-in, to commercial operation)", unit="CCY", fmt="money"),
        dict(key="sustaining_per_mw", label="Sustaining capex (inverters, spares) per MW per year", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("PM", "Solar generating plant and equipment")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    c.section("Capacity")
    c.line("mw_end", "Installed capacity at year-end", "MW", "num2", lambda i: d("mw_end", i), opening=lambda: d("mw_end", 0))
    c.line("mw_new", "New capacity in operation this year", "MW", "num2", lambda i: f"MAX(0,{ref('mw_end', i)}-{prev('mw_end', i)})")
    c.line("mw_avg", "Average capacity (new MW assumed to start mid-year)", "MW", "num2",
           lambda i: f"AVERAGE({prev('mw_end', i)},{ref('mw_end', i)})")
    c.line("fleet_index", "Fleet output index at year-end (1.00 = new)", "", "factor",
           lambda i: f"IF({ref('mw_end', i)}=0,0,({prev('mw_end', i)}*{prev('fleet_index', i)}*(1-{d('degradation', i)})"
                     f"+{ref('mw_new', i)})/{ref('mw_end', i)})",
           opening=lambda: c.s("fleet_index_open"))
    c.line("fleet_index_avg", "Average output index in the year", "", "factor",
           lambda i: f"AVERAGE({prev('fleet_index', i)},{ref('fleet_index', i)})")
    c.gap()
    c.section("Generation")
    c.line("gen_gross", "Energy before losses (average MW × net yield)", "MWh", "count",
           lambda i: f"{ref('mw_avg', i)}*{d('net_yield', i)}")
    c.line("gen_mwh", "Energy sold", "MWh", "count",
           lambda i: f"{ref('gen_gross', i)}*{d('availability', i)}*(1-{d('curtailment', i)})*{ref('fleet_index_avg', i)}", kind="total")
    c.line("yield_realized", "Energy sold per MW of average capacity", "MWh/MW", "count",
           lambda i: f"IF({ref('mw_avg', i)}=0,0,{ref('gen_mwh', i)}/{ref('mw_avg', i)})")
    c.gap()
    c.section("Revenue")
    c.line("rev_energy", "Contracted energy sales (PPA)", "CCY", "money", lambda i: f"{ref('gen_mwh', i)}*{d('ppa_price', i)}")
    c.line("rev_rec", "Other revenue (e.g. carbon credits)", "CCY", "money", lambda i: f"{ref('gen_mwh', i)}*{d('rec_price', i)}")
    c.line("revenue", "Total revenue", "CCY", "money", lambda i: f"{ref('rev_energy', i)}+{ref('rev_rec', i)}", kind="grand")
    c.line("rev_per_mwh", "Revenue per MWh", "CCY/MWh", "money2",
           lambda i: f"IF({ref('gen_mwh', i)}=0,0,{ref('revenue', i)}/{ref('gen_mwh', i)})")
    c.gap()
    c.section("Plant operating costs")
    c.line("cost_om", "Operations and maintenance", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('om_per_mw', i)}")
    c.line("cost_land", "Land leases", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('land_per_mw', i)}")
    c.line("cost_ptax", "Land development and holding tax", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('ptax_per_mw', i)}")
    c.line("cost_ins", "Insurance", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('ins_per_mw', i)}")
    c.line("cogs", "Total plant operating costs", "CCY", "money", lambda i: f"SUM({ref('cost_om', i)}:{ref('cost_ins', i)})", kind="total")
    c.line("plant_margin", "Plant margin", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.gap()
    c.section("Overheads")
    c.line("opex_am", "Asset management", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('am_per_mw', i)}")
    c.line("opex_ga", "Corporate G&A", "CCY", "money", lambda i: d("corporate_ga", i))
    c.line("opex", "Total overheads", "CCY", "money", lambda i: f"{ref('opex_am', i)}+{ref('opex_ga', i)}", kind="total")
    c.gap()
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('plant_margin', i)}-{ref('opex', i)}", kind="grand")
    c.line("ebitda_margin_ops", "EBITDA margin", "%", "pct",
           lambda i: f"IF({ref('revenue', i)}=0,0,{ref('ebitda_ops', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_build", "New-build capex", "CCY", "money", lambda i: f"{ref('mw_new', i)}*{d('build_cost_per_mw', i)}")
    c.line("capex_sust", "Sustaining capex", "CCY", "money", lambda i: f"{ref('mw_avg', i)}*{d('sustaining_per_mw', i)}")
    c.line("capex_431", "Total capex (class PM)", "CCY", "money", lambda i: f"{ref('capex_build', i)}+{ref('capex_sust', i)}",
           kind="total")
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Plant operating costs", "gp_label": "Plant margin", "opex_label": "Overheads",
        "cogs_lines": [("cost_om", "Operations and maintenance"), ("cost_land", "Land leases"), ("cost_ptax", "Land development and holding tax"),
                       ("cost_ins", "Insurance")],
        "opex_lines": [("opex_am", "Asset management"), ("opex_ga", "Corporate G&A")],
        "capex": {"PM": "capex_431"},
        "ar_base": "revenue", "inventory_base": None, "ap_base": "cogs",
        "kpis": [("gen_mwh", "Energy sold (MWh)", "count"), ("mw_end", "Capacity at year-end (MW)", "num2"),
                 ("rev_per_mwh", "Revenue per MWh", "money2"), ("fleet_index", "Fleet output index", "factor")],
    }
