"""Build the blank Risk Assessment Input Package that a firm sends to its client.

The tabs and column headings match the sample engagement's input package
(sample_engagement/Input/01_Risk_Assessment/), which is the layout the risk-assessment
skill reads. Added for real use: plain-language guidance on every tab, yellow input
cells, drop-down lists, a full ISA 315 (Revised 2019) questionnaire covering the eight
areas the memo needs, and a checklist of the documents that accompany the workbook.

    python -m audit_suite.risk_memo.build_input_template [--out PATH]

Default output: templates/01_Risk_Assessment/Risk_Assessment_Input_Package.xlsx
"""
from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

from audit_suite.core.paths import REPO_ROOT

DEFAULT_OUT = REPO_ROOT / "templates" / "01_Risk_Assessment" / "Risk_Assessment_Input_Package.xlsx"

NAVY = "1F3864"
F_BASE = Font(name="Arial", size=10)
F_BOLD = Font(name="Arial", size=10, bold=True)
F_HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
F_TITLE = Font(name="Arial", size=15, bold=True, color=NAVY)
F_SECTION = Font(name="Arial", size=11, bold=True, color=NAVY)
F_NOTE = Font(name="Arial", size=9, italic=True, color="5A6478")
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
FILL_SECTION = PatternFill("solid", fgColor="E8EEF8")
THIN = Side(style="thin", color="C9D2E3")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")

# The eight areas the memo maps the questionnaire to (docs: risk-assessment-memo-generator io-spec).
QUESTIONNAIRE: list[tuple[str, list[str]]] = [
    ("1. Entity & Environment", [
        "Describe the entity's principal business activities, products and services.",
        "List the main operating locations and any changes in the period.",
        "Describe significant customer concentrations (customers above 10% of revenue).",
        "Describe significant supplier concentrations or key inputs subject to price volatility.",
        "Describe the ownership structure and any related governance considerations (board, sponsor rights).",
        "Describe the regulatory environment, including any licences, inspections or regulatory correspondence in the period.",
        "Describe any litigation, claims or non-compliance with laws and regulations, actual or threatened.",
    ]),
    ("2. Objectives, Strategies & Business Risks", [
        "Describe the entity's strategy and objectives for the year, and any changes from the prior year.",
        "Describe any acquisitions, disposals, restructurings or new ventures in the period or planned.",
        "Describe known integration risks from any recent acquisition.",
        "Describe new or refinanced borrowing, and any equity transactions.",
        "What are the main business risks management has identified, and how are they monitored?",
        "List any new accounting standards or policies adopted, or significant changes in accounting estimates.",
    ]),
    ("3. Financial Performance Measurement", [
        "Are executive or management bonuses tied to financial metrics? If yes, describe the metrics and thresholds.",
        "Which key performance indicators are reported to the board, owners or lenders?",
        "Are budgets and forecasts prepared and compared with actual results? How are variances followed up?",
        "Are there debt covenants? List each covenant, the required level and the current headroom.",
        "Are there external targets or expectations (sponsor, analyst, grant conditions) the entity is measured against?",
    ]),
    ("4. Internal Control Components", [
        "Have prior-year control deficiencies been remediated? Describe the status of each.",
        "Describe the control environment: code of conduct, whistleblower hotline, tone at the top, oversight by those charged with governance.",
        "Describe the entity's risk assessment process: how business and financial reporting risks are identified and addressed.",
        "Is there an internal audit function? Describe its scope and the reports issued in the period.",
        "Describe any changes to key finance personnel or responsibilities in the period.",
        "Describe the period-end close and consolidation process, including who prepares and who reviews.",
        "How are manual journal entries, including top-side and consolidation entries, approved?",
    ]),
    ("5. IT Environment", [
        "Which systems are used for financial reporting at each entity? (Details go on the IT Environment Profile tab.)",
        "Were there new systems, upgrades or significant changes to systems in the period?",
        "Is any IT function or financial process outsourced to a service organisation? Name the provider and any SOC report available.",
        "How is user access to financial systems granted, reviewed and removed?",
        "Were there any cyber incidents, data breaches or system outages in the period?",
        "Which spreadsheets are relied on for financial reporting (consolidation, estimates, eliminations)?",
    ]),
    ("6. Related Parties", [
        "Provide an updated list of related parties and attach it. Note any new related parties in the period.",
        "List related-party transactions and balances in the period, with amounts.",
        "Were any related-party transactions outside the normal course of business? Describe them.",
        "How are related-party transactions identified, approved and recorded?",
    ]),
    ("7. Fraud Risk Factors", [
        "Is management under unusual pressure to meet financial targets, covenants or owner expectations?",
        "Are there any known, suspected or alleged frauds, including tips from the whistleblower hotline?",
        "Describe the main areas where management judgment or estimates could significantly affect results.",
        "Describe revenue recognition practices that involve judgment (bill-and-hold, side agreements, variable consideration, period-end sales).",
        "Have there been any instances of management overriding controls, or unusual journal entries near period end?",
        "How do those charged with governance oversee the risk of fraud?",
    ]),
    ("8. Going Concern", [
        "Are there conditions or events that may cast doubt on the entity's ability to continue as a going concern?",
        "Do cash-flow forecasts cover at least twelve months from the expected date of the financial statements? Attach them.",
        "Is the entity in compliance with all debt covenants? Are any breaches expected in the next twelve months?",
        "Are there financing facilities due for renewal, or dependence on continued support from owners or lenders?",
        "Describe management's plans for any going-concern conditions identified.",
    ]),
]

