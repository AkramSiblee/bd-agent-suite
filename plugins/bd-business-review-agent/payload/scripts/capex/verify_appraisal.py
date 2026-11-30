"""QA for the capital project appraisal: recalculate the workbook in desktop Excel and prove its figures.

    python scripts/capex/verify_appraisal.py <engagement_root>

  1. no typed numbers outside the input tabs or input-styled cells, no constants in formulas (scripts/qa/xlsx_audit.py);
  2. for Base, Downside and Upside: no formula errors, Checks tab ALL OK, and every key series and measure equal to
     the independent Python engine (engine.py);
  3. the live Sensitivity tab (Excel data tables): tornado NPV / IRR / minimum DSCR and the scenario table equal the
     engine; each breakeven (grid + linear interpolation) is within 0.25 percentage points of the engine's bisection.
Writes _handoff/capex_appraisal_results.json. Exit 0 PASS, 1 FAIL, 3 no desktop Excel.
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
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "model5y"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qa"))
import xlsx_audit  # noqa: E402

INPUT_TABS = {"Project", "Capex Inputs", "Products", "Annual Inputs", "Tax Rates", "Scenarios"}
BE_TOL = 0.0025
METRICS = ["gross", "project_cost", "loan", "equity", "npv", "irr", "mirr", "pi", "payback", "disc_payback", "eq_npv",
           "eq_irr", "dscr_min", "dscr_avg", "llcr", "bep", "cash_bep", "roi", "peak_equity", "debt_equity"]
ENGINE_KEY = {"gross": "gross_capex"}


def close(a, b, rel=1e-6, abs_=0.5):
    if a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return (a in (None, "", "n/a", "beyond horizon")) and (b in (None, "", "n/a", "beyond horizon"))
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def main(root):
    meta = json.load(open(os.path.join(root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    xlsx = os.path.join(root, "3_Plan", meta["workbook"])
    fails = []
    au = xlsx_audit.audit(xlsx)
    typed, literals = au["typed_violations"], au["literal_violations"]
    print(f"[QA] Typed numbers outside the input tabs: {len(typed)}{' e.g. ' + str(typed[:5]) if typed else ''}")
    print(f"[QA] Numeric constants inside formulas (other than 0, 1, 2, 0.5): {len(literals)}"
          f"{' e.g. ' + str(literals[:5]) if literals else ''}")
    if typed or literals:
        fails.append("hard-coded numbers")
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        print(f"[QA] Desktop Excel not available ({ex})")
        return 3
    xl.Visible, xl.DisplayAlerts = False, False
    out = {"module": "Plan", "tool": "capex", "workbook": meta["workbook"], "scenarios": {}, "tornado": [], "breakeven": {}}
    work = os.path.join(tempfile.gettempdir(), f"capex_verify_{os.getpid()}.xlsx")
    try:
        for attempt in range(10):
            try:
                shutil.copy(xlsx, work)
                wb = xl.Workbooks.Open(work, ReadOnly=True)
                break
            except Exception:  # noqa: BLE001
                if attempt == 9:
                    raise
                time.sleep(2)
        S = {w.Name: w for w in wb.Worksheets}

        def rng(ref):
            sh, ad = ref.rsplit("!", 1)
            return S[sh.strip("'")].Range(ad.replace("$", ""))

        def sval(key):
            return rng(meta["scalars"][key]).Value

        def set_sens(d, v):
            rng(meta["sens_cells"][d]).Value = v

        T = meta["nc"] + meta["N"]
        for scen in ("Base", "Downside", "Upside"):
            rng(meta["scenario_cell"]).Value = scen
            xl.CalculateFull()
            errs = []
            for ws in S.values():
                vals = ws.UsedRange.Value
                if not isinstance(vals, tuple):
                    continue
                r0, c0 = ws.UsedRange.Row, ws.UsedRange.Column
                for i, row in enumerate(vals):
                    for j, val in enumerate(row):
                        if isinstance(val, int) and val < -2146820000:
                            errs.append(f"{ws.Name}!R{r0 + i}C{c0 + j}")
            em = meta["metrics"][scen]
            res = {"errors": errs, "checks": sval("checks_overall"), "metrics": {}, "mismatch": []}
            for k in METRICS:
                xv = sval(k)
                ev = em[ENGINE_KEY.get(k, k)]
                res["metrics"][k] = xv
                if not close(xv, ev):
                    res["mismatch"].append(f"{k}: Excel {xv} vs engine {ev}")
            for k, (sh, r) in meta["rows"].items():
                xs = [S[sh].Cells(r, 5 + i).Value for i in range(T)]
                es = meta["series"][scen][k]
                bad = [i + 1 for i, (a, b) in enumerate(zip(xs, es)) if not close(a if a != "" else None, b)]
                if bad:
                    res["mismatch"].append(f"{k} periods {bad[:4]}: Excel {xs[bad[0] - 1]} vs engine {es[bad[0] - 1]}")
            out["scenarios"][scen] = res
            ok = not errs and res["checks"] in ("ALL OK", "OK, REVIEW") and not res["mismatch"]
            if res["checks"] == "OK, REVIEW":
                out.setdefault("review", []).append(f"{scen}: a REVIEW point on the Checks tab")
            print(f"[QA] {scen:8s} errors {len(errs)} | checks {res['checks']} | Excel = engine on {len(METRICS)} measures "
                  f"and {len(meta['rows'])} series: {'yes' if not res['mismatch'] else 'NO ' + str(res['mismatch'][:3])}")
            if not ok:
                fails.append(f"{scen}: {errs[:3]} {res['checks']} {res['mismatch'][:3]}")

        rng(meta["scenario_cell"]).Value = "Base"
        xl.CalculateFull()
        sens, lay = meta["sensitivity"], meta["sens_layout"]
        SW = S["Sensitivity"]
        sys.path.insert(0, HERE)
        import inputs as capin
        by_label = {capin.DRIVER_LABELS[t["driver"]]: t for t in sens["tornado"]}
        for r in range(lay["tornado_rows"][0], lay["tornado_rows"][1] + 1):
            lab = SW.Cells(r, 2).Value
            t = by_label.get(lab)
            vals = [SW.Cells(r, 3 + j).Value for j in range(6)]
            eng = None if t is None else [t["npv_low"], t["npv_high"], t["irr_low"], t["irr_high"], t["dscr_min_low"],
                                          t["dscr_min_high"]]
            ok = eng is not None and all(close(a, b, abs_=0.5 if j < 2 else 1e-6) for j, (a, b) in enumerate(zip(vals, eng)))
            out["tornado"].append({"driver": lab, "excel": vals, "engine": eng, "ok": ok})
            if not ok:
                fails.append(f"tornado {lab}: Excel {vals} vs engine {eng}")
        print(f"[QA] Tornado (live data table): {sum(x['ok'] for x in out['tornado'])}/{len(out['tornado'])} drivers = engine")
        for r in range(lay["breakeven_rows"][0], lay["breakeven_rows"][1] + 1):
            k, xv = SW.Cells(r, 11).Value, SW.Cells(r, 3).Value
            ev = sens["breakeven"].get(k)
            if ev is None or not isinstance(xv, float):
                ok = ev is None and not isinstance(xv, float)
            else:
                ok = abs(xv - ev) <= BE_TOL
            out["breakeven"][k] = {"excel": xv, "engine": ev, "ok": ok}
            if not ok:
                fails.append(f"breakeven {k}: Excel {xv} vs engine {ev}")
        mx = max([abs(v["excel"] - v["engine"]) for v in out["breakeven"].values()
                  if isinstance(v["excel"], float) and v["engine"] is not None] or [0])
        print(f"[QA] Breakevens (live grid): {sum(x['ok'] for x in out['breakeven'].values())}/{len(out['breakeven'])} within "
              f"{BE_TOL:.2%} of the engine (largest difference {mx:.3%})")
        keys = ["npv", "irr", "eq_irr", "dscr_min", "llcr", "payback", "bep"]
        sbad = []
        for i, scen in enumerate(("Base", "Downside", "Upside")):
            r = lay["scenario_rows"][0] + i
            for j, k in enumerate(keys):
                xv, ev = SW.Cells(r, 3 + j).Value, meta["metrics"][scen][k]
                if not close(xv, ev, abs_=0.5 if k == "npv" else 1e-6):
                    sbad.append(f"{scen} {k}: Excel {xv} vs engine {ev}")
        out["scenario_table"] = sbad or "OK"
        if sbad:
            fails.append(f"scenario table: {sbad[:3]}")
        print(f"[QA] Scenario table (live data table) = engine: {'yes' if not sbad else 'NO ' + str(sbad[:3])}")
        wb.Close(SaveChanges=False)
    finally:
        xl.Quit()
        try:
            os.remove(work)
        except OSError:
            pass
    out["result"] = "PASS" if not fails else "FAIL"
    out["fails"] = fails
    json.dump(out, open(os.path.join(root, "_handoff", "capex_appraisal_results.json"), "w", encoding="utf-8"), indent=1,
              default=str)
    print(f"[QA] Capex appraisal verification: {out['result']}" + (f" -- {fails[:4]}" if fails else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
