"""Value module (4) QA: prove the valuation workbook's formulas reproduce the engine's figures.

Audits that every number is an input or a formula (scripts/qa/xlsx_audit.py), recalculates the workbook in desktop Excel and compares every mapped cell (cost of capital, FCFF, each method's
low / mid / high, weights, enterprise and equity values, both live sensitivity grids) with _handoff/valuation.json.

    python scripts/value/verify_value.py <engagement_root>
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

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qa"))
import xlsx_audit  # noqa: E402


def main(root):
    val = json.load(open(os.path.join(root, "_handoff", "valuation.json"), encoding="utf-8"))
    xlsx = os.path.abspath(os.path.join(root, "4_Value", val["workbook"]))
    au = xlsx_audit.audit(xlsx)
    print(f"[QA] Formula-driven audit: {au['result']} ({len(au['typed_violations'])} typed numbers outside input / data "
          f"tabs, {len(au['literal_violations'])} constants in formulas)")
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        print(f"[QA] Desktop Excel not available ({ex}); verify the Value workbook manually.")
        return 3
    xl.Visible, xl.DisplayAlerts = False, False
    worst, where, missing, errors, n = 0.0, "", [], [], 0
    try:
        wb = xl.Workbooks.Open(xlsx, ReadOnly=True)
        xl.CalculateFull()
        for key, ref in val["cell_map"].items():
            if key not in val["cell_values"]:
                missing.append(key)
                continue
            sheet, addr = ref.rsplit("!", 1)
            v = wb.Worksheets(sheet.strip("'")).Range(addr).Value
            if not isinstance(v, (int, float)) or (isinstance(v, int) and v < -2146820000):
                errors.append(f"{key}={v}")
                continue
            exp = val["cell_values"][key]
            d = abs(v - exp)
            tol = 0.01 if abs(exp) > 1 else 1e-9
            rel = d / tol
            n += 1
            if rel > worst:
                worst, where = rel, f"{key}: Excel {v:,.6f} vs engine {exp:,.6f}"
        wb.Close(SaveChanges=False)
    finally:
        xl.Quit()
    ok = worst <= 1 and not errors and au["result"] == "PASS"
    print(f"[QA] {n} valuation cells compared; formula errors {len(errors)}; unmapped {len(missing)}")
    if errors:
        print("[QA] errors:", ", ".join(errors[:10]))
    if worst > 1:
        print("[QA] largest mismatch:", where)
    print(f"[QA] Value workbook verification: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
