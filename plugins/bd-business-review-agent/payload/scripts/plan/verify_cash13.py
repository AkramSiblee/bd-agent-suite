"""Plan module (3) QA: prove the 13-week workbook's formulas reproduce the engine (Base and Stress).

    python scripts/plan/verify_cash13.py <engagement_root>
Exit: 0 PASS, 1 FAIL, 3 desktop Excel not available.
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
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qa"))
import xlsx_audit  # noqa: E402

KEYS = ["receipts", "disbursements", "net", "interest", "opening", "cash_pre", "revolver", "draw", "closing", "headroom", "flag"]


def main(root):
    cj = json.load(open(os.path.join(root, "_handoff", "cash13.json"), encoding="utf-8"))
    xlsx = os.path.abspath(os.path.join(root, "3_Plan", cj["workbook"]))
    au = xlsx_audit.audit(xlsx)
    print(f"[QA] {'PASS' if au['result'] == 'PASS' else 'FAIL'} formula-driven audit: {len(au['typed_violations'])} typed "
          f"numbers outside input tabs, {len(au['literal_violations'])} constants in formulas")
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        print(f"[QA] Desktop Excel not available ({ex}); verify the 13-week workbook manually.")
        return 3
    xl.Visible, xl.DisplayAlerts = False, False
    fails = 0 if au["result"] == "PASS" else 1
    try:
        wb = xl.Workbooks.Open(xlsx, ReadOnly=True)
        ws, su = wb.Worksheets("Weekly"), wb.Worksheets("Setup")
        R = cj["workbook_rows"]
        N = len(cj["weeks"])
        for k, scen in enumerate(("Base", "Stress"), start=1):
            su.Range("B2").Value = k
            xl.CalculateFull()
            exp = cj["scenarios"][scen]["weekly"]
            cat = cj["scenarios"][scen]["by_category"]
            worst, where, errs = 0.0, "", 0
            rows = [(key, R[key], exp[key]) for key in KEYS] + [(c, R[c], cat[c]) for c in cat]
            for key, r, vals in rows:
                for w in range(1, N + 1):
                    v = ws.Cells(r, 2 + w).Value
                    if not isinstance(v, (int, float)) or (isinstance(v, int) and v < -2146820000):
                        errs += 1
                        continue
                    dlt = abs(v - vals[w])
                    if dlt > worst:
                        worst, where = dlt, f"{key} week {w}"
            ok = worst <= 0.01 and errs == 0
            fails += 0 if ok else 1
            print(f"[QA] {'PASS' if ok else 'FAIL'} {scen:6} Excel formulas vs engine: max diff {worst:.6f}"
                  f"{' at ' + where if worst > 0.01 else ''}; formula errors {errs}")
        su.Range("B2").Value = 1
        xl.CalculateFull()
        vt, bad = wb.Worksheets("VAT"), []
        for k, t in enumerate(cj["sales_tax"]["periods"]):
            r = 2 + k
            net, due, wk = vt.Cells(r, 5).Value, vt.Cells(r, 7).Value, vt.Cells(r, 8).Value
            due_s = dt.date(due.year, due.month, due.day).isoformat() if hasattr(due, "year") else str(due)
            if vt.Cells(r, 1).Value != t["period"] or abs((net or 0) - t["net"]) > 0.01 or due_s != t["due"] or                     (wk if isinstance(wk, float) else None) != (t["week"] and float(t["week"])):
                bad.append(f"{t['period']}: Excel net {net} due {due_s} week {wk} vs engine {t['net']} {t['due']} {t['week']}")
        fails += 1 if bad else 0
        print(f"[QA] {'PASS' if not bad else 'FAIL'} VAT returns (net, due date, week) Excel = engine"
              + (f": {bad[:2]}" if bad else ""))
        wb.Close(SaveChanges=False)
    finally:
        xl.Quit()
    print(f"[QA] 13-week workbook verification: {'PASS' if not fails else 'FAIL'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