DOCUMENTS = [
    ("Engagement team discussion minutes", "Audit team", "Required",
     "Minutes of the team's risk and fraud discussion (ISA 315.16 / ISA 240.15). The memo is not drafted without them."),
    ("Prior-year audit file (or extract)", "Audit team", "Expected",
     "Prior significant risks, control deficiencies, misstatements and risk ratings."),
    ("Updated related-party list", "Client", "Expected", "Referenced in questionnaire section 6."),
    ("Cash-flow forecasts (twelve months)", "Client", "Expected", "Referenced in questionnaire section 8."),
    ("Board and audit committee minutes for the period", "Client", "Expected", "Used to corroborate business risks and fraud oversight."),
    ("Component auditor risk assessments", "Component auditors", "If group audit", "One per significant component."),
    ("Service organisation reports (SOC 1 / SOC 2)", "Client", "If used", "Include the coverage period and any bridge letter."),
    ("Specialist or expert reports (valuer, actuary, etc.)", "Client", "If used", "The specialist's full report, not only management's summary."),
    ("Internal audit reports issued in the period", "Client", "If any", ""),
    ("Industry or sector reports", "Audit team", "Expected", "Dated sources. Older than 18 months is flagged."),
]


def _header(ws, row: int, labels: list[str]) -> None:
    for col, label in enumerate(labels, 1):
        c = ws.cell(row=row, column=col, value=label)
        c.font, c.fill, c.alignment, c.border = F_HEAD, FILL_HEAD, WRAP, BOX


def _input(ws, row: int, col: int, value=None):
    c = ws.cell(row=row, column=col, value=value)
    c.font, c.fill, c.alignment, c.border = F_BASE, FILL_INPUT, WRAP, BOX
    return c


def _text(ws, row: int, col: int, value, font=F_BASE):
    c = ws.cell(row=row, column=col, value=value)
    c.font, c.alignment = font, WRAP
    return c


