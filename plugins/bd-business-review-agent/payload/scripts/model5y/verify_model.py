"""QA for the 5-year model: recalculate in desktop Excel for each scenario, scan for formula errors, read the Checks
tab, audit that no typed numbers exist outside the input tabs, and (optionally) render every tab to PNG.

    python scripts/model5y/verify_model.py <engagement_root> [--render]
Writes <engagement_root>/_handoff/model5y_results.json. Exit 0 PASS, 1 FAIL, 3 no desktop Excel.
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
import json
import os
import re
import sys

import openpyxl

INPUT_TABS = {"Company", "Opening BS", "Assumptions", "Tax", "Valuation Inputs"}
TEXT_TABS = {"Cover", "Industry"}
ALLOWED_LITERALS = {"0", "1", "2", "0.5"}
NUM_RE = re.compile(r"(?<![A-Za-z_$\d.])(\d+(?:\.\d+)?)(?![\d.]*[A-Za-z(!$])")
KEYS = ["is_revenue", "is_gross_profit", "ebitda", "net_income", "is_tax", "bs_cash", "rev_close", "bs_assets", "fcf",
        "rt_dscr", "rt_lev", "v_fcf", "is_cogs", "is_opex", "is_dep", "ebit", "cfo", "cfi", "debt_total", "bs_equity",
        "capex_all", "is_wppf", "is_tax_def", "taxdep_total", "tx_regular", "tx_turnover", "tot_credit",
        "tax_turnover_binds", "loss_pool"]
# Excel error values come back through COM as negative ints (0x800A0000 + the CVErr code): translate them for people.
XL_ERRORS = {-2146826288: "#NULL!", -2146826281: "#DIV/0!", -2146826273: "#VALUE!", -2146826265: "#REF!",
             -2146826259: "#NAME?", -2146826252: "#NUM!", -2146826246: "#N/A", -2146826245: "#GETTING_DATA",
             -2146826238: "#SPILL!", -2146826236: "#CALC!"}


def xl_text(v):
    """A cell value as a person should read it: Excel error codes become '#DIV/0! (Excel error)'."""
    if isinstance(v, int) and v < -2146820000:
        return f"{XL_ERRORS.get(v, 'error ' + str(v))} (Excel error)"
    return v


SCALARS = ["wacc", "eq_dcf", "eq_ccf", "eq_mkt", "eq_low", "eq_mid", "eq_high", "ev_dcf", "tv_share", "m_ebitda", "checks_overall",
           "ke", "t_val", "g", "net_debt", "mk_n", "mk_median", "mk_mult", "m_basis", "ev_ccf", "ev_mkt"]


def hardcode_audit(path):
    wb = openpyxl.load_workbook(path)
    typed, literals = [], []
    for ws in wb.worksheets:
        if ws.title in INPUT_TABS or ws.title in TEXT_TABS:
            continue
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    typed.append(f"{ws.title}!{c.coordinate}={v}")
                elif isinstance(v, str) and v.startswith("="):
                    body = re.sub(r'"[^"]*"', '""', v)          # ignore text inside quotes
                    body = re.sub(r"'[^']*'!", "X!", body)        # ignore sheet names
                    body = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "R", body)  # ignore cell references
                    body = re.sub(r"QUARTILE\(([^,()]+),[13]\)", "Q", body)  # quartile number is a function argument
                    body = re.sub(r"ROUND\(([^()]+),\d\)", "Q", body)  # rounding digits are a function argument
                    for n in NUM_RE.findall(body):
                        if n not in ALLOWED_LITERALS:
                            literals.append(f"{ws.title}!{c.coordinate}: {n} in {v[:80]}")
    return typed, literals


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args(argv)
    meta = json.load(open(os.path.join(a.root, "_handoff", "model5y.json"), encoding="utf-8"))
    xlsx = os.path.join(a.root, "3_Plan", meta["workbook"])
    fails = []
    typed, literals = hardcode_audit(xlsx)
    print(f"[QA] Typed numbers outside the input tabs: {len(typed)}" + (f" e.g. {typed[:5]}" if typed else ""))
    print(f"[QA] Numeric constants inside formulas (other than 0, 1, 2, 0.5): {len(literals)}"
          + (f" e.g. {literals[:5]}" if literals else ""))
    if typed or literals:
        fails.append("hard-coded numbers")
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        print(f"[QA] Desktop Excel not available ({ex}); recalculate and check the model manually.")
        return 3
    xl.Visible, xl.DisplayAlerts = False, False
    results = {}
    try:
        # work on a private copy: the OneDrive original may still be locked by sync or a closing Excel session
        import shutil
        import tempfile
        import time
        work = os.path.join(tempfile.gettempdir(), f"model5y_verify_{os.getpid()}.xlsx")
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
        sh, addr = meta["scalars"]["scenario"]
        for scen in ("Base", "Downside", "Upside"):
            S[sh].Range(addr.replace("$", "")).Value = scen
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
                            errs.append(f"{ws.Name}!R{r0 + i}C{c0 + j} {XL_ERRORS.get(val, 'error')}")
            res = {"errors": errs, "lines": {}, "scalars": {}, "checks": {}}
            for k in KEYS + sorted(x for x in meta["rows"] if x.startswith("rt_") and x not in KEYS):
                s, r = meta["rows"][k]
                res["lines"][k] = [S[s].Cells(r, 4 + i).Value for i in range(0, 6)]
            for k in SCALARS:
                if k not in meta["scalars"]:
                    continue
                s, ad = meta["scalars"][k]
                res["scalars"][k] = S[s].Range(ad.replace("$", "")).Value
            ck = S["Checks"]
            for r in range(6, 40):
                name = ck.Cells(r, 2).Value
                if name and ck.Cells(r, 3).Value:
                    res["checks"][name] = ck.Cells(r, 3).Value
            results[scen] = res
            bad = {k: xl_text(v) for k, v in res["checks"].items() if v not in ("OK", "ALL OK")}
            print(f"[QA] {scen:8s} formula errors: {len(errs)}{' ' + str(errs[:5]) if errs else ''} | checks: "
                  f"{xl_text(res['scalars']['checks_overall'])}{' ' + str(bad) if bad else ''}")
            if errs:
                fails.append(f"{scen}: formula errors")
            hard = {k: v for k, v in bad.items() if v == "ERROR" or v == "MISSING" or v == "DOES NOT BALANCE"}
            if hard:
                fails.append(f"{scen}: {hard}")
        S[sh].Range(addr.replace("$", "")).Value = "Base"
        xl.CalculateFull()
        if a.render:
            import tempfile
            prev = os.path.join(a.root, "3_Plan", "_model_preview")
            os.makedirs(prev, exist_ok=True)
            pdf = os.path.join(tempfile.gettempdir(), "model5y_preview.pdf")
            if os.path.exists(pdf):
                os.remove(pdf)
            wb.ExportAsFixedFormat(0, pdf)
        wb.Close(SaveChanges=False)
    finally:
        xl.Quit()
        del xl
        try:
            os.remove(work)
        except Exception:  # noqa: BLE001
            pass
    if a.render:
        import pymupdf
        doc = pymupdf.open(pdf)
        for i, page in enumerate(doc):
            page.get_pixmap(dpi=80).save(os.path.join(prev, f"page_{i + 1:02d}.png"))
        print(f"[QA] Rendered {len(doc)} pages to {prev}")
    json.dump(results, open(os.path.join(a.root, "_handoff", "model5y_results.json"), "w", encoding="utf-8"), indent=1,
              default=str)
    print(f"[QA] 5-year model verification: {'PASS' if not fails else 'FAIL ' + '; '.join(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
