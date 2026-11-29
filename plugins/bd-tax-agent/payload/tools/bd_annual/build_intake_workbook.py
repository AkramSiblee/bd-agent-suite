#!/usr/bin/env python3
"""Build the Company Intake Workbook (templates/Company_Intake_Workbook.xlsx) and, optionally, fill it from a JSON
intake. The Dashboard tab's formulas mirror the engine (bd_annual/engine.py) for a reviewer opening the file in
Excel; tests/test_bd_annual_dashboard.py recalculates a filled workbook with LibreOffice and fails if the Dashboard
and the engine disagree. When you change a calc rule, change the matching formula here and rerun:

    python tools/bd_annual/build_intake_workbook.py                      # blank template
    python tools/bd_annual/build_intake_workbook.py --fill input/x.json --out input/x.xlsx

The agent itself never reads the Dashboard: it reads the input sheets (intake/excel_reader.py).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.workbook.defined_name import DefinedName  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

from calc_common import ROOT, ay_start, load_csv, load_rates  # noqa: E402
from bd_annual.calc.limits import depreciation_classes  # noqa: E402
from bd_annual.intake import layout as LY  # noqa: E402
from bd_annual.intake.schema import DIVIDEND_FIELDS, SECTORS, categories  # noqa: E402

NAVY = PatternFill("solid", fgColor="1F3864")
INPUT = PatternFill("solid", fgColor="FFF2CC")
CALC = PatternFill("solid", fgColor="E2EFDA")
WHITE_B = Font(bold=True, color="FFFFFF")
BOLD = Font(bold=True)
NUM = "#,##0.00;[Red]-#,##0.00"
TEMPLATE = os.path.join(ROOT, "templates", "Company_Intake_Workbook.xlsx")


def _title(ws, title, note):
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14, color="1F3864")
    ws["A2"] = note
    ws["A2"].font = Font(italic=True, color="595959")


def _header(ws, row, headers, col=1):
    for j, h in enumerate(headers):
        c = ws.cell(row=row, column=col + j, value=h)
        c.fill, c.font = NAVY, WHITE_B
        c.alignment = Alignment(wrap_text=True, vertical="center")


def _name(wb, name, ref):
    wb.defined_names[name] = DefinedName(name, attr_text=ref)


def _q(sheet):
    return "'%s'" % sheet


def _field_sheet(wb, sheet, fields, dv_yesno, dv_cat, dv_sector, title, note):
    ws = wb.create_sheet(sheet)
    _title(ws, title, note)
    _header(ws, 3, ["Field", "Value", "Help"])
    cells = {}
    for i, (key, label, typ, req, help_) in enumerate(fields):
        r = LY.FIRST_FIELD_ROW + i
        ws.cell(row=r, column=1, value=label + (" *" if req else ""))
        v = ws.cell(row=r, column=2)
        v.fill = INPUT
        ws.cell(row=r, column=3, value=help_).font = Font(color="595959")
        if typ == "number":
            v.number_format = NUM
        elif typ == "date":
            v.number_format = "yyyy-mm-dd"
        elif typ == "bool":
            dv_yesno.add(v)
        elif typ == "category":
            dv_cat.add(v)
        elif typ == "sector":
            dv_sector.add(v)
        cells[key] = "%s!$B$%d" % (_q(sheet), r)
        _name(wb, "in_" + key, cells[key])
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 60
    return ws, cells


def _rates_sheet(wb):
    """Expanded lookup tables the Dashboard formulas read: one row per category and assessment year."""
    ws = wb.create_sheet(LY.SH_RATES)
    _title(ws, "Rate tables (generated - do not edit)", "From reference/corporate_rates_by_ay.csv, "
           "depreciation_rates_third_schedule.csv and deduction_limits_by_ay.json. Rebuild the workbook to refresh.")
    _header(ws, 3, ["Key (category|AY)", "Standard rate", "Bank-transfer rate"])
    r = 4
    for row in load_csv("corporate_rates_by_ay.csv"):
        for y in range(ay_start(row["ay_from"]), ay_start(row["ay_to"]) + 1):
            ws.cell(row=r, column=1, value="%s|%d-%02d" % (row["category"], y, (y + 1) % 100))
            ws.cell(row=r, column=2, value=float(row["rate_standard"]))
            ws.cell(row=r, column=3, value=float(row["rate_bank_transfer"]))
            r += 1
    _name(wb, "rt_key", "%s!$A$4:$A$%d" % (_q(LY.SH_RATES), r - 1))
    _name(wb, "rt_std", "%s!$B$4:$B$%d" % (_q(LY.SH_RATES), r - 1))
    _name(wb, "rt_bank", "%s!$C$4:$C$%d" % (_q(LY.SH_RATES), r - 1))
    _header(ws, 3, ["Asset class", "Rate", "Initial rate"], col=5)
    r = 4
    for cls, c in depreciation_classes().items():
        ws.cell(row=r, column=5, value=cls)
        ws.cell(row=r, column=6, value=float(c["rate"]))
        ws.cell(row=r, column=7, value=float(c["initial_rate"]))
        r += 1
    _name(wb, "dep_class", "%s!$E$4:$E$%d" % (_q(LY.SH_RATES), r - 1))
    _name(wb, "dep_rate", "%s!$F$4:$F$%d" % (_q(LY.SH_RATES), r - 1))
    _name(wb, "dep_init", "%s!$G$4:$G$%d" % (_q(LY.SH_RATES), r - 1))
    with open(os.path.join(ROOT, "reference", "deduction_limits_by_ay.json"), encoding="utf-8") as f:
        periods = json.load(f)["periods"]
    keys = ["perquisite_cap_per_employee", "entertainment_pct_of_income", "promotion_pct_of_turnover",
            "overseas_travel_pct_of_turnover", "royalty_pct_of_turnover", "royalty_pct_of_net_profit",
            "non_bank_payment_share_trigger", "non_bank_disallow_pct", "passenger_car_cost_cap", "acc_y1", "acc_y2"]
    _header(ws, 3, ["AY"] + keys, col=9)
    r = 4
    for p in periods:
        acc = p["accelerated_depreciation"]["years"] + [0, 0]
        for y in range(ay_start(p["ay_from"]), ay_start(p["ay_to"]) + 1):
            ws.cell(row=r, column=9, value="%d-%02d" % (y, (y + 1) % 100))
            vals = [p[k] for k in keys[:-2]] + [acc[0], acc[1]]
            for j, v in enumerate(vals):
                ws.cell(row=r, column=10 + j, value=v)
            r += 1
    _name(wb, "lim_ay", "%s!$I$4:$I$%d" % (_q(LY.SH_RATES), r - 1))
    for j, k in enumerate(keys):
        col = get_column_letter(10 + j)
        _name(wb, "lim_" + k, "%s!$%s$4:$%s$%d" % (_q(LY.SH_RATES), col, col, r - 1))
    ws.sheet_state = "hidden"


def _lim(k):
    return "INDEX(lim_%s,MATCH(in_assessment_year,lim_ay,0))" % k


def build(path=TEMPLATE, intake=None):
    wb = Workbook()
    readme = wb.active
    readme.title = LY.SH_README
    lists = wb.create_sheet(LY.SH_LISTS)
    for j, (head, vals) in enumerate([("YesNo", ["Yes", "No"]), ("Category", categories()), ("Sector", SECTORS),
                                      ("AssetClass", list(depreciation_classes())), ("AdjType", ["Add-back", "Deduction"])]):
        lists.cell(row=1, column=j + 1, value=head).font = BOLD
        for i, v in enumerate(vals):
            lists.cell(row=2 + i, column=j + 1, value=v)
        col = get_column_letter(j + 1)
        _name(wb, "list_" + head, "%s!$%s$2:$%s$%d" % (_q(LY.SH_LISTS), col, col, 1 + len(vals)))
    lists.sheet_state = "hidden"

    def dv(name):
        d = DataValidation(type="list", formula1="=list_" + name, allow_blank=True)
        return d

    _rates_sheet(wb)
    sheets = {}
    titles = {LY.SH_COMPANY: ("1. Company", "Who, which year, which rate category. * = required."),
              LY.SH_PL: ("2. Profit and Loss", "From the audited financial statements (BDT)."),
              LY.SH_EXP: ("4. s.55 Expenses", "Enter the expense claimed; the engine applies the s.55 caps. Do not also add these back on sheet 3."),
              LY.SH_CRED: ("7. Credits and Dividends", "Tax already paid, amounts brought forward, and dividends (listed companies).")}
    cells = {}
    for sheet, fields in LY.FIELD_SHEETS:
        yn, ct, sc = dv("YesNo"), dv("Category"), dv("Sector")
        ws, c = _field_sheet(wb, sheet, fields, yn, ct, sc, *titles[sheet])
        for d in (yn, ct, sc):
            ws.add_data_validation(d)
        sheets[sheet] = ws
        cells.update(c)

    # 3. Adjustments
    adj = wb.create_sheet(LY.SH_ADJ, 3)
    _title(adj, "3. Manual adjustments", "Add-backs and deductions not computed by the engine (e.g. donations above the limit, exempt income).")
    _header(adj, LY.TABLE_HEADER_ROW, LY.ADJ_HEADERS)
    d = dv("AdjType")
    adj.add_data_validation(d)
    a0, a1 = LY.TABLE_HEADER_ROW + 1, LY.TABLE_HEADER_ROW + LY.TABLE_ROWS
    for r in range(a0, a1 + 1):
        d.add(adj.cell(row=r, column=1))
        for c in (1, 2, 3):
            adj.cell(row=r, column=c).fill = INPUT
        adj.cell(row=r, column=3).number_format = NUM
    adj.column_dimensions["B"].width = 60
    adj.column_dimensions["C"].width = 20
    _name(wb, "adj_type", "%s!$A$%d:$A$%d" % (_q(LY.SH_ADJ), a0, a1))
    _name(wb, "adj_amt", "%s!$C$%d:$C$%d" % (_q(LY.SH_ADJ), a0, a1))

    # perquisite table on the s.55 sheet
    exp = sheets[LY.SH_EXP]
    pc = LY.PERQ_START_COL
    _header(exp, 3, LY.PERQ_HEADERS, col=pc)
    p0, p1 = 4, 3 + LY.TABLE_ROWS
    for r in range(p0, p1 + 1):
        exp.cell(row=r, column=pc).fill = INPUT
        exp.cell(row=r, column=pc + 1).fill = INPUT
        exp.cell(row=r, column=pc + 1).number_format = NUM
        b = "%s%d" % (get_column_letter(pc + 1), r)
        f = exp.cell(row=r, column=pc + 2, value='=IF(N(%s)>0,MAX(%s-%s,0),0)' % (b, b, _lim("perquisite_cap_per_employee")))
        f.fill, f.number_format = CALC, NUM
    for j, w in enumerate((28, 22, 20)):
        exp.column_dimensions[get_column_letter(pc + j)].width = w
    _name(wb, "perq_excess", "%s!$%s$%d:$%s$%d" % (_q(LY.SH_EXP), get_column_letter(pc + 2), p0, get_column_letter(pc + 2), p1))

    # 5. Fixed assets
    fa = wb.create_sheet(LY.SH_FA, 5)
    _title(fa, "5. Fixed assets (Third Schedule, written-down value)", "One row per asset or pool. Green columns are formulas. "
           "Accelerated year: 1 or 2 for machinery under para 6 (needs Original cost).")
    _header(fa, LY.TABLE_HEADER_ROW, LY.FA_HEADERS)
    dcls, dyn = dv("AssetClass"), dv("YesNo")
    fa.add_data_validation(dcls)
    fa.add_data_validation(dyn)
    f0, f1 = LY.TABLE_HEADER_ROW + 1, LY.TABLE_HEADER_ROW + LY.TABLE_ROWS
    for r in range(f0, f1 + 1):
        for c in range(1, 11):
            fa.cell(row=r, column=c).fill = INPUT
        dcls.add(fa.cell(row=r, column=2))
        for c in (5, 6, 7):
            dyn.add(fa.cell(row=r, column=c))
        R = lambda col: "%s%d" % (col, r)  # noqa: E731
        add = "IF(AND(%s=\"Yes\",N(%s)>%s),%s,N(%s))" % (R("F"), R("D"), _lim("passenger_car_cost_cap"), _lim("passenger_car_cost_cap"), R("D"))
        rate = "IFERROR(INDEX(dep_rate,MATCH(%s,dep_class,0)),0)" % R("B")
        init = "IF(AND(%s=\"Yes\",N(%s)=0,%s<>\"Yes\"),%s*IFERROR(INDEX(dep_init,MATCH(%s,dep_class,0)),0),0)" % (R("E"), R("I"), R("G"), add, R("B"))
        acc = "IF(AND(N(%s)>0,%s<>\"Yes\"),IF(N(%s)>0,N(%s),N(%s))*IF(N(%s)=1,%s,%s),0)" % (
            R("I"), R("G"), R("J"), R("J"), R("D"), R("I"), _lim("acc_y1"), _lim("acc_y2"))
        normal = "IF(OR(%s=\"Yes\",N(%s)>0,%s=\"\"),0,ROUND((N(%s)+%s-%s)*%s,2))" % (R("G"), R("I"), R("B"), R("C"), add, R("L"), R("K"))
        vals = {"K": "=" + rate, "L": "=IF(%s=\"\",0,ROUND(%s,2))" % (R("B"), init),
                "M": "=" + normal, "N": "=IF(%s=\"\",0,ROUND(%s,2))" % (R("B"), acc), "O": "=L%d+M%d+N%d" % (r, r, r)}
        for col, f in vals.items():
            cell = fa["%s%d" % (col, r)]
            cell.value, cell.fill = f, CALC
            cell.number_format = "0.0%" if col == "K" else NUM
        for col in "CDHJ":
            fa["%s%d" % (col, r)].number_format = NUM
    for j, w in enumerate([34, 26, 16, 16, 11, 11, 11, 16, 11, 16, 9, 14, 14, 14, 16]):
        fa.column_dimensions[get_column_letter(j + 1)].width = w
    _name(wb, "fa_class", "%s!$B$%d:$B$%d" % (_q(LY.SH_FA), f0, f1))
    _name(wb, "fa_allow", "%s!$O$%d:$O$%d" % (_q(LY.SH_FA), f0, f1))

    # 6. Losses
    ls = wb.create_sheet(LY.SH_LOSS, 6)
    _title(ls, "6. Business losses brought forward (s.70, 6 years)", "Oldest first. Only losses from normal-rate business "
           "(not exempt, reduced-rate or final-tax sources).")
    _header(ls, LY.TABLE_HEADER_ROW, LY.LOSS_HEADERS)
    l0, l1 = LY.TABLE_HEADER_ROW + 1, LY.TABLE_HEADER_ROW + LY.TABLE_ROWS
    for r in range(l0, l1 + 1):
        ls.cell(row=r, column=1).fill = INPUT
        ls.cell(row=r, column=2).fill = INPUT
        ls.cell(row=r, column=2).number_format = NUM
        ls["C%d" % r] = '=IF(A%d="","",VALUE(LEFT(A%d,4)))' % (r, r)
        ls["D%d" % r] = '=IF(A%d="","",IF(VALUE(LEFT(in_assessment_year,4))>C%d+6,"Yes","No"))' % (r, r)
        prev = "0" if r == l0 else "SUM($E$%d:E%d)" % (l0, r - 1)
        ls["E%d" % r] = '=IF(OR(A%d="",D%d="Yes"),0,MIN(N(B%d),MAX(MAX(d_income_before_losses,0)-%s,0)))' % (r, r, r, prev)
        ls["F%d" % r] = '=IF(OR(A%d="",D%d="Yes"),0,N(B%d)-E%d)' % (r, r, r, r)
        for c in "CDEF":
            ls["%s%d" % (c, r)].fill = CALC
        for c in "BEF":
            ls["%s%d" % (c, r)].number_format = NUM
    for j, w in enumerate([24, 22, 14, 12, 20, 20]):
        ls.column_dimensions[get_column_letter(j + 1)].width = w
    _name(wb, "loss_used", "%s!$E$%d:$E$%d" % (_q(LY.SH_LOSS), l0, l1))

    _dashboard(wb)
    _readme(readme)
    order = [LY.SH_README, LY.SH_DASH, LY.SH_COMPANY, LY.SH_PL, LY.SH_ADJ, LY.SH_EXP, LY.SH_FA, LY.SH_LOSS, LY.SH_CRED,
             LY.SH_RATES, LY.SH_LISTS]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    if intake:
        fill(wb, intake)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


DASH_ROWS = [
    # (name, label, formula) - formulas mirror bd_annual/engine.py step by step
    ("d_accounting_profit", "Accounting profit", "=N(in_accounting_profit)"),
    ("d_add_backs", "Manual add-backs", '=SUMIF(adj_type,"Add-back",adj_amt)'),
    ("d_deductions", "Manual deductions", '=SUMIF(adj_type,"Deduction",adj_amt)'),
    ("d_has_fa", "Fixed-asset schedule entered (1 = yes)", '=IF(COUNTA(fa_class)>0,1,0)'),
    ("d_book_dep", "Accounting depreciation added back", "=IF(d_has_fa=1,N(in_accounting_depreciation),0)"),
    ("d_tax_dep", "Tax depreciation (Third Schedule)", "=SUM(fa_allow)"),
    ("d_profit", "Profit after adjustments and depreciation", "=ROUND(d_accounting_profit+d_add_backs-d_deductions+d_book_dep-d_tax_dep,2)"),
    ("d_ent", "s.55 entertainment disallowed",
     "=IF(N(in_entertainment)>0,ROUND(MAX(N(in_entertainment)-MAX(d_profit+N(in_entertainment),0)*%s,0),2),0)" % _lim("entertainment_pct_of_income")),
    ("d_promo", "s.55 promotion disallowed",
     "=IF(N(in_promotion)>0,ROUND(MAX(N(in_promotion)-N(in_turnover)*%s,0),2),0)" % _lim("promotion_pct_of_turnover")),
    ("d_travel", "s.55 overseas travel disallowed",
     "=IF(N(in_overseas_travel)>0,ROUND(MAX(N(in_overseas_travel)-N(in_turnover)*%s,0),2),0)" % _lim("overseas_travel_pct_of_turnover")),
    ("d_royalty", "s.55 royalty / technical fees disallowed",
     "=IF(N(in_royalty_technical_fees)>0,ROUND(MAX(N(in_royalty_technical_fees)-MIN(N(in_turnover)*%s,MAX(d_profit+N(in_royalty_technical_fees),0)*%s),0),2),0)"
     % (_lim("royalty_pct_of_turnover"), _lim("royalty_pct_of_net_profit"))),
    ("d_perq", "s.55 perquisites above the cap", "=ROUND(SUM(perq_excess),2)"),
    ("d_nonbank", "s.55 non-bank payments disallowed",
     "=IF(N(in_payments_total_excl_salary_rent_raw_materials)>0,IF(N(in_payments_non_bank)/N(in_payments_total_excl_salary_rent_raw_materials)>%s,ROUND(N(in_payments_non_bank)*%s,2),0),0)"
     % (_lim("non_bank_payment_share_trigger"), _lim("non_bank_disallow_pct"))),
    ("d_s55", "Total s.55 disallowed", "=d_ent+d_promo+d_travel+d_royalty+d_perq+d_nonbank"),
    ("d_income_before_losses", "Income before loss set-off", "=ROUND(d_profit+d_s55,2)"),
    ("d_losses", "Brought-forward losses set off (s.70)", "=ROUND(SUM(loss_used),2)"),
    ("d_taxable", "Taxable income", "=ROUND(d_income_before_losses-d_losses,2)"),
    ("d_rate", "Company rate applied",
     '=IF(in_bank_transfer_compliant="Yes",INDEX(rt_bank,MATCH(in_category&"|"&in_assessment_year,rt_key,0)),'
     'INDEX(rt_std,MATCH(in_category&"|"&in_assessment_year,rt_key,0)))'),
    ("d_normal", "Tax at the company rate", "=ROUND(MAX(d_taxable,0)*d_rate,2)"),
    ("d_sector", "Turnover-tax sector",
     '=IF(in_turnover_sector<>"",in_turnover_sector,IF(in_category="tobacco","tobacco",IF(LEFT(in_category,15)="mobile_operator","mobile_operator","other")))'),
    ("d_tt_rate", "Turnover-tax rate (s.163(6))",
     '=IF(OR(d_sector="commission",d_sector="delivery_order",d_sector="money_exchange",d_sector="gold_jewellery",d_sector="govt_essentials"),0,'
     'IF(d_sector="tobacco",0.03,IF(d_sector="beverage",0.025,IF(OR(d_sector="mobile_operator",d_sector="nttn"),0.015,'
     'IF(N(in_turnover)<=20000000,0,IF(in_first_three_years_manufacturing="Yes",0.002,IF(N(in_turnover)<=40000000,0.005,0.01)))))))'),
    ("d_tt", "Turnover tax", "=ROUND(MAX(N(in_turnover),0)*d_tt_rate,2)"),
    ("d_liability", "Higher of the two", "=MAX(d_normal,d_tt)"),
    ("d_tt_bf_used", "Excess turnover tax b/f used", "=ROUND(MIN(N(in_turnover_tax_bf),MAX(d_normal-d_tt,0)),2)"),
    ("d_income_tax", "Income tax", "=ROUND(d_liability-d_tt_bf_used,2)"),
    ("d_surcharge", "Tobacco surcharge 2.5%", '=IF(in_category="tobacco",ROUND(MAX(d_taxable,0)*0.025,2),0)'),
    ("d_listed", "Listed company tested for ss.22-23 (1 = yes)",
     '=IF(AND(OR(in_category="listed_ge10pct_float",in_category="listed_lt10pct_float"),VALUE(LEFT(in_assessment_year,4))>=2026,'
     'N(in_post_tax_profit)+N(in_cash_dividend)+N(in_stock_dividend)>0),1,0)'),
    ("d_s22", "s.22 retained-earnings tax",
     "=IF(d_listed=1,IF(N(in_cash_dividend)<0.3*MAX(N(in_post_tax_profit),0),ROUND(0.1*(0.3*MAX(N(in_post_tax_profit),0)-N(in_cash_dividend)),2),0),0)"),
    ("d_s23", "s.23 stock-dividend tax",
     "=IF(d_listed=1,IF(AND(N(in_stock_dividend)>0,N(in_stock_dividend)>N(in_cash_dividend)),ROUND(0.1*N(in_stock_dividend),2),0),0)"),
    ("d_total_tax", "Total tax", "=ROUND(d_income_tax+d_surcharge+d_s22+d_s23,2)"),
    ("d_credits", "Credits: source tax + advance tax", "=ROUND(N(in_source_tax_credit)+N(in_advance_tax_paid),2)"),
    ("d_due", "Return due date (s.170(2))",
     '=IF(N(in_income_year_end)>0,DATE(YEAR(in_income_year_end),MONTH(in_income_year_end)+9,15),"")'),
    ("d_filing_adj", "Filing-window rebate (-) / charge (+)",
     '=IF(OR(N(in_filing_date)=0,N(in_income_year_end)=0),0,IF(in_filing_date<=EDATE(d_due,-2),'
     '-ROUND(MIN(d_income_tax*%(e_pct)s,%(e_cap)s),2),IF(in_filing_date>d_due,ROUND(MAX(d_income_tax*%(l_pct)s,%(l_min)s),2),0)))'),
    ("d_balance", "Balance payable", "=MAX(ROUND(d_total_tax+d_filing_adj-d_credits,2),0)"),
    ("d_refund", "Refund or carry-forward", "=MAX(ROUND(d_credits-d_total_tax-d_filing_adj,2),0)"),
]
_FW = load_rates()["filing_windows_individual"]["non_individual"]
DASH_ROWS = [(n, l, f % {"e_pct": _FW["early_2_months_before"]["pct"], "e_cap": _FW["early_2_months_before"]["cap"],
                         "l_pct": _FW["after_due_date_within_tax_year"]["pct"], "l_min": _FW["after_due_date_within_tax_year"]["min"]})
             if n == "d_filing_adj" else (n, l, f) for n, l, f in DASH_ROWS]
# engine result key for each Dashboard row the test compares
DASH_TO_ENGINE = {"d_add_backs": "add_backs", "d_deductions": "deductions", "d_book_dep": "accounting_depreciation",
                  "d_tax_dep": "tax_depreciation", "d_s55": "s55_disallowed", "d_income_before_losses": "income_before_losses",
                  "d_losses": "losses_set_off", "d_taxable": "taxable_income", "d_rate": "rate", "d_normal": "normal_tax",
                  "d_tt_rate": "turnover_rate", "d_tt": "turnover_tax", "d_liability": "liability",
                  "d_tt_bf_used": "turnover_tax_bf_used", "d_income_tax": "income_tax", "d_surcharge": "tobacco_surcharge",
                  "d_s22": "retained_earnings_tax", "d_s23": "stock_dividend_tax", "d_total_tax": "total_tax",
                  "d_credits": "credits", "d_filing_adj": "filing_adjustment", "d_balance": "balance_payable",
                  "d_refund": "refund_or_carry_forward"}


def _dashboard(wb):
    ws = wb.create_sheet(LY.SH_DASH)
    _title(ws, "Dashboard - annual company tax position (formulas)", "Reviewer view only: the agent computes from the input sheets. "
           "Figures follow the engine; the flags and [verify] conventions are in the agent's report.")
    _header(ws, 3, ["Step", "BDT"])
    for i, (name, label, f) in enumerate(DASH_ROWS):
        r = 4 + i
        ws.cell(row=r, column=1, value=label)
        c = ws.cell(row=r, column=2, value=f)
        c.fill = CALC
        c.number_format = "yyyy-mm-dd" if name == "d_due" else "0.0%" if name in ("d_rate", "d_tt_rate") else ("0" if name in ("d_has_fa", "d_listed", "d_sector") else NUM)
        if name in ("d_taxable", "d_total_tax", "d_balance"):
            ws.cell(row=r, column=1).font = BOLD
            c.font = BOLD
        _name(wb, name, "%s!$B$%d" % (_q(LY.SH_DASH), r))
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 22


def _readme(ws):
    _title(ws, "Company Intake Workbook - Bangladesh annual company income tax", "BD Tax Agent. Fill the yellow cells; green cells are formulas.")
    lines = [
        "How to use",
        "1. Fill sheets 1-7 (yellow cells). Fields marked * are required. Leave a cell blank if the client did not give the figure.",
        "2. Save the file in the agent's input/ folder and ask: \"Compute the annual company tax for input/<file>.xlsx\".",
        "3. The agent validates the intake, names anything missing, then writes Calculation_Results.xlsx, figures_for_recommendations.md "
        "and, after the recommendations, the Word report in output/<file name>/.",
        "",
        "Years: the assessment (tax) year is the year after the income year: income year 2025-26 = assessment year 2026-27.",
        "Rates: Finance Act 2026 Schedule 2 (company rates), ITA 2023 s.163(6) and SRO 324/2026 (turnover tax), Third Schedule "
        "(depreciation), s.55 (inadmissible expenses), s.70 (losses). Items tagged [verify] in the report are conventions to confirm.",
        "Dashboard: shows the computation with live formulas so a reviewer can follow it. The agent never reads it.",
        "Draft for review by a qualified professional (chartered accountant / tax lawyer).",
    ]
    for i, t in enumerate(lines):
        ws.cell(row=4 + i, column=1, value=t).font = BOLD if i == 0 else Font()
    ws.column_dimensions["A"].width = 140


def fill(wb, intake):
    """Write a JSON intake into the input cells (used for fixtures and for converting a JSON intake)."""
    for sheet, fields in LY.FIELD_SHEETS:
        ws = wb[sheet]
        src = intake.get("expenses", {}) if sheet == LY.SH_EXP else intake
        div_keys = {f[0] for f in DIVIDEND_FIELDS}
        for i, (key, _l, typ, _r, _h) in enumerate(fields):
            v = (intake.get("dividends") or {}).get(key) if key in div_keys else src.get(key)
            if v is None:
                continue
            if typ == "bool":
                v = "Yes" if v else "No"
            elif typ == "date":
                from datetime import date
                v = date.fromisoformat(str(v)[:10])
            ws.cell(row=LY.FIRST_FIELD_ROW + i, column=2, value=v)
    adj = wb[LY.SH_ADJ]
    r = LY.TABLE_HEADER_ROW + 1
    for kind, blk in (("Add-back", "add_backs"), ("Deduction", "deductions")):
        for x in intake.get(blk, []):
            adj.cell(row=r, column=1, value=kind)
            adj.cell(row=r, column=2, value=x.get("label", ""))
            adj.cell(row=r, column=3, value=x["amount"])
            r += 1
    exp = wb[LY.SH_EXP]
    for i, p in enumerate((intake.get("expenses") or {}).get("perquisites_by_employee", [])):
        exp.cell(row=4 + i, column=LY.PERQ_START_COL, value="Employee %d" % (i + 1))
        exp.cell(row=4 + i, column=LY.PERQ_START_COL + 1, value=p)
    fa = wb[LY.SH_FA]
    for i, a in enumerate(intake.get("fixed_assets", [])):
        r = LY.TABLE_HEADER_ROW + 1 + i
        vals = [a.get("description"), a.get("asset_class"), a.get("opening_wdv"), a.get("additions"),
                "Yes" if a.get("first_year") else None, "Yes" if a.get("passenger_car") else None,
                "Yes" if a.get("disposed") else None, a.get("disposal_proceeds"), a.get("accelerated_year"), a.get("cost")]
        for j, v in enumerate(vals):
            if v is not None:
                fa.cell(row=r, column=j + 1, value=v)
    ls = wb[LY.SH_LOSS]
    for i, l in enumerate(sorted(intake.get("losses_brought_forward", []), key=lambda x: x["assessment_year"])):
        ls.cell(row=LY.TABLE_HEADER_ROW + 1 + i, column=1, value=l["assessment_year"])
        ls.cell(row=LY.TABLE_HEADER_ROW + 1 + i, column=2, value=l["amount"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fill", help="JSON intake to write into the workbook")
    ap.add_argument("--out", default=TEMPLATE)
    a = ap.parse_args()
    intake = json.load(open(a.fill, encoding="utf-8")) if a.fill else None
    print("Workbook written: %s" % build(a.out, intake))


if __name__ == "__main__":
    main()
