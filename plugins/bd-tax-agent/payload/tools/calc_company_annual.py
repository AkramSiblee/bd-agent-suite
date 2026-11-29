#!/usr/bin/env python3
"""CLI: python tools/calc_company_annual.py input/<file>.json [--out DIR] [--recommendations FILE.md]
Exit codes: 0 ok, 1 intake problem, 2 number-check rejected a figure in the recommendations."""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bd_annual.engine import IntakeError, compute  # noqa: E402

FIG_KEYS = ["turnover", "accounting_profit", "add_backs", "deductions", "taxable_income", "normal_tax",
            "turnover_tax", "liability", "excess_turnover_tax_carried_forward", "credits", "filing_adjustment",
            "balance_payable", "refund_or_carry_forward", "bank_transfer_saving_vs_standard",
            "potential_bank_transfer_saving"]


def fmt(x):
    return format(x, ",.2f")


def write_outputs(res, out):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "calculation_results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    lines = ["# Figures allowed in recommendations (BDT)", "",
             "Company: %s | Assessment year %s (income year %s) | Rate %.1f%% %s" % (
                 res["company_name"], res["assessment_year"], res["income_year"], res["rate"] * 100, res["rate_tag"]), ""]
    for k in FIG_KEYS:
        lines.append("- %s: %s" % (k, fmt(res.get(k, 0.0))))
    if res.get("due_date"):
        lines += ["", "Return due date: %s" % res["due_date"]]
    lines += ["", "Flags:"] + ["- " + x for x in res["flags"]]
    with open(os.path.join(out, "figures_for_recommendations.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    ws.append(["Item", "Value (BDT)"])
    for k in FIG_KEYS:
        ws.append([k, res.get(k, 0.0)])
    ws.append(["rate", res["rate"]])
    ws2 = wb.create_sheet("Flags")
    for x in res["flags"]:
        ws2.append([x])
    wb.save(os.path.join(out, "Calculation_Results.xlsx"))


def allowed_numbers(res):
    vals = {round(res.get(k, 0.0), 2) for k in FIG_KEYS} | {round(abs(res.get(k, 0.0)), 2) for k in FIG_KEYS}
    vals |= {round(res["rate"] * 100, 1)}
    return vals


def check_recommendations(text, res):
    ok = allowed_numbers(res)
    bad = []
    for m in re.finditer(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{4,}(?:\.\d+)?)(?![\w])", text):
        v = float(m.group(1).replace(",", ""))
        if round(v, 2) not in ok and not (2000 <= v <= 2100):
            bad.append(m.group(1))
    return bad


LABELS = {"turnover": "Gross receipts (turnover)", "accounting_profit": "Accounting profit", "add_backs": "Add-backs",
          "deductions": "Deductions", "taxable_income": "Taxable income", "normal_tax": "Tax at the company rate",
          "turnover_tax": "Turnover tax (s.163)", "liability": "Tax liability (higher of the two)",
          "excess_turnover_tax_carried_forward": "Excess turnover tax (set-off / carry-forward)",
          "credits": "Credits: tax deducted at source + advance tax", "filing_adjustment": "Filing-window rebate (-) / charge (+)",
          "balance_payable": "Balance payable", "refund_or_carry_forward": "Refund or carry-forward",
          "bank_transfer_saving_vs_standard": "Bank-transfer rate saving (applied)",
          "potential_bank_transfer_saving": "Bank-transfer rate saving (if the test were met)"}


def _rich(par, text):
    """Add text to a docx paragraph, turning **bold** markup into bold runs."""
    for k, part in enumerate(re.split(r"\*\*", text)):
        if part:
            par.add_run(part).bold = (k % 2 == 1)


def build_report(res, rec_text, out):
    from docx import Document
    d = Document()
    d.add_heading("Company Income Tax Planning Report", 0)
    d.add_paragraph("%s - assessment year %s (income year %s). Draft for review by a qualified professional "
                    "(chartered accountant / tax lawyer)." % (res["company_name"], res["assessment_year"], res["income_year"]))
    if res.get("due_date"):
        d.add_paragraph("Return due date: %s. Company rate applied: %.1f%% %s." % (res["due_date"], res["rate"] * 100, res["rate_tag"]))
    d.add_heading("Computation", 1)
    t = d.add_table(rows=1, cols=2)
    try:
        t.style = "Light Grid Accent 1"
    except Exception:  # noqa: BLE001
        pass
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Item", "BDT"
    for k in FIG_KEYS:
        r = t.add_row().cells
        r[0].text, r[1].text = LABELS.get(k, k.replace("_", " ")), fmt(res.get(k, 0.0))
    d.add_heading("Recommendations", 1)
    for para in rec_text.strip().splitlines():
        if para.strip():
            _rich(d.add_paragraph(), para.strip())
    d.add_heading("Flags", 1)
    for x in res["flags"]:
        _rich(d.add_paragraph(style="List Bullet"), x)
    d.add_heading("Limitations", 1)
    d.add_paragraph("Company rates and turnover-tax rates are taken from the Finance Act 2026 gazette (Schedule 2) and "
                    "SRO 324/2026, applied per the NBR Income Tax Paripatra 2026-27 [V]. Figures depend on the intake as "
                    "supplied (accounting profit, add-backs, deductions, credits). Not modelled: tax depreciation "
                    "computation, loss carry-forward, transfer-pricing adjustments, retained-earnings / stock-dividend tax, "
                    "the 2.5% tobacco surcharge. Rates can change by SRO during the year – check the latest NBR "
                    "notifications before filing.")
    d.save(os.path.join(out, "Tax_Planning_Report.docx"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("intake")
    ap.add_argument("--out")
    ap.add_argument("--recommendations")
    a = ap.parse_args()
    try:
        with open(a.intake, encoding="utf-8") as f:
            intake = json.load(f)
        res = compute(intake)
    except IntakeError as e:
        print("INTAKE ERROR: %s" % e)
        return 1
    out = a.out or os.path.join("output", os.path.splitext(os.path.basename(a.intake))[0])
    write_outputs(res, out)
    print("Results written to %s (liability BDT %s, balance payable BDT %s)" % (out, fmt(res["liability"]), fmt(res["balance_payable"])))
    if a.recommendations:
        text = open(a.recommendations, encoding="utf-8").read()
        bad = check_recommendations(text, res)
        if bad:
            print("NUMBER CHECK FAILED: figures not found in the engine results: " + ", ".join(bad))
            return 2
        build_report(res, text, out)
        print("Report written: %s" % os.path.join(out, "Tax_Planning_Report.docx"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
