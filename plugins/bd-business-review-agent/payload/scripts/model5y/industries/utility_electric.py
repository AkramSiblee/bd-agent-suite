"""Regulated electricity distribution utility — industry definition for the 5-year integrated model.

Cost-of-service regulation: the regulator sets rates so the utility recovers its allowed operating costs and
depreciation and earns an allowed return on its rate base. Holds no figures.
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

ID = "utility-electric"
NAME = "Regulated electricity distribution utility"

HAS_INVENTORY = True
INV_LABEL = "O&M spending (materials and spares)"
AR_LABEL, AP_LABEL = "revenue", "cost of power purchased"
TERMINAL = "perpetuity"                # a regulated distributor is a going concern with a growing rate base
METHODS = ("dcf", "ccf", "market")

OVERVIEW = [
    "## What this business is",
    "A local electricity distribution company: it owns the poles, wires, transformers and meters that deliver power to "
    "homes and businesses in its service area. It is a regulated monopoly. The regulator (the Bangladesh Energy Regulatory Commission, BERC) "
    "approves its rates so it can recover its allowed costs and earn an allowed return on the capital invested in the "
    "network (the rate base). The electricity itself (the commodity) is passed through to customers at cost.",
    "## How it makes money (the driver tree)",
    "Commodity revenue      =  energy delivered (customers × kWh per customer)  ×  commodity rate      (pass-through: equals the cost of power)",
    "Distribution revenue   =  O&M allowed in rates  +  depreciation  +  allowed return × average rate base",
    "Rate base              =  net property, plant and equipment (average of opening and closing)",
    "EBITDA                 =  distribution revenue  −  O&M actually spent",
    "Operating income       =  allowed return on rate base  −  O&M overspend (not recoverable until the next rebasing)",
    "## The key drivers to get right (in order of impact)",
    "1. Capital spending: every dollar invested enters the rate base and earns the allowed return, so the capex plan "
    "drives earnings growth (and borrowing).",
    "2. Allowed return (weighted cost of capital set by the regulator) and the timing of the next rebasing decision.",
    "3. O&M actually spent versus O&M allowed: overspending comes straight out of earnings.",
    "4. Customer growth and consumption per customer (affect revenue between rebasings).",
    "5. Debt cost and leverage: utilities carry high debt (often 55-60% of capital) against stable cash flows.",
    "## Bangladesh specifics built into the model",
    "Distribution plant is Third Schedule class PM (10%), full rate in the first year. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Government-owned "
    "distribution companies are companies under the Companies Act 1994 and pay tax at their category rate. Tariffs are "
    "set by BERC and exclude VAT.",
    "## Not modelled (state in the memo when material)",
    "Regulatory deferral and variance accounts (commodity and other variances settled in later rates; IFRS 14 under "
    "IFRS), the income tax allowance inside the revenue requirement, weather-driven load variances, and deferred taxes "
    "(deferred tax on regulatory balances is not modelled).",
    "## Risks a lender or investor will ask about",
    "Rebasing outcomes (a lower allowed return), disallowed capital spending, O&M overruns (storms, vegetation), "
    "regulatory lag on large projects, interest-rate risk on refinancing debentures, and electrification growth "
    "requiring capex ahead of rates.",
]

SECTIONS = [
    ("Customers and volumes", [
        dict(key="customers", label="Customers (average connections)", unit="customers", fmt="count"),
        dict(key="kwh_per_customer", label="Consumption per customer per year", unit="kWh", fmt="count"),
        dict(key="commodity_rate", label="Commodity (power) rate per kWh, passed through", unit="CCY/kWh", fmt="factor"),
    ]),
    ("Regulation (from the rate order)", [
        dict(key="om_allowed", label="O&M allowed in approved rates", unit="CCY", fmt="money"),
        dict(key="allowed_return", label="Allowed return on rate base (weighted cost of capital)", unit="%", fmt="pct2"),
    ]),
    ("Operating costs", [
        dict(key="om_actual", label="O&M actually spent", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure (Third Schedule PM)", [
        dict(key="system_capex", label="Distribution system capex (renewal and growth)", unit="CCY", fmt="money"),
        dict(key="major_projects", label="Major projects placed in service (e.g. substations)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("PM", "Distribution plant (poles, wires, transformers, meters)")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    c.section("Customers and volumes")
    c.line("customers", "Customers", "customers", "count", lambda i: d("customers", i))
    c.line("energy_kwh", "Energy delivered", "kWh", "count", lambda i: f"{ref('customers', i)}*{d('kwh_per_customer', i)}")
    c.gap()
    c.section("Rate base and revenue requirement")
    c.line("rate_base", "Rate base (average net PP&E)", "CCY", "money",
           lambda i: f"AVERAGE({prev('nbv_total', i)},{ref('nbv_total', i)})")
    c.line("rr_om", "O&M allowed", "CCY", "money", lambda i: d("om_allowed", i))
    c.line("rr_dep", "Depreciation recovered", "CCY", "money", lambda i: ref("dep_total", i))
    c.line("rr_return", "Allowed return on rate base", "CCY", "money", lambda i: f"{ref('rate_base', i)}*{d('allowed_return', i)}")
    c.line("dist_rev", "Distribution revenue (revenue requirement)", "CCY", "money",
           lambda i: f"SUM({ref('rr_om', i)}:{ref('rr_return', i)})", kind="total")
    c.gap()
    c.section("Revenue")
    c.line("commodity_rev", "Commodity revenue (pass-through)", "CCY", "money",
           lambda i: f"{ref('energy_kwh', i)}*{d('commodity_rate', i)}")
    c.line("dist_rev_is", "Distribution revenue", "CCY", "money", lambda i: ref("dist_rev", i))
    c.line("revenue", "Total revenue", "CCY", "money", lambda i: f"{ref('commodity_rev', i)}+{ref('dist_rev_is', i)}", kind="grand")
    c.gap()
    c.section("Costs")
    c.line("cost_power", "Cost of power purchased", "CCY", "money", lambda i: ref("commodity_rev", i))
    c.line("cogs", "Total cost of power", "CCY", "money", lambda i: ref("cost_power", i), kind="total")
    c.line("dist_margin", "Distribution margin", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.line("opex_om", "Operations, maintenance and administration", "CCY", "money", lambda i: d("om_actual", i))
    c.line("om_over", "O&M over / (under) the allowed amount", "CCY", "money", lambda i: f"{ref('opex_om', i)}-{ref('rr_om', i)}")
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('dist_margin', i)}-{ref('opex_om', i)}", kind="grand")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_system", "Distribution system capex", "CCY", "money", lambda i: d("system_capex", i))
    c.line("capex_major", "Major projects", "CCY", "money", lambda i: d("major_projects", i))
    c.line("capex_47", "Total capex (class PM)", "CCY", "money", lambda i: f"{ref('capex_system', i)}+{ref('capex_major', i)}",
           kind="total")
    c.gap()
    c.section("Regulatory returns")
    c.line("achieved_return", "Achieved operating income ÷ rate base", "%", "pct2",
           lambda i: f"IF({ref('rate_base', i)}=0,0,({ref('ebitda_ops', i)}-{ref('dep_total', i)})/{ref('rate_base', i)})")
    c.line("return_gap", "Achieved less allowed return", "%", "pct2", lambda i: f"{ref('achieved_return', i)}-{d('allowed_return', i)}")
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Cost of power purchased", "gp_label": "Distribution margin", "opex_label": "Operating expenses",
        "cogs_lines": [("cost_power", "Cost of power purchased")],
        "opex_lines": [("opex_om", "Operations, maintenance and administration")],
        "capex": {"PM": "capex_47"},
        "ar_base": "revenue", "inventory_base": "opex_om", "ap_base": "cogs",
        "kpis": [("rate_base", "Rate base", "money"), ("achieved_return", "Achieved return on rate base", "pct2"),
                 ("return_gap", "Achieved less allowed return", "pct2"), ("om_over", "O&M over allowed", "money")],
    }
