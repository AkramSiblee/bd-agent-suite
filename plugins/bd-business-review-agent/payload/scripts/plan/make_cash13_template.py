"""Plan module (3): blank 13-week cash flow input workbook (tabs 00-05) for cash13_engine.py.

    python scripts/plan/make_cash13_template.py --out <file.xlsx> [--start 2026-11-23]
A filled example: sample-data/plan-test-data/Padma_13W_Input_2026-11.xlsx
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

import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

CATS = ["Collections - opening receivables", "Collections - new sales", "Other receipts", "Suppliers - opening payables",
        "Suppliers - new purchases", "Payroll", "Rent and occupancy", "Loan principal", "Loan interest",
        "Advance income tax", "VAT payments", "Capital expenditures", "Other operating", "Owner draws and dividends"]
SRC = '"CLIENT-DATA,MANAGEMENT,BENCHMARK,PLACEHOLDER"'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", help="First Monday (default: next Monday)")
    a = ap.parse_args()
    t = dt.date.today()
    start = dt.date.fromisoformat(a.start) if a.start else t + dt.timedelta(days=(7 - t.weekday()) % 7 or 7)
    wb = openpyxl.Workbook()
    yellow = PatternFill("solid", fgColor="FFF2CC")

    def sheet(name, hdr, rows=(), first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = name
        ws.append(hdr)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
        for r in rows:
            ws.append(list(r))
        for i in range(1, len(hdr) + 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 22
        return ws

    ws = sheet("00_13W_Setup", ["Key", "Value", "Notes"], [
        ("engagement_id", f"{start:%Y-%m}-13W", ""), ("client_name", None, ""), ("entity_code", None, ""),
        ("vat_regime", "standard", "standard (15%, input credit) / trade (7.5%) / turnover (VAT-Act turnover tax) / exempt"),
        ("framework", "IFRS", "IFRS / IFRS for SMEs"), ("currency", "BDT", ""),
        ("start_date", str(start), "Must be a Monday"), ("weeks", 13, ""), ("opening_cash", None, "Bank balance at start"),
        ("opening_revolver", 0, ""), ("revolver_limit", None, ""), ("min_cash", None, ""), ("revolver_rate", None, "Annual"),
        ("vat_filing", "monthly", "monthly (required from 1 Oct 2026; due 15 days after the month-end) / quarterly (Jul-Sep 2026 only)"),
        ("fiscal_year_start_month", 7, "7 = July (Bangladesh income year)"), ("stress_receipts_pct", -0.15, "Stress case on receipts from new sales")],
        first=True)
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 2).fill = yellow
    sheet("01_Opening_AR", ["Customer", "Invoice", "Amount", "Due Date", "Expected Receipt Date", "Collectible %", "Source",
                            "Citation", "Confidence", "Notes"])
    sheet("02_Opening_AP", ["Supplier", "Bill", "Amount", "Due Date", "Planned Payment Date", "Source", "Citation",
                            "Confidence", "Notes"])
    sheet("03_Sales_Purchases", ["Week Starting", "Sales (ex tax)", "Receipt Lag (days)", "Taxable Purchases (ex tax)",
                                 "Payment Lag (days)", "Source", "Citation", "Confidence", "Notes"],
          [(str(start + dt.timedelta(days=7 * i)), None, None, None, None, None, None, None, None) for i in range(13)])
    sp = sheet("04_Scheduled_Payments", ["Item", "Category", "First Date", "Frequency", "Amount", "Taxable (Y/N)", "End Date",
                                         "Source", "Citation", "Confidence", "Notes"])
    dv = DataValidation(type="list", formula1='"' + ",".join(CATS) + '"', allow_blank=True)
    fq = DataValidation(type="list", formula1='"once,weekly,biweekly,monthly,quarterly"', allow_blank=True)
    for d in (dv, fq):
        sp.add_data_validation(d)
    dv.add("B2:B200")
    fq.add("D2:D200")
    sheet("05_VAT_Opening", ["Period", "Net Tax Owing", "Source", "Citation", "Confidence", "Notes"])
    for name in ("01_Opening_AR", "02_Opening_AP", "03_Sales_Purchases", "04_Scheduled_Payments", "05_VAT_Opening"):
        v = DataValidation(type="list", formula1=SRC, allow_blank=True)
        wb[name].add_data_validation(v)
        col = [c.column_letter for c in wb[name][1] if c.value == "Source"][0]
        v.add(f"{col}2:{col}300")
    wb.save(a.out)
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
