"""Plan module (3) QA: prove the workbook's formulas reproduce the engine's figures.

Opens the Plan model in desktop Excel, recalculates it once per scenario (Setup!B2 = 1, 2, 3), reads every
Model and Annual cell, and compares them with _handoff/projection.json. Also scans for formula errors.

    python scripts/plan/verify_plan.py <engagement_root>        # folder holding 3_Plan/ and _handoff/
Exit: 0 PASS, 1 FAIL, 3 desktop Excel not available (do the check manually and say so).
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

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qa"))
import xlsx_audit  # noqa: E402

TOL = 0.01
ERRORS = ("#REF!", "#DIV/0!", "#N/A", "#VALUE!", "#NAME?", "#NUM!", "#NULL!")


def main(root):
    proj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
    xlsx = os.path.join(root, "3_Plan", proj["workbook"])
    au = xlsx_audit.audit(xlsx)
    print(f"[QA] {'PASS' if au['result'] == 'PASS' else 'FAIL'} formula-driven audit: {len(au['typed_violations'])} typed "
          f"numbers outside input tabs, {len(au['literal_violations'])} constants in formulas")
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        print(f"[QA] Desktop Excel not available ({ex}); verify the Plan workbook manually.")
        return 3
    xl.Visible, xl.DisplayAlerts = False, False
    fails = 0 if au["result"] == "PASS" else 1
    try:
        wb = xl.Workbooks.Open(os.path.abspath(xlsx), ReadOnly=True)
        mo, an, su = wb.Worksheets("Model"), wb.Worksheets("Annual"), wb.Worksheets("Setup")
        mrow = proj["workbook_rows"]["model"]
        N = len(proj["periods"])
        # annual row map from the sheet itself (column B holds line names)
        an_vals = an.UsedRange.Value
        an_rows = {r[1]: i + 1 for i, r in enumerate(an_vals) if r and r[1]}
        fys = [str(c)[2:] for c in an_vals[0][2:] if c]
        for k, scen in enumerate(("Base", "Downside", "Upside"), start=1):
            su.Range("B2").Value = k
            xl.CalculateFull()
            vals = mo.UsedRange.Value
            exp = proj["scenarios"][scen]["monthly"]
            worst, where, errs = 0.0, "", 0
            for name, r in mrow.items():
                row = vals[r - 1]
                for t in range(1, N + 1):
                    v = row[2 + t]
                    if isinstance(v, str) and v in ERRORS or isinstance(v, int) and v < -2146820000:
                        errs += 1
                        continue
                    d = abs((v or 0) - exp[name][t])
                    if d > worst:
                        worst, where = d, f"{name} {proj['periods'][t - 1]}"
            avals = an.UsedRange.Value
            aexp = proj["scenarios"][scen]["annual"]
            aworst, awhere = 0.0, ""
            for name, r in an_rows.items():
                if name == "Line":
                    continue
                for j, fy in enumerate(fys):
                    v = avals[r - 1][2 + j]
                    e = aexp[fy].get(name)
                    if e is None:
                        continue
                    d = abs((v or 0) - e)
                    if d > aworst:
                        aworst, awhere = d, f"{name} FY{fy}"
            ok = worst <= TOL and aworst <= TOL and errs == 0
            fails += 0 if ok else 1
            print(f"[QA] {'PASS' if ok else 'FAIL'} {scen:8} Excel formulas vs engine: monthly max diff {worst:.6f}"
                  f"{' at ' + where if worst > TOL else ''}; annual max diff {aworst:.6f}"
                  f"{' at ' + awhere if aworst > TOL else ''}; formula errors {errs}")
        su.Range("B2").Value = 1
        xl.CalculateFull()
        sc, bad = wb.Worksheets("Scenarios"), []
        for cell, exp in (proj.get("workbook_checks") or {}).get("Scenarios", []):
            v = sc.Range(cell).Value
            ok = (abs((v or 0) - exp) <= TOL * max(1, abs(exp)) * 1e-6 + TOL) if isinstance(exp, (int, float)) else v == exp
            if not ok:
                bad.append(f"Scenarios!{cell}: Excel {v} vs engine {exp}")
        fails += 1 if bad else 0
        n_sc = len((proj.get("workbook_checks") or {}).get("Scenarios", []))
        print(f"[QA] {'PASS' if not bad else 'FAIL'} live scenario and sensitivity tables: {n_sc} figures = engine"
              + (f": {bad[:3]}" if bad else ""))
        wb.Close(SaveChanges=False)
    finally:
        xl.Quit()
    print(f"[QA] Plan workbook verification: {'PASS' if not fails else 'FAIL'}")
    return 1 if fails else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
