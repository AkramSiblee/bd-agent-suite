"""Calculation_Results.xlsx: Summary, Depreciation, s.55, Losses, Advance tax and Flags sheets (numbers stay numeric)."""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .narrative import COMPUTATION_KEYS, LABELS

NAVY = PatternFill("solid", fgColor="1F3864")
TOTAL = PatternFill("solid", fgColor="D9E1F2")
NUM = "#,##0.00;[Red]-#,##0.00"
BOLD_ROWS = {"taxable_income", "total_tax", "balance_payable"}


def _sheet(wb, title, headers, rows, widths, num_cols=(), pct_cols=()):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.fill, c.font = NAVY, Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(wrap_text=True)
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.column in num_cols:
                c.number_format = NUM
            elif c.column in pct_cols:
                c.number_format = "0.0%"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w
    ws.freeze_panes = "A2"
    return ws


def write_excel(res, out):
    wb = Workbook()
    wb.remove(wb.active)
    ws = _sheet(wb, "Summary", ["Item", "BDT"], [], [52, 20], num_cols=(2,))
    ws.append(["Company", res["company_name"]])
    ws.append(["Assessment year (income year)", "%s (%s)" % (res["assessment_year"], res["income_year"])])
    ws.append(["Rate category / rate", "%s / %.1f%% %s" % (res["category"], res["rate"] * 100, res["rate_tag"])])
    ws.append(["Turnover-tax rate", res.get("turnover_rate", 0)])
    ws.cell(row=ws.max_row, column=2).number_format = "0.0%"
    if res.get("due_date"):
        ws.append(["Return due date", res["due_date"]])
    ws.append([])
    for k in COMPUTATION_KEYS:
        ws.append([LABELS[k], res.get(k, 0.0)])
        ws.cell(row=ws.max_row, column=2).number_format = NUM
        if k in BOLD_ROWS:
            for c in ws[ws.max_row]:
                c.font, c.fill = Font(bold=True), TOTAL
    ws.append([])
    for k in ("turnover", "turnover_tax_cf", "losses_carried_forward", "potential_bank_transfer_saving", "advance_tax_next_year"):
        ws.append([LABELS[k], res.get(k, 0.0)])
        ws.cell(row=ws.max_row, column=2).number_format = NUM
    _sheet(wb, "Depreciation", ["Asset", "Class", "Rate", "Opening WDV", "Additions", "Cost not depreciable", "Initial",
                                "Normal", "Accelerated", "Allowance", "Closing WDV", "Tag"],
           [[r["description"], r["asset_class"], r["rate"], r["opening_wdv"], r["additions"], r["cost_disallowed"], r["initial"],
             r["normal"], r["accelerated"], r["allowance"], r["closing_wdv"], r["tag"]] for r in res.get("depreciation_schedule", [])],
           [30, 26, 8, 16, 16, 16, 14, 14, 14, 16, 16, 9], num_cols=range(4, 12), pct_cols=(3,))
    _sheet(wb, "s.55", ["Item", "Claimed", "Allowed", "Disallowed", "Rule"],
           [[r["label"], r["claimed"], r["allowed"], r["disallowed"], r["rule"]] for r in res.get("disallowance_items", [])],
           [40, 16, 16, 16, 90], num_cols=(2, 3, 4))
    _sheet(wb, "Losses", ["Loss of AY", "Brought forward", "Expired", "Last year of use", "Used", "Carried forward"],
           [[r["assessment_year"], r["brought_forward"], "Yes" if r["expired"] else "No", r["last_year_of_use"], r["used"],
             r["carried_forward"]] for r in res.get("loss_schedule", [])], [14, 18, 10, 16, 18, 18], num_cols=(2, 5, 6))
    plan = res.get("advance_tax_plan") or {}
    _sheet(wb, "Advance tax", ["Due date", "Instalment (BDT)"], [[i["due"], i["amount"]] for i in plan.get("instalments", [])],
           [16, 20], num_cols=(2,))
    _sheet(wb, "Flags", ["Flag"], [[x] for x in res["flags"]], [160])
    path = os.path.join(out, "Calculation_Results.xlsx")
    wb.save(path)
    return path
