"""Build the blank confirmation input workbook and Response Log a firm starts each engagement from.

    python -m audit_suite.confirmations.build_input_templates [--out-dir templates/04_Confirmations]

The intake validates tab names, header rows (row 3 on population tabs; row 4, columns B:C on Engagement Setup) and
column headers exactly (docs/confirmations/io-spec.md), so the template is the sample package's layout with every
client value removed - never a re-typed copy that could drift. Chase cadences and variance tolerances stay filled
in as product defaults (methodology, not client data); entity-specific setup rows become "[Entity n]" placeholders.
"""
from __future__ import annotations

import argparse
import re
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from audit_suite.confirmations import config, schemas
from audit_suite.confirmations.templates import AR_TEMPLATE_PATHS, Jurisdiction
from audit_suite.core.paths import REPO_ROOT

OUT_DIR = REPO_ROOT / "templates" / "04_Confirmations"
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
NOTE = Font(name="Arial", size=9, italic=True, color="5A6478")
KEEP_DEFAULTS = ("Variance Tolerance", "Chase Cadence")
ROWS = 50
# Coded columns are matched exactly by the drafting step; a dropdown stops "negative" / "Negative - Standard" being
# discovered only when the letter is refused.
DROPDOWNS = {
    "Jurisdiction / Template Standard": [j.value for j in Jurisdiction],
    "Confirmation Form Type": ["Standard", "Expanded"],
    "Confirmation Type": list(AR_TEMPLATE_PATHS),
    "Related Party? (self-reported)": ["Y", "N"],
    "Prior-Year Exception?": ["Y", "N"],
    "Asserted / Unasserted / N-A": ["Asserted", "Unasserted", "N/A"],
    "Management's Assessment": ["Probable", "Reasonably Possible", "Remote", "N/A"],
    "Prior-Year Response Type": ["Full", "Limited", "No Comment", "N/A - new claim"],
    "Response Channel": ["Email", "Platform", "Mail", "Courier"],
    "Legal Response Type": ["Full", "Limited", "No Comment"],
    "Negative Reply — Disagrees?": ["Y", "N"],
}
REPLY_FIELDS = {"Audit Firm Name", "Auditor Reply Address", "Auditor Reply Email", "Client Authorised Signatory"}


def _dropdowns(ws, header_row: int, first: int, last: int) -> None:
    for c in ws[header_row]:
        values = DROPDOWNS.get(str(c.value or "").strip())
        if values:
            letter = openpyxl.utils.get_column_letter(c.column)
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True,
                                showErrorMessage=True, errorTitle="Choose from the list",
                                error="Use one of: " + ", ".join(values))
            ws.add_data_validation(dv)
            dv.add(f"{letter}{first}:{letter}{last}")
GUIDE = {
    "Bank Confirmation Population": "One row per bank account to confirm. Jurisdiction / Template Standard picks the letter (US, UK or Canada form).",
    "AR Confirmation Population": "One row per customer balance selected. Related Party? is cross-checked against the Related Party List tab.",
    "Legal Confirmation Population": "One row per legal matter, per law firm.",
    "Intercompany Balance Agreement": "Two-sided balances, each side from its own component's ledger.",
    "GL_Subledger Extract": "GL balance per confirmed item at the confirmation date (and at period-end when a rollforward is needed).",
    "Related Party List": "The independent related-party list (questionnaire, board minutes) - not the populations' own flags.",
    "Prior Year Exceptions": "Last year's confirmation exceptions and how they were resolved.",
    "E-Confirmation Platform Export": "Paste the platform's raw export here unchanged, if a platform is used.",
    "FX Rates": "Rates to group currency at each confirmation date and period-end, with their source. Never left to assumption.",
}


