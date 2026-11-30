"""Treasury module (6), feature 2: foreign-exchange exposure.

What a Bangladeshi importer / exporter owes and is owed in foreign currency, how much is hedged, what a fall in the
taka would cost, and whether each item is inside Bangladesh Bank's rules (config/bd-fx-rules.json, read from the
FEPD-1 consolidated circulars of July / August 2026).

Inputs (client Input/Treasury/):
  FX_Exposures.xlsx   Exposures tab (one row per import bill / LC, export bill / order, foreign loan, pool balance)
                      and Settings tab (blank: --make-template)
  Treasury_Setup.xlsx FX_Rates tab (spot rates to BDT) -- shared with the cash position
  the latest cash position (_handoff/treasury_position.json): foreign-currency bank balances count as assets

Output: <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_FX_Exposure_BDT.xlsx (formulas for open amounts,
buckets, BDT values, position by currency and bucket, and the depreciation stress) and _handoff/fx_exposure.json.

    python scripts/treasury/fx_exposure.py [--client X] [--as-of YYYY-MM-DD]
    python scripts/treasury/fx_exposure.py --make-template <path>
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

import argparse
import datetime as dt
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "report"))
import brlib  # noqa: E402
from cash_position import _paths, read_setup  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402
from statements import to_date  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
RULES = os.path.join(ROOT, "config", "bd-fx-rules.json")
ASSET_TYPES = ("Export receivable", "Export order", "Pool balance", "FC cash")
LIAB_TYPES = ("Import payable", "Import commitment", "Foreign loan")
TYPES = ASSET_TYPES[:3] + LIAB_TYPES
BUCKETS = [("Overdue", None, -1), ("0-30 days", 0, 30), ("31-90 days", 31, 90), ("91-180 days", 91, 180),
           ("181-365 days", 181, 365), ("Over 1 year", 366, None)]
COLS = ["ID", "Type", "Currency", "Amount", "Document date", "Due date", "Counterparty", "Reference", "Category",
        "Hedged amount", "Hedge rate", "Hedge type", "Usance interest rate", "Benchmark rate", "Notes"]
SETTINGS = [("as_of", None, "YYYY-MM-DD (default: the cash position's as-of date)"),
            ("exporter_category", "high_domestic_value_added",
             "ERQ category: high_domestic_value_added / high_import_content / ict_services / other_services"),
            ("cash_conversion_cycle_days", None, "the company's cash conversion cycle: caps raw-material usance"),
            ("stress_pcts", "0.05,0.10,0.15", "taka depreciation scenarios"),
            ("budget_rate_USD", None, "the rate the budget / plan assumed (optional, per currency: budget_rate_EUR ...)")]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def bucket(days):
    for name, lo, hi in BUCKETS:
        if (lo is None or days >= lo) and (hi is None or days <= hi):
            return name
    return BUCKETS[-1][0]


def add_months(d, n):
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    import calendar
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    rules = json.load(open(RULES, encoding="utf-8"))
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Exposures"
    ws.append(COLS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    dv = DataValidation(type="list", formula1='"' + ",".join(TYPES) + '"', allow_blank=True)
    cats = [k for k in rules["usance_days"] if k not in ("source", "cite")] + ["jute"]
    dc = DataValidation(type="list", formula1='"' + ",".join(cats) + '"', allow_blank=True)
    dh = DataValidation(type="list", formula1='"forward,swap,none"', allow_blank=True)
    for d_ in (dv, dc, dh):
        ws.add_data_validation(d_)
    for r in range(2, 202):
        dv.add(f"B{r}")
        dc.add(f"I{r}")
        dh.add(f"L{r}")
    for i, w in enumerate((10, 18, 9, 14, 13, 13, 24, 16, 24, 14, 11, 10, 12, 12, 40), start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    for k, v, note in SETTINGS:
        st.append([k, v, note])
    nt = wb.create_sheet("Notes")
    for line in ("Document date: shipment date for export bills (the 4-month repatriation clock starts here); bill of "
                 "lading / acceptance date for import bills; receipt date for pool balances; drawdown for loans.",
                 "Due date: when the money is expected to move.",
                 "Category (imports): the usance class in config/bd-fx-rules.json (e.g. industrial_raw_material, spares, "
                 "capital_machinery, commercial_without_lc). Exports of raw jute / jute goods: 'jute'.",
                 "Hedged amount: foreign currency covered by a forward contract (or swap) with the bank, at Hedge rate.",
                 "Usance interest rate / Benchmark rate: annual all-in rate on a deferred-payment import and the "
                 "benchmark (e.g. SOFR) -- the circular caps the mark-up at 3.00%."):
        nt.append([line])
    nt.column_dimensions["A"].width = 140
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_exposures(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    it = wb["Exposures"].iter_rows(values_only=True)
    hdr = [str(h).strip() if h else "" for h in next(it)]
    rows = []
    for r in it:
        d = dict(zip(hdr, r))
        if not d.get("Type") or d.get("Amount") in (None, ""):
            continue
        rows.append({"id": str(d.get("ID") or f"X{len(rows) + 1}"), "type": str(d["Type"]).strip(),
                     "currency": str(d.get("Currency") or "USD").strip().upper(), "amount": float(d["Amount"]),
                     "doc_date": to_date(d.get("Document date")) if d.get("Document date") else None,
                     "due_date": to_date(d.get("Due date")) if d.get("Due date") else None,
                     "counterparty": d.get("Counterparty"), "reference": d.get("Reference"),
                     "category": str(d.get("Category") or "").strip(), "hedged": float(d.get("Hedged amount") or 0),
                     "hedge_rate": d.get("Hedge rate"), "hedge_type": d.get("Hedge type"),
                     "usance_rate": d.get("Usance interest rate"), "benchmark": d.get("Benchmark rate"),
                     "notes": d.get("Notes")})
    st = {}
    if "Settings" in wb.sheetnames:
        for r in list(wb["Settings"].iter_rows(values_only=True))[1:]:
            if r and r[0]:
                st[str(r[0]).strip()] = r[1]
    return rows, st


def build(client=None, as_of=None):
    rules = json.load(open(RULES, encoding="utf-8"))
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    xp = os.path.join(tdir, "FX_Exposures.xlsx")
    if not os.path.exists(xp):
        raise SystemExit(f"[{MODULE}] no {xp}: create it with --make-template")
    exps, st = read_exposures(xp)
    _, fx, _ = read_setup(os.path.join(tdir, "Treasury_Setup.xlsx"))
    # latest cash position: its as-of date and foreign-currency balances
    pos = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", "treasury_position.json")))
    cp = json.load(open(pos[-1], encoding="utf-8")) if pos else None
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or (cp and cp["as_of"]) or dt.date.today())[:10])
    checks = []
    if cp:
        if cp["as_of"] != as_of.isoformat():
            checks.append(chk("Cash position date", "REVIEW", f"foreign-currency balances taken from the cash position "
                                                              f"of {cp['as_of']}, not {as_of}"))
        for a in cp["accounts"]:
            if a["currency"] != "BDT" and a.get("balance") and not a["restricted"]:
                exps.append({"id": a["id"], "type": "FC cash", "currency": a["currency"], "amount": float(a["balance"]),
                             "doc_date": None, "due_date": as_of, "counterparty": a["bank"], "reference": a["type"],
                             "category": "", "hedged": 0.0, "hedge_rate": None, "hedge_type": None, "usance_rate": None,
                             "benchmark": None, "notes": "from the cash position"})
    else:
        checks.append(chk("Cash position", "REVIEW", "no cash position: foreign-currency bank balances not included "
                                                     "(run cash_position.py first)"))
    bad_type = [e["id"] for e in exps if e["type"] not in TYPES + ("FC cash",)]
    if bad_type:
        checks.append(chk("Exposure types", "FAIL", f"unknown type on {', '.join(bad_type)}: use {', '.join(TYPES)}"))
    ccys = sorted({e["currency"] for e in exps})
    missing = [c for c in ccys if c not in fx]
    if missing:
        checks.append(chk("FX rates", "FAIL", f"no spot rate for {', '.join(missing)} (Treasury_Setup FX_Rates tab)"))

    # ---- per-exposure figures
    for e in exps:
        sign = 1 if e["type"] in ASSET_TYPES else -1
        e["sign"] = sign
        e["open"] = sign * (e["amount"] - e["hedged"])
        e["days"] = (e["due_date"] - as_of).days if e["due_date"] else 0
        e["bucket"] = bucket(e["days"])
        e["rate"] = fx.get(e["currency"], (None,))[0]
        e["open_bdt"] = e["open"] * e["rate"] if e["rate"] else None
    # ---- regulatory checks per item
    rep = rules["export_repatriation"]
    for e in exps:
        if e["type"] == "Export receivable":
            if not e["doc_date"]:
                checks.append(chk(f"{e['id']} shipment date", "FAIL", "no shipment (document) date: the 4-month "
                                                                      "repatriation deadline cannot be tracked", rep["cite"][:60]))
                continue
            jute = "jute" in (e["category"] + " " + str(e["notes"] or "")).lower()
            dl = e["doc_date"] + dt.timedelta(days=rep["jute_days"]) if jute else add_months(e["doc_date"], rep["general_months"])
            e["repatriation_deadline"] = dl.isoformat()
            left = (dl - as_of).days
            if left < 0:
                checks.append(chk(f"{e['id']} export proceeds overdue", "FAIL",
                                  f"{e['currency']} {e['amount']:,.2f} shipped {e['doc_date']:%d %b %Y}: repatriation "
                                  f"deadline {dl:%d %b %Y} passed {-left} days ago -- liable to action under the FER Act "
                                  "1947 unless Bangladesh Bank has extended it; the bank reports it as overdue EXP",
                                  "FEPD-1 Circular 26/2026 Part-A 8"))
            elif e["due_date"] and e["due_date"] > dl:
                checks.append(chk(f"{e['id']} payment terms beyond the deadline", "FAIL",
                                  f"expected {e['due_date']:%d %b %Y}, after the {dl:%d %b %Y} repatriation deadline: "
                                  "renegotiate terms or obtain Bangladesh Bank approval", "FEPD-1 Circular 26/2026 Part-A 8"))
            elif left <= 30:
                checks.append(chk(f"{e['id']} repatriation deadline near", "REVIEW",
                                  f"deadline {dl:%d %b %Y} in {left} days; chase the buyer", "FEPD-1 Circular 26/2026 Part-A 8"))
        if e["type"] in ("Import payable", "Import commitment") and e["category"]:
            lim = rules["usance_days"].get(e["category"])
            if lim is None:
                checks.append(chk(f"{e['id']} usance class", "REVIEW", f"category '{e['category']}' is not a usance "
                                                                       "class in config/bd-fx-rules.json"))
            else:
                ccc = st.get("cash_conversion_cycle_days")
                if e["category"] == "industrial_raw_material" and ccc:
                    lim = min(lim, int(ccc))
                if e["doc_date"] and e["due_date"]:
                    days = (e["due_date"] - e["doc_date"]).days
                    if days > lim:
                        checks.append(chk(f"{e['id']} usance period", "FAIL",
                                          f"{days} days from {e['doc_date']:%d %b %Y} to {e['due_date']:%d %b %Y}; the "
                                          f"limit for {e['category'].replace('_', ' ')} is {lim} days"
                                          + (" (cash conversion cycle)" if e["category"] == "industrial_raw_material" and ccc
                                             and int(ccc) < rules["usance_days"]["industrial_raw_material"] else ""),
                                          "FEPD-1 Circular 30/2026 Part-D 1"))
        if e["usance_rate"] not in (None, "") and e["benchmark"] not in (None, ""):
            cap = float(e["benchmark"]) + rules["usance_interest_markup"]["value"]
            if float(e["usance_rate"]) > cap + 1e-9:
                checks.append(chk(f"{e['id']} usance interest", "FAIL",
                                  f"{float(e['usance_rate']):.2%} all-in vs the cap of benchmark {float(e['benchmark']):.2%} "
                                  f"+ 3.00% = {cap:.2%}", "FEPD-1 Circular 30/2026 Part-D 2"))
        if e["type"] == "Pool balance" and e["doc_date"]:
            age = (as_of - e["doc_date"]).days
            lim = rules["pool_retention_days"]["value"]
            if age > lim:
                checks.append(chk(f"{e['id']} pool balance over 30 days", "FAIL",
                                  f"{e['currency']} {e['amount']:,.2f} received {e['doc_date']:%d %b %Y}, {age} days ago: "
                                  "above-quota pool balances not used for imports within 30 days must be encashed in Taka",
                                  "FEPD-1 Circular 30/2026"))
            elif age > lim - 7:
                checks.append(chk(f"{e['id']} pool balance near 30 days", "REVIEW",
                                  f"{age} days old: use it for an import payment or encash by "
                                  f"{e['doc_date'] + dt.timedelta(days=lim):%d %b %Y}", "FEPD-1 Circular 30/2026"))
        if e["hedge_type"] == "swap" and e["type"] == "Pool balance" and e["due_date"] and e["doc_date"]:
            if (e["due_date"] - as_of).days > rules["swap_max_days_pool"]["value"]:
                checks.append(chk(f"{e['id']} swap tenor", "FAIL", "FC-Taka swap against a 30-day pool longer than 30 days",
                                  "FEPD-1 Circular 26/2026 Part-Q 3"))
        if e["hedged"] > e["amount"] + 0.005:
            checks.append(chk(f"{e['id']} over-hedged", "FAIL", f"hedged {e['hedged']:,.2f} > exposure {e['amount']:,.2f}: "
                                                               "forward cover must match an underlying transaction"))

    # ---- position by currency and bucket
    position = {}
    for c in ccys:
        rows = [e for e in exps if e["currency"] == c]
        assets = sum(e["amount"] for e in rows if e["sign"] > 0)
        liabs = sum(e["amount"] for e in rows if e["sign"] < 0)
        hedged = sum(e["hedged"] for e in rows)
        net = sum(e["open"] for e in rows)
        rate = fx.get(c, (None,))[0]
        position[c] = {"assets": assets, "liabilities": liabs, "hedged": hedged, "net_open": net, "rate": rate,
                       "net_open_bdt": net * rate if rate else None,
                       "by_bucket": {b: sum(e["open"] for e in rows if e["bucket"] == b) for b, _, _ in BUCKETS}}
        near = sum(-e["open"] for e in rows if e["sign"] < 0 and e["days"] <= 90)
        near_gross = sum(e["amount"] for e in rows if e["sign"] < 0 and e["days"] <= 90)
        if near_gross and near / near_gross > 0.5 and net < 0:
            checks.append(chk(f"{c} payments due within 90 days largely unhedged", "REVIEW",
                              f"{near:,.0f} of {near_gross:,.0f} {c} due within 90 days has no forward cover, and the "
                              f"company is net short {abs(net):,.0f} {c}: unhedged bills are retired at the rate on the "
                              "day of lodgement -- consider forward cover with the AD bank",
                              "FEPD-1 Circular 30/2026 para 13(2)"))
    pcts = [float(x) for x in str(st.get("stress_pcts") or "0.05,0.10,0.15").split(",") if x.strip()]
    stress = {c: {f"{p:.0%}": (position[c]["net_open_bdt"] or 0) * p for p in pcts} for c in ccys if c != "BDT"}
    total_stress = {f"{p:.0%}": sum(stress[c][f"{p:.0%}"] for c in stress) for p in pcts}
    budget = {}
    for c in ccys:
        br = st.get(f"budget_rate_{c}")
        if br and position[c]["rate"]:
            budget[c] = {"budget_rate": float(br), "spot": position[c]["rate"],
                         "effect_bdt": position[c]["net_open"] * (position[c]["rate"] - float(br))}
            if budget[c]["effect_bdt"] < 0:
                checks.append(chk(f"{c} spot vs budget rate", "REVIEW",
                                  f"spot {position[c]['rate']:.2f} vs budget {float(br):.2f}: the open position already "
                                  f"costs {abs(budget[c]['effect_bdt']):,.0f} BDT more than the plan assumed"))
    cat = str(st.get("exporter_category") or "high_domestic_value_added")
    erq_pct = rules["erq_percent"].get(cat)
    erq = {c: sum(e["amount"] for e in exps if e["currency"] == c and e["type"] == "Export receivable") * (erq_pct or 0)
           for c in ccys}
    worst = min(total_stress.values()) if total_stress else 0
    checks.append(chk("Taka depreciation stress", "PASS" if worst >= 0 else "REVIEW",
                      "; ".join(f"{k} weaker taka: {v:+,.0f} BDT" for k, v in total_stress.items())
                      + ("" if worst >= 0 else " -- a loss: the company is net short foreign currency")))
    if not any(c["check"].startswith(("FX rates", "Exposure types")) for c in checks):
        checks.insert(0, chk("Exposures read", "PASS", f"{len(exps)} items in {', '.join(ccys)} (incl. "
                                                       f"{sum(1 for e in exps if e['type'] == 'FC cash')} FC bank balance(s))"))

    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "currency": "BDT", "exposures": [dict(e, doc_date=e["doc_date"] and e["doc_date"].isoformat(),
                                                                              due_date=e["due_date"] and e["due_date"].isoformat())
                                                                       for e in exps],
           "position": position, "stress": stress, "stress_total": total_stress, "budget": budget,
           "erq_expected": {"category": cat, "pct": erq_pct, "by_currency": erq}, "checks": checks,
           "rules_verified_on": rules["_meta"]["verified_on"], "stamp": module_stamp(MODULE, eng, as_of)}
    path = write_workbook(res, root, fx, pcts, rules)
    res["workbook"] = os.path.relpath(path, root)
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "fx_exposure.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "fx_exposure",
                                 "inputs": ["Input/Treasury/FX_Exposures.xlsx", "Input/Treasury/Treasury_Setup.xlsx"],
                                 "outputs": [res["workbook"], "_handoff/fx_exposure.json"], "type": "⚙ Script",
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def write_workbook(res, root, fx, pcts, rules):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    wb = openpyxl.Workbook()
    import tx_xl as X
    head, inp = PatternFill("solid", fgColor="1F3864"), X.INPUT_FILL
    fills = {"PASS": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C", "INFO": "EDEDED"}
    MONEY = "#,##0;(#,##0);-"

    def title(ws, t, note):
        ws["A1"], ws["A2"], ws["A3"] = f"{res['client']} -- {t}", note, f"As of {res['as_of']} | {res['stamp']}"
        ws["A1"].font, ws["A2"].font, ws["A3"].font = Font(bold=True, size=13), Font(italic=True, size=9), Font(size=8, color="7F7F7F")

    def hdr(ws, r, vals):
        for j, v in enumerate(vals, start=1):
            c = ws.cell(r, j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(wrap_text=True, horizontal="center")

    # Rates
    rt = wb.active
    rt.title = "Rates"
    title(rt, "Spot rates", "From Treasury_Setup FX_Rates (yellow). Stress scenarios below change only the Stress tab.")
    hdr(rt, 5, ["Currency", "Rate to BDT", "Date", "Source"])
    rrow = {}
    for k, (c, (rate, d, src)) in enumerate(sorted(fx.items()), start=6):
        rt.cell(k, 1, c)
        X.inp(rt.cell(k, 2, rate), rate)
        rt.cell(k, 3, str(d) if d else None)
        rt.cell(k, 4, src)
        rrow[c] = k
    rlast = 5 + len(fx)
    rt.cell(5, 6, "as-of").font = Font(bold=True)
    X.inp(rt.cell(6, 6), dt.date.fromisoformat(res["as_of"]), "dd mmm yyyy")
    rt.cell(5, 8, "Bucket").font = Font(bold=True)
    rt.cell(5, 9, "From day").font = Font(bold=True)
    for i, (bn, lo, hi) in enumerate([b for b in BUCKETS if b[1] is not None], start=6):
        rt.cell(i, 8, bn)
        X.inp(rt.cell(i, 9), lo, "0")
    nb_ = len([b for b in BUCKETS if b[1] is not None])
    bnames, blows = f"Rates!$H$6:$H${5 + nb_}", f"Rates!$I$6:$I${5 + nb_}"
    rt.column_dimensions["D"].width = 50

    # Exposures
    ws = wb.create_sheet("Exposures")
    title(ws, "Foreign-currency exposures", "Typed: the register (yellow). Formulas: sign, open amount, days, bucket, BDT.")
    H = ["ID", "Type", "Currency", "Amount", "Hedged", "Document date", "Due date", "Category", "Sign", "Open (FC)",
         "Days to due", "Bucket", "Rate", "Open (BDT)", "Repatriation deadline", "Counterparty / reference"]
    hdr(ws, 5, H)
    for k, e in enumerate(res["exposures"], start=6):
        vals = [e["id"], e["type"], e["currency"], e["amount"], e["hedged"],
                dt.date.fromisoformat(e["doc_date"]) if e["doc_date"] else None,
                dt.date.fromisoformat(e["due_date"]) if e["due_date"] else None, e["category"]]
        for j, v in enumerate(vals, start=1):
            c = ws.cell(k, j, v)
            if j in (4, 5):
                X.inp(c, v, "#,##0.00")
            if j in (6, 7):
                X.inp(c, v, "dd mmm yyyy")
        assets = ",".join(f'B{k}="{t}"' for t in ASSET_TYPES)
        ws.cell(k, 9, f"=IF(OR({assets}),1,-1)")
        ws.cell(k, 10, f"=I{k}*(D{k}-E{k})").number_format = "#,##0.00"
        ws.cell(k, 11, f'=IF(G{k}="",0,G{k}-Rates!$F$6)')
        ws.cell(k, 12, f'=IF(K{k}<0,"{BUCKETS[0][0]}",LOOKUP(K{k},{blows},{bnames}))')
        ws.cell(k, 13, f"=IFERROR(VLOOKUP(C{k},Rates!$A$6:$B${rlast},2,FALSE),0)")
        ws.cell(k, 14, f"=J{k}*M{k}").number_format = MONEY
        if e.get("repatriation_deadline"):
            ws.cell(k, 15, dt.date.fromisoformat(e["repatriation_deadline"])).number_format = "dd mmm yyyy"
        ws.cell(k, 16, " / ".join(str(x) for x in (e.get("counterparty"), e.get("reference")) if x))
    last = 5 + len(res["exposures"])
    for col, w in zip("ABCDEFGHIJKLMNOP", (11, 18, 9, 14, 12, 12, 12, 22, 6, 14, 8, 12, 9, 15, 13, 34)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A6"

    # Position by currency and bucket
    ps = wb.create_sheet("Position")
    title(ps, "Net open position by currency and due date", "SUMIFS over Exposures: positive = long (owed to the company), "
                                                            "negative = short (the company owes).")
    names = [b[0] for b in BUCKETS]
    hdr(ps, 5, ["Currency"] + names + ["Net open (FC)", "Rate", "Net open (BDT)", "Gross assets", "Gross liabilities", "Hedged"])
    ccys = [c for c in res["position"]]
    prow = {}
    for k, c in enumerate(ccys, start=6):
        prow[c] = k
        ps.cell(k, 1, c)
        for j, b in enumerate(names, start=2):
            ps.cell(k, j, f'=SUMIFS(Exposures!$J$6:$J${last},Exposures!$C$6:$C${last},$A{k},Exposures!$L$6:$L${last},"{b}")').number_format = "#,##0"
        n = 2 + len(names)
        ps.cell(k, n, f"=SUM({L(2)}{k}:{L(n - 1)}{k})").number_format = "#,##0"
        ps.cell(k, n + 1, f"=IFERROR(VLOOKUP(A{k},Rates!$A$6:$B${rlast},2,FALSE),0)")
        ps.cell(k, n + 2, f"={L(n)}{k}*{L(n + 1)}{k}").number_format = MONEY
        ps.cell(k, n + 3, f'=SUMIFS(Exposures!$D$6:$D${last},Exposures!$C$6:$C${last},$A{k},Exposures!$I$6:$I${last},1)').number_format = "#,##0"
        ps.cell(k, n + 4, f'=SUMIFS(Exposures!$D$6:$D${last},Exposures!$C$6:$C${last},$A{k},Exposures!$I$6:$I${last},-1)').number_format = "#,##0"
        ps.cell(k, n + 5, f'=SUMIFS(Exposures!$E$6:$E${last},Exposures!$C$6:$C${last},$A{k})').number_format = "#,##0"
    ps.column_dimensions["A"].width = 10

    # Stress
    sr = wb.create_sheet("Stress")
    title(sr, "Taka depreciation stress", "Effect on the BDT value of the net open position if the taka weakens by each "
                                          "percentage (negative = loss). Change the percentages in row 5.")
    hdr(sr, 5, ["Currency"] + [None] * len(pcts))
    for j, p in enumerate(pcts, start=2):
        X.inp(sr.cell(5, j), p, "0%")
    nb = 2 + len(names) + 2
    srow0 = 6
    for k, c in enumerate([c for c in ccys if c != "BDT"], start=srow0):
        sr.cell(k, 1, c)
        for j in range(2, 2 + len(pcts)):
            sr.cell(k, j, f"=Position!{L(nb)}{prow[c]}*{L(j)}$5").number_format = MONEY
    sl = srow0 + len([c for c in ccys if c != "BDT"])
    sr.cell(sl, 1, "Total").font = Font(bold=True)
    for j in range(2, 2 + len(pcts)):
        sr.cell(sl, j, f"=SUM({L(j)}{srow0}:{L(j)}{sl - 1})").number_format = MONEY

    # Checks and rules
    ck = wb.create_sheet("Checks")
    title(ck, "Checks", "Bangladesh Bank rules applied to each exposure (config/bd-fx-rules.json).")
    hdr(ck, 5, ["Check", "Result", "Detail", "Rule"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
        ck.cell(k, 4, c.get("rule"))
    ck.column_dimensions["A"].width, ck.column_dimensions["C"].width, ck.column_dimensions["D"].width = 44, 100, 30
    ru = wb.create_sheet("Rules")
    title(ru, "Rules used", f"Read from the Bangladesh Bank circulars; verified {rules['_meta']['verified_on']}.")
    r = 5
    for k, v in rules.items():
        if k.startswith("_"):
            continue
        ru.cell(r, 1, k).font = Font(bold=True)
        ru.cell(r, 2, json.dumps({a: b for a, b in v.items() if a not in ("cite", "source")}))
        ru.cell(r, 3, rules["_meta"]["sources"].get(v.get("source"), v.get("source")))
        ru.cell(r, 4, v.get("cite"))
        r += 1
    for col, w in zip("ABCD", (24, 60, 50, 90)):
        ru.column_dimensions[col].width = w
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_FX_Exposure_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return brlib.safe_save(wb.save, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    ap.add_argument("--make-template", metavar="PATH")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[{MODULE}] wrote", make_template(a.make_template))
        return 0
    res, root = build(a.client, a.as_of)
    for c, p in res["position"].items():
        print(f"[{MODULE}] {c}: net open {p['net_open']:+,.0f} ({(p['net_open_bdt'] or 0):+,.0f} BDT)")
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    print(f"[{MODULE}] workbook {os.path.join(root, res['workbook'])}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
