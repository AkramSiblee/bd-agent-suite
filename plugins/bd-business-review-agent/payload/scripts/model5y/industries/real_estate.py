"""Real estate / income-producing property — industry definition for the 5-year integrated model.

Commercial, industrial or multi-residential rental property held in a corporation. Holds no figures.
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

ID = "real-estate"
NAME = "Real estate / income-producing property"

HAS_INVENTORY = False
HAS_LAND = True
AR_LABEL, AP_LABEL = "rental revenue", "property operating costs"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

OVERVIEW = [
    "## What this business is",
    "A landlord that owns income-producing property (offices, retail plazas, industrial buildings or apartments) and "
    "earns rent under leases. Value comes from net operating income (NOI): rent and recoveries less the costs of running "
    "the building. Land is carried at cost and never depreciated; the building is depreciated and attracts tax depreciation. "
    "Properties are usually financed with a first mortgage sized on debt service coverage and loan-to-value.",
    "## How it makes money (the driver tree)",
    "Leased area           =  gross leasable area (GLA)  ×  average occupancy",
    "Rental revenue        =  leased area  ×  (base rent  +  operating cost and tax recoveries) per sq ft",
    "Property costs        =  GLA  ×  (operating costs  +  property tax) per sq ft      (the landlord carries the vacant share)",
    "NOI (≈ EBITDA)        =  rental revenue  −  property costs  −  management fee  −  ownership and admin costs",
    "Cash                  =  NOI  −  tax  −  building improvements and tenant inducements  −  mortgage payments",
    "## The key drivers to get right (in order of impact)",
    "1. Occupancy and lease expiries: vacancy hits twice — rent stops and the landlord absorbs the vacant share of costs.",
    "2. Market rent on renewals and new leases versus in-place rent.",
    "3. Recovery of operating costs and property tax from tenants (net vs gross leases).",
    "4. Tenant improvements and leasing costs needed to re-lease space.",
    "5. Mortgage terms (rate, amortization) and the debt service coverage covenant.",
    "## Bangladesh specifics built into the model",
    "Buildings and improvements are Third Schedule class BLDG (5%), full rate in the first year; land attracts no tax "
    "depreciation. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. TAX WARNING: rent from letting property is assessed under the head "
    "'income from house property', with its own allowances, rather than as business income; the model treats it as "
    "business income, so have the tax specialist adjust. Tenants deduct tax at source from rent. Stamp duty, "
    "registration fees and transfer tax on purchases, and VAT on rent, are not modelled.",
    "## Valuation",
    "The market approach for real estate is direct capitalization: value = stabilized NOI ÷ capitalization rate. Enter "
    "cap-rate comparables on the Valuation Inputs tab as EV / EBITDA multiples = 1 ÷ cap rate (a 6.0% cap rate = 16.7x).",
    "## Risks a lender or investor will ask about",
    "Anchor or major tenant departures, lease rollover concentration, rising property tax and operating costs not "
    "recovered, capital needs of an older building, interest-rate risk at mortgage renewal, and cap-rate expansion.",
]

SECTIONS = [
    ("Leasing", [
        dict(key="gla_sqft", label="Gross leasable area (GLA)", unit="sq ft", fmt="count"),
        dict(key="occupancy", label="Average occupancy in the year", unit="%", fmt="pct"),
        dict(key="rent_psf", label="Base rent per leased sq ft per year", unit="CCY/sq ft", fmt="money2"),
        dict(key="recoveries_psf", label="Operating cost and tax recoveries per leased sq ft per year", unit="CCY/sq ft", fmt="money2"),
    ]),
    ("Property costs", [
        dict(key="opcost_psf", label="Operating costs per sq ft of GLA per year", unit="CCY/sq ft", fmt="money2"),
        dict(key="ptax_psf", label="Property tax per sq ft of GLA per year", unit="CCY/sq ft", fmt="money2"),
        dict(key="mgmt_fee_pct", label="Property management fee, % of revenue", unit="%", fmt="pct"),
        dict(key="admin_cost", label="Ownership and admin costs per year", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure", [
        dict(key="building_capex", label="Building improvements per year (Third Schedule BLDG)", unit="CCY", fmt="money"),
        dict(key="ti_capex", label="Tenant improvements and leasing costs (Third Schedule BLDG)", unit="CCY", fmt="money"),
        dict(key="land_purchase", label="Land acquired (not depreciated)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("BLDG", "Buildings and improvements")]


def build_operations(c):
    d, ref = c.d, c.ref
    c.section("Leasing")
    c.line("gla", "Gross leasable area", "sq ft", "count", lambda i: d("gla_sqft", i))
    c.line("occupancy_l", "Average occupancy", "%", "pct", lambda i: d("occupancy", i))
    c.line("leased_sqft", "Average leased area", "sq ft", "count", lambda i: f"{ref('gla', i)}*{ref('occupancy_l', i)}")
    c.gap()
    c.section("Revenue")
    c.line("rev_rent", "Base rent", "CCY", "money", lambda i: f"{ref('leased_sqft', i)}*{d('rent_psf', i)}")
    c.line("rev_recoveries", "Operating cost and tax recoveries", "CCY", "money", lambda i: f"{ref('leased_sqft', i)}*{d('recoveries_psf', i)}")
    c.line("revenue", "Rental revenue", "CCY", "money", lambda i: f"{ref('rev_rent', i)}+{ref('rev_recoveries', i)}", kind="grand")
    c.gap()
    c.section("Property costs")
    c.line("cost_operating", "Operating costs (whole building)", "CCY", "money", lambda i: f"{ref('gla', i)}*{d('opcost_psf', i)}")
    c.line("cost_ptax", "Property tax (whole building)", "CCY", "money", lambda i: f"{ref('gla', i)}*{d('ptax_psf', i)}")
    c.line("cogs", "Total property costs", "CCY", "money", lambda i: f"{ref('cost_operating', i)}+{ref('cost_ptax', i)}", kind="total")
    c.line("recovery_ratio", "Recoveries ÷ property costs", "%", "pct",
           lambda i: f"IF({ref('cogs', i)}=0,0,{ref('rev_recoveries', i)}/{ref('cogs', i)})")
    c.line("vacancy_cost", "Memo: property costs carried on vacant space", "CCY", "money",
           lambda i: f"{ref('cogs', i)}*(1-{ref('occupancy_l', i)})")
    c.gap()
    c.section("Management and ownership")
    c.line("opex_mgmt", "Property management fee", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('mgmt_fee_pct', i)}")
    c.line("opex_admin", "Ownership and admin", "CCY", "money", lambda i: d("admin_cost", i))
    c.line("opex", "Total management and admin", "CCY", "money", lambda i: f"{ref('opex_mgmt', i)}+{ref('opex_admin', i)}", kind="total")
    c.line("noi", "Net operating income (NOI)", "CCY", "money",
           lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}-{ref('opex', i)}", kind="grand")
    c.line("noi_margin", "NOI margin", "%", "pct", lambda i: f"IF({ref('revenue', i)}=0,0,{ref('noi', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_1", "Building improvements and tenant improvements (class BLDG)", "CCY", "money",
           lambda i: f"{d('building_capex', i)}+{d('ti_capex', i)}")
    c.line("land_in", "Land acquired", "CCY", "money", lambda i: d("land_purchase", i))
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Property operating costs and taxes", "gp_label": "Net rental income", "opex_label": "Management and admin",
        "cogs_lines": [("cost_operating", "Operating costs"), ("cost_ptax", "Property tax")],
        "opex_lines": [("opex_mgmt", "Property management fee"), ("opex_admin", "Ownership and admin")],
        "capex": {"BLDG": "capex_1"}, "land_in": "land_in",
        "ar_base": "revenue", "inventory_base": None, "ap_base": "cogs",
        "kpis": [("occupancy_l", "Average occupancy", "pct"), ("noi_margin", "NOI margin", "pct"),
                 ("recovery_ratio", "Recoveries ÷ property costs", "pct"), ("vacancy_cost", "Costs carried on vacant space", "money")],
    }
