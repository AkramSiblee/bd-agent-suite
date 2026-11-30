"""SaaS / subscription software — industry definition for the 5-year integrated model.

Business-to-business software sold as annual or monthly subscriptions. Holds no figures.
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

ID = "saas"
NAME = "SaaS / subscription software"

HAS_INVENTORY = False
AR_LABEL, AP_LABEL = "revenue", "cost of revenue"
TERMINAL = "perpetuity"
METHODS = ("dcf", "market")            # capitalized cash flow needs stable positive earnings: not used for a growth company
MARKET_BASIS = "revenue"               # growth software is priced on revenue multiples

COMPANY_EXTRA = [
    ("arr_open", "Annual recurring revenue (ARR) at the start of FY1", "money", None,
     "From the billing system: annualized value of active subscriptions at the opening date"),
]

OPENING_EXTRA = [("deferred_rev", "Deferred revenue (subscriptions billed in advance)", "liability")]

OVERVIEW = [
    "## What this business is",
    "A software company that sells subscriptions (software as a service). Customers pay monthly or annually, often in "
    "advance, so cash arrives before revenue is earned (deferred revenue). The value is in recurring revenue that renews "
    "every year: growth comes from new customers and from existing customers buying more, offset by customers who leave "
    "(churn). Most costs are people: sales and marketing to win customers, and research and development to build the "
    "product. Early-stage SaaS companies usually lose money while they grow and are funded by equity.",
    "## How it makes money (the driver tree)",
    "ARR at year-end         =  opening ARR  ×  (1 − gross churn + expansion)  +  new ARR booked",
    "Subscription revenue    =  average ARR in the year",
    "Gross profit            =  revenue  −  hosting  −  customer support  −  services delivery",
    "EBITDA                  =  gross profit  −  sales and marketing  −  R&D  −  G&A",
    "Sales and marketing     =  new ARR  ×  sales and marketing spend per dollar of new ARR",
    "Cash                    =  EBITDA  +  growth in deferred revenue (annual prepayments)  −  tax  −  capex  +  equity raised",
    "## The key drivers to get right (in order of impact)",
    "1. New ARR (bookings) and the cost to acquire it: sales and marketing per dollar of new ARR (payback).",
    "2. Gross churn and expansion: net revenue retention above 100% means the existing base grows on its own.",
    "3. Gross margin: hosting and support costs as the customer base scales.",
    "4. R&D spend: usually expensed; it drives the product roadmap and much of the loss.",
    "5. Billing terms: annual prepayment builds deferred revenue and funds growth.",
    "6. Funding runway: cash and the next equity raise; the Checks tab flags a cash shortfall.",
    "## Bangladesh specifics built into the model",
    "Development costs are expensed (IAS 38 requires capitalising them once the criteria are met; this model expenses "
    "them, as IFRS for SMEs does). Losses carry forward six income years and shelter future tax (opening loss pool on the "
    "Opening BS tab), but turnover tax on gross receipts is payable even in a loss year. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Computers are Third Schedule "
    "class COMP (25%). Income tax exemptions for ITES / software businesses, where the client qualifies, are not modelled "
    "by default: enter the exempt share on the Tax tab with the SRO citation. Revenue excludes VAT.",
    "## Valuation",
    "Growth SaaS companies are priced on EV ÷ forward revenue; the market approach here uses FY1 revenue. The DCF "
    "rests mostly on the terminal value; check the terminal share and the growth assumption.",
    "## Not modelled (state in the memo when material)",
    "Tax exemptions for software and ITES income, capitalized development costs, cohort-level churn, monthly versus annual billing mix by cohort, "
    "stock-based compensation, and foreign-currency revenue.",
    "## Risks a lender or investor will ask about",
    "Churn and down-sell, slowing new bookings, rising customer acquisition cost, concentration in a few large customers, "
    "runway before the next raise, and competition from larger platforms.",
]

SECTIONS = [
    ("Recurring revenue", [
        dict(key="new_arr", label="New ARR booked (new customers)", unit="CCY", fmt="money"),
        dict(key="gross_churn", label="Gross churn, % of opening ARR", unit="%", fmt="pct"),
        dict(key="expansion", label="Expansion (upsell), % of opening ARR", unit="%", fmt="pct"),
        dict(key="services_rev", label="Implementation and services revenue", unit="CCY", fmt="money"),
    ]),
    ("Cost of revenue", [
        dict(key="hosting_pct", label="Hosting and third-party software, % of subscription revenue", unit="%", fmt="pct"),
        dict(key="support_cost", label="Customer support per year", unit="CCY", fmt="money"),
        dict(key="services_cost_pct", label="Services delivery cost, % of services revenue", unit="%", fmt="pct"),
    ]),
    ("Operating expenses", [
        dict(key="sm_per_new_arr", label="Sales and marketing per dollar of new ARR", unit="x", fmt="num2"),
        dict(key="rnd", label="Research and development per year (expensed)", unit="CCY", fmt="money"),
        dict(key="g_and_a", label="General and administrative per year", unit="CCY", fmt="money"),
    ]),
    ("Billing and capital expenditure", [
        dict(key="deferred_days", label="Deferred revenue days (subscriptions billed in advance)", unit="days", fmt="num2"),
        dict(key="it_capex", label="Computer equipment per year (Third Schedule COMP)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("COMP", "Computer hardware")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    days = c.s("days_in_year")
    c.section("Annual recurring revenue (ARR)")
    c.line("arr_churn", "Less: churned ARR", "CCY", "money", lambda i: f"-{prev('arr', i)}*{d('gross_churn', i)}")
    c.line("arr_expansion", "Add: expansion ARR", "CCY", "money", lambda i: f"{prev('arr', i)}*{d('expansion', i)}")
    c.line("arr_new", "Add: new ARR booked", "CCY", "money", lambda i: d("new_arr", i))
    c.line("arr", "ARR at year-end", "CCY", "money",
           lambda i: f"{prev('arr', i)}+{ref('arr_churn', i)}+{ref('arr_expansion', i)}+{ref('arr_new', i)}",
           opening=lambda: c.s("arr_open"), kind="grand")
    c.line("arr_growth", "ARR growth", "%", "pct", lambda i: f"IF({prev('arr', i)}=0,0,{ref('arr', i)}/{prev('arr', i)}-1)")
    c.line("nrr", "Net revenue retention (1 − churn + expansion)", "%", "pct",
           lambda i: f"1-{d('gross_churn', i)}+{d('expansion', i)}")
    c.gap()
    c.section("Revenue")
    c.line("rev_subs", "Subscription revenue (average ARR)", "CCY", "money", lambda i: f"AVERAGE({prev('arr', i)},{ref('arr', i)})")
    c.line("rev_services", "Implementation and services", "CCY", "money", lambda i: d("services_rev", i))
    c.line("revenue", "Total revenue", "CCY", "money", lambda i: f"{ref('rev_subs', i)}+{ref('rev_services', i)}", kind="grand")
    c.gap()
    c.section("Cost of revenue")
    c.line("cost_hosting", "Hosting and third-party software", "CCY", "money", lambda i: f"{ref('rev_subs', i)}*{d('hosting_pct', i)}")
    c.line("cost_support", "Customer support", "CCY", "money", lambda i: d("support_cost", i))
    c.line("cost_services", "Services delivery", "CCY", "money", lambda i: f"{ref('rev_services', i)}*{d('services_cost_pct', i)}")
    c.line("cogs", "Total cost of revenue", "CCY", "money", lambda i: f"SUM({ref('cost_hosting', i)}:{ref('cost_services', i)})", kind="total")
    c.line("gp_saas", "Gross profit", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.line("gm_saas", "Gross margin", "%", "pct", lambda i: f"IF({ref('revenue', i)}=0,0,{ref('gp_saas', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Operating expenses")
    c.line("opex_sm", "Sales and marketing", "CCY", "money", lambda i: f"{ref('arr_new', i)}*{d('sm_per_new_arr', i)}")
    c.line("opex_rnd", "Research and development", "CCY", "money", lambda i: d("rnd", i))
    c.line("opex_ga", "General and administrative", "CCY", "money", lambda i: d("g_and_a", i))
    c.line("opex", "Total operating expenses", "CCY", "money", lambda i: f"SUM({ref('opex_sm', i)}:{ref('opex_ga', i)})", kind="total")
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('gp_saas', i)}-{ref('opex', i)}", kind="grand")
    c.gap()
    c.section("SaaS metrics")
    c.line("cac_payback", "Customer acquisition payback (years of gross profit on new ARR)", "years", "num2",
           lambda i: f"IF({ref('arr_new', i)}*{ref('gm_saas', i)}<=0,0,{ref('opex_sm', i)}/({ref('arr_new', i)}*{ref('gm_saas', i)}))")
    c.line("rule_of_40", "Rule of 40 (ARR growth + EBITDA margin)", "%", "pct",
           lambda i: f"{ref('arr_growth', i)}+IF({ref('revenue', i)}=0,0,{ref('ebitda_ops', i)}/{ref('revenue', i)})")
    c.line("deferred_rev", "Deferred revenue, year-end", "CCY", "money",
           lambda i: f"{ref('rev_subs', i)}*{d('deferred_days', i)}/{days}", opening=lambda: c.s("open:deferred_rev"))
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_50", "Computer equipment (class COMP)", "CCY", "money", lambda i: d("it_capex", i))
    return {
        "revenue": "revenue", "cogs": "cogs", "cogs_label": "Cost of revenue",
        "cogs_lines": [("cost_hosting", "Hosting and third-party software"), ("cost_support", "Customer support"),
                       ("cost_services", "Services delivery")],
        "opex_lines": [("opex_sm", "Sales and marketing"), ("opex_rnd", "Research and development"), ("opex_ga", "General and administrative")],
        "capex": {"COMP": "capex_50"},
        "ar_base": "revenue", "inventory_base": None, "ap_base": "cogs",
        "extra_bs": [("deferred_rev", "Deferred revenue", "liability")],
        "kpis": [("arr", "ARR at year-end", "money"), ("nrr", "Net revenue retention", "pct"),
                 ("cac_payback", "CAC payback (years)", "num2"), ("rule_of_40", "Rule of 40", "pct")],
    }
