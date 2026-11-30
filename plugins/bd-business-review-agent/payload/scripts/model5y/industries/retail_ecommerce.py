"""Retail / e-commerce industry definition for the 5-year integrated model.

Holds no figures. It defines: the industry explanation, the key drivers (what the client fills in), and the
operating build (formulas) that turns drivers into revenue, costs and capex.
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


ID = "retail-ecommerce"
NAME = "Retail / e-commerce"

OVERVIEW = [
    "## What this business is",
    "An omnichannel retailer: an online store (its own website) plus physical stores. It buys finished goods from "
    "suppliers, holds them in inventory, and sells them to consumers. Profit depends on how much traffic it turns "
    "into orders, the margin on each order after product, shipping and payment costs, and how productive each store is.",
    "## How it makes money (the driver tree)",
    "Online revenue  =  website sessions  ×  conversion rate  ×  average order value  ×  (1 − return rate)",
    "Store revenue    =  average stores open  ×  sales per store",
    "Gross profit     =  revenue  −  product cost  −  fulfilment per order  −  payment fees",
    "EBITDA           =  gross profit  −  marketing  −  payroll  −  occupancy  −  platform fees  −  other G&A",
    "Cash             =  EBITDA  −  tax  −  capex (new-store fit-outs, maintenance, IT)  −  growth in inventory and other working capital  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. Traffic and conversion: sessions × conversion sets online volume. A 0.2-point change in conversion moves online revenue by about 9%.",
    "2. Product cost %: the largest cost. Supplier price increases flow straight to gross margin unless prices move too.",
    "3. Store openings and sales per store: each new store needs a fit-out (capex) and adds rent and staff before it matures.",
    "4. Inventory days: retailers carry 3-4 months of stock; growth and pre-season builds absorb cash before profit shows.",
    "5. Return rate (online): returns cut net revenue and usually add fulfilment cost; apparel returns are high.",
    "6. Marketing % of revenue: buys traffic; test whether traffic growth is plausible for the spend.",
    "## Bangladesh specifics built into the model",
    "Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Tax depreciation (Third Schedule, reducing balance): store fit-out, furniture "
    "and fixtures class FURN (10%), computers class COMP (25%), full rate in the first year. Rent is expensed (IFRS 16 "
    "not modelled; the ITA 2023 deducts rent paid). VAT is excluded from revenue and costs (a pass-through for a "
    "registered supplier with input credit).",
    "## Not modelled (state in the memo when material)",
    "Monthly seasonality (Eid, Puja and winter) and the pre-season inventory build inside the year (the model is annual; use the 13-week cash "
    "flow for in-year liquidity), customer acquisition cost by channel, gift cards and loyalty liabilities, and "
    "foreign-exchange exposure on imported goods.",
    "## Risks a lender or investor will ask about",
    "Traffic cost inflation (paid search, social), supplier price increases and tariffs, new-store ramp-up taking longer "
    "than planned, inventory obsolescence, seasonality (Q4 can be 30-40% of sales), and dependence on the e-commerce "
    "platform and payment processors.",
]

# Drivers the client fills in (annual, 5 years). 'opening': also needs the value at the start of FY1.
SECTIONS = [
    ("Online channel", [
        dict(key="online_sessions", label="Website sessions per year", unit="sessions", fmt="count"),
        dict(key="conversion_rate", label="Conversion rate (orders ÷ sessions)", unit="%", fmt="pct2"),
        dict(key="avg_order_value", label="Average order value (before returns)", unit="CCY", fmt="money2"),
        dict(key="return_rate", label="Returns, % of gross online sales", unit="%", fmt="pct"),
    ]),
    ("Store channel", [
        dict(key="store_count", label="Stores open at year-end", unit="stores", fmt="count", opening=True),
        dict(key="sales_per_store", label="Sales per store per year (mature store)", unit="CCY", fmt="money"),
    ]),
    ("Cost of sales", [
        dict(key="product_cost_pct", label="Product cost, % of revenue", unit="%", fmt="pct2"),
        dict(key="fulfilment_cost_per_order", label="Fulfilment and shipping cost per online order", unit="CCY", fmt="money2"),
        dict(key="payment_fee_pct", label="Payment processing fees, % of gross online sales", unit="%", fmt="pct2"),
    ]),
    ("Operating expenses", [
        dict(key="marketing_pct", label="Marketing, % of revenue", unit="%", fmt="pct"),
        dict(key="store_staff_per_store", label="Store staff per store (FTE)", unit="FTE", fmt="num2"),
        dict(key="store_staff_cost", label="Cost per store FTE per year (fully loaded)", unit="CCY", fmt="money"),
        dict(key="hq_headcount", label="Head-office staff (FTE)", unit="FTE", fmt="num2"),
        dict(key="hq_staff_cost", label="Cost per head-office FTE per year (fully loaded)", unit="CCY", fmt="money"),
        dict(key="rent_per_store", label="Rent and occupancy per store per year", unit="CCY", fmt="money"),
        dict(key="hq_rent", label="Head-office and warehouse rent per year", unit="CCY", fmt="money"),
        dict(key="platform_fee_pct", label="E-commerce platform and apps, % of online revenue", unit="%", fmt="pct2"),
        dict(key="other_ga", label="Other G&A per year", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure", [
        dict(key="store_fitout_cost", label="Fit-out cost per new store (Third Schedule FURN)", unit="CCY", fmt="money"),
        dict(key="maintenance_capex_pct", label="Maintenance capex, % of revenue (Third Schedule FURN)", unit="%", fmt="pct2"),
        dict(key="it_capex", label="IT hardware capex per year (Third Schedule COMP)", unit="CCY", fmt="money"),
    ]),
]

# Third Schedule classes this industry uses (opening balances on the Opening BS tab; rates on the Tax tab)
CLASSES = [("FURN", "Store fit-out, furniture, fixtures and equipment"), ("COMP", "Computer hardware")]


def build_operations(c):
    """Operating build on the 'Operations' tab. c is the model context (see build_model.Ctx)."""
    d, ref, prev = c.d, c.ref, c.prev
    c.section("Online channel")
    c.line("sessions", "Website sessions", "sessions", "count", lambda i: d("online_sessions", i))
    c.line("conversion", "Conversion rate", "%", "pct2", lambda i: d("conversion_rate", i))
    c.line("orders", "Online orders", "orders", "count", lambda i: f"{ref('sessions', i)}*{ref('conversion', i)}")
    c.line("aov", "Average order value", "CCY", "money2", lambda i: d("avg_order_value", i))
    c.line("online_gross", "Gross online sales", "CCY", "money", lambda i: f"{ref('orders', i)}*{ref('aov', i)}")
    c.line("online_returns", "Less: returns", "CCY", "money",
           lambda i: f"-{ref('online_gross', i)}*{d('return_rate', i)}")
    c.line("online_revenue", "Online net revenue", "CCY", "money",
           lambda i: f"{ref('online_gross', i)}+{ref('online_returns', i)}", kind="total")
    c.gap()
    c.section("Store channel")
    c.line("stores_end", "Stores open at year-end", "stores", "count", lambda i: d("store_count", i),
           opening=lambda: d("store_count", 0))
    c.line("stores_new", "New stores opened in the year", "stores", "count",
           lambda i: f"MAX(0,{ref('stores_end', i)}-{prev('stores_end', i)})")
    c.line("stores_avg", "Average stores open (openings assumed mid-year)", "stores", "num2",
           lambda i: f"AVERAGE({prev('stores_end', i)},{ref('stores_end', i)})")
    c.line("sales_per_store", "Sales per store", "CCY", "money", lambda i: d("sales_per_store", i))
    c.line("store_revenue", "Store revenue", "CCY", "money",
           lambda i: f"{ref('stores_avg', i)}*{ref('sales_per_store', i)}", kind="total")
    c.gap()
    c.line("revenue", "Total revenue", "CCY", "money",
           lambda i: f"{ref('online_revenue', i)}+{ref('store_revenue', i)}", kind="grand")
    c.line("online_share", "Online share of revenue", "%", "pct",
           lambda i: f"IF({ref('revenue', i)}=0,0,{ref('online_revenue', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Cost of sales")
    c.line("cogs_product", "Product cost", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('product_cost_pct', i)}")
    c.line("cogs_fulfilment", "Fulfilment and shipping", "CCY", "money",
           lambda i: f"{ref('orders', i)}*{d('fulfilment_cost_per_order', i)}")
    c.line("cogs_payment", "Payment processing fees", "CCY", "money",
           lambda i: f"{ref('online_gross', i)}*{d('payment_fee_pct', i)}")
    c.line("cogs", "Total cost of sales", "CCY", "money",
           lambda i: f"SUM({ref('cogs_product', i)}:{ref('cogs_payment', i)})", kind="total")
    c.line("gross_profit", "Gross profit", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.line("gross_margin", "Gross margin", "%", "pct",
           lambda i: f"IF({ref('revenue', i)}=0,0,{ref('gross_profit', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Operating expenses")
    c.line("opex_marketing", "Marketing", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('marketing_pct', i)}")
    c.line("opex_store_payroll", "Store payroll", "CCY", "money",
           lambda i: f"{ref('stores_avg', i)}*{d('store_staff_per_store', i)}*{d('store_staff_cost', i)}")
    c.line("opex_hq_payroll", "Head-office payroll", "CCY", "money",
           lambda i: f"{d('hq_headcount', i)}*{d('hq_staff_cost', i)}")
    c.line("opex_occupancy", "Occupancy (stores and head office)", "CCY", "money",
           lambda i: f"{ref('stores_avg', i)}*{d('rent_per_store', i)}+{d('hq_rent', i)}")
    c.line("opex_platform", "E-commerce platform and apps", "CCY", "money",
           lambda i: f"{ref('online_revenue', i)}*{d('platform_fee_pct', i)}")
    c.line("opex_other", "Other G&A", "CCY", "money", lambda i: d("other_ga", i))
    c.line("opex", "Total operating expenses", "CCY", "money",
           lambda i: f"SUM({ref('opex_marketing', i)}:{ref('opex_other', i)})", kind="total")
    c.gap()
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('gross_profit', i)}-{ref('opex', i)}", kind="grand")
    c.line("ebitda_margin_ops", "EBITDA margin", "%", "pct",
           lambda i: f"IF({ref('revenue', i)}=0,0,{ref('ebitda_ops', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_8", "Store fit-outs and maintenance (class FURN)", "CCY", "money",
           lambda i: f"{ref('stores_new', i)}*{d('store_fitout_cost', i)}+{ref('revenue', i)}*{d('maintenance_capex_pct', i)}")
    c.line("capex_50", "IT hardware (class COMP)", "CCY", "money", lambda i: d("it_capex", i))
    c.line("capex_total", "Total capital expenditure", "CCY", "money",
           lambda i: f"{ref('capex_8', i)}+{ref('capex_50', i)}", kind="total")
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_lines": [("cogs_product", "Product cost"), ("cogs_fulfilment", "Fulfilment and shipping"),
                       ("cogs_payment", "Payment processing fees")],
        "opex_lines": [("opex_marketing", "Marketing"), ("opex_store_payroll", "Store payroll"),
                       ("opex_hq_payroll", "Head-office payroll"), ("opex_occupancy", "Occupancy"),
                       ("opex_platform", "E-commerce platform and apps"), ("opex_other", "Other G&A")],
        "capex": {"FURN": "capex_8", "COMP": "capex_50"},
        "ar_base": "revenue", "inventory_base": "cogs_product", "ap_base": "cogs_product",
        "kpis": [("online_share", "Online share of revenue", "pct"), ("orders", "Online orders", "count"),
                 ("stores_end", "Stores at year-end", "count")],
    }
