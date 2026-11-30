"""Plan module (3): publish an APPROVED plan as the budget the next Review cycle compares against.

Reads <engagement>/_handoff/projection.json and the pack's "budget_map", and writes
<engagement>/_handoff/budget.json: monthly rows in the standard 05_Budget_Forecast schema
(Entity Code, Fiscal Year, Period, Account Code, Account Name, Account Type, Budgeted Amount, Currency, Version),
one per Review category, plus who approved it and when.

The Review module finds it automatically (brlib.find_plan_budget) when the client's input file has no budget tab.
Approval is required: this is the 👤 checkpoint that turns a plan into "the budget".

    python scripts/plan/export_budget.py <engagement_root> --approved-by "Name, role" [--approved-on 2026-01-15]
                                         [--scenario Base] [--version "Original Budget"]
Exit 0 = written; 1 = refused (a FAIL in the plan's checks); 2 = bad input.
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
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402

MODULE = "Plan"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--approved-by", required=True)
    ap.add_argument("--approved-on", default=str(dt.date.today()))
    ap.add_argument("--scenario", default="Base")
    ap.add_argument("--version", default="Original Budget")
    a = ap.parse_args(argv)
    if not a.approved_by.strip():
        print(f"[{MODULE}] Refused: a named approver is required")
        return 2
    pj = json.load(open(os.path.join(a.root, "_handoff", "projection.json"), encoding="utf-8"))
    fails = [c for c in pj["checks"] if c["result"] == "FAIL"]
    if fails:
        print(f"[{MODULE}] Refused: the plan has FAIL checks ({fails[0]['check']}); fix and re-run the engine first")
        return 1
    pack = json.load(open(os.path.join(ROOT, "packs", pj["pack"].split(" v")[0], "pack.json"), encoding="utf-8"))
    bmap = {k: v for k, v in pack.get("budget_map", {}).items() if not k.startswith("_")}
    if not bmap:
        print(f"[{MODULE}] Pack {pack['id']} has no budget_map; cannot publish a budget")
        return 2
    mon = pj["scenarios"][a.scenario]["monthly"]
    version = f"{a.version} (Plan {pj['engagement']}, {a.scenario})"
    rows = []
    for t, p in enumerate(pj["periods"], start=1):
        for acct_type, spec in bmap.items():
            amt = sum(mon[line][t] for line in spec["lines"])
            rows.append({"Entity Code": pj["entity_code"], "Fiscal Year": f"FY{p[:4]}", "Period": p,
                         "Account Code": spec["code"], "Account Name": spec["name"], "Account Type": acct_type,
                         "Budgeted Amount": round(amt, 2), "Currency": pj["currency"], "Version": version})
    out = {"module": MODULE, "version": "1.0", "engagement": pj["engagement"], "scenario": a.scenario,
           "fofi_type": pj["fofi_type"], "approved": True, "approved_by": a.approved_by, "approved_on": a.approved_on,
           "periods": pj["periods"], "currency": pj["currency"], "entity_code": pj["entity_code"],
           "budget_version": version, "account_types": list(bmap), "rows": rows,
           "source": f"projection.json ({pj['workbook']})"}
    path = os.path.join(a.root, "_handoff", "budget.json")
    brlib.safe_save(lambda p: json.dump(out, open(p, "w", encoding="utf-8"), indent=1), path)
    brlib.append_manifest(a.root, {"module": MODULE, "version": "1.0", "step": "export_budget",
                                   "inputs": ["_handoff/projection.json"], "outputs": ["_handoff/budget.json"],
                                   "result": f"APPROVED by {a.approved_by} on {a.approved_on}", "type": "👤 User + ⚙ Script"})
    tot = {t: sum(r["Budgeted Amount"] for r in rows if r["Account Type"] == t) for t in bmap}
    print(f"[{MODULE}] Budget published: {path}")
    print(f"[{MODULE}] {version}; {pj['periods'][0]}..{pj['periods'][-1]}; approved by {a.approved_by} on {a.approved_on}")
    print(f"[{MODULE}] Totals ({pj['currency']}): " + "; ".join(f"{t} {v:,.0f}" for t, v in tot.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
