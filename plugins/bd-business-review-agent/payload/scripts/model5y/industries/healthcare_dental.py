"""Healthcare / dental practice — industry definition for the 5-year integrated model.

Dental, physiotherapy, optometry, veterinary and similar clinics, usually professional corporations. Holds no figures.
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

ID = "healthcare-dental"
NAME = "Healthcare / dental practice"

HAS_INVENTORY = True
INV_LABEL, AR_LABEL, AP_LABEL = "lab fees and clinical supplies", "collections (insurer and patient claims)", "lab fees and clinical supplies"
TERMINAL = "perpetuity"
METHODS = ("dcf", "ccf", "market")

OVERVIEW = [
    "## What this business is",
    "A clinical practice owned by one or more practitioners through a professional corporation. Revenue is the "
    "production of its dentists (or other practitioners) and hygienists, valued at the practice's fee schedule, less "
    "discounts and write-offs. Associates are usually paid a percentage of what they collect; hygienists and front "
    "office staff are salaried. Most patients' bills are paid partly by insurers or government plans, which drives "
    "receivable days.",
    "## How it makes money (the driver tree)",
    "Production       =  (owner + associate practitioners)  ×  production per practitioner  +  hygienists  ×  hygiene production",
    "Collections      =  production  ×  collection rate        (this is revenue)",
    "Clinical costs   =  associate pay (% of their collections)  +  hygienists  +  lab fees and supplies (% of collections)",
    "EBITDA           =  collections  −  clinical costs  −  front office  −  rent  −  other G&A  −  owner salary (if paid as salary)",
    "Cash             =  EBITDA  −  tax  −  equipment capex  −  growth in receivables  −  debt service  −  owner dividends",
    "## The key drivers to get right (in order of impact)",
    "1. Practitioner capacity: owner and associate days; an associate leaving cuts production immediately.",
    "2. Production per practitioner: patient flow, case mix and fee-guide increases (usually set annually by the "
    "professional association, e.g. the Bangladesh Dental Society).",
    "3. Hygiene program: hygienists feed recall patients and treatment to the dentists.",
    "4. Collection rate and claim timing: insurer and government-plan claims set receivable days.",
    "5. Owner compensation: EBITDA is before owner pay when the owner takes dividends. Compare practices on the same basis.",
    "## Bangladesh specifics built into the model",
    "Medical and dental services are generally VAT-exempt, so VAT on purchases is not recoverable: enter costs including "
    "it. The practice is normally a private limited company (non_listed_company). Corporate tax: the company-category rate from the firm's dated tax table (Tax tab), compared each year with turnover tax on gross receipts; the higher is payable and excess turnover tax is carried forward. WPPF at 5% of profit where the Labour Act applies. Dental "
    "and clinical equipment is Third Schedule class MED (20%) and computers class COMP (25%). The salary / dividend mix "
    "for the owner-dentists is a tax-planning question for the firm's tax specialist.",
    "## Not modelled (state in the memo when material)",
    "Goodwill and practice acquisition financing, associate agreements' minimum guarantees, patient financing plans, "
    "and month-to-month seasonality (the model is annual).",
    "## Risks a lender or investor will ask about",
    "Dependence on the owner and key associates, associate turnover, fee-guide and insurer reimbursement changes, "
    "government dental plan payment timing, competition from corporate dental groups, and equipment obsolescence.",
]

SECTIONS = [
    ("Practitioners and production", [
        dict(key="owner_fte", label="Owner practitioners (FTE)", unit="FTE", fmt="num2"),
        dict(key="associate_fte", label="Associate practitioners (average FTE in the year)", unit="FTE", fmt="num2"),
        dict(key="prod_per_dentist", label="Production per practitioner per year (fee-guide value)", unit="CCY", fmt="money"),
        dict(key="hygienists", label="Hygienists (FTE)", unit="FTE", fmt="num2"),
        dict(key="prod_per_hygienist", label="Hygiene production per hygienist per year", unit="CCY", fmt="money"),
        dict(key="collection_rate", label="Collections ÷ production (discounts, write-offs)", unit="%", fmt="pct"),
    ]),
    ("Clinical costs", [
        dict(key="associate_comp_pct", label="Associate pay, % of associate collections", unit="%", fmt="pct"),
        dict(key="hygienist_cost", label="Cost per hygienist per year (fully loaded)", unit="CCY", fmt="money"),
        dict(key="lab_pct", label="Lab fees, % of collections", unit="%", fmt="pct"),
        dict(key="supplies_pct", label="Clinical supplies, % of collections", unit="%", fmt="pct"),
    ]),
    ("Practice overhead", [
        dict(key="front_office", label="Front office and assistants per year", unit="CCY", fmt="money"),
        dict(key="rent", label="Rent and occupancy per year", unit="CCY", fmt="money"),
        dict(key="other_ga", label="Other G&A per year (software, insurance, marketing, fees)", unit="CCY", fmt="money"),
        dict(key="owner_salary", label="Owner salary (zero if the owner takes dividends)", unit="CCY", fmt="money"),
    ]),
    ("Capital expenditure", [
        dict(key="equipment_capex", label="Clinical equipment and operatories (Third Schedule MED)", unit="CCY", fmt="money"),
        dict(key="it_capex", label="Computer hardware (Third Schedule COMP)", unit="CCY", fmt="money"),
    ]),
]

CLASSES = [("MED", "Clinical equipment and operatories"), ("COMP", "Computer hardware")]


def build_operations(c):
    d, ref = c.d, c.ref
    c.section("Production")
    c.line("prod_owner", "Owner production", "CCY", "money", lambda i: f"{d('owner_fte', i)}*{d('prod_per_dentist', i)}")
    c.line("prod_assoc", "Associate production", "CCY", "money", lambda i: f"{d('associate_fte', i)}*{d('prod_per_dentist', i)}")
    c.line("prod_hyg", "Hygiene production", "CCY", "money", lambda i: f"{d('hygienists', i)}*{d('prod_per_hygienist', i)}")
    c.line("production", "Total production", "CCY", "money", lambda i: f"SUM({ref('prod_owner', i)}:{ref('prod_hyg', i)})", kind="total")
    c.line("revenue", "Collections (revenue)", "CCY", "money", lambda i: f"{ref('production', i)}*{d('collection_rate', i)}", kind="grand")
    c.gap()
    c.section("Clinical costs")
    c.line("cost_assoc", "Associate pay", "CCY", "money",
           lambda i: f"{ref('prod_assoc', i)}*{d('collection_rate', i)}*{d('associate_comp_pct', i)}")
    c.line("cost_hyg", "Hygienists", "CCY", "money", lambda i: f"{d('hygienists', i)}*{d('hygienist_cost', i)}")
    c.line("cost_lab", "Lab fees and clinical supplies", "CCY", "money",
           lambda i: f"{ref('revenue', i)}*({d('lab_pct', i)}+{d('supplies_pct', i)})")
    c.line("cogs", "Total clinical costs", "CCY", "money", lambda i: f"SUM({ref('cost_assoc', i)}:{ref('cost_lab', i)})", kind="total")
    c.line("clinical_margin", "Margin after clinical costs", "CCY", "money", lambda i: f"{ref('revenue', i)}-{ref('cogs', i)}", kind="total")
    c.gap()
    c.section("Practice overhead")
    c.line("opex_front", "Front office and assistants", "CCY", "money", lambda i: d("front_office", i))
    c.line("opex_rent", "Rent and occupancy", "CCY", "money", lambda i: d("rent", i))
    c.line("opex_other", "Other G&A", "CCY", "money", lambda i: d("other_ga", i))
    c.line("opex_owner", "Owner salary", "CCY", "money", lambda i: d("owner_salary", i))
    c.line("opex", "Total practice overhead", "CCY", "money", lambda i: f"SUM({ref('opex_front', i)}:{ref('opex_owner', i)})", kind="total")
    c.line("ebitda_ops", "EBITDA (before owner dividends)", "CCY", "money",
           lambda i: f"{ref('clinical_margin', i)}-{ref('opex', i)}", kind="grand")
    c.gap()
    c.section("Practice KPIs")
    c.line("collection_per_fte", "Collections per practitioner FTE", "CCY", "money",
           lambda i: f"IF(({d('owner_fte', i)}+{d('associate_fte', i)})=0,0,{ref('revenue', i)}/({d('owner_fte', i)}+{d('associate_fte', i)}))")
    c.line("hygiene_share", "Hygiene share of production", "%", "pct",
           lambda i: f"IF({ref('production', i)}=0,0,{ref('prod_hyg', i)}/{ref('production', i)})")
    c.gap()
    c.section("Capital expenditure")
    c.line("capex_8", "Clinical equipment (class MED)", "CCY", "money", lambda i: d("equipment_capex", i))
    c.line("capex_50", "Computer hardware (class COMP)", "CCY", "money", lambda i: d("it_capex", i))
    return {
        "revenue": "revenue", "cogs": "cogs",
        "cogs_label": "Clinical costs", "gp_label": "Margin after clinical costs", "opex_label": "Practice overhead",
        "cogs_lines": [("cost_assoc", "Associate pay"), ("cost_hyg", "Hygienists"), ("cost_lab", "Lab fees and clinical supplies")],
        "opex_lines": [("opex_front", "Front office and assistants"), ("opex_rent", "Rent and occupancy"),
                       ("opex_other", "Other G&A"), ("opex_owner", "Owner salary")],
        "capex": {"MED": "capex_8", "COMP": "capex_50"},
        "ar_base": "revenue", "inventory_base": "cost_lab", "ap_base": "cost_lab",
        "kpis": [("collection_per_fte", "Collections per practitioner FTE", "money"), ("hygiene_share", "Hygiene share of production", "pct"),
                 ("production", "Total production", "money")],
    }
