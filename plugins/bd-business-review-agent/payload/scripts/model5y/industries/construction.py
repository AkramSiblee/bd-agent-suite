"""Construction / contractors — industry definition for the 5-year integrated model.

General and trade contractors on percentage-of-completion revenue. Holds no figures.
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

ID = "construction"
NAME = "Construction / contractors"

HAS_INVENTORY = False
AR_LABEL, AP_LABEL = "progress billings net of holdbacks", "contract costs (subtrades and suppliers)"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

COMPANY_EXTRA = [
    ("backlog_open", "Backlog at the start of FY1 (contract value not yet earned)", "money", None,
     "From the WIP schedule: total contract value less revenue earned to date, all open jobs"),
]

# extra working-capital balances on the Opening BS tab: (key, label, side)
OPENING_EXTRA = [
    ("holdback", "Holdbacks receivable", "asset"),
    ("contract_asset", "Contract assets (work done not yet billed)", "asset"),
    ("contract_liab", "Contract liabilities (billings ahead of work done)", "liability"),
]

OVERVIEW = [
    "## What this business is",
    "A general or trade contractor that builds under fixed-price or unit-price contracts. Revenue is earned as work is "
    "done (percentage of completion), but billings follow the contract's billing schedule, and the owner withholds a "
    "holdback (typically 10%) from each payment until the work is substantially complete and the lien period has "
    "passed. The business lives on its backlog: work won but not yet done.",
    "## How it makes money (the driver tree)",
    "Revenue                =  (backlog at the start  +  new contracts awarded)  ×  share of available work completed in the year",
    "Backlog at year-end     =  backlog at the start  +  awards  −  revenue",
    "Contract costs          =  revenue  ×  (1 − contract margin)",
    "EBITDA                  =  gross profit  −  overhead  −  estimating and bonding costs",
    "Billings                =  revenue  ×  billing ratio       (above 1 = billing ahead: a contract liability; below 1 = a contract asset)",
    "Holdbacks               =  billings  ×  holdback %, released as jobs reach completion",
    "Cash                    =  EBITDA  −  tax  −  equipment capex  −  growth in receivables and holdbacks  +  billing ahead of work  −  debt service",
    "## The key drivers to get right (in order of impact)",
    "1. New awards and the burn rate: backlog drives revenue a year or more ahead; a gap in awards shows up later.",
    "2. Contract margin: a fade on a few large jobs erases the year's profit. Compare to the WIP schedule job by job.",
    "3. Billing position: billing ahead funds the business; when it unwinds, cash falls even though profit holds.",
    "4. Holdbacks and their release timing: 10% of every billing is tied up until completion.",
    "5. Overhead and bonding capacity: fixed costs and the surety's limits cap how much work can be taken on.",
    "## Bangladesh specifics built into the model",
    "Retention money (typically 5-10% of each certified bill, released after the defects-liability period) follows the "
    "contract; government and PWD/LGED contracts also deduct tax and VAT at source from each bill. Revenue on contracts "
    "is recognised over time under IFRS 15. Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Construction equipment and vehicles are "
    "Third Schedule class PM (10%), full rate in the first year. Revenue excludes VAT.",
    "## Not modelled (state in the memo when material)",
    "Job-by-job WIP (the model uses a portfolio burn rate), loss provisions on onerous contracts, the tax deferral on "
    "holdbacks not yet receivable, bonding facility limits, and claims and change orders.",
    "## Risks a lender or investor will ask about",
    "Margin fade and cost overruns, award droughts, customer credit risk, holdbacks slow to release, subtrade defaults, "
    "labour availability, and over-reliance on billing ahead to fund operations.",
]

SECTIONS = [
    ("Backlog and revenue", [
        dict(key="new_awards", label="New contracts awarded", unit="CCY", fmt="money"),
        dict(key="burn_rate", label="Share of available work (backlog + awards) completed in the year", unit="%", fmt="pct"),
        dict(key="contract_margin", label="Gross margin on contract revenue", unit="%", fmt="pct"),
    ]),
    ("Billing and holdbacks", [
        dict(key="billing_ratio", label="Billings ÷ revenue earned (above 100% = billing ahead)", unit="%", fmt="pct"),
        dict(key="holdback_pct", label="Holdback withheld from each billing", unit="%", fmt="pct"),
        dict(key="holdback_release", label="Share of opening holdbacks released in the year", unit="%", fmt="pct"),
    ]),
    ("Overhead", [
        dict(key="overhead", label="Overhead and G&A per year", unit="CCY", fmt="money"),
        dict(key="bid_cost_pct", label="Estimating and bonding costs, % of revenue", unit="%", fmt="pct2"),
    ]),
    ("Capital expenditure", [
        dict(key="equipment_capex", label="Equipment and vehicles (Third Schedule PM)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("PM", "Construction equipment and vehicles")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    c.section("Backlog")
    c.line("backlog", "Backlog at year-end", "CCY", "money",
           lambda i: f"{prev('backlog', i)}+{ref('awards', i)}-{ref('revenue', i)}", opening=lambda: c.s("backlog_open"), kind="total")
    c.line("awards", "New contracts awarded", "CCY", "money", lambda i: d("new_awards", i))
    c.line("book_to_bill", "Book-to-bill (awards ÷ revenue)", "x", "ratio",
           lambda i: f"IF({ref('revenue', i)}=0,0,{ref('awards', i)}/{ref('revenue', i)})")
    c.gap()
    c.section("Revenue and contract costs")
    c.line("revenue", "Contract revenue earned", "CCY", "money",
           lambda i: f"({prev('backlog', i)}+{ref('awards', i)})*{d('burn_rate', i)}", kind="grand")
    c.line("cogs_contract", "Contract costs", "CCY", "money", lambda i: f"{ref('revenue', i)}*(1-{d('contract_margin', i)})")
    c.line("cogs", "Total contract costs", "CCY", "money", lambda i: ref("cogs_contract", i), kind="total")
    c.line("gross_profit_c", "Gross profit on contracts", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.gap()
    c.section("Overhead")
    c.line("opex_overhead", "Overhead and G&A", "CCY", "money", lambda i: d("overhead", i))
    c.line("opex_bid", "Estimating and bonding", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('bid_cost_pct', i)}")
    c.line("opex", "Total overhead", "CCY", "money", lambda i: f"{ref('opex_overhead', i)}+{ref('opex_bid', i)}", kind="total")
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('gross_profit_c', i)}-{ref('opex', i)}", kind="grand")
    c.gap()
    c.section("Billings, contract balances and holdbacks")
    c.line("billings", "Progress billings", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('billing_ratio', i)}")
    c.line("contract_net", "Cumulative billings less revenue (net contract position)", "CCY", "money",
           lambda i: f"{prev('contract_net', i)}+{ref('billings', i)}-{ref('revenue', i)}",
           opening=lambda: f"{c.s('open:contract_liab')}-{c.s('open:contract_asset')}")
    c.line("contract_liab", "Contract liabilities (billings ahead of work done)", "CCY", "money",
           lambda i: f"MAX(0,{ref('contract_net', i)})", opening=lambda: c.s("open:contract_liab"))
    c.line("contract_asset", "Contract assets (work done not yet billed)", "CCY", "money",
           lambda i: f"MAX(0,-{ref('contract_net', i)})", opening=lambda: c.s("open:contract_asset"))
    c.line("holdback_in", "Holdbacks withheld from billings", "CCY", "money", lambda i: f"{ref('billings', i)}*{d('holdback_pct', i)}")
    c.line("holdback_out", "Holdbacks released", "CCY", "money", lambda i: f"{prev('holdback', i)}*{d('holdback_release', i)}")
    c.line("holdback", "Holdbacks receivable, year-end", "CCY", "money",
           lambda i: f"{prev('holdback', i)}+{ref('holdback_in', i)}-{ref('holdback_out', i)}", opening=lambda: c.s("open:holdback"),
           kind="total")
    c.line("billed_net", "Billings collectible now (net of holdback)", "CCY", "money",
           lambda i: f"{ref('billings', i)}-{ref('holdback_in', i)}")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_10", "Equipment and vehicles (class PM)", "CCY", "money", lambda i: d("equipment_capex", i))
    return {
        "revenue": "revenue", "cogs": "cogs", "gp_label": "Gross profit",
        "cogs_lines": [("cogs_contract", "Contract costs")],
        "opex_lines": [("opex_overhead", "Overhead and G&A"), ("opex_bid", "Estimating and bonding")],
        "opex_label": "Overhead",
        "capex": {"PM": "capex_10"},
        "ar_base": "billed_net", "inventory_base": None, "ap_base": "cogs",
        "extra_bs": [("holdback", "Holdbacks receivable", "asset"), ("contract_asset", "Contract assets", "asset"),
                     ("contract_liab", "Contract liabilities", "liability")],
        "kpis": [("backlog", "Backlog at year-end", "money"), ("book_to_bill", "Book-to-bill", "ratio"),
                 ("holdback", "Holdbacks receivable", "money")],
    }
