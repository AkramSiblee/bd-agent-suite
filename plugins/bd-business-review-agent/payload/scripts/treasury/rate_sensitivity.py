"""Treasury module (6), feature 6: interest-rate sensitivity.

What a rise (or fall) in interest rates would do to the company's interest cost, profit after tax and loan
covenants over the next 12 months. Taka lending rates in Bangladesh are market-based (no cap), and most bank loans
reset with the bank's rate; foreign-currency credit floats on SOFR.

Exposures, taken from the earlier treasury steps:
  * debt register (debt_calendar.json): every loan with its rate basis -- floating unless the basis says fixed;
    OD / CC lines always reprice;
  * deferred-payment import bills with a usance interest rate (fx_exposure.json): floating on the benchmark for the
    days left;
  * deposits that reprice: operating balances and the surplus placed (cash position, surplus plan) at a pass-through
    share (Settings) -- interest earned partly offsets interest paid.
Scenarios (Settings): taka +1 / +2 / +3 points and -1; foreign currency (SOFR) +1 / +2 / -1.
Covenant: DSCR = EBITDA / (debt service) for the next 12 months -- EBITDA from Settings (or the Plan projection's
first 12 months) and debt service from the debt calendar; shocked DSCR per scenario and the taka rise at which
the DSCR covenant breaks. FC credits eligible for a Forward Rate Agreement (FEPD-1 Circular 30/2026 Part-N) are
listed.

Input: Input/Treasury/Rate_Sensitivity.xlsx (Settings; blank: --make-template). Output:
<outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Rate_Sensitivity_BDT.xlsx and _handoff/rate_sensitivity.json.

    python scripts/treasury/rate_sensitivity.py [--client X] [--as-of YYYY-MM-DD]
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

MODULE, VERSION = "Treasury", "1.0"
RULES = os.path.join(ROOT, "config", "bd-fx-rules.json")
SETTINGS = [("as_of", None, "YYYY-MM-DD (default: the latest treasury date)"),
            ("bdt_shocks", "0.01,0.02,0.03,-0.01", "taka rate changes (points as decimals)"),
            ("fc_shocks", "0.01,0.02,-0.01", "SOFR / foreign-currency rate changes"),
            ("deposit_passthrough", 0.5, "share of a taka rate change passed on to the company's deposit rates"),
            ("ebitda_next_12m", None, "EBITDA for the next 12 months (default: the Plan projection's first 12 months)"),
            ("company_category", "non_listed_company", "corporate rate for the after-tax effect"),
            ("cashless", "no", "")]


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def latest(outputs, name):
    f = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", name)))
    return json.load(open(f[-1], encoding="utf-8")) if f else None


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    st = wb.active
    st.title = "Settings"
    st.append(["Key", "Value", "Notes"])
    for c in st[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    for k, v, n in SETTINGS:
        st.append([k, v, n])
    st.column_dimensions["A"].width, st.column_dimensions["B"].width, st.column_dimensions["C"].width = 22, 22, 80
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def is_floating(ln):
    basis = str(ln.get("rate_basis") or "").lower()
    if "fixed" in basis:
        return False
    return True


def build(client=None, as_of=None):
    rules = json.load(open(RULES, encoding="utf-8"))
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    p = os.path.join(inputs, "Treasury", "Rate_Sensitivity.xlsx")
    st = {}
    if os.path.exists(p):
        import openpyxl
        wb = openpyxl.load_workbook(p, data_only=True)
        st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]}
    debt = latest(outputs, "debt_calendar.json")
    if not debt:
        raise SystemExit(f"[{MODULE}] run debt_calendar.py first: the debt register is the main exposure")
    fxe, cp, sur = latest(outputs, "fx_exposure.json"), latest(outputs, "treasury_position.json"), latest(outputs, "surplus_investment.json")
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or debt["as_of"])[:10])
    checks = []
    bshocks = [float(x) for x in str(st.get("bdt_shocks") or "0.01,0.02,0.03,-0.01").split(",") if x.strip()]
    fshocks = [float(x) for x in str(st.get("fc_shocks") or "0.01,0.02,-0.01").split(",") if x.strip()]
    pt = float(st.get("deposit_passthrough") if st.get("deposit_passthrough") not in (None, "") else 0.5)

    # ---- exposures (BDT amounts, annualised share)
    rows = []
    for ln in debt["loans"]:
        fl = is_floating(ln) or ln["type"] == "OD / CC"
        rows.append({"item": ln["id"], "kind": f"Debt: {ln['type']}", "currency": ln["currency"],
                     "amount_bdt": ln["outstanding_bdt"], "rate": ln["rate"], "floating": fl, "year_share": 1.0,
                     "side": -1, "basis": ln.get("rate_basis") or ("bank rate" if fl else "fixed")})
    if fxe:
        for e in fxe["exposures"]:
            if e["type"] in ("Import payable", "Import commitment") and e.get("usance_rate") not in (None, "") \
                    and e.get("due_date"):
                days = max(0, (dt.date.fromisoformat(e["due_date"]) - as_of).days)
                rows.append({"item": e["id"], "kind": "Usance import credit", "currency": e["currency"],
                             "amount_bdt": e["amount"] * (e["rate"] or 0), "rate": float(e["usance_rate"]), "floating": True,
                             "year_share": min(1.0, days / 365), "side": -1, "basis": f"benchmark {float(e['benchmark'] or 0):.2%} + margin"})
    dep = 0.0
    if cp:
        dep += sum(a["bdt"] or 0 for a in cp["accounts"] if is_operating(a))
    if sur:
        dep += 0.0   # placements come out of the operating balances already counted
    if dep:
        rows.append({"item": "Deposits", "kind": "Operating balances and placements", "currency": "BDT", "amount_bdt": dep,
                     "rate": None, "floating": True, "year_share": 1.0, "side": +1, "basis": f"pass-through {pt:.0%}"})

    def effect(shock_bdt, shock_fc):
        tot = 0.0
        for r in rows:
            if not r["floating"]:
                continue
            s = shock_bdt if r["currency"] == "BDT" else shock_fc
            if r["side"] > 0:
                s = s * pt
            tot += r["side"] * r["amount_bdt"] * s * r["year_share"]
        return tot      # positive = profit up
    tbl = tax_tables.load()
    corp = tax_tables.corp_rate(str(st.get("company_category") or "non_listed_company"),
                                dt.date(as_of.year if as_of.month >= 7 else as_of.year - 1, 7, 1),
                                cashless=str(st.get("cashless") or "no").lower() in ("yes", "y"), table=tbl, hold_last=True)
    scen = []
    for s in bshocks:
        scen.append({"name": f"Taka {s * 100:+.0f} pt", "bdt": s, "fc": 0.0})
    for s in fshocks:
        scen.append({"name": f"SOFR {s * 100:+.0f} pt", "bdt": 0.0, "fc": s})
    if bshocks and fshocks:
        scen.append({"name": f"Both {max(bshocks) * 100:+.0f} pt", "bdt": max(bshocks), "fc": max(fshocks)})
    for sc in scen:
        sc["pre_tax"] = effect(sc["bdt"], sc["fc"])
        sc["after_tax"] = sc["pre_tax"] * (1 - corp["rate"])

    # ---- DSCR
    ds = sum(debt["debt_service_by_month"].values())
    ebitda, src = st.get("ebitda_next_12m"), "Settings"
    if ebitda in (None, ""):
        pj = sorted(glob.glob(os.path.join(outputs, "*", "_handoff", "projection.json")), key=os.path.getmtime)
        if pj:
            P = json.load(open(pj[-1], encoding="utf-8"))
            ebitda, src = sum(P["scenarios"]["Base"]["monthly"]["ebitda"][1:13]), f"Plan {P['engagement']} first 12 months"
    ebitda = float(ebitda) if ebitda not in (None, "") else None
    dscr_min = next((c["threshold"] for c in debt["covenants"] if c["measure"] == "DSCR"), None)
    fl_debt = sum(r["amount_bdt"] * r["year_share"] for r in rows if r["side"] < 0 and r["floating"] and r["currency"] == "BDT")
    dscr = None
    if ebitda and ds:
        dscr = {"base": ebitda / ds}
        for sc in scen:
            extra = -sum(r["side"] * r["amount_bdt"] * (sc["bdt"] if r["currency"] == "BDT" else sc["fc"]) * r["year_share"]
                         for r in rows if r["floating"] and r["side"] < 0)
            sc["dscr"] = ebitda / (ds + extra) if ds + extra > 0 else None
        if dscr_min:
            breakeven = (ebitda / dscr_min - ds) / fl_debt if fl_debt else None
            dscr["covenant"] = dscr_min
            dscr["breakeven_bdt_shock"] = breakeven
            if dscr["base"] < dscr_min:
                checks.append(chk("DSCR before any rate change", "FAIL", f"{dscr['base']:.2f}x vs minimum {dscr_min:.2f}x"))
            elif breakeven is not None and breakeven < 0.02:
                checks.append(chk("DSCR covenant vs a rate rise", "FAIL" if breakeven < 0.01 else "REVIEW",
                                  f"base {dscr['base']:.2f}x; the {dscr_min:.2f}x covenant breaks if taka rates rise by "
                                  f"{breakeven * 100:.2f} points -- consider fixing part of the rate, repaying the OD "
                                  "from surplus cash, or asking the bank for a covenant cushion"))
            else:
                checks.append(chk("DSCR covenant vs a rate rise", "PASS", f"base {dscr['base']:.2f}x; breaks only above a "
                                                                          f"{(breakeven or 0) * 100:.2f}-point rise"))
    else:
        checks.append(chk("DSCR", "REVIEW", "no EBITDA for the next 12 months (Settings or a Plan projection): covenant "
                                            "effect not computed"))
    floating_share = (sum(r["amount_bdt"] for r in rows if r["side"] < 0 and r["floating"])
                      / max(1.0, sum(r["amount_bdt"] for r in rows if r["side"] < 0)))
    worst = min(scen, key=lambda s: s["pre_tax"])
    checks.insert(0, chk("Rate exposure", "PASS" if worst["pre_tax"] > -0.02 * (ebitda or 1e18) else "REVIEW",
                         f"{floating_share:.0%} of debt is floating; worst case '{worst['name']}': "
                         f"{worst['pre_tax']:,.0f} BDT a year before tax ({worst['after_tax']:,.0f} after tax)"
                         + (f", {abs(worst['pre_tax']) / ebitda:.1%} of EBITDA" if ebitda else "")))
    fra = [r for r in rows if r["kind"] == "Usance import credit" or (r["currency"] != "BDT" and r["side"] < 0 and r["floating"])]
    if fra:
        checks.append(chk("Forward Rate Agreement eligibility", "INFO",
                          "; ".join(f"{r['item']} ({r['currency']}, {r['amount_bdt']:,.0f} BDT)" for r in fra)
                          + ": floating SOFR on supplier's / buyer's credit can be fixed with an FRA through the AD bank "
                            "(notional up to the credit, tenor = remaining interest period, bank spread at most 10 bp). "
                            "Foreign loans other than import credit are not covered by this permission.",
                          "FEPD-1 Circular 30/2026 Part-N"))
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(), "exposures": rows, "scenarios": scen, "corp_rate": corp["rate"],
           "deposit_passthrough": pt, "ebitda_next_12m": ebitda, "ebitda_source": src, "debt_service_12m": ds,
           "dscr": dscr, "floating_share": floating_share, "checks": checks, "stamp": module_stamp(MODULE, eng, as_of)}
    pth = write_workbook(res, root)
    res["workbook"] = os.path.relpath(pth, root)
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "rate_sensitivity.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "rate_sensitivity", "type": "⚙ Script",
                                 "inputs": ["_handoff/debt_calendar.json", "_handoff/fx_exposure.json",
                                            "_handoff/treasury_position.json"],
                                 "outputs": [res["workbook"], "_handoff/rate_sensitivity.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def write_workbook(res, root):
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

    def hdr(ws, r, vals, c0=1):
        for j, v in enumerate(vals, start=c0):
            c = ws.cell(r, j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(wrap_text=True, horizontal="center")

    ws = wb.active
    ws.title = "Sensitivity"
    title(ws, "Interest-rate sensitivity (next 12 months)",
          "Effect = side x amount x change x share of the year (deposits at the pass-through share). Change the shocks "
          "in rows 6-7 or the inputs (yellow): everything else is a formula. Negative = cost.")
    sc = res["scenarios"]
    ws["A5"] = "Scenario"
    ws["A6"], ws["A7"] = "Taka change", "SOFR / FC change"
    ws["A8"], ws["B8"] = "Deposit pass-through", res["deposit_passthrough"]
    ws["A9"], ws["B9"] = "Corporate tax rate", res["corp_rate"]
    for c in ("B8", "B9"):
        ws[c].fill, ws[c].number_format = inp, "0.00%"
    c0 = 8
    for j, s in enumerate(sc):
        col = c0 + j
        ws.cell(5, col, s["name"]).font = Font(bold=True)
        for r, k in ((6, "bdt"), (7, "fc")):
            x = ws.cell(r, col, s[k])
            x.number_format, x.fill = "0.00%", inp
    hdr(ws, 11, ["Item", "Kind", "Currency", "Amount (BDT)", "Rate", "Floating (1/0)", "Side (+1 asset)", "Share of year"])
    for j, s in enumerate(sc):
        c = ws.cell(11, 9 + j, s["name"])
        c.font, c.fill = Font(bold=True, color="FFFFFF"), head
    first = 12
    for k, r in enumerate(res["exposures"], start=first):
        for j, v in enumerate((r["item"], r["kind"], r["currency"], r["amount_bdt"], r["rate"], 1 if r["floating"] else 0,
                               r["side"], r["year_share"]), start=1):
            x = ws.cell(k, j, v)
            if j in (4, 5, 6, 7, 8):
                x.fill, x.font = inp, X.INPUT_FONT
            x.number_format = {4: MONEY, 5: "0.00%", 8: "0.00"}.get(j, "General")
        for j in range(len(sc)):
            col = L(9 + j)
            shock_col = L(c0 + j)
            ws.cell(k, 9 + j, f'=F{k}*G{k}*D{k}*H{k}*IF(C{k}="BDT",{shock_col}$6,{shock_col}$7)*IF(G{k}>0,$B$8,1)').number_format = MONEY
    last = first + len(res["exposures"]) - 1
    tr = last + 2
    ws.cell(tr, 1, "Effect on profit before tax").font = Font(bold=True)
    ws.cell(tr + 1, 1, "Effect after corporate tax").font = Font(bold=True)
    for j in range(len(sc)):
        col = L(9 + j)
        ws.cell(tr, 9 + j, f"=SUM({col}{first}:{col}{last})").number_format = MONEY
        ws.cell(tr + 1, 9 + j, f"={col}{tr}*(1-$B$9)").number_format = MONEY
    d = res["dscr"]
    if d:
        ws.cell(tr + 3, 1, "EBITDA, next 12 months").font = Font(bold=True)
        x = ws.cell(tr + 3, 4, res["ebitda_next_12m"])
        x.number_format, x.fill = MONEY, inp
        ws.cell(tr + 3, 5, res["ebitda_source"])
        ws.cell(tr + 4, 1, "Debt service, next 12 months (debt calendar)")
        x = ws.cell(tr + 4, 4, res["debt_service_12m"])
        x.number_format, x.fill = MONEY, inp
        ws.cell(tr + 5, 1, "DSCR before any change")
        ws.cell(tr + 5, 4, f"=D{tr + 3}/D{tr + 4}").number_format = '0.00"x"'
        ws.cell(tr + 6, 1, "DSCR after the change (debt side only)")
        for j in range(len(sc)):
            col = L(9 + j)
            ws.cell(tr + 6, 9 + j, f"=$D${tr + 3}/($D${tr + 4}-SUMIF($G${first}:$G${last},-1,{col}{first}:{col}{last}))").number_format = '0.00"x"'
        if d.get("covenant"):
            ws.cell(tr + 7, 1, "DSCR covenant minimum")
            x = ws.cell(tr + 7, 4, d["covenant"])
            x.number_format, x.fill = '0.00"x"', inp
            ws.cell(tr + 8, 1, "Taka rise that breaks the covenant")
            ws.cell(tr + 8, 4, f'=IFERROR((D{tr + 3}/D{tr + 7}-D{tr + 4})/SUMPRODUCT(D{first}:D{last},F{first}:F{last},'
                               f'H{first}:H{last}*(G{first}:G{last}=-1)*(C{first}:C{last}="BDT")),"n/a")').number_format = "0.00%"
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 34, 30
    for j in range(len(sc)):
        ws.column_dimensions[L(9 + j)].width = 15
    ck = wb.create_sheet("Checks")
    title(ck, "Checks", "")
    hdr(ck, 5, ["Check", "Result", "Detail", "Rule"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
        ck.cell(k, 4, c["rule"])
    ck.column_dimensions["A"].width, ck.column_dimensions["C"].width, ck.column_dimensions["D"].width = 36, 110, 28
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Rate_Sensitivity_BDT.xlsx")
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
    for s in res["scenarios"]:
        print(f"[{MODULE}] {s['name']:12s} {s['pre_tax']:+,.0f} BDT before tax" + (f", DSCR {s['dscr']:.2f}x" if s.get("dscr") else ""))
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
