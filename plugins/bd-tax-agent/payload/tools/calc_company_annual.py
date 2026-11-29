#!/usr/bin/env python3
"""CLI: python tools/calc_company_annual.py input/<file>.xlsx|.json [--out DIR] [--recommendations FILE.md]

Intake: the Company Intake Workbook (templates/Company_Intake_Workbook.xlsx) or a JSON intake
(templates/company_intake_example.json, company_intake_full_example.json). Outputs in output/<file name>/:
calculation_results.json, Calculation_Results.xlsx, figures_for_recommendations.md and, with --recommendations,
Tax_Planning_Report.docx. Exit codes: 0 ok, 1 intake problem, 2 number-check rejected a figure in the recommendations.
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bd_annual.engine import IntakeError, compute  # noqa: E402
from bd_annual.reporting.docx_report import build_report as _build_report  # noqa: E402
from bd_annual.reporting.excel_report import write_excel  # noqa: E402
from bd_annual.reporting.narrative import (FIG_KEYS, LABELS, allowed_numbers, check_recommendations,  # noqa: E402,F401
                                           figures_markdown, fmt)


def load_intake(path):
    if path.lower().endswith((".xlsx", ".xlsm")):
        from bd_annual.intake.excel_reader import read_workbook
        return read_workbook(path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_outputs(res, out):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "calculation_results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "figures_for_recommendations.md"), "w", encoding="utf-8") as f:
        f.write(figures_markdown(res))
    write_excel(res, out)


def build_report(res, rec_text, out):
    return _build_report(res, rec_text, out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("intake")
    ap.add_argument("--out")
    ap.add_argument("--recommendations")
    a = ap.parse_args()
    try:
        intake = load_intake(a.intake)
        res = compute(intake)
    except IntakeError as e:
        print("INTAKE ERROR: %s" % e)
        return 1
    out = a.out or os.path.join("output", os.path.splitext(os.path.basename(a.intake))[0])
    write_outputs(res, out)
    print("Results written to %s (total tax BDT %s, balance payable BDT %s)" % (out, fmt(res["total_tax"]), fmt(res["balance_payable"])))
    if a.recommendations:
        with open(a.recommendations, encoding="utf-8") as f:
            text = f.read()
        bad = check_recommendations(text, res)
        if bad:
            print("NUMBER CHECK FAILED: figures not found in the engine results: " + ", ".join(bad))
            return 2
        print("Report written: %s" % build_report(res, text, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