def _widths(ws, widths: dict[str, float]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def build(out: Path = DEFAULT_OUT) -> Path:
    wb = Workbook()

    # README ------------------------------------------------------------------------------------
    ws = wb.active
    ws.title = "README"
    _widths(ws, {"A": 110})
    lines = [
        ("Risk Assessment Input Package", F_TITLE),
        ("[Client name] - financial year ended [date]", F_BOLD),
        ("", None),
        ("WHAT THIS IS", F_SECTION),
        ("Your auditors use this workbook, together with the documents listed on the Documents Checklist tab, to plan the audit "
         "and assess the risks of material misstatement (ISA 315 (Revised 2019)).", F_BASE),
        ("", None),
        ("HOW TO FILL IT IN", F_SECTION),
        ("1. Complete every yellow cell. If a question doesn't apply, write 'Not applicable' and say why - please don't leave it blank.", F_BASE),
        ("2. Answer in your own words. Where you refer to a document, attach it and give its file name in the 'Supporting document' column.", F_BASE),
        ("3. Where different people answer different sections (for example, each subsidiary's controller), put their name and the "
         "date next to 'Prepared by' at the top of the section.", F_BASE),
        ("4. Use the Group Structure & Components tab only if the group has subsidiaries, joint ventures or branches.", F_BASE),
        ("5. Return this workbook and the documents on the Documents Checklist tab to the audit team by the agreed date.", F_BASE),
        ("", None),
        ("TABS", F_SECTION),
        ("Engagement Info - basic facts about the entity and the engagement.", F_BASE),
        ("Group Structure & Components - one row per entity in the group.", F_BASE),
        ("Materiality (Preliminary) - completed by the audit team, not the client.", F_BASE),
        ("Current-Yr Risk Questionnaire - questions in eight areas.", F_BASE),
        ("IT Environment Profile - one row per entity: systems, interfaces, spreadsheets, changes, cyber incidents.", F_BASE),
        ("Industry-Sector Data - sector risks, each with a dated source.", F_BASE),
        ("Documents Checklist - the documents that go with this workbook.", F_BASE),
        ("", None),
        ("Yellow cells are for your answers. Grey italic text is guidance.", F_NOTE),
    ]
    for i, (text, font) in enumerate(lines, 1):
        if text:
            _text(ws, i, 1, text, font)

    # Engagement Info -----------------------------------------------------------------------------
    ws = wb.create_sheet("Engagement Info")
    _widths(ws, {"A": 32, "B": 60, "C": 60})
    _header(ws, 1, ["Field", "Detail", "Guidance"])
    fields = [
        ("Client legal name", "As it appears in the financial statements."),
        ("Fiscal year end", "For example: December 31, 2026."),
        ("Reporting framework", "For example: IFRS, ASPE, PSAS, US GAAP, FRS 102. Must match Engagement_Settings.xlsx."),
        ("Group auditor jurisdiction", "Country of the group auditor and the auditing standards applied (for example: Canada - CAS). "
                                       "Must match Engagement_Settings.xlsx."),
        ("Ownership structure", "Main owners and percentages; private equity sponsor, parent company or public listing."),
        ("Engagement history", "New or continuing engagement, years with this firm, any auditor change."),
        ("Group structure", "Single entity, or parent plus subsidiaries / joint ventures (details on the Group Structure tab)."),
        ("Debt / covenants", "Main facilities, covenants and current headroom."),
        ("Materiality status", "Completed by the audit team: preliminary or final (see the Materiality tab)."),
        ("Package prepared by", "Name, role and date."),
    ]
    for r, (field, guide) in enumerate(fields, 2):
        _text(ws, r, 1, field, F_BOLD)
        _input(ws, r, 2)
        _text(ws, r, 3, guide, F_NOTE)
    ws.freeze_panes = "A2"

    # Group Structure & Components ------------------------------------------------------------------
    ws = wb.create_sheet("Group Structure & Components")
    heads = ["Entity Name", "Jurisdiction", "Functional Currency", "Ownership %", "Relationship",
             "FY Revenue (reporting currency equiv.)", "% of Consolidated Revenue",
             "Significant Component? (ISA 600 basis)", "Component Auditor", "Component Risk Input Status"]
    _header(ws, 1, heads)
    _widths(ws, {"A": 34, "B": 16, "C": 12, "D": 12, "E": 24, "F": 20, "G": 16, "H": 34, "I": 26, "J": 32})
    first, last = 2, 16
    for r in range(first, last + 1):
        for c in range(1, 11):
            if c == 7:
                cell = ws.cell(row=r, column=7, value=f'=IF(OR(F{r}="",$F${last + 1}=0),"",F{r}/$F${last + 1})')
                cell.number_format, cell.font, cell.border = "0.0%", F_BASE, BOX
            else:
                _input(ws, r, c)
    total = last + 1
    _text(ws, total, 1, "CONSOLIDATED TOTAL (revenue-generating entities only)", F_BOLD)
    t = ws.cell(row=total, column=6, value=f"=SUM(F{first}:F{last})")
    t.font, t.number_format = F_BOLD, "#,##0"
    for r in range(first, last + 1):
        ws.cell(row=r, column=6).number_format = "#,##0"
    rel = DataValidation(type="list", allow_blank=True, formula1='"Parent,Consolidated subsidiary,Equity-method investee,'
                                                                  'Joint operation,Branch / division,Other"')
    sig = DataValidation(type="list", allow_blank=True, formula1='"YES - individually financially significant,'
                                                                  'YES - specific risk of material misstatement,NO,N/A - parent entity"')
    for dv, col in ((rel, "E"), (sig, "H")):
        ws.add_data_validation(dv)
        dv.add(f"{col}{first}:{col}{last}")
    _text(ws, total + 2, 1, "Complete only for a group audit. One row per entity, including the parent, joint ventures and branches. "
                            "Significant components are designated by the audit team under ISA 600 (Revised): either individually "
                            "financially significant, or likely to include a specific risk of material misstatement. Use the "
                            "last column for any concern raised by a component auditor.", F_NOTE)
    ws.merge_cells(start_row=total + 2, start_column=1, end_row=total + 2, end_column=10)
    ws.row_dimensions[total + 2].height = 42
    ws.freeze_panes = "A2"

    # Materiality (Preliminary) -----------------------------------------------------------------------
    ws = wb.create_sheet("Materiality (Preliminary)")
    _widths(ws, {"A": 40, "B": 60, "C": 46})
    _text(ws, 1, 1, "STATUS: [Preliminary / Final] - completed by the audit team, not the client.", F_BOLD)
    _header(ws, 2, ["Item", "Value / Status", "Guidance"])
    items = [
        ("Overall (Group) Materiality", "Amount, benchmark and percentage (per the firm's methodology), and sign-off status."),
        ("Performance Materiality", "Amount and basis, or PENDING."),
        ("Component Materiality - [component name]", "One row per significant component. Add rows as needed."),
        ("Component Materiality - [component name]", ""),
        ("Clearly Trivial Threshold", "Amount, or PENDING."),
    ]
    for r, (item, guide) in enumerate(items, 3):
        _text(ws, r, 1, item, F_BOLD)
        _input(ws, r, 2)
        _text(ws, r, 3, guide, F_NOTE)
    _text(ws, 9, 1, "If materiality is not yet set, write PENDING. The memo then rates risks qualitatively and records the gap.", F_NOTE)
    ws.merge_cells("A9:C9")
    ws.freeze_panes = "A3"

    # Current-Yr Risk Questionnaire -------------------------------------------------------------------
    ws = wb.create_sheet("Current-Yr Risk Questionnaire")
    _widths(ws, {"A": 8, "B": 58, "C": 70, "D": 30})
    _text(ws, 1, 1, "Answer every question. If a question does not apply, write 'Not applicable' and say why. Where different "
                    "people answer different sections, put their name, role and date next to 'Prepared by'.", F_NOTE)
    ws.merge_cells("A1:D1")
    ws.row_dimensions[1].height = 28
    r = 3
    for title, questions in QUESTIONNAIRE:
        for c in range(1, 5):
            ws.cell(row=r, column=c).fill = FILL_SECTION
        _text(ws, r, 1, title, F_SECTION)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        _text(ws, r, 3, "Prepared by (name, role, date):", F_BOLD).alignment = Alignment(horizontal="right", vertical="top")
        _input(ws, r, 4)
        r += 1
        _header(ws, r, ["Q#", "Question", "Response", "Supporting document (file name)"])
        r += 1
        n = int(title.split(".")[0])
        for i, q in enumerate(questions, 1):
            _text(ws, r, 1, f"{n}.{i}", F_BOLD)
            _text(ws, r, 2, q)
            _input(ws, r, 3)
            _input(ws, r, 4)
            ws.row_dimensions[r].height = 45
            r += 1
        r += 1

    # IT Environment Profile ---------------------------------------------------------------------------
    ws = wb.create_sheet("IT Environment Profile")
    _header(ws, 1, ["Entity", "ERP / Core System", "Interfaces", "EUC / Spreadsheet Reliance",
                    "Last Significant IT Change", "Cyber Incidents (Period)"])
    _widths(ws, {"A": 30, "B": 30, "C": 32, "D": 38, "E": 32, "F": 40})
    for rr in range(2, 12):
        for c in range(1, 7):
            _input(ws, rr, c)
    _text(ws, 13, 1, "One row per entity. EUC = end-user computing: spreadsheets or databases outside the main system that are "
                     "used for financial reporting (for example a consolidation or elimination workbook). Describe how much "
                     "reliance is placed on them. If there were no cyber incidents, write 'None'.", F_NOTE)
    ws.merge_cells("A13:F13")
    ws.row_dimensions[13].height = 40
    ws.freeze_panes = "A2"

    # Industry-Sector Data -----------------------------------------------------------------------------
    ws = wb.create_sheet("Industry-Sector Data")
    _header(ws, 1, ["Segment / Entity", "Sector Risk Factor", "Detail", "Source", "Source date"])
    _widths(ws, {"A": 30, "B": 30, "C": 60, "D": 40, "E": 14})
    for rr in range(2, 12):
        for c in range(1, 6):
            _input(ws, rr, c)
        ws.cell(row=rr, column=5).number_format = "yyyy-mm-dd"
    _text(ws, 13, 1, "Usually completed by the audit team. Give every source and its date: sources older than 18 months are "
                     "flagged in the memo.", F_NOTE)
    ws.merge_cells("A13:E13")
    ws.freeze_panes = "A2"

    # Documents Checklist ------------------------------------------------------------------------------
    ws = wb.create_sheet("Documents Checklist")
    _header(ws, 1, ["Document", "Provided by", "Required?", "Provided? (Y/N/N/A)", "File name", "Notes"])
    _widths(ws, {"A": 46, "B": 18, "C": 16, "D": 16, "E": 40, "F": 60})
    yn = DataValidation(type="list", allow_blank=True, formula1='"Y,N,N/A"')
    ws.add_data_validation(yn)
    for rr, (doc, who, req, note) in enumerate(DOCUMENTS, 2):
        _text(ws, rr, 1, doc, F_BOLD)
        _text(ws, rr, 2, who)
        _text(ws, rr, 3, req)
        _input(ws, rr, 4)
        _input(ws, rr, 5)
        _text(ws, rr, 6, note, F_NOTE)
    yn.add(f"D2:D{len(DOCUMENTS) + 1}")
    _text(ws, len(DOCUMENTS) + 3, 1, "Put this workbook and every document in the engagement's Input/01_Risk_Assessment folder. "
                                     "Word, PDF or Excel are all fine.", F_NOTE)
    ws.merge_cells(start_row=len(DOCUMENTS) + 3, start_column=1, end_row=len(DOCUMENTS) + 3, end_column=6)
    ws.freeze_panes = "A2"

    # Print-ready: clients often print the questionnaire. Each tab is one page wide, landscape,
    # with its heading row repeated on every page.
    title_rows = {"Engagement Info": "1:1", "Group Structure & Components": "1:1", "Materiality (Preliminary)": "2:2",
                  "IT Environment Profile": "1:1", "Industry-Sector Data": "1:1", "Documents Checklist": "1:1"}
    for sheet in wb.worksheets:
        sheet.sheet_view.zoomScale = 100
        ps = sheet.page_setup
        ps.orientation = "portrait" if sheet.title == "README" else "landscape"
        ps.paperSize = sheet.PAPERSIZE_LETTER
        ps.fitToWidth, ps.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_margins.left = sheet.page_margins.right = 0.4
        sheet.oddFooter.center.text = "&A - page &P of &N"
        if sheet.title in title_rows:
            sheet.print_title_rows = title_rows[sheet.title]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Build the blank Risk Assessment Input Package (.xlsx).")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = p.parse_args(argv)
    print(f"Wrote {build(a.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
