"""Treasury module (6), feature 3: trade-finance tracker.

Every import LC, acceptance (UPAS / usance bill), back-to-back LC, export bill and bank guarantee with its deadlines,
checked against the as-of date, plus bank facility use and the LC margin money held by each bank.

Deadlines (config/bd-fx-rules.json, from the circular text):
  * documents under an LC presented within 21 days of shipment and before expiry (UCP 600 art. 14(c));
  * import: customs bill of entry to the bank within 4 months of payment -- of acceptance for usance bills
    (FEPD-1 Circular 30/2026 para 14); extension only from Bangladesh Bank;
  * back-to-back LC usance at most 180 days, and maturing no later than the master export proceeds are due;
  * export: EXP Form with the certified Bill of Export to the bank within 14 days of shipment; proceeds within 4
    months of shipment (FEPD-1 Circular 26/2026);
  * guarantees: expiry and claim periods; an expired guarantee not returned keeps margin and commission running.

Input: Input/Treasury/Trade_Finance.xlsx (blank: --make-template) -- Instruments and Facilities tabs.
Output: <outputs>/Treasury-<as_of>/6_Treasury/Treasury-<as_of>_Trade_Finance_BDT.xlsx (instruments with formula
deadlines, a 90-day calendar, facility use with formula totals, margin reconciliation, checks) and
_handoff/trade_finance.json (the calendar feeds the debt and covenant calendar).

    python scripts/treasury/trade_finance.py [--client X] [--as-of YYYY-MM-DD]
    python scripts/treasury/trade_finance.py --make-template <path>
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
RULES = os.path.join(ROOT, "config", "bd-fx-rules.json")
TYPES = ["Import LC (sight)", "Import LC (usance)", "Back-to-back LC", "Export LC", "Export bill", "Bank guarantee"]
FACILITY_OF = {"Import LC (sight)": "LC", "Import LC (usance)": "LC", "Back-to-back LC": "LC", "Bank guarantee": "Guarantee"}
DATE_COLS = ["Issue date", "Latest shipment date", "Expiry date", "Shipment date", "Documents presented",
             "Acceptance date", "Maturity date", "Settled date", "Bill of entry date", "EXP submitted date"]
COLS = (["ID", "Type", "Bank", "Currency", "Amount", "Counterparty", "Reference"] + DATE_COLS
        + ["Margin amount (BDT)", "Linked master LC", "Category", "Status"])
HORIZON = 90


def chk(name, result, detail, rule=""):
    return {"check": name, "result": result, "detail": detail, "rule": rule}


def make_template(path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Instruments"
    ws.append(COLS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    dv = DataValidation(type="list", formula1='"' + ",".join(TYPES) + '"', allow_blank=True)
    ds = DataValidation(type="list", formula1='"open,settled,cancelled,returned"', allow_blank=True)
    ws.add_data_validation(dv)
    ws.add_data_validation(ds)
    for r in range(2, 302):
        dv.add(f"B{r}")
        ds.add(f"W{r}")
    for i in range(1, len(COLS) + 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 14
    fs = wb.create_sheet("Facilities")
    fs.append(["Bank", "Facility", "Limit (BDT)", "Expiry", "Notes"])
    for c in fs[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    fs.append([None, "LC", None, None, "import / back-to-back LC limit, including acceptances not yet paid"])
    fs.append([None, "Guarantee", None, None, "bank guarantee limit"])
    st = wb.create_sheet("Settings")
    st.append(["Key", "Value", "Notes"])
    st.append(["as_of", None, "YYYY-MM-DD (default: the cash position's as-of date)"])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read_input(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    it = wb["Instruments"].iter_rows(values_only=True)
    hdr = [str(h).strip() if h else "" for h in next(it)]
    ins = []
    for r in it:
        d = dict(zip(hdr, r))
        if not d.get("ID") or not d.get("Type"):
            continue
        x = {"id": str(d["ID"]), "type": str(d["Type"]).strip(), "bank": str(d.get("Bank") or "").strip(),
             "currency": str(d.get("Currency") or "USD").strip().upper(), "amount": float(d.get("Amount") or 0),
             "counterparty": d.get("Counterparty"), "reference": d.get("Reference"),
             "margin": float(d.get("Margin amount (BDT)") or 0), "master": d.get("Linked master LC"),
             "category": str(d.get("Category") or "").strip(), "status": str(d.get("Status") or "open").strip().lower()}
        for c in DATE_COLS:
            x[c] = to_date(d.get(c)) if d.get(c) else None
        ins.append(x)
    fac = []
    for r in list(wb["Facilities"].iter_rows(values_only=True))[1:]:
        if r and r[0] and r[2] not in (None, ""):
            fac.append({"bank": str(r[0]).strip(), "facility": str(r[1]).strip(), "limit": float(r[2]),
                        "expiry": to_date(r[3]) if r[3] else None})
    st = {str(r[0]).strip(): r[1] for r in list(wb["Settings"].iter_rows(values_only=True))[1:] if r and r[0]} \
        if "Settings" in wb.sheetnames else {}
    return ins, fac, st


def deadlines(x, rules, by_id):
    """Deadline events for one instrument: [(date, event, kind)]."""
    ev = []
    t, g = x["type"], x.get
    if t.startswith("Import LC") or t == "Back-to-back LC":
        if g("Expiry date") and not g("Shipment date"):
            ev.append((g("Expiry date"), "LC expiry (no shipment yet)", "expiry"))
        if g("Shipment date") and not g("Documents presented"):
            last = g("Shipment date") + dt.timedelta(days=rules["lc_presentation_days"]["value"])
            if g("Expiry date"):
                last = min(last, g("Expiry date"))
            ev.append((last, "Last day to present documents (UCP 600 14(c))", "presentation"))
        if g("Maturity date") and not g("Settled date"):
            ev.append((g("Maturity date"), "Acceptance matures: payment due", "payment"))
        start = g("Acceptance date") if t != "Import LC (sight)" else g("Settled date")
        if start and not g("Bill of entry date"):
            ev.append((add_months(start, rules["bill_of_entry_months"]["value"]),
                       "Bill of entry due at the bank (4 months)", "bill_of_entry"))
    if t in ("Export LC", "Export bill"):
        if g("Shipment date") and not g("EXP submitted date"):
            ev.append((g("Shipment date") + dt.timedelta(days=rules["exp_form_days"]["value"]),
                       "EXP Form and Bill of Export to the bank (14 days)", "exp"))
        if g("Shipment date") and not g("Settled date"):
            jute = "jute" in x["category"].lower()
            dl = (g("Shipment date") + dt.timedelta(days=rules["export_repatriation"]["jute_days"]) if jute
                  else add_months(g("Shipment date"), rules["export_repatriation"]["general_months"]))
            ev.append((dl, "Export proceeds repatriation deadline", "repatriation"))
        if g("Expiry date") and not g("Shipment date"):
            ev.append((g("Expiry date"), "Export LC expiry (no shipment yet)", "expiry"))
    if t == "Bank guarantee" and g("Expiry date") and x["status"] == "open":
        ev.append((g("Expiry date"), "Guarantee expiry: return it to the bank or renew", "guarantee"))
    return ev


def build(client=None, as_of=None):
    rules = json.load(open(RULES, encoding="utf-8"))
    inputs, outputs, _ = brlib.resolve_paths() if not client else _paths(client)
    tdir = os.path.join(inputs, "Treasury")
    p = os.path.join(tdir, "Trade_Finance.xlsx")
    if not os.path.exists(p):
        raise SystemExit(f"[{MODULE}] no {p}: create it with --make-template")
    ins, fac, st = read_input(p)
    _, fx, _ = read_setup(os.path.join(tdir, "Treasury_Setup.xlsx"))
    pos = sorted(glob.glob(os.path.join(outputs, "Treasury-*", "_handoff", "treasury_position.json")))
    cp = json.load(open(pos[-1], encoding="utf-8")) if pos else None
    as_of = dt.date.fromisoformat(str(as_of or st.get("as_of") or (cp and cp["as_of"]) or dt.date.today())[:10])
    by_id = {x["id"]: x for x in ins}
    checks, cal = [], []
    bad = [x["id"] for x in ins if x["type"] not in TYPES]
    if bad:
        checks.append(chk("Instrument types", "FAIL", f"unknown type on {', '.join(bad)}: use {', '.join(TYPES)}"))
    nofx = sorted({x["currency"] for x in ins if x["currency"] not in fx})
    if nofx:
        checks.append(chk("FX rates", "FAIL", f"no rate for {', '.join(nofx)} (Treasury_Setup FX_Rates)"))
    for x in ins:
        x["rate"] = fx.get(x["currency"], (None,))[0]
        x["bdt"] = x["amount"] * x["rate"] if x["rate"] else None
        if x["status"] in ("cancelled", "returned"):
            continue
        for d, what, kind in deadlines(x, rules, by_id):
            days = (d - as_of).days
            cal.append({"date": d.isoformat(), "days": days, "id": x["id"], "type": x["type"], "bank": x["bank"],
                        "event": what, "kind": kind, "currency": x["currency"], "amount": x["amount"]})
            label = f"{x['id']} {what.split(':')[0].split(' (')[0].lower()}"
            rule = {"presentation": "UCP 600 art. 14(c)", "bill_of_entry": "FEPD-1 Circular 30/2026 para 14",
                    "exp": "FEPD-1 Circular 26/2026 Part-A", "repatriation": "FEPD-1 Circular 26/2026 Part-A 8",
                    "payment": "acceptance", "expiry": "LC terms", "guarantee": "guarantee terms"}[kind]
            if days < 0 and kind in ("presentation", "bill_of_entry", "exp", "repatriation"):
                checks.append(chk(label + " missed", "FAIL", f"{d:%d %b %Y}, {-days} days ago: " + {
                    "presentation": "documents presented late are discrepant -- the bank may refuse them",
                    "bill_of_entry": "the bank reports the import as overdue; apply to Bangladesh Bank (FEOD) for an "
                                     "extension and submit the bill of entry",
                    "exp": "the bank cannot report the shipment; submit the EXP Form and Bill of Export now",
                    "repatriation": "export proceeds overdue: liable to action under the FER Act 1947 unless extended"}[kind],
                    rule))
            elif days < 0 and kind in ("payment", "expiry", "guarantee"):
                checks.append(chk(label + " passed", "REVIEW" if kind != "payment" else "FAIL", f"{d:%d %b %Y}, {-days} "
                                  "days ago: " + {"payment": "acceptance unpaid after maturity -- a forced loan and an "
                                                             "overdue for the bank's loan classification",
                                                  "expiry": "LC expired unshipped: amend / extend, or cancel to release "
                                                            "the margin and the limit",
                                                  "guarantee": "expired guarantee still open: return the original to the "
                                                               "bank to stop commission and release margin"}[kind], rule))
            elif days <= (14 if kind in ("presentation", "exp") else 30) and kind != "payment":
                checks.append(chk(label + " soon", "REVIEW", f"{d:%d %b %Y}, in {days} days", rule))
        if x["type"] == "Back-to-back LC":
            if x.get("Acceptance date") and x.get("Maturity date"):
                u = (x["Maturity date"] - x["Acceptance date"]).days
                if u > rules["back_to_back_usance_days"]["value"]:
                    checks.append(chk(f"{x['id']} back-to-back usance", "FAIL", f"{u} days (limit 180)",
                                      "FEPD-1 Circular 30/2026"))
            m = by_id.get(str(x["master"])) if x["master"] else None
            if not m:
                checks.append(chk(f"{x['id']} master LC", "REVIEW", "no linked master export LC: a back-to-back LC "
                                                                     "must be opened against one"))
            elif x.get("Maturity date"):
                ship = m.get("Shipment date") or m.get("Latest shipment date")
                if ship:
                    due = add_months(ship, rules["export_repatriation"]["general_months"])
                    if x["Maturity date"] > due:
                        checks.append(chk(f"{x['id']} matures after the master proceeds", "REVIEW",
                                          f"matures {x['Maturity date']:%d %b %Y}; master {m['id']} proceeds due by "
                                          f"{due:%d %b %Y}: the payment would not be funded from the export",
                                          "FEPD-1 Circular 30/2026"))
    cal.sort(key=lambda e: e["date"])

    # ---- facility use (BDT at today's rate) and margins
    use = {}
    for x in ins:
        fac_t = FACILITY_OF.get(x["type"])
        if not fac_t or x["status"] != "open" or x.get("Settled date") or x["bdt"] is None:
            continue
        use[(x["bank"], fac_t)] = use.get((x["bank"], fac_t), 0.0) + x["bdt"]
    facs = []
    for f in fac:
        u = use.get((f["bank"], f["facility"]), 0.0)
        share = u / f["limit"] if f["limit"] else None
        facs.append(dict(f, used=u, share=share, expiry=f["expiry"] and f["expiry"].isoformat()))
        if share is not None and share > 1:
            checks.append(chk(f"{f['bank']} {f['facility']} limit", "FAIL",
                              f"used {u:,.0f} of {f['limit']:,.0f} BDT ({share:.0%}) at today's rates: over the limit"))
        elif share is not None and share > 0.9:
            checks.append(chk(f"{f['bank']} {f['facility']} limit", "REVIEW",
                              f"used {u:,.0f} of {f['limit']:,.0f} BDT ({share:.0%}): little room for the next LC"))
        if f["expiry"] and (f["expiry"] - as_of).days <= 60:
            checks.append(chk(f"{f['bank']} {f['facility']} facility renewal", "REVIEW",
                              f"facility expires {f['expiry']:%d %b %Y}: start the renewal (the bank will ask for audited "
                              "statements and the ICRRS data)"))
    for (b, ft), u in use.items():
        if not any(f["bank"] == b and f["facility"] == ft for f in fac):
            checks.append(chk(f"{b} {ft} facility", "REVIEW", f"{u:,.0f} BDT outstanding but no {ft} limit recorded "
                                                              "on the Facilities tab"))
    margins = {}
    for x in ins:
        if x["margin"] and x["status"] == "open" and not x.get("Settled date"):
            margins[x["bank"]] = margins.get(x["bank"], 0.0) + x["margin"]
    recon = []
    if cp:
        for b, m in margins.items():
            held = sum(a["bdt"] or 0 for a in cp["accounts"] if a["bank"] == b and a["restricted"])
            recon.append({"bank": b, "margin_on_instruments": m, "margin_accounts": held, "difference": held - m})
            if abs(held - m) > max(1.0, 0.01 * m):
                checks.append(chk(f"{b} LC margin vs margin account", "REVIEW",
                                  f"open instruments carry {m:,.0f} BDT of margin; the bank's restricted accounts hold "
                                  f"{held:,.0f} ({held - m:+,.0f}): margin on settled LCs not released, or an LC missing "
                                  "from the register"))
    soon_pay = [e for e in cal if e["kind"] == "payment" and 0 <= e["days"] <= HORIZON]
    if not any(c["result"] == "FAIL" and c["check"].startswith(("Instrument types", "FX rates")) for c in checks):
        checks.insert(0, chk("Instruments read", "PASS", f"{len(ins)} instruments; {len(soon_pay)} acceptance payment(s) "
                                                         f"due in the next {HORIZON} days"))
    eng = f"Treasury-{as_of.isoformat()}"
    root = os.path.join(outputs, eng)
    res = {"module": MODULE, "version": VERSION, "engagement": eng, "client": os.path.basename(os.path.dirname(inputs)),
           "as_of": as_of.isoformat(),
           "instruments": [{**{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in x.items()}} for x in ins],
           "calendar": cal, "facilities": facs, "margin_reconciliation": recon, "checks": checks,
           "stamp": module_stamp(MODULE, eng, as_of)}
    path = write_workbook(res, root, fx)
    res["workbook"] = os.path.relpath(path, root)
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump(res, open(os.path.join(hd, "trade_finance.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "trade_finance",
                                 "inputs": ["Input/Treasury/Trade_Finance.xlsx"], "type": "⚙ Script",
                                 "outputs": [res["workbook"], "_handoff/trade_finance.json"],
                                 "result": "FAIL" if any(c["result"] == "FAIL" for c in checks) else "BUILT"})
    return res, root


def write_workbook(res, root, fx):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    import tx_xl as X
    head, inp = PatternFill("solid", fgColor="1F3864"), X.INPUT_FILL
    fills = {"PASS": "C6EFCE", "FAIL": "FFC7CE", "REVIEW": "FFEB9C"}
    MONEY = "#,##0;(#,##0);-"
    nI = len(res["instruments"])
    ilast = 5 + max(1, nI)

    def title(ws, t, note):
        ws["A1"], ws["A2"], ws["A3"] = f"{res['client']} -- {t}", note, f"As of {res['as_of']} | {res['stamp']}"
        ws["A1"].font, ws["A2"].font, ws["A3"].font = Font(bold=True, size=13), Font(italic=True, size=9), Font(size=8, color="7F7F7F")

    def hdr(ws, r, vals):
        for j, v in enumerate(vals, start=1):
            c = ws.cell(r, j, v)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(wrap_text=True, horizontal="center")

    ck = wb.active
    ck.title = "Checks"
    title(ck, "Trade finance: checks", "Deadlines and limits against Bangladesh Bank rules and UCP 600 (config/bd-fx-rules.json).")
    hdr(ck, 5, ["Check", "Result", "Detail", "Rule"])
    for k, c in enumerate(res["checks"], start=6):
        ck.cell(k, 1, c["check"])
        ck.cell(k, 2, c["result"]).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ck.cell(k, 3, c["detail"]).alignment = Alignment(wrap_text=True)
        ck.cell(k, 4, c["rule"])
    for col, w in zip("ABCD", (46, 9, 100, 30)):
        ck.column_dimensions[col].width = w

    cl = wb.create_sheet("Calendar")
    title(cl, f"Trade-finance calendar (overdue and next {HORIZON} days)", "Days = formula from the as-of date (cell H3).")
    cl["G3"] = "as-of"
    X.inp(cl["H3"], dt.date.fromisoformat(res["as_of"]), "dd mmm yyyy")
    hdr(cl, 5, ["Date", "Days", "Instrument", "Type", "Bank", "Event", "Currency", "Amount", "BDT"])
    r = 6
    for e in res["calendar"]:
        if e["days"] > HORIZON:
            continue
        cl.cell(r, 1, dt.date.fromisoformat(e["date"])).number_format = "dd mmm yyyy"
        cl.cell(r, 2, f"=A{r}-$H$3")
        for j, v in enumerate((e["id"], e["type"], e["bank"], e["event"], e["currency"]), start=3):
            cl.cell(r, j, v)
        mt = f"MATCH(C{r},Instruments!$A$6:$A${ilast},0)"
        cl.cell(r, 8, f"=INDEX(Instruments!$E$6:$E${ilast},{mt})").number_format = "#,##0.00"
        cl.cell(r, 9, f"=H{r}*INDEX(Instruments!$F$6:$F${ilast},{mt})").number_format = MONEY
        if e["days"] < 0:
            for j in range(1, 10):
                cl.cell(r, j).fill = PatternFill("solid", fgColor="FFC7CE")
        r += 1
    for col, w in zip("ABCDEFGHI", (12, 7, 12, 18, 18, 46, 8, 14, 15)):
        cl.column_dimensions[col].width = w

    ws = wb.create_sheet("Instruments")
    title(ws, "Instruments", "The register as entered (yellow), with the BDT value at today's rate (formula).")
    hdr(ws, 5, ["ID", "Type", "Bank", "Currency", "Amount", "Rate", "BDT", "Status", "Margin (BDT)"] + DATE_COLS)
    for k, x in enumerate(res["instruments"], start=6):
        for j, v in enumerate((x["id"], x["type"], x["bank"], x["currency"], x["amount"], x["rate"]), start=1):
            c = ws.cell(k, j, v)
            if j in (5, 6):
                X.inp(c, v, "#,##0.00" if j == 5 else "0.0000")
        ws.cell(k, 7, f"=E{k}*F{k}").number_format = MONEY
        ws.cell(k, 8, x["status"])
        X.inp(ws.cell(k, 9), x["margin"], MONEY)
        for j, c in enumerate(DATE_COLS, start=10):
            if x.get(c):
                X.inp(ws.cell(k, j), dt.date.fromisoformat(x[c]), "dd mmm yyyy")
    last = 5 + len(res["instruments"])
    ws.freeze_panes = "C6"

    fs = wb.create_sheet("Facilities")
    title(fs, "Facility use", "Used = SUMIFS over open, unsettled instruments of that bank and facility (BDT at today's rate).")
    hdr(fs, 5, ["Bank", "Facility", "Limit (BDT)", "Used (BDT)", "Use %", "Expiry"])
    lc_types = '{"Import LC (sight)","Import LC (usance)","Back-to-back LC"}'
    for k, f in enumerate(res["facilities"], start=6):
        fs.cell(k, 1, f["bank"])
        fs.cell(k, 2, f["facility"])
        X.inp(fs.cell(k, 3), f["limit"], MONEY)
        types = lc_types if f["facility"] == "LC" else '{"Bank guarantee"}'
        fs.cell(k, 4, f'=SUMPRODUCT(SUMIFS(Instruments!$G$6:$G${last},Instruments!$C$6:$C${last},A{k},'
                      f'Instruments!$B$6:$B${last},{types},Instruments!$H$6:$H${last},"open",'
                      f'Instruments!$Q$6:$Q${last},""))').number_format = MONEY
        fs.cell(k, 5, f"=IF(C{k}=0,0,D{k}/C{k})").number_format = "0%"
        fs.cell(k, 6, f["expiry"])
    for col, w in zip("ABCDEF", (20, 12, 16, 16, 8, 12)):
        fs.column_dimensions[col].width = w
    if res["margin_reconciliation"]:
        r0 = 8 + len(res["facilities"])
        hdr(fs, r0, ["Bank", "Margin on open instruments", "Restricted accounts (cash position)", "Difference"])
        for k, m in enumerate(res["margin_reconciliation"], start=r0 + 1):
            fs.cell(k, 1, m["bank"])
            fs.cell(k, 2, f'=SUMIFS(Instruments!$I$6:$I${last},Instruments!$C$6:$C${last},A{k},Instruments!$H$6:$H${last},"open",'
                          f'Instruments!$Q$6:$Q${last},"")').number_format = MONEY
            X.inp(fs.cell(k, 3), m["margin_accounts"], MONEY)
            fs.cell(k, 4, f"=C{k}-B{k}").number_format = MONEY
    path = os.path.join(root, "6_Treasury", f"{res['engagement']}_Trade_Finance_BDT.xlsx")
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
    for c in res["checks"]:
        print(f"[{MODULE}] {c['result']:6s} {c['check']}: {c['detail']}")
    print(f"[{MODULE}] workbook {os.path.join(root, res['workbook'])}")
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
