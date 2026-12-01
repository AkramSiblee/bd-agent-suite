"""
Phase 3-5 for TEST-BD-Sample-FY2026 / 2026-FY: consolidation of the Kashful Foods Group (BD01 parent factory, BD02
distribution, BD03 EPZ export unit in USD) into the history-workbook model, plus the driver / red-flag analytics and
the Bangladesh statutory checks (WPPF, minimum tax, VAT arrears, advance income tax, LC payables FX) that the workbook,
memo and deck read. Every figure is derived from the one input workbook; every Bangladesh rate comes from
config/bangladesh-tax-tables.json (scripts/qa/tax_tables.py) or config/bd-fx-rules.json, never from memory.

Reads the resolved inputs folder (brlib), applies the Phase 0 configuration (Config & Setup) and the Phase 2.5
checkpoint decisions, and writes model.json next to this script. The workbook, memo, deck and sign-off builders read
only model.json (and the finished workbook), so every figure in every deliverable comes from one place.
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

import datetime as dt
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common_paths import PROJECT  # noqa: E402  (no model.json needed yet)

sys.path.insert(0, os.path.join(PROJECT, "scripts"))
sys.path.insert(0, os.path.join(PROJECT, "scripts", "qa"))
import brlib  # noqa: E402
import tax_tables  # noqa: E402

REPORTING = "BDT"
CHECKPOINT = "Applied - Phase 2.5 go-ahead (recommended default accepted)"
OPEN = "Applied - default; confirmation outstanding (open item for sign-off)"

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
profile, _ = brlib.client_profile(inputs_dir)

cfg = {r["Entity Code"]: r for r in data["00_Company_Config"]}
ENTITIES = list(cfg)
CCY = {e: cfg[e]["Functional Currency"] for e in ENTITIES}
STD = {e: cfg[e]["Accounting Standard"] for e in ENTITIES}
NAME = {e: cfg[e]["Entity Name"] for e in ENTITIES}
COMPANY = re.sub(r"\s+(Ltd|Limited|PLC)\.?$", "", NAME[ENTITIES[0]]) + " Group"   # parent's name: "Kashful Foods Group"
FY_START = int(float(str(next(iter(cfg.values()))["Fiscal Year Start Month"])))

gl_rows = data["01_GL_TrialBalance"]
PERIODS = sorted({brlib.to_period(r["Period"]) for r in gl_rows} - {None})
FY = str(brlib.fiscal_year(PERIODS[-1], FY_START))                       # "2026"
FYL = f"FY{FY}"
QUARTERS = {f"Q{q}": PERIODS[(q - 1) * 3:q * 3] for q in range(1, 5)}      # fiscal quarters: Q1 = Jul-Sep
MON = {p: datetime(int(p[:4]), int(p[5:]), 1).strftime("%b") for p in PERIODS}
LAST, FIRST = PERIODS[-1], PERIODS[0]


def day_text(d):
    return f"{d.day} {d:%b %Y}"


def eom(p):
    y, m_ = int(p[:4]), int(p[5:])
    return f"{p}-{[31, 29 if y % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m_ - 1]:02d}"


END_DATE = date.fromisoformat(eom(LAST))
START_DATE = date(int(FIRST[:4]), int(FIRST[5:]), 1)
INCOME_YEAR = f"{START_DATE.year}-{str(END_DATE.year)[2:]}"                # 2025-26
ASSESSMENT_YEAR = f"{END_DATE.year}-{str(END_DATE.year + 1)[2:]}"         # 2026-27

jlog = []


def log(tier, area, item, treatment, status="Applied"):
    jlog.append({"tier": tier, "area": area, "item": item, "treatment": treatment, "status": status})


# ---------------------------------------------------------------- FX (taka per unit of foreign currency)
rate = {}
fx_source = set()
for r in data["06_FX_Rates"]:
    kind = "spot" if "spot" in str(r["Rate Type"]).lower() else "avg"
    rate[(brlib.to_period(r["Period"]), r["From Currency"], kind)] = float(r["Rate"])
    fx_source.add(str(r.get("Source") or ""))
    assert r["To Currency"] == REPORTING, r


def fx(p, ccy, kind):
    return 1.0 if ccy == REPORTING else rate[(p, ccy, kind)]


HIST = {e: fx(FIRST, CCY[e], "spot") for e in ENTITIES}   # historical-rate proxy (no opening balance sheet supplied)

# ---------------------------------------------------------------- GL -> native lines
acct, one_time_accts = {}, set()
native = defaultdict(float)   # (ent, per, code) -> debit-positive
notes_by = defaultdict(dict)  # (ent, code) -> {period: note}
for r in gl_rows:
    e, p, code = r["Entity Code"], brlib.to_period(r["Period"]), str(r["Account Code"])
    acct[(e, code)] = {"name": r["Account Name"], "type": r["Account Type"], "dept": r.get("Department")}
    native[(e, p, code)] += float(r.get("Debit") or 0) - float(r.get("Credit") or 0)
    if str(r.get("One-Time Item") or "").upper() == "Y":
        one_time_accts.add((e, code))
    if r.get("Notes"):
        notes_by[(e, code)][p] = str(r["Notes"])

PNL_TYPES = {"Revenue", "COGS", "OpEx-S&M", "OpEx-R&D", "OpEx-G&A", "Other Income", "Other Expense"}


def pnl_line(e, code):
    a = acct[(e, code)]
    n, t = a["name"].lower(), a["type"]
    if "intercompany" in n:
        return "ic"
    if (e, code) in one_time_accts:
        return "ot_wd" if "write-down" in n else "ot_vat" if "vat" in n else "ot_other"
    if "depreciation" in n or "amortis" in n:
        return "da"
    if t == "Revenue":
        return "rev_exp" if "export" in n else "rev_dom"
    if t == "COGS":
        return "cogs"
    if t == "OpEx-S&M":
        return "sm"
    if t == "OpEx-R&D":
        return "rd"
    if t == "OpEx-G&A":
        return "ga"
    if "wppf" in n:
        return "wppf"
    if "income tax" in n:
        return "tax"
    if "interest income" in n:
        return "int_inc"
    if "interest" in n or "bank charges" in n:
        return "int_exp"
    if "foreign exchange" in n or re.search(r"\bfx\b", n):
        return "fx"
    return "other_inc" if t == "Other Income" else "other_exp"


INCOME_LINES = {"rev_dom", "rev_exp", "int_inc", "fx", "other_inc"}


def bs_line(e, code):
    n, t = acct[(e, code)]["name"].lower(), acct[(e, code)]["type"]
    if t == "Asset":
        for key, line in (("intercompany", "ic_rec"), ("cash", "cash"), ("receivable", "ar"), ("inventor", "inventory"),
                          ("advance income tax", "ait"), ("advances, deposits", "prepaid"), ("prepa", "prepaid"),
                          ("property", "ppe"), ("vans & equipment", "ppe"), ("equipment", "ppe")):
            if key in n:
                return line
        return "other_assets"
    if t == "Liability":
        for key, line in (("intercompany", "ic_pay"), ("lc payables", "lc"), ("vat", "vat"), ("wppf", "wppf_pay"),
                          ("income tax", "tax_prov"), ("cash credit", "debt_st"), ("overdraft", "debt_st"),
                          ("term loan", "debt_lt"), ("accrued", "accrued"), ("payable", "ap")):
            if key in n:
                return line
        return "other_liab"
    return "apic" if "share capital" in n else "re"


pl_nat = defaultdict(lambda: defaultdict(float))   # (e,p) -> line -> natural-sign native
bs_nat = defaultdict(lambda: defaultdict(float))
ni_nat = defaultdict(float)
for (e, p, code), v in native.items():
    t = acct[(e, code)]["type"]
    if t in PNL_TYPES:
        line = pnl_line(e, code)
        # natural sign (income and expense both positive), except IC which stays signed (income +, expense -) so
        # the two sides net to zero on consolidation
        pl_nat[(e, p)][line] += -v if line in INCOME_LINES or line == "ic" else v
        ni_nat[(e, p)] += -v
    else:
        bs_nat[(e, p)][bs_line(e, code)] += v if t == "Asset" else -v

ASSET_LINES = ["cash", "ar", "ic_rec", "inventory", "ait", "prepaid", "ppe", "other_assets"]
LIAB_LINES = ["ap", "lc", "ic_pay", "accrued", "vat", "tax_prov", "wppf_pay", "debt_st", "debt_lt", "other_liab"]
BS_LINES = ASSET_LINES + LIAB_LINES

# ---------------------------------------------------------------- bank positions (foreign-currency accounts at spot)
bank = defaultdict(float)
restricted = defaultdict(float)
opening_bank = defaultdict(float)
fc_accounts = defaultdict(dict)    # (e, account) -> {period: (ccy, native, translated)}
bank_rows = []
for r in data["02_CashBank_Position"]:
    e, p = r["Entity Code"], brlib.to_period(r["Period"])
    ccy = r["Currency"]
    k = fx(p, ccy, "spot") if ccy != CCY[e] else 1.0      # a USD account inside a BDT entity: month-end rate (2.8)
    end, beg = float(r["Ending Balance"] or 0), float(r["Beginning Balance"] or 0)
    bank[(e, p)] += end * k
    if str(r.get("Restricted Cash") or "").upper() == "Y":
        restricted[(e, p)] += end * k
    if p == FIRST:
        opening_bank[e] += beg * (fx(FIRST, ccy, "spot") if ccy != CCY[e] else 1.0)
    if ccy != CCY[e]:
        fc_accounts[(e, r["Bank/Account Name"])][p] = (ccy, end, end * k)
    bank_rows.append({"entity": e, "period": p, "account": r["Bank/Account Name"], "ccy": ccy, "end_native": end,
                      "restricted": str(r.get("Restricted Cash") or "").upper() == "Y",
                      "note": str(r.get("Notes") or "")})

# ---------------------------------------------------------------- structural checks (native)
checks = []
for e in ENTITIES:
    for i, p in enumerate(PERIODS):
        b = bs_nat[(e, p)]
        diff = (sum(b[k] for k in ASSET_LINES) - sum(b[k] for k in LIAB_LINES) - b["apic"] - b["re"] - ni_nat[(e, p)])
        checks.append({"check": "Balance sheet balances (after unclosed-earnings adj.)", "entity": e, "period": p,
                       "diff": round(diff, 2), "ok": abs(diff) < 1})
        if i:
            rf = b["re"] - (bs_nat[(e, PERIODS[i - 1])]["re"] + ni_nat[(e, PERIODS[i - 1])])
            checks.append({"check": "Retained earnings rollforward", "entity": e, "period": p, "diff": round(rf, 2),
                           "ok": abs(rf) < 1})
        d = b["cash"] - bank[(e, p)]
        checks.append({"check": "GL cash = bank positions (foreign-currency accounts at spot)", "entity": e,
                       "period": p, "diff": round(d, 2), "ok": abs(d) < 1})
failed = [c for c in checks if not c["ok"]]

# ---------------------------------------------------------------- translate & consolidate P&L
PL_LINES = ["rev_dom", "rev_exp", "cogs", "sm", "rd", "ga", "da", "ot_wd", "ot_vat", "ot_other", "int_inc", "int_exp",
            "fx", "other_inc", "other_exp", "wppf", "tax"]
pl_bdt_ent = {e: {p: {k: pl_nat[(e, p)][k] * fx(p, CCY[e], "avg") for k in PL_LINES + ["ic"]} for p in PERIODS}
              for e in ENTITIES}


def derive(d):
    d = dict(d)
    d["revenue"] = d["rev_dom"] + d["rev_exp"]
    d["gross_profit"] = d["revenue"] - d["cogs"]                 # before depreciation (plant depreciation is in D&A)
    d["opex"] = d["sm"] + d["rd"] + d["ga"] + d["da"]
    d["ebit_pre"] = d["gross_profit"] - d["opex"]
    d["one_time"] = d["ot_wd"] + d["ot_vat"] + d["ot_other"]
    d["ebit"] = d["ebit_pre"] - d["one_time"]
    d["ebitda"] = d["ebit"] + d["da"]
    d["adj_ebitda"] = d["ebitda"] + d["one_time"]
    d["net_interest"] = d["int_inc"] - d["int_exp"]
    d["pbt_pre_wppf"] = d["ebit"] + d["net_interest"] + d["fx"] + d["other_inc"] - d["other_exp"] + d.get("ic", 0.0)
    d["pretax"] = d["pbt_pre_wppf"] - d["wppf"]
    d["net_income"] = d["pretax"] - d["tax"]
    return d


ent_pl = {e: {p: derive(pl_bdt_ent[e][p]) for p in PERIODS} for e in ENTITIES}
con_pl, ic_residual, ic_eliminated = {}, {}, {}
for p in PERIODS:
    agg = {k: sum(pl_bdt_ent[e][p][k] for e in ENTITIES) for k in PL_LINES}
    ic_residual[p] = sum(pl_bdt_ent[e][p]["ic"] for e in ENTITIES)
    ic_eliminated[p] = sum(max(pl_bdt_ent[e][p]["ic"], 0.0) for e in ENTITIES)   # the income side removed
    agg["ic"] = ic_residual[p]
    con_pl[p] = derive(agg)
for e in ENTITIES:
    for p in PERIODS:
        assert abs(ent_pl[e][p]["net_income"] - ni_nat[(e, p)] * fx(p, CCY[e], "avg")) < 0.5, (e, p)

# ---------------------------------------------------------------- translate & consolidate the balance sheet
con_bs, ent_bs = {}, {e: {} for e in ENTITIES}
for e in ENTITIES:
    cum = 0.0
    re_open = bs_nat[(e, FIRST)]["re"] * HIST[e]
    for p in PERIODS:
        s = fx(p, CCY[e], "spot")
        b = {k: bs_nat[(e, p)][k] * s for k in BS_LINES}
        cum += ni_nat[(e, p)] * fx(p, CCY[e], "avg")
        b["apic"] = bs_nat[(e, p)]["apic"] * HIST[e]
        b["re"] = re_open + cum
        net_assets = sum(b[k] for k in ASSET_LINES) - sum(b[k] for k in LIAB_LINES)
        b["cta"] = net_assets - b["apic"] - b["re"]
        b["restricted_cash"] = restricted[(e, p)] * s
        ent_bs[e][p] = b
ic_bal, git = {}, {}
for p in PERIODS:
    b = {k: sum(ent_bs[e][p][k] for e in ENTITIES) for k in BS_LINES + ["apic", "re", "cta", "restricted_cash"]}
    # eliminate the receivable against the payable the counterparty booked; what is left is goods in transit
    ic_bal[p] = b["ic_pay"]
    git[p] = b["ic_rec"] - b["ic_pay"]
    b["ic_elim"] = -b["ic_pay"]
    b["unrestricted_cash"] = b["cash"] - b["restricted_cash"]
    b["total_assets"] = sum(b[k] for k in ASSET_LINES) + b["ic_elim"]
    b["total_liabilities"] = sum(b[k] for k in LIAB_LINES) + b["ic_elim"]
    b["total_equity"] = b["apic"] + b["re"] + b["cta"]
    b["debt"] = b["debt_st"] + b["debt_lt"]
    con_bs[p] = b

# ---------------------------------------------------------------- cash flow (entity native -> BDT at average)
CF_TERMS = {"d_ar": [(-1, "ar")], "d_inventory": [(-1, "inventory")], "d_ait": [(-1, "ait")],
            "d_prepaid": [(-1, "prepaid")], "d_payables": [(1, "ap"), (1, "lc"), (1, "ic_pay"), (-1, "ic_rec")],
            "d_accrued": [(1, "accrued")], "d_vat": [(1, "vat")], "d_tax": [(1, "tax_prov")],
            "d_wppf": [(1, "wppf_pay")], "d_other_liab": [(1, "other_liab")], "d_other_assets": [(-1, "other_assets")],
            "d_debt_st": [(1, "debt_st")], "d_debt_lt": [(1, "debt_lt")]}
OPER = ["net_income", "da", "d_ar", "d_inventory", "d_ait", "d_prepaid", "d_payables", "d_accrued", "d_vat", "d_tax",
        "d_wppf", "d_other_liab"]
cf = {p: defaultdict(float) for p in PERIODS}
cf_ent = {e: {p: defaultdict(float) for p in PERIODS} for e in ENTITIES}
for e in ENTITIES:
    for i, p in enumerate(PERIODS[1:], start=1):
        b, q_, a = bs_nat[(e, p)], bs_nat[(e, PERIODS[i - 1])], fx(p, CCY[e], "avg")
        da = pl_nat[(e, p)]["da"]
        flows = {k: sum(sg * (b[ln] - q_[ln]) for sg, ln in terms) for k, terms in CF_TERMS.items()}
        flows.update({"net_income": ni_nat[(e, p)], "da": da, "capex": -(b["ppe"] - q_["ppe"] + da),
                      "d_equity": b["apic"] - q_["apic"]})
        assert abs(sum(flows.values()) - (b["cash"] - q_["cash"])) < 1, (e, p)
        for k, v in flows.items():
            cf[p][k] += v * a
            cf_ent[e][p][k] += v * a
opening_cash = sum(opening_bank[e] * HIST[e] for e in ENTITIES)
fx_effect = {}
for i, p in enumerate(PERIODS[1:], start=1):
    prev = PERIODS[i - 1]
    fx_effect[p] = sum(bs_nat[(e, p)]["cash"] * fx(p, CCY[e], "spot") - bs_nat[(e, prev)]["cash"] * fx(prev, CCY[e], "spot")
                       - (bs_nat[(e, p)]["cash"] - bs_nat[(e, prev)]["cash"]) * fx(p, CCY[e], "avg") for e in ENTITIES)
for i, p in enumerate(PERIODS):
    c = cf[p]
    c["operating"] = sum(c[k] for k in OPER)
    c["investing"] = c["capex"] + c["d_other_assets"]
    c["financing"] = c["d_debt_st"] + c["d_debt_lt"] + c["d_equity"]
    c["beginning_cash"] = opening_cash if i == 0 else con_bs[PERIODS[i - 1]]["cash"]
    if i == 0:
        c["unanalysed_first"] = con_bs[p]["cash"] - opening_cash
        c["fx_effect"] = 0.0
    else:
        c["unanalysed_first"] = 0.0
        c["fx_effect"] = fx_effect[p]
        tie = con_bs[p]["cash"] - c["beginning_cash"] - c["operating"] - c["investing"] - c["financing"] - c["fx_effect"]
        assert abs(tie) < 1, (p, tie)
    c["fcf"] = c["operating"] + c["investing"]
    c["ending_cash"] = con_bs[p]["cash"]
    cf[p] = dict(c)
for e in ENTITIES:
    for p in PERIODS:
        c = cf_ent[e][p]
        c["operating"] = sum(c[k] for k in OPER)
        cf_ent[e][p] = dict(c)

# ---------------------------------------------------------------- one-time items, adjusted EBITDA
one_time_items = []
for (e, code) in sorted(one_time_accts):
    for p in PERIODS:
        v = native[(e, p, code)] * fx(p, CCY[e], "avg")
        if abs(v) > 0.5:
            one_time_items.append({"entity": e, "period": p, "account": code, "name": acct[(e, code)]["name"],
                                   "amount": v, "note": notes_by[(e, code)].get(p, "")})

# ---------------------------------------------------------------- budget (like-for-like, budgeted entities / accounts)
bud = defaultdict(float)
for r in data["05_Budget_Forecast"]:
    bud[(r["Entity Code"], brlib.to_period(r["Period"]), str(r["Account Code"]))] += float(r["Budgeted Amount"] or 0)
bud_scope = {(e, c) for (e, p, c) in bud}
bud_entities = sorted({e for e, c in bud_scope})
BUD_CATS = {"revenue": ("Revenue",), "cogs": ("COGS",), "sm": ("OpEx-S&M",), "ga": ("OpEx-G&A", "OpEx-R&D")}
budget = {e: {p: {k: {"actual": 0.0, "budget": 0.0} for k in BUD_CATS} for p in PERIODS} for e in bud_entities}
for (e, c) in bud_scope:
    # entity-level budget: by account type, so intercompany purchases and plant depreciation sit where the entity's own
    # budget puts them (before eliminations)
    cat = next(k for k, v in BUD_CATS.items() if acct[(e, c)]["type"] in v)
    for p in PERIODS:
        a = fx(p, CCY[e], "avg")
        nat = native[(e, p, c)]
        budget[e][p][cat]["actual"] += (-nat if cat == "revenue" else nat) * a
        budget[e][p][cat]["budget"] += bud[(e, p, c)] * a
unbudgeted = sorted({f"{e} {c} {acct[(e, c)]['name']}" for (e, c) in acct
                     if acct[(e, c)]["type"] in PNL_TYPES and (e, c) not in bud_scope
                     and pnl_line(e, c) in ("rev_dom", "rev_exp", "cogs", "sm", "ga", "da", "rd")
                     and any(abs(native[(e, p, c)]) > 0 for p in PERIODS)})
no_budget_entities = sorted(set(ENTITIES) - set(bud_entities))


def bsum(e_list, cat, ps, key):
    return sum(budget[e][p][cat][key] for e in e_list for p in ps)


# ---------------------------------------------------------------- headcount (dates parsed per entity)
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
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    a, b, y = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s).groups()
    d, mth = (a, b) if order[e] != "MM/DD" else (b, a)   # AMBIGUOUS -> DD/MM, the Bangladesh convention (MEDIUM)
    return f"{y}-{int(mth):02d}-{int(d):02d}"


DEPT_GROUP = {"Production": "Operations", "Quality": "Operations", "Operations": "Operations", "Sales": "Sales",
              "Marketing": "Marketing", "G&A": "G&A"}
hc = {e: {p: defaultdict(lambda: {"heads": 0, "fte": 0.0, "hires": 0, "vol": 0, "invol": 0, "roster_cost": 0.0})
          for p in PERIODS} for e in ENTITIES}
anomalies = []
for r in hc_rows:
    e = r["Entity Code"]
    hire, term = pdate(r["Hire Date"], e), pdate(r["Termination Date"], e)
    if hire and term and term < hire:
        anomalies.append(f"{e} {r['Employee ID']}: termination {term} before hire {hire}")
    dept = DEPT_GROUP.get(r["Department"], "Other")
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


people_accts = {(e, c) for (e, c), a in acct.items() if a["type"] in PNL_TYPES and re.search(r"salar|wage|payroll",
                                                                                                    a["name"], re.I)}
gl_people = {e: {p: sum(native[(e, p, c)] * fx(p, CCY[e], "avg") for (ee, c) in people_accts if ee == e)
                 for p in PERIODS} for e in ENTITIES}
# Eid festival bonus: months whose salary rows carry the company's own note (the trap: seasonal, not an anomaly)
eid_months = {}
for (e, c), per in notes_by.items():
    if (e, c) in people_accts:
        for p, note in per.items():
            mm = re.search(r"(Eid-ul-\w+) festival bonus", note)
            if mm:
                eid_months[p] = mm.group(1)
roster_ratio = {e: sum(hc_tot([e], p, "roster_cost") for p in PERIODS) / sum(gl_people[e][p] for p in PERIODS)
                for e in ENTITIES}
roster_ratio_ex_eid = {e: sum(hc_tot([e], p, "roster_cost") for p in PERIODS if p not in eid_months)
                       / sum(gl_people[e][p] for p in PERIODS if p not in eid_months) for e in ENTITIES}

# ---------------------------------------------------------------- bookings
bk, excluded_bookings = [], []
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
cust_entity = {b["customer"]: b["entity"] for b in bk}
churn_rows = sorted([b for b in bk if b["type"] in ("Churn", "Contraction")], key=lambda b: b["amount"])
top1 = top_customers[0][1] / gross_bk
top5 = sum(v for _, v in top_customers) / gross_bk

# ---------------------------------------------------------------- constant currency (Jul-2025 average rates)
def cc_value(metric, p):
    total = 0.0
    for e in ENTITIES:
        a_now, a_base = fx(p, CCY[e], "avg"), fx(FIRST, CCY[e], "avg")
        total += ent_pl[e][p][metric] / a_now * a_base
    return total


const_ccy = {p: {k: {"reported": con_pl[p][k], "constant": cc_value(k, p)} for k in ("revenue", "ebitda", "adj_ebitda",
                                                                                    "net_income")} for p in PERIODS}

# ---------------------------------------------------------------- KPIs
kpi = {}
for p in PERIODS:
    c, b = con_pl[p], con_bs[p]
    rev = c["revenue"]
    kpi[p] = {"revenue": rev, "gm_pct": c["gross_profit"] / rev, "ebitda": c["ebitda"], "adj_ebitda": c["adj_ebitda"],
              "adj_ebitda_pct": c["adj_ebitda"] / rev, "net_income": c["net_income"],
              "headcount": hc_tot(ENTITIES, p, "heads"), "fte": hc_tot(ENTITIES, p, "fte"),
              "cost_per_head": sum(gl_people[e][p] for e in ENTITIES) / hc_tot(ENTITIES, p, "fte"),
              "cash": b["cash"], "unrestricted_cash": b["unrestricted_cash"], "debt": b["debt"],
              "dso": b["ar"] / rev * 30, "dio": (b["inventory"] + git[p]) / c["cogs"] * 30,
              "dpo": (b["ap"] + b["lc"]) / c["cogs"] * 30, "fcf": cf[p]["fcf"], "operating_cf": cf[p]["operating"]}
    kpi[p]["ccc"] = kpi[p]["dso"] + kpi[p]["dio"] - kpi[p]["dpo"]

h1, h2 = PERIODS[:6], PERIODS[6:]                                        # Jul-Dec / Jan-Jun
FYN_LINES = ("revenue", "rev_dom", "rev_exp", "cogs", "gross_profit", "sm", "ga", "da", "opex", "ebit_pre", "one_time",
             "ot_wd", "ot_vat", "ebit", "ebitda", "adj_ebitda", "int_inc", "int_exp", "fx", "other_inc", "other_exp", "ic",
             "pbt_pre_wppf", "wppf", "pretax", "tax", "net_income")
FYN = {k: sum(con_pl[p][k] for p in PERIODS) for k in FYN_LINES}
FYN["gm_pct"] = FYN["gross_profit"] / FYN["revenue"]
FYN["adj_ebitda_pct"] = FYN["adj_ebitda"] / FYN["revenue"]
FYN["ic_eliminated"] = sum(ic_eliminated.values())
FYN["op_cf_aug_jun"] = sum(cf[p]["operating"] for p in PERIODS[1:])
FYN["fcf_aug_jun"] = sum(cf[p]["fcf"] for p in PERIODS[1:])
FYN["financing_aug_jun"] = sum(cf[p]["financing"] for p in PERIODS[1:])
FYN["op_cf_h1"] = sum(cf[p]["operating"] for p in h1[1:])
FYN["op_cf_h2"] = sum(cf[p]["operating"] for p in h2)
FYN["fcf_h2"] = sum(cf[p]["fcf"] for p in h2)
FYN["financing_h2"] = sum(cf[p]["financing"] for p in h2)
FYN["ni_h2"] = sum(con_pl[p]["net_income"] for p in h2)
FYN["fx_effect_cash"] = sum(cf[p]["fx_effect"] for p in PERIODS)
FYN["fx_impact_revenue"] = FYN["revenue"] - sum(const_ccy[p]["revenue"]["constant"] for p in PERIODS)
FYN["fx_impact_adj_ebitda"] = FYN["adj_ebitda"] - sum(const_ccy[p]["adj_ebitda"]["constant"] for p in PERIODS)
bd01_op_cf_h2 = sum(cf_ent["BD01"][p]["operating"] for p in h2)
avg_fcf_q4 = statistics.mean(cf[p]["fcf"] for p in QUARTERS["Q4"])
runway = (con_bs[LAST]["unrestricted_cash"] / -avg_fcf_q4) if avg_fcf_q4 < 0 else None
cash_chg_h2 = con_bs[LAST]["cash"] - con_bs[h1[-1]]["cash"]
debt_draws = [(p, con_bs[p]["debt_st"] - con_bs[PERIODS[i - 1]]["debt_st"]) for i, p in enumerate(PERIODS)
              if i and con_bs[p]["debt_st"] - con_bs[PERIODS[i - 1]]["debt_st"] > 1]

# ---------------------------------------------------------------- Bangladesh statutory checks (tax table)
IY_DATE = END_DATE                                                       # a date inside the income year
wppf_e = tax_tables.lookup("wppf", "BD", IY_DATE)
corp = tax_tables.corp_rate(profile.get("company_category", "non_listed_company"), IY_DATE,
                            cashless=bool(profile.get("cashless")))
tot = tax_tables.turnover_rate(profile.get("turnover_tax_category", "general"), IY_DATE)
fxr = json.load(open(os.path.join(PROJECT, "config", "bd-fx-rules.json"), encoding="utf-8"))
repat_months = fxr["export_repatriation"]["general_months"]
TAX_ENTRIES = [wppf_e["id"]] + corp["entries"] + [tot["id"]]
statutory = {}
for e in ENTITIES:
    fy_nat = lambda line: sum(pl_nat[(e, p)][line] for p in PERIODS)      # noqa: E731
    if CCY[e] != REPORTING:
        statutory[e] = {"tested": False, "why": f"{e} is an EPZ unit keeping USD books; EPZ tax incentives and the "
                                                "EPZ labour-law workers' fund are not in the firm's tax table, so its "
                                                "tax and WPPF position is not tested (open item)"}
        continue
    paid_up = bs_nat[(e, LAST)]["apic"]
    fixed = bs_nat[(e, LAST)]["ppe"]
    applies = (paid_up >= wppf_e["value"]["applies_if_paid_up_capital_at_least"]
               or fixed >= wppf_e["value"]["applies_if_fixed_assets_at_least"])
    pbt_pre = sum(ni_nat[(e, p)] for p in PERIODS) + fy_nat("tax") + fy_nat("wppf")
    wppf_expected = wppf_e["value"]["rate"] * pbt_pre if applies and pbt_pre > 0 else 0.0
    wppf_booked = fy_nat("wppf")
    gross_receipts = sum(fy_nat(k) for k in ("rev_dom", "rev_exp", "int_inc", "other_inc")) + \
        sum(max(pl_nat[(e, p)]["ic"], 0.0) for p in PERIODS)
    pbt_after_wppf = pbt_pre - max(wppf_expected, wppf_booked)
    regular = corp["rate"] * max(pbt_after_wppf, 0.0)
    minimum = tot["value"]["rate"] * gross_receipts
    tax_booked = fy_nat("tax")
    statutory[e] = {"tested": True, "paid_up_capital": paid_up, "fixed_assets": fixed, "wppf_applies": applies,
                    "pbt_pre_wppf": pbt_pre, "wppf_rate": wppf_e["value"]["rate"], "wppf_expected": wppf_expected,
                    "wppf_booked": wppf_booked, "wppf_shortfall": wppf_expected - wppf_booked,
                    "gross_receipts": gross_receipts, "corp_rate": corp["rate"], "turnover_rate": tot["value"]["rate"],
                    "regular_tax": regular, "minimum_tax": minimum, "expected_tax": max(regular, minimum),
                    "minimum_binds": minimum > regular, "tax_booked": tax_booked,
                    "tax_shortfall": max(regular, minimum) - tax_booked,
                    "etr_booked": tax_booked / pbt_pre if pbt_pre else None}
bd01 = "BD01"
vat_series = {p: bs_nat[(bd01, p)]["vat"] for p in PERIODS}
vat_normal = statistics.mean(vat_series[p] for p in h1)                   # Jul-Dec: about one month's net VAT
vat_months = vat_series[LAST] / vat_normal
ait = {"balance": bs_nat[(bd01, LAST)]["ait"], "opening": bs_nat[(bd01, FIRST)]["ait"],
       "fy_tax": sum(pl_nat[(bd01, p)]["tax"] for p in PERIODS), "provision": bs_nat[(bd01, LAST)]["tax_prov"]}
ait["excess_over_fy_tax"] = ait["balance"] - ait["fy_tax"]
lc_last = bs_nat[(bd01, LAST)]["lc"]
lc_usd = lc_last / fx(LAST, "USD", "spot")
fx_loss_fy = -sum(pl_nat[(bd01, p)]["fx"] for p in PERIODS)
spot_move = fx(LAST, "USD", "spot") / fx(FIRST, "USD", "spot") - 1
erq = {k[1]: v for k, v in fc_accounts.items() if k[0] == bd01}
erq_name = next(iter(erq), None)
erq_last = erq[erq_name][LAST] if erq_name else None
bd03_dso = con_bs[LAST]["ar"] and (bs_nat[("BD03", LAST)]["ar"] / pl_nat[("BD03", LAST)]["rev_exp"] * 30)

# ---------------------------------------------------------------- red flags
flags = []


def flag(period, scope, metric, value, threshold, trigger, why, storyline):
    flags.append({"period": period, "scope": scope, "metric": metric, "value": value, "threshold": threshold,
                  "trigger": trigger, "why": why, "storyline": storyline})


CAT_NAME = {"revenue": "Revenue", "cogs": "Cost of sales", "sm": "Selling & distribution opex", "ga": "Admin opex"}
for e in bud_entities:
    for p in PERIODS:
        for cat, lim in (("revenue", 0.10), ("cogs", 0.15), ("sm", 0.15), ("ga", 0.15)):
            a, b_ = budget[e][p][cat]["actual"], budget[e][p][cat]["budget"]
            if b_ and abs(a / b_ - 1) > lim:
                flag(p, e, f"{CAT_NAME[cat]} vs budget", f"{a / b_ - 1:+.1%}", f"|var| > {lim:.0%}", "fixed", "",
                     "S4" if cat == "revenue" else "S6")
for i, p in enumerate(PERIODS[1:], start=1):
    d = (kpi[p]["gm_pct"] - kpi[PERIODS[i - 1]]["gm_pct"]) * 100
    if abs(d) > 2:
        flag(p, "Group", "Gross margin MoM", f"{d:+.1f} pts", "> 2 pts", "fixed", "", "S6")
    for e in ENTITIES:
        h0, h1_ = hc_tot([e], PERIODS[i - 1], "heads"), hc_tot([e], p, "heads")
        if h0 and abs(h1_ / h0 - 1) > 0.05:
            flag(p, e, "Headcount MoM", f"{h1_ / h0 - 1:+.1%} ({h0} -> {h1_})", "> 5%", "fixed", "", "S6")
for i, p in enumerate(PERIODS[3:], start=3):
    for k, lbl, sl in (("dso", "DSO vs trailing 3 months", "S1"), ("dio", "DIO vs trailing 3 months", "S1")):
        trail = statistics.mean(kpi[x][k] for x in PERIODS[i - 3:i])
        lim = 0.15 if k == "dso" else 0.20
        if kpi[p][k] / trail - 1 > lim:
            flag(p, "Group", lbl, f"{kpi[p][k]:.0f} vs {trail:.0f} days", f"> +{lim:.0%}", "fixed", "", sl)
if top1 > 0.15:
    flag(LAST, "Group", "Top-1 customer share of gross bookings", f"{top1:.1%} ({top_customers[0][0]})", "> 15%",
         "fixed", "", "S4")
if top5 > 0.40:
    flag(LAST, "Group", "Top-5 customer share of gross bookings", f"{top5:.1%}", "> 40%", "fixed", "", "S4")
if runway is not None and runway < 12:
    flag(LAST, "Group", "Cash runway", f"{runway:.1f} months", "< 12 months", "fixed", "", "S1")
fx_moves = []
for ccy in sorted({c for _, c, _ in rate}):
    ps = sorted(p for (p, c, k) in rate if c == ccy and k == "spot")
    for a_, b_ in zip(ps, ps[1:]):
        mv = rate[(b_, ccy, "spot")] / rate[(a_, ccy, "spot")] - 1
        fx_moves.append(abs(mv))
        if abs(mv) > 0.10:
            flag(b_, ccy, "FX step change", f"{mv:+.1%}", "> 10%", "fixed", "", "S5")
# statistical (> 2 SD over the 12 backfilled months); Eid months are seasonal, not anomalies (explained list)
explained = []
for e in ["Group"] + ENTITIES:
    src = con_pl if e == "Group" else ent_pl[e]
    for met in ("revenue", "opex", "adj_ebitda", "net_income"):
        vals = [src[p][met] for p in PERIODS]
        mu, sd = statistics.mean(vals), statistics.pstdev(vals)
        for p, v in zip(PERIODS, vals):
            if sd and abs(v - mu) / sd > 2:
                f = {"period": p, "scope": e, "metric": f"{met.replace('_', ' ').title()} (statistical)",
                     "value": f"{(v - mu) / sd:+.1f} SD", "threshold": "> 2 SD", "trigger": "statistical", "why": "",
                     "storyline": ""}
                if p in eid_months:
                    f["why"] = (f"{eid_months[p]} month: festival bonus in salaries and pre-Eid demand - seasonal, "
                                "explained, not a red flag")
                    explained.append(f)
                else:
                    flags.append(f)
for p, lbl in sorted(eid_months.items()):
    prev = PERIODS[PERIODS.index(p) - 1]
    up = sum(gl_people[e][p] for e in ENTITIES) / sum(gl_people[e][prev] for e in ENTITIES) - 1
    explained.append({"period": p, "scope": "Group", "metric": "GL salary cost MoM", "value": f"{up:+.1%}",
                      "threshold": "seasonal", "trigger": "explained",
                      "why": f"{lbl} festival bonus (company note on the salary accounts): one month's basic pay, a "
                             "statutory-style annual payment in Bangladesh, recurring every year - not an anomaly",
                      "storyline": "Explained"})
for it in one_time_items:
    flag(it["period"], it["entity"], f"One-time: {it['name']}", f"{it['amount']:,.0f} BDT", "materiality override",
         "materiality-override", it["note"], "S5")
for p, amt in debt_draws:
    flag(p, "BD01", "Financing inflow (cash credit draw)", f"{amt:,.0f} BDT", "financing x operating burn",
         "materiality-override", "", "S1")
if FYN["op_cf_h2"] < 0 < cash_chg_h2:
    flag(LAST, "Group", "Cash up while operating cash flow negative (Jan-Jun)",
         f"cash {cash_chg_h2:+,.0f}; operating CF {FYN['op_cf_h2']:,.0f} BDT", "playbook 5.3", "materiality-override",
         "", "S1")
for b in churn_rows[:1]:
    flag(b["period"], b["entity"], f"Customer churn: {b['customer']}", f"{b['amount']:,.0f} BDT", "materiality override",
         "materiality-override", "", "S4")
for e, s in statutory.items():
    if not s["tested"]:
        continue
    if s["wppf_applies"] and s["wppf_shortfall"] > 0.5:
        flag(LAST, e, "WPPF not provided (5% of profit)", f"{s['wppf_shortfall']:,.0f} BDT",
             f"tax table {wppf_e['id']}", "statutory", "", "S2")
    if s["tax_shortfall"] > 0.5 and s["minimum_binds"]:
        flag(LAST, e, "Income tax below the minimum (turnover) tax", f"{s['tax_shortfall']:,.0f} BDT",
             f"tax table {tot['id']} ({s['turnover_rate']:.0%} of gross receipts)", "statutory", "", "S2")
if vat_months > 2:
    flag(LAST, bd01, "VAT payable (Mushak 9.1) building up", f"{vat_months:.1f}x the Jul-Dec average balance",
         "> 2 months of net VAT outstanding", "statutory", "", "S2")
if ait["excess_over_fy_tax"] > 0:
    flag(LAST, bd01, "Advance income tax exceeds the year's tax charge", f"{ait['excess_over_fy_tax']:,.0f} BDT",
         "AIT > FY tax expense (refund / adjustment risk)", "statutory", "", "S2")
if fx_loss_fy > 0.02 * FYN["adj_ebitda"]:
    flag(LAST, bd01, "FX loss on USD LC payables", f"{fx_loss_fy:,.0f} BDT (USD {spot_move:+.1%} vs BDT)",
         "> 2% of Adjusted EBITDA", "fixed", "", "S5")
for p in PERIODS:
    if abs(ic_residual[p]) > 1:
        flag(p, "BD01 -> BD02", "Intercompany sales vs purchases differ", f"{ic_residual[p]:,.0f} BDT",
             "must eliminate to 0", "data-integrity", "", "S3")
for e in no_budget_entities:
    flag(LAST, e, "No budget supplied", "entity absent from 05_Budget_Forecast", "cross-category gap", "data-integrity",
         "", "S3")
if excluded_bookings:
    flag(LAST, "BD01/BD02", "Bookings dated after the period", f"{len(excluded_bookings)} rows ("
         + ", ".join(sorted({b['period'] for b in excluded_bookings})) + ")", "playbook 2.12", "data-integrity", "", "S3")
if order.get("BD03") == "AMBIGUOUS":
    flag(LAST, "BD03", "Headcount dates ambiguous (DD/MM vs MM/DD)", "no day > 12 in any BD03 date",
         "locale 5", "data-integrity", "", "S3")
RANK = {"materiality-override": 0, "statutory": 0, "data-integrity": 0, "fixed": 1}
for f_ in flags:
    if not f_["storyline"]:
        same = sorted((g for g in flags if g["period"] == f_["period"] and g["storyline"]
                       and (g["scope"] == f_["scope"] or f_["scope"] == "Group")), key=lambda g: RANK.get(g["trigger"], 2))
        f_["storyline"] = same[0]["storyline"] if same else "S6"

# ---------------------------------------------------------------- storylines (playbook section 10: liquidity first)
def m_y(p):
    return f"{MON[p]} {p[:4]}"


churn = churn_rows[0]
bud02 = (bsum(["BD02"], "revenue", h2[1:], "actual"), bsum(["BD02"], "revenue", h2[1:], "budget"))
s01, s02 = statutory["BD01"], statutory["BD02"]
wd = next(it for it in one_time_items if "write-down" in it["name"].lower())
vp = next(it for it in one_time_items if "vat" in it["name"].lower())
cc_last = con_bs[LAST]["debt_st"]
S = {
    "S1": {"title": "Cash credit draws mask negative operating cash flow", "kind": "Liquidity",
           "headline": (f"Cash rose by {cash_chg_h2:,.0f} BDT in Jan-Jun 2026 while group operating cash flow was "
                        f"{FYN['op_cf_h2']:,.0f} BDT; BD01 drew {cc_last:,.0f} BDT on its cash credit from "
                        f"{m_y(debt_draws[0][0])} to fund receivables and raw-material stock."),
           "points": [f"BD01 receivable days rose from {kpi[h1[-1]]['dso']:.0f} to {kpi[LAST]['dso']:.0f} (group) and "
                      f"inventory days from {kpi[h1[-1]]['dio']:.0f} to {kpi[LAST]['dio']:.0f}.",
                      f"Unpaid VAT ({vat_series[LAST]:,.0f} BDT at 30 Jun) also financed the year: operating cash flow "
                      "would be lower still had it been paid.",
                      "Cash credit limit, expiry and covenants were not supplied (no 08_Debt_Covenants tab), so headroom "
                      "cannot be tested; it is treated as repayable within 12 months."]},
    "S2": {"title": "VAT arrears, an unprovided WPPF and a minimum-tax shortfall", "kind": "Statutory compliance",
           "headline": (f"BD01 VAT payable reached {vat_series[LAST]:,.0f} BDT ({vat_months:.1f}x its Jul-Dec level) "
                        f"with a {vp['amount']:,.0f} BDT late-payment charge; BD01 has no WPPF provision "
                        f"({s01['wppf_shortfall']:,.0f} BDT at 5%); BD02's tax is {s02['tax_shortfall']:,.0f} BDT below "
                        f"the {s02['turnover_rate']:.0%} minimum tax."),
           "points": [f"Advance income tax of {ait['balance']:,.0f} BDT exceeds BD01's FY{FY} tax charge of "
                      f"{ait['fy_tax']:,.0f} BDT by {ait['excess_over_fy_tax']:,.0f} BDT: cash tied up until assessment.",
                      "Rates from the firm's tax table (BD-WPPF, BD-CIT-NONLISTED, BD-TOT-GENERAL); these are review "
                      "estimates, not a tax provision or filing position."]},
    "S3": {"title": "Intercompany goods in transit and data gaps", "kind": "Data integrity",
           "headline": (f"In {m_y(LAST)} BD01 invoiced BD02 {ic_residual[LAST]:,.0f} BDT more than BD02 booked (goods "
                        f"in transit); BD03 has no budget; {len(excluded_bookings)} bookings dated after 30 Jun 2026 "
                        "were excluded; BD03 headcount dates are ambiguous."),
           "points": ["The residual is offset by BD02's higher cost of sales (its stock count excludes the same goods), so "
                      "group profit is unaffected; BD02 should book the purchase and the goods in transit (MEDIUM)."]},
    "S4": {"title": "Losing Meghna Trade Links; export-buyer concentration", "kind": "Commercial",
           "headline": (f"{churn['customer']} left BD02 on {day_text(date.fromisoformat(churn['date']))} "
                        f"({-churn['amount']:,.0f} BDT of remaining contract value lost); BD02 revenue Feb-Jun was "
                        f"{bud02[0] / bud02[1] - 1:+.1%} vs budget. {top_customers[0][0]} is {top1:.1%} of gross "
                        "bookings."),
           "points": [f"Top 5 customers are {top5:.1%} of FY gross bookings (threshold 40%)."]},
    "S5": {"title": "One-time costs and the weaker taka", "kind": "Earnings quality",
           "headline": (f"Expired-stock write-down {wd['amount']:,.0f} BDT ({m_y(wd['period'])}) and VAT late-payment "
                        f"charge {vp['amount']:,.0f} BDT ({m_y(vp['period'])}); FX loss on USD LC payables "
                        f"{fx_loss_fy:,.0f} BDT as the US dollar rose {spot_move:.1%} against the taka "
                        f"({fx(FIRST, 'USD', 'spot'):.2f} to {fx(LAST, 'USD', 'spot'):.2f} BDT)."),
           "points": []},
    "S6": {"title": "Other items (appendix)", "kind": "Other",
           "headline": f"Budget, headcount and statistical items; Eid-month spikes are explained, not flagged.",
           "points": []},
}

# ---------------------------------------------------------------- going-concern indicators (factual, no conclusion)
cur_assets = sum(con_bs[LAST][k] for k in ("cash", "ar", "inventory", "ait", "prepaid")) + git[LAST]
cur_liab = sum(con_bs[LAST][k] for k in ("ap", "lc", "accrued", "vat", "tax_prov", "wppf_pay", "debt_st"))
fy_ni = FYN["net_income"]
gc_indicators = [
    ("Negative equity", con_bs[LAST]["total_equity"] < 0, f"Total equity {con_bs[LAST]['total_equity']:,.0f} BDT"),
    ("Current liabilities exceed current assets, with negative operating cash flow",
     cur_liab > cur_assets and FYN["op_cf_aug_jun"] < 0,
     f"Current assets {cur_assets:,.0f} vs current liabilities {cur_liab:,.0f} BDT; Aug-Jun operating cash flow "
     f"{FYN['op_cf_aug_jun']:,.0f} BDT"),
    ("Normalized runway below 12 months", runway is not None and runway < 12,
     f"{runway:.1f} months" if runway else "Not cash-consuming on Q4 (Apr-Jun) free cash flow"
     if avg_fcf_q4 >= 0 else ""),
    ("Covenant breach or headroom below 15%", None, "Not testable: facility covenants not supplied"),
    ("Debt maturing within 12 months without refinancing evidence", cc_last > 0,
     f"Cash credit {cc_last:,.0f} BDT drawn; limit and expiry not supplied, treated as repayable within 12 months"),
    ("Recurring losses with declining cash", fy_ni < 0 and con_bs[LAST]["cash"] < con_bs[FIRST]["cash"],
     f"{FYL} net profit {fy_ni:,.0f} BDT; cash {con_bs[FIRST]['cash']:,.0f} -> {con_bs[LAST]['cash']:,.0f} BDT"),
    ("Statutory dues in arrears (Bangladesh addition to the playbook list)", vat_months > 2,
     f"VAT payable {vat_series[LAST]:,.0f} BDT, {vat_months:.1f}x the Jul-Dec average; late-payment charge booked"),
]
if runway is None and avg_fcf_q4 < 0:
    gc_indicators[2] = ("Normalized runway below 12 months", False, "n/a")

# ---------------------------------------------------------------- judgment log
log("HIGH", "Triage", "Input classification",
    f"{sum(1 for f_ in file_log if f_['category'] != 'UNRECOGNIZED')} of {len(file_log)} tabs of the one input workbook "
    "matched the standard contract (HIGH); optional tabs 08-10 not provided.")
log("HIGH", "Structural", "Native-currency checks",
    f"{sum(c['ok'] for c in checks)}/{len(checks)} pass: balance sheet balances after rolling current-month profit into "
    "retained earnings (interim pre-close TB), retained-earnings rollforward, GL cash = bank positions with the USD "
    "account translated at the month-end rate. TB debits = credits for all 36 entity-months.")
log("HIGH", "Locale", "Fiscal year and period",
    f"Fiscal Year Start Month = {FY_START} on 00_Company_Config (and income_year_start_month 7 in Client-Profile.json): "
    f"FY{FY} = income year {INCOME_YEAR} ({day_text(START_DATE)} - {day_text(END_DATE)}), assessment year "
    f"{ASSESSMENT_YEAR}. Fiscal quarters Q1 = Jul-Sep ... Q4 = Apr-Jun.")
log("HIGH", "Locale", "Headcount date order BD01 / BD02",
    f"BD01 ISO dates; BD02 DD/MM/YYYY proven by a day > 12 (profiler INFO; its termination dates take the same order).")
log("MEDIUM", "Locale", "BD03 headcount dates ambiguous (DD/MM vs MM/DD)",
    "No BD03 date has a day above 12. Parsed as DD/MM/YYYY: the Bangladesh convention and the order BD02's export "
    "proves. Reading them MM/DD would move hire / leave months for some BD03 staff; month-end headcount by entity "
    "could shift by a few heads. Confirm with BD03's HR export settings.", OPEN)
log("HIGH", "Source conflict", "USD Export Retention Quota account in BD01's bank tab",
    f"'{erq_name}' is a legitimate ERQ account (Bangladesh Bank FEPD-1 Circular No. 26 allows exporters to retain part "
    f"of export proceeds in USD). The profiler's 'mixed currencies' REVIEW is explained, not an error: translated at "
    f"each month-end rate, BD01's GL cash ties to the bank tab every month (30 Jun: USD {erq_last[1]:,.2f} = "
    f"{erq_last[2]:,.0f} BDT). Unrestricted, so it counts in liquidity.", "Explained - not an error")
log("MEDIUM", "Process", "Phase 2.5 checkpoint",
    "Data Validation Report written and its summary presented; the go-ahead to consolidate came from the engagement "
    "brief, which asked for the full cycle on the practice client with the recommended defaults (no LOW item needed "
    "an answer before Phase 3: the BD03 date order and EPZ tax position are carried as open items).", "Applied")
log("MEDIUM", "Bookings", "Bookings dated after 30 Jun 2026 excluded",
    f"{len(excluded_bookings)} rows dated " + ", ".join(sorted({b['date'] for b in excluded_bookings})) +
    " (FY2027 orders in the FY2026 export) excluded from all FY2026 bookings figures (playbook 2.12).", CHECKPOINT)
log("MEDIUM", "Consolidation", "Intercompany goods in transit, June 2026",
    f"BD01 invoiced BD02 {ic_residual[LAST]:,.0f} BDT more in {m_y(LAST)} than BD02 recorded (sales vs purchases and "
    "receivable vs payable both differ by the same amount: goods in transit at 30 Jun). The lower amount (BD02's) is "
    "eliminated; the difference is shown as an intercompany residual in the P&L and as goods in transit in assets, "
    "disclosed. Group profit is not overstated by it: BD02's stock count excludes the same goods, so its cost of sales "
    "is higher by the same amount (a classification difference, not a profit one). BD02 should book the purchase and "
    "the stock in transit.", OPEN)
log("HIGH", "Consolidation", "Intercompany eliminations",
    f"BD01 sales to BD02 and BD03's shared-services fee to BD01 eliminated: {FYN['ic_eliminated']:,.0f} BDT of "
    f"intercompany income; residual 0 in every month except {m_y(LAST)}. Unrealised profit in BD02's stock at "
    "transfer price is not eliminated (no margin data).")
log("MEDIUM", "Translation", "No opening balance sheet or 30 Jun 2025 rate",
    f"Current-rate method for BD03 (USD functional): balance sheet at month-end spot, P&L and cash flows at monthly "
    f"average, share capital and opening retained earnings at {m_y(FIRST)} spot ({HIST['BD03']:.4f}) as the "
    f"historical-rate proxy. The CTA shown ({con_bs[LAST]['cta']:,.0f} BDT) is the FY movement from that base. July "
    "cash flow is shown as one movement.", CHECKPOINT)
log("MEDIUM", "Presentation", "One-time items within operating profit",
    f"BD01's expired-stock write-down ({wd['amount']:,.0f} BDT) and VAT late-payment interest and penalty "
    f"({vp['amount']:,.0f} BDT) are tagged One-Time = Y and coded Other Expense. Presented inside reported operating "
    "profit as separately captioned items (IAS 1 para 97-98), then added back in Adjusted EBITDA. Reported figures "
    "lead.", CHECKPOINT)
log("MEDIUM", "Tax", "BD01 has no WPPF provision",
    f"Paid-up capital {s01['paid_up_capital']:,.0f} BDT and fixed assets {s01['fixed_assets']:,.0f} BDT exceed the "
    f"Labour Act thresholds (tax table {wppf_e['id']}); 5% of profit before WPPF and tax = "
    f"{s01['wppf_expected']:,.0f} BDT not charged. The review does not book it: reported figures stay as the ledger "
    "shows; the shortfall and its after-tax effect are shown as a statutory adjustment.", OPEN)
log("MEDIUM", "Tax", "BD02 tax below the minimum (turnover) tax",
    f"Booked tax {s02['tax_booked']:,.0f} BDT = {corp['rate']:.1%} of profit; turnover tax at "
    f"{s02['turnover_rate']:.0%} of gross receipts ({s02['gross_receipts']:,.0f} BDT) = {s02['minimum_tax']:,.0f} BDT "
    f"(tax table {tot['id']}). Shortfall {s02['tax_shortfall']:,.0f} BDT shown as a statutory adjustment; not booked. "
    "Gross receipts taken as revenue plus other income (planning estimate).", OPEN)
log("LOW", "Tax", "BD03 (EPZ unit) tax and workers' fund not tested",
    f"BD03 books tax at {sum(pl_nat[('BD03', p)]['tax'] for p in PERIODS) / (sum(ni_nat[('BD03', p)] for p in PERIODS) + sum(pl_nat[('BD03', p)]['tax'] for p in PERIODS)):.0%} "
    "of profit ('EPZ tax position' per its note). EPZ incentives and the EPZ workers' fund rules are not in the firm's "
    "tax table, so the rate and the absence of a WPPF charge are not tested. Carried as an open item (needs BD03's EPZ "
    "tax status / exemption certificate).", "Open - carried to sign-off")
log("MEDIUM", "Tax", "VAT filing rule for FY2026",
    "The tax table's VAT filing entries start on 1 Jul 2026; for Jul 2025 - Jun 2026 the arrears are measured from "
    f"the ledger (VAT payable {vat_months:.1f}x its Jul-Dec average, about one month's net VAT), not from return due "
    "dates. Late-payment interest is 1% a month (VAT Act s.127, as cited in the table); the review does not re-compute "
    "the charge BD01 booked.", "Applied")
log("MEDIUM", "Cash", "LC margin excluded from liquidity",
    f"Restricted bank accounts (BD01 LC margin, {con_bs[LAST]['restricted_cash']:,.0f} BDT at 30 Jun) excluded from "
    "liquidity and runway; included in cash-flow cash (IAS 7).", CHECKPOINT)
log("MEDIUM", "Liquidity", "Cash credit terms not supplied",
    f"BD01 cash credit {cc_last:,.0f} BDT drawn from {m_y(debt_draws[0][0])}; limit, expiry and covenants absent. "
    "Treated as current (repayable within 12 months) and listed as a going-concern indicator, factually; no undrawn "
    "headroom counted; covenants not testable. Cash commentary leads with operating cash flow (playbook 5.3).", OPEN)
log("MEDIUM", "Budget", "BD03 unbudgeted; budget covers operating lines only",
    "Budget comparisons like-for-like on BD01 + BD02 budgeted accounts (operating lines, excluding intercompany), "
    "translated at actual average rates; BD03 listed as unbudgeted scope; no net-profit budget variance.", CHECKPOINT)
log("MEDIUM", "Taxonomy", "Department and account placements",
    "Production, Quality and Operations -> Operations; plant depreciation (a COGS account) shown in D&A, so gross "
    "profit is before depreciation; BD02's inventory change line kept in cost of sales; BD01's shared-services fee "
    "from BD03 (Other Income) and BD02's purchases from BD01 (COGS) -> intercompany, eliminated.", CHECKPOINT)
log("HIGH", "Seasonality", "Eid festival bonus and pre-Eid demand",
    "Salary accounts carry the company's note '" + "', '".join(sorted(set(f'{v} festival bonus' for v in eid_months.values())))
    + "' in " + ", ".join(m_y(p) for p in sorted(eid_months)) + "; revenue also peaks before each Eid. Spikes in "
    "those months are seasonal and explained, not red flags (listed separately on the Red Flags tab). Roster cost / GL "
    f"ratio excluding Eid months: " + ", ".join(f"{e} {v:.2f}x" for e, v in roster_ratio_ex_eid.items()) + ".")
log("MEDIUM", "KPI pack", "Manufacturing / distribution pack (Phase 0 config)",
    f"Inventory and cost of sales present, cost of sales {FYN['cogs'] / FYN['revenue']:.0%} of revenue -> manufacturing "
    "/ distribution pack: DSO, DIO, DPO, cash conversion cycle. Capacity utilisation and yield not available (no "
    "09_Operational_KPIs tab).", CHECKPOINT)
log("HIGH", "Standards", "One framework",
    "All three entities report under IFRS as adopted in Bangladesh (Financial Reporting Council); no cross-standard "
    "divergence adjustments needed. BD02's warehouse is an 11-month lease (rent in opex, IFRS 16 short-term exemption).")
log("HIGH", "Process", "Phase 1-2.5 run in the orchestrator thread",
    "Run directly rather than in a separate agent (allowed fallback in SKILL.md); the checkpoint still applied.")

FATE = {
    "02_CashBank_Position": "used - BD01 USD ERQ account translated at month-end spot (explained); LC margin restricted",
    "03_Headcount": "used for heads / hires / leavers - BD03 dates ambiguous, parsed DD/MM (MEDIUM, open)",
    "04_Revenue_Bookings": f"used as driver evidence - {len(excluded_bookings)} rows dated after 30 Jun 2026 excluded",
    "05_Budget_Forecast": "used - flagged: no BD03 budget; operating lines only",
    "07_Intercompany_Detail": "used - BD01 -> BD02 June differs from BD02's ledger (goods in transit)",
    "01_GL_TrialBalance": "used - interim pre-close TB; balances every month",
    "06_FX_Rates": "used - USD/BDT spot and average, 12 months",
    "00_Company_Config": "used - 3 entities, July fiscal year, BDT reporting",
}
for f_ in file_log:
    if f_["category"] in FATE:
        f_["fate"] = FATE[f_["category"]]

# ---------------------------------------------------------------- history hand-off (Phase 8b; consolidated, BDT)
hist_months = [{"period": p, "revenue": con_pl[p]["revenue"], "cogs": con_pl[p]["cogs"], "sm": con_pl[p]["sm"],
                "rd": con_pl[p]["rd"], "ga": con_pl[p]["ga"] + con_pl[p]["da"], "da": con_pl[p]["da"],
                "ga_ex_da": con_pl[p]["ga"],
                "other_income": con_pl[p]["int_inc"] + con_pl[p]["other_inc"] + max(con_pl[p]["fx"], 0) + con_pl[p]["ic"],
                "other_expense": (con_pl[p]["int_exp"] + con_pl[p]["other_exp"] + max(-con_pl[p]["fx"], 0)
                                  + con_pl[p]["one_time"] + con_pl[p]["wppf"] + con_pl[p]["tax"]),
                "net_income": con_pl[p]["net_income"]} for p in PERIODS]


def plan_bs(p, close=False):
    b = con_bs[p]
    ni_to_date = sum(con_pl[x]["net_income"] for x in PERIODS[:PERIODS.index(p) + 1])
    return {"period": p, "cash": b["cash"], "ar": b["ar"], "inventory": b["inventory"] + git[p],
            "prepaid": b["ait"] + b["prepaid"] + b["other_assets"], "ppe_cost": b["ppe"], "acc_dep": 0.0,
            "ppe_net": b["ppe"], "tax_payable": b["tax_prov"], "revolver": b["debt_st"], "term_loan": b["debt_lt"],
            "ap": b["ap"] + b["lc"] + b["accrued"] + b["vat"] + b["wppf_pay"] + b["other_liab"],
            "share_capital": b["apic"], "retained_earnings": b["re"] + b["cta"] - (0 if close else 0)}


history = {"module": "Review", "version": "1.0", "engagement": f"{FY}-FY", "entity": "Group",
           "entity_name": COMPANY, "currency": REPORTING,
           "framework": "IFRS (as adopted in Bangladesh)", "country": "Bangladesh", "periods": PERIODS,
           "monthly": hist_months,
           "closing_balance_sheet": dict(plan_bs(LAST), pre_close_tb_closed=True,
                                         retained_earnings_includes_cta=True),
           "monthly_balance_sheet": [plan_bs(p) for p in PERIODS],
           "account_map": [], "problems": [], "source": "consolidated by the cycle model (build_model.py)"}

model = {
    "meta": {"company": COMPANY, "fy": FY,
             "period_label": f"{FY}-FY", "income_year": INCOME_YEAR, "assessment_year": ASSESSMENT_YEAR,
             "start_text": day_text(START_DATE), "end_text": day_text(END_DATE),
             "period_text": f"FY{FY} (income year {INCOME_YEAR}: {day_text(START_DATE)} - {day_text(END_DATE)})",
             "currency": REPORTING, "fy_start_month": FY_START,
             "basis": "IFRS as adopted in Bangladesh (Financial Reporting Council) for all three entities; BD03's USD "
                      "books translated to BDT (current-rate method) and consolidated",
             "generated": date.today().isoformat(), "inputs_dir": inputs_dir, "outputs_dir": outputs_dir,
             "input_files": [os.path.basename(x) for x in brlib.list_input_files(inputs_dir)],
             "cadence": "Annual (first cycle; FY2026 backfilled in one batch)", "fx_source": sorted(fx_source),
             "tax_entries": TAX_ENTRIES, "tax_table_verified": wppf_e["verified_on"]},
    "entities": {e: {"name": NAME[e], "ccy": CCY[e], "std": STD[e], "country": cfg[e]["Country"]} for e in ENTITIES},
    "periods": PERIODS, "quarters": QUARTERS, "mon": MON, "h1": h1, "h2": h2,
    "fx": {f"{p}|{c}|{k}": v for (p, c, k), v in rate.items()}, "hist_rate": HIST,
    "pl_native": {f"{e}|{p}": dict(v) for (e, p), v in pl_nat.items()},
    "bs_native": {f"{e}|{p}": dict(v) for (e, p), v in bs_nat.items()},
    "ni_native": {f"{e}|{p}": v for (e, p), v in ni_nat.items()},
    "opening_bank": dict(opening_bank),
    "bank_native": {f"{e}|{p}": bank[(e, p)] for e in ENTITIES for p in PERIODS},
    "restricted_native": {f"{e}|{p}": restricted[(e, p)] for e in ENTITIES for p in PERIODS},
    "ic_gross_native": {f"{e}|{p}": max(pl_nat[(e, p)]["ic"], 0.0) for e in ENTITIES for p in PERIODS},
    "pl_lines": PL_LINES, "asset_lines": ASSET_LINES, "liab_lines": LIAB_LINES, "income_lines": sorted(INCOME_LINES),
    "acct_map": [{"entity": e, "code": c, "name": a["name"], "type": a["type"], "dept": a["dept"],
                  "line": pnl_line(e, c) if a["type"] in PNL_TYPES else bs_line(e, c), "std": STD[e],
                  "one_time": (e, c) in one_time_accts, "budgeted": (e, c) in bud_scope}
                 for (e, c), a in sorted(acct.items())],
    "budget_native": {f"{e}|{p}|{cat}": {k: v / fx(p, CCY[e], "avg") for k, v in budget[e][p][cat].items()}
                      for e in bud_entities for p in PERIODS for cat in BUD_CATS},
    "con_pl": con_pl, "ent_pl": ent_pl, "con_bs": con_bs, "ent_bs": ent_bs, "cf": cf, "cf_ent": cf_ent,
    "ic_eliminated": ic_eliminated, "ic_residual": ic_residual, "ic_balance": ic_bal, "git": git,
    "checks_summary": {"total": len(checks), "failed": failed},
    "budget": budget, "bud_fy": {**{e: {c: (bsum([e], c, PERIODS, "actual"), bsum([e], c, PERIODS, "budget"))
                                        for c in BUD_CATS} for e in bud_entities},
                                 "LFL": {c: (bsum(bud_entities, c, PERIODS, "actual"), bsum(bud_entities, c, PERIODS, "budget"))
                                         for c in BUD_CATS}},
    "bud02_feb_jun": bud02, "unbudgeted": unbudgeted, "no_budget_entities": no_budget_entities,
    "hc": hc, "depts": DEPTS, "gl_people": gl_people, "roster_ratio": roster_ratio,
    "roster_ratio_ex_eid": roster_ratio_ex_eid, "eid_months": eid_months, "date_order": order,
    "bookings": bookings, "top_customers": top_customers, "cust_entity": cust_entity, "gross_bookings": gross_bk,
    "top1": top1, "top5": top5, "churn_rows": churn_rows, "excluded_bookings": excluded_bookings,
    "const_ccy": const_ccy, "kpi": kpi, "fyn": FYN, "one_time_items": one_time_items,
    "runway": runway, "avg_fcf_q4": avg_fcf_q4, "cash_chg_h2": cash_chg_h2, "bd01_op_cf_h2": bd01_op_cf_h2,
    "gc_indicators": gc_indicators, "cur_assets": cur_assets, "cur_liab": cur_liab,
    "flags": flags, "explained": explained, "storylines": S, "jlog": jlog, "file_log": file_log,
    "debt_draws": debt_draws, "anomalies": anomalies, "max_fx_move": max(fx_moves), "spot_move": spot_move,
    "statutory": statutory, "tax_rates": {"wppf": wppf_e["value"]["rate"], "corp": corp["rate"],
                                          "turnover": tot["value"]["rate"], "wppf_id": wppf_e["id"],
                                          "corp_ids": corp["entries"], "turnover_id": tot["id"]},
    "vat": {"series": vat_series, "normal": vat_normal, "months": vat_months},
    "ait": ait, "lc": {"bdt": lc_last, "usd": lc_usd, "fx_loss_fy": fx_loss_fy},
    "erq": {"account": erq_name, "series": {p: list(v) for p, v in erq[erq_name].items()} if erq_name else {}},
    "repatriation_months": repat_months, "bd03_dso": bd03_dso,
}
legal = set()
detail_accts = sorted(set(people_accts) | set(one_time_accts))
model["raw"] = {
    "bookings": [{k: b[k] for k in ("entity", "date", "period", "customer", "deal", "type", "product", "region",
                                     "amount_native")} for b in bk],
    "roster": [{"entity": r["Entity Code"], "employee": r.get("Employee ID"), "dept": DEPT_GROUP.get(r["Department"], "Other"),
                "hire": pdate(r["Hire Date"], r["Entity Code"]), "term": pdate(r["Termination Date"], r["Entity Code"]),
                "fte": float(r.get("FTE %") or 1), "cost_native": float(r.get("Monthly Fully-Loaded Cost") or 0),
                "term_type": ("invol" if str(r.get("Termination Type")).lower().startswith("invol") else "vol")
                if r.get("Termination Date") else ""} for r in hc_rows],
    "gl_detail": [{"entity": e, "period": p, "account": c, "name": acct[(e, c)]["name"], "native": native[(e, p, c)],
                   "people": (e, c) in people_accts, "one_time": (e, c) in one_time_accts,
                   "eid": p in eid_months and (e, c) in people_accts} for (e, c) in detail_accts for p in PERIODS],
    "bank": bank_rows,
    "opening_bank": dict(opening_bank),
}
with open(os.path.join(HERE, "model.json"), "w", encoding="utf-8") as f:
    json.dump(model, f, indent=1, default=str)
eng_root = brlib.engagement_dir(f"{FY}-FY", create=True)
hpath = os.path.join(eng_root, "_handoff", "history.json")
brlib.safe_save(lambda p_: json.dump(history, open(p_, "w", encoding="utf-8"), indent=1, default=str), hpath)
brlib.append_manifest(eng_root, {"module": "Review", "version": "1.0", "step": "build_model (history hand-off)",
                                 "inputs": model["meta"]["input_files"], "outputs": ["_work/model.json",
                                                                                    "_handoff/history.json"],
                                 "result": "BUILT", "type": "⚙ Script"})

# ---------------------------------------------------------------- concise summary (never raw rows)
print(f"Checks: {len(checks) - len(failed)}/{len(checks)} pass")
print(f"IC eliminated FY {FYN['ic_eliminated']:,.0f}; residual by month " +
      ", ".join(f"{MON[p]} {v:,.0f}" for p, v in ic_residual.items() if abs(v) > 0.5))
for k in ("revenue", "gross_profit", "gm_pct", "opex", "ebit_pre", "one_time", "ebit", "ebitda", "adj_ebitda", "wppf",
          "pretax", "tax", "net_income", "op_cf_aug_jun", "op_cf_h2", "fcf_aug_jun", "financing_aug_jun", "fx_effect_cash",
          "fx_impact_revenue"):
    v = FYN[k]
    print(f"  FY {k:22} {v:>18,.3f}" if abs(v) < 2 else f"  FY {k:22} {v:>18,.0f}")
print(f"Jun cash {con_bs[LAST]['cash']:,.0f} (restricted {con_bs[LAST]['restricted_cash']:,.0f}); debt "
      f"{con_bs[LAST]['debt']:,.0f}; equity {con_bs[LAST]['total_equity']:,.0f}; CTA {con_bs[LAST]['cta']:,.0f}; "
      f"cash change Jan-Jun {cash_chg_h2:,.0f}")
for e, s in statutory.items():
    print(e, {k: (round(v) if isinstance(v, float) and abs(v) > 2 else v) for k, v in s.items()})
print(f"VAT {vat_months:.1f}x; AIT {ait}; LC USD {lc_usd:,.0f}; FX loss {fx_loss_fy:,.0f}; taka {spot_move:+.2%}")
print(f"Top1 {top_customers[0][0]} {top1:.1%}; top5 {top5:.1%}; excluded bookings {len(excluded_bookings)}; "
      f"Eid months {eid_months}; roster/GL {roster_ratio} ex-Eid {roster_ratio_ex_eid}")
print(f"Flags: {len(flags)} by storyline " + str({s: sum(f_['storyline'] == s for f_ in flags) for s in S}) +
      f"; explained (not flags): {len(explained)}")
print("GC indicators present: " + str([g[0] for g in gc_indicators if g[1]]))
for s, v in S.items():
    print(s, v["headline"])
print("Wrote", os.path.join(HERE, "model.json"), "and", hpath)
