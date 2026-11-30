"""Treasury module (6), feature 5: surplus-cash investment plan.

How much cash the company does not need, for how long, and where it could earn the most after tax without
breaking the minimum cash or putting too much at one bank.

  1. Path: available operating cash today (cash position) rolled forward with the 13-week forecast's weekly net
     cash flow (Base), week by week.
  2. Tranches: 'not needed for the whole forecast' = lowest point of the path less the minimum cash (invest 3
     months or longer); 'not needed for 4 weeks' = lowest point over the next 4 weeks, less the minimum and less the
     first tranche (invest up to a month); the rest stays liquid.
  3. Options: the bank FDR / SND and treasury-bill quotes the firm enters, compared on the yield after the tax
     withheld at source (cash in hand) and after corporate tax (the economic yield). Rates from the tax table:
     interest on deposits 20% for companies, interest on securities 10% (BD-WHT-INT-DEPOSIT / -SECURITIES,
     secondary sources, open items) and the company-category corporate rate.
  4. Allocation: each tranche to the best eligible option (tenor within the tranche, minimum amount, acceptable bank
     rating, quote not stale), keeping every bank at or below the concentration limit, spilling to the next best.
  5. Holdings: existing FDRs / T-bills maturing in the next 90 days (renew or redeem), and FDRs under lien.

Input: Input/Treasury/Investments.xlsx (blank: --make-template) -- Options, Holdings and Settings tabs.
Output: <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Surplus_Investment_BDT.xlsx and
_handoff/surplus_investment.json.

    python scripts/treasury/surplus_investment.py [--client X] [--as-of YYYY-MM-DD]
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
from cash_position import _paths, is_operating  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402
from statements import to_date  # noqa: E402

MODULE, VERSION = "Treasury", "1.0"
KINDS = ["SND", "FDR", "T-bill", "T-bond", "Other"]
SETTINGS = [("as_of", None, "YYYY-MM-DD (default: the cash position's as-of date)"),
            ("min_cash", None, "minimum operating cash (default: the cash position's setting)"),
            ("company_category", "non_listed_company", "tax-table company category (corporate rate)"),
            ("cashless", "no", "yes if every receipt and payment goes through banks"),
            ("max_bank_share", 0.40, "most of the company's cash and deposits allowed at one bank"),
            ("min_rating", "A", "lowest acceptable long-term bank rating (CRISL / ECRL scale); blank = no screen"),
            ("quote_max_age_days", 7, "rate quotes older than this are flagged"),
            ("short_tranche_weeks", 4, "weeks for the short tranche")]
RATING_ORDER = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B", "C", "D"]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Options"
    ws.append(["Option", "Kind", "Bank / issuer", "Gross rate", "Tenor (days)", "Minimum amount", "Bank rating",
               "Quote date", "Early-break terms"])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    dv = DataValidation(type="list", formula1='"' + ",".join(KINDS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("B2:B60")
    hs = wb.create_sheet("Holdings")
    hs.append(["ID", "Kind", "Bank / issuer", "Amount", "Gross rate", "Start date", "Maturity date", "Under lien",
               "Lien for", "Auto-renew"])
    for c in hs[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    for k, v, n in SETTINGS:
        st.append([k, v, n])
    for w in (ws, hs, st):
        for i in range(1, 11):
            w.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 16
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_input(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(n):
        it = wb[n].iter_rows(values_only=True)
        hdr = [str(h).strip() if h else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and r[0]]
    opts = [{"name": str(r["Option"]), "kind": str(r.get("Kind") or "Other"), "bank": str(r.get("Bank / issuer") or ""),
             "rate": float(r.get("Gross rate") or 0), "tenor": int(r.get("Tenor (days)") or 0),
             "min": float(r.get("Minimum amount") or 0), "rating": str(r.get("Bank rating") or "").strip().upper(),
             "quote_date": to_date(r.get("Quote date")) if r.get("Quote date") else None,
             "break": r.get("Early-break terms")} for r in rows("Options")]
    hold = [{"id": str(r["ID"]), "kind": str(r.get("Kind") or ""), "bank": str(r.get("Bank / issuer") or ""),
             "amount": float(r.get("Amount") or 0), "rate": float(r.get("Gross rate") or 0),
             "start": to_date(r.get("Start date")) if r.get("Start date") else None,
             "maturity": to_date(r.get("Maturity date")) if r.get("Maturity date") else None,
             "lien": str(r.get("Under lien") or "").lower() in ("yes", "y", "true", "1"), "lien_for": r.get("Lien for"),
             "auto_renew": str(r.get("Auto-renew") or "").lower() in ("yes", "y", "true", "1")} for r in rows("Holdings")]
    st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]}
    return opts, hold, st


def build(client=None, as_of=None):
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    p = os.path.join(tdir, "Investments.xlsx")
    if not os.path.exists(p):
        raise SystemExit(f"[{MODULE}] no {p}: create it with --make-template")
    opts, hold, st = read_input(p)
    pos = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", "treasury_position.json")))
    if not pos:
        raise SystemExit(f"[{MODULE}] run cash_position.py first: the plan starts from the actual cash position")
    cp = json.load(open(pos[-1], encoding="utf-8"))
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or cp["as_of"])[:10])
    checks = []
    if cp["as_of"] != as_of.isoformat():
        checks.append(chk("Cash position date", "REVIEW", f"available cash taken from the cash position of {cp['as_of']}"))
    op_accts = [a for a in cp["accounts"] if is_operating(a)]
    avail = sum(a["bdt"] or 0 for a in op_accts)
    min_cash = float(st.get("min_cash") or cp["totals"]["min_cash"] or 0)

    # ---- forward path from the 13-week forecast
    c13s = sorted(glob.glob(os.path.join(outputs, "*", "_handoff", "cash13.json")), key=os.path.getmtime)
    path, weeks = [("now", avail)], []
    if c13s:
        c13 = json.load(open(c13s[-1], encoding="utf-8"))
        W = c13["scenarios"]["Base"]["weekly"]
        for i, w in enumerate(c13["weeks"], start=1):
            if dt.date.fromisoformat(w) > as_of:
                net = W["receipts"][i] - W["disbursements"][i] + W["interest"][i]
                weeks.append({"week": i, "start": w, "net": net})
                path.append((w, path[-1][1] + net))
        if not weeks:
            checks.append(chk("Forecast horizon", "FAIL", f"the 13-week forecast {c13['engagement']} has no weeks after "
                                                          f"{as_of}: roll it forward before planning investments"))
        else:
            checks.append(chk("Forecast used", "PASS", f"{c13['engagement']} Base, {len(weeks)} week(s) after {as_of}"))
    else:
        checks.append(chk("Forecast", "FAIL", "no 13-week forecast: without one, only cash above the minimum today is "
                                              "known, not how long it is free"))
    sw = int(st.get("short_tranche_weeks") or 4)
    low_all = min(v for _, v in path)
    low_short = min(v for _, v in path[:sw + 1])
    long_t = max(0.0, low_all - min_cash) if weeks else 0.0
    short_t = max(0.0, low_short - min_cash - long_t) if weeks else max(0.0, avail - min_cash)
    liquid = avail - long_t - short_t
    long_days = 7 * len(weeks)
    if low_all < min_cash and weeks:
        wk = next(w for w, v in path if v == low_all)
        checks.append(chk("Forecast falls below the minimum cash", "FAIL",
                          f"lowest {low_all:,.0f} BDT (week of {wk}) vs minimum {min_cash:,.0f}: no long-term surplus; "
                          "line up the overdraft / CC headroom instead of investing"))

    # ---- options: yields after tax
    tbl = tax_tables.load()
    cat = str(st.get("company_category") or "non_listed_company")
    cashless = str(st.get("cashless") or "no").lower() in ("yes", "y", "true")
    corp = tax_tables.corp_rate(cat, dt.date(as_of.year if as_of.month >= 7 else as_of.year - 1, 7, 1), cashless=cashless,
                                table=tbl, hold_last=True)
    wd = tax_tables.lookup("wht_interest_deposit", "BD", as_of, tbl)
    ws_ = tax_tables.lookup("wht_interest_securities", "BD", as_of, tbl)
    tds = {"deposit": wd["value"]["company"], "securities": ws_["value"]["company"]}   # the company is the payee
    minr = str(st.get("min_rating") or "").strip().upper()
    max_age = int(st.get("quote_max_age_days") or 7)
    for o in opts:
        o["tds"] = tds["securities"] if o["kind"] in ("T-bill", "T-bond") else tds["deposit"]
        o["cash_yield"] = o["rate"] * (1 - o["tds"])
        # the deduction is minimum tax on this income (ITA s.163(2)): the higher of it and the corporate rate applies
        o["after_tax_yield"] = o["rate"] * (1 - max(corp["rate"], o["tds"]))
        o["eligible"], o["why_not"] = True, ""
        if minr and o["kind"] not in ("T-bill", "T-bond"):
            if not o["rating"] or o["rating"] not in RATING_ORDER or RATING_ORDER.index(o["rating"]) > RATING_ORDER.index(minr):
                o["eligible"], o["why_not"] = False, f"bank rating {o['rating'] or 'unknown'} below {minr}"
        if o["quote_date"] and (as_of - o["quote_date"]).days > max_age:
            checks.append(chk(f"Quote {o['name']}", "REVIEW", f"rate quoted {o['quote_date']:%d %b %Y}, "
                                                              f"{(as_of - o['quote_date']).days} days old: re-confirm"))
    # ---- allocation with the bank cap
    cap = float(st.get("max_bank_share") or 0.4)
    total_base = avail + sum(h["amount"] for h in hold)
    at_bank = {}
    for a in op_accts:
        at_bank[a["bank"]] = at_bank.get(a["bank"], 0.0) + (a["bdt"] or 0)
    for h in hold:
        at_bank[h["bank"]] = at_bank.get(h["bank"], 0.0) + h["amount"]
    alloc = []

    def place(amount, max_days, tranche):
        left = amount
        cands = sorted([o for o in opts if o["eligible"] and o["tenor"] <= max_days], key=lambda o: -o["after_tax_yield"])
        for o in cands:
            if left < 1:
                break
            if left < o["min"]:
                continue
            # government securities carry no bank risk; a bank deposit only up to the bank's room under the cap
            # (conservative: the cash is not deducted from the bank it leaves)
            if o["kind"] in ("T-bill", "T-bond"):
                put = left
            else:
                put = min(left, max(0.0, cap * total_base - at_bank.get(o["bank"], 0.0)))
            if put < max(1.0, o["min"]):
                continue
            alloc.append({"tranche": tranche, "option": o["name"], "kind": o["kind"], "bank": o["bank"], "amount": put,
                          "rate": o["rate"], "tenor": o["tenor"], "cash_yield": o["cash_yield"],
                          "after_tax_yield": o["after_tax_yield"], "annual_interest": put * o["rate"],
                          "annual_after_tax": put * o["after_tax_yield"]})
            if o["kind"] not in ("T-bill", "T-bond"):
                at_bank[o["bank"]] = at_bank.get(o["bank"], 0.0) + put
            left -= put
        return left
    unplaced_long = place(long_t, max(long_days, 0), "Not needed for the forecast") if long_t > 0 else 0.0
    unplaced_short = place(short_t, sw * 7, f"Not needed for {sw} weeks") if short_t > 0 else 0.0
    if unplaced_long + unplaced_short > 1:
        checks.append(chk("Surplus not placed", "REVIEW", f"{unplaced_long + unplaced_short:,.0f} BDT found no eligible "
                                                          "option within the tenor, rating and bank limits: add quotes"))
    invested = sum(a["amount"] for a in alloc)
    if invested > 1:
        checks.append(chk("Surplus to invest", "REVIEW",
                          f"{invested:,.0f} BDT is not needed for {len(weeks)} weeks ({long_t:,.0f}) or {sw} weeks "
                          f"({short_t:,.0f}); proposed placements earn about {sum(a['annual_after_tax'] for a in alloc):,.0f} "
                          "BDT a year after corporate tax -- management decides"))
    # ---- holdings
    hcal = []
    for h in hold:
        if h["maturity"]:
            days = (h["maturity"] - as_of).days
            if days <= 90:
                hcal.append({"id": h["id"], "bank": h["bank"], "amount": h["amount"], "maturity": h["maturity"].isoformat(),
                             "days": days, "lien": h["lien"], "auto_renew": h["auto_renew"]})
            if 0 <= days <= 14 and not h["lien"]:
                checks.append(chk(f"{h['id']} matures soon", "REVIEW",
                                  f"{h['amount']:,.0f} BDT at {h['bank']} on {h['maturity']:%d %b %Y}"
                                  + (" (auto-renews: stop it if the cash is needed)" if h["auto_renew"] else
                                     ": renew or redeem -- compare with the options above")))
            elif days < 0 and not h["auto_renew"]:
                checks.append(chk(f"{h['id']} matured", "REVIEW", f"matured {h['maturity']:%d %b %Y} and not renewed: "
                                                                  "proceeds may sit in a non-interest account"))
        if h["lien"]:
            checks.append(chk(f"{h['id']} under lien", "PASS", f"{h['amount']:,.0f} BDT held as security"
                                                               + (f" for {h['lien_for']}" if h["lien_for"] else "")
                                                               + ": not available, not in the plan"))
    tot_after = sum(at_bank.values())
    over = {b: v / tot_after for b, v in at_bank.items() if tot_after and v / tot_after > cap + 1e-9}
    checks.append(chk("Bank concentration after the plan", "PASS" if not over else "REVIEW",
                      "; ".join(f"{b} {s:.0%}" for b, s in over.items()) + f" above the {cap:.0%} limit (it was already "
                      "there before the plan)" if over else f"every bank at or below {cap:.0%}"))
    excl = [o for o in opts if not o["eligible"]]
    if excl:
        checks.append(chk("Options excluded", "INFO", "; ".join(f"{o['name']}: {o['why_not']}" for o in excl)))
    checks.append(chk("Tax rates", "REVIEW" if any(e.get("source_quality") != "official" for e in (wd, ws_)) else "PASS",
                      f"withholding on deposit interest {tds['deposit']:.0%}, on securities {tds['securities']:.0%}; "
                      f"corporate rate {corp['rate']:.2%} ({cat}) -- tax-table entries rest on secondary sources: "
                      + (ws_.get("todo") or "")))
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "available": avail, "min_cash": min_cash, "path": path, "weeks": weeks,
           "tranches": {"long": long_t, "short": short_t, "liquid": liquid, "long_days": long_days, "short_weeks": sw},
           "options": [dict(o, quote_date=o["quote_date"] and o["quote_date"].isoformat()) for o in opts],
           "allocation": alloc, "holdings_calendar": hcal, "corp_rate": corp["rate"], "tds": tds, "bank_cap": cap,
           "tax_entries": [wd["id"], ws_["id"]] + corp["entries"], "checks": checks, "stamp": module_stamp(MODULE, eng, as_of)}
    res["_src"] = {"min_rating": minr, "accounts": [{k: a.get(k) for k in ("id", "bank", "type", "bdt")} for a in op_accts],
                   "holdings": [dict(h, start=h["start"] and h["start"].isoformat(), maturity=h["maturity"] and h["maturity"].isoformat(),
                                     lien="yes" if h["lien"] else "no", auto_renew="yes" if h["auto_renew"] else "no")
                                for h in hold]}
    pth = write_workbook(res, root)
    res["workbook"] = os.path.relpath(pth, root)
    import tx_xl
    res["checks"].append(tx_xl.check_row(res["excel_check"]))
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "surplus_investment.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "surplus_investment", "type": "⚙ Script",
                                 "inputs": ["Input/Treasury/Investments.xlsx", "_handoff/treasury_position.json", "cash13.json"],
                                 "outputs": [res["workbook"], "_handoff/surplus_investment.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def write_workbook(res, root):
    """Formula-driven: the cash position, the 13-week weekly net, the quotes, holdings and settings are inputs; the
    surplus path, tranches, yields, eligibility, ranking and the placement plan (greedy by after-tax yield within
    tenor, minimum and bank cap) are formulas."""
    import openpyxl
    from openpyxl.styles import Font
    import tx_xl as X
    src = res["_src"]
    wb = openpyxl.Workbook()
    cl, ao, stp = res["client"], res["as_of"], res["stamp"]
    sw = res["tranches"]["short_weeks"]

    # ---- Inputs
    pi = wb.active
    pi.title = "Inputs"
    X.title(pi, cl, "Inputs: settings and tax rates", "Blue on yellow = input. Every other number is a formula.", ao, stp)
    X.params(pi, 5, [("AsOf", "As of", ao, X.DATE, ""),
                     ("MinCash", "Minimum operating cash", res["min_cash"], X.MONEY, "settings / cash position"),
                     ("CapShare", "Most of the company's cash and deposits at one bank", res["bank_cap"], X.PCT, "settings"),
                     ("ShortWeeks", "Weeks for the short tranche", sw, "0", "settings"),
                     ("DaysPerWeek", "Days in a week", 7, "0", "calendar"),
                     ("CorpRate", "Corporate tax rate", res["corp_rate"], X.PCT2, "tax table"),
                     ("TdsDeposit", "Withholding on deposit interest (company payee)", res["tds"]["deposit"], X.PCT, "tax table"),
                     ("TdsSec", "Withholding on government-securities interest", res["tds"]["securities"], X.PCT, "tax table"),
                     ("MinRating", "Lowest acceptable bank rating (blank = no screen)", src["min_rating"], None, "settings"),
                     ("MatHorizon", "Maturities shown: days ahead", 90, "0", "layout")], wb)
    r = 17
    X.hdr(pi, r, ["Rating scale (best first)", "", "Government securities"])
    for i, rt in enumerate(RATING_ORDER, start=r + 1):
        X.inp(pi.cell(i, 1), rt)
    for i, k in enumerate(("T-bill", "T-bond"), start=r + 1):
        X.inp(pi.cell(i, 3), k)
    order = f"'Inputs'!$A${r + 1}:$A${r + len(RATING_ORDER)}"
    govt = f"'Inputs'!$C${r + 1}:$C${r + 2}"

    ac = wb.create_sheet("Accounts")
    X.title(ac, cl, "Operating bank accounts (cash position)", "Data from the cash position step.", ao, stp)
    A, _, _, _ = X.data_table(ac, 5, [("id", "Account", None), ("bank", "Bank", None), ("type", "Type", None),
                                      ("bdt", "Balance (BDT)", X.MONEY)], src["accounts"] or [{}], widths=[14, 22, 18, 16])
    hs = wb.create_sheet("Holdings")
    X.title(hs, cl, "Existing FDRs / T-bills (inputs) and maturities", "Days and the 90-day flag are formulas.", ao, stp)
    H, Hl, h0, h1 = X.data_table(hs, 5, [("id", "ID", None), ("kind", "Kind", None), ("bank", "Bank / issuer", None),
                                         ("amount", "Amount", X.MONEY), ("rate", "Gross rate", X.PCT2),
                                         ("maturity", "Maturity", X.DATE), ("lien", "Under lien", None),
                                         ("auto_renew", "Auto-renew", None)], src["holdings"] or [{}],
                                 widths=[10, 8, 20, 14, 9, 11, 9, 9])
    X.hdr(hs, 5, ["Days to maturity", "Within the horizon"], c0=9)
    for i in range(h0, h0 + len(src["holdings"])):
        X.f(hs.cell(i, 9), f'=IF(F{i}="","",F{i}-AsOf)', "0")
        X.f(hs.cell(i, 10), f'=IF(I{i}="",FALSE,I{i}<=MatHorizon)')
    expect = []

    # ---- Surplus path and tranches
    sp = wb.create_sheet("Surplus", 0)
    X.title(sp, cl, "Cash not needed, and for how long", "Weekly net from the 13-week forecast (input); everything else "
            "is a formula.", ao, stp)
    sp["A5"] = "Available operating cash now"
    X.f(sp["B5"], f"=SUM({A['bdt']})", X.MONEY)
    sp["A6"] = "Minimum cash"
    X.f(sp["B6"], "=MinCash", X.MONEY)
    X.hdr(sp, 8, ["Week", "Starts", "Forecast net", "Projected cash"])
    sp.cell(9, 1, "now")
    X.f(sp.cell(9, 4), "=B5", X.MONEY)
    for k, w in enumerate(res["weeks"], start=10):
        X.inp(sp.cell(k, 1), w["week"], "0")
        X.inp(sp.cell(k, 2), w["start"])
        X.inp(sp.cell(k, 3), w["net"], X.MONEY)
        X.f(sp.cell(k, 4), f"=D{k - 1}+C{k}", X.MONEY)
    last = 9 + len(res["weeks"])
    r = last + 2
    rows = [("Lowest projected cash, whole forecast", f"=MIN(D9:D{last})"),
            ("Lowest projected cash, short tranche weeks", f"=MIN(D9:INDEX(D9:D{last},MIN(ShortWeeks+1,ROWS(D9:D{last}))))"),
            ("Weeks in the forecast after the as-of date", f"=COUNT(C9:C{last})"),
            ("Not needed for the whole forecast (invest 3 months+)", f"=IF(B{r + 2}=0,0,MAX(0,B{r}-B6))"),
            ("Not needed for the short tranche weeks (invest up to a month)",
             f"=IF(B{r + 2}=0,MAX(0,B5-B6),MAX(0,B{r + 1}-B6-B{r + 3}))"),
            ("Keep liquid", f"=B5-B{r + 3}-B{r + 4}"),
            ("Longest tenor for the long tranche (days)", f"=DaysPerWeek*B{r + 2}"),
            ("Longest tenor for the short tranche (days)", "=ShortWeeks*DaysPerWeek"),
            ("Base for the bank cap (operating cash + holdings)", f"=B5+SUM({H['amount']})")]
    for i, (lab, fm) in enumerate(rows):
        sp.cell(r + i, 1, lab).font = Font(bold=i in (3, 4, 5))
        X.f(sp.cell(r + i, 2), fm, X.MONEY if i not in (2, 6, 7) else "0")
    LONG, SHORT, LIQ, LDAYS, SDAYS, BASE = (f"Surplus!$B${r + 3}", f"Surplus!$B${r + 4}", f"Surplus!$B${r + 5}",
                                           f"Surplus!$B${r + 6}", f"Surplus!$B${r + 7}", f"Surplus!$B${r + 8}")
    expect += [("Surplus", "B5", res["available"], "available cash"),
               ("Surplus", LONG.split("!")[1].replace("$", ""), res["tranches"]["long"], "long tranche"),
               ("Surplus", SHORT.split("!")[1].replace("$", ""), res["tranches"]["short"], "short tranche"),
               ("Surplus", LIQ.split("!")[1].replace("$", ""), res["tranches"]["liquid"], "keep liquid")]
    sp.column_dimensions["A"].width, sp.column_dimensions["B"].width = 56, 16
    sp.column_dimensions["C"].width = sp.column_dimensions["D"].width = 16

    # ---- Options
    op = wb.create_sheet("Options", 1)
    X.title(op, cl, "Options compared", "Quotes are inputs; withholding, yields, eligibility and rank are formulas.", ao, stp)
    O, Ol, o0, o1 = X.data_table(op, 6, [("name", "Option", None), ("kind", "Kind", None), ("bank", "Bank / issuer", None),
                                         ("rating", "Rating", None), ("rate", "Gross rate", X.PCT2), ("tenor", "Tenor (days)", "0"),
                                         ("min", "Minimum", X.MONEY)], res["options"],
                                 widths=[22, 9, 20, 8, 10, 10, 14])
    X.hdr(op, 6, ["Government security", "Withholding", "Yield after withholding", "Yield after corporate tax", "Eligible",
                  "Rank"], c0=8)
    for k, o in enumerate(res["options"], start=o0):
        X.f(op.cell(k, 8), f"=ISNUMBER(MATCH(B{k},{govt},0))")
        X.f(op.cell(k, 9), f"=IF(H{k},TdsSec,TdsDeposit)", X.PCT)
        X.f(op.cell(k, 10), f"=E{k}*(1-I{k})", X.PCT2)
        X.f(op.cell(k, 11), f"=E{k}*(1-MAX(CorpRate,I{k}))", X.PCT2)
        X.f(op.cell(k, 12), f'=IF(OR(MinRating="",H{k}),TRUE,IF(ISNUMBER(MATCH(D{k},{order},0)),'
                            f'MATCH(D{k},{order},0)<=MATCH(MinRating,{order},0),FALSE))')
        X.f(op.cell(k, 13), f"=RANK(K{k},$K${o0}:$K${o1})+COUNTIF($K${o0}:K{k},K{k})-1", "0")
        expect += [("Options", f"K{k}", o["after_tax_yield"], f"{o['name']} after-tax yield"),
                   ("Options", f"L{k}", o["eligible"], f"{o['name']} eligible")]
    rk = lambda c: f"'Options'!${c}${o0}:${c}${o1}"  # noqa: E731

    # ---- Plan: greedy placement by after-tax yield (formulas)
    al = wb.create_sheet("Plan", 2)
    X.title(al, cl, "Proposed placements (management decides)", "Each tranche takes the options in order of after-tax "
            "yield: eligible, tenor within the tranche, at least the minimum, bank deposits only up to the bank's room "
            "under the cap. Every figure is a formula.", ao, stp)
    cols = ["Tranche", "Tranche amount", "Longest tenor", "Rank", "Option row", "Option", "Kind", "Bank", "Government",
            "After-tax yield", "Tenor", "Minimum", "Eligible", "Left before", "At bank before", "Room", "Candidate",
            "Amount placed", "Left after", "Gross rate", "Interest a year", "After corporate tax"]
    X.hdr(al, 5, cols)
    n = len(res["options"])
    tranches = [("Not needed for the forecast", LONG, LDAYS), (f"Not needed for {sw} weeks", SHORT, SDAYS)]
    row = 6
    first_row = 6
    for lab, amt, days in tranches:
        t0 = row
        for k in range(1, n + 1):
            i = row
            al.cell(i, 1, lab)
            X.f(al.cell(i, 2), f"={amt}", X.MONEY)
            X.f(al.cell(i, 3), f"={days}", "0")
            X.f(al.cell(i, 4), f"=COUNTIF($A${t0}:A{i},A{i})", "0")
            X.f(al.cell(i, 5), f"=MATCH(D{i},{rk('M')},0)", "0")
            for j, c in ((6, "A"), (7, "B"), (8, "C"), (9, "H"), (10, "K"), (11, "F"), (12, "G"), (13, "L"), (20, "E")):
                X.f(al.cell(i, j), f"=INDEX({rk(c)},E{i})", X.PCT2 if j in (10, 20) else (X.MONEY if j == 12 else None))
            X.f(al.cell(i, 14), f"=B{i}" if i == t0 else f"=S{i - 1}", X.MONEY)
            X.f(al.cell(i, 15), f"=SUMIFS({A['bdt']},{A['bank']},H{i})+SUMIFS({H['amount']},{H['bank']},H{i})"
                                + (f"+SUMIFS($R${first_row}:R{i - 1},$H${first_row}:H{i - 1},H{i},$I${first_row}:I{i - 1},FALSE)"
                                   if i > first_row else ""), X.MONEY)
            X.f(al.cell(i, 16), f"=IF(I{i},N{i},MAX(0,CapShare*{BASE}-O{i}))", X.MONEY)
            X.f(al.cell(i, 17), f"=IF(AND(B{i}>0,M{i},K{i}<=C{i},N{i}>=1,N{i}>=L{i}),MIN(N{i},P{i}),0)", X.MONEY)
            X.f(al.cell(i, 18), f"=IF(Q{i}>=MAX(1,L{i}),Q{i},0)", X.MONEY)
            X.f(al.cell(i, 19), f"=N{i}-R{i}", X.MONEY)
            X.f(al.cell(i, 21), f"=R{i}*T{i}", X.MONEY)
            X.f(al.cell(i, 22), f"=R{i}*J{i}", X.MONEY)
            row += 1
    end = row - 1
    al.cell(row, 1, "Total").font = Font(bold=True)
    for j in (18, 21, 22):
        X.f(al.cell(row, j), f"=SUM({X.col(j)}{first_row}:{X.col(j)}{end})", X.MONEY, bold=True)
    names_by_rank = [_rank_name(res["options"], k) for k in range(1, n + 1)]
    for a in res["allocation"]:
        t = [lab for lab, _, _ in tranches].index(a["tranche"])
        k = first_row + t * n + names_by_rank.index(a["option"])
        expect.append(("Plan", f"R{k}", a["amount"], f"{a['tranche']}: {a['option']} amount"))
    expect += [("Plan", f"R{row}", sum(a["amount"] for a in res["allocation"]), "total placed"),
               ("Plan", f"V{row}", sum(a["annual_after_tax"] for a in res["allocation"]), "after-tax interest a year")]
    for j, w in enumerate((28, 14, 9, 6, 7, 22, 8, 20, 9, 9, 8, 12, 8, 14, 14, 14, 14, 14, 14, 9, 14, 14), start=1):
        al.column_dimensions[X.col(j)].width = w
    al.freeze_panes = "G6"
    X.checks_sheet(wb, cl, ao, stp, res["checks"])
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Surplus_Investment_BDT.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved = brlib.safe_save(wb.save, path)
    res["excel_check"] = X.excel_check(saved, expect)
    return saved


def _rank_name(options, k):
    """Name of the option ranked k by after-tax yield (ties in input order), as the workbook's RANK + COUNTIF does."""
    order = sorted(range(len(options)), key=lambda i: (-options[i]["after_tax_yield"], i))
    return options[order[k - 1]]["name"]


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
    t = res["tranches"]
    print(f"[{MODULE}] available {res['available']:,.0f}; long {t['long']:,.0f}, short {t['short']:,.0f}, liquid {t['liquid']:,.0f}")
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
