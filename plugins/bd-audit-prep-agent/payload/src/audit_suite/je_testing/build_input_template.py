"""Build the blank JE testing input workbook a firm can hand to a client (or fill from the client's exports).

    python -m audit_suite.je_testing.build_input_template [--out templates/07_JE_Testing/JE_Testing_Input_Template.xlsx]

The engine reads a GL export in almost any layout (headers are auto-detected; see IO Spec Section 12), so the GL tab
here is a recommended layout, not a required one. The reference tabs feed specific rules -- each tab says which --
and are optional: a missing tab switches the rules that need it off, and the report says so. Built from the sample
workbook's tab and header layout with every client value removed, so it cannot drift from what ingestion expects.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from audit_suite.core.paths import REPO_ROOT, input_dir

OUT = REPO_ROOT / "templates" / "07_JE_Testing" / "JE_Testing_Input_Template.xlsx"
SAMPLE = "JE_Testing_Agent_Validation_File.xlsx"
FILL = PatternFill("solid", fgColor="FFF2CC")
NOTE = Font(name="Arial", size=9, italic=True, color="5A6478")
DROP = {"README_Scenario_Overview", "Column_Mapping_Reference", "Control_Totals"}
PURPOSE = {
    "GL_Journal_Entries": "One row per journal line for the whole period. Required. Any column layout works; this one "
                          "needs no mapping.",
    "Entity_Structure": "Optional. Entities and acquisition dates (R06/R12 grace period for newly acquired entities).",
    "Chart_of_Accounts": "Optional. Account names and the share historically system-generated (R12; intercompany "
                         "accounts recognised by name).",
    "Approval_Limits": "Optional. Approval limit by entity and role (R08 just-under-threshold). Without it R08 is limited.",
    "Preparer_Roster": "Optional. Who normally posts journals (R11 preparer outside normal role).",
    "Fiscal_Calendar": "Optional. Period start/end dates (R05 period-end clustering).",
    "Holiday_Calendar": "Optional. Non-business days (R04 weekend/holiday posting).",
}


def build(out: Path = OUT, sample: Path | None = None) -> Path:
    sample = Path(sample or input_dir("je_testing") / SAMPLE)
    wb = openpyxl.load_workbook(sample)
    for name in list(wb.sheetnames):
        if name in DROP:
            del wb[name]
    guide = wb.create_sheet("How_To_Use", 0)
    guide.column_dimensions["A"].width = 120
    lines = ["JE Testing - Input Template", "",
             "1. Paste the client's journal-entry export into GL_Journal_Entries (or save the client's own export "
             "next to this file instead - the engine detects the headers).",
             "2. Fill the optional reference tabs you have; each tab says which test it supports. Leave a tab empty "
             "rather than guessing - the report then states which tests were limited.",
             "3. Save in the engagement's Input/07_JE_Testing folder. Engagement-specific settings (known segregation-"
             "of-duties limitations, related-party accounts) go in Working/07_JE_Testing/engagement_config.yaml.",
             "Yellow cells are inputs. Keep the tab names and the header row.", "", "What each tab is for:"]
    lines += [f"   {tab}: {text}" for tab, text in PURPOSE.items()]
    for i, text in enumerate(lines, 1):
        c = guide.cell(row=i, column=1, value=text)
        c.font = Font(name="Arial", size=14 if i == 1 else 10, bold=i == 1)
        c.alignment = Alignment(wrap_text=True)
    for ws in wb.worksheets[1:]:
        ncols = max((c.column for c in ws[1] if c.value is not None), default=1)
        ws.delete_rows(2, ws.max_row)
        ws.data_validations.dataValidation = []
        for r in range(2, 202):
            for col in range(1, ncols + 1):
                ws.cell(row=r, column=col).fill = FILL
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the blank JE testing input template.")
    ap.add_argument("--out", type=Path, default=OUT)
    print(f"Wrote {build(ap.parse_args(argv).out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
