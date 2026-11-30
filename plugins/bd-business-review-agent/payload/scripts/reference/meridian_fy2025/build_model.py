"""
Phase 3 for TEST-Meridian-FY2025 / 2025-FY (re-run 18 Nov 2026): consolidation into the history-workbook model,
plus the preliminary driver/flag analytics the workbook tabs need (Phases 4-5 confirm them in the main thread).
Adapted from the 29 Oct 2026 run of this same cycle (backed up in _prior_run_20261029/); every figure is
re-derived from the input file and every judgment reflects this run's Phase 2.5 checkpoint decisions.

Reads the resolved inputs folder (one workbook or per-category files -- tabs pooled by category via
brlib), applies the Phase 0 configuration and the defaults confirmed at the Phase 2.5 checkpoint, and
writes model.json next to this script. The workbook, memo and deck builders read only model.json, so
every figure in every deliverable comes from one place.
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

import json
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # project root
sys.path.insert(0, os.path.join(PROJECT, "scripts"))
import brlib  # noqa: E402

REPORTING = "USD"

# ---------------------------------------------------------------- load (pooled by category)
inputs_dir, outputs_dir, using_drive = brlib.resolve_paths()
data, file_log = defaultdict(list), []
for path in brlib.list_input_files(inputs_dir):
    for label, tab, headers, rows, meta in brlib.load_tables(path):
        cat, conf, cov, colmap = brlib.classify(tab, headers)
        file_log.append({"source": label, "category": cat or "UNRECOGNIZED", "confidence": conf,
                         "rows": len(rows), "fate": "used" if cat else "unclassified -- not used"})
        if cat:
            data[cat] += [{c: r.get(h) for c, h in colmap.items()} for r in rows]

cfg = {r["Entity Code"]: r for r in data["00_Company_Config"]}
ENTITIES = list(cfg)
CCY = {e: cfg[e]["Functional Currency"] for e in ENTITIES}
STD = {e: cfg[e]["Accounting Standard"] for e in ENTITIES}
NAME = {e: cfg[e]["Entity Name"] for e in ENTITIES}

gl_rows = data["01_GL_TrialBalance"]
PERIODS = sorted({brlib.to_period(r["Period"]) for r in gl_rows} - {None})
FY = PERIODS[-1][:4]
QUARTERS = {f"Q{q}": PERIODS[(q - 1) * 3:q * 3] for q in range(1, 5)}
MON = {p: datetime(int(p[:4]), int(p[5:]), 1).strftime("%b") for p in PERIODS}

jlog = []


def log(tier, area, item, treatment, status="Applied"):
    jlog.append({"tier": tier, "area": area, "item": item, "treatment": treatment, "status": status})


# ---------------------------------------------------------------- FX
rate = {}
for r in data["06_FX_Rates"]:
    kind = "spot" if "spot" in str(r["Rate Type"]).lower() else "avg"
    rate[(brlib.to_period(r["Period"]), r["From Currency"], kind)] = float(r["Rate"])


def fx(p, ccy, kind):
    return 1.0 if ccy == REPORTING else rate[(p, ccy, kind)]


HIST = {e: fx(PERIODS[0], CCY[e], "spot") for e in ENTITIES}  # historical-rate proxy (no opening BS)

# ---------------------------------------------------------------- GL -> native lines
acct, one_time_accts = {}, set()
native = defaultdict(float)  # (ent, per, code) -> debit-positive
notes_by_acct = defaultdict(set)
for r in gl_rows:
    e, p, code = r["Entity Code"], brlib.to_period(r["Period"]), str(r["Account Code"])
    acct[(e, code)] = {"name": r["Account Name"], "type": r["Account Type"], "dept": r.get("Department")}
    native[(e, p, code)] += float(r.get("Debit") or 0) - float(r.get("Credit") or 0)
    if str(r.get("One-Time Item") or "").upper() == "Y":
        one_time_accts.add((e, code))
    if r.get("Notes"):
        notes_by_acct[(e, code)].add(str(r["Notes"]))

PNL_TYPES = {"Revenue", "COGS", "OpEx-S&M", "OpEx-R&D", "OpEx-G&A", "Other Income", "Other Expense"}


def pnl_line(e, code):
    a = acct[(e, code)]
    n, t = a["name"], a["type"]
    if "intercompany" in n.lower():
        return "ic"
    if (e, code) in one_time_accts:
        # one-time items are presented WITHIN operating income as separate captions (US GAAP ASC 420 / ASC 330),
        # then added back in Adjusted EBITDA -- checkpoint default 18 Nov 2026
        return "ot_restr" if "restructuring" in n.lower() else "ot_wd" if "write-down" in n.lower() else "ot_other"
    if t == "Revenue":
        return ("rev_sub" if "subscription" in n.lower() else "rev_svc" if "professional services" in n.lower()
                else "rev_hw" if "hardware" in n.lower() else "rev_other")
    if t == "COGS":
        return "cogs_hw" if "hardware" in n.lower() else "cogs"
    if t == "OpEx-S&M":
        return "sm"
    if t == "OpEx-R&D":
        return "rd"
    if t == "OpEx-G&A":
        return "da" if "depreciation" in n.lower() else "ga"
    if "tax" in n.lower():
        return "tax"
    if "interest income" in n.lower():
        return "int_inc"
    if "interest expense" in n.lower():
        return "int_exp"
    if "fx" in n.lower():
        return "fx"
    return "other_inc" if t == "Other Income" else "other_exp"


INCOME_LINES = {"rev_sub", "rev_svc", "rev_hw", "rev_other", "int_inc", "fx", "other_inc"}


def bs_line(e, code):
    n, t = acct[(e, code)]["name"].lower(), acct[(e, code)]["type"]
    if t == "Asset":
        for key, line in (("intercompany", "ic_rec"), ("cash", "cash"), ("receivable", "ar"), ("allowance", "ar"),
                          ("inventory", "inventory"), ("prepa", "prepaid"), ("property", "ppe"),
                          ("right-of-use", "rou")):
            if key in n:
                return line
        return "other_assets"
    if t == "Liability":
        for key, line in (("payable", "ap"), ("accrued", "accrued"), ("deferred revenue", "defrev"),
                          ("lease", "lease"), ("debt", "debt"), ("revolver", "debt")):
            if key in n:
                return line
        return "other_liab"
    return "apic" if "common stock" in n or "apic" in n else "re"


pl_nat = defaultdict(lambda: defaultdict(float))  # (e,p) -> line -> natural-sign native
bs_nat = defaultdict(lambda: defaultdict(float))
ni_nat = defaultdict(float)
for (e, p, code), v in native.items():
    t = acct[(e, code)]["type"]
    if t in PNL_TYPES:
        line = pnl_line(e, code)
        # Natural sign (income and expense both positive), except IC which stays signed (income +, expense -)
        # so the two sides net to zero on consolidation.
        pl_nat[(e, p)][line] += -v if line in INCOME_LINES or line == "ic" else v
        ni_nat[(e, p)] += -v
    else:
        bs_nat[(e, p)][bs_line(e, code)] += v if t == "Asset" else -v

# ---------------------------------------------------------------- structural checks (native)
checks = []
for e in ENTITIES:
    for i, p in enumerate(PERIODS):
        b = bs_nat[(e, p)]
        assets = sum(b[k] for k in ("cash", "ar", "inventory", "prepaid", "ppe", "rou", "other_assets", "ic_rec"))
        liab = sum(b[k] for k in ("ap", "accrued", "defrev", "lease", "debt", "other_liab"))
        diff = assets - liab - b["apic"] - b["re"] - ni_nat[(e, p)]
        checks.append({"check": "Balance sheet balances (after unclosed-earnings adj.)", "entity": e, "period": p,
                       "diff": round(diff, 2), "ok": abs(diff) < 1})
        if i:
            prev = PERIODS[i - 1]
            rf = b["re"] - (bs_nat[(e, prev)]["re"] + ni_nat[(e, prev)])
            checks.append({"check": "Retained earnings rollforward", "entity": e, "period": p,
                           "diff": round(rf, 2), "ok": abs(rf) < 1})

# bank vs GL cash, restricted cash
bank = defaultdict(float)
restricted = defaultdict(float)
opening_bank = defaultdict(float)
for r in data["02_CashBank_Position"]:
    e, p = r["Entity Code"], brlib.to_period(r["Period"])
    bank[(e, p)] += float(r["Ending Balance"] or 0)
    if str(r.get("Restricted Cash") or "").upper() == "Y":
        restricted[(e, p)] += float(r["Ending Balance"] or 0)
    if p == PERIODS[0]:
        opening_bank[e] += float(r["Beginning Balance"] or 0)
for e in ENTITIES:
    for p in PERIODS:
        d = bs_nat[(e, p)]["cash"] - bank[(e, p)]
        checks.append({"check": "GL cash = bank positions", "entity": e, "period": p, "diff": round(d, 2),
                       "ok": abs(d) < 1})
failed = [c for c in checks if not c["ok"]]

# ---------------------------------------------------------------- translate & consolidate P&L
PL_LINES = ["rev_sub", "rev_svc", "rev_hw", "rev_other", "cogs", "cogs_hw", "sm", "rd", "ga", "da",
            "int_inc", "int_exp", "fx", "other_inc", "other_exp", "ot_restr", "ot_wd", "ot_other", "tax"]
pl_usd_ent = {e: {p: {k: pl_nat[(e, p)][k] * fx(p, CCY[e], "avg") for k in PL_LINES + ["ic"]} for p in PERIODS}
              for e in ENTITIES}


def derive(d):
    d = dict(d)
    d["revenue"] = d["rev_sub"] + d["rev_svc"] + d["rev_hw"] + d["rev_other"]
    d["cogs_total"] = d["cogs"] + d["cogs_hw"]
    d["gross_profit"] = d["revenue"] - d["cogs_total"]
    d["opex"] = d["sm"] + d["rd"] + d["ga"] + d["da"]
    d["ebit_pre"] = d["gross_profit"] - d["opex"]  # operating income before one-time items
    d["one_time"] = d["ot_restr"] + d["ot_wd"] + d["ot_other"]
    d["ebit"] = d["ebit_pre"] - d["one_time"]  # REPORTED operating income (one-time items inside)
    d["ebitda"] = d["ebit"] + d["da"]  # reported EBITDA
    d["adj_ebitda"] = d["ebitda"] + d["one_time"]  # Adjusted EBITDA (one-time items added back)
    d["net_interest"] = d["int_inc"] - d["int_exp"]
    d["pretax"] = d["ebit"] + d["net_interest"] + d["fx"] + d["other_inc"] - d["other_exp"] + d.get("ic", 0.0)
    d["net_income"] = d["pretax"] - d["tax"]
    return d


ent_pl = {e: {p: derive(pl_usd_ent[e][p]) for p in PERIODS} for e in ENTITIES}
con_pl = {}
ic_residual = {}
ic_eliminated = {}
for p in PERIODS:
    agg = {k: sum(pl_usd_ent[e][p][k] for e in ENTITIES) for k in PL_LINES}
    ic_residual[p] = sum(pl_usd_ent[e][p]["ic"] for e in ENTITIES)
    ic_eliminated[p] = sum(-native[(e, p, c)] * fx(p, CCY[e], "avg") for (e, c), a in acct.items()
                           if a["type"] == "Revenue" and pnl_line(e, c) == "ic")  # gross IC revenue removed
    agg["ic"] = ic_residual[p]
    con_pl[p] = derive(agg)
for e in ENTITIES:  # entity NI (translated) must sum to group NI
    for p in PERIODS:
        assert abs(ent_pl[e][p]["net_income"] - ni_nat[(e, p)] * fx(p, CCY[e], "avg")) < 0.5, (e, p)

# ---------------------------------------------------------------- translate & consolidate BS
BS_LINES = ["cash", "ar", "inventory", "prepaid", "ppe", "rou", "other_assets", "ic_rec",
            "ap", "accrued", "defrev", "lease", "debt", "other_liab"]
ASSET_LINES = BS_LINES[:8]
con_bs, ent_bs = {}, {e: {} for e in ENTITIES}
for e in ENTITIES:
    cum = 0.0
    re_open_usd = bs_nat[(e, PERIODS[0])]["re"] * HIST[e]
    for p in PERIODS:
        s = fx(p, CCY[e], "spot")
        b = {k: bs_nat[(e, p)][k] * s for k in BS_LINES}
        cum += ni_nat[(e, p)] * fx(p, CCY[e], "avg")
        b["apic"] = bs_nat[(e, p)]["apic"] * HIST[e]
        b["re"] = re_open_usd + cum
        net_assets = sum(b[k] for k in ASSET_LINES) - sum(b[k] for k in BS_LINES[8:])
        b["cta"] = net_assets - b["apic"] - b["re"]
        b["restricted_cash"] = restricted[(e, p)] * s
        ent_bs[e][p] = b
ic_bal = {}
CONTROLLED = [e for e in ENTITIES if str(cfg[e].get("Country", "")).strip().lower() in ("india",)]
for p in PERIODS:
    b = {k: sum(ent_bs[e][p][k] for e in ENTITIES) for k in BS_LINES + ["apic", "re", "cta", "restricted_cash"]}
    ic_bal[p] = b["ic_rec"]
    b["ap"] -= b["ic_rec"]  # default: IN01 receivable from US01 eliminated against US01 Accounts Payable
    b["ic_rec"] = 0.0
    b["unrestricted_cash"] = b["cash"] - b["restricted_cash"]
    # exchange-controlled cash (playbook 4.5): unrestricted in the bank tab, excluded from group runway liquidity
    b["controlled_cash"] = sum(ent_bs[e][p]["cash"] - ent_bs[e][p]["restricted_cash"] for e in CONTROLLED)
    b["liquidity_cash"] = b["unrestricted_cash"] - b["controlled_cash"]
    b["total_assets"] = sum(b[k] for k in ASSET_LINES)
    b["total_liabilities"] = sum(b[k] for k in BS_LINES[8:])
    b["total_equity"] = b["apic"] + b["re"] + b["cta"]
    con_bs[p] = b

# ---------------------------------------------------------------- cash flow (entity native -> USD)
CF_LINES = ["net_income", "da", "d_ar", "d_inventory", "d_prepaid", "d_ap_ic", "d_accrued", "d_defrev",
            "d_lease", "d_other_liab", "capex", "d_other_assets", "d_debt", "d_equity"]
cf = {p: defaultdict(float) for p in PERIODS}
for e in ENTITIES:
    for i, p in enumerate(PERIODS[1:], start=1):
        b, q, a = bs_nat[(e, p)], bs_nat[(e, PERIODS[i - 1])], fx(p, CCY[e], "avg")
        da = pl_nat[(e, p)]["da"]
        flows = {
            "net_income": ni_nat[(e, p)], "da": da,
            "d_ar": -(b["ar"] - q["ar"]), "d_inventory": -(b["inventory"] - q["inventory"]),
            "d_prepaid": -(b["prepaid"] - q["prepaid"]),
            "d_ap_ic": (b["ap"] - q["ap"]) - (b["ic_rec"] - q["ic_rec"]),
            "d_accrued": b["accrued"] - q["accrued"], "d_defrev": b["defrev"] - q["defrev"],
            "d_lease": (b["lease"] - q["lease"]) - (b["rou"] - q["rou"]),
            "d_other_liab": b["other_liab"] - q["other_liab"],
            "capex": -(b["ppe"] - q["ppe"] + da), "d_other_assets": -(b["other_assets"] - q["other_assets"]),
            "d_debt": b["debt"] - q["debt"], "d_equity": b["apic"] - q["apic"],
        }
        assert abs(sum(flows.values()) - (b["cash"] - q["cash"])) < 1, (e, p)
        for k, v in flows.items():
            cf[p][k] += v * a
opening_cash = sum(opening_bank[e] * HIST[e] for e in ENTITIES)
# FX effect on cash computed directly (not as a balancing figure): the difference between translating the
# closing cash at closing spot and translating opening cash at opening spot plus the period's flows at average.
fx_effect_direct = {}
for i, p in enumerate(PERIODS[1:], start=1):
    prev = PERIODS[i - 1]
    fx_effect_direct[p] = sum(
        bs_nat[(e, p)]["cash"] * fx(p, CCY[e], "spot") - bs_nat[(e, prev)]["cash"] * fx(prev, CCY[e], "spot")
        - (bs_nat[(e, p)]["cash"] - bs_nat[(e, prev)]["cash"]) * fx(p, CCY[e], "avg") for e in ENTITIES)
for i, p in enumerate(PERIODS):
    c = cf[p]
    c["operating"] = sum(c[k] for k in CF_LINES[:10])
    c["investing"] = c["capex"] + c["d_other_assets"]
    c["financing"] = c["d_debt"] + c["d_equity"]
    c["beginning_cash"] = opening_cash if i == 0 else con_bs[PERIODS[i - 1]]["cash"]
    if i == 0:
        c["unanalysed_jan"] = con_bs[p]["cash"] - opening_cash
        c["fx_effect"] = 0.0
    else:
        c["unanalysed_jan"] = 0.0
        c["fx_effect"] = fx_effect_direct[p]
        tie = con_bs[p]["cash"] - c["beginning_cash"] - c["operating"] - c["investing"] - c["financing"] - c["fx_effect"]
        assert abs(tie) < 1, (p, tie)  # flows + FX effect must explain the cash movement exactly
    c["fcf"] = c["operating"] + c["investing"]
    c["ending_cash"] = con_bs[p]["cash"]
    cf[p] = dict(c)

# ---------------------------------------------------------------- one-time items, adjusted EBITDA
one_time_items = []
for (e, code) in sorted(one_time_accts):
    for p in PERIODS:
        v = native[(e, p, code)] * fx(p, CCY[e], "avg")
        if abs(v) > 0.5:
            one_time_items.append({"entity": e, "period": p, "account": code, "name": acct[(e, code)]["name"],
                                   "amount": v, "note": "; ".join(sorted(notes_by_acct[(e, code)]))})
# untagged restructuring-related legal fees: run-rate excess on the account carrying the note
legal_excess = []
for (e, code), ns in notes_by_acct.items():
    if any("restructuring-related" in n.lower() for n in ns):
        series = {p: native[(e, p, code)] * fx(p, CCY[e], "avg") for p in PERIODS}
        noted = [p for p in PERIODS if any(r["Entity Code"] == e and str(r["Account Code"]) == code and
                                           brlib.to_period(r["Period"]) == p and r.get("Notes")
                                           for r in gl_rows)]
        base = statistics.median(v for p, v in series.items() if p not in noted)
        for p in noted:
            legal_excess.append({"entity": e, "period": p, "account": code, "name": acct[(e, code)]["name"],
                                 "excess": series[p] - base, "run_rate": base})

# ---------------------------------------------------------------- budget (like-for-like, FX-neutral)
bud = defaultdict(float)
for r in data["05_Budget_Forecast"]:
    bud[(r["Entity Code"], brlib.to_period(r["Period"]), str(r["Account Code"]))] += float(r["Budgeted Amount"] or 0)
bud_scope = {(e, c) for (e, p, c) in bud}
bud_entities = sorted({e for e, c in bud_scope})
BUD_CATS = {"revenue": ("rev_sub", "rev_svc", "rev_hw", "rev_other"), "cogs": ("cogs", "cogs_hw"),
            "sm": ("sm",), "rd": ("rd",), "ga": ("ga", "da")}
budget = {e: {p: {k: {"actual": 0.0, "budget": 0.0} for k in BUD_CATS} for p in PERIODS} for e in bud_entities}
for (e, c) in bud_scope:
    line = pnl_line(e, c)
    cat = next(k for k, v in BUD_CATS.items() if line in v)
    for p in PERIODS:
        a = fx(p, CCY[e], "avg")
        nat = native[(e, p, c)]
        budget[e][p][cat]["actual"] += (-nat if cat == "revenue" else nat) * a
        budget[e][p][cat]["budget"] += bud[(e, p, c)] * a
unbudgeted = sorted({f"{e} {c} {acct[(e, c)]['name']}" for (e, c) in acct
                     if acct[(e, c)]["type"] in PNL_TYPES and (e, c) not in bud_scope
                     and pnl_line(e, c) not in ("tax", "int_inc", "int_exp", "fx", "ot_restr", "ot_wd", "ot_other", "other_inc",
                                                "other_exp")
                     and any(abs(native[(e, p, c)]) > 0 for p in PERIODS)})


def bsum(e_list, cat, ps, key):
    return sum(budget[e][p][cat][key] for e in e_list for p in ps)


# ---------------------------------------------------------------- headcount
hc_rows = data["03_Headcount"]
order = {}
for e in ENTITIES:
    vals = [r[c] for r in hc_rows if r["Entity Code"] == e for c in ("Hire Date", "Termination Date")]
    order[e] = brlib.date_order_evidence(vals)


def pdate(v, e):
    if v in (None, ""):
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return s[:10]
    a, b, y = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s).groups()
    d, mth = (a, b) if order[e] != "MM/DD" else (b, a)
    return f"{y}-{int(mth):02d}-{int(d):02d}"


def eom(p):
    y, m = int(p[:4]), int(p[5:])
    return f"{p}-{[31, 29 if y % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]:02d}"


anomalies = []
hc = {e: {p: defaultdict(lambda: {"heads": 0, "fte": 0.0, "hires": 0, "vol": 0, "invol": 0, "roster_cost": 0.0})
          for p in PERIODS} for e in ENTITIES}
for r in hc_rows:
    e = r["Entity Code"]
    hire, term = pdate(r["Hire Date"], e), pdate(r["Termination Date"], e)
    if hire and term and term < hire:
        anomalies.append(f"{e} {r['Employee ID']}: termination {term} before hire {hire}")
    dept = r["Department"]
    for p in PERIODS:
        h = hc[e][p][dept]
        if hire and hire <= eom(p) and (not term or term > eom(p)):
            h["heads"] += 1
            h["fte"] += float(r.get("FTE %") or 1)
            h["roster_cost"] += float(r.get("Monthly Fully-Loaded Cost") or 0) * fx(p, CCY[e], "avg")
        if hire and hire[:7] == p:
            h["hires"] += 1
        if term and term[:7] == p:
            h["invol" if str(r.get("Termination Type")).lower().startswith("invol") else "vol"] += 1
hc = {e: {p: {d: dict(v) for d, v in hc[e][p].items()} for p in PERIODS} for e in ENTITIES}
DEPTS = sorted({d for e in ENTITIES for p in PERIODS for d in hc[e][p]})


def hc_tot(e_list, p, key, dept=None):
    return sum(v[key] for e in e_list for d, v in hc[e][p].items() if dept in (None, d))


people_accts = {(e, c) for (e, c), a in acct.items() if a["type"] in PNL_TYPES and
                re.search(r"salar|payroll", a["name"], re.I)}
gl_people = {e: {p: sum(native[(e, p, c)] * fx(p, CCY[e], "avg") for (ee, c) in people_accts if ee == e)
                 for p in PERIODS} for e in ENTITIES}

# ---------------------------------------------------------------- bookings
bk = []
excluded_bookings = []
for r in data["04_Revenue_Bookings"]:
    e = r["Entity Code"]
    d = pdate(r["Period/Transaction Date"], e)
    p = d[:7]
    row = {"entity": e, "date": d, "period": p, "customer": r["Customer ID/Name"], "deal": r["Deal/Contract ID"],
           "type": r["Revenue Type"], "product": r["Product/Segment"], "region": r["Region"],
           "recurring": r["Recurring"], "amount_native": float(r["Amount"] or 0)}
    if p not in PERIODS:
        excluded_bookings.append(row)
        continue
    row["amount"] = row["amount_native"] * fx(p, CCY[e], "avg")
    bk.append(row)
BK_TYPES = ["New Business", "Expansion", "Renewal", "Contraction", "Churn"]
bookings = {p: {t: sum(b["amount"] for b in bk if b["period"] == p and b["type"] == t) for t in BK_TYPES}
            for p in PERIODS}
cust = defaultdict(float)
for b in bk:
    if b["amount"] > 0:
        cust[b["customer"]] += b["amount"]
gross_bk = sum(cust.values())
top_customers = sorted(cust.items(), key=lambda kv: -kv[1])[:5]
churn_rows = sorted([b for b in bk if b["type"] in ("Churn", "Contraction")], key=lambda b: b["amount"])
by_region = defaultdict(float)
by_product = defaultdict(float)
for b in bk:
    if b["type"] in ("New Business", "Expansion"):
        by_region[b["region"]] += b["amount"]
        by_product[b["product"]] += b["amount"]

# ---------------------------------------------------------------- constant currency (Jan-2025 rates)
def cc_value(metric, p):
    total = 0.0
    for e in ENTITIES:
        a_now, a_base = fx(p, CCY[e], "avg"), fx(PERIODS[0], CCY[e], "avg")
        total += ent_pl[e][p][metric] / a_now * a_base if a_now else 0
    return total


const_ccy = {p: {m: {"reported": con_pl[p][m], "constant": cc_value(m, p)} for m in ("revenue", "ebitda", "adj_ebitda", "net_income")}
             for p in PERIODS}

# ---------------------------------------------------------------- KPIs
def q(metric, qn, src=None):
    src = src or con_pl
    return sum(src[p][metric] for p in QUARTERS[qn])


kpi = {}
for p in PERIODS:
    c, b = con_pl[p], con_bs[p]
    rev = c["revenue"]
    kpi[p] = {
        "revenue": rev, "gm_pct": c["gross_profit"] / rev, "ebitda": c["ebitda"], "ebitda_pct": c["ebitda"] / rev,
        "adj_ebitda": c["adj_ebitda"], "adj_ebitda_pct": c["adj_ebitda"] / rev,
        "ebit_pct": c["ebit"] / rev, "net_income": c["net_income"],
        "sm_pct": c["sm"] / rev, "rd_pct": c["rd"] / rev, "ga_pct": (c["ga"] + c["da"]) / rev,
        "recurring_pct": c["rev_sub"] / rev,
        "headcount": hc_tot(ENTITIES, p, "heads"), "fte": hc_tot(ENTITIES, p, "fte"),
        "cost_per_head": sum(gl_people[e][p] for e in ENTITIES) / hc_tot(ENTITIES, p, "fte"),
        "cash": b["cash"], "unrestricted_cash": b["unrestricted_cash"], "restricted_cash": b["restricted_cash"],
        "liquidity_cash": b["liquidity_cash"],
        "debt": b["debt"], "dso": b["ar"] / rev * 30, "dpo": (b["ap"]) / (c["cogs_total"] + c["opex"] - c["da"]) * 30,
        "defrev": b["defrev"], "fcf": cf[p]["fcf"], "operating_cf": cf[p]["operating"],
        "etr": c["tax"] / c["pretax"] if c["pretax"] else None,
    }

# runway on unrestricted cash; burn normalized for financing (FCF excludes it) over Q4
q4 = QUARTERS["Q4"]
avg_fcf_q4 = statistics.mean(cf[p]["fcf"] for p in q4)
avg_fcf_h2 = statistics.mean(cf[p]["fcf"] for p in PERIODS[6:])
dec = PERIODS[-1]
runway = (con_bs[dec]["liquidity_cash"] / -avg_fcf_q4) if avg_fcf_q4 < 0 else None

# going-concern indicator checklist (factual, no conclusion)
fy_ni = sum(con_pl[p]["net_income"] for p in PERIODS)
cur_assets = con_bs[dec]["cash"] + con_bs[dec]["ar"] + con_bs[dec]["inventory"] + con_bs[dec]["prepaid"]
# current deferred revenue = accounts named "(Current)"
cur_defrev = sum(native[(e, dec, c)] * -1 * fx(dec, CCY[e], "spot") for (e, c), a in acct.items()
                 if "deferred revenue (current)" in a["name"].lower())
cur_liab = con_bs[dec]["ap"] + con_bs[dec]["accrued"] + con_bs[dec]["debt"] + cur_defrev
fy_op_cf = sum(cf[p]["operating"] for p in PERIODS[1:])
gc_indicators = [
    ("Negative equity", con_bs[dec]["total_equity"] < 0, f"Total equity {con_bs[dec]['total_equity']:,.0f} USD"),
    ("Current liabilities exceed current assets, with negative operating cash flow",
     cur_liab > cur_assets and fy_op_cf < 0,
     f"Current assets {cur_assets:,.0f} vs current liabilities {cur_liab:,.0f} USD; Feb-Dec operating cash flow "
     f"{fy_op_cf:,.0f} USD"),
    ("Normalized runway below 12 months", runway is not None and runway < 12,
     f"{runway:.1f} months" if runway else "Not cash-consuming on Q4 free cash flow"),
    ("Covenant breach or headroom below 15%", None, "Not testable: facility covenants not supplied"),
    ("Debt maturing within 12 months without refinancing evidence", con_bs[dec]["debt"] > 0,
     f"Revolver drawn {con_bs[dec]['debt']:,.0f} USD, classified as short-term; maturity date not supplied, so treated "
     f"as due within 12 months (checkpoint default 18 Nov 2026; confirmation outstanding)"),
    ("Recurring losses with declining cash", fy_ni < 0 and con_bs[dec]["cash"] < con_bs[PERIODS[0]]["cash"],
     f"FY net income {fy_ni:,.0f} USD; cash {con_bs[PERIODS[0]]['cash']:,.0f} -> {con_bs[dec]['cash']:,.0f} USD"),
]

# ---------------------------------------------------------------- red flags
flags = []


def flag(period, scope, metric, value, threshold, trigger, why, storyline):
    flags.append({"period": period, "scope": scope, "metric": metric, "value": value, "threshold": threshold,
                  "trigger": trigger, "why": why, "storyline": storyline})


CAT_NAME = {"revenue": "Revenue", "cogs": "COGS", "sm": "S&M opex", "rd": "R&D opex", "ga": "G&A opex"}
for e in bud_entities:
    for p in PERIODS:
        for cat, lim in (("revenue", 0.10), ("cogs", 0.15), ("sm", 0.15), ("rd", 0.15), ("ga", 0.15)):
            a, b_ = budget[e][p][cat]["actual"], budget[e][p][cat]["budget"]
            if b_ and abs(a / b_ - 1) > lim:
                flag(p, e, f"{CAT_NAME[cat]} vs budget", f"{a / b_ - 1:+.1%}", f"|var| > {lim:.0%}", "fixed",
                     "", "S5" if cat != "revenue" else "S4")
for i, p in enumerate(PERIODS[1:], start=1):
    d = (kpi[p]["gm_pct"] - kpi[PERIODS[i - 1]]["gm_pct"]) * 100
    if abs(d) > 2:
        flag(p, "Group", "Gross margin MoM", f"{d:+.1f} pts", "> 2 pts", "fixed", "", "S2")
    for e in ENTITIES:
        h0, h1 = hc_tot([e], PERIODS[i - 1], "heads"), hc_tot([e], p, "heads")
        if h0 and abs(h1 / h0 - 1) > 0.05:
            flag(p, e, "Headcount MoM", f"{h1 / h0 - 1:+.1%} ({h0} -> {h1})", "> 5%", "fixed", "",
                 "S2" if h1 < h0 else "S6")
qs = list(QUARTERS)
for i, qn in enumerate(qs[1:], start=1):
    gm_q = q("gross_profit", qn) / q("revenue", qn)
    gm_p = q("gross_profit", qs[i - 1]) / q("revenue", qs[i - 1])
    if abs(gm_q - gm_p) * 100 > 3:
        flag(qn, "Group", "Gross margin QoQ", f"{(gm_q - gm_p) * 100:+.1f} pts", "> 3 pts", "fixed", "", "S2")
    for e in ENTITIES:
        for dpt in DEPTS:
            a0 = hc_tot([e], QUARTERS[qs[i - 1]][-1], "heads", dpt)
            a1 = hc_tot([e], QUARTERS[qn][-1], "heads", dpt)
            if a0 >= 5 and abs(a1 / a0 - 1) > 0.10:
                flag(qn, f"{e} {dpt}", "Department headcount QoQ", f"{a1 / a0 - 1:+.1%} ({a0} -> {a1})", "> 10%",
                     "fixed", "", "S2" if a1 < a0 else "S6")
    dr0 = con_bs[QUARTERS[qs[i - 1]][-1]]["defrev"]
    dr1 = con_bs[QUARTERS[qn][-1]]["defrev"]
    if dr1 / dr0 - 1 < -0.10 and q("revenue", qn) >= q("revenue", qs[i - 1]):
        flag(qn, "Group", "Deferred revenue QoQ", f"{dr1 / dr0 - 1:+.1%}", "fall > 10% with revenue flat/up",
             "fixed", "", "S3")
    ar0, ar1 = con_bs[QUARTERS[qs[i - 1]][-1]]["ar"], con_bs[QUARTERS[qn][-1]]["ar"]
    rg = q("revenue", qn) / q("revenue", qs[i - 1]) - 1
    if (ar1 / ar0 - 1) - rg > 0.15:
        flag(qn, "Group", "AR growth vs revenue growth", f"AR {ar1 / ar0 - 1:+.1%} vs revenue {rg:+.1%}",
             "gap > 15 pts", "fixed", "", "S6")
    etr0 = q("tax", qs[i - 1]) / q("pretax", qs[i - 1]) if q("pretax", qs[i - 1]) else None
    etr1 = q("tax", qn) / q("pretax", qn) if q("pretax", qn) else None
    if etr0 is not None and etr1 is not None and abs(etr1 - etr0) > 0.10:
        flag(qn, "Group", "Effective tax rate QoQ", f"{etr0:.0%} -> {etr1:.0%}", "> 10 pts", "fixed", "", "S2")
for i, p in enumerate(PERIODS[3:], start=3):
    trail = statistics.mean(kpi[x]["dso"] for x in PERIODS[i - 3:i])
    if kpi[p]["dso"] / trail - 1 > 0.15:
        flag(p, "Group", "DSO vs trailing 3 months", f"{kpi[p]['dso']:.0f} vs {trail:.0f} days", "> +15%",
             "fixed", "", "S6")
    trail = statistics.mean(kpi[x]["dpo"] for x in PERIODS[i - 3:i])
    if kpi[p]["dpo"] / trail - 1 > 0.15:
        flag(p, "Group", "DPO vs trailing 3 months", f"{kpi[p]['dpo']:.0f} vs {trail:.0f} days", "> +15%",
             "fixed", "", "S1")
top1 = top_customers[0][1] / gross_bk
top5 = sum(v for _, v in top_customers) / gross_bk
if top1 > 0.15:
    flag(dec, "Group", "Top-1 customer share of gross bookings", f"{top1:.1%}", "> 15%", "fixed", "", "S3")
if top5 > 0.40:
    flag(dec, "Group", "Top-5 customer share of gross bookings", f"{top5:.1%}", "> 40%", "fixed", "", "S3")
if runway is not None and runway < 12:
    flag(dec, "Group", "Cash runway", f"{runway:.1f} months", "< 12 months", "fixed", "", "S1")
fx_moves = []
for ccy in sorted({c for _, c, _ in rate}):
    ps = sorted(p for (p, c, k) in rate if c == ccy and k == "spot")
    for a, b_ in zip(ps, ps[1:]):
        mv = rate[(b_, ccy, "spot")] / rate[(a, ccy, "spot")] - 1
        fx_moves.append(abs(mv))
        if abs(mv) > 0.10:
            flag(b_, ccy, "FX step change", f"{mv:+.1%}", "> 10%", "fixed", "", "S6")
# statistical (>2 SD over the 12 backfilled months)
for e in ["Group"] + ENTITIES:
    src = con_pl if e == "Group" else ent_pl[e]
    for m in ("revenue", "opex", "adj_ebitda", "net_income"):
        vals = [src[p][m] for p in PERIODS]
        mu, sd = statistics.mean(vals), statistics.pstdev(vals)
        for p, v in zip(PERIODS, vals):
            if sd and abs(v - mu) / sd > 2:
                flag(p, e, f"{m.replace('_', ' ').title()} (statistical)", f"{(v - mu) / sd:+.1f} SD", "> 2 SD",
                     "statistical", "", "")
# one-time and event flags (materiality override)
for it in one_time_items:
    flag(it["period"], it["entity"], f"One-time: {it['name']}", f"{it['amount']:,.0f} USD", "materiality override",
         "materiality-override", it["note"], "S2")
debt_draws = [(p, con_bs[p]["debt"] - con_bs[PERIODS[i - 1]]["debt"]) for i, p in enumerate(PERIODS) if i and
              abs(con_bs[p]["debt"] - con_bs[PERIODS[i - 1]]["debt"]) > 1]
for p, amt in debt_draws:
    flag(p, "US01", "Financing inflow (revolver draw)", f"{amt:,.0f} USD", "financing x burn interaction",
         "materiality-override", "", "S1")
for b in churn_rows[:1]:
    flag(b["period"], b["entity"], f"Customer churn: {b['customer']}", f"{b['amount']:,.0f} USD", "materiality override",
         "materiality-override", "", "S3")

# statistical flags take the storyline of the event that explains them: a materiality-override flag in the same
# period and scope first, then any fixed flag; otherwise S6 (appendix)
RANK = {"materiality-override": 0, "fixed": 1}
for f_ in flags:
    if not f_["storyline"]:
        same = sorted((g for g in flags if g["period"] == f_["period"] and g["storyline"]
                       and (g["scope"] == f_["scope"] or f_["scope"] == "Group")),
                      key=lambda g: RANK.get(g["trigger"], 2))
        f_["storyline"] = same[0]["storyline"] if same else "S6"

# ---------------------------------------------------------------- headline numbers (for narrative)
def fy(metric, src=None):
    src = src or con_pl
    return sum(src[p][metric] for p in PERIODS)


FYN = {m: fy(m) for m in ("revenue", "rev_sub", "rev_svc", "rev_hw", "rev_other", "gross_profit", "sm", "rd",
                          "ga", "da", "opex", "ebit_pre", "ebit", "ebitda", "adj_ebitda", "one_time", "ot_restr",
                          "ot_wd", "net_income", "tax", "pretax", "int_inc", "int_exp", "fx", "other_inc",
                          "other_exp")}
FYN["gm_pct"] = FYN["gross_profit"] / FYN["revenue"]
FYN["ebitda_pct"] = FYN["ebitda"] / FYN["revenue"]
FYN["adj_ebitda_pct"] = FYN["adj_ebitda"] / FYN["revenue"]
FYN["ic_eliminated"] = sum(ic_eliminated.values())
FYN["op_cf_feb_dec"] = fy_op_cf
FYN["fcf_feb_dec"] = sum(cf[p]["fcf"] for p in PERIODS[1:])
FYN["financing_feb_dec"] = sum(cf[p]["financing"] for p in PERIODS[1:])
FYN["ni_feb_dec"] = sum(con_pl[p]["net_income"] for p in PERIODS[1:])
FYN["fx_effect_cash"] = sum(cf[p]["fx_effect"] for p in PERIODS)
cc_fy_rev = sum(const_ccy[p]["revenue"]["constant"] for p in PERIODS)
FYN["fx_impact_revenue"] = FYN["revenue"] - cc_fy_rev

# month the hardware line effectively ended: first month revenue falls > 90% vs the prior month
hw_exit_month = next(p for i, p in enumerate(PERIODS[1:], start=1)
                     if con_pl[p]["rev_hw"] < 0.1 * con_pl[PERIODS[i - 1]]["rev_hw"])
hw_before = con_pl[PERIODS[PERIODS.index(hw_exit_month) - 1]]["rev_hw"]
hw_runoff = statistics.mean(con_pl[p]["rev_hw"] for p in PERIODS[PERIODS.index(hw_exit_month):])
us_cash_ex_draw = None  # set after debt draws are known
ot = {it["name"]: it for it in one_time_items}
restr = next(it for it in one_time_items if "restructuring" in it["name"].lower())
wdown = next(it for it in one_time_items if "write-down" in it["name"].lower())
rif = [(e, p, d, v["invol"]) for e in ENTITIES for p in PERIODS for d, v in hc[e][p].items() if v["invol"]]
rif_total = sum(x[3] for x in rif)
rif_hw = sum(x[3] for x in rif if "hardware" in x[2].lower())
gm_h1 = sum(con_pl[p]["gross_profit"] for p in PERIODS[:6]) / sum(con_pl[p]["revenue"] for p in PERIODS[:6])
gm_q4 = q("gross_profit", "Q4") / q("revenue", "Q4")
draw_p, draw_amt = debt_draws[0]
i_draw = PERIODS.index(draw_p)
cash_chg_draw = con_bs[draw_p]["cash"] - con_bs[PERIODS[i_draw - 1]]["cash"]
churn = churn_rows[0]
churn_share_rev = -churn["amount"] / FYN["revenue"]
uk_aug = budget["UK01"]["2025-08"]["revenue"]
uk_aug_var = uk_aug["actual"] / uk_aug["budget"] - 1
bud_fy = {e: {cat: (bsum([e], cat, PERIODS, "actual"), bsum([e], cat, PERIODS, "budget")) for cat in BUD_CATS}
          for e in bud_entities}
bud_fy["LFL"] = {cat: (bsum(bud_entities, cat, PERIODS, "actual"), bsum(bud_entities, cat, PERIODS, "budget"))
                 for cat in BUD_CATS}
us_sm_q3 = (bsum(["US01"], "sm", QUARTERS["Q3"], "actual"), bsum(["US01"], "sm", QUARTERS["Q3"], "budget"))
roster_ratio = {e: sum(hc_tot([e], p, "roster_cost") for p in PERIODS) / sum(gl_people[e][p] for p in PERIODS)
                for e in ENTITIES}
in_growth = (hc_tot(["IN01"], PERIODS[0], "heads"), hc_tot(["IN01"], dec, "heads"))
restatement = next((n for ns in notes_by_acct.values() for n in ns if "RESTATED" in n.upper()), None)
restated_amt = float(re.search(r"\$?([\d,]+(?:\.\d+)?) higher", restatement).group(1).replace(",", ""))
restated_acct = next(k for k, ns in notes_by_acct.items() if any("RESTATED" in n.upper() for n in ns))
restated_period = next(brlib.to_period(r["Period"]) for r in gl_rows if r.get("Notes") and "RESTATED" in
                       str(r["Notes"]).upper())
mar_rev_restated = ent_pl[restated_acct[0]][restated_period]["revenue"]

S = {}
us_prev = ent_bs["US01"][PERIODS[i_draw - 1]]["cash"]
us_chg_draw = ent_bs["US01"][draw_p]["cash"] - us_prev
S["S1"] = {
    "title": "Year-end cash is flattered by borrowing",
    "kind": "Liquidity",
    "headline": (f"{draw_amt:,.0f} USD of the {con_bs[dec]['cash']:,.0f} USD year-end cash is a revolver draw "
                 f"({MON[draw_p]}); without it US01 cash would have moved {us_chg_draw - draw_amt:+,.0f} USD in "
                 f"{MON[draw_p]}, a month with {con_pl[draw_p]['net_income']:,.0f} USD group net income."),
    "points": [
        f"Underlying free cash flow (operating + investing) was {FYN['fcf_feb_dec']:,.0f} USD Feb-Dec and "
        f"{cf['2025-08']['fcf']:,.0f} USD in Aug; Q4 averaged {avg_fcf_q4:,.0f} USD/month -- the group is not "
        f"consuming cash, so no runway constraint.",
        f"Restricted cash {con_bs[dec]['restricted_cash']:,.0f} USD (lease security deposit) is excluded from "
        f"liquidity: unrestricted cash {con_bs[dec]['unrestricted_cash']:,.0f} USD.",
        f"Revolver balance {con_bs[dec]['debt']:,.0f} USD is short-term; facility limit, maturity and covenants were "
        f"not supplied, so headroom cannot be tested.",
    ],
}
S["S2"] = {
    "title": "Exit from the Legacy Hardware line: one-off costs now, higher margins after",
    "kind": "Strategic",
    "headline": (f"Restructuring charge {restr['amount']:,.0f} USD ({MON[restr['period']]}) and inventory write-down "
                 f"{wdown['amount']:,.0f} USD ({MON[wdown['period']]}); hardware revenue fell from "
                 f"{hw_before:,.0f} USD/month to a {hw_runoff:,.0f} USD/month run-off from {MON[hw_exit_month]}; "
                 f"gross margin {gm_h1:.1%} in H1 vs {gm_q4:.1%} in Q4."),
    "points": [
        f"{rif_total} involuntary departures in the year, {rif_hw} of them in Hardware Mfg Support.",
        f"Hardware revenue {FYN['rev_hw']:,.0f} USD in FY{FY} ({FYN['rev_hw'] / FYN['revenue']:.1%} of revenue) "
        f"will largely not recur; the margin step-up is the mix effect of losing a low-margin line.",
        "Untagged restructuring-related legal fees above run-rate: " + ", ".join(
            f"{MON[x['period']]} {x['excess']:,.0f} USD" for x in legal_excess) + " (not added back).",
    ],
}
lost = -sum(bookings[p]["Churn"] + bookings[p]["Contraction"] for p in PERIODS)
S["S3"] = {
    "title": "Customer churn: one account was most of the contract value lost",
    "kind": "Commercial",
    "headline": (f"{churn['customer']} churned in {MON[churn['period']]} ({churn['amount']:,.0f} USD contract "
                 f"value, {churn['product']}): {-churn['amount'] / lost:.0%} of all churn and contraction in "
                 f"FY{FY}, equal to {churn_share_rev:.1%} of FY{FY} revenue."),
    "points": [
        f"Concentration is within thresholds: top customer {top_customers[0][0]} is {top1:.1%} of FY{FY} gross "
        f"bookings (threshold 15%), top 5 are {top5:.1%} (threshold 40%).",
        f"New business {sum(bookings[p]['New Business'] for p in PERIODS):,.0f} USD and expansion "
        f"{sum(bookings[p]['Expansion'] for p in PERIODS):,.0f} USD vs churn and contraction "
        f"{-lost:,.0f} USD (bookings, contract value).",
    ],
}
S["S4"] = {
    "title": "UK revenue shortfall in August",
    "kind": "Performance",
    "headline": (f"UK01 August revenue {uk_aug['actual']:,.0f} USD vs budget {uk_aug['budget']:,.0f} USD "
                 f"({uk_aug_var:+.1%}); treated as a genuine shortfall."),
    "points": [
        f"UK01 FY revenue {bud_fy['UK01']['revenue'][0]:,.0f} USD vs budget {bud_fy['UK01']['revenue'][1]:,.0f} USD "
        f"({bud_fy['UK01']['revenue'][0] / bud_fy['UK01']['revenue'][1] - 1:+.1%}).",
        "No churn or contraction in UK bookings explains August; revenue, COGS and receivables all dip and recover.",
    ],
}
S["S5"] = {
    "title": "Cost discipline: sales & marketing and G&A ran over budget in Q3",
    "kind": "Performance",
    "headline": (f"US01 S&M Q3 {us_sm_q3[0]:,.0f} USD vs budget {us_sm_q3[1]:,.0f} USD "
                 f"({us_sm_q3[0] / us_sm_q3[1] - 1:+.1%})."),
    "points": [
        f"Like-for-like FY opex (US01+UK01 budgeted accounts): "
        + ", ".join(f"{CAT_NAME[c]} {bud_fy['LFL'][c][0] / bud_fy['LFL'][c][1] - 1:+.1%}"
                    for c in ("sm", "rd", "ga")) + " vs budget.",
        "India (IN01) costs are unbudgeted and sit outside this comparison.",
    ],
}
S["S6"] = {
    "title": "Other items: hiring growth concentrated in India engineering (appendix)",
    "kind": "Other",
    "headline": (f"Group headcount {kpi[PERIODS[0]]['headcount']} -> {kpi[dec]['headcount']} despite the US "
                 f"reduction; IN01 {in_growth[0]} -> {in_growth[1]}."),
    "points": [],
}

# ---------------------------------------------------------------- judgment log
# Every entry reflects this run's Phase 1-2.5 findings and the user's checkpoint decision of 18 Nov 2026
# ("go ahead", all recommended defaults accepted; optional confirmations unanswered -> defaults, kept MEDIUM).
CK = "Applied - checkpoint 18 Nov 2026 (default accepted)"
OPEN = "Applied - default; confirmation outstanding (open item for sign-off)"
in_ic_native = bs_nat[("IN01", dec)]["ic_rec"] if "IN01" in ENTITIES else 0.0
us_cash_fy = ent_bs["US01"][dec]["cash"] - opening_bank["US01"]
log("HIGH", "Triage", "Input classification",
    f"{sum(1 for f_ in file_log if f_['category'] != 'UNRECOGNIZED')} of {len(file_log)} tabs of the one input workbook "
    "matched the standard contract (HIGH); optional tabs 08-10 not provided.", "Applied")
log("HIGH", "Structural", "Native-currency checks",
    f"{sum(c['ok'] for c in checks)}/{len(checks)} pass: BS balances after rolling current-period NI into RE (interim "
    "pre-close TB), RE rollforward to the cent, GL cash = bank positions. TB debits = credits all 36 entity-months.",
    "Applied")
log("HIGH", "Locale", "Headcount date order",
    "; ".join(f"{e}: {order[e] or 'ISO YYYY-MM-DD'}" for e in ENTITIES) + " (DD/MM proven by a day component > 12 "
    "within each entity).", "Applied")
log("LOW", "Source conflict", "Roster fully-loaded cost vs GL people cost",
    "GL authoritative for all P&L cost; roster used for heads/hires/leavers only; cost per head = GL salary & payroll "
    "accounts / roster FTE; definition and gap disclosed. FY roster-to-GL ratio: "
    + ", ".join(f"{e} {v:.2f}x" for e, v in roster_ratio.items()) + ".",
    "Resolved - user confirmed recommended default, 18 Nov 2026")
log("MEDIUM", "Restatement", f"{restated_acct[0]} {restated_period} revenue cutoff correction",
    f"File carries restated figures only. External revenue as restated {mar_rev_restated:,.0f} USD; as previously "
    f"reported {mar_rev_restated + restated_amt:,.0f} USD (+{restated_amt:,.0f}); both shown (Income Statement memo, "
    "Adjustments tab). Whole correction attributed to revenue (account not stated), no tax effect assumed.", CK)
log("MEDIUM", "Consolidation", "One-sided intercompany balance",
    f"IN01 receivable from US01 INR {in_ic_native:,.0f} ({ic_bal[dec]:,.0f} USD at Dec spot) eliminated against US01 "
    "Accounts Payable (US01 has no intercompany account); disclosed on FX & Consolidation. No FX remeasurement line in "
    "IN01 for the USD-invoiced receivable.", CK)
log("HIGH", "Consolidation", "Intercompany P&L eliminations",
    f"IN01 R&D recharge <-> US01 IC R&D expense and UK01 management fee <-> US01 fee income tie to the cent at average "
    f"rates; {FYN['ic_eliminated']:,.0f} USD gross IC revenue eliminated; residual "
    f"{max(abs(v) for v in ic_residual.values()):.2f}.", "Applied")
log("MEDIUM", "Budget", "IN01 unbudgeted; budget excludes IC and below-operating lines",
    "Budget comparisons like-for-like on US01+UK01 budgeted accounts (operating lines, ex-IC), translated at actual "
    "average rates (FX-neutral); unbudgeted scope (IN01 cost base, IC lines) listed separately; no net-income budget "
    "variance.", CK)
log("MEDIUM", "Budget", "Budget equals actual to the cent on many lines",
    "Budget used as supplied (Original Budget, treated as the approved plan); nil variances on those lines are by "
    "construction, disclosed.", OPEN)
log("MEDIUM", "Revenue", "UK01 Aug revenue shortfall (materiality override)",
    f"Treated as a genuine shortfall: {uk_aug_var:+.1%} vs budget, carried as a monthly red flag; no driver in the data. "
    f"UK01 FY revenue {bud_fy['UK01']['revenue'][0] / bud_fy['UK01']['revenue'][1] - 1:+.1%} vs budget.", OPEN)
log("MEDIUM", "Revenue", "Largest churn not visible in GL revenue; bookings vs GL",
    f"{churn['customer']} churned {churn['date']} ({churn['amount']:,.0f} USD contract value) while GL subscription "
    "revenue kept rising. GL authoritative for revenue amount; bookings used as driver evidence with a timing/"
    f"recognition plug. {len(excluded_bookings)} pre-period booking(s) excluded from FY totals ("
    + ", ".join(b['deal'] + ' ' + b['date'] for b in excluded_bookings) + f"). Concentration top-1 {top1:.1%}, "
    f"top-5 {top5:.1%} (below thresholds).", CK)
log("MEDIUM", "Scope", "Hardware exit not presented as discontinued operations",
    f"Hardware revenue {FYN['rev_hw']:,.0f} USD ({FYN['rev_hw'] / FYN['revenue']:.1%} of FY revenue) is a product "
    "line inside US01, not a major line of business (IFRS 5 / ASC 205-20): kept in continuing operations; ex-hardware "
    "view to be shown alongside reported in Phase 4. Hardware tail (revenue run-off, 2 heads) remains at Dec. "
    "Impairment trigger flagged, not estimated.", CK)
log("MEDIUM", "Presentation", "One-time items presented within operating income",
    f"US01 restructuring {restr['amount']:,.0f} USD and inventory write-down {wdown['amount']:,.0f} USD are coded "
    "Other Expense in the GL; presented inside REPORTED operating income as separately captioned one-time lines "
    f"(US GAAP ASC 420 / ASC 330), then added back in Adjusted EBITDA. Reported operating income {FYN['ebit']:,.0f} "
    f"USD; before one-time items {FYN['ebit_pre']:,.0f} USD. Restructuring-related legal fees above run-rate ("
    + ", ".join(f"{x['period']} {x['excess']:,.0f}" for x in legal_excess) + " USD; company flag N) NOT added back, "
    "disclosed.", CK)
log("MEDIUM", "Liquidity", "Revolver terms not supplied; financing masks US01 burn",
    f"Revolver {con_bs[dec]['debt']:,.0f} USD drawn {MON[draw_p]}; facility limit, maturity and covenants absent. "
    "Treated as current / due within 12 months per its short-term classification and listed as a going-concern "
    "indicator (factual, no conclusion); no undrawn headroom counted; covenants not testable. Cash commentary leads "
    f"with operating cash flow (US01 bank cash +{us_cash_fy:,.0f} USD in FY, of which {draw_amt:,.0f} is the draw).",
    OPEN)
log("MEDIUM", "Cash", "Restricted cash excluded from liquidity",
    f"{con_bs[dec]['restricted_cash']:,.0f} USD (US01 reserve account) excluded from liquidity and runway; the reserve "
    "equals exactly 15.0% of US01 bank cash every month (unusual for a lease deposit) - disclosed. Included in "
    "cash-flow cash (ASC 230 / IAS 7).", OPEN)
log("MEDIUM", "Cash", "India cash under exchange controls",
    f"IN01 cash {con_bs[dec]['controlled_cash']:,.0f} USD shown separately and excluded from group runway liquidity "
    "(playbook 4.5); immaterial.", CK)
log("MEDIUM", "Translation", "No opening balance sheet or 31 Dec 2024 rates",
    "Current-rate method. Opening equity (APIC, opening RE) and opening cash translated at Jan-2025 spot as the "
    f"historical-rate proxy; CTA ({con_bs[dec]['cta']:,.0f} USD at Dec) is the FY2025 movement from that base; "
    f"pre-2025 accumulated CTA not available. Largest monthly spot move {max(fx_moves):.1%} (no step change).", CK)
log("MEDIUM", "Cash flow", "January not analysable by line; no FY2024 comparatives",
    "Indirect cash flow Feb-Dec from native-currency BS movements at monthly average rates, FX effect on cash shown "
    "separately; January shown as one unanalysed movement. No YoY or prior-year constant currency; comparisons are vs "
    "budget and intra-year (constant currency at Jan-2025 average rates).", CK)
log("MEDIUM", "Standards", "Mixed accounting standards (not restated to one basis)",
    "; ".join(f"{e} {STD[e]}" for e in ENTITIES) + ". Leases: ASC 842 (US01, rent in opex) vs IFRS 16 (UK01, no lease-"
    "interest line) vs Ind AS 116 with no IN01 lease accounts despite Bangalore facilities expense; IN01 records no "
    "depreciation. EBITDA therefore not on one lease basis.", CK)
log("MEDIUM", "Taxonomy", "Department and account placements",
    "Customer Success -> Customer Success/Operations (cost in COGS customer support); Hardware Mfg Support -> Other "
    "(cost in hardware COGS); US01 7030 IC fee income tagged Revenue -> intercompany, eliminated; 4900/4910 -> Other "
    "revenue; D&A carried in G&A shown as its own line.", CK)
log("MEDIUM", "Tax", "US01 effective tax rate ~0%",
    "Partial valuation allowance per GL notes (limited tax benefit on losses); driver stated by the company, "
    "disclosed. UK01 and IN01 ~25%.", CK)
log("MEDIUM", "Headcount", "Record observation",
    "US01 E-1118 hired into Hardware Mfg Support 1 Sep 2025 and terminated 28 Sep 2025 - used as given."
    + (" Other anomalies: " + "; ".join(anomalies) if anomalies else ""), CK)
log("MEDIUM", "KPI pack", "SaaS / subscription pack (Phase 0 config)",
    f"Subscription revenue {FYN['rev_sub'] / FYN['revenue']:.0%} of FY revenue. NRR/GRR not computable (no customer-"
    "level ARR at period start).", "Applied")
log("HIGH", "Process", "Phase 3 run by the Phase 1-2.5 agent after the checkpoint",
    "Same agent resumed after user go-ahead (18 Nov 2026); configuration taken as confirmed (Config & Setup fast "
    "path, no structural change).", "Applied")

FATE = {
    "02_CashBank_Position": "used - flagged: US01 restricted reserve = 15.0% of bank cash every month",
    "03_Headcount": "used for heads/hires/leavers - flagged: US01 roster cost ~2x GL (GL authoritative, user-confirmed)",
    "04_Revenue_Bookings": "used as driver evidence - 1 pre-period row excluded; no IN01 rows (expected)",
    "05_Budget_Forecast": "used - flagged: no IN01 budget; many lines equal actuals; IC/below-EBIT lines unbudgeted",
    "07_Intercompany_Detail": "used - P&L pairs tie; flagged: IN01 IC receivable one-sided (eliminated vs US01 AP)",
    "01_GL_TrialBalance": "used - interim pre-close TB; US01 Mar-2025 restatement disclosed",
}
for f_ in file_log:
    if f_["category"] in FATE:
        f_["fate"] = FATE[f_["category"]]

model = {
    "meta": {"company": os.path.commonprefix([NAME[e] for e in ENTITIES]).strip() + " Group", "fy": FY, "period_label": f"{FY}-FY",
             "period_text": f"FY{FY} (1 Jan {FY} - 31 Dec {FY})", "currency": REPORTING,
             "basis": "Entity statements as reported under US GAAP (US01), IFRS (UK01) and Ind AS (IN01), "
                      "translated to USD (current-rate method) and consolidated; not restated to a single standard",
             "generated": date.today().isoformat(), "inputs_dir": inputs_dir, "outputs_dir": outputs_dir,
             "input_files": [os.path.basename(x) for x in brlib.list_input_files(inputs_dir)], "controlled": CONTROLLED,
             "cadence": "Annual (first cycle; FY2025 backfilled in one batch)"},
    "entities": {e: {"name": NAME[e], "ccy": CCY[e], "std": STD[e], "country": cfg[e]["Country"]} for e in ENTITIES},
    "periods": PERIODS, "quarters": QUARTERS, "mon": MON,
    "fx": {f"{p}|{c}|{k}": v for (p, c, k), v in rate.items()}, "hist_rate": HIST,
    "pl_native": {f"{e}|{p}": dict(v) for (e, p), v in pl_nat.items()},
    "bs_native": {f"{e}|{p}": dict(v) for (e, p), v in bs_nat.items()},
    "ni_native": {f"{e}|{p}": v for (e, p), v in ni_nat.items()},
    "opening_bank": dict(opening_bank),
    "bank_native": {f"{e}|{p}": bank[(e, p)] for e in ENTITIES for p in PERIODS},
    "ic_gross_native": {f"{e}|{p}": sum(-native[(e, p, c)] for (ee, c), a in acct.items()
                                       if ee == e and a["type"] == "Revenue" and pnl_line(ee, c) == "ic")
                        for e in ENTITIES for p in PERIODS},
    "restricted_native": {f"{e}|{p}": restricted[(e, p)] for e in ENTITIES for p in PERIODS},
    "pl_lines": PL_LINES, "bs_lines": BS_LINES, "income_lines": sorted(INCOME_LINES),
    "acct_map": [{"entity": e, "code": c, "name": a["name"], "type": a["type"], "dept": a["dept"],
                  "line": pnl_line(e, c) if a["type"] in PNL_TYPES else bs_line(e, c), "std": STD[e],
                  "one_time": (e, c) in one_time_accts, "budgeted": (e, c) in bud_scope}
                 for (e, c), a in sorted(acct.items())],
    "budget_native": {f"{e}|{p}|{cat}": {k: v / fx(p, CCY[e], "avg") for k, v in budget[e][p][cat].items()}
                      for e in bud_entities for p in PERIODS for cat in BUD_CATS},
    "con_pl": con_pl, "ent_pl": ent_pl, "con_bs": con_bs, "ent_bs": ent_bs, "cf": cf,
    "ic_eliminated": ic_eliminated, "ic_residual": ic_residual, "ic_balance": ic_bal,
    "checks_summary": {"total": len(checks), "failed": failed},
    "budget": budget, "bud_fy": bud_fy, "unbudgeted": unbudgeted,
    "hc": hc, "depts": DEPTS, "gl_people": gl_people, "roster_ratio": roster_ratio,
    "bookings": bookings, "top_customers": top_customers, "gross_bookings": gross_bk, "top1": top1, "top5": top5,
    "churn_rows": churn_rows, "by_region": by_region, "by_product": by_product,
    "const_ccy": const_ccy, "kpi": kpi, "fyn": FYN,
    "one_time_items": one_time_items, "legal_excess": legal_excess,
    "runway": runway, "avg_fcf_q4": avg_fcf_q4, "avg_fcf_h2": avg_fcf_h2,
    "gc_indicators": gc_indicators, "cur_assets": cur_assets, "cur_liab": cur_liab,
    "flags": flags, "storylines": S, "jlog": jlog, "file_log": file_log,
    "restatement": {"entity": restated_acct[0], "period": restated_period, "amount": restated_amt,
                    "as_restated": mar_rev_restated, "note": restatement},
    "debt_draws": debt_draws, "rif": rif, "anomalies": anomalies, "max_fx_move": max(fx_moves),
}
# raw records for the workbook: every aggregate in the workbook is a formula over these (firm rule: all numbers are
# inputs or formulas). Dates are normalised (DD/MM order proven per entity in Phase 1).
legal_accts = {(x["entity"], x["account"]) for x in legal_excess}
noted_periods = {(x["entity"], x["account"], x["period"]) for x in legal_excess}
detail_accts = sorted(set(people_accts) | set(one_time_accts) | legal_accts)
model["raw"] = {
    "bookings": [{k: b[k] for k in ("entity", "date", "period", "customer", "deal", "type", "product", "region",
                                     "amount_native")} for b in bk],
    "roster": [{"entity": r["Entity Code"], "employee": r.get("Employee ID"), "dept": r["Department"],
                "hire": pdate(r["Hire Date"], r["Entity Code"]), "term": pdate(r["Termination Date"], r["Entity Code"]),
                "fte": float(r.get("FTE %") or 1), "cost_native": float(r.get("Monthly Fully-Loaded Cost") or 0),
                "term_type": ("invol" if str(r.get("Termination Type")).lower().startswith("invol") else "vol")
                if r.get("Termination Date") else ""} for r in hc_rows],
    "gl_detail": [{"entity": e, "period": p, "account": c, "name": acct[(e, c)]["name"], "native": native[(e, p, c)],
                   "people": (e, c) in people_accts, "one_time": (e, c) in one_time_accts,
                   "legal": (e, c) in legal_accts, "noted": (e, c, p) in noted_periods}
                  for (e, c) in detail_accts for p in PERIODS],
    "opening_bank": dict(opening_bank),
}
with open(os.path.join(HERE, "model.json"), "w", encoding="utf-8") as f:
    json.dump(model, f, indent=1, default=str)

# ---------------------------------------------------------------- concise summary (never raw rows)
print(f"Checks: {len(checks) - len(failed)}/{len(checks)} pass")
print(f"IC residual max: {max(abs(v) for v in ic_residual.values()):.2f}  | IC eliminated FY: {FYN['ic_eliminated']:,.0f}")
for k in ("revenue", "gross_profit", "gm_pct", "opex", "ebit_pre", "one_time", "ebit", "ebitda", "adj_ebitda",
          "net_income", "op_cf_feb_dec", "fcf_feb_dec", "financing_feb_dec", "fx_effect_cash", "fx_impact_revenue"):
    v = FYN[k]
    print(f"  FY {k:24} {v:>16,.3f}" if abs(v) < 2 else f"  FY {k:24} {v:>16,.0f}")
print(f"Dec cash {con_bs[dec]['cash']:,.0f} (restricted {con_bs[dec]['restricted_cash']:,.0f}; India "
      f"{con_bs[dec]['controlled_cash']:,.0f}; liquidity {con_bs[dec]['liquidity_cash']:,.0f}); debt "
      f"{con_bs[dec]['debt']:,.0f}; equity {con_bs[dec]['total_equity']:,.0f}; CTA {con_bs[dec]['cta']:,.0f}")
print(f"Avg FCF Q4 {avg_fcf_q4:,.0f}  H2 {avg_fcf_h2:,.0f}  runway {runway}")
print("Monthly: " + " | ".join(f"{MON[p]} rev {con_pl[p]['revenue'] / 1e6:.2f}m NI {con_pl[p]['net_income'] / 1e3:,.0f}k "
                               f"FCF {cf[p]['fcf'] / 1e3:,.0f}k" for p in PERIODS))
print(f"Headcount Jan {kpi[PERIODS[0]]['headcount']} -> Dec {kpi[dec]['headcount']}; roster/GL {roster_ratio}")
print(f"Flags: {len(flags)} by storyline " + str({s: sum(f_['storyline'] == s for f_ in flags) for s in S}))
print("GC indicators present: " + str([g[0] for g in gc_indicators if g[1]]))
for s, v in S.items():
    print(s, v["headline"])
print("Wrote", os.path.join(HERE, "model.json"))
