"""Render a risk assessment memo JSON payload to a Word document.

Usage: python -m audit_suite.risk_memo.build_memo <data.json> <output.docx>

Expected JSON shape:
{
  "meta": {"client": str, "period": str, "prepared_by": str, "date": str},
  "sections": [
    {
      "title": str,
      "paragraphs": [str, ...],
      "tables": [{"headers": [str, ...], "rows": [[str, ...], ...],
                  "widths": [num, ...]}],   # optional; widths = relative column weights, e.g. [1, 4, 2]
      "sources": [str, ...]   # optional, e.g. "Questionnaire Q4", "Prior-year p.12"
    },
    ...
  ]
}

Sections are numbered in the order given — the caller (the skill's drafting
step) decides which io-spec sections to include/omit per the Step 0 triage,
so this script stays agnostic to which engagement type produced the data.

Citations render as inline "[n]" markers resolved against a per-section
"Sources:" line rather than native Word footnotes — python-docx has no
first-class footnote support, and hand-rolling the OOXML footnotes part is
fragile across Word/LibreOffice round-trips for marginal benefit over an
inline, equally traceable citation list.
"""
import json
import sys
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


def build_memo(data: dict, output_path: str, profile=None, scale=None) -> None:
    """profile / scale default to the firm's files in knowledge/firm/ (audit_suite.core.firm)."""
    from audit_suite.core.firm import load_profile, load_scale
    profile = profile or load_profile()
    scale = scale or load_scale()
    meta = data.get("meta", {})
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # Letterhead from the firm profile (knowledge/firm/Firm_Profile.xlsx)
    if profile.logo:
        doc.add_picture(str(profile.logo), width=Inches(1.6))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = name.add_run(profile.name)
    run.bold, run.font.size = True, Pt(14)
    for line in profile.address:
        p = doc.add_paragraph(line)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.runs[0].font.size = Pt(9)
    if profile.footer:
        section = doc.sections[0]
        fp = section.footer.paragraphs[0]
        fp.text = profile.footer
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.runs[0].font.size = Pt(8)

    doc.add_heading("Risk Assessment Memo", level=0)
    info = doc.add_table(rows=0, cols=2)
    for label, key in (("Client", "client"), ("Period", "period"),
                       ("Prepared by", "prepared_by"), ("Date", "date")):
        row = info.add_row().cells
        row[0].text = label
        row[1].text = str(meta.get(key, ""))
    row = info.add_row().cells
    row[0].text = "Risk rating scale"
    row[1].text = scale.version

    for i, section in enumerate(data.get("sections", []), start=1):
        doc.add_heading(f"{i}. {section['title']}", level=1)

        for para in section.get("paragraphs", []):
            doc.add_paragraph(para)

        for table_spec in section.get("tables", []):
            headers = table_spec["headers"]
            rows = table_spec["rows"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.style = "Light Grid Accent 1"
            # Optional "widths": relative column weights (e.g. [1, 3, 2]) scaled to the page width,
            # so wide tables don't wrap every column equally.
            weights = table_spec.get("widths")
            if weights and len(weights) == len(headers):
                page = doc.sections[-1]
                usable = page.page_width - page.left_margin - page.right_margin
                total = float(sum(weights))
                table.autofit = False
                col_widths = [int(usable * w / total) for w in weights]
            else:
                col_widths = None
            for cell, header in zip(table.rows[0].cells, headers):
                cell.text = str(header)
                cell.paragraphs[0].runs[0].bold = True
            for row_data in rows:
                cells = table.add_row().cells
                for cell, value in zip(cells, row_data):
                    cell.text = str(value)
            if col_widths:
                for row in table.rows:
                    for cell, w in zip(row.cells, col_widths):
                        cell.width = w

        sources = section.get("sources")
        if sources:
            p = doc.add_paragraph()
            run = p.add_run("Sources: " + "; ".join(sources))
            run.italic = True
            run.font.size = Pt(9)

    # Sign-off lines from the firm profile
    if profile.signoffs:
        doc.add_heading("Sign-off", level=1)
        signoff = doc.add_table(rows=1, cols=3)
        signoff.style = "Table Grid"
        for cell, h in zip(signoff.rows[0].cells, ("Role", "Name", "Date")):
            cell.text = h
            cell.paragraphs[0].runs[0].bold = True
        for title in profile.signoffs:
            cells = signoff.add_row().cells
            cells[0].text = title

    doc.save(output_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m audit_suite.risk_memo.build_memo <data.json> <output.docx>")
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        payload = json.load(f)
    build_memo(payload, sys.argv[2])
    print(f"Wrote {sys.argv[2]}")
