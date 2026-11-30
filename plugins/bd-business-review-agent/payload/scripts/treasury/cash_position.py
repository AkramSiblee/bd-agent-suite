"""Treasury module (6): cash position from bank statements, and actual cash against the 13-week forecast.

Inputs, in the client's Input folder (separate from the Review's one file per cycle):
  Input/Treasury/Treasury_Setup.xlsx   Accounts register, FX rates, settings (blank: --make-template)
  Input/Treasury/statements/*          bank statements: Excel, CSV or text-layer PDF, any number of accounts
  Input/Treasury/_categories.json      optional: {"narration text": "category"} corrections

What it does:
  * reads every statement, checks the running balance row by row, matches it to an account in the register;
  * position at the as-of date per account: balance, currency, BDT equivalent, restricted (LC margin, lien, FDR
    under lien) or available; totals against the minimum cash;
  * bank concentration (share of available cash at each bank) against the firm's limit;
  * idle cash: balances in accounts that earn nothing (current accounts) above N days of the company's payments;
  * every transaction categorised into the 13-week cash flow's categories (internal transfers between the client's
    own accounts matched and excluded), weekly actuals, and -- if a 13-week forecast covers those weeks -- forecast
    against actual by category with the forecast accuracy.

Writes <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Cash_Position_<CCY>.xlsx (formulas for every total,
conversion, share and variance) and _handoff/treasury_position.json.

    python scripts/treasury/cash_position.py [--client X] [--as-of YYYY-MM-DD] [--cash13 <engagement>]
    python scripts/treasury/cash_position.py --make-template <path>
Exit 0 = no FAIL checks, 1 = FAIL, 2 = bad input.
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
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "report"))
import brlib  # noqa: E402
from statements import read_statement  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
CATS = os.path.join(ROOT, "config", "treasury-categories.json")
ACCOUNT_TYPES = ["CD (current)", "SND (short notice)", "STD", "Savings", "FDR", "Margin (LC / guarantee)",
                 "OD / CC (overdraft)", "FC (ERQ / FCAD)", "Other"]
NON_INTEREST = ("cd", "current", "margin")
# categories the 13-week forecast does not have, and the forecast line they belong to
FORECAST_LINE = {"Bank charges and duties": "Other operating", "Interest received": "Other receipts",
                 # a bank statement cannot tell an old invoice from a new one: compare these as one line each
                 "Collections - opening receivables": "Customer collections",
                 "Collections - new sales": "Customer collections",
                 "Suppliers - opening payables": "Supplier payments", "Suppliers - new purchases": "Supplier payments"}


def is_operating(p):
    """Operating cash accounts the 13-week forecast models: BDT, unrestricted, not an overdraft / cash-credit line
    (the forecast carries the line separately), with a statement."""
    t = p["type"].lower()
    return (p["currency"] == "BDT" and not p["restricted"] and bool(p.get("first"))
            and not ("od" in t.split() or "overdraft" in t or "cc" in t.split() or "cash credit" in t))


def fline(cat):
    return FORECAST_LINE.get(cat, cat)
SETTINGS = [("as_of", None, "YYYY-MM-DD (default: latest statement date)"),
            ("min_cash", None, "minimum operating cash the company keeps (BDT)"),
            ("concentration_limit", 0.40, "most of the available cash allowed at one bank (share)"),
            ("idle_days", 30, "cash in non-interest accounts above this many days of payments is idle"),
            ("cash13_engagement", None, "13-week forecast engagement to compare with (default: the latest)")]


def chk(name, result, detail):
    return {"check": name, "result": result, "detail": detail}


# ------------------------------------------------------------------------------------------------ setup
def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    head, yellow = PatternFill("solid", fgColor="D9E1F2"), PatternFill("solid", fgColor="FFF2CC")

    def sheet(name, hdr, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = name
        ws.append(hdr)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), head
        for i in range(1, len(hdr) + 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 22
        return ws
    ws = sheet("Accounts", ["Account ID", "Bank", "Branch", "Type", "Account no (last 4)", "Currency", "Restricted",
                            "Restriction note", "Interest rate", "Statement file contains"], first=True)
    dv = DataValidation(type="list", formula1='"' + ",".join(ACCOUNT_TYPES) + '"', allow_blank=True)
    dy = DataValidation(type="list", formula1='"yes,no"', allow_blank=True)
    ws.add_data_validation(dv)
    ws.add_data_validation(dy)
    for r in range(2, 22):
        dv.add(f"D{r}")
        dy.add(f"G{r}")
    ws = sheet("FX_Rates", ["Currency", "Rate to BDT", "Date", "Source"])
    ws.append(["USD", None, None, "Bangladesh Bank / authorised dealer bank rate on the as-of date"])
    ws = sheet("Settings", ["Key", "Value", "Notes"])
    for k, v, note in SETTINGS:
        ws.append([k, v, note])
        ws.cell(ws.max_row, 2).fill = yellow
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_setup(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(name):
        it = wb[name].iter_rows(values_only=True)
        hdr = [str(h).strip() if h else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and any(v not in (None, "") for v in r)]
    accts = []
    for r in rows("Accounts"):
        if not r.get("Account ID"):
            continue
        accts.append({"id": str(r["Account ID"]).strip(), "bank": str(r.get("Bank") or "").strip(),
                      "branch": r.get("Branch"), "type": str(r.get("Type") or "").strip(),
                      "last4": re.sub(r"\D", "", str(r.get("Account no (last 4)") or ""))[-4:],
                      "currency": str(r.get("Currency") or "BDT").strip().upper(),
                      "restricted": str(r.get("Restricted") or "").strip().lower() in ("yes", "y", "true", "1"),
                      "restriction": r.get("Restriction note"), "rate": r.get("Interest rate"),
                      "file_hint": str(r.get("Statement file contains") or "").strip()})
    fx = {"BDT": (1.0, None, "reporting currency")}
    for r in rows("FX_Rates"):
        if r.get("Currency") and r.get("Rate to BDT") not in (None, ""):
            fx[str(r["Currency"]).strip().upper()] = (float(r["Rate to BDT"]), r.get("Date"), r.get("Source"))
    st = {str(r["Key"]).strip(): r.get("Value") for r in rows("Settings") if r.get("Key")}
    return accts, fx, st


# ------------------------------------------------------------------------------------------------ categorise
def categorise(txns, client_rules):
    rules = json.load(open(CATS, encoding="utf-8"))
    over = {k.lower(): v for k, v in (client_rules or {}).items()}
    for t in txns:
        d = t["description"].lower()
        hit = next((v for k, v in over.items() if k in d), None)
        if hit:
            t["category"], t["cat_basis"] = hit, "client correction"
            continue
        side = "credits" if t["credit"] else "debits"
        for cat, words in rules[side]:
            if any(w in d for w in words):
                t["category"], t["cat_basis"] = cat, "keyword"
                break
        else:
            t["category"] = rules["default_credit"] if t["credit"] else rules["default_debit"]
            t["cat_basis"] = "default (no keyword)"


def match_internal(txns):
    """A debit in one of the client's accounts and a credit of the same amount in another within one day are a
    transfer between own accounts: both are marked internal and left out of receipts and payments."""
    debits = [t for t in txns if t["debit"] and t["category"] != "Internal transfer"]
    credits = [t for t in txns if t["credit"] and t["category"] != "Internal transfer"]
    used = set()
    n = 0
    for d in debits:
        for c in credits:
            if id(c) in used or c["account"] == d["account"] or abs(c["credit"] - d["debit"]) > 0.005:
                continue
            if abs((c["date"] - d["date"]).days) <= 1 and c["currency"] == d["currency"]:
                d["category"] = c["category"] = "Internal transfer"
                d["cat_basis"], c["cat_basis"] = f"matched with {c['account']}", f"matched with {d['account']}"
                used.add(id(c))
                n += 1
                break
    return n


# ------------------------------------------------------------------------------------------------ build
def build(client=None, as_of=None, cash13=None):
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    setup_p = os.path.join(tdir, "Treasury_Setup.xlsx")
    if not os.path.exists(setup_p):
        raise SystemExit(f"[{MODULE}] no {setup_p}. Create it with --make-template and fill in the Accounts tab.")
    accts, fx, st = read_setup(setup_p)
    checks = []
    files = sorted(f for f in glob.glob(os.path.join(tdir, "statements", "*"))
                   if os.path.splitext(f)[1].lower() in (".xlsx", ".xlsm", ".csv", ".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff")
                   and not os.path.basename(f).startswith(("~$", "_", ".")))
    if not files:
        raise SystemExit(f"[{MODULE}] no statements in {os.path.join(tdir, 'statements')}")
    by_acct = {a["id"]: [] for a in accts}
    stmt_info = []
    for f in files:
        s = read_statement(f)
        base = os.path.basename(f)
        if not s:
            checks.append(chk(f"Statement {base}", "FAIL", "not recognised as a bank statement (no Date / Particulars / "
                                                           "Balance header); for a scan, check OCR is installed (python scripts/ocr.py <file>) "
                                                           "or ask for the bank's Excel / CSV export"))
            continue
        acct = next((a for a in accts if a["file_hint"] and a["file_hint"].lower() in base.lower()), None) or \
            next((a for a in accts if a["last4"] and s["account_hint"] == a["last4"]), None) or \
            next((a for a in accts if a["last4"] and a["last4"] in base), None)
        if not acct:
            checks.append(chk(f"Statement {base}", "FAIL", f"no account in the register matches (account no. ending "
                                                           f"{s['account_hint'] or 'not found'}); add it to the Accounts tab"))
            continue
        for lvl, msg in s["checks"]:
            checks.append(chk(f"{acct['id']} ({base}): {stmt_check_name(msg)}", lvl, msg))
        if s["currency_hint"] != acct["currency"] and s["currency_hint"] != "BDT":
            checks.append(chk(f"{acct['id']} currency", "REVIEW", f"statement says {s['currency_hint']}, register "
                                                                  f"says {acct['currency']}"))
        by_acct[acct["id"]].append(s)
        stmt_info.append({"file": base, "account": acct["id"], "start": s["start"].isoformat(),
                          "end": s["end"].isoformat(), "opening": s["opening"], "closing": s["closing"],
                          "rows": len(s["rows"]), "format": s["source_format"]})
    ends = [s["end"] for ss in by_acct.values() for s in ss]
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or max(ends))[:10])

    # ---- transactions and balances per account
    txns, pos = [], []
    for a in accts:
        ss = sorted(by_acct[a["id"]], key=lambda s: s["start"])
        if not ss:
            checks.append(chk(f"{a['id']} statement", "FAIL", "no statement for this account: its balance is unknown"))
            pos.append(dict(a, balance=None, stmt_end=None))
            continue
        for k in range(1, len(ss)):
            gap = (ss[k]["start"] - ss[k - 1]["end"]).days
            if gap > 1 or abs(ss[k]["opening"] - ss[k - 1]["closing"]) > 0.5:
                checks.append(chk(f"{a['id']} statements join", "FAIL",
                                  f"{ss[k - 1]['end']} closing {ss[k - 1]['closing']:,.2f} vs {ss[k]['start']} opening "
                                  f"{ss[k]['opening']:,.2f}: a statement period is missing"))
        bal = ss[0]["opening"]
        for s in ss:
            for r in s["rows"]:
                if r["date"] > as_of:
                    continue
                txns.append(dict(r, account=a["id"], bank=a["bank"], currency=a["currency"]))
                bal = r["balance"] if r["balance"] is not None else bal + r["credit"] - r["debit"]
        last = max(s["end"] for s in ss)
        if last < as_of:
            checks.append(chk(f"{a['id']} statement up to date", "REVIEW",
                              f"statement ends {last:%d %b %Y}, {(as_of - last).days} day(s) before the as-of date: "
                              "later transactions are not in the position"))
        pos.append(dict(a, balance=bal, stmt_end=last.isoformat(), first=ss[0]["start"].isoformat(),
                        opening=ss[0]["opening"]))
    client_rules = {}
    cr_p = os.path.join(tdir, "_categories.json")
    if os.path.exists(cr_p):
        client_rules = json.load(open(cr_p, encoding="utf-8"))
    categorise(txns, client_rules)
    n_int = match_internal(txns)

    # ---- position
    missing_fx = sorted({p["currency"] for p in pos if p["currency"] not in fx})
    if missing_fx:
        checks.append(chk("FX rates", "FAIL", f"no rate to BDT for {', '.join(missing_fx)} (FX_Rates tab)"))
    for p in pos:
        rate = fx.get(p["currency"], (None,))[0]
        p["fx"] = rate
        p["bdt"] = p["balance"] * rate if p["balance"] is not None and rate else None
        is_od = "od" in p["type"].lower() or "overdraft" in p["type"].lower()
        p["available_bdt"] = 0.0 if (p["restricted"] or p["bdt"] is None or (is_od and p["bdt"] < 0)) else p["bdt"]
    total = sum(p["bdt"] or 0 for p in pos)
    avail = sum(p["available_bdt"] for p in pos)
    restricted = sum(p["bdt"] or 0 for p in pos if p["restricted"])
    min_cash = float(st.get("min_cash") or 0)
    if min_cash:
        checks.append(chk("Available cash at or above the minimum", "PASS" if avail >= min_cash else "FAIL",
                          f"available {avail:,.0f} BDT vs minimum {min_cash:,.0f}"))
    banks = {}
    for p in pos:
        banks[p["bank"]] = banks.get(p["bank"], 0.0) + p["available_bdt"]
    lim = float(st.get("concentration_limit") or 0.4)
    conc = {b: (v / avail if avail else 0.0) for b, v in banks.items()}
    over = {b: s for b, s in conc.items() if s > lim}
    checks.append(chk("Bank concentration", "PASS" if not over else "REVIEW",
                      "no bank holds more than " + f"{lim:.0%} of available cash" if not over else
                      "; ".join(f"{b} holds {s:.0%} of available cash (limit {lim:.0%})" for b, s in over.items())
                      + ": if that bank froze payments, the company could not pay its bills"))
    # idle cash: non-interest accounts above idle_days of average daily payments
    ext = [t for t in txns if t["category"] != "Internal transfer"]
    span = max(1, (as_of - min(t["date"] for t in txns)).days + 1) if txns else 1
    daily_pay = sum(t["debit"] * (fx.get(t["currency"], (1,))[0] or 1) for t in ext if t["debit"]) / span
    idle_days = float(st.get("idle_days") or 30)
    need = daily_pay * idle_days
    nonint = [p for p in pos if any(w in p["type"].lower() for w in NON_INTEREST) and not p["restricted"]
              and (p["bdt"] or 0) > 0]
    nonint_bal = sum(p["bdt"] for p in nonint)
    idle = max(0.0, nonint_bal - need)
    checks.append(chk("Idle cash in non-interest accounts", "PASS" if idle < 1 else "REVIEW",
                      f"current-account balances {nonint_bal:,.0f} BDT vs {idle_days:.0f} days of payments "
                      f"({need:,.0f}); " + ("nothing idle" if idle < 1 else
                                            f"{idle:,.0f} BDT could earn interest (SND or a short FDR)")))
    defaults = [t for t in ext if t["cat_basis"].startswith("default")]
    checks.append(chk("Transactions categorised by keyword", "PASS" if not defaults else "REVIEW",
                      f"{len(ext)} transactions, {n_int} internal transfer pair(s) excluded; "
                      + (f"{len(defaults)} by default (no keyword), e.g. "
                         + "; ".join(f"'{t['description'][:40]}'" for t in defaults[:4])
                         + " -- correct in Input/Treasury/_categories.json" if defaults else "all by keyword or correction")))

    # ---- forecast vs actual (13-week cash flow)
    fva = forecast_vs_actual(outputs, cash13 or st.get("cash13_engagement"), txns, pos, fx, as_of)
    if fva:
        checks += fva["checks"]
    else:
        checks.append(chk("Forecast vs actual", "INFO", "no 13-week forecast covering the statement weeks"))

    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "currency": "BDT", "accounts": pos, "statements": stmt_info,
           "fx": {k: {"rate": v[0], "date": str(v[1]) if v[1] else None, "source": v[2]} for k, v in fx.items()},
           "totals": {"total_bdt": total, "available_bdt": avail, "restricted_bdt": restricted, "min_cash": min_cash,
                      "idle_bdt": idle, "daily_payments_bdt": daily_pay},
           "concentration": conc, "concentration_limit": lim, "forecast_vs_actual": fva and {k: v for k, v in fva.items()
                                                                                               if k != "checks"},
           "transactions": [dict(t, date=t["date"].isoformat()) for t in txns], "checks": checks,
           "stamp": module_stamp(MODULE, eng, as_of)}
    path = write_workbook(res, root)
    res["workbook"] = os.path.relpath(path, root)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "treasury_position.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "cash_position",
                                 "inputs": ["Input/Treasury/Treasury_Setup.xlsx"] + [f"Input/Treasury/statements/{s['file']}"
                                                                                       for s in stmt_info],
                                 "outputs": [res["workbook"], "_handoff/treasury_position.json"], "type": "⚙ Script",
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def _paths(client):
    prev = os.environ.get("BR_CLIENT")
    os.environ["BR_CLIENT"] = client
    try:
        return brlib.resolve_paths()
    finally:
        if prev is None:
            os.environ.pop("BR_CLIENT", None)
        else:
            os.environ["BR_CLIENT"] = prev


def forecast_vs_actual(outputs, eng, txns, pos, fx, as_of):
    cands = ([os.path.join(outputs, eng, "_handoff", "cash13.json")] if eng else
             sorted(glob.glob(os.path.join(outputs, "*", "_handoff", "cash13.json")), key=os.path.getmtime))
    cands = [c for c in cands if os.path.exists(c)]
    if not cands:
        return None
    c13 = json.load(open(cands[-1], encoding="utf-8"))
    weeks = [dt.date.fromisoformat(w) for w in c13["weeks"]]
    # weeks fully covered by every operating BDT account's statements
    op = [p for p in pos if is_operating(p)]
    if not op:
        return None
    cov_from = max(dt.date.fromisoformat(p["first"]) for p in op)
    cov_to = min(dt.date.fromisoformat(p["stmt_end"]) for p in op)
    covered = [i for i, w in enumerate(weeks) if w >= cov_from and w + dt.timedelta(days=6) <= min(cov_to, as_of)]
    if not covered:
        return None
    rec_lines = list(dict.fromkeys(fline(c) for c in c13["categories"]["receipts"]))
    dis_lines = list(dict.fromkeys(fline(c) for c in c13["categories"]["disbursements"]))
    cats = rec_lines + dis_lines
    fc = c13["scenarios"]["Base"]
    rows = []
    for i in covered:
        w0, w1 = weeks[i], weeks[i] + dt.timedelta(days=6)
        wk = [t for t in txns if w0 <= t["date"] <= w1 and t["currency"] == "BDT" and t["category"] != "Internal transfer"
              and t["account"] in {p["id"] for p in op}]
        act = {cat: sum(t["credit"] - t["debit"] if cat in rec_lines else t["debit"] - t["credit"]
                        for t in wk if fline(t["category"]) == cat) for cat in cats}
        other = [t for t in wk if fline(t["category"]) not in cats]
        act_rec = sum(act[c] for c in rec_lines) + sum(t["credit"] for t in other)
        act_dis = sum(act[c] for c in dis_lines) + sum(t["debit"] for t in other)
        bal = 0.0
        for p in op:
            b = p["opening"]
            for t in sorted((t for t in txns if t["account"] == p["id"]), key=lambda t: t["date"]):
                if t["date"] <= w1:
                    b = t["balance"] if t["balance"] is not None else b + t["credit"] - t["debit"]
            bal += b
        rows.append({"week": i + 1, "start": w0.isoformat(), "end": w1.isoformat(),
                     "forecast": {c: sum(fc["by_category"][k][i + 1] for k in fc["by_category"] if fline(k) == c)
                                  for c in cats},
                     "receipt_lines": rec_lines,
                     "actual": act, "other_actual": {"receipts": sum(t["credit"] for t in other),
                                                     "disbursements": sum(t["debit"] for t in other)},
                     "forecast_receipts": fc["weekly"]["receipts"][i + 1], "actual_receipts": act_rec,
                     "forecast_disbursements": fc["weekly"]["disbursements"][i + 1], "actual_disbursements": act_dis,
                     "forecast_closing": fc["weekly"]["closing"][i + 1], "actual_closing": bal})
    fr = sum(r["forecast_receipts"] for r in rows)
    ar = sum(r["actual_receipts"] for r in rows)
    fd = sum(r["forecast_disbursements"] for r in rows)
    ad = sum(r["actual_disbursements"] for r in rows)
    acc_r = 1 - abs(ar - fr) / fr if fr else None
    acc_d = 1 - abs(ad - fd) / fd if fd else None
    worst = max(rows, key=lambda r: abs(r["actual_closing"] - r["forecast_closing"]))
    out = {"engagement": c13["engagement"], "weeks": rows, "receipts_accuracy": acc_r, "disbursements_accuracy": acc_d,
           "checks": []}
    # a total can hide a bad week: flag the worst single week too
    wk_acc = [(r["week"], 1 - abs(r["actual_receipts"] - r["forecast_receipts"]) / r["forecast_receipts"])
              for r in rows if r["forecast_receipts"]]
    worst_r = min(wk_acc, key=lambda x: x[1]) if wk_acc else None
    out["receipts_worst_week"] = worst_r
    ok_r = acc_r is not None and acc_r >= 0.9 and (worst_r is None or worst_r[1] >= 0.9)
    out["checks"].append(chk("Forecast vs actual: receipts", "PASS" if ok_r else "REVIEW",
                             (f"weeks {rows[0]['week']}-{rows[-1]['week']} of {c13['engagement']}: actual {ar:,.0f} vs "
                              f"forecast {fr:,.0f} ({acc_r:.0%} accurate overall"
                              + (f"; worst week {worst_r[0]}: {worst_r[1]:.0%}" if worst_r else "") + ")")
                             if acc_r is not None else "no forecast receipts"))
    out["checks"].append(chk("Forecast vs actual: payments", "PASS" if acc_d is not None and acc_d >= 0.9 else "REVIEW",
                             f"actual {ad:,.0f} vs forecast {fd:,.0f} ({acc_d:.0%} accurate)" if acc_d is not None else
                             "no forecast payments"))
    out["checks"].append(chk("Forecast vs actual: closing cash",
                             "PASS" if abs(worst["actual_closing"] - worst["forecast_closing"]) <= 0.1 * max(1, abs(worst["forecast_closing"])) else "REVIEW",
                             f"largest gap week {worst['week']} ({worst['start']}): actual {worst['actual_closing']:,.0f} vs "
                             f"forecast {worst['forecast_closing']:,.0f}; roll the 13-week forecast forward from actual cash"))
    return out


# ------------------------------------------------------------------------------------------------ workbook
def write_workbook(res, root):
    """Formula-driven: statement balances, rates, settings and the 13-week forecast figures are inputs; statement
    lines are data (Transactions); the operating-account test, availability, totals, bank shares, the forecast week
    of each transaction, actuals and the actual closing cash per week are formulas."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    import tx_xl as X
    wb = openpyxl.Workbook()
    head = PatternFill("solid", fgColor="1F3864")
    fills = {"PASS": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C", "INFO": "EDEDED"}
    MONEY = "#,##0;(#,##0);-"

    def title(ws, t, note):
        ws["A1"], ws["A2"], ws["A3"] = f"{res['client']} -- {t}", note, f"As of {res['as_of']} | BDT | {res['stamp']}"
        ws["A1"].font, ws["A2"].font, ws["A3"].font = Font(bold=True, size=13), Font(italic=True, size=9), Font(size=8, color="7F7F7F")

    def hdr(ws, r, vals, c0=1):
        for j, v in enumerate(vals, start=c0):
            c = ws.cell(r, j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(wrap_text=True, horizontal="center")

    expect = []
    # Position
    ws = wb.active
    ws.title = "Position"
    title(ws, "Cash position", "Balances from the bank statements (blue on yellow) at the as-of date; conversion, "
                               "availability, totals and bank shares are formulas.")
    hdr(ws, 5, ["Account", "Bank", "Type", "No.", "Currency", "Balance", "Rate to BDT", "BDT", "Restricted", "Available BDT",
                "Statement to", "Statement from", "Opening balance", "Operating (forecast) account"])
    r0 = 6
    for k, p in enumerate(res["accounts"]):
        r = r0 + k
        for j, v in enumerate((p["id"], p["bank"], p["type"], p["last4"], p["currency"]), start=1):
            ws.cell(r, j, v)
        X.inp(ws.cell(r, 6), p["balance"], "#,##0.00")
        X.inp(ws.cell(r, 7), p["fx"], "0.0000")
        ws.cell(r, 8, f"=IF(F{r}=\"\",0,F{r}*G{r})").number_format = MONEY
        X.inp(ws.cell(r, 9), "yes" if p["restricted"] else "no")
        X.f(ws.cell(r, 10), f'=IF(I{r}="yes",0,IF(OR(ISNUMBER(SEARCH(" od "," "&LOWER(C{r})&" ")),'
                            f'ISNUMBER(SEARCH("overdraft",C{r}))),MAX(0,H{r}),H{r}))', MONEY)
        ws.cell(r, 11, p["stmt_end"])
        X.inp(ws.cell(r, 12), p.get("first") or None)
        X.inp(ws.cell(r, 13), p.get("opening"), "#,##0.00")
        X.f(ws.cell(r, 14), f'=AND(E{r}="BDT",I{r}="no",L{r}<>"",NOT(ISNUMBER(SEARCH(" od "," "&LOWER(C{r})&" "))),'
                            f'NOT(ISNUMBER(SEARCH("overdraft",C{r}))),NOT(ISNUMBER(SEARCH(" cc "," "&LOWER(C{r})&" "))),'
                            f'NOT(ISNUMBER(SEARCH("cash credit",C{r}))))')
        expect.append(("Position", f"N{r}", is_operating(p), f"{p['id']} operating"))
    rl = r0 + len(res["accounts"]) - 1
    rt = rl + 2
    ws.cell(rt, 1, "Total cash (BDT)").font = Font(bold=True)
    ws.cell(rt, 8, f"=SUM(H{r0}:H{rl})").number_format = MONEY
    ws.cell(rt, 10, f"=SUM(J{r0}:J{rl})").number_format = MONEY
    ws.cell(rt + 1, 1, "Restricted (LC margin, lien, FDR under lien)")
    ws.cell(rt + 1, 8, f'=SUMIF(I{r0}:I{rl},"yes",H{r0}:H{rl})').number_format = MONEY
    ws.cell(rt + 2, 1, "Minimum cash (setting)")
    X.inp(ws.cell(rt + 2, 10), res["totals"]["min_cash"], MONEY)
    ws.cell(rt + 3, 1, "Available cash above the minimum").font = Font(bold=True)
    ws.cell(rt + 3, 10, f"=J{rt}-J{rt + 2}").number_format = MONEY
    for key, cell in (("cash_bdt", f"H{rt}"), ("available_bdt", f"J{rt}"), ("restricted_bdt", f"H{rt + 1}")):
        if res["totals"].get(key) is not None:
            expect.append(("Position", cell, res["totals"][key], key))
    rb = rt + 5
    hdr(ws, rb, ["Bank", "Available BDT", "Share", "Limit", "Over limit?"])
    for k, b in enumerate(sorted(res["concentration"])):
        r = rb + 1 + k
        ws.cell(r, 1, b)
        ws.cell(r, 2, f'=SUMIF(B{r0}:B{rl},A{r},J{r0}:J{rl})').number_format = MONEY
        ws.cell(r, 3, f"=IF($J${rt}=0,0,B{r}/$J${rt})").number_format = "0%"
        X.inp(ws.cell(r, 4), res["concentration_limit"], "0%")
        ws.cell(r, 5, f'=IF(C{r}>D{r},"OVER","")')
    for col, w in zip("ABCDEFGHIJKLMN", (16, 22, 20, 7, 9, 16, 11, 16, 10, 16, 12, 12, 14, 10)):
        ws.column_dimensions[col].width = w
    acc_rng = lambda c: f"Position!${c}${r0}:${c}${rl}"  # noqa: E731

    # Checks
    ck = wb.create_sheet("Checks")
    title(ck, "Checks", "Statement integrity, coverage and treasury flags.")
    hdr(ck, 5, ["Check", "Result", "Detail"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        x = ck.cell(k, 2, c["result"])
        x.fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
    ck.column_dimensions["A"].width, ck.column_dimensions["B"].width, ck.column_dimensions["C"].width = 48, 10, 110

    # Forecast weeks (inputs from the 13-week forecast) -- needed by the Transactions week formula
    f = res["forecast_vs_actual"]
    weeks = f["weeks"] if f else []

    # Transactions (statement data); week = formula
    tx = wb.create_sheet("Transactions")
    title(tx, "Transactions", "Statement lines (data). Category by keyword (config/treasury-categories.json) or the "
                              "client's corrections. Week = 13-week forecast week (formula; blank = outside it or not an "
                              "operating account).")
    hdr(tx, 5, ["Date", "Account", "Bank", "Currency", "Description", "Reference", "Debit", "Credit", "Balance", "Category",
                "Basis", "Week", "Forecast line"])
    wk_start = {w["week"]: (dt.date.fromisoformat(w["start"]), dt.date.fromisoformat(w["end"])) for w in weeks}
    op_ids = {p["id"] for p in res["accounts"] if is_operating(p)}
    txs = sorted(res["transactions"], key=lambda t: (t["date"], t["account"]))
    for k, t in enumerate(txs, start=6):
        d = dt.date.fromisoformat(t["date"])
        wk = next((n for n, (a, b) in wk_start.items() if a <= d <= b), None) if t["account"] in op_ids else None
        for j, v in enumerate((d, t["account"], t["bank"], t["currency"], t["description"], t["ref"], t["debit"], t["credit"],
                               t["balance"], t["category"], t["cat_basis"], None, fline(t["category"])), start=1):
            c = tx.cell(k, j, v)
            if j in (7, 8, 9):
                c.number_format = "#,##0.00"
            if j == 1:
                c.number_format = "dd mmm yyyy"
        if weeks:
            X.f(tx.cell(k, 12), f'=IF(AND(IFERROR(INDEX({acc_rng("N")},MATCH(B{k},{acc_rng("A")},0)),FALSE),'
                                f'A{k}>=Forecast_vs_Actual!$B$2,A{k}<=Forecast_vs_Actual!${L(1 + 3 * len(weeks))}$3),'
                                f'LOOKUP(A{k},Forecast_vs_Actual!$B$2:${L(1 + 3 * len(weeks))}$2,Forecast_vs_Actual!$B$4:'
                                f'${L(1 + 3 * len(weeks))}$4),"")', "0")
            expect.append(("Transactions", f"L{k}", wk, f"transaction row {k} week"))
    ntx = 5 + len(res["transactions"])
    for col, w in zip("ABCDEFGHIJKLM", (12, 14, 18, 8, 44, 12, 14, 14, 14, 26, 22, 6, 26)):
        tx.column_dimensions[col].width = w
    tx.freeze_panes = "A6"

    # Forecast vs actual (formulas over Transactions)
    if f:
        fv = wb.create_sheet("Forecast_vs_Actual")
        cats = list(f["weeks"][0]["forecast"])
        n = len(f["weeks"])
        fv["A1"] = f"{res['client']} -- Forecast vs actual ({f['engagement']}, Base case)"
        fv["A1"].font = Font(bold=True, size=13)
        fv["A2"], fv["A3"], fv["A4"] = "Week starts", "Week ends", "Week number"
        for i, w in enumerate(f["weeks"]):
            for c0 in (2 + 3 * i, 3 + 3 * i, 4 + 3 * i):
                X.inp(fv.cell(2, c0), dt.date.fromisoformat(w["start"]), "dd mmm")
                X.inp(fv.cell(3, c0), dt.date.fromisoformat(w["end"]), "dd mmm")
                X.inp(fv.cell(4, c0), w["week"], "0")
        hdr(fv, 5, ["Category"] + sum([[f"W{w['week']} forecast", f"W{w['week']} actual", f"W{w['week']} variance"]
                                       for w in f["weeks"]], []) + ["Total forecast", "Total actual", "Accuracy"])
        rec = set(f["weeks"][0]["receipt_lines"])
        for k, cat in enumerate(cats, start=6):
            fv.cell(k, 1, cat)
            for i, w in enumerate(f["weeks"]):
                c0 = 2 + 3 * i
                X.inp(fv.cell(k, c0), w["forecast"][cat], MONEY)
                wkc = f"{L(c0)}$4"
                sign = (f"SUMIFS(Transactions!$H$6:$H${ntx},Transactions!$M$6:$M${ntx},$A{k},Transactions!$L$6:$L${ntx},{wkc},"
                        f"Transactions!$D$6:$D${ntx},\"BDT\")-SUMIFS(Transactions!$G$6:$G${ntx},Transactions!$M$6:$M${ntx},$A{k},"
                        f"Transactions!$L$6:$L${ntx},{wkc},Transactions!$D$6:$D${ntx},\"BDT\")")
                fv.cell(k, c0 + 1, f"={sign}" if cat in rec else f"=-({sign})").number_format = MONEY
                fv.cell(k, c0 + 2, f"={L(c0 + 1)}{k}-{L(c0)}{k}").number_format = MONEY
                expect.append(("Forecast_vs_Actual", f"{L(c0 + 1)}{k}", w["actual"][cat], f"W{w['week']} {cat} actual"))
            ct = 2 + 3 * n
            fv.cell(k, ct, "=" + "+".join(f"{L(2 + 3 * i)}{k}" for i in range(n))).number_format = MONEY
            fv.cell(k, ct + 1, "=" + "+".join(f"{L(3 + 3 * i)}{k}" for i in range(n))).number_format = MONEY
            fv.cell(k, ct + 2, f'=IF({L(ct)}{k}=0,"",1-ABS({L(ct + 1)}{k}-{L(ct)}{k})/ABS({L(ct)}{k}))').number_format = "0%"
        r = 6 + len(cats) + 1
        fv.cell(r, 1, "Closing cash (operating BDT accounts)").font = Font(bold=True)
        hb = r + 3
        fv.cell(hb - 1, 1, "Balance at the week end by account (last statement balance on or before the week end; "
                           "opening balance if none); counted only for operating accounts").font = Font(italic=True, size=9)
        for a_i, p in enumerate(res["accounts"]):
            rr = hb + a_i
            fv.cell(rr, 1, p["id"])
            pr = r0 + a_i
            for i in range(n):
                c0 = 3 + 3 * i
                end = f"{L(c0)}$3"
                X.f(fv.cell(rr, c0), f"=IF(Position!$N${pr},IFERROR(LOOKUP(2,1/((Transactions!$B$6:$B${ntx}=$A{rr})*"
                                     f"(Transactions!$A$6:$A${ntx}<={end})),Transactions!$I$6:$I${ntx}),Position!$M${pr}),0)",
                    MONEY)
        he = hb + len(res["accounts"]) - 1
        for i, w in enumerate(f["weeks"]):
            c0 = 2 + 3 * i
            X.inp(fv.cell(r, c0), w["forecast_closing"], MONEY)
            X.f(fv.cell(r, c0 + 1), f"=SUM({L(c0 + 1)}{hb}:{L(c0 + 1)}{he})", MONEY)
            fv.cell(r, c0 + 2, f"={L(c0 + 1)}{r}-{L(c0)}{r}").number_format = MONEY
            expect.append(("Forecast_vs_Actual", f"{L(c0 + 1)}{r}", w["actual_closing"], f"W{w['week']} actual closing"))
        fv.column_dimensions["A"].width = 32
        fv.freeze_panes = "B6"
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Cash_Position_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


def stmt_check_name(msg):
    """Short name for a statement check, so the printed line is 'name: detail', not the message twice
    ('Dates in order: Dates in order')."""
    low = msg.lower()
    if low.startswith("ocr"):
        return "OCR reading"
    for key, name in (("balance break", "running balance"), ("running balance", "running balance"),
                      ("dates ", "date order"), ("opening balance", "opening balance")):
        if key in low:
            return name
    return msg.split(":")[0].split(" -- ")[0][:60]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    ap.add_argument("--cash13", help="13-week engagement name to compare with")
    ap.add_argument("--make-template", metavar="PATH")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[{MODULE}] wrote", make_template(a.make_template))
        return 0
    res, root = build(a.client, a.as_of, a.cash13)
    t = res["totals"]
    print(f"[{MODULE}] Cash position {res['as_of']}: total {t['total_bdt']:,.0f} BDT, available {t['available_bdt']:,.0f}, "
          f"restricted {t['restricted_bdt']:,.0f}; workbook {os.path.join(root, res['workbook'])}")
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
