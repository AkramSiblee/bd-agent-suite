"""Restaurants / hospitality — industry definition for the 5-year integrated model.

Single and multi-unit restaurants. Holds no figures.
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

ID = "restaurants"
NAME = "Restaurants / hospitality"

HAS_INVENTORY = True
INV_LABEL, AR_LABEL, AP_LABEL = "food and beverage cost", "sales (card settlement)", "food and beverage cost"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

OVERVIEW = [
    "## What this business is",
    "A restaurant group operating one or more locations (dine-in, take-out and delivery). Customers pay at the time of "
    "sale, suppliers are paid on short terms and food stock turns over in days, so working capital is small; the big "
    "money goes into fitting out each new location. Profit depends on traffic, the average cheque, and keeping prime "
    "costs (food plus labour) under control.",
    "## How it makes money (the driver tree)",
    "Covers         =  average units open  ×  covers per unit per day  ×  trading days",
    "Sales          =  covers  ×  average cheque",
    "Prime cost     =  food and beverage cost (% of sales)  +  hourly labour (% of sales)  +  salaried managers (per unit)",
    "Unit EBITDA    =  sales  −  prime cost  −  occupancy  −  delivery commissions  −  other unit costs",
    "EBITDA         =  unit EBITDA  −  head office  −  pre-opening costs for new units",
    "Cash           =  EBITDA  −  tax  −  new-unit fit-outs and maintenance capex  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. Covers per unit per day and the average cheque (menu price changes).",
    "2. Prime cost %: food cost inflation and wage increases. Most operators target prime cost below about 60-65% of sales.",
    "3. New-unit openings: fit-out cost, pre-opening cost and the ramp-up of covers in the first months.",
    "4. Delivery share: third-party platforms charge commissions of roughly 15-30% of the order.",
    "5. Occupancy cost per unit (rent, common area charges, utilities).",
    "## Bangladesh specifics built into the model",
    "Wage-board minimum wages and festival bonuses (two a year) belong in the labour %. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Fit-out, furniture "
    "and kitchen equipment are Third Schedule class FURN (10%), full rate in the first year. Restaurant sales carry VAT "
    "(rate by category in the VAT Act schedules); sales here exclude it.",
    "## Not modelled (state in the memo when material)",
    "Monthly seasonality and the cash trough in slow months (the model is annual), gift-card liabilities, tips "
    "pass-through, franchise royalties, and leasehold improvements as a separate class.",
    "## Risks a lender or investor will ask about",
    "Traffic decline, food and wage inflation, new units ramping slower than planned, lease renewals, delivery platform "
    "dependence and fees, key-staff turnover, and food safety.",
]

SECTIONS = [
    ("Units and traffic", [
        dict(key="units", label="Units open at year-end", unit="units", fmt="count", opening=True),
        dict(key="covers_per_day", label="Covers per unit per day (average across units)", unit="covers", fmt="count"),
        dict(key="trading_days", label="Trading days per year", unit="days", fmt="count"),
        dict(key="avg_cheque", label="Average cheque per cover (before VAT)", unit="CCY", fmt="money2"),
        dict(key="delivery_share", label="Share of sales through delivery platforms", unit="%", fmt="pct"),
    ]),
    ("Prime costs", [
        dict(key="food_cost_pct", label="Food and beverage cost, % of sales", unit="%", fmt="pct"),
        dict(key="labour_pct", label="Hourly labour incl. benefits, % of sales", unit="%", fmt="pct"),
        dict(key="manager_cost", label="Salaried managers per unit per year", unit="CCY", fmt="money"),
    ]),
    ("Other costs", [
        dict(key="occupancy_per_unit", label="Rent, common area and utilities per unit per year", unit="CCY", fmt="money"),
        dict(key="delivery_commission", label="Delivery platform commission, % of delivery sales", unit="%", fmt="pct"),
        dict(key="other_unit_pct", label="Other unit costs (supplies, repairs, card fees), % of sales", unit="%", fmt="pct"),
        dict(key="head_office", label="Head office per year", unit="CCY", fmt="money"),
        dict(key="preopening_cost", label="Pre-opening cost per new unit (training, launch)", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure (Third Schedule FURN)", [
        dict(key="fitout_cost", label="Fit-out and equipment per new unit", unit="CCY", fmt="money"),
        dict(key="maintenance_per_unit", label="Maintenance capex per unit per year", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("FURN", "Restaurant fit-out, furniture and kitchen equipment")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    c.section("Units and traffic")
    c.line("units_end", "Units open at year-end", "units", "count", lambda i: d("units", i), opening=lambda: d("units", 0))
    c.line("units_new", "New units opened", "units", "count", lambda i: f"MAX(0,{ref('units_end', i)}-{prev('units_end', i)})")
    c.line("units_avg", "Average units open (openings mid-year)", "units", "num2",
           lambda i: f"AVERAGE({prev('units_end', i)},{ref('units_end', i)})")
    c.line("covers", "Covers served", "covers", "count",
           lambda i: f"{ref('units_avg', i)}*{d('covers_per_day', i)}*{d('trading_days', i)}")
    c.gap()
    c.section("Sales")
    c.line("revenue", "Sales", "CCY", "money", lambda i: f"{ref('covers', i)}*{d('avg_cheque', i)}", kind="grand")
    c.line("sales_per_unit", "Sales per average unit", "CCY", "money", lambda i: f"IF({ref('units_avg', i)}=0,0,{ref('revenue', i)}/{ref('units_avg', i)})")
    c.line("delivery_sales", "Of which: delivery sales", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('delivery_share', i)}")
    c.gap()
    c.section("Prime costs")
    c.line("cogs_food", "Food and beverage cost", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('food_cost_pct', i)}")
    c.line("cogs", "Total food and beverage cost", "CCY", "money", lambda i: ref("cogs_food", i), kind="total")
    c.line("opex_labour", "Hourly labour", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('labour_pct', i)}")
    c.line("opex_managers", "Salaried managers", "CCY", "money", lambda i: f"{ref('units_avg', i)}*{d('manager_cost', i)}")
    c.line("prime_cost_pct", "Prime cost (food + labour + managers), % of sales", "%", "pct",
           lambda i: f"IF({ref('revenue', i)}=0,0,({ref('cogs', i)}+{ref('opex_labour', i)}+{ref('opex_managers', i)})/{ref('revenue', i)})")
    c.gap()
    c.section("Other operating costs")
    c.line("opex_occupancy", "Occupancy", "CCY", "money", lambda i: f"{ref('units_avg', i)}*{d('occupancy_per_unit', i)}")
    c.line("opex_delivery", "Delivery commissions", "CCY", "money", lambda i: f"{ref('delivery_sales', i)}*{d('delivery_commission', i)}")
    c.line("opex_other", "Other unit costs", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('other_unit_pct', i)}")
    c.line("opex_ho", "Head office", "CCY", "money", lambda i: d("head_office", i))
    c.line("opex_preopen", "Pre-opening costs", "CCY", "money", lambda i: f"{ref('units_new', i)}*{d('preopening_cost', i)}")
    c.line("opex", "Total operating costs (excluding food)", "CCY", "money",
           lambda i: f"{ref('opex_labour', i)}+{ref('opex_managers', i)}+SUM({ref('opex_occupancy', i)}:{ref('opex_preopen', i)})", kind="total")
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}-{ref('opex', i)}", kind="grand")
    c.line("ebitda_margin_ops", "EBITDA margin", "%", "pct", lambda i: f"IF({ref('revenue', i)}=0,0,{ref('ebitda_ops', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_8", "Fit-outs and maintenance (class FURN)", "CCY", "money",
           lambda i: f"{ref('units_new', i)}*{d('fitout_cost', i)}+{ref('units_avg', i)}*{d('maintenance_per_unit', i)}")
    return {
        "revenue": "revenue", "cogs": "cogs", "cogs_label": "Food and beverage cost",
        "cogs_lines": [("cogs_food", "Food and beverage cost")],
        "opex_lines": [("opex_labour", "Hourly labour"), ("opex_managers", "Salaried managers"), ("opex_occupancy", "Occupancy"),
                       ("opex_delivery", "Delivery commissions"), ("opex_other", "Other unit costs"), ("opex_ho", "Head office"),
                       ("opex_preopen", "Pre-opening costs")],
        "capex": {"FURN": "capex_8"},
        "ar_base": "revenue", "inventory_base": "cogs", "ap_base": "cogs",
        "kpis": [("prime_cost_pct", "Prime cost % of sales", "pct"), ("sales_per_unit", "Sales per average unit", "money"),
                 ("units_end", "Units at year-end", "count"), ("opex_delivery", "Delivery commissions", "money")],
    }
