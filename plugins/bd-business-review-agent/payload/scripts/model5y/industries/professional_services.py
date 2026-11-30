"""Professional services — industry definition for the 5-year integrated model.

Consulting, accounting, engineering, legal, architecture and similar people-based firms. Holds no figures.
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

ID = "professional-services"
NAME = "Professional services"

HAS_INVENTORY = False
AR_LABEL, AP_LABEL = "fees billed", "overhead"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

OPENING_EXTRA = [("wip", "Unbilled work in progress (WIP)", "asset")]

OVERVIEW = [
    "## What this business is",
    "A people business: professionals sell their time (or fixed-fee engagements priced from it). Revenue depends on how "
    "many professionals the firm has, how many of their available hours are charged to clients (utilization), the "
    "billing rate, and how much of the standard value is actually billed and collected (realization). Salaries are "
    "the main cost; offices and technology are the rest. Work done but not yet billed (WIP) and bills not yet "
    "collected (receivables) tie up cash — together called 'lock-up'.",
    "## How it makes money (the driver tree)",
    "Chargeable hours   =  professional FTE  ×  available hours per FTE  ×  utilization",
    "Fees (revenue)     =  chargeable hours  ×  standard billing rate  ×  realization",
    "Contribution       =  fees  −  professional salaries and benefits",
    "EBITDA             =  contribution  −  support staff  −  rent  −  technology  −  marketing  −  recruiting  −  other G&A",
    "Cash               =  EBITDA  −  tax  −  capex  −  growth in WIP and receivables (lock-up)  −  partner / owner distributions",
    "## The key drivers to get right (in order of impact)",
    "1. Utilization: one point of utilization is about 1.4% of fees; hiring ahead of demand dilutes it.",
    "2. Billing rate increases and realization (write-downs on WIP and bills).",
    "3. Headcount plan and salary inflation: people costs move first, revenue follows.",
    "4. Lock-up (WIP days + receivable days): growth and slow billing absorb cash before it shows in profit.",
    "5. Partner or owner distributions: usually most of the profit; they drive the funding need.",
    "## Bangladesh specifics built into the model",
    "Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. A firm (partnership) is taxed as a firm at the trust/firm/AoP rate: choose that "
    "category only with the tax specialist's agreement. Clients deduct tax at source from professional fees, which is "
    "a cash-flow item (credited against the year's tax). Computers are Third Schedule class COMP (25%), furniture and "
    "office fit-outs class FURN (10%). Fees exclude VAT.",
    "## Not modelled (state in the memo when material)",
    "Fixed-fee project accounting (percentage of completion by engagement), partner capital accounts, retainers "
    "received in advance, and seasonality (e.g. tax season).",
    "## Risks a lender or investor will ask about",
    "Key-person dependence, client concentration, utilization falling in a slowdown while salaries stay, wage "
    "inflation for scarce talent, WIP and receivable write-offs, and partner departures taking clients.",
]

SECTIONS = [
    ("People and capacity", [
        dict(key="prof_fte", label="Professional staff (average FTE in the year)", unit="FTE", fmt="num2", opening=True),
        dict(key="avail_hours", label="Available hours per professional per year", unit="hours", fmt="count"),
        dict(key="utilization", label="Utilization (chargeable ÷ available hours)", unit="%", fmt="pct"),
    ]),
    ("Pricing", [
        dict(key="bill_rate", label="Standard billing rate per hour (blended)", unit="CCY/hour", fmt="money2"),
        dict(key="realization", label="Realization (fees billed ÷ standard value)", unit="%", fmt="pct"),
    ]),
    ("People costs", [
        dict(key="prof_cost", label="Cost per professional FTE per year (salary and benefits)", unit="CCY", fmt="money"),
        dict(key="support_cost", label="Support staff per year (total)", unit="CCY", fmt="money"),
        dict(key="recruit_cost", label="Recruiting and onboarding cost per new professional", unit="CCY", fmt="money"),
    ]),
    ("Overhead", [
        dict(key="rent", label="Rent and occupancy per year", unit="CCY", fmt="money"),
        dict(key="tech_per_fte", label="Technology and software per professional per year", unit="CCY", fmt="money"),
        dict(key="marketing_pct", label="Marketing and business development, % of fees", unit="%", fmt="pct"),
        dict(key="other_ga", label="Other G&A per year (insurance, professional fees, travel)", unit="CCY", fmt="money"),
    ]),
    ("Working capital and capital expenditure", [
        dict(key="wip_days", label="Unbilled work in progress (WIP) days, on fees", unit="days", fmt="num2"),
        dict(key="it_per_hire", label="Computer equipment per new professional (Third Schedule COMP)", unit="CCY", fmt="money"),
        dict(key="it_refresh", label="Computer refresh per professional per year (Third Schedule COMP)", unit="CCY", fmt="money"),
        dict(key="office_capex", label="Furniture and office fit-out per year (Third Schedule FURN)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("COMP", "Computer hardware"), ("FURN", "Furniture and office fit-out")]


def build_operations(c):
    d, ref, prev = c.d, c.ref, c.prev
    days = c.s("days_in_year")
    c.section("People and hours")
    c.line("fte", "Professional staff (average FTE)", "FTE", "num2", lambda i: d("prof_fte", i), opening=lambda: d("prof_fte", 0))
    c.line("new_hires", "Net new professionals", "FTE", "num2", lambda i: f"MAX(0,{ref('fte', i)}-{prev('fte', i)})")
    c.line("avail", "Available hours", "hours", "count", lambda i: f"{ref('fte', i)}*{d('avail_hours', i)}")
    c.line("chargeable", "Chargeable hours", "hours", "count", lambda i: f"{ref('avail', i)}*{d('utilization', i)}", kind="total")
    c.gap()
    c.section("Fees")
    c.line("std_value", "Standard value of chargeable time", "CCY", "money", lambda i: f"{ref('chargeable', i)}*{d('bill_rate', i)}")
    c.line("writedowns", "Less: write-downs (realization)", "CCY", "money", lambda i: f"-{ref('std_value', i)}*(1-{d('realization', i)})")
    c.line("revenue", "Fees (revenue)", "CCY", "money", lambda i: f"{ref('std_value', i)}+{ref('writedowns', i)}", kind="grand")
    c.line("rev_per_fte", "Fees per professional FTE", "CCY", "money", lambda i: f"IF({ref('fte', i)}=0,0,{ref('revenue', i)}/{ref('fte', i)})")
    c.line("eff_rate", "Effective rate per chargeable hour", "CCY/hour", "money2",
           lambda i: f"IF({ref('chargeable', i)}=0,0,{ref('revenue', i)}/{ref('chargeable', i)})")
    c.gap()
    c.section("Professional staff cost")
    c.line("cost_prof", "Professional salaries and benefits", "CCY", "money", lambda i: f"{ref('fte', i)}*{d('prof_cost', i)}")
    c.line("cogs", "Total professional staff cost", "CCY", "money", lambda i: ref("cost_prof", i), kind="total")
    c.line("contribution", "Contribution", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.gap()
    c.section("Overhead")
    c.line("opex_support", "Support staff", "CCY", "money", lambda i: d("support_cost", i))
    c.line("opex_rent", "Rent and occupancy", "CCY", "money", lambda i: d("rent", i))
    c.line("opex_tech", "Technology and software", "CCY", "money", lambda i: f"{ref('fte', i)}*{d('tech_per_fte', i)}")
    c.line("opex_marketing", "Marketing and business development", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('marketing_pct', i)}")
    c.line("opex_recruit", "Recruiting and onboarding", "CCY", "money", lambda i: f"{ref('new_hires', i)}*{d('recruit_cost', i)}")
    c.line("opex_other", "Other G&A", "CCY", "money", lambda i: d("other_ga", i))
    c.line("opex", "Total overhead", "CCY", "money", lambda i: f"SUM({ref('opex_support', i)}:{ref('opex_other', i)})", kind="total")
    c.line("ebitda_ops", "EBITDA", "CCY", "money", lambda i: f"{ref('contribution', i)}-{ref('opex', i)}", kind="grand")
    c.gap()
    c.section("Work in progress and lock-up")
    c.line("wip", "Unbilled work in progress, year-end", "CCY", "money", lambda i: f"{ref('revenue', i)}*{d('wip_days', i)}/{days}",
           opening=lambda: c.s("open:wip"))
    c.line("lockup_days", "Lock-up days (WIP days + receivable days)", "days", "num2",
           lambda i: f"{d('wip_days', i)}+{d('dso_days', i)}")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_50", "Computer equipment (class COMP)", "CCY", "money",
           lambda i: f"{ref('new_hires', i)}*{d('it_per_hire', i)}+{ref('fte', i)}*{d('it_refresh', i)}")
    c.line("capex_8", "Furniture and office fit-out (class FURN)", "CCY", "money", lambda i: d("office_capex", i))
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Professional staff cost", "gp_label": "Contribution", "opex_label": "Overhead",
        "cogs_lines": [("cost_prof", "Professional salaries and benefits")],
        "opex_lines": [("opex_support", "Support staff"), ("opex_rent", "Rent and occupancy"), ("opex_tech", "Technology and software"),
                       ("opex_marketing", "Marketing and business development"), ("opex_recruit", "Recruiting and onboarding"),
                       ("opex_other", "Other G&A")],
        "capex": {"COMP": "capex_50", "FURN": "capex_8"},
        "ar_base": "revenue", "inventory_base": None, "ap_base": "opex",
        "extra_bs": [("wip", "Unbilled work in progress", "asset")],
        "kpis": [("rev_per_fte", "Fees per professional FTE", "money"), ("eff_rate", "Effective rate per hour", "money2"),
                 ("lockup_days", "Lock-up days", "num2")],
    }
