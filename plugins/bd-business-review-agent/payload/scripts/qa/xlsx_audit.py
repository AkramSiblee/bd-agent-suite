"""Formula-driven audit for every Excel deliverable (firm rule: all numbers are linked or formula-driven, except input
data).

A typed number in a workbook passes only if it is
  * input-styled (blue text 0000CC and / or pale-yellow input fill FFF7D6), or
  * on a tab declared as an input or data tab for that workbook in config/xlsx-input-tabs.json (raw data such as bank
    statement lines, a trial balance, a payments register, imported figures from another verified model).
Every other typed number is a FAIL. Numeric constants written inside formulas are also a FAIL, except 0, 1, 2, 0.5,
12, 100 when used as unit conversions listed in the config (months / percentages), and the arguments of ROUND /
ROUNDUP / ROUNDDOWN / QUARTILE / INDEX column numbers / VLOOKUP / HLOOKUP column numbers / MATCH type.

    python scripts/qa/xlsx_audit.py <workbook.xlsx | folder> [--all] [--json out.json]

Exit code 0 = PASS, 1 = FAIL. Other scripts call audit(path) -> dict.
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
import fnmatch
import json
import os
import re
import sys

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CFG = os.path.join(ROOT, "config", "xlsx-input-tabs.json")
INPUT_FONT = {"0000CC", "0000FF"}  # blue input text; compared on the last 6 hex digits (openpyxl stores ARGB)
INPUT_FILL = {"FFF7D6"}
NUM_RE = re.compile(r"(?<![A-Za-z_$\d.])(\d+(?:\.\d+)?)(?![\d.]*[A-Za-z(!$_])")
FUNC_ARGS = [r"\bROUND(?:UP|DOWN)?\(", r"\bQUARTILE(?:\.INC)?\(", r"\bPERCENTILE(?:\.INC)?\(", r"\bVLOOKUP\(",
             r"\bHLOOKUP\(", r"\bMATCH\(", r"\bINDEX\(", r"\bLARGE\(", r"\bSMALL\(", r"\bTEXT\(", r"\bWEEKDAY\(",
             r"\bWORKDAY(?:\.INTL)?\(", r"\bOFFSET\(", r"\bCHOOSE\(", r"\bRANK(?:\.EQ)?\(", r"\bLEFT\(", r"\bRIGHT\(",
             r"\bMID\(", r"\bEDATE\(", r"\bEOMONTH\(", r"\bDATE\("]


def config():
    try:
        return json.load(open(CFG, encoding="utf-8"))
    except FileNotFoundError:
        return {"allowed_literals": ["0", "1", "2", "0.5"], "workbooks": []}


def tabs_for(path, cfg):
    name = os.path.basename(path)
    inputs, data = set(), set()
    for w in cfg.get("workbooks", []):
        if any(fnmatch.fnmatch(name, pat) for pat in w["match"]):
            inputs |= set(w.get("input_tabs", []))
            data |= set(w.get("data_tabs", []))
    return inputs, data


def _rgb(c):
    try:
        v = c.rgb
        return v.upper() if isinstance(v, str) else ""
    except Exception:  # noqa: BLE001
        return ""


def is_input_styled(cell):
    f = _rgb(cell.font.color) if cell.font is not None and cell.font.color is not None else ""
    fill = _rgb(cell.fill.fgColor) if cell.fill is not None and cell.fill.fill_type else ""
    return f[-6:] in INPUT_FONT or fill[-6:] in INPUT_FILL


def _strip_args(body):
    """Blank out the numeric argument positions that are function parameters, not assumptions."""
    body = re.sub(r"\b(ROUND(?:UP|DOWN)?|TEXT|LEFT|RIGHT)\(([^()]*),\s*-?\d+\)", r"\1(\2,Q)", body)
    body = re.sub(r"\b(VLOOKUP|HLOOKUP)\(([^()]*?),\s*\d+\s*(,\s*(?:FALSE|TRUE|0|1))?\)", r"\1(\2,Q\3)", body)
    body = re.sub(r"\bMATCH\(([^()]*?),\s*-?[01]\)", r"MATCH(\1,Q)", body)
    body = re.sub(r"\b(QUARTILE(?:\.INC)?|PERCENTILE(?:\.INC)?|LARGE|SMALL)\(([^()]*?),\s*[\d.]+\)", r"\1(\2,Q)", body)
    body = re.sub(r"\bWEEKDAY\(([^()]*?),\s*\d+\)", r"WEEKDAY(\1,Q)", body)
    body = re.sub(r"\bMID\(([^()]*?),\s*\d+,\s*\d+\)", r"MID(\1,Q,Q)", body)
    body = re.sub(r",\s*\d+\s*,\s*(FALSE|TRUE)\)", r",Q,\1)", body)      # VLOOKUP / HLOOKUP column number
    return body


def literals_in(formula, allowed):
    body = re.sub(r'"[^"]*"', '""', formula)
    body = re.sub(r"'[^']*'!", "X!", body)
    body = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "R", body)
    body = re.sub(r"\b[A-Z]{1,3}:[A-Z]{1,3}\b", "R", body)          # whole-column ranges
    body = re.sub(r"\b\d+:\d+\b", "R", body)                        # whole-row ranges
    for _ in range(3):
        body = _strip_args(body)
    return [n for n in NUM_RE.findall(body) if n not in allowed]


def audit(path, cfg=None):
    cfg = cfg or config()
    allowed = set(cfg.get("allowed_literals", ["0", "1", "2", "0.5"]))
    inputs, data = tabs_for(path, cfg)
    wb = openpyxl.load_workbook(path)
    typed, literals, per_sheet = [], [], {}
    for ws in wb.worksheets:
        free = ws.title in inputs or ws.title in data
        # Excel data tables: after Excel saves, the cells inside a table's range hold its results as plain values
        dt_cells = set()
        for row in ws.iter_rows():
            for c in row:
                if type(c.value).__name__ == "DataTableFormula" and getattr(c.value, "ref", None):
                    from openpyxl.utils.cell import range_boundaries
                    c0, r0_, c1, r1 = range_boundaries(c.value.ref)
                    dt_cells |= {(r, k) for r in range(r0_, r1 + 1) for k in range(c0, c1 + 1)}
        nf = nt = bad = 0
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, bool) or v is None:
                    continue
                if isinstance(v, (int, float)):
                    nt += 1
                    if (c.row, c.column) in dt_cells:
                        continue
                    if not free and not is_input_styled(c):
                        bad += 1
                        typed.append(f"{ws.title}!{c.coordinate}={v}")
                elif isinstance(v, str) and v.startswith("="):
                    nf += 1
                    for n in literals_in(v, allowed):
                        literals.append(f"{ws.title}!{c.coordinate}: {n} in {v[:90]}")
                elif hasattr(v, "text") and str(getattr(v, "text", "")).startswith("="):
                    nf += 1                                              # array / data-table formula objects
        per_sheet[ws.title] = {"formulas": nf, "typed": nt, "violations": bad,
                               "declared": "input" if ws.title in inputs else "data" if ws.title in data else ""}
    res = "PASS" if not typed and not literals else "FAIL"
    return {"workbook": os.path.basename(path), "result": res, "typed_violations": typed, "literal_violations": literals,
            "sheets": per_sheet}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--all", action="store_true", help="list every violation, not the first 10")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    paths = [a.target] if a.target.lower().endswith(".xlsx") else sorted(
        os.path.join(d, f) for d, _, fs in os.walk(a.target) for f in fs if f.lower().endswith(".xlsx") and not f.startswith("~$"))
    cfg, results, worst = config(), [], 0
    for p in paths:
        r = audit(p, cfg)
        results.append(r)
        n = len(r["typed_violations"]) + len(r["literal_violations"])
        print(f"[QA] {r['result']:4s} {r['workbook']}: {len(r['typed_violations'])} typed numbers outside input / data tabs, "
              f"{len(r['literal_violations'])} constants in formulas")
        lim = None if a.all else 10
        for m in (r["typed_violations"] + r["literal_violations"])[:lim]:
            print("      ", str(m).encode("ascii", "replace").decode())
        worst = max(worst, 1 if n else 0)
    if a.json:
        json.dump(results, open(a.json, "w", encoding="utf-8"), indent=1)
    return worst


if __name__ == "__main__":
    sys.exit(main())
