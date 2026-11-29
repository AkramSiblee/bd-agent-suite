#!/usr/bin/env python3
"""Run the engine scenario package.  python tests/bd_annual/scenario_package/run_package.py [--index]

1_core_scenarios   each <name>.json intake is computed and compared with <name>.expected.json (figures checked by hand
                   when the scenario was added - see README.md); a difference means the engine changed.
2_category_sweep   generated: every category and assessment year in reference/corporate_rates_by_ay.csv, with and
                   without the bank-transfer test; the applied rate must equal the table.
3_data_defect_tests  each case must be refused with an IntakeError containing the stated text.
--index writes Package_Index.xlsx (one row per case with its result) for a reviewer.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from calc_common import ay_start, load_csv  # noqa: E402
from bd_annual.engine import IntakeError, compute  # noqa: E402


def run_core():
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "1_core_scenarios", "*.json"))):
        if f.endswith(".expected.json"):
            continue
        name = os.path.basename(f)[:-5]
        res = compute(json.load(open(f, encoding="utf-8")))
        exp = json.load(open(f[:-5] + ".expected.json", encoding="utf-8"))
        diffs = ["%s: expected %s got %s" % (k, v, res.get(k)) for k, v in exp.items() if abs((res.get(k) or 0) - v) > 0.005]
        out.append(("core", name, not diffs, "; ".join(diffs) or "total tax %s" % format(res["total_tax"], ",.2f")))
    return out


def run_sweep():
    out = []
    for row in load_csv("corporate_rates_by_ay.csv"):
        for y in range(ay_start(row["ay_from"]), ay_start(row["ay_to"]) + 1):
            ay = "%d-%02d" % (y, (y + 1) % 100)
            for bank in (False, True):
                intake = {"company_name": "Sweep", "assessment_year": ay, "category": row["category"], "turnover": 10_000_000,
                          "accounting_profit": 10_000_000, "bank_transfer_compliant": bank}
                want = float(row["rate_bank_transfer"] if bank else row["rate_standard"])
                res = compute(intake)
                ok = abs(res["rate"] - want) < 1e-9 and abs(res["normal_tax"] - 10_000_000 * want) < 0.01
                out.append(("sweep", "%s %s bank=%s" % (row["category"], ay, bank), ok, "rate %s" % res["rate"]))
    return out


def run_defects():
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "3_data_defect_tests", "*.json"))):
        case = json.load(open(f, encoding="utf-8"))
        name = os.path.basename(f)[:-5]
        try:
            compute(case["intake"])
            out.append(("defect", name, False, "accepted - should have been refused"))
        except IntakeError as e:
            ok = case["error_contains"] in str(e)
            out.append(("defect", name, ok, str(e)[:160]))
    return out


def run_all():
    return run_core() + run_sweep() + run_defects()


def write_index(results):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Index"
    ws.append(["Group", "Case", "Pass", "Detail"])
    for r in results:
        ws.append([r[0], r[1], "PASS" if r[2] else "FAIL", r[3]])
    for col, w in zip("ABCD", (10, 48, 8, 120)):
        ws.column_dimensions[col].width = w
    p = os.path.join(HERE, "Package_Index.xlsx")
    wb.save(p)
    return p


def main():
    results = run_all()
    for g, n, ok, d in results:
        if not ok:
            print("FAIL %s %s: %s" % (g, n, d))
    print("%d cases, %d failed" % (len(results), sum(1 for r in results if not r[2])))
    if "--index" in sys.argv:
        print("Index: %s" % write_index(results))
    return 0 if all(r[2] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
