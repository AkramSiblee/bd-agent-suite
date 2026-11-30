"""Manufacturing — industry definition for the 5-year integrated model.

A discrete manufacturer whose sales are limited by the lower of customer demand and plant capacity. Holds no figures.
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

ID = "manufacturing"
NAME = "Manufacturing"

HAS_INVENTORY = True
INV_LABEL, AR_LABEL, AP_LABEL = "cost of goods sold", "revenue", "materials purchased"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

OVERVIEW = [
    "## What this business is",
    "A manufacturer that turns purchased materials into finished products in its own plant (machining, fabrication, "
    "components, food processing and similar). It sells to other businesses on credit, holds raw materials, work in "
    "progress and finished goods, and can only sell what its plant can produce: when demand runs above capacity, the "
    "extra orders are lost (or go to a competitor) until new capacity is added.",
    "## How it makes money (the driver tree)",
    "Units sold        =  the lower of customer demand and plant capacity        (lost units = demand − units sold)",
    "Revenue           =  units sold  ×  average selling price",
    "Cost of goods     =  units × (materials + direct labour per unit)  +  fixed plant overhead",
    "EBITDA            =  gross profit  −  SG&A  −  sales commissions",
    "Cash              =  EBITDA  −  tax  −  machinery and tooling capex  −  growth in receivables and inventory  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. Demand versus capacity: the plan should show where capacity binds and what the new line or shift adds.",
    "2. Price versus material cost: input cost inflation (steel, resin, tariffs) erodes margin unless prices follow.",
    "3. Fixed plant overhead: operating leverage. Utilization drives unit cost; a volume drop hits margin hard.",
    "4. Capital spending on machinery: needed to add capacity; usually funded by equipment loans.",
    "5. Inventory and receivable days: manufacturers tie up 3-5 months of costs in working capital.",
    "## Bangladesh specifics built into the model",
    "Plant and machinery is Third Schedule class PM (10%) and tooling and other equipment class OTHER (10%), reducing "
    "balance, full rate in the first year. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. A new manufacturer pays the reduced 0.2% "
    "turnover tax for its first three income years (set the turnover category on the Company tab). Accelerated "
    "depreciation (60% / 40%, NBR approval, undertakings outside Dhaka and Chattogram City Corporations): set "
    "'Accelerated?' to Yes on the PM row of the Tax tab. Export-processing-zone and economic-zone tax holidays "
    "and advance tax on imported raw materials are not modelled.",
    "## Not modelled (state in the memo when material)",
    "Absorption of fixed overhead into inventory (overhead is expensed in the year), standard-cost variances, product "
    "mix, export incentives and cash subsidies, and foreign-exchange exposure on USD sales or imported inputs.",
    "## Risks a lender or investor will ask about",
    "Customer concentration, input cost inflation and tariffs, new-line ramp-up delays, labour availability, "
    "obsolete inventory, and equipment downtime.",
]

SECTIONS = [
    ("Demand and capacity", [
        dict(key="demand_units", label="Customer demand", unit="units", fmt="count"),
        dict(key="capacity_units", label="Plant capacity", unit="units", fmt="count"),
        dict(key="price", label="Average selling price per unit", unit="CCY", fmt="money2"),
    ]),
    ("Cost of goods sold", [
        dict(key="material_cost", label="Material cost per unit", unit="CCY", fmt="money2"),
        dict(key="labour_per_unit", label="Direct labour per unit", unit="CCY", fmt="money2"),
        dict(key="plant_overhead", label="Fixed plant overhead per year", unit="CCY", fmt="money"),
    ]),
    ("Selling, general and administrative", [
        dict(key="sga_fixed", label="SG&A per year", unit="CCY", fmt="money"),
        dict(key="commission_pct", label="Sales commissions, % of revenue", unit="%", fmt="pct"),
    ]),
    ("Capital expenditure", [
        dict(key="machinery_capex", label="Plant and machinery (Third Schedule PM)", unit="CCY", fmt="money"),
        dict(key="tooling_capex", label="Tooling and other equipment (Third Schedule OTHER)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("PM", "Plant and machinery"), ("OTHER", "Tooling and other equipment")]


def build_operations(c):
    d, ref = c.d, c.ref
    c.section("Volumes")
    c.line("demand", "Customer demand", "units", "count", lambda i: d("demand_units", i))
    c.line("capacity", "Plant capacity", "units", "count", lambda i: d("capacity_units", i))
    c.line("units", "Units sold (lower of demand and capacity)", "units", "count",
           lambda i: f"MIN({ref('demand', i)},{ref('capacity', i)})", kind="total")
    c.line("lost_units", "Lost sales (capacity-constrained)", "units", "count", lambda i: f"{ref('demand', i)}-{ref('units', i)}")
    c.line("utilization", "Capacity utilization", "%", "pct", lambda i: f"IF({ref('capacity', i)}=0,0,{ref('units', i)}/{ref('capacity', i)})")
    c.gap()
    c.section("Revenue")
    c.line("price_u", "Average selling price", "CCY", "money2", lambda i: d("price", i))
    c.line("revenue", "Revenue", "CCY", "money", lambda i: f"{ref('units', i)}*{ref('price_u', i)}", kind="grand")
    c.line("lost_revenue", "Memo: revenue lost to capacity", "CCY", "money", lambda i: f"{ref('lost_units', i)}*{ref('price_u', i)}")
    c.gap()
    c.section("Cost of goods sold")
    c.line("cogs_materials", "Materials", "CCY", "money", lambda i: f"{ref('units', i)}*{d('material_cost', i)}")
    c.line("cogs_labour", "Direct labour", "CCY", "money", lambda i: f"{ref('units', i)}*{d('labour_per_unit', i)}")
    c.line("cogs_overhead", "Plant overhead", "CCY", "money", lambda i: d("plant_overhead", i))
    c.line("cogs", "Cost of goods sold", "CCY", "money", lambda i: f"SUM({ref('cogs_materials', i)}:{ref('cogs_overhead', i)})", kind="total")
    c.line("gross_profit", "Gross profit", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.line("gross_margin", "Gross margin", "%", "pct", lambda i: f"IF({ref('revenue', i)}=0,0,{ref('gross_profit', i)}/{ref('revenue', i)})")
    c.line("unit_cost", "Cost per unit sold", "CCY", "money2", lambda i: f"IF({ref('units', i)}=0,0,{ref('cogs', i)}/{ref('units', i)})")
    c.gap()
    c.section("Selling, general and administrative")
    c.line("opex_sga", "SG&A", "CCY", "money", lambda i: d("sga_fixed", i))
    c.line("opex_commission", "Sales commissions", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('commission_pct', i)}")
    c.line("opex", "Total SG&A", "CCY", "money", lambda i: f"{ref('opex_sga', i)}+{ref('opex_commission', i)}", kind="total")
    c.gap()
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('gross_profit', i)}-{ref('opex', i)}", kind="grand")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_43", "Plant and machinery (class PM)", "CCY", "money", lambda i: d("machinery_capex", i))
    c.line("capex_8", "Tooling and other equipment (class OTHER)", "CCY", "money", lambda i: d("tooling_capex", i))
    c.line("capex_total", "Total capital expenditure", "CCY", "money", lambda i: f"{ref('capex_43', i)}+{ref('capex_8', i)}", kind="total")
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_lines": [("cogs_materials", "Materials"), ("cogs_labour", "Direct labour"), ("cogs_overhead", "Plant overhead")],
        "opex_lines": [("opex_sga", "SG&A"), ("opex_commission", "Sales commissions")],
        "opex_label": "Selling, general and administrative",
        "capex": {"PM": "capex_43", "OTHER": "capex_8"},
        "ar_base": "revenue", "inventory_base": "cogs", "ap_base": "cogs_materials",
        "kpis": [("utilization", "Capacity utilization", "pct"), ("lost_revenue", "Revenue lost to capacity", "money"),
                 ("unit_cost", "Cost per unit sold", "money2")],
    }
