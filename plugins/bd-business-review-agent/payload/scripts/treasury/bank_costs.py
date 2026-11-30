"""Treasury module (6), feature 8: bank-cost review.

What each bank really costs the company in a year, and where a better price is available:
  * charges and duties actually debited (cash position statements, annualised): service / maintenance / SMS
    charges, excise duty on balances, source tax on interest, commissions -- with duplicates and charges the
    tariff does not list flagged;
  * interest on loans and lines with the bank (debt calendar, outstanding x rate);
  * LC and guarantee commission (trade-finance register x the bank's tariff, annualised by days outstanding);
  * the cost of LC margin money: margin held x (the company's borrowing rate - the rate the margin earns);
  * interest earned on deposits with the bank (an offset).
Workbook: every cost, volume and saving is an Excel formula on the input / data tabs (checked against this
engine in Excel on every run).
Against the tariff and quotes the firm collects (Bank_Costs.xlsx: one row per bank and item), the saving if each
volume were priced at the best quote among the company's banks -- a negotiation list, largest first.

Input: Input/Treasury/Bank_Costs.xlsx (blank: --make-template). Output:
<outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Bank_Costs_BDT.xlsx and _handoff/bank_costs.json.

    python scripts/treasury/bank_costs.py [--client X] [--as-of YYYY-MM-DD]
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
from cash_position import _paths  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
ITEMS = [("term_loan_rate", "Term loan interest rate", "rate"), ("od_cc_rate", "OD / CC interest rate", "rate"),
         ("lc_commission", "LC opening commission per quarter", "rate"), ("acceptance_commission", "Acceptance commission per quarter", "rate"),
         ("guarantee_commission", "Guarantee commission per quarter", "rate"), ("margin_deposit_rate", "Interest paid on LC margin", "rate"),
         ("snd_rate", "SND deposit rate", "rate"), ("maintenance_fee", "Account maintenance fee per half-year", "amount")]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def latest(outputs, name):
    f = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", name)))
    return json.load(open(f[-1], encoding="utf-8")) if f else None


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tariff"
    ws.append(["Bank", "Item", "Value", "Source / date"])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    dv = DataValidation(type="list", formula1='"' + ",".join(k for k, _, _ in ITEMS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("B2:B200")
    nt = wb.create_sheet("Items")
    nt.append(["Item", "Meaning", "Unit"])
    for k, lab, u in ITEMS:
        nt.append([k, lab, "annual rate (0.12 = 12%)" if u == "rate" and "quarter" not in lab else
                   ("rate per quarter (0.004 = 0.40%)" if "quarter" in lab else "BDT")])
    for w_, cols in ((ws, (20, 24, 12, 40)), (nt, (24, 40, 30))):
        for i, wd in enumerate(cols, start=1):
            w_.column_dimensions[openpyxl.utils.get_column_letter(i)].width = wd
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def build(client=None, as_of=None):
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    p = os.path.join(inputs, "Treasury", "Bank_Costs.xlsx")
    tariff = {}
    if os.path.exists(p):
        import openpyxl
        wb = openpyxl.load_workbook(p, data_only=True)
        for r in list(wb["Tariff"].iter_rows(values_only=True))[1:]:
            if r and r[0] and r[1] and r[2] not in (None, ""):
                tariff.setdefault(str(r[0]).strip(), {})[str(r[1]).strip()] = float(r[2])
    cp, dc, tf = latest(outputs, "treasury_position.json"), latest(outputs, "debt_calendar.json"), latest(outputs, "trade_finance.json")
    if not cp:
        raise SystemExit(f"[{MODULE}] run cash_position.py first")
    as_of = dt.date.fromisoformat(str(as_of or cp["as_of"])[:10])
    checks = []
    banks = sorted({a["bank"] for a in cp["accounts"]} | ({ln["bank"] for ln in dc["loans"]} if dc else set())
                   | ({x["bank"] for x in tf["instruments"]} if tf else set()) | set(tariff))
    cost = {b: {"charges": 0.0, "interest": 0.0, "lc_commission": 0.0, "guarantee_commission": 0.0, "margin_cost": 0.0,
                "deposit_income": 0.0} for b in banks}
    # ---- charges from statements, annualised over the statement period
    tx = [t for t in cp["transactions"] if t["category"] == "Bank charges and duties"]
    days = max(1, (dt.date.fromisoformat(cp["as_of"]) - min(dt.date.fromisoformat(s["start"]) for s in cp["statements"])).days + 1)
    ann = 365 / days
    rate_of = {a["id"]: (a.get("fx") or 1) for a in cp["accounts"]}
    detail_charges = []
    for t in tx:
        amt = (t["debit"] - t["credit"]) * rate_of.get(t["account"], 1)
        cost[t["bank"]]["charges"] += amt * ann
        detail_charges.append({"date": t["date"], "bank": t["bank"], "account": t["account"], "description": t["description"],
                               "amount": amt})
    seen, dups = {}, []
    for c in detail_charges:
        k = (c["account"], c["date"], round(c["amount"], 2), c["description"].upper())
        if k in seen:
            dups.append(c)
        seen[k] = 1
    if dups:
        checks.append(chk("Duplicate charges", "REVIEW", f"{len(dups)} charge(s) debited twice on the same day for the same "
                                                         "amount, e.g. " + "; ".join(f"{d['bank']} {d['date']} {d['description'][:30]} "
                                                                                    f"{d['amount']:,.0f}" for d in dups[:3])
                          + ": ask the bank to reverse"))
    # charges the tariff does not cover (a bank with charges but no tariff, or excise duty is statutory -> fine)
    untariffed = sorted({c["bank"] for c in detail_charges if c["bank"] not in tariff})
    if untariffed:
        checks.append(chk("Charges without a tariff", "REVIEW", f"charges debited by {', '.join(untariffed)} but no tariff / "
                                                                "schedule of charges on file: ask for it (banks must publish one)"))
    # ---- interest on loans and deposits
    borrow_rate = None
    if dc:
        tot = sum(ln["outstanding_bdt"] for ln in dc["loans"] if ln["outstanding_bdt"])
        borrow_rate = sum(ln["outstanding_bdt"] * ln["rate"] for ln in dc["loans"]) / tot if tot else None
        for ln in dc["loans"]:
            cost[ln["bank"]]["interest"] += ln["outstanding_bdt"] * ln["rate"]
    for a in cp["accounts"]:
        r = tariff.get(a["bank"], {}).get("snd_rate") if "snd" in a["type"].lower() else None
        if r and (a["bdt"] or 0) > 0 and not a["restricted"]:
            cost[a["bank"]]["deposit_income"] += a["bdt"] * r
    # ---- trade finance commissions and margin cost
    vols = {b: {"lc": 0.0, "guarantee": 0.0, "margin": 0.0, "term": 0.0, "od": 0.0} for b in cost}
    if tf:
        for x in tf["instruments"]:
            if x["status"] != "open" or x.get("Settled date") or not x.get("bdt"):
                continue
            t = tariff.get(x["bank"], {})
            if x["type"] == "Bank guarantee":
                cost[x["bank"]]["guarantee_commission"] += x["bdt"] * t.get("guarantee_commission", 0) * 4
                vols[x["bank"]]["guarantee"] += x["bdt"]
            elif x["type"] in ("Import LC (sight)", "Import LC (usance)", "Back-to-back LC"):
                cost[x["bank"]]["lc_commission"] += x["bdt"] * t.get("lc_commission", 0) * 4
                vols[x["bank"]]["lc"] += x["bdt"]
            if x.get("margin"):
                vols[x["bank"]]["margin"] += x["margin"]
                if borrow_rate is not None:
                    cost[x["bank"]]["margin_cost"] += x["margin"] * max(0.0, borrow_rate - t.get("margin_deposit_rate", 0.0))
    if dc:
        for ln in dc["loans"]:
            vols[ln["bank"]]["od" if ln["type"] == "OD / CC" else "term"] += ln["outstanding_bdt"]
    for b in cost:
        c = cost[b]
        c["total"] = c["charges"] + c["interest"] + c["lc_commission"] + c["guarantee_commission"] + c["margin_cost"] - c["deposit_income"]
    # ---- savings at the best quote among the company's banks
    savings = []
    for item, vol_key, mult in (("term_loan_rate", "term", 1), ("od_cc_rate", "od", 1), ("lc_commission", "lc", 4),
                                ("guarantee_commission", "guarantee", 4)):
        quotes = {b: t[item] for b, t in tariff.items() if item in t}
        if len(quotes) < 2:
            continue
        best_b = min(quotes, key=quotes.get)
        for b, q in quotes.items():
            v = vols.get(b, {}).get(vol_key, 0.0)
            if v and q > quotes[best_b] + 1e-12:
                savings.append({"bank": b, "item": item, "volume": v, "current": q, "best": quotes[best_b], "best_bank": best_b,
                                "saving": v * (q - quotes[best_b]) * mult})
    savings.sort(key=lambda s: -s["saving"])
    if savings:
        checks.append(chk("Negotiation list", "REVIEW", "; ".join(
            f"{s['bank']} {s['item'].replace('_', ' ')} {s['current']:.2%} vs {s['best']:.2%} at {s['best_bank']}: "
            f"{s['saving']:,.0f} BDT a year" for s in savings[:4])))
    ex = sum(c["amount"] for c in detail_charges if "EXCISE" in c["description"].upper())
    if ex:
        checks.append(chk("Excise duty on balances", "INFO", f"{ex:,.0f} BDT in the period: a statutory duty on account "
                                                             "balances, not a bank fee -- fewer, larger accounts can cost less"))
    total = sum(c["total"] for c in cost.values())
    checks.insert(0, chk("All-in bank cost", "PASS", f"{total:,.0f} BDT a year across {len(cost)} banks; largest "
                                                     + ", ".join(f"{b} {cost[b]['total']:,.0f}" for b in sorted(cost, key=lambda b: -cost[b]['total'])[:3])))
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "period_days": days, "annualise": ann, "borrow_rate": borrow_rate, "cost": cost,
           "volumes": vols, "tariff": tariff, "savings": savings, "charges": detail_charges, "duplicates": dups,
           "checks": checks, "stamp": module_stamp(MODULE, eng, as_of)}
    res["_src"] = {"start": min(st["start"] for st in cp["statements"]), "accounts": cp["accounts"],
                   "loans": dc["loans"] if dc else [], "instruments": tf["instruments"] if tf else [],
                   "charges": [{k: t.get(k) for k in ("date", "bank", "account", "description", "debit", "credit")} for t in tx]}
    pth = write_workbook(res, root)
    res["workbook"] = os.path.relpath(pth, root)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "bank_costs.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "bank_costs", "type": "⚙ Script",
                                 "inputs": ["Input/Treasury/Bank_Costs.xlsx", "_handoff/treasury_position.json",
                                            "_handoff/debt_calendar.json", "_handoff/trade_finance.json"],
                                 "outputs": [res["workbook"], "_handoff/bank_costs.json"], "result": "BUILT"})
    return res, root


LC_TYPES = ("Import LC (sight)", "Import LC (usance)", "Back-to-back LC")
VOL_KEY = {"term_loan_rate": "term", "od_cc_rate": "od", "lc_commission": "lc", "guarantee_commission": "guarantee"}


def write_workbook(res, root):
    """Formula-driven: the records the engine used are on input / data tabs; every cost, volume, quote and saving is
    a formula. excel_check() proves Excel = engine and writes the result on the Checks tab."""
    import openpyxl
    import tx_xl as X
    src = res["_src"]
    wb = openpyxl.Workbook()
    cl, ao, stp = res["client"], res["as_of"], res["stamp"]

    # ---- Inputs: parameters, tariff, periods
    pi = wb.active
    pi.title = "Inputs"
    X.title(pi, cl, "Inputs: parameters and the banks' tariff", "Blue on yellow = input or data. Every other number in "
            "this workbook is a formula on these tabs.", ao, stp)
    P = X.params(pi, 5, [("PeriodStart", "First statement date (charges period starts)", src["start"], X.DATE, "cash position"),
                         ("AsOf", "As of (charges period ends)", ao, X.DATE, ""),
                         ("DayCount", "Days in a year (annualising)", 365, "0", "convention"),
                         ("PerQuarter", "Commission periods in a year (quarterly tariff)", 4, "0", "tariff basis")], wb)
    r = 11
    pi.cell(r, 1, "Charges period (days)")
    X.f(pi.cell(r, 2), "=MAX(1,AsOf-PeriodStart+1)", "0")
    wb.defined_names["PeriodDays"] = openpyxl.workbook.defined_name.DefinedName("PeriodDays", attr_text=f"'Inputs'!$B${r}")
    pi.cell(r + 1, 1, "Annualising factor (days in a year / period days)")
    X.f(pi.cell(r + 1, 2), "=DayCount/PeriodDays", "0.00")
    wb.defined_names["Annualise"] = openpyxl.workbook.defined_name.DefinedName("Annualise", attr_text=f"'Inputs'!$B${r + 1}")
    tar = [{"bank": b, "item": k, "value": v} for b, t in sorted(res["tariff"].items()) for k, v in sorted(t.items())]
    T, _, _, _ = X.data_table(pi, 15, [("bank", "Tariff: bank", None), ("item", "Item", None), ("value", "Value", "0.0000")],
                              tar or [{"bank": "", "item": "", "value": None}], widths=[48, 22, 12])
    per = [{"item": "term_loan_rate", "p": "=1"}, {"item": "od_cc_rate", "p": "=1"},
           {"item": "lc_commission", "p": "=PerQuarter"}, {"item": "guarantee_commission", "p": "=PerQuarter"}]
    rp = 17 + len(tar) + 1
    X.hdr(pi, rp, ["Negotiation item", "Periods a year"])
    for i, x in enumerate(per, start=rp + 1):
        pi.cell(i, 1, x["item"])
        X.f(pi.cell(i, 2), x["p"], "0")
    per_rng = f"'Inputs'!$A${rp + 1}:$B${rp + len(per)}"
    rl = rp + len(per) + 2
    X.hdr(pi, rl, ["LC types (commission at the LC rate)"])
    for i, t in enumerate(LC_TYPES, start=rl + 1):
        pi.cell(i, 1, t)
    lc_rng = f"'Inputs'!$A${rl + 1}:$A${rl + len(LC_TYPES)}"

    # ---- data tabs
    ws = wb.create_sheet("Accounts")
    X.title(ws, cl, "Bank accounts (cash position)", "Data from the cash position step.", ao, stp)
    A, Al, a0, a1 = X.data_table(ws, 5, [("id", "Account", None), ("bank", "Bank", None), ("type", "Type", None),
                                         ("balance", "Balance (currency)", X.MONEY), ("fx", "Rate to BDT", "0.0000"),
                                         ("restricted", "Restricted", None)], src["accounts"], widths=[14, 22, 18, 16, 10, 10])
    X.hdr(ws, 5, ["BDT"], c0=7)
    for i in range(a0, a0 + len(src["accounts"])):
        X.f(ws.cell(i, 7), f"=D{i}*E{i}", X.MONEY)
    A["bdt"] = f"'Accounts'!$G${a0}:$G${a1}"
    ws = wb.create_sheet("Loans")
    X.title(ws, cl, "Loans and lines (debt calendar)", "Data from the debt calendar step.", ao, stp)
    L, _, l0, l1 = X.data_table(ws, 5, [("id", "Loan", None), ("bank", "Bank", None), ("type", "Type", None),
                                        ("outstanding", "Outstanding (currency)", X.MONEY), ("fx", "Rate to BDT", "0.0000"),
                                        ("rate", "Interest rate", X.PCT2)], src["loans"] or [{}], widths=[12, 22, 16, 16, 10, 10])
    X.hdr(ws, 5, ["Outstanding (BDT)"], c0=7)
    for i in range(l0, l0 + len(src["loans"])):
        X.f(ws.cell(i, 7), f"=D{i}*E{i}", X.MONEY)
    L["bdt"] = f"'Loans'!$G${l0}:$G${l1}"
    ws = wb.create_sheet("Instruments")
    X.title(ws, cl, "Trade-finance instruments (trade-finance register)", "Data from the trade-finance step.", ao, stp)
    I, _, i0, i1 = X.data_table(ws, 5, [("id", "Instrument", None), ("bank", "Bank", None), ("type", "Type", None),
                                         ("status", "Status", None), ("Settled date", "Settled", None),
                                         ("amount", "Amount (currency)", X.MONEY), ("rate", "Rate to BDT", "0.0000"),
                                         ("margin", "Margin (BDT)", X.MONEY)], src["instruments"] or [{}],
                                widths=[12, 22, 22, 10, 12, 16, 10, 14])
    X.hdr(ws, 5, ["Amount (BDT)"], c0=9)
    for i in range(i0, i0 + len(src["instruments"])):
        X.f(ws.cell(i, 9), f"=IF(F{i}=\"\",0,F{i}*IF(G{i}=\"\",1,G{i}))", X.MONEY)
    I["bdt"] = f"'Instruments'!$I${i0}:$I${i1}"
    ws = wb.create_sheet("Charges")
    X.title(ws, cl, "Charges and duties debited", "Statement lines (data); BDT amount is a formula.", ao, stp)
    C, _, c0, c1 = X.data_table(ws, 5, [("date", "Date", None), ("bank", "Bank", None), ("account", "Account", None),
                                        ("description", "Description", None), ("debit", "Debit", X.MONEY),
                                        ("credit", "Credit", X.MONEY)], src["charges"] or [{}], widths=[12, 22, 14, 40, 12, 12])
    X.hdr(ws, 5, ["Amount (BDT)"], c0=7)
    for i in range(c0, c0 + len(src["charges"])):
        X.f(ws.cell(i, 7), f"=(E{i}-F{i})*IFERROR(INDEX({A['fx']},MATCH(C{i},{A['id']},0)),1)", X.MONEY)
    C["bdt"] = f"'Charges'!$G${c0}:$G${c1}"

    def tariff(bank_ref, item):
        return f'SUMIFS({T["value"]},{T["bank"]},{bank_ref},{T["item"]},"{item}")'
    open_ok = f'({I["status"]}="open")*({I["Settled date"]}="")*({I["bdt"]}<>0)'
    lc_vol = lambda b: f"SUMPRODUCT(({I['bank']}={b})*{open_ok}*ISNUMBER(MATCH({I['type']},{lc_rng},0))*{I['bdt']})"  # noqa: E731
    g_vol = lambda b: f"SUMPRODUCT(({I['bank']}={b})*{open_ok}*({I['type']}=\"Bank guarantee\")*{I['bdt']})"  # noqa: E731
    borrow = f"IF(SUM({L['bdt']})=0,\"\",SUMPRODUCT({L['bdt']},{L['rate']})/SUM({L['bdt']}))"

    # ---- By_Bank
    ws = wb.create_sheet("By_Bank", 0)
    X.title(ws, cl, "What each bank costs a year (BDT)", "Every figure is a formula on the Inputs and data tabs.", ao, stp)
    ws["A4"] = "Company's average borrowing rate (weighted by outstanding)"
    X.f(ws["B4"], "=" + borrow, X.PCT2)
    X.hdr(ws, 5, ["Bank", "Charges & duties (annualised)", "Interest", "LC commission", "Guarantee commission",
                  "Margin money cost", "Less: deposit interest", "All-in cost", "Share"])
    banks = sorted(res["cost"], key=lambda b: -res["cost"][b]["total"])
    expect = []
    for k, b in enumerate(banks, start=6):
        ws.cell(k, 1, b)
        bb = f"$A{k}"
        fs = [f"=SUMIFS({C['bdt']},{C['bank']},{bb})*Annualise",
              f"=SUMPRODUCT(({L['bank']}={bb})*{L['bdt']}*{L['rate']})",
              f"={lc_vol(bb)}*{tariff(bb, 'lc_commission')}*PerQuarter",
              f"={g_vol(bb)}*{tariff(bb, 'guarantee_commission')}*PerQuarter",
              f"=IF($B$4=\"\",0,SUMPRODUCT(({I['bank']}={bb})*{open_ok}*{I['margin']})*MAX(0,$B$4-{tariff(bb, 'margin_deposit_rate')}))",
              f"=SUMPRODUCT(({A['bank']}={bb})*ISNUMBER(SEARCH(\"snd\",{A['type']}))*({A['restricted']}=FALSE)*({A['bdt']}>0)*{A['bdt']})"
              f"*{tariff(bb, 'snd_rate')}"]
        for j, fm in enumerate(fs, start=2):
            X.f(ws.cell(k, j), fm, X.MONEY)
        X.f(ws.cell(k, 8), f"=SUM(B{k}:F{k})-G{k}", X.MONEY)
        c = res["cost"][b]
        for j, key in enumerate(("charges", "interest", "lc_commission", "guarantee_commission", "margin_cost",
                                 "deposit_income", "total"), start=2):
            expect.append(("By_Bank", f"{X.col(j)}{k}", c[key], f"{b} {key}"))
    last = 5 + len(banks)
    for k in range(6, last + 1):
        X.f(ws.cell(k, 9), f"=IF($H${last + 1}=0,0,H{k}/$H${last + 1})", "0%")
    ws.cell(last + 1, 1, "Total").font = openpyxl.styles.Font(bold=True)
    for j in range(2, 9):
        X.f(ws.cell(last + 1, j), f"=SUM({X.col(j)}6:{X.col(j)}{last})", X.MONEY, bold=True)
    for i, w in enumerate((22, 16, 14, 14, 14, 14, 16, 16, 8), start=1):
        ws.column_dimensions[X.col(i)].width = w

    # ---- Negotiation
    sv = wb.create_sheet("Negotiation", 1)
    X.title(sv, cl, "Savings at the best quote among the company's banks", "Saving = volume x (current - best) x periods "
            "a year; every figure is a formula.", ao, stp)
    X.hdr(sv, 5, ["Bank", "Item", "Volume (BDT)", "Current", "Best", "Best at", "Periods a year", "Saving a year"])
    for k, s in enumerate(res["savings"], start=6):
        sv.cell(k, 1, s["bank"])
        sv.cell(k, 2, s["item"])
        b, it = f"$A{k}", f"$B{k}"
        vol = {"term": f"SUMPRODUCT(({L['bank']}={b})*({L['type']}<>\"OD / CC\")*{L['bdt']})",
               "od": f"SUMPRODUCT(({L['bank']}={b})*({L['type']}=\"OD / CC\")*{L['bdt']})",
               "lc": lc_vol(b), "guarantee": g_vol(b)}[VOL_KEY[s["item"]]]
        X.f(sv.cell(k, 3), "=" + vol, X.MONEY)
        X.f(sv.cell(k, 4), f"=SUMIFS({T['value']},{T['bank']},{b},{T['item']},{it})", X.PCT2)
        X.f(sv.cell(k, 5), f"=_xlfn.MINIFS({T['value']},{T['item']},{it})", X.PCT2)
        X.f(sv.cell(k, 6), f"=LOOKUP(2,1/(({T['item']}={it})*({T['value']}=E{k})),{T['bank']})")
        X.f(sv.cell(k, 7), f"=VLOOKUP({it},{per_rng},2,FALSE)", "0")
        X.f(sv.cell(k, 8), f"=C{k}*(D{k}-E{k})*G{k}", X.MONEY)
        expect += [("Negotiation", f"C{k}", s["volume"], f"{s['bank']} {s['item']} volume"),
                   ("Negotiation", f"H{k}", s["saving"], f"{s['bank']} {s['item']} saving"),
                   ("Negotiation", f"F{k}", s["best_bank"], f"{s['item']} best bank")]
    for i, w in enumerate((20, 22, 16, 9, 9, 20, 9, 14), start=1):
        sv.column_dimensions[X.col(i)].width = w
    X.checks_sheet(wb, cl, ao, stp, res["checks"])
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Bank_Costs_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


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
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
