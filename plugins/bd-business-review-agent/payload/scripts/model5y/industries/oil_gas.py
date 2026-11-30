"""Oil and gas exploration and production (upstream) — industry definition for the 5-year integrated model.

A producer that drills wells to offset natural decline. Holds no figures: the explanation, the drivers the client
fills in, and the operating build (formulas).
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

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "qa"))

ID = "oil-gas"
NAME = "Oil and gas exploration and production"

HAS_INVENTORY = False
HAS_ASSIST = False
TERMINAL = "finite"                    # producing reserves deplete: value the run-off, not a perpetuity
METHODS = ("dcf", "market")
AR_LABEL, AP_LABEL = "revenue", "operating and transportation costs"

COMPANY_EXTRA = [
    ("prod_open", "Production rate at the start of FY1 (boe per day)", "count", None,
     "Exit rate of the last year, from field production accounting"),
]

VALUATION_EXTRA = [("remaining_life", "Remaining producing life after FY5 if drilling stops (years)", "num2")]


OVERVIEW = [
    "## What this business is",
    "An upstream oil and gas producer: it owns working interests in wells, produces crude oil, natural gas liquids (NGLs) "
    "and natural gas, and sells them at market prices. Wells decline naturally, so the company must keep drilling just "
    "to hold production flat. Cash flow swings with commodity prices; capital spending is the main lever management controls.",
    "## How it makes money (the driver tree)",
    "Production (boe/d) at year-end  =  last year-end  ×  (1 − base decline)  +  new wells  ×  production added per well",
    "Volume (boe)                    =  average of opening and closing rate  ×  days in the year",
    "Liquids price (per bbl)         =  Brent or WTI (USD)  ×  BDT per USD  −  quality and transport differential",
    "Revenue (net of government take) =  (condensate volume × liquids price  +  gas volume × contract gas price × GJ per boe)  ×  (1 − royalty / government share)",
    "Operating netback               =  revenue  −  operating cost and transportation per boe",
    "EBITDA                          =  netback  −  G&A",
    "Cash                            =  EBITDA  −  tax  −  drilling, facilities and land capex  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. Gas contract price (set under the production-sharing contract or by BERC), the oil price for condensate, and the "
    "BDT/USD exchange rate.",
    "2. Base decline and production added per new well: from the reserves report (type curves). Optimistic type curves "
    "are the most common error in producer plans.",
    "3. Drilling programme and cost per well: capex usually equals or exceeds cash flow; the gap is funded by sponsor "
    "equity or a project facility.",
    "4. The condensate (liquids) share of production.",
    "5. Royalty / government share under the PSC with Petrobangla, and operating cost per boe.",
    "## Bangladesh specifics built into the model",
    "Third Schedule (mineral oil) rates: drilling, completion and other equipment installed underground class OILUG "
    "(100%), above-ground facilities, rigs and pipelines class OILAG (25%), land, leases and other assets class OTHER "
    "(10%), full rate in the first year. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. TAX WARNING: petroleum operations have special "
    "computation rules in the Income Tax Act 2023, and under many production-sharing contracts Petrobangla bears the "
    "contractor's income tax; have the tax specialist confirm the regime before relying on the tax line. The royalty / "
    "government share is a blended rate from the PSC.",
    "## Not modelled (state in the memo when material)",
    "Reserves (an independent reserves report remains the basis of any reserves-based value), unit-of-production "
    "depletion (book depreciation is straight-line here), decommissioning (asset retirement) obligations, hedging, the "
    "cost recovery and profit-gas split under the PSC, and exploration costs.",
    "## Risks a lender or investor will ask about",
    "Commodity prices and differentials, wells underperforming type curves, cost inflation in drilling and completion, "
    "payment delays from state off-takers, decommissioning liabilities, pipeline and processing capacity, and regulatory "
    "and emissions costs.",
]

SECTIONS = [
    ("Production", [
        dict(key="base_decline", label="Base production decline per year", unit="%", fmt="pct"),
        dict(key="new_wells", label="New wells brought on production", unit="wells", fmt="num2"),
        dict(key="add_per_well", label="Year-end production added per new well (after first-year decline)", unit="boe/d", fmt="count"),
        dict(key="liquids_share", label="Oil and NGL share of production", unit="%", fmt="pct"),
    ]),
    ("Prices and royalties", [
        dict(key="wti_usd", label="Crude oil price (Brent or WTI)", unit="USD/bbl", fmt="money2"),
        dict(key="fx_bdt_usd", label="Exchange rate, BDT per USD", unit="BDT/USD", fmt="factor"),
        dict(key="liquids_diff", label="Liquids differential (quality, transport, NGL discount)", unit="CCY/bbl", fmt="money2"),
        dict(key="gas_gj", label="Natural gas contract price", unit="CCY/GJ", fmt="money2"),
        dict(key="gj_per_boe", label="Gas heat content per boe", unit="GJ/boe", fmt="num2"),
        dict(key="royalty_rate", label="Royalty / government share (PSC, blended)", unit="%", fmt="pct"),
    ]),
    ("Operating costs", [
        dict(key="opex_per_boe", label="Operating cost per boe", unit="CCY/boe", fmt="money2"),
        dict(key="transport_per_boe", label="Transportation per boe", unit="CCY/boe", fmt="money2"),
        dict(key="g_and_a", label="General and administrative per year", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure", [
        dict(key="well_cost", label="Drill, complete and tie-in cost per well (Third Schedule OILUG)", unit="CCY", fmt="money"),
        dict(key="facilities_capex", label="Facilities and pipelines per year (Third Schedule OILAG)", unit="CCY", fmt="money"),
        dict(key="land_capex", label="Land and lease acquisitions per year (Third Schedule OTHER)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("OILUG", "Drilling and completion (mineral oil: equipment installed underground)"),
           ("OILAG", "Facilities and pipelines (mineral oil: above-ground equipment)"),
           ("OTHER", "Land, leases and other assets")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    days = c.s("days_in_year")
    c.section("Production")
    c.line("prod_base", "Year-end production from existing wells (after decline)", "boe/d", "count",
           lambda i: f"{prev('prod_exit', i)}*(1-{d('base_decline', i)})")
    c.line("prod_new", "Year-end production from new wells", "boe/d", "count",
           lambda i: f"{d('new_wells', i)}*{d('add_per_well', i)}")
    c.line("prod_exit", "Production at year-end (exit rate)", "boe/d", "count",
           lambda i: f"{ref('prod_base', i)}+{ref('prod_new', i)}", opening=lambda: c.s("prod_open"), kind="total")
    c.line("prod_avg", "Average production in the year", "boe/d", "count",
           lambda i: f"AVERAGE({prev('prod_exit', i)},{ref('prod_exit', i)})")
    c.line("vol_total", "Volume sold", "boe", "count", lambda i: f"{ref('prod_avg', i)}*{days}")
    c.line("vol_liquids", "  Oil and NGLs", "bbl", "count", lambda i: f"{ref('vol_total', i)}*{d('liquids_share', i)}")
    c.line("vol_gas", "  Natural gas", "boe", "count", lambda i: f"{ref('vol_total', i)}-{ref('vol_liquids', i)}")
    c.gap()
    c.section("Realized prices")
    c.line("px_liquids", "Realized liquids price (oil price × FX − differential)", "CCY/bbl", "money2",
           lambda i: f"{d('wti_usd', i)}*{d('fx_bdt_usd', i)}-{d('liquids_diff', i)}")
    c.line("px_gas", "Realized gas price per boe (contract price × GJ per boe)", "CCY/boe", "money2",
           lambda i: f"{d('gas_gj', i)}*{d('gj_per_boe', i)}")
    c.gap()
    c.section("Revenue")
    c.line("rev_liquids", "Oil and NGL sales", "CCY", "money", lambda i: f"{ref('vol_liquids', i)}*{ref('px_liquids', i)}")
    c.line("rev_gas", "Natural gas sales", "CCY", "money", lambda i: f"{ref('vol_gas', i)}*{ref('px_gas', i)}")
    c.line("rev_gross", "Petroleum and natural gas sales", "CCY", "money", lambda i: f"{ref('rev_liquids', i)}+{ref('rev_gas', i)}", kind="total")
    c.line("royalties", "Less: royalty / government share", "CCY", "money", lambda i: f"-{ref('rev_gross', i)}*{d('royalty_rate', i)}")
    c.line("revenue", "Revenue, net of royalty / government share", "CCY", "money", lambda i: f"{ref('rev_gross', i)}+{ref('royalties', i)}", kind="grand")
    c.gap()
    c.section("Field costs")
    c.line("cost_opex", "Operating costs", "CCY", "money", lambda i: f"{ref('vol_total', i)}*{d('opex_per_boe', i)}")
    c.line("cost_transport", "Transportation", "CCY", "money", lambda i: f"{ref('vol_total', i)}*{d('transport_per_boe', i)}")
    c.line("cogs", "Total field costs", "CCY", "money", lambda i: f"{ref('cost_opex', i)}+{ref('cost_transport', i)}", kind="total")
    c.line("netback", "Operating netback", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.line("netback_boe", "Operating netback per boe", "CCY/boe", "money2",
           lambda i: f"IF({ref('vol_total', i)}=0,0,{ref('netback', i)}/{ref('vol_total', i)})")
    c.gap()
    c.section("Corporate")
    c.line("opex_ga", "General and administrative", "CCY", "money", lambda i: d("g_and_a", i))
    c.line("ebitda_ops", "EBITDA (funds from operations before interest and tax)", "CCY", "money",
           lambda i: f"{ref('netback', i)}-{ref('opex_ga', i)}", kind="grand")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_cde", "Drilling and completion (class OILUG)", "CCY", "money", lambda i: f"{d('new_wells', i)}*{d('well_cost', i)}")
    c.line("capex_41", "Facilities and pipelines (class OILAG)", "CCY", "money", lambda i: d("facilities_capex", i))
    c.line("capex_cogpe", "Land and leases (class OTHER)", "CCY", "money", lambda i: d("land_capex", i))
    c.line("capex_total", "Total capital expenditure", "CCY", "money",
           lambda i: f"SUM({ref('capex_cde', i)}:{ref('capex_cogpe', i)})", kind="total")
    c.line("reinvest", "Reinvestment ratio (capex ÷ EBITDA)", "%", "pct",
           lambda i: f"IF({ref('ebitda_ops', i)}<=0,0,{ref('capex_total', i)}/{ref('ebitda_ops', i)})")
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Field costs", "gp_label": "Operating netback", "opex_label": "General and administrative",
        "cogs_lines": [("cost_opex", "Operating costs"), ("cost_transport", "Transportation")],
        "opex_lines": [("opex_ga", "General and administrative")],
        "capex": {"OILUG": "capex_cde", "OILAG": "capex_41", "OTHER": "capex_cogpe"},
        "ar_base": "revenue", "inventory_base": None, "ap_base": "cogs",
        "kpis": [("prod_avg", "Average production (boe/d)", "count"), ("prod_exit", "Exit production (boe/d)", "count"),
                 ("px_liquids", "Realized liquids price", "money2"), ("netback_boe", "Operating netback per boe", "money2"),
                 ("reinvest", "Reinvestment ratio", "pct")],
    }
