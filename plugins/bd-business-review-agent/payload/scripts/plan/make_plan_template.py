"""Plan module (3): write a blank Plan input workbook for an industry pack.

The firm (or the Plan module, from a client conversation and the Review history) fills it in; the projection
engine then reads it. One row per driver is pre-filled with blank Value / Source / Citation cells.

    python scripts/plan/make_plan_template.py --pack retail-ecommerce --out <file.xlsx>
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
import sys

import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from projection_engine import CORE_DRIVERS  # noqa: E402

SETUP_KEYS = [
    ("engagement_id", "e.g. 2027-Plan"), ("client_name", ""), ("plan_title", ""), ("pack", None),
    ("company_category", "non_listed_company / listed_company_10pct_float / listed_company_under_10pct_float / "
                         "bank_insurance_fi_listed / bank_insurance_fi_other / ... (python scripts/qa/tax_tables.py --categories)"),
    ("cashless", "yes only if ALL receipts and payments go through banks (2.5% rate reduction)"),
    ("turnover_tax_category", "general / new_manufacturer_first_3_years / mobile_operator_nttn / ..."),
    ("commercial_production_start", "YYYY-MM-DD, manufacturers on the reduced turnover-tax rate only"),
    ("exempt_income_share", "share of gross receipts that is tax-exempt (0 if none)"),
    ("wppf_applies", "yes / no (Bangladesh Labour Act 2006 thresholds)"),
    ("accelerated_depreciation_classes", "blank, or e.g. PM: classes on 60% / 40% accelerated depreciation (NBR approval)"),
    ("accelerated_undertaking", "manufacturing / tourism / sports (needed only for accelerated depreciation)"),
    ("outside_dhaka_chattogram", "yes if located outside the Dhaka and Chattogram City Corporations"),
    ("accelerated_prior_year_additions_class_PM", "accelerated additions in the income year before the plan (40% still to claim)"),
    ("framework", "IFRS / IFRS for SMEs"), ("tax_method", "deferred (required by both frameworks)"), ("currency", "BDT"),
    ("fiscal_year_start_month", "7 = July (Bangladesh income year)"), ("start_period", "YYYY-MM"), ("periods", "months, e.g. 12 or 36"),
    ("fofi_type", "forecast (most probable) / projection (hypothetical assumptions)"),
    ("min_cash", "minimum operating cash"), ("revolver_limit", "committed revolver"),
    ("min_dscr", "covenant minimum, e.g. 1.25"),
    ("sensitivity_materiality_pct_of_ebitda", "default 0.05"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pack = json.load(open(os.path.join(ROOT, "packs", a.pack, "pack.json"), encoding="utf-8"))
    wb = openpyxl.Workbook()
    head, yellow = PatternFill("solid", fgColor="D9E1F2"), PatternFill("solid", fgColor="FFF2CC")

    def sheet(name, hdr, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = name
        ws.append(hdr)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), head
        for i in range(1, len(hdr) + 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 24
        return ws

    ws = sheet("00_Plan_Setup", ["Key", "Value", "Notes"], first=True)
    for k, note in SETUP_KEYS:
        ws.append([k, a.pack if k == "pack" else None, note])
        ws.cell(ws.max_row, 2).fill = yellow
    ws = sheet("01_Opening_Balance_Sheet", ["Line", "Value"])
    for k in ("cash", "ar", "inventory", "prepaid", "ap", "tax_payable", "wppf_payable", "term_loan", "revolver",
              "deferred_tax", "share_capital", "retained_earnings", "loss_pool", "tot_credit"):
        ws.append([k, None])
        ws.cell(ws.max_row, 2).fill = yellow
    ws = sheet("02_Fixed_Assets_Opening", ["Class", "Gross cost", "NBV", "Tax WDV"])
    for c in pack["capex"]:
        ws.append([c, None, None, None])
    ws = sheet("03_Assumptions", ["Driver", "Scenario", "From", "To", "Value", "Unit", "Source", "Citation",
                                  "Confidence", "Notes"])
    dv_src = DataValidation(type="list", formula1='"CLIENT-DATA,MANAGEMENT,BENCHMARK,PLACEHOLDER"', allow_blank=True)
    dv_conf = DataValidation(type="list", formula1='"HIGH,MEDIUM,LOW"', allow_blank=True)
    dv_scen = DataValidation(type="list", formula1='"All,Base,Downside,Upside"', allow_blank=True)
    for d in (dv_src, dv_conf, dv_scen):
        ws.add_data_validation(d)
    for name, meta in {**pack["drivers"], **CORE_DRIVERS}.items():
        if name == "seasonality":
            continue
        ws.append([name, "All", None, None, None, meta.get("unit"), None, None, None, meta["label"]])
        r = ws.max_row
        ws.cell(r, 5).fill = yellow
        dv_scen.add(f"B{r}")
        dv_src.add(f"G{r}")
        dv_conf.add(f"I{r}")
    ws = sheet("04_Seasonality", ["Month", "Index"])
    for m in range(1, 13):
        ws.append([m, 1.0])
    # optional: the bank credit pack (scripts/report/bank_credit_pack.py) -- leave out if no bank loan is sought
    ws = sheet("31_Audited_History", ["Line", "FY____", "FY____", "FY____", "Notes"])
    sys.path.insert(0, os.path.join(ROOT, "scripts", "report"))
    from bank_credit_pack import LINES, META, SECTORS  # noqa: E402
    for k, lab in LINES + META:
        ws.append([k, None, None, None, lab + ("" if (k, lab) in META else " (from the signed audited statements)")])
        for j in (2, 3, 4):
            ws.cell(ws.max_row, j).fill = yellow
    ws = sheet("32_Bank_Credit", ["Key", "Value", "Notes"])
    for k, note in (
            ("bank_name", ""), ("branch", ""), ("sector", "one of the 20 ICRRS sectors: " + "; ".join(SECTORS)),
            ("ownership_type", "Private limited company / Public limited company / Partnership / Sole proprietorship"),
            ("registration_no", "RJSC registration or trade licence number"), ("cib_status", "latest CIB report"),
            ("cmsme_category", "cottage / micro / small / medium / large (Bangladesh Bank CMSME master circular)"),
            ("total_exposure", "all the client's funded and non-funded limits with banks, after this request"),
            ("analysis_date", "YYYY-MM-DD (default: run date)"),
            ("cc_limit", "cash-credit / overdraft limit requested (blank if none)"),
            ("cc_margin_stock", "bank's margin on hypothecated stock, e.g. 0.25"),
            ("cc_margin_receivables", "bank's margin on receivables, e.g. 0.25"),
            ("term_amount", "term loan requested (blank if none)"), ("term_rate", "annual rate, e.g. 0.11"),
            ("term_tenor_months", "including grace"), ("term_grace_months", "interest paid during grace"),
            ("term_frequency", "quarterly / monthly"), ("term_method", "equal principal / EMI"),
            ("term_start", "first drawdown YYYY-MM"),
            ("times_adversely_classified_3y", "ICRRS G.1.1"), ("times_rescheduled_3y", "ICRRS G.1.2"),
            ("suppliers_paid_regularly", "yes / no"), ("year_established", "YYYY"),
            ("industry_prospects", "growing low volatility / stable / growing high volatility / declining"),
            ("external_rating_grade", "BB grade 1-6 from the credit rating agency, or unrated"),
            ("mgmt_experience_years", "senior management, in this line of business"),
            ("succession_plan", "capable / questionable / none"), ("auditor_type", "recognized (BSEC panel) / other / unaudited"),
            ("auditor_changed_4y", "yes / no"),
            ("primary_security", "fully pledged / hypothecation 1st charge / hypothecation pari passu / 2nd charge / none"),
            ("collateral", "mortgage city corporation / mortgage pourashava / mortgage union parishad / equitable mortgage / plant and machinery / none"),
            ("eligible_collateral_value", "forced sale value per BRPD Circular 14/2012"),
            ("guarantee_type", "government / bank / strong corporate / personal / corporate / none"),
            ("account_conduct", "faultless over 3 years / faultless under 3 years / some late payments / frequent past dues"),
            ("env_compliance", "yes / no"), ("corporate_governance", "good / questionable")):
        ws.append([k, None, note])
        ws.cell(ws.max_row, 2).fill = yellow
    wb.save(a.out)
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
