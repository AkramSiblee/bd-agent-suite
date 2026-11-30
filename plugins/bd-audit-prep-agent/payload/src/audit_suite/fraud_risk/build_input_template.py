"""Build the blank Fraud Risk Brainstorming Input Package (ISA 240 / AS 2401).

Most of the workbook is completed by the engagement team (engagement facts, team, the log of
fraud discussion sessions, component inputs, last year's memo). The fraud-incident and hotline
logs come from the client. The workbook goes in Input/02_Fraud_Brainstorming together with the
session notes and component submissions (.docx) it lists.

Layout rules, set by ingestion.py (which finds tables by their header text):
- the machine header rows (session_id, entry_id, ...) are kept exactly; a plain-English row sits above each;
- on Engagement Metadata a key's value is the next non-empty cell to its right, so guidance is never
  placed to the right of an input cell: it is shown as a prompt when the cell is selected;
- date cells are formatted as text so '2026-01-14' is not read back as '2026-01-14 00:00:00';
- tables end at the first fully blank row, so entries must be in consecutive rows.

    python -m audit_suite.fraud_risk.build_input_template [--out PATH]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

from audit_suite.core.paths import REPO_ROOT

DEFAULT_OUT = REPO_ROOT / "templates" / "02_Fraud_Brainstorming" / "Fraud_Brainstorming_Input_Package.xlsx"

NAVY = "1F3864"
F_BASE = Font(name="Arial", size=10)
F_BOLD = Font(name="Arial", size=10, bold=True)
F_HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
F_TITLE = Font(name="Arial", size=15, bold=True, color=NAVY)
F_SECTION = Font(name="Arial", size=11, bold=True, color=NAVY)
F_LABEL = Font(name="Arial", size=9, italic=True, color="5A6478")
F_KEY = Font(name="Consolas", size=8, color="8A94A6")
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="C9D2E3")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")

REVIEW_STATUSES = ["not required", "pending", "reviewed — sufficient", "reviewed — supplementation requested"]

# (plain label, machine key read by ingestion.py, prompt, drop-down options or None, is_date)
METADATA = [
    ("Client name", "client_name", "Legal name of the audited entity or group.", None, False),
    ("Auditing standards", "primary_framework", "ISA (incl. national versions such as CAS or ISA (UK)), PCAOB for US issuers, "
     "or AU-C for US non-issuers. Drives the standard citations in the memo.", ["ISA", "PCAOB", "AU-C"], False),
    ("Industry", "industry", "Main activities, including any higher-risk segment (e.g. payments, crypto, construction).", None, False),
    ("Financial year end", "fiscal_year_end", "For example: December 31, 2026.", None, False),
    ("Single entity or group", "complexity_tier", "'group' switches on the component topics and the component checks.",
     ["single-entity", "group"], False),
    ("Public interest entity", "public_interest_entity", "TRUE for listed entities and other public interest entities.",
     ["TRUE", "FALSE"], False),
    ("First-year or recurring", "engagement_year", "'first-year' switches on the first-year topics (e.g. predecessor auditor).",
     ["recurring", "first-year"], False),
    ("Cyber exposure", "cyber_exposure_flag", "TRUE if there was a cyber incident or significant IT-dependent fraud exposure "
     "(payments, online channels).", ["TRUE", "FALSE"], False),
    ("Going-concern indicator", "going_concern_indicator", "TRUE if there are covenant, liquidity or going-concern pressures.",
     ["TRUE", "FALSE"], False),
    ("Prior-year findings", "prior_year_findings", "Short summary of last year's fraud-related findings and control "
     "deficiencies, or 'None'. Paste last year's memo wording on the Prior-Year Memo Excerpt tab.", None, False),
]


def _head(ws, row, col, labels, plain):
    for i, (label, text) in enumerate(zip(labels, plain)):
        p = ws.cell(row=row - 1, column=col + i, value=text)
        p.font, p.alignment = F_LABEL, WRAP
        h = ws.cell(row=row, column=col + i, value=label)
        h.font, h.fill, h.alignment, h.border = F_HEAD, FILL_HEAD, WRAP, BOX


def _inputs(ws, first, last, col, ncols, date_cols=()):
    for r in range(first, last + 1):
        for c in range(col, col + ncols):
            cell = ws.cell(row=r, column=c)
            cell.fill, cell.border, cell.font, cell.alignment = FILL_INPUT, BOX, F_BASE, WRAP
            if c in date_cols:
                cell.number_format = "@"


def _prompt(ws, rng, title, text, options=None):
    dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True) if options \
        else DataValidation(type="none", allow_blank=True)
    dv.showInputMessage = True
    dv.promptTitle, dv.prompt = title[:32], text[:255]
    ws.add_data_validation(dv)
    dv.add(rng)


def _title(ws, text, note=None):
    ws["A1"] = text
    ws["A1"].font = F_SECTION
    if note:
        ws["A2"] = note
        ws["A2"].font, ws["A2"].alignment = F_LABEL, WRAP


def _widths(ws, widths):
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def build(out: Path = DEFAULT_OUT) -> Path:
    wb = Workbook()

    # README -----------------------------------------------------------------------------------
    ws = wb.active
    ws.title = "README"
    _widths(ws, {"A": 110})
    lines = [
        ("Fraud Risk Brainstorming Input Package", F_TITLE),
        ("[Client name] - financial year ended [date]", F_BOLD),
        ("", None),
        ("WHAT THIS IS", F_SECTION),
        ("The record of the engagement team's fraud risk discussions (ISA 240 / PCAOB AS 2401), used to produce the Fraud Risk "
         "Brainstorming Memo, the Fraud Risk Register, the Escalation Log and the pre-session checklists.", F_BASE),
        ("", None),
        ("WHO COMPLETES WHAT", F_SECTION),
        ("Engagement team: Engagement Metadata, Team & Components, Session Log, Prior-Year Memo Excerpt.", F_BASE),
        ("Client (or the team, from the client's records): Known-Suspected Fraud Log and Whistleblower Hotline Log.", F_BASE),
        ("", None),
        ("HOW TO FILL IT IN", F_SECTION),
        ("1. Complete the yellow cells. Select a cell to see guidance; many cells have a drop-down list.", F_BASE),
        ("2. Enter each list in consecutive rows. A blank row ends the list.", F_BASE),
        ("3. Type dates as YYYY-MM-DD, for example 2026-01-14.", F_BASE),
        ("4. Keep the dark header rows exactly as they are: the product reads them by name.", F_BASE),
        ("5. Record every fraud discussion in the Session Log, including ad-hoc ones triggered by an incident, and save "
         "its notes as a Word file named in the raw_notes_file column.", F_BASE),
        ("6. Put this workbook, every session-notes file and every component submission in the engagement's "
         "Input/02_Fraud_Brainstorming folder.", F_BASE),
        ("", None),
        ("Write the session notes as they happened: who said what, what was challenged, what was decided. The memo is built "
         "from what the notes actually show was discussed, not from what the agenda planned.", F_LABEL),
    ]
    for i, (text, font) in enumerate(lines, 1):
        if text:
            c = ws.cell(row=i, column=1, value=text)
            c.font, c.alignment = font, WRAP

    # Engagement Metadata -------------------------------------------------------------------------
    ws = wb.create_sheet("Engagement Metadata")
    _title(ws, "Engagement Metadata", "Completed by the engagement team. Select a yellow cell for guidance.")
    _widths(ws, {"A": 28, "B": 26, "C": 80})
    for r, (label, key, prompt, options, _) in enumerate(METADATA, 4):
        ws.cell(row=r, column=1, value=label).font = F_BOLD
        ws.cell(row=r, column=2, value=key).font = F_KEY
        c = ws.cell(row=r, column=3)
        c.fill, c.border, c.font, c.alignment = FILL_INPUT, BOX, F_BASE, WRAP
        _prompt(ws, f"C{r}", label, prompt, options)

    # Team & Components ----------------------------------------------------------------------------
    ws = wb.create_sheet("Team & Components")
    _title(ws, "Engagement Team", "Everyone who took part in at least one fraud discussion, including specialists.")
    _widths(ws, {"A": 32, "B": 34, "C": 24, "D": 50})
    _head(ws, 5, 1, ["Name", "Role"], ["Full name", "Engagement Partner, Manager, Senior, Staff, IT / Forensic Specialist ..."])
    _inputs(ws, 6, 17, 1, 2)
    ws["A20"] = "Components (group audits only)"
    ws["A20"].font = F_SECTION
    _head(ws, 22, 1, ["Component", "Relationship", "Materiality Basis", "Notes"],
          ["Entity name", "network-firm or other-firm auditor", "e.g. ~30% of group revenue", "Significant? Specific risks?"])
    _inputs(ws, 23, 34, 1, 4)
    _prompt(ws, "B23:B34", "Relationship", "network-firm: audited by this firm's network. other-firm: audited by another firm "
            "(add the firm's name after it, e.g. 'other-firm - audited by X LLP').", None)

    # Session Log ----------------------------------------------------------------------------------
    ws = wb.create_sheet("Session Log")
    _title(ws, "Discussion Session Log", "One row per fraud discussion. Planning and final sessions are expected on every "
                                         "engagement; add ad-hoc sessions for incidents.")
    _widths(ws, {"A": 26, "B": 26, "C": 34, "D": 18, "E": 42, "F": 42})
    _head(ws, 5, 1, ["session_id", "session_type", "trigger_source", "discussion_date", "attendees", "raw_notes_file"],
          ["ID, e.g. S1", "planning / interim / final / ad-hoc", "Ad-hoc only: what triggered it", "YYYY-MM-DD",
           "Name (role), comma-separated", "Word file of the notes"])
    _inputs(ws, 6, 17, 1, 6, date_cols=(4,))
    _prompt(ws, "B6:B17", "Session type", "planning, interim, final or ad-hoc.", ["planning", "interim", "final", "ad-hoc"])
    _prompt(ws, "F6:F17", "Notes file", "File name of the session notes (.docx) in the same folder, "
            "e.g. Client_Session_Planning_Notes.docx.")
    ws["A20"] = "Component Fraud Risk Input Received (group audits only)"
    ws["A20"].font = F_SECTION
    _head(ws, 22, 1, ["Component", "Relationship", "Discussion Date", "Status", "Document", "adequacy_review_status"],
          ["Entity name (as on Team & Components)", "network-firm or other-firm", "YYYY-MM-DD",
           "Received / Not received", "Word file of the submission, or leave blank", "Review of other-firm submissions"])
    _inputs(ws, 23, 34, 1, 6, date_cols=(3,))
    _prompt(ws, "B23:B34", "Relationship", "network-firm or other-firm.", ["network-firm", "other-firm"])
    _prompt(ws, "F23:F34", "Adequacy review", "Other-firm submissions must be reviewed for adequacy. Use 'not required' "
            "for network-firm components.", REVIEW_STATUSES)

    # Known-Suspected Fraud Log --------------------------------------------------------------------
    ws = wb.create_sheet("Known-Suspected Fraud Log")
    _title(ws, "Known / Suspected Fraud Incident Log", "From the client: every known, suspected or alleged fraud in the "
                                                       "period and up to the date of the audit report. Write 'None' in "
                                                       "the first description cell if there were none.")
    _widths(ws, {"A": 14, "B": 70, "C": 18, "D": 20, "E": 60})
    _head(ws, 5, 1, ["entry_id", "description", "date_identified", "source", "status"],
          ["ID, e.g. INC-01", "What happened, who, how much", "YYYY-MM-DD", "How it came to light", "Investigation status and outcome"])
    _inputs(ws, 6, 17, 1, 5, date_cols=(3,))
    _prompt(ws, "D6:D17", "Source", "whistleblower, management, audit procedure or other.",
            ["whistleblower", "management", "audit procedure", "other"])

    # Whistleblower Hotline Log --------------------------------------------------------------------
    ws = wb.create_sheet("Whistleblower Hotline Log")
    _title(ws, "Whistleblower / Ethics Hotline Log", "From the client: every hotline report in the period that could "
                                                     "relate to financial reporting or misappropriation.")
    _widths(ws, {"A": 16, "B": 70, "C": 70})
    _head(ws, 5, 1, ["date_logged", "complaint_summary", "disposition"],
          ["YYYY-MM-DD", "Summary of the report (anonymised as needed)", "How it was handled and its status"])
    _inputs(ws, 6, 17, 1, 3, date_cols=(1,))

    # Prior-Year Memo Excerpt ----------------------------------------------------------------------
    ws = wb.create_sheet("Prior-Year Memo Excerpt")
    ws["A1"] = "Prior-Year Fraud Risk Brainstorming Memo - Continuity Excerpt"
    ws["A1"].font = F_SECTION
    _widths(ws, {"A": 110})
    ws["A3"] = "Topic D1 (Prior-Period Continuity) - as issued in the prior-year memo:"
    ws["A3"].font = F_BOLD
    c = ws["A4"]
    c.fill, c.border, c.font, c.alignment = FILL_INPUT, BOX, F_BASE, WRAP
    ws.row_dimensions[4].height = 120
    _prompt(ws, "A4", "Prior-year wording", "Paste last year's continuity paragraph between quotation marks, "
            "e.g. \"The team identified ...\". Leave blank for a first-year engagement.")
    ws["A6"] = ("Used to check that this year's memo does not repeat last year's wording without fresh discussion. "
                "Leave blank on a first-year engagement.")
    ws["A6"].font, ws["A6"].alignment = F_LABEL, WRAP

    # Documents Checklist ---------------------------------------------------------------------------
    ws = wb.create_sheet("Documents Checklist")
    _widths(ws, {"A": 50, "B": 20, "C": 18, "D": 40})
    for i, h in enumerate(["Document", "Provided by", "Required?", "File name(s)"], 1):
        c = ws.cell(row=1, column=i, value=h)
        c.font, c.fill, c.border = F_HEAD, FILL_HEAD, BOX
    docs = [("Notes of each fraud discussion session (.docx)", "Engagement team", "Required"),
            ("Component fraud discussion submissions (.docx)", "Component auditors", "If group audit"),
            ("Known / suspected fraud incident log", "Client", "Required"),
            ("Whistleblower / ethics hotline log", "Client", "Required"),
            ("Prior-year fraud brainstorming memo", "Engagement team", "If recurring"),
            ("Minutes of audit committee discussions of fraud risk", "Client", "Expected")]
    for r, (d, who, req) in enumerate(docs, 2):
        ws.cell(row=r, column=1, value=d).font = F_BOLD
        ws.cell(row=r, column=2, value=who).font = F_BASE
        ws.cell(row=r, column=3, value=req).font = F_BASE
        c = ws.cell(row=r, column=4)
        c.fill, c.border = FILL_INPUT, BOX

    for sheet in wb.worksheets:
        ps = sheet.page_setup
        ps.orientation = "portrait" if sheet.title in ("README", "Prior-Year Memo Excerpt") else "landscape"
        ps.fitToWidth, ps.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.oddFooter.center.text = "&A - page &P of &N"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Build the blank Fraud Risk Brainstorming Input Package (.xlsx).")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    print(f"Wrote {build(p.parse_args(argv).out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