def build_workbook(sample: Path, out: Path) -> Path:
    wb = openpyxl.load_workbook(sample)
    for ws in wb.worksheets:
        if ws.title == "Cover":
            for row in ws.iter_rows():
                for c in row:
                    c.value = None
            ws["B2"] = "External Confirmations - Input Package"
            ws["B2"].font = Font(name="Arial", size=14, bold=True, color="1F3864")
            for r, line in enumerate([
                "[Client name] - [financial year] - completed by the engagement team.",
                "Complete Engagement Setup first, then each population tab from row 4. Keep tab names and header rows exactly as they are.",
                "Rename the '[Entity n]' rows in Engagement Setup to your entity names (one framework and one materiality row per entity).",
                "Yellow cells are inputs. The Response Log (Confirmation_Response_Log.xlsx) is kept separately as replies arrive.",
                "Save in the engagement's Input/04_Confirmations folder. Letters are drafted only - nothing is ever sent by the product.",
            ], 4):
                ws.cell(row=r, column=2, value=line).font = Font(name="Arial", size=10)
            continue
        if ws.title == "Engagement Setup":
            n = 0
            seen: dict[str, int] = {}
            for r in range(config.ENGAGEMENT_SETUP_HEADER_ROW + 2, ws.max_row + 1):
                label = ws.cell(row=r, column=2).value
                value = ws.cell(row=r, column=3)
                if not label:
                    continue
                m = re.match(r"(Component (?:Framework|Materiality))\s*[—-]\s*(.+)", str(label))
                if m:
                    seen[m.group(1)] = seen.get(m.group(1), 0) + 1
                    ws.cell(row=r, column=2, value=f"{m.group(1)} — [Entity {seen[m.group(1)]}]")
                if str(label) in REPLY_FIELDS:
                    ws.cell(row=r, column=4, value="Printed on every bank, AR and legal letter so replies come "
                                                   "straight to the audit team.").font = NOTE
                if not str(label).startswith(KEEP_DEFAULTS):
                    value.value = None
                value.fill = FILL_INPUT
                n += 1
            continue
        header = 3
        for r in range(header + 1, ws.max_row + 1):
            for c in range(1, ws.max_column + 1):
                ws.cell(row=r, column=c).value = None
        ncols = max(c.column for c in ws[header] if c.value is not None)
        for r in range(header + 1, header + ROWS + 1):
            for c in range(1, ncols + 1):
                ws.cell(row=r, column=c).fill = FILL_INPUT
        if ws.title in GUIDE:
            ws.cell(row=2, column=2, value=GUIDE[ws.title]).font = NOTE
        if ws.title == config.SHEET_PRIOR_YEAR:
            for c in ws[header]:
                if str(c.value or "").startswith("FY") and "Exception Description" in str(c.value):
                    c.value = "Prior-Year Exception Description"
        ws.data_validations.dataValidation = []
        _dropdowns(ws, header, header + 1, header + ROWS)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def build_response_log(out: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Response Log"
    hdr = config.RESPONSE_LOG_HEADER_ROW + 1
    for i, col in enumerate(schemas.RESPONSE_LOG_COLUMNS, 1):
        c = ws.cell(row=hdr, column=i, value=col)
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864")
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 24
        for r in range(hdr + 1, hdr + 200):
            ws.cell(row=r, column=i).fill = FILL_INPUT
    _dropdowns(ws, hdr, hdr + 1, hdr + 199)
    ws.cell(row=hdr, column=len(schemas.RESPONSE_LOG_COLUMNS) + 2,
            value="Record Reference = the Reference shown on the letter: 'Bank / account no.' for banks, the customer "
                  "name for AR, 'Law firm / matter' for legal. Add Currency when one customer is confirmed in two "
                  "currencies.").font = NOTE
    ws.freeze_panes = ws.cell(row=hdr + 1, column=1)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def build_all(out_dir: Path = OUT_DIR, sample: Path | None = None) -> list[Path]:
    out_dir = Path(out_dir)
    sample = Path(sample or config.DEFAULT_SAMPLE_WORKBOOK)
    return [build_workbook(sample, out_dir / "Confirmation_Input_Package.xlsx"),
            build_response_log(out_dir / "Confirmation_Response_Log.xlsx")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the blank confirmation input workbook and Response Log.")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    for p in build_all(ap.parse_args(argv).out_dir):
        print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
