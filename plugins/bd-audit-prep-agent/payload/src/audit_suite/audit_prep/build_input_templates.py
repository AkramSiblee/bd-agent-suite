"""Build blank versions of the binder's client-data workbooks (A1-A7) a firm can hand to a client.

    python -m audit_suite.audit_prep.build_input_templates [--out-dir templates/08_Audit_Prep_Binder]

Each template is the sample workbook's tab and header layout (docs/audit_prep/INPUT_FILES.md) with every data row
removed, so it cannot drift from what io_utils reads. The sample's own check tab (Tie_Out_Check) is left out: the
binder performs the tie-out itself. Engagement_Settings.xlsx is maintained separately (engagement_settings.py).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

from audit_suite.core.paths import REPO_ROOT, input_dir

OUT_DIR = REPO_ROOT / "templates" / "08_Audit_Prep_Binder"
FILL = PatternFill("solid", fgColor="FFF2CC")
DROP_TABS = {"Tie_Out_Check"}
WORKBOOKS = {
    "A1_A2_TrialBalance_and_GLDetail.xlsx": "Trial balance (A1) and every GL line for the year (A2). Required.",
    "A3_SubLedgers.xlsx": "AP, AR, fixed-asset and payroll sub-ledgers, each with its GL control account. Optional.",
    "A5_PriorYear_Workpapers.xlsx": "Prior-year closing balance and narrative per account (variance analysis). Optional.",
    "A6_Bank_AR_AP_Confirmations.xlsx": "Confirmations sent and replies received. Optional when module 04 runs.",
    "A7_Access_Activity_Log.xlsx": "System access and activity log for segregation-of-duties testing. Optional.",
}


def build_all(out_dir: Path = OUT_DIR, sample_dir: Path | None = None) -> list[Path]:
    sample_dir = Path(sample_dir or input_dir("audit_prep"))
    written = []
    for name, purpose in WORKBOOKS.items():
        src = sample_dir / name
        if not src.is_file():
            continue
        wb = openpyxl.load_workbook(src)
        for tab in [t for t in wb.sheetnames if t in DROP_TABS]:
            del wb[tab]
        for ws in wb.worksheets:
            ncols = max((c.column for c in ws[1] if c.value is not None), default=1)
            if ws.max_row > 1:
                ws.delete_rows(2, ws.max_row)
            for r in range(2, 302):
                for col in range(1, ncols + 1):
                    ws.cell(row=r, column=col).fill = FILL
        guide = wb.create_sheet("How_To_Use", 0)
        guide.column_dimensions["A"].width = 110
        for i, text in enumerate([name.replace(".xlsx", "").replace("_", " "), "", purpose,
                                  "Keep the tab names and header row; one row per item from row 2 (yellow cells).",
                                  "Save in the engagement's Input/08_Audit_Prep_Binder folder. Column meanings: "
                                  "docs/audit_prep/INPUT_FILES.md."], 1):
            guide.cell(row=i, column=1, value=text).font = Font(name="Arial", size=14 if i == 1 else 10, bold=i == 1)
        out = Path(out_dir) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        wb.save(out)
        written.append(out)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build blank binder input workbooks (A1-A7).")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    for p in build_all(ap.parse_args(argv).out_dir):
        print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
