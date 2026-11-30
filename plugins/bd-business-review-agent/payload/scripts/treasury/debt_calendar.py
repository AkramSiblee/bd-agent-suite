"""Treasury module (6), feature 4: debt and covenant calendar.

Every borrowing (term loans, OD / CC lines, time loans / LTR, foreign loans, leases) with its next 12 months of
repayments and interest, renewals and covenant tests, merged with the trade-finance calendar (feature 3), plus two
early warnings:
  * overdue instalments mapped to Bangladesh Bank's loan classification (BRPD Circular 15/2024: STD-1 from 1 day,
    STD-2 1 month, SMA 2 months, Sub-standard 3 months, Doubtful 6, Bad/Loss 12) -- a loan two months overdue is one
    month from becoming a non-performing loan on the CIB report;
  * covenants: headroom on the latest tested figures, and any breach the Plan module's projection shows in the next
    four quarters (DSCR and funded debt / EBITDA).

Input: Input/Treasury/Debt_Register.xlsx (blank: --make-template) -- Loans and Covenants tabs.
Output: <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Debt_Calendar_BDT.xlsx and _handoff/debt_calendar.json.

    python scripts/treasury/debt_calendar.py [--client X] [--as-of YYYY-MM-DD] [--plan <engagement>]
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
from fx_exposure import add_months  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402
from statements import to_date  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
TYPES = ["Term loan", "OD / CC", "Time loan / LTR", "Foreign loan", "Lease"]
FREQ = {"monthly": 1, "quarterly": 3, "half-yearly": 6, "annual": 12, "bullet": 0}
# BRPD Circular No. 15, 27 Nov 2024, para 6(a)(3) and 8 (in force 1 Apr 2025): months overdue -> class, provision
CLASSES = [("STD-0", 0, 0.01), ("STD-1", 0.000001, 0.01), ("STD-2", 1, 0.01), ("SMA", 2, 0.05), ("SS", 3, 0.20),
           ("DF", 6, 0.50), ("B/L", 12, 1.00)]
LOAN_COLS = ["ID", "Bank", "Type", "Currency", "Limit", "Outstanding", "Interest rate", "Rate basis", "Repayment",
             "Frequency", "Instalment", "Next due date", "Final maturity", "Renewal / expiry", "Overdue amount",
             "Overdue since", "Security / notes"]
COV_COLS = ["Covenant", "Facility / bank", "Measure", "Type", "Threshold", "Test frequency", "Next test date",
            "Latest value", "Latest test date"]
HORIZON_MONTHS = 12


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def classify(months):
    """Months overdue -> (class, threshold, provision rate)."""
    if months <= 0:
        return CLASSES[0]
    out = CLASSES[1]
    for c in CLASSES[1:]:
        if months >= c[1]:
            out = c
    return out


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Loans"
    ws.append(LOAN_COLS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    for col, opts in (("C", TYPES), ("I", ["equal principal", "EMI", "interest only", "bullet", "revolving"]),
                      ("J", list(FREQ))):
        dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}101")
    cv = wb.create_sheet("Covenants")
    cv.append(COV_COLS)
    for c in cv[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    for col, opts in (("C", ["DSCR", "Debt / EBITDA", "Current ratio", "Debt / equity", "Tangible net worth", "Other"]),
                      ("D", ["minimum", "maximum"]), ("F", ["quarterly", "half-yearly", "annual"])):
        dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True)
        cv.add_data_validation(dv)
        dv.add(f"{col}2:{col}51")
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    st.append(["as_of", None, "YYYY-MM-DD (default: the cash position's as-of date)"])
    st.append(["plan_engagement", None, "Plan engagement whose projected covenants to watch (default: the latest)"])
    for ws_ in (ws, cv):
        for i in range(1, 18):
            ws_.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 15
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_input(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(name):
        it = wb[name].iter_rows(values_only=True)
        hdr = [str(h).strip() if h else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and r[0]]
    loans = []
    for d in rows("Loans"):
        loans.append({"id": str(d["ID"]), "bank": str(d.get("Bank") or ""), "type": str(d.get("Type") or "").strip(),
                      "currency": str(d.get("Currency") or "BDT").upper(), "limit": float(d.get("Limit") or 0),
                      "outstanding": float(d.get("Outstanding") or 0), "rate": float(d.get("Interest rate") or 0),
                      "rate_basis": d.get("Rate basis"), "repayment": str(d.get("Repayment") or "").strip().lower(),
                      "freq": str(d.get("Frequency") or "").strip().lower(), "instalment": d.get("Instalment"),
                      "next_due": to_date(d.get("Next due date")) if d.get("Next due date") else None,
                      "maturity": to_date(d.get("Final maturity")) if d.get("Final maturity") else None,
                      "renewal": to_date(d.get("Renewal / expiry")) if d.get("Renewal / expiry") else None,
                      "overdue": float(d.get("Overdue amount") or 0),
                      "overdue_since": to_date(d.get("Overdue since")) if d.get("Overdue since") else None,
                      "notes": d.get("Security / notes")})
    covs = []
    for d in rows("Covenants"):
        covs.append({"name": str(d["Covenant"]), "facility": d.get("Facility / bank"), "measure": str(d.get("Measure") or ""),
                     "type": str(d.get("Type") or "minimum").lower(), "threshold": float(d.get("Threshold") or 0),
                     "freq": str(d.get("Test frequency") or "quarterly").lower(),
                     "next_test": to_date(d.get("Next test date")) if d.get("Next test date") else None,
                     "latest": d.get("Latest value"),
                     "latest_date": to_date(d.get("Latest test date")) if d.get("Latest test date") else None})
    st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]} \
        if "Settings" in wb.sheetnames else {}
    return loans, covs, st


def schedule(ln, as_of, horizon_end):
    """Future instalments of one loan up to the horizon: [(date, principal, interest)]. Interest at the loan rate on
    the balance for the period (simple, per period)."""
    out = []
    step = FREQ.get(ln["freq"], 1)
    bal, d = ln["outstanding"], ln["next_due"]
    if not d or bal <= 0 or ln["type"] == "OD / CC":
        return out
    if ln["repayment"] == "bullet" or step == 0:
        if ln["maturity"] and ln["maturity"] <= horizon_end:
            out.append((ln["maturity"], bal, 0.0))
        return out
    n_left = None
    if ln["maturity"]:
        n_left, x = 0, d
        while x <= ln["maturity"]:
            n_left += 1
            x = add_months(x, step)
    r = ln["rate"] * step / 12
    emi = None
    if ln["repayment"] == "emi":
        emi = float(ln["instalment"]) if ln["instalment"] else (bal * r / (1 - (1 + r) ** -n_left) if r and n_left else
                                                               bal / max(1, n_left or 1))
    k = 0
    while d <= horizon_end and bal > 0.005:
        k += 1
        intr = bal * r
        if ln["repayment"] == "interest only":
            prin = bal if ln["maturity"] and d >= ln["maturity"] else 0.0
        elif emi is not None:
            prin = min(bal, emi - intr)
        else:
            prin = float(ln["instalment"]) if ln["instalment"] else bal / max(1, (n_left or 1) - (k - 1))
            prin = min(bal, prin)
        if ln["maturity"] and d >= ln["maturity"]:
            prin = bal
        out.append((d, prin, intr))
        bal -= prin
        d = add_months(d, step)
    return out


def build(client=None, as_of=None, plan=None):
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    p = os.path.join(tdir, "Debt_Register.xlsx")
    if not os.path.exists(p):
        raise SystemExit(f"[{MODULE}] no {p}: create it with --make-template")
    loans, covs, st = read_input(p)
    _, fx, _ = read_setup(os.path.join(tdir, "Treasury_Setup.xlsx"))
    pos = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", "treasury_position.json")))
    cp = json.load(open(pos[-1], encoding="utf-8")) if pos else None
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or (cp and cp["as_of"]) or dt.date.today())[:10])
    horizon_end = add_months(as_of, HORIZON_MONTHS)
    checks, cal = [], []
    bad = [ln["id"] for ln in loans if ln["type"] not in TYPES]
    if bad:
        checks.append(chk("Loan types", "FAIL", f"unknown type on {', '.join(bad)}: use {', '.join(TYPES)}"))
    for ln in loans:
        rate = fx.get(ln["currency"], (None,))[0]
        ln["fx"] = rate
        if rate is None:
            checks.append(chk(f"{ln['id']} FX rate", "FAIL", f"no rate for {ln['currency']}"))
            rate = 0
        ln["outstanding_bdt"] = ln["outstanding"] * rate
        ln["schedule"] = [(d.isoformat(), pr, it) for d, pr, it in schedule(ln, as_of, horizon_end)]
        for d, pr, it in ln["schedule"]:
            cal.append({"date": d, "days": (dt.date.fromisoformat(d) - as_of).days, "source": "Debt", "id": ln["id"],
                        "bank": ln["bank"], "event": f"{ln['type']} instalment", "currency": ln["currency"],
                        "principal": pr, "interest": it, "bdt": (pr + it) * rate})
        if ln["renewal"]:
            days = (ln["renewal"] - as_of).days
            cal.append({"date": ln["renewal"].isoformat(), "days": days, "source": "Debt", "id": ln["id"], "bank": ln["bank"],
                        "event": f"{ln['type']} renewal / expiry", "currency": ln["currency"], "principal": 0.0,
                        "interest": 0.0, "bdt": 0.0})
            if days < 0:
                checks.append(chk(f"{ln['id']} renewal", "FAIL", f"expired {ln['renewal']:%d %b %Y}: an expired OD / CC "
                                                                  "line is treated as overdue from the next day (BRPD "
                                                                  "15/2024 para 6(a)(1))", "BRPD Circular 15/2024"))
            elif days <= 60:
                checks.append(chk(f"{ln['id']} renewal", "REVIEW", f"{ln['renewal']:%d %b %Y}, in {days} days: send the "
                                                                    "bank the renewal papers (audited statements, ICRRS data, "
                                                                    "stock report)"))
        if ln["limit"] and ln["outstanding"] > ln["limit"] + 0.5:
            checks.append(chk(f"{ln['id']} over limit", "FAIL", f"outstanding {ln['outstanding']:,.0f} above the limit "
                                                                 f"{ln['limit']:,.0f}: the excess is overdue at once"))
        if ln["overdue"] > 0 and ln["overdue_since"]:
            days = (as_of - ln["overdue_since"]).days
            months = days / 30.4375
            # BRPD Circular 05/2025 paras 3-7: a fixed-term loan is classified on the period only when the past-due amount
            # is at least the instalments falling due in that period (e.g. 3 monthly or 1 quarterly instalment -> SS)
            cap_note = ""
            step, inst = FREQ.get(ln["freq"], 0), float(ln["instalment"] or 0)
            if step and inst > 0:
                equiv = ln["overdue"] / inst * step
                if equiv < months:
                    cap_note = (f"; the past-due amount is {ln['overdue'] / inst:.1f} instalment(s), so it is classified on "
                                f"{equiv:.1f} months, not {months:.1f} (BRPD Circular 05/2025)")
                    months = equiv
            name, _, prov = classify(months)
            ln["classification"], ln["provision_rate"] = name, prov
            nxt = next((c_ for c_ in CLASSES[1:] if c_[1] > months), None)
            res_ = "FAIL" if name in ("SMA", "SS", "DF", "B/L") else "REVIEW"
            checks.append(chk(f"{ln['id']} overdue", res_,
                              f"{ln['overdue']:,.0f} {ln['currency']} overdue since {ln['overdue_since']:%d %b %Y} "
                              f"({days} days): the bank classifies the whole loan {name} (provision {prov:.0%})"
                              + ((f"; it becomes {nxt[0]} when the past-due amount reaches {nxt[1] / step:g} instalment(s)"
                                  if cap_note else
                                  f"; it becomes {nxt[0]} on {add_months(ln['overdue_since'], int(nxt[1])):%d %b %Y} if not paid")
                                 if nxt else "")
                              + cap_note
                              + ("; SS / DF / BL are non-performing and reported to the CIB" if name in ("SMA", "SS", "DF", "B/L") else ""),
                              "BRPD Circular 15/2024 para 6, 8; BRPD Circular 05/2025"))
        else:
            ln["classification"], ln["provision_rate"] = "STD-0", 0.01

    # ---- covenants: latest headroom and the plan's projection
    pj = None
    eng = plan or st.get("plan_engagement")
    cands = ([os.path.join(outputs, eng, "_handoff", "projection.json")] if eng else
             sorted(glob.glob(os.path.join(outputs, "*", "_handoff", "projection.json")), key=os.path.getmtime))
    cands = [c for c in cands if os.path.exists(c)]
    if cands:
        pj = json.load(open(cands[-1], encoding="utf-8"))
    for c in covs:
        c["headroom"] = None
        if c["latest"] not in (None, ""):
            v = float(c["latest"])
            c["headroom"] = (v - c["threshold"]) if c["type"] == "minimum" else (c["threshold"] - v)
            if c["headroom"] < 0:
                checks.append(chk(f"Covenant {c['name']}", "FAIL", f"latest {v:.2f} vs {c['type']} {c['threshold']:.2f}: "
                                                                    "breached -- ask the bank for a waiver before the test"))
            elif c["headroom"] < 0.1 * abs(c["threshold"]):
                checks.append(chk(f"Covenant {c['name']}", "REVIEW", f"latest {v:.2f} vs {c['type']} {c['threshold']:.2f}: "
                                                                      "less than 10% headroom"))
        if c["next_test"]:
            d, k = c["next_test"], 0
            while d <= horizon_end and k < 8:
                cal.append({"date": d.isoformat(), "days": (d - as_of).days, "source": "Covenant", "id": c["name"],
                            "bank": c["facility"], "event": f"Covenant test: {c['measure']} {c['type']} {c['threshold']}",
                            "currency": "", "principal": 0.0, "interest": 0.0, "bdt": 0.0})
                d = add_months(d, {"quarterly": 3, "half-yearly": 6, "annual": 12}.get(c["freq"], 3))
                k += 1
        if pj and c["measure"] in ("DSCR", "Debt / EBITDA"):
            cov = pj["scenarios"]["Base"]["covenant"]
            tested = cov["tested"] if c["measure"] == "DSCR" else cov["leverage"]["tested"]
            nxt = [(p, v) for p, v in tested if p >= as_of.strftime("%Y-%m")][:4]   # the next four test dates
            br = [(p, v) for p, v in nxt if (v < c["threshold"] if c["type"] == "minimum" else v > c["threshold"])]
            c["projected"] = nxt
            if br:
                checks.append(chk(f"Covenant {c['name']}: projected breach", "FAIL",
                                  f"the plan ({pj['engagement']}, Base) shows {c['measure']} "
                                  + ", ".join(f"{v:.2f}x at {p}" for p, v in br[:4])
                                  + f" against {c['type']} {c['threshold']:.2f}: talk to the bank now"))
    cal += trade_finance_calendar(outputs, as_of, horizon_end)
    cal.sort(key=lambda e: (e["date"], e["source"]))
    # monthly cash need for debt service
    months = {}
    for e in cal:
        if e["source"] == "Debt" and e["bdt"]:
            m = e["date"][:7]
            months[m] = months.get(m, 0.0) + e["bdt"]
    total_out = sum(ln["outstanding_bdt"] for ln in loans)
    checks.insert(0, chk("Debt register read", "PASS",
                         f"{len(loans)} facilities, {total_out:,.0f} BDT outstanding; next 12 months' debt service "
                         f"{sum(months.values()):,.0f} BDT; {len(covs)} covenant(s)"
                         + (f"; projection {pj['engagement']} checked" if pj else "; no Plan projection to check covenants against")))
    eng_name = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng_name)
    res = {"module": MODULE, "version": VERSION, "engagement": eng_name, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "loans": [{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in ln.items()}
                                                 for ln in loans],
           "covenants": [{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in c.items()} for c in covs],
           "calendar": cal, "debt_service_by_month": months, "checks": checks, "stamp": module_stamp(MODULE, eng_name, as_of)}
    path = write_workbook(res, root)
    res["workbook"] = os.path.relpath(path, root)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "debt_calendar.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "debt_calendar", "type": "⚙ Script",
                                 "inputs": ["Input/Treasury/Debt_Register.xlsx"] + (["_handoff/trade_finance.json"]),
                                 "outputs": [res["workbook"], "_handoff/debt_calendar.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def trade_finance_calendar(outputs, as_of, horizon_end):
    tf = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", "trade_finance.json")))
    if not tf:
        return []
    t = json.load(open(tf[-1], encoding="utf-8"))
    out = []
    for e in t["calendar"]:
        d = dt.date.fromisoformat(e["date"])
        if d <= horizon_end:
            out.append({"date": e["date"], "days": (d - as_of).days, "source": "Trade finance", "id": e["id"],
                        "bank": e["bank"], "event": e["event"], "currency": e["currency"],
                        "principal": e["amount"] if e["kind"] == "payment" else 0.0, "interest": 0.0,
                        "bdt": 0.0})
    return out


def write_workbook(res, root):
    """Formula-driven: the debt register, covenant tests and trade-finance dates are inputs; every instalment
    (Schedules tab: date chain, interest on the opening balance, principal by repayment type), the calendar amounts,
    monthly debt service, BDT values, utilisation, provision rates and covenant headroom are formulas."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    import tx_xl as X
    wb = openpyxl.Workbook()
    head = PatternFill("solid", fgColor="1F3864")
    MONEY = "#,##0;(#,##0);-"
    cl_, ao, stp = res["client"], res["as_of"], res["stamp"]
    as_of = dt.date.fromisoformat(ao)
    horizon_end = add_months(as_of, HORIZON_MONTHS)

    ck = wb.active
    ck.title = "Checks"
    X.title(ck, cl_, "Debt and covenants: checks", "Overdue classification per BRPD Circular 15/2024; covenants against "
            "the latest test and the Plan projection.", ao, stp)
    X.hdr(ck, 5, ["Check", "Result", "Detail", "Rule"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=X.FILLS.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
        ck.cell(k, 4, c["rule"])
    for col, w in zip("ABCD", (42, 9, 110, 26)):
        ck.column_dimensions[col].width = w

    # ---- Settings (inputs)
    se = wb.create_sheet("Settings")
    X.title(se, cl_, "Settings and rule tables", "Blue on yellow = input.", ao, stp)
    X.params(se, 5, [("AsOf", "As of", as_of, X.DATE, ""),
                     ("HorizonMonths", "Calendar horizon (months)", HORIZON_MONTHS, "0", ""),
                     ("MonthsPerYear", "Months in a year", 12, "0", "calendar"),
                     ("BalanceTol", "Balance treated as repaid (BDT)", 0.005, "0.000", "rounding")], wb)
    se.cell(10, 1, "Calendar ends")
    X.f(se.cell(10, 2), "=EDATE(AsOf,HorizonMonths)", X.DATE)
    wb.defined_names["HorizonEnd"] = openpyxl.workbook.defined_name.DefinedName("HorizonEnd", attr_text="'Settings'!$B$10")
    FQ, _, _, _ = X.data_table(se, 12, [("f", "Frequency", None), ("m", "Months per instalment", "0")],
                               [{"f": k, "m": v} for k, v in FREQ.items()])
    r0 = 14 + len(FREQ)
    CL, _, _, _ = X.data_table(se, r0, [("c", "BRPD class", None), ("p", "Provision rate", X.PCT)],
                               [{"c": c, "p": p} for c, _, p in CLASSES])

    # ---- Loans (register inputs + formulas)
    lr = wb.create_sheet("Loans")
    X.title(lr, cl_, "Debt register", "Register = input (blue); BDT, utilisation and the provision rate are formulas.", ao, stp)
    cols = ["ID", "Bank", "Type", "Currency", "Limit", "Outstanding", "Rate to BDT", "Outstanding BDT", "Utilisation",
            "Interest rate", "Classification", "Provision rate", "Next due", "Maturity", "Renewal", "Repayment", "Frequency",
            "Instalment"]
    X.hdr(lr, 5, cols)
    lrow = {}
    for k, ln in enumerate(res["loans"], start=6):
        lrow[ln["id"]] = k
        for j, v in enumerate((ln["id"], ln["bank"], ln["type"], ln["currency"]), start=1):
            lr.cell(k, j, v)
        X.inp(lr.cell(k, 5), ln["limit"], "#,##0")
        X.inp(lr.cell(k, 6), ln["outstanding"], "#,##0")
        X.inp(lr.cell(k, 7), ln["fx"], "0.0000")
        X.f(lr.cell(k, 8), f"=F{k}*G{k}", MONEY)
        X.f(lr.cell(k, 9), f'=IF(OR(E{k}="",E{k}=0),"",F{k}/E{k})', "0%")
        X.inp(lr.cell(k, 10), ln["rate"], "0.00%")
        lr.cell(k, 11, ln["classification"])
        X.f(lr.cell(k, 12), f"=VLOOKUP(K{k},{CL['c'].split(':')[0]}:{CL['p'].split(':')[1]},2,FALSE)", "0%")
        for j, key in ((13, "next_due"), (14, "maturity"), (15, "renewal")):
            if ln.get(key):
                X.inp(lr.cell(k, j), dt.date.fromisoformat(ln[key]), "dd mmm yyyy")
        X.inp(lr.cell(k, 16), ln.get("repayment"))
        X.inp(lr.cell(k, 17), ln.get("freq"))
        X.inp(lr.cell(k, 18), float(ln["instalment"]) if ln.get("instalment") not in (None, "") else None, "#,##0")
    nL = 5 + len(res["loans"])
    lr.cell(nL + 1, 7, "Total").font = Font(bold=True)
    X.f(lr.cell(nL + 1, 8), f"=SUM(H6:H{nL})", MONEY, bold=True)
    expect = [("Loans", f"L{lrow[ln['id']]}", ln["provision_rate"], f"{ln['id']} provision rate") for ln in res["loans"]]

    # ---- Schedules: one chained block per amortising loan
    sh = wb.create_sheet("Schedules")
    X.title(sh, cl_, "Instalment schedules", "Date = previous date + the frequency (EDATE); interest = opening balance x "
            "rate x months / 12; principal by repayment type; the whole balance at maturity.", ao, stp)
    X.hdr(sh, 5, ["Loan", "Instalment", "Date", "Months per instalment", "Repayment", "Rate per period", "Instalments to maturity",
                  "Opening", "Interest", "EMI", "Principal", "Closing", "In the calendar"])
    srow, r = {}, 6
    for ln in res["loans"]:
        nd = dt.date.fromisoformat(ln["next_due"]) if ln.get("next_due") else None
        mat = dt.date.fromisoformat(ln["maturity"]) if ln.get("maturity") else None
        step = FREQ.get(ln["freq"], 1)
        if not nd or ln["outstanding"] <= 0 or ln["type"] == "OD / CC":
            continue
        L = f"Loans!$A${lrow[ln['id']]}"
        lk = lrow[ln["id"]]
        bullet = ln["repayment"] == "bullet" or step == 0
        if bullet:
            dates = [mat] if mat else []
        else:
            dates, x = [], nd
            stop = max(mat, horizon_end) if mat else horizon_end
            while x <= stop:
                dates.append(x)
                x = add_months(x, step)
        r1 = r
        for k, d in enumerate(dates, start=1):
            sh.cell(r, 1, ln["id"])
            X.f(sh.cell(r, 2), f"=COUNTIF($A${r1}:A{r},A{r})", "0")
            if bullet:
                X.f(sh.cell(r, 3), f"=Loans!$N${lk}", X.DATE)
            else:
                X.f(sh.cell(r, 3), f"=Loans!$M${lk}" if k == 1 else f"=EDATE(C{r - 1},D{r})", X.DATE)
            X.f(sh.cell(r, 4), f"=VLOOKUP(Loans!$Q${lk},{FQ['f'].split(':')[0]}:{FQ['m'].split(':')[1]},2,FALSE)", "0")
            X.f(sh.cell(r, 5), f"=Loans!$P${lk}")
            X.f(sh.cell(r, 6), f"=Loans!$J${lk}*D{r}/MonthsPerYear", "0.0000%")
            X.f(sh.cell(r, 7), f'=IF(Loans!$N${lk}="","",COUNTIFS($A${r1}:$A${r1 + len(dates) - 1},A{r},'
                               f'$C${r1}:$C${r1 + len(dates) - 1},"<="&Loans!$N${lk}))', "0")
            X.f(sh.cell(r, 8), f"=Loans!$F${lk}" if k == 1 else f"=L{r - 1}", "#,##0.00")
            X.f(sh.cell(r, 9), f'=IF(OR(E{r}="bullet",D{r}=0),0,H{r}*F{r})', "#,##0.00")
            X.f(sh.cell(r, 10), f'=IF(Loans!$R${lk}<>"",Loans!$R${lk},IF(AND(F{r}>0,N(G{r})>0),$H${r1}*F{r}/(1-(1+F{r})^-G{r}),'
                                f'$H${r1}/MAX(1,N(G{r}))))', "#,##0.00")
            X.f(sh.cell(r, 11), f'=IF(H{r}<=BalanceTol,0,IF(OR(E{r}="bullet",D{r}=0),H{r},IF(AND(Loans!$N${lk}<>"",C{r}>=Loans!$N${lk}),H{r},'
                                f'IF(E{r}="interest only",0,IF(E{r}="emi",MIN(H{r},J{r}-I{r}),'
                                f'MIN(H{r},IF(Loans!$R${lk}<>"",Loans!$R${lk},H{r}/MAX(1,IF(G{r}="",1,G{r})-(B{r}-1)))))))))', "#,##0.00")
            X.f(sh.cell(r, 12), f"=H{r}-K{r}", "#,##0.00")
            X.f(sh.cell(r, 13), f"=AND(C{r}<=HorizonEnd,H{r}>BalanceTol)")
            srow[(ln["id"], d.isoformat())] = r
            r += 1
    for j, w in enumerate((10, 9, 12, 9, 13, 10, 10, 15, 13, 13, 15, 15, 9), start=1):
        sh.column_dimensions[X.col(j)].width = w
    sh.freeze_panes = "C6"

    # ---- Calendar
    cl = wb.create_sheet("Calendar", 1)
    X.title(cl, cl_, "Calendar: debt, covenants and trade finance (next 12 months and overdue)",
            "Debt instalments link to the Schedules tab; trade-finance amounts are data from that step; days and BDT are "
            "formulas.", ao, stp)
    cl["J3"] = "as-of"
    X.f(cl["K3"], "=AsOf", "dd mmm yyyy")
    X.hdr(cl, 5, ["Date", "Days", "Source", "Item", "Bank", "Event", "Currency", "Principal", "Interest", "Rate", "BDT"])
    for k, e in enumerate(res["calendar"], start=6):
        s_r = srow.get((e["id"], e["date"])) if e["source"] == "Debt" else None
        if s_r and e["event"].endswith("instalment"):
            X.f(cl.cell(k, 1), f"=Schedules!C{s_r}", "dd mmm yyyy")
            X.f(cl.cell(k, 8), f"=Schedules!K{s_r}", "#,##0")
            X.f(cl.cell(k, 9), f"=Schedules!I{s_r}", "#,##0")
            expect += [("Calendar", f"H{k}", e["principal"], f"{e['id']} {e['date']} principal"),
                       ("Calendar", f"I{k}", e["interest"], f"{e['id']} {e['date']} interest")]
        else:
            X.inp(cl.cell(k, 1), dt.date.fromisoformat(e["date"]), "dd mmm yyyy")
            if e["principal"]:
                X.inp(cl.cell(k, 8), e["principal"], "#,##0")
        cl.cell(k, 2, f"=A{k}-$K$3")
        for j, v in enumerate((e["source"], e["id"], e["bank"], e["event"], e["currency"]), start=3):
            cl.cell(k, j, v)
        if e["source"] == "Debt" and e["id"] in lrow:
            X.f(cl.cell(k, 10), f"=Loans!$G${lrow[e['id']]}", "0.0000")
        else:
            X.f(cl.cell(k, 10), "=0", "0")
        X.f(cl.cell(k, 11), f"=(N(H{k})+N(I{k}))*J{k}", MONEY)
        expect.append(("Calendar", f"K{k}", e["bdt"], f"{e['id']} {e['date']} BDT"))
        if e["days"] < 0:
            for j in range(1, 12):
                cl.cell(k, j).fill = PatternFill("solid", fgColor="FFC7CE")
    last = 5 + len(res["calendar"])
    for col, w in zip("ABCDEFGHIJK", (12, 7, 13, 14, 18, 44, 8, 14, 12, 8, 15)):
        cl.column_dimensions[col].width = w
    cl.freeze_panes = "A6"

    # ---- Debt service by month
    ms = wb.create_sheet("Debt_Service", 2)
    X.title(ms, cl_, "Debt service by month (BDT)", "SUMIFS over the Calendar's debt rows: the cash to have ready each month.",
            ao, stp)
    X.hdr(ms, 5, ["Month", "Debt service (BDT)"])
    keys = sorted(res["debt_service_by_month"])
    if keys:
        y0, m0 = map(int, keys[0].split("-"))
        y1, m1 = map(int, keys[-1].split("-"))
        nmon = (y1 - y0) * 12 + m1 - m0 + 1
        for i in range(nmon):
            k = 6 + i
            if i == 0:
                mn = (f'_xlfn.MINIFS(Calendar!$A$6:$A${last},Calendar!$C$6:$C${last},"Debt",'
                      f'Calendar!$K$6:$K${last},"<>0")')
                X.f(ms.cell(k, 1), f"=DATE(YEAR({mn}),MONTH({mn}),1)", "mmm yyyy")
            else:
                X.f(ms.cell(k, 1), f"=EDATE(A{k - 1},1)", "mmm yyyy")
            X.f(ms.cell(k, 2), f'=SUMIFS(Calendar!$K$6:$K${last},Calendar!$C$6:$C${last},"Debt",Calendar!$A$6:$A${last},">="&A{k},'
                               f'Calendar!$A$6:$A${last},"<"&EDATE(A{k},1))', MONEY)
            ym = f"{y0 + (m0 - 1 + i) // 12}-{(m0 - 1 + i) % 12 + 1:02d}"
            expect.append(("Debt_Service", f"B{k}", res["debt_service_by_month"].get(ym, 0.0), f"debt service {ym}"))
    ms.column_dimensions["A"].width, ms.column_dimensions["B"].width = 12, 18

    # ---- Covenants
    cv = wb.create_sheet("Covenants")
    X.title(cv, cl_, "Covenants", "Threshold and latest value = input; headroom = formula (positive = inside the covenant).",
            ao, stp)
    X.hdr(cv, 5, ["Covenant", "Facility / bank", "Measure", "Type", "Threshold", "Latest value", "Headroom", "Next test",
                  "Projected (next 4 quarters)"])
    for k, c in enumerate(res["covenants"], start=6):
        for j, v in enumerate((c["name"], c["facility"], c["measure"], c["type"]), start=1):
            cv.cell(k, j, v)
        X.inp(cv.cell(k, 5), c["threshold"], "0.00")
        X.inp(cv.cell(k, 6), float(c["latest"]) if c["latest"] not in (None, "") else None, "0.00")
        cv.cell(k, 7, f'=IF(F{k}="","",IF(D{k}="minimum",F{k}-E{k},E{k}-F{k}))').number_format = "0.00"
        cv.cell(k, 8, c["next_test"])
        cv.cell(k, 9, "; ".join(f"{p} {v:.2f}" for p, v in (c.get("projected") or [])[:4]))
    for col, w in zip("ABCDEFGHI", (24, 20, 14, 10, 10, 11, 10, 12, 50)):
        cv.column_dimensions[col].width = w
    wb._sheets = [wb[n] for n in ("Checks", "Calendar", "Debt_Service", "Schedules", "Loans", "Covenants", "Settings")]
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Debt_Calendar_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    ap.add_argument("--plan")
    ap.add_argument("--make-template", metavar="PATH")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[{MODULE}] wrote", make_template(a.make_template))
        return 0
    res, root = build(a.client, a.as_of, a.plan)
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    print(f"[{MODULE}] workbook {os.path.join(root, res['workbook'])}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
