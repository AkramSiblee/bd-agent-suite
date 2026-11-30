"""Treasury module (6), feature 7: treasury policy and payment controls.

Two parts:
  A. Payment tests on a payments register (a Tally payment-voucher export or any list: date, voucher, payee,
     category, amount, mode, VAT, prepared by, approved by):
       * Income Tax Act 2023 s.55(k)-(n): salary or rent paid other than by bank transfer (any amount), raw materials
         over Tk 5 lakh, any other payment over Tk 50,000 -> not deductible; the tax cost at the corporate rate;
       * VAT Act 2012 s.46(1)(a): a supply over Tk 1,00,000 not paid in full through a bank or mobile-banking channel
         -> its input VAT cannot be credited;
       * split payments: cash payments to one payee on one day that are each under a threshold but together over it;
       * cashless claim: a client taxed at the cashless rate that pays or receives in cash risks losing it;
       * maker-checker: the same person prepared and approved; approvals above the approver's limit (policy matrix).
     (config/bd-payment-rules.json; secondary reproductions of the statutes, see its _meta.)
  B. Policy checklist (Treasury_Policy.xlsx): the client's answers against a model treasury policy for a
     Bangladeshi SME, with evidence from the other treasury steps where it exists (concentration, hedging, overdue,
     reconciliation); gaps listed with the fix.

Input: Input/Treasury/Payments.xlsx and Input/Treasury/Treasury_Policy.xlsx (blank: --make-template <folder>).
Output: <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Controls_BDT.xlsx and _handoff/controls.json.

    python scripts/treasury/controls.py [--client X] [--as-of YYYY-MM-DD]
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
sys.path.insert(0, os.path.join(ROOT, "scripts", "qa"))
import brlib  # noqa: E402
import tax_tables  # noqa: E402
from cash_position import _paths  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402
from statements import to_date  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
RULES = os.path.join(ROOT, "config", "bd-payment-rules.json")
CATEGORIES = ["salary", "rent", "raw material", "other", "tax / VAT / government", "loan repayment", "own transfer"]
MODES = ["bank transfer", "BEFTN", "RTGS", "NPSB", "account payee cheque", "pay order", "MFS", "bearer cheque", "cash"]
PAY_COLS = ["Date", "Voucher", "Payee", "Category", "Amount", "Mode", "VAT amount", "VAT-able supply", "Prepared by",
            "Approved by", "Same-ownership supplier"]
# Model treasury policy for a Bangladeshi SME: (id, question, why, evidence key from the other steps or None)
POLICY = [
    ("P1", "Board-approved treasury policy, reviewed in the last 12 months", "sets every limit below", None),
    ("P2", "Payment approval matrix with amount limits per approver", "used to test approvals in part A", None),
    ("P3", "Two signatories (or two internet-banking approvers) for every bank payment", "fraud and error", None),
    ("P4", "Preparer and approver are always different people (maker-checker)", "segregation of duties", "maker_checker"),
    ("P5", "Bank mandates and internet-banking users reviewed when staff change, at least yearly", "leavers keep access", None),
    ("P6", "Every bank account reconciled to the books monthly, reviewed by someone else", "errors and fraud surface late", "reconciliation"),
    ("P7", "Cash in hand capped; petty cash on an imprest with receipts", "s.55 and cashless rules", None),
    ("P8", "All salaries and rent paid by bank transfer; other payments over Tk 50,000 by bank", "ITA 2023 s.55(k)-(n)", "s55"),
    ("P9", "Supplier payments over Tk 1 lakh through a bank / MFS channel", "VAT Act s.46 input credit", "vat46"),
    ("P10", "Maximum share of cash at any one bank, and a minimum bank rating", "bank failure risk", "concentration"),
    ("P11", "Minimum cash buffer and a rolling 13-week cash forecast, compared with actuals", "liquidity", "forecast"),
    ("P12", "FX policy: which exposures to hedge, when, with what (forward / swap), who approves", "taka volatility", "fx"),
    ("P13", "Surplus investment policy: allowed instruments, tenors, banks and ratings", "safety before yield", None),
    ("P14", "Borrowing limits approved by the board; covenants and repayment dates monitored", "default / classification", "debt"),
    ("P15", "Trade-finance deadlines tracked (LC presentation, bill of entry, EXP, repatriation)", "FER Act penalties", "trade"),
    ("P16", "Positive-pay / cheque confirmation with banks for large cheques", "cheque fraud", None),
]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def make_template(folder):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    os.makedirs(folder, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Payments"
    ws.append(PAY_COLS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    for col, opts in (("D", CATEGORIES), ("F", MODES), ("H", ["yes", "no"]), ("K", ["yes", "no"])):
        dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}5000")
    lim = wb.create_sheet("Approval_Matrix")
    lim.append(["Approver", "Limit per payment (BDT)"])
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    st.append(["as_of", None, "YYYY-MM-DD"])
    st.append(["company_category", "non_listed_company", "corporate rate for the tax cost"])
    st.append(["cashless_claimed", "no", "yes if the company is taxed at the cashless (2.5% lower) rate"])
    p1 = os.path.join(folder, "Payments.xlsx")
    wb.save(p1)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Policy"
    ws.append(["ID", "Policy point", "Why", "In place? (yes / partly / no)", "Evidence / notes"])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    dv = DataValidation(type="list", formula1='"yes,partly,no"', allow_blank=True)
    ws.add_data_validation(dv)
    for pid, q, why, _ in POLICY:
        ws.append([pid, q, why, None, None])
        dv.add(f"D{ws.max_row}")
    for col, w in zip("ABCDE", (6, 70, 28, 14, 40)):
        ws.column_dimensions[col].width = w
    p2 = os.path.join(folder, "Treasury_Policy.xlsx")
    wb.save(p2)
    return p1, p2


def read_payments(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    it = wb["Payments"].iter_rows(values_only=True)
    hdr = [str(h).strip() if h else "" for h in next(it)]
    pays = []
    for r in it:
        d = dict(zip(hdr, r))
        if d.get("Amount") in (None, ""):
            continue
        pays.append({"date": to_date(d.get("Date")) if d.get("Date") else None, "voucher": d.get("Voucher"),
                     "payee": str(d.get("Payee") or "").strip(), "category": str(d.get("Category") or "other").strip().lower(),
                     "amount": float(d["Amount"]), "mode": str(d.get("Mode") or "").strip().lower(),
                     "vat": float(d.get("VAT amount") or 0), "vatable": str(d.get("VAT-able supply") or "").lower() == "yes",
                     "prepared": str(d.get("Prepared by") or "").strip(), "approved": str(d.get("Approved by") or "").strip(),
                     "same_owner": str(d.get("Same-ownership supplier") or "").lower() == "yes"})
    lim = {}
    if "Approval_Matrix" in wb.sheetnames:
        for r in list(wb["Approval_Matrix"].iter_rows(values_only=True))[1:]:
            if r and r[0] and r[1] not in (None, ""):
                lim[str(r[0]).strip()] = float(r[1])
    st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]} \
        if "Settings" in wb.sheetnames else {}
    return pays, lim, st


def build(client=None, as_of=None):
    rules = json.load(open(RULES, encoding="utf-8"))
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    pp = os.path.join(tdir, "Payments.xlsx")
    if not os.path.exists(pp):
        raise SystemExit(f"[{MODULE}] no {pp}: create it with --make-template <Input/Treasury folder>")
    pays, lim, st = read_payments(pp)
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or max(p["date"] for p in pays if p["date"]))[:10])
    bank_modes = set(rules["bank_channel_modes"])
    is_bank = lambda p: p["mode"] in bank_modes  # noqa: E731
    tbl = tax_tables.load()
    cashless = str(st.get("cashless_claimed") or "no").lower() in ("yes", "y", "true")
    corp = tax_tables.corp_rate(str(st.get("company_category") or "non_listed_company"),
                                dt.date(as_of.year if as_of.month >= 7 else as_of.year - 1, 7, 1), cashless=cashless,
                                table=tbl, hold_last=True)
    checks, findings = [], []
    # ---- A. section 55
    for p in pays:
        if is_bank(p) or p["category"] in ("own transfer", "tax / vat / government"):   # categories are lower-cased
            continue
        for r in rules["income_tax"]:
            cat_ok = (p["category"] == r["category"]) if r["category"] != "other" else \
                p["category"] not in ("salary", "rent", "raw material")
            if cat_ok and p["amount"] > r["threshold"]:
                findings.append({"test": f"ITA s.{r['clause']}", "voucher": p["voucher"], "date": p["date"] and p["date"].isoformat(),
                                 "payee": p["payee"], "category": p["category"], "amount": p["amount"], "mode": p["mode"],
                                 "disallowed": p["amount"], "tax_cost": p["amount"] * corp["rate"], "vat_lost": 0.0})
                break
    # ---- VAT s.46
    vt = rules["vat_input_credit"]
    for p in pays:
        if p["vatable"] and p["amount"] > vt["threshold"] and not is_bank(p) and not p["same_owner"]:
            findings.append({"test": "VAT s.46(1)(a)", "voucher": p["voucher"], "date": p["date"] and p["date"].isoformat(),
                             "payee": p["payee"], "category": p["category"], "amount": p["amount"], "mode": p["mode"],
                             "disallowed": 0.0, "tax_cost": 0.0, "vat_lost": p["vat"]})
    # ---- split payments (cash, same payee, same day, each under a threshold, together over it)
    groups = {}
    for p in pays:
        if not is_bank(p) and p["date"]:
            groups.setdefault((p["payee"], p["date"]), []).append(p)
    splits = []
    for (payee, d), ps in groups.items():
        if len(ps) < 2:
            continue
        total = sum(p["amount"] for p in ps)
        thr = 500000 if all(p["category"] == "raw material" for p in ps) else 50000
        if all(p["amount"] <= thr for p in ps) and total > thr:
            splits.append({"payee": payee, "date": d.isoformat(), "count": len(ps), "total": total, "threshold": thr})
    # ---- cashless claim
    cash_n = [p for p in pays if p["mode"] in ("cash", "bearer cheque")]
    if cashless and cash_n:
        checks.append(chk("Cashless rate at risk", "FAIL",
                          f"the company is taxed at the cashless rate but {len(cash_n)} payment(s) "
                          f"({sum(p['amount'] for p in cash_n):,.0f} BDT) were made in cash / bearer cheque: the reduced rate "
                          "needs every receipt and payment through banks", "tax table corp_rate_cashless_reduction"))
    # ---- maker-checker and approval limits
    same = [p for p in pays if p["prepared"] and p["prepared"] == p["approved"]]
    over = [p for p in pays if p["approved"] in lim and p["amount"] > lim[p["approved"]]]
    unknown = sorted({p["approved"] for p in pays if p["approved"] and lim and p["approved"] not in lim})
    s55 = [f for f in findings if f["test"].startswith("ITA")]
    v46 = [f for f in findings if f["test"].startswith("VAT")]
    checks.insert(0, chk("Income tax s.55: payments not by bank transfer", "PASS" if not s55 else "FAIL",
                         "none" if not s55 else f"{len(s55)} payment(s), {sum(f['disallowed'] for f in s55):,.0f} BDT not "
                         f"deductible: about {sum(f['tax_cost'] for f in s55):,.0f} BDT of extra tax at {corp['rate']:.2%}",
                         "ITA 2023 s.55(k)-(n)"))
    checks.insert(1, chk("VAT s.46: supplies over Tk 1 lakh not paid through a bank / MFS", "PASS" if not v46 else "FAIL",
                         "none" if not v46 else f"{len(v46)} supply(ies): {sum(f['vat_lost'] for f in v46):,.0f} BDT input VAT "
                         "cannot be credited", "VAT Act 2012 s.46(1)(a)"))
    if splits:
        checks.append(chk("Split cash payments", "REVIEW", "; ".join(f"{s['payee']} {s['date']}: {s['count']} payments "
                                                                     f"totalling {s['total']:,.0f} (each under {s['threshold']:,.0f})"
                                                                     for s in splits[:5])
                          + ": splitting does not avoid s.55 if it is one transaction -- pay by bank"))
    checks.append(chk("Maker-checker", "PASS" if not same else "FAIL",
                      "every payment prepared and approved by different people" if not same else
                      f"{len(same)} payment(s) prepared and approved by the same person, e.g. "
                      + ", ".join(f"{p['voucher']} ({p['prepared']}, {p['amount']:,.0f})" for p in same[:3])))
    if lim:
        checks.append(chk("Approval limits", "PASS" if not over and not unknown else "FAIL" if over else "REVIEW",
                          ("all approvals within the approver's limit" if not over else
                           f"{len(over)} payment(s) above the approver's limit, e.g. "
                           + ", ".join(f"{p['voucher']} {p['amount']:,.0f} by {p['approved']} (limit {lim[p['approved']]:,.0f})"
                                       for p in over[:3]))
                          + (f"; approvers not in the matrix: {', '.join(unknown)}" if unknown else "")))
    else:
        checks.append(chk("Approval limits", "REVIEW", "no approval matrix: approvals cannot be tested"))
    mfs = [p for p in pays if p["mode"] == "mfs" and p["category"] in ("salary", "rent") ]
    if mfs:
        checks.append(chk("MFS salary / rent", "REVIEW", f"{len(mfs)} salary / rent payment(s) by mobile banking: "
                                                        "s.55 says 'bank transfer' -- confirm with the tax specialist"))

    # ---- B. policy checklist with evidence from the other steps
    evidence = gather_evidence(outputs, same, s55, v46)
    policy = []
    pol_p = os.path.join(tdir, "Treasury_Policy.xlsx")
    answers = {}
    if os.path.exists(pol_p):
        import openpyxl
        wb = openpyxl.load_workbook(pol_p, data_only=True)
        for r in list(wb["Policy"].iter_rows(values_only=True))[1:]:
            if r and r[0]:
                answers[str(r[0])] = (str(r[3] or "").strip().lower(), r[4])
    for pid, q, why, key in POLICY:
        ans, note = answers.get(pid, ("", None))
        ev = evidence.get(key) if key else None
        status = {"yes": 1.0, "partly": 0.5, "no": 0.0}.get(ans)
        contradicted = ev is not None and ans == "yes" and ev[0] == "gap"
        policy.append({"id": pid, "point": q, "why": why, "answer": ans or "not answered", "note": note,
                       "evidence": ev[1] if ev else None, "evidence_status": ev[0] if ev else "",
                       "score": 0.0 if contradicted else status,
                       "contradicted": contradicted})
    answered = [p for p in policy if p["score"] is not None]
    score = sum(p["score"] for p in answered) / len(POLICY)
    gaps = [p for p in policy if p["score"] in (0.0, 0.5) or p["score"] is None]
    contra = [p for p in policy if p["contradicted"]]
    checks.append(chk("Treasury policy score", "PASS" if score >= 0.8 and not contra else "REVIEW",
                      f"{score:.0%} of the model policy in place ({len(answered)} of {len(POLICY)} answered); gaps: "
                      + ", ".join(p["id"] for p in gaps)))
    if contra:
        checks.append(chk("Policy answers contradicted by the data", "FAIL",
                          "; ".join(f"{p['id']} answered yes, but {p['evidence']}" for p in contra)))
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "corp_rate": corp["rate"], "payments": len(pays), "findings": findings,
           "splits": splits, "same_person": [p["voucher"] for p in same], "over_limit": [p["voucher"] for p in over],
           "policy": policy, "policy_score": score, "checks": checks, "rules_source_quality": rules["_meta"]["source_quality"],
           "stamp": module_stamp(MODULE, eng, as_of)}
    res["_src"] = {"rules": rules, "limits": lim, "payments": [
        dict(p, date=p["date"].isoformat() if p["date"] else None, vatable="yes" if p["vatable"] else "no",
             same_owner="yes" if p["same_owner"] else "no") for p in pays]}
    pth = write_workbook(res, root, corp["rate"])
    res["workbook"] = os.path.relpath(pth, root)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "controls.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "controls", "type": "⚙ Script",
                                 "inputs": ["Input/Treasury/Payments.xlsx", "Input/Treasury/Treasury_Policy.xlsx"],
                                 "outputs": [res["workbook"], "_handoff/controls.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def gather_evidence(outputs, same, s55, v46):
    """Facts from the other treasury steps that confirm or contradict a policy answer: key -> (ok|gap, text)."""
    ev = {"maker_checker": ("gap", f"{len(same)} payment(s) were prepared and approved by one person") if same else ("ok", "no self-approval found"),
          "s55": ("gap", f"{len(s55)} payment(s) broke s.55") if s55 else ("ok", "no s.55 breach in the register"),
          "vat46": ("gap", f"{len(v46)} supply(ies) broke VAT s.46") if v46 else ("ok", "no s.46 breach")}

    def latest(name):
        f = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", name)))
        return json.load(open(f[-1], encoding="utf-8")) if f else None
    cp = latest("treasury_position.json")
    if cp:
        conc = [c for c in cp["checks"] if c["check"] == "Bank concentration"]
        ev["concentration"] = ("gap", conc[0]["detail"][:90]) if conc and conc[0]["result"] != "PASS" else ("ok", "within the limit")
        br = [c for c in cp["checks"] if "Running balance" in c["detail"] and c["result"] == "FAIL"]
        ev["reconciliation"] = ("gap", "a bank statement does not reconcile row by row") if br else ("ok", "statements reconcile")
        fv = [c for c in cp["checks"] if c["check"].startswith("Forecast vs actual")]
        ev["forecast"] = ("ok", "13-week forecast compared with actuals") if fv else ("gap", "no forecast-vs-actual comparison")
    fx = latest("fx_exposure.json")
    if fx:
        un = [c for c in fx["checks"] if "unhedged" in c["check"]]
        ev["fx"] = ("gap", un[0]["check"]) if un else ("ok", "near-term FX payables hedged")
    dc = latest("debt_calendar.json")
    if dc:
        od = [c for c in dc["checks"] if c["check"].endswith("overdue") or "breach" in c["check"].lower()]
        ev["debt"] = ("gap", "; ".join(c["check"] for c in od[:3])) if od else ("ok", "no overdue loan or covenant breach")
    tf = latest("trade_finance.json")
    if tf:
        miss = [c for c in tf["checks"] if c["check"].endswith("missed")]
        ev["trade"] = ("gap", f"{len(miss)} trade-finance deadline(s) missed") if miss else ("ok", "no deadline missed")
    return ev


def write_workbook(res, root, corp):
    """Formula-driven: the payments register, the rules (thresholds, bank channels, approval matrix, corporate rate)
    and the policy answers are inputs; every test result, total and the policy score is a formula."""
    import openpyxl
    from openpyxl.styles import Alignment, Font
    import tx_xl as X
    src = res["_src"]
    rules, pays, lim = src["rules"], src["payments"], src["limits"]
    wb = openpyxl.Workbook()
    cl, ao, stp = res["client"], res["as_of"], res["stamp"]

    # ---- Rules (inputs)
    ru = wb.active
    ru.title = "Rules"
    X.title(ru, cl, "Rules and settings", "Statute rules from config/bd-payment-rules.json (secondary reproductions of ITA "
            "2023 s.55 and VAT Act s.46: confirm against the Gazette text). Blue on yellow = input.", ao, stp)
    X.params(ru, 5, [("CorpRate", "Corporate tax rate (tax table)", corp, X.PCT2, "tax table"),
                     ("VatThr", "VAT s.46: supply value above which a bank / MFS channel is required", rules["vat_input_credit"]["threshold"],
                      X.MONEY, "VAT Act 2012 s.46(1)(a)"),
                     ("SplitThrRaw", "Split-payment test threshold, raw material", 500000, X.MONEY, "ITA s.55(m)"),
                     ("SplitThrOther", "Split-payment test threshold, other payments", 50000, X.MONEY, "ITA s.55(n)")], wb)
    IT, _, _, _ = X.data_table(ru, 11, [("category", "s.55 category", None), ("clause", "Clause", None),
                                        ("threshold", "Threshold (cash allowed up to)", X.MONEY)], rules["income_tax"],
                               widths=[48, 14, 18])
    r = 13 + len(rules["income_tax"])
    X.hdr(ru, r, ["Bank channel modes"])
    for i, m in enumerate(rules["bank_channel_modes"], start=r + 1):
        X.inp(ru.cell(i, 1), m)
    bank_rng = f"'Rules'!$A${r + 1}:$A${r + len(rules['bank_channel_modes'])}"
    r += len(rules["bank_channel_modes"]) + 2
    X.hdr(ru, r, ["Categories outside s.55"])
    excl = ["own transfer", "tax / vat / government"]
    for i, m in enumerate(excl, start=r + 1):
        X.inp(ru.cell(i, 1), m)
    excl_rng = f"'Rules'!$A${r + 1}:$A${r + len(excl)}"
    r += len(excl) + 2
    M, _, _, _ = X.data_table(ru, r, [("approver", "Approver", None), ("limit", "Approval limit", X.MONEY)],
                              [{"approver": k, "limit": v} for k, v in lim.items()] or [{}])
    cats_specific = [x["category"] for x in rules["income_tax"] if x["category"] != "other"]

    # ---- Payments register (data) and the tests (formulas)
    pt = wb.create_sheet("Payment tests", 0)
    X.title(pt, cl, "Payments register and the tests on each payment", "Register = data (blue). Tests and amounts at risk "
            "are formulas on the Rules tab.", ao, stp)
    cols = [("date", "Date", X.DATE), ("voucher", "Voucher", None), ("payee", "Payee", None), ("category", "Category", None),
            ("amount", "Amount", X.MONEY), ("mode", "Mode", None), ("vat", "VAT amount", X.MONEY),
            ("vatable", "VAT-able supply", None), ("prepared", "Prepared by", None), ("approved", "Approved by", None),
            ("same_owner", "Same-ownership supplier", None)]
    P, Pl, p0, p1 = X.data_table(pt, 5, cols, pays, widths=[11, 9, 22, 14, 13, 14, 11, 8, 12, 12, 8])
    tests = ["Bank channel", "s.55 clause", "s.55 threshold", "s.55 breach", "Not deductible", "Tax cost", "VAT lost",
             "Same person", "Over limit", "Split group count", "Split group total", "Split threshold", "Split payment"]
    X.hdr(pt, 5, tests, c0=12)
    rows = {}
    for i in range(p0, p0 + len(pays)):
        rows[pays[i - p0]["voucher"]] = i
        c = {k: f"${v}{i}" for k, v in Pl.items()}
        bank = f"L{i}"
        fm = [f"=ISNUMBER(MATCH({c['mode']},{bank_rng},0))",
              f'=IF(ISNUMBER(MATCH({c["category"]},{IT["category"]},0)),INDEX({IT["clause"]},MATCH({c["category"]},{IT["category"]},0)),'
              f'INDEX({IT["clause"]},MATCH("other",{IT["category"]},0)))',
              f'=IF(ISNUMBER(MATCH({c["category"]},{IT["category"]},0)),INDEX({IT["threshold"]},MATCH({c["category"]},{IT["category"]},0)),'
              f'INDEX({IT["threshold"]},MATCH("other",{IT["category"]},0)))',
              f"=AND(NOT({bank}),NOT(ISNUMBER(MATCH({c['category']},{excl_rng},0))),{c['amount']}>N{i})",
              f"=IF(O{i},{c['amount']},0)", f"=P{i}*CorpRate",
              f'=IF(AND({c["vatable"]}="yes",{c["amount"]}>VatThr,NOT({bank}),{c["same_owner"]}<>"yes"),{c["vat"]},0)',
              f'=AND({c["prepared"]}<>"",{c["prepared"]}={c["approved"]})',
              f"=IF(ISNUMBER(MATCH({c['approved']},{M['approver']},0)),{c['amount']}>INDEX({M['limit']},MATCH({c['approved']},{M['approver']},0)),FALSE)",
              f"=IF(OR({bank},{c['date']}=\"\"),0,COUNTIFS({P['payee']},{c['payee']},{P['date']},{c['date']},$L${p0}:$L${p1},FALSE))",
              f"=IF(U{i}=0,0,SUMIFS({P['amount']},{P['payee']},{c['payee']},{P['date']},{c['date']},$L${p0}:$L${p1},FALSE))",
              f"=IF(COUNTIFS({P['payee']},{c['payee']},{P['date']},{c['date']},$L${p0}:$L${p1},FALSE,{P['category']},\"<>raw material\")=0,"
              f"SplitThrRaw,SplitThrOther)",
              f"=AND(U{i}>=2,_xlfn.MAXIFS({P['amount']},{P['payee']},{c['payee']},{P['date']},{c['date']},$L${p0}:$L${p1},FALSE)<=W{i},V{i}>W{i})"]
        for j, x in enumerate(fm, start=12):
            X.f(pt.cell(i, j), x, X.MONEY if j in (14, 16, 17, 18, 22, 23) else None)
    tot = p0 + len(pays)
    pt.cell(tot, 1, "Total").font = Font(bold=True)
    for j, col in ((16, "P"), (17, "Q"), (18, "R")):
        X.f(pt.cell(tot, j), f"=SUM({col}{p0}:{col}{p1})", X.MONEY, bold=True)
    for j, col in ((15, "O"), (19, "S"), (20, "T"), (24, "X")):
        X.f(pt.cell(tot, j), f"=COUNTIF({col}{p0}:{col}{p1},TRUE)", "0", bold=True)
    pt.auto_filter.ref = f"A5:X{p1}"
    pt.freeze_panes = "C6"
    for j in range(12, 25):
        pt.column_dimensions[X.col(j)].width = 12

    # ---- Findings (links to the test rows)
    fd = wb.create_sheet("Findings", 1)
    X.title(fd, cl, "Payments that break a rule", "Each figure links to the Payment tests tab.", ao, stp)
    X.hdr(fd, 5, ["Test", "Voucher", "Date", "Payee", "Category", "Mode", "Amount", "Not deductible", "Tax cost", "Input VAT lost"])
    expect = []
    for k, x in enumerate(res["findings"], start=6):
        i = rows[x["voucher"]]
        fd.cell(k, 1, x["test"])
        for j, colk in ((2, "voucher"), (3, "date"), (4, "payee"), (5, "category"), (6, "mode"), (7, "amount")):
            X.f(fd.cell(k, j), f"='Payment tests'!{Pl[colk]}{i}", X.MONEY if j == 7 else (X.DATE if j == 3 else None))
        ita = x["test"].startswith("ITA")
        X.f(fd.cell(k, 8), f"='Payment tests'!P{i}" if ita else "=0", X.MONEY)
        X.f(fd.cell(k, 9), f"='Payment tests'!Q{i}" if ita else "=0", X.MONEY)
        X.f(fd.cell(k, 10), "=0" if ita else f"='Payment tests'!R{i}", X.MONEY)
        expect += [("Findings", f"H{k}", x["disallowed"], f"{x['voucher']} not deductible"),
                   ("Findings", f"I{k}", x["tax_cost"], f"{x['voucher']} tax cost"),
                   ("Findings", f"J{k}", x["vat_lost"], f"{x['voucher']} VAT lost")]
    n = 5 + len(res["findings"])
    fd.cell(n + 1, 1, "Total").font = Font(bold=True)
    for j, col in ((8, "H"), (9, "I"), (10, "J")):
        X.f(fd.cell(n + 1, j), f"=SUM({col}6:{col}{max(6, n)})", X.MONEY, bold=True)
    for col, w in zip("ABCDEFGHIJ", (14, 10, 11, 24, 13, 14, 13, 14, 12, 13)):
        fd.column_dimensions[col].width = w
    expect += [("Payment tests", f"S{tot}", len(res["same_person"]), "payments self-approved"),
               ("Payment tests", f"T{tot}", len(res["over_limit"]), "payments over the approver's limit"),
               ("Payment tests", f"X{tot}", sum(s["count"] for s in res["splits"]), "payments in split groups")]

    # ---- Policy
    po = wb.create_sheet("Policy", 2)
    X.title(po, cl, "Treasury policy against the model", "Answers and the evidence status from the other steps are inputs; "
            "the score is a formula: yes = 1, partly = 0.5, no / not answered = 0; a 'yes' the data contradicts scores 0.",
            ao, stp)
    X.hdr(po, 5, ["ID", "Policy point", "Answer", "Evidence status (ok / gap)", "Contradicted", "Score",
                  "Evidence from the treasury steps", "Client note"])
    for k, p in enumerate(res["policy"], start=6):
        po.cell(k, 1, p["id"])
        po.cell(k, 2, p["point"])
        X.inp(po.cell(k, 3), p["answer"])
        X.inp(po.cell(k, 4), p.get("evidence_status") or "")
        X.f(po.cell(k, 5), f'=AND(C{k}="yes",D{k}="gap")')
        X.f(po.cell(k, 6), f'=IF(E{k},0,IF(C{k}="yes",1,IF(C{k}="partly",0.5,0)))', "0.0")
        po.cell(k, 7, p["evidence"])
        po.cell(k, 8, p["note"])
    m = 5 + len(res["policy"])
    po.cell(m + 1, 2, "Score").font = Font(bold=True)
    X.f(po.cell(m + 1, 6), f"=SUM(F6:F{m})/ROWS(F6:F{m})", "0%", bold=True)
    expect.append(("Policy", f"F{m + 1}", res["policy_score"], "policy score"))
    for col, w in zip("ABCDEFGH", (6, 70, 12, 12, 12, 7, 50, 30)):
        po.column_dimensions[col].width = w
    ck = X.checks_sheet(wb, cl, ao, stp, res["checks"])
    ck.cell(4, 1, "Rules: config/bd-payment-rules.json (secondary reproductions of ITA 2023 s.55 and VAT Act s.46).")
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Controls_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    ap.add_argument("--make-template", metavar="FOLDER")
    a = ap.parse_args(argv)
    if a.make_template:
        print(f"[{MODULE}] wrote", *make_template(a.make_template))
        return 0
    res, root = build(a.client, a.as_of)
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
