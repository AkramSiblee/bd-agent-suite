"""Build the blank PBC input workbooks a firm starts each engagement from.

    python -m audit_suite.pbc.build_input_templates [--out-dir templates/03_PBC_Requests]

Writes:
  Engagement_Setup_Package.xlsx     -> Input/03_PBC_Requests/engagement_setup/
  Submission_Log.xlsx               -> Input/03_PBC_Requests/submissions/
  Fieldwork_Sample_Requests.xlsx    -> Input/03_PBC_Requests/fieldwork/
  BD_Statutory_Audit_Program.xlsx   -> Input/03_PBC_Requests/audit_programs/<Entity>_BD_Statutory_Audit_Program.xlsx
                                       (Bangladesh statutory and regulatory requests, from
                                       knowledge/pbc/BD_Statutory_PBC_Items.csv)

Layout rules, set by the readers (generate_config.py, match_submissions.py, build_master_tracker.py):
- setup tabs: title in row 1, guidance in row 2, headers in row 3; every non-blank row below the header is
  read as data, so no notes are ever placed under a table (guidance is a prompt on the cells instead);
- the two logs: headers in row 4.
Confidentiality Rules and Cadence Defaults are firm methodology, so they ship pre-filled with the product's
defaults (no client in them); every other tab is blank.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from audit_suite.core.paths import REPO_ROOT

OUT_DIR = REPO_ROOT / "templates" / "03_PBC_Requests"
BD_ITEMS_CSV = REPO_ROOT / "knowledge" / "pbc" / "BD_Statutory_PBC_Items.csv"
BD_PROGRAM_NAME = "BD_Statutory_Audit_Program.xlsx"
CONFIDENTIALITY_TIERS = ("Standard", "Sensitive", "Restricted")
NAVY = "1F3864"
F_TITLE = Font(name="Arial", size=12, bold=True, color=NAVY)
F_NOTE = Font(name="Arial", size=9, italic=True, color="5A6478")
F_HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
F_BASE = Font(name="Arial", size=10)
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
LINE = Side(style="thin", color="C9D2E3")
BOX = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)
WRAP = Alignment(wrap_text=True, vertical="top")
ROWS = 25

DEFAULT_CONFIDENTIALITY = [
    ("Legal confirmations / outside counsel correspondence", "Restricted", "Litigation letters, environmental claims, legal privilege matters", "No - partner-handled only"),
    ("Executive compensation", "Restricted", "Named executive pay, bonus plans tied to related-party approval", "No - partner-handled only"),
    ("Related party transactions", "Restricted", "Intercompany loans, management fees, cost allocations", "No - partner-handled only"),
    ("Business combination / deal economics", "Restricted", "Purchase price allocation, deal valuation models, acquisition agreements", "No - partner-handled only"),
    ("Payroll (non-executive)", "Sensitive", "Payroll registers, statutory contribution schedules", "Yes - limited-access chase template"),
    ("Pension / actuarial", "Sensitive", "Actuarial valuations, benefit plan support", "Yes - limited-access chase template"),
    ("Standard operational schedules", "Standard", "Revenue detail, PPE schedules, bank confirmations, inventory counts, ITGC access listings", "Yes - standard chase template"),
]
DEFAULT_CADENCE = [
    ("Chase cadence (Standard/Sensitive items)", "Every 3 business days", ""),
    ("Escalation threshold", "2 unanswered chases", "Restricted items: no automated chase - partner notified at item creation"),
    ("Non-response memo threshold", "4 unanswered chases OR 10 business days past due, whichever first", "Vendor/specialist items excluded - governed by their own lead time"),
    ("Vendor/specialist chase cadence", "Every 10 business days", "Aligned to typical lead times in the Vendor-Specialist Register"),
    ("Materiality-based cadence adjustment", "Above Performance Materiality or Specific-Risk: standard cadence. Below Performance Materiality and not specific-risk: every 7 business days",
     "Materiality changes urgency only - never confidentiality or data-privacy handling"),
    ("Fieldwork-generated (sample-based) items cadence", "Every 5 business days once the due date passes", ""),
]

# tab -> (title, guidance, [(header, width, prompt or None, dropdown or None)], prefilled rows)
SETUP = {
    "Entity Roster": ("ENTITY ROSTER", "One row per entity in the audit, parent first. Aliases: other names used in file names and emails (e.g. APAC; Europe).", [
        ("Entity", 34, "Legal name, spelled exactly as everywhere else in this workbook.", None),
        ("Jurisdiction", 18, None, None), ("Functional Currency", 12, None, None), ("Reporting Currency", 12, None, None),
        ("Component Type", 30, "e.g. Parent / Group Lead; Significant Component; Insignificant Component - specific risk; New Component - Business Combination.", None),
        ("Auditor", 28, "Group engagement team, network firm or other firm.", None),
        ("Reporting Deadline to Group", 20, "YYYY-MM-DD", None),
        ("Aliases", 24, "Optional. Other names for this entity in file names and emails, separated by ';' (e.g. APAC; Asia Pacific).", None)], []),
    "Contact Matrix": ("CONTACT MATRIX", "One row per client contact. Requests are routed by matching the audit program's owner (e.g. 'Controller') to Title or Functional Area.", [
        ("Entity", 34, "As in the Entity Roster.", None), ("Functional Area", 18, "e.g. Finance/GL, Treasury, Payroll, IT, Tax, Legal.", None),
        ("Contact Name", 22, None, None), ("Title", 22, "e.g. Controller, CFO, Payroll Manager.", None), ("Email", 30, None, None)], []),
    "Confidentiality Rules": ("CONFIDENTIALITY CLASSIFICATION RULES", "Product defaults - adjust to your firm's policy. Restricted items are never chased automatically.", [
        ("Category", 40, None, None), ("Tier", 12, "Restricted, Sensitive or Standard.", ["Restricted", "Sensitive", "Standard"]),
        ("Rule / Examples", 60, None, None), ("Automated Chase Allowed?", 30, None, None)], DEFAULT_CONFIDENTIALITY),
    "Data Privacy Rules": ("DATA PRIVACY & CROSS-BORDER TRANSFER RULES", "One row per entity and personal-data type. 'Must be uploaded' or 'never attach' in Required Handling blocks email attachments.", [
        ("Entity", 34, None, None), ("Data Type", 34, "e.g. Payroll register; employee census.", None),
        ("Contains Personal Data?", 14, None, ["Yes", "No", "Varies"]), ("Applicable Regime", 18, "e.g. GDPR (EU), PDPA (Singapore), PIPEDA (Canada).", None),
        ("Cross-Border Transfer Rule", 34, None, None), ("Required Handling", 44, "e.g. Must be uploaded to the firm's secure portal only - never attach to email.", None)], []),
    "Materiality Thresholds": ("MATERIALITY THRESHOLDS", "Drives chase urgency only - never confidentiality or privacy handling. Write 'specific risk' in Basis / Notes for specific-risk components.", [
        ("Entity", 34, None, None), ("Group/Component Materiality", 18, None, None), ("Performance Materiality", 18, None, None),
        ("Clearly Trivial Threshold", 18, None, None), ("Basis / Notes", 44, None, None)], []),
    "Dependency Map": ("ITEM DEPENDENCY MAP", "An item that cannot be requested until another is received. One row per prerequisite.", [
        ("Item ID", 14, None, None), ("Entity", 30, None, None), ("Depends On (Item ID)", 18, None, None),
        ("Depends On Entity", 30, None, None), ("Reason", 50, None, None)], []),
    "Phase Calendar": ("FIELDWORK PHASE CALENDAR", "One row per entity and phase.", [
        ("Entity", 34, None, None), ("Phase", 16, None, ["Planning", "Interim", "Final", "Completion"]),
        ("Start Date", 14, "YYYY-MM-DD", None), ("Due Date", 14, "YYYY-MM-DD", None)], []),
    "Vendor-Specialist Register": ("VENDOR & SPECIALIST REGISTER", "Third parties delivering PBC items (actuaries, valuers, IT service providers). They follow their own lead times.", [
        ("Vendor/Specialist", 30, None, None), ("Type", 22, None, None), ("Related Item ID", 16, None, None),
        ("Entity", 30, None, None), ("Contact", 28, None, None), ("Typical Lead Time", 16, "e.g. 4-6 weeks", None)], []),
    "Team & Escalation": ("TEAM HIERARCHY & ESCALATION THRESHOLDS", "Engagement team and client escalation path.", [
        ("Side", 18, None, ["Engagement Team", "Client"]), ("Role", 20, None, None), ("Name", 26, None, None),
        ("Escalation Tier / Threshold", 44, None, None)], []),
    "Cadence Defaults": ("CHASE CADENCE & ESCALATION DEFAULTS", "Product defaults - override per entity in Override Notes if needed.", [
        ("Parameter", 40, None, None), ("Default Value", 50, None, None), ("Override Notes", 50, None, None)], DEFAULT_CADENCE),
}


def _style_input(c):
    c.fill, c.border, c.font, c.alignment = FILL_INPUT, BOX, F_BASE, WRAP


def _tab(wb, name, title, guidance, cols, prefill, header_row=3, n=ROWS):
    ws = wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = F_TITLE
    ws["A2"] = guidance
    ws["A2"].font, ws["A2"].alignment = F_NOTE, Alignment(wrap_text=False)
    for i, (h, w, prompt, options) in enumerate(cols, 1):
        c = ws.cell(row=header_row, column=i, value=h)
        c.font, c.fill, c.border, c.alignment = F_HEAD, FILL_HEAD, BOX, WRAP
        ws.column_dimensions[get_column_letter(i)].width = w
        rng = f"{get_column_letter(i)}{header_row + 1}:{get_column_letter(i)}{header_row + n}"
        if prompt or options:
            dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True) if options \
                else DataValidation(type="none", allow_blank=True)
            if prompt:
                dv.showInputMessage, dv.promptTitle, dv.prompt = True, h[:32], prompt[:255]
            ws.add_data_validation(dv)
            dv.add(rng)
    for r in range(header_row + 1, header_row + n + 1):
        for i in range(1, len(cols) + 1):
            _style_input(ws.cell(row=r, column=i))
    for r, row in enumerate(prefill, header_row + 1):
        for i, v in enumerate(row, 1):
            ws.cell(row=r, column=i, value=v)
    ws.freeze_panes = f"A{header_row + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def _readme(wb, lines):
    ws = wb.active
    ws.title = "README"
    ws.column_dimensions["A"].width = 110
    for i, (t, f) in enumerate(lines, 1):
        if t:
            c = ws.cell(row=i, column=1, value=t)
            c.font, c.alignment = f, WRAP


def build_setup(out: Path) -> Path:
    wb = Workbook()
    _readme(wb, [("Engagement Setup Package - PBC", F_TITLE), ("[Client name] - financial year ended [date]", F_BASE), ("", None),
                 ("Completed by the engagement team at planning. It tells the PBC module who the entities and contacts are, which "
                  "items are confidential or carry personal data, materiality, dependencies, the phase calendar, specialists and "
                  "the chase cadence.", F_BASE), ("", None),
                 ("Keep tab names and header rows (row 3) exactly as they are. Enter data from row 4, with no notes under a table: "
                  "select a cell for guidance. Spell each entity exactly as in the Entity Roster everywhere.", F_BASE),
                 ("Confidentiality Rules and Cadence Defaults are pre-filled with the product's defaults - adjust to your firm's policy.", F_BASE),
                 ("Save as Input/03_PBC_Requests/engagement_setup/Engagement_Setup_Package.xlsx.", F_NOTE)])
    for name, (title, guide, cols, prefill) in SETUP.items():
        _tab(wb, name, f"ENGAGEMENT SETUP - {title}", guide, cols, prefill)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def build_submission_log(out: Path) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    ws = _tab(wb, "Submission Log", "DRIVE / INBOX SUBMISSION LOG",
              "One row per file or email received from the client (or a draft caught before sending). Item Reference: the PBC item ID(s) it answers.",
              [("Date", 12, "YYYY-MM-DD", None),
               ("Source", 26, "Where it arrived.", ["Drive", "Gmail reply", "Email", "Portal", "None received", "Gmail draft (caught pre-send)"]),
               ("Entity (as filed/received)", 30, "As the client named it; the module matches it to the roster.", None),
               ("File Name / Email Subject", 36, None, None), ("Item Reference (as submitted)", 20, "e.g. REV-01; several separated by ';'.", None),
               ("Content Note", 60, "What the file or message actually contains or says (e.g. 'final version', 'shows prior-year figures', 'disputes the request').", None)],
              [], header_row=4, n=200)
    ws["A3"] = "Content Note matters: wrong period, wrong entity, draft vs final, disputes and partial deliveries are read from it."
    ws["A3"].font = F_NOTE
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def build_sample_requests(out: Path) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    _tab(wb, "Sample Requests", "INTERIM & FINAL TESTING - SAMPLE-BASED PBC REQUESTS",
         "Requests generated during fieldwork (sample selections). Population Item ID: the PBC item the sample was drawn from.",
         [("Item ID", 16, "e.g. SMP-REV-01", None), ("Entity", 30, None, None), ("Audit Area", 16, None, None),
          ("Sample Basis", 26, None, None), ("Item Description", 44, None, None), ("Sampled References", 34, None, None),
          ("Population Item ID", 18, None, None), ("Date Generated", 14, "YYYY-MM-DD", None), ("Due Date", 14, "YYYY-MM-DD", None),
          ("Confidentiality / Privacy Notes", 30, "Write GDPR (or the regime) if the items carry personal data.", None)],
         [], header_row=4, n=100)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def bd_statutory_items(path: Path = BD_ITEMS_CSV) -> list[dict]:
    """The Bangladesh statutory PBC items (knowledge/pbc/), one dict per row; '#' lines are notes."""
    lines = [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return list(csv.DictReader(lines))


def build_bd_statutory_program(out: Path, items: list[dict] | None = None) -> Path:
    """An audit program in the layout extract_pbc_items reads (title, guidance, header in row 4, the PBC list as the
    active sheet). Due dates are left for the team: they come from the engagement's phase calendar."""
    items = bd_statutory_items() if items is None else items
    wb = Workbook()
    wb.remove(wb.active)
    cols = [("Item ID", 12, None, None), ("Audit Area", 18, None, None), ("PBC Item Description", 70, None, None),
            ("Suggested Owner", 22, None, None),
            ("Due Date", 13, "Set from the engagement's phase calendar (YYYY-MM-DD). A blank date is held for review.",
             None),
            ("Confidentiality", 15, "Restricted items are never chased automatically.", CONFIDENTIALITY_TIERS),
            ("Vendor/Specialist", 26, None, None), ("Notes", 70, None, None)]
    rows = [[i["Item ID"], i["Audit Area"], i["PBC Item Description"], i["Suggested Owner"], None,
             i["Confidentiality"], i["Vendor/Specialist"] or None,
             f"Applies to: {i['Applies To']}. Basis: {i['Basis']} ({i['Status']}: confirm before relying on it)."]
            for i in items]
    _tab(wb, "PBC List", "BANGLADESH STATUTORY AND REGULATORY PBC ITEMS - AUDIT PROGRAM",
         "Copy to Input/03_PBC_Requests/audit_programs/ named <Entity>_BD_Statutory_Audit_Program.xlsx. Delete the "
         "rows that do not apply (see Notes), add due dates, then run /build-pbc-list.",
         cols, rows, header_row=4, n=len(rows) + 10)
    wb.active = 0
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def build_all(out_dir: Path = OUT_DIR) -> list[Path]:
    out_dir = Path(out_dir)
    return [build_setup(out_dir / "Engagement_Setup_Package.xlsx"), build_submission_log(out_dir / "Submission_Log.xlsx"),
            build_sample_requests(out_dir / "Fieldwork_Sample_Requests.xlsx")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the blank PBC input workbooks.")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    out_dir = ap.parse_args(argv).out_dir
    for p in build_all(out_dir) + [build_bd_statutory_program(Path(out_dir) / BD_PROGRAM_NAME)]:
        print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
