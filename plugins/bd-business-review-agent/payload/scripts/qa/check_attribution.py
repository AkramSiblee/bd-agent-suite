"""QA module (6): attribution test -- can a reader tell which module produced every output? (design spec 4, 13)

For one engagement folder (<outputs>/<engagement>/) it checks:
  1. Every deliverable (.xlsx/.docx/.pptx) in a module folder carries that module's stamp:
       "Prepared by: <Module> module ..." or "Prepared by: Reporting module ... from <Module> module ...".
  2. Every log tab (Judgment Log, Assumptions Register, File Log) has a Module column with a value on every row.
  3. _handoff/manifest.json records a run by each module whose folder exists.
  4. Hand-off JSON files name their producing module.

    python scripts/qa/check_attribution.py <engagement_root>
Exit 0 = PASS, 1 = FAIL.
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

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from final_qa import text_of  # noqa: E402

FOLDERS = {"1_Validation": "Intake", "2_Review": "Review", "3_Plan": "Plan", "4_Value": "Value", "5_Signoff": "QA",
           "6_Treasury": "Treasury"}
LOG_TABS = re.compile(r"judg|register|file log", re.I)
HANDOFF = {"validation.json": "Intake", "projection.json": "Plan", "assumptions.json": "Plan", "valuation.json": "Value",
           "treasury_position.json": "Treasury", "capex_appraisal.json": "Plan", "fundraising_routes.json": "Plan"}


def log_tab_problems(path):
    import openpyxl
    out = []
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        if not LOG_TABS.search(ws.title):
            continue
        rows = list(ws.iter_rows(values_only=True))
        hdr_i = next((i for i, r in enumerate(rows[:8]) if r and any(str(v).strip().lower() == "module" for v in r if v)), None)
        if hdr_i is None:
            out.append(f"{os.path.basename(path)} / {ws.title}: no Module column")
            continue
        col = [str(v).strip().lower() if v else "" for v in rows[hdr_i]].index("module")
        blank = 0
        for r in rows[hdr_i + 1:]:
            if not r or not any(v not in (None, "") for v in r):
                break  # a log table ends at its first blank row; notes below it are not log entries
            if col >= len(r) or not r[col]:
                blank += 1
        if blank:
            out.append(f"{os.path.basename(path)} / {ws.title}: {blank} row(s) without a Module value")
    return out


def main(root):
    fails, notes = [], []
    present = [d for d in FOLDERS if os.path.isdir(os.path.join(root, d))]
    if not present:
        print(f"[QA] FAIL: no module folders under {root}")
        return 1
    for d in present:
        mod = FOLDERS[d]
        pat = re.compile(rf"Prepared by: ({mod} module|Reporting module v[\d.]+ from {mod} module)")
        files = [f for ext in ("xlsx", "docx", "pptx") for f in glob.glob(os.path.join(root, d, f"*.{ext}"))
                 if not os.path.basename(f).startswith(("~$", "_"))]
        for f in files:
            t = text_of(f)
            if not pat.search(t):
                fails.append(f"{d}/{os.path.basename(f)}: no '{mod}' module stamp")
            else:
                notes.append(f"{d}/{os.path.basename(f)}: stamped ({pat.search(t).group(1)})")
            if f.endswith(".xlsx"):
                fails += log_tab_problems(f)
    man = os.path.join(root, "_handoff", "manifest.json")
    if not os.path.exists(man):
        fails.append("_handoff/manifest.json missing")
    else:
        runs = json.load(open(man, encoding="utf-8"))["runs"]
        ran = {r["module"] for r in runs}
        for d in present:
            if FOLDERS[d] not in ran:
                fails.append(f"manifest has no run by the {FOLDERS[d]} module (folder {d} exists)")
        notes.append(f"manifest: {len(runs)} run(s) by " + ", ".join(sorted(ran)))
    for name, mod in HANDOFF.items():
        p = os.path.join(root, "_handoff", name)
        if os.path.exists(p):
            got = json.load(open(p, encoding="utf-8")).get("module")
            if got != mod:
                fails.append(f"_handoff/{name}: module is '{got}', expected '{mod}'")
    for n in notes:
        print(f"[QA] ok   {n}")
    for f in fails:
        print(f"[QA] FAIL {f}")
    print(f"[QA] Attribution test for {os.path.basename(os.path.normpath(root))}: {'PASS' if not fails else 'FAIL'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
