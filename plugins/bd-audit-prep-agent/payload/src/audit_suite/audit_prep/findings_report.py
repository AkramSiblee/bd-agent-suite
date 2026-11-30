"""Findings Summary report — renders the assembled Audit Evidence Binder's
exception/finding tabs (tie-out breaks, JE Testing exceptions, SoD conflicts,
Confirmation exceptions, Variance Narrative flags) into a human-readable
.docx and .pdf for a reviewer who won't open the workbook.

Deterministic and reads-only: it takes an already-assembled binder xlsx (the
pipeline's single source of truth -- see binder_assembler.py) and re-renders
its finding tabs into two more portable formats. It does not recompute
anything, so it can never disagree with the binder it was generated from.

Usage:
    python -m audit_suite.audit_prep.findings_report --binder Output/08_Audit_Prep_Binder/Audit_Evidence_Binder.xlsx --out-dir Output/08_Audit_Prep_Binder
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

FINDING_SHEETS = {
    "JE Testing Exceptions": "JE_Testing_Exceptions",
    "SoD Conflicts": "SoD_Conflicts",
    "Confirmation Exceptions": "Confirmation_Exceptions",
    "Variance Narrative Flags": "Variance_Narratives",
}


@dataclass
class FindingsData:
    engagement_id: str = ""
    run_timestamp: str = ""
    module_status: list[tuple[str, str]] = field(default_factory=list)
    tie_out_overrides: list[dict] = field(default_factory=list)
    sections: dict[str, tuple[list[str], list[list[str]]]] = field(default_factory=dict)
    # sections[title] = (headers, rows) -- rows already stringified, in sheet order
    not_performed: dict[str, str] = field(default_factory=dict)
    # not_performed[title] = reason the binder wrote into that tab (module skipped for a missing input)


def _sheet_rows(ws) -> tuple[list[str], list[list[str]]]:
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return [], []
    headers = [str(h) if h is not None else "" for h in rows[0]]
    body = [["" if v is None else str(v) for v in r] for r in rows[1:]]
    return headers, body


def extract_findings(binder_path: Path) -> FindingsData:
    """Reads 00_Run_Manifest plus every sheet in FINDING_SHEETS out of an
    already-assembled binder workbook. Raises FileNotFoundError / KeyError
    with the underlying openpyxl message if the binder is missing a sheet
    it should have -- that's a real inconsistency worth surfacing, not
    something to silently paper over (CLAUDE.md principle 2)."""
    wb = openpyxl.load_workbook(binder_path, data_only=True)
    data = FindingsData()

    if "00_Run_Manifest_HALTED" in wb.sheetnames and "00_Run_Manifest" not in wb.sheetnames:
        manifest_sheet = "00_Run_Manifest_HALTED"
    else:
        manifest_sheet = "00_Run_Manifest"
    ws = wb[manifest_sheet]
    data.engagement_id = ws["B3"].value or ""
    data.run_timestamp = ws["B4"].value or "" if manifest_sheet == "00_Run_Manifest" else ""

    row = 1
    in_module_status = False
    in_overrides = False
    override_headers: list[str] = []
    for r in ws.iter_rows(values_only=True):
        label = r[0]
        if label == "Module status":
            in_module_status, in_overrides = True, False
            continue
        if label == "Tie-out overrides (fail-closed exceptions)" or (
            isinstance(label, str) and label.startswith("Tie-out overrides supplied")
        ):
            in_module_status, in_overrides = False, True
            override_headers = []
            continue
        if in_overrides and not override_headers and label == "account_number":
            override_headers = [v for v in r if v]
            continue
        if in_module_status and label:
            data.module_status.append((str(label), str(r[1]) if r[1] is not None else ""))
        elif in_overrides and label and override_headers:
            data.tie_out_overrides.append(dict(zip(override_headers, r[: len(override_headers)])))
        elif in_overrides and label and manifest_sheet == "00_Run_Manifest_HALTED":
            # halted-manifest override rows are just (account_number, "reason: ... (authorized by ...)")
            data.tie_out_overrides.append({"account_number": label, "detail": r[1]})

    for title, sheet_name in FINDING_SHEETS.items():
        if sheet_name in wb.sheetnames:
            headers, rows = _sheet_rows(wb[sheet_name])
            if rows and rows[0] and rows[0][0].startswith("NOT PERFORMED"):
                data.not_performed[title] = rows[0][0]
                rows = []
            data.sections[title] = (headers, rows)

    return data


def write_docx(data: FindingsData, out_path: Path) -> Path:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    title = doc.add_heading("Findings Summary", level=0)

    meta = doc.add_paragraph()
    meta.add_run(f"Engagement: {data.engagement_id}\n").bold = True
    if data.run_timestamp:
        meta.add_run(f"Run timestamp (UTC): {data.run_timestamp}\n")

    if data.tie_out_overrides:
        doc.add_heading("Tie-Out Overrides / Breaks", level=1)
        keys = sorted({k for o in data.tie_out_overrides for k in o.keys()})
        table = doc.add_table(rows=1, cols=len(keys))
        table.style = "Light Grid Accent 1"
        for c, k in enumerate(keys):
            table.rows[0].cells[c].text = k
        for o in data.tie_out_overrides:
            cells = table.add_row().cells
            for c, k in enumerate(keys):
                cells[c].text = "" if o.get(k) is None else str(o.get(k))

    for title_text, (headers, rows) in data.sections.items():
        doc.add_heading(title_text, level=1)
        if title_text in data.not_performed:
            doc.add_paragraph().add_run(data.not_performed[title_text]).bold = True
            continue
        if not rows:
            doc.add_paragraph("No items flagged.").italic = True
            continue
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Light Grid Accent 1"
        for c, h in enumerate(headers):
            run = table.rows[0].cells[c].paragraphs[0].add_run(h)
            run.bold = True
        for row in rows:
            cells = table.add_row().cells
            for c, val in enumerate(row):
                cells[c].text = val

    doc.add_heading("Module Run Status", level=1)
    if data.module_status:
        table = doc.add_table(rows=1, cols=2)
        table.style = "Light Grid Accent 1"
        table.rows[0].cells[0].text = "Module"
        table.rows[0].cells[1].text = "Status"
        for module, status in data.module_status:
            cells = table.add_row().cells
            cells[0].text = module
            cells[1].text = status

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path


def write_pdf(data: FindingsData, out_path: Path) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

    styles = getSampleStyleSheet()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out_path), pagesize=landscape(LETTER),
                             topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                             leftMargin=0.5 * inch, rightMargin=0.5 * inch)
    story = [
        Paragraph("Findings Summary", styles["Title"]),
        Paragraph(f"<b>Engagement:</b> {data.engagement_id}", styles["Normal"]),
    ]
    if data.run_timestamp:
        story.append(Paragraph(f"<b>Run timestamp (UTC):</b> {data.run_timestamp}", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    def _table(headers, rows):
        col_count = len(headers)
        avail_width = landscape(LETTER)[0] - 1 * inch
        col_width = avail_width / col_count
        wrapped = [[Paragraph(str(h), styles["Normal"]) for h in headers]]
        for r in rows:
            wrapped.append([Paragraph(str(v), styles["Normal"]) for v in r])
        t = Table(wrapped, colWidths=[col_width] * col_count, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3864")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D9D9D9")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")]),
        ]))
        return t

    if data.tie_out_overrides:
        story.append(Paragraph("Tie-Out Overrides / Breaks", styles["Heading1"]))
        keys = sorted({k for o in data.tie_out_overrides for k in o.keys()})
        rows = [[("" if o.get(k) is None else str(o.get(k))) for k in keys] for o in data.tie_out_overrides]
        story.append(_table(keys, rows))
        story.append(Spacer(1, 0.25 * inch))

    for title_text, (headers, rows) in data.sections.items():
        story.append(Paragraph(title_text, styles["Heading1"]))
        if title_text in data.not_performed:
            story.append(Paragraph(f"<b>{data.not_performed[title_text]}</b>", styles["Normal"]))
        elif not rows:
            story.append(Paragraph("<i>No items flagged.</i>", styles["Normal"]))
        else:
            story.append(_table(headers, rows))
        story.append(Spacer(1, 0.25 * inch))

    story.append(Paragraph("Module Run Status", styles["Heading1"]))
    if data.module_status:
        story.append(_table(["Module", "Status"], data.module_status))

    doc.build(story)
    return out_path


def generate_findings_report(binder_path: Path, out_dir: Path,
                              basename: str = "findings_summary") -> tuple[Path, Path]:
    data = extract_findings(Path(binder_path))
    out_dir = Path(out_dir)
    docx_path = write_docx(data, out_dir / f"{basename}.docx")
    pdf_path = write_pdf(data, out_dir / f"{basename}.pdf")
    return docx_path, pdf_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render a findings summary (.docx + .pdf) from an assembled binder.")
    parser.add_argument("--binder", default="outputs/audit_evidence_binder.xlsx", type=Path)
    parser.add_argument("--out-dir", default="outputs", type=Path)
    parser.add_argument("--basename", default="findings_summary")
    args = parser.parse_args(argv)

    docx_path, pdf_path = generate_findings_report(args.binder, args.out_dir, args.basename)
    print(f"Findings summary written to: {docx_path}")
    print(f"Findings summary written to: {pdf_path}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
