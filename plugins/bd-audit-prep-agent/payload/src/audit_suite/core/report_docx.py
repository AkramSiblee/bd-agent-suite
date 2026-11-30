"""Shared building blocks for the Word findings report every module writes beside its spreadsheet.

Each module keeps its own report module (what to say); this one only knows how to lay it out: title block, headings,
tables with a navy header row, bullets, a landscape section, the knowledge-register basis line and the sign-off table.
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from audit_suite.core.firm import load_profile
from audit_suite.core.paths import REPO_ROOT

NAVY = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x5A, 0x64, 0x78)


def register_basis(row_prefix: str) -> tuple[str, str, str]:
    """(last full review date, next review due, status column of the register row starting with row_prefix)."""
    try:
        text = (REPO_ROOT / "knowledge" / "REGISTER.md").read_text(encoding="utf-8")
    except OSError:
        return "not found", "", "knowledge register not found"
    m = re.search(r"Last full review: \*\*(\d{4}-\d{2}-\d{2})\*\*.*?Next review due: \*\*(\d{4}-\d{2}-\d{2})\*\*", text)
    row = next((ln for ln in text.splitlines() if ln.startswith(f"| {row_prefix}")), "")
    cells = [c.strip() for c in row.strip("|").split("|")] if row else []
    status = (cells[3] if len(cells) > 3 else "not recorded").replace("**", "")
    return (m.group(1), m.group(2), status) if m else ("not recorded", "", status)


class Report:
    """A portrait A4/Letter Word document with the suite's report styling."""

    def __init__(self, title: str, subtitle: str, draft_note: str):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.left_margin = sec.right_margin = Cm(2)
        # The body-level section is always the LAST one, so keep the portrait size before adding sections.
        self._w, self._h = sec.page_width, sec.page_height
        st = self.doc.styles["Normal"]
        st.font.name, st.font.size = "Calibri", Pt(10)
        self.firm = load_profile()
        p = self.doc.add_paragraph()
        r = p.add_run(self.firm.name if not self.firm.name.startswith("[") else "Audit working paper")
        r.font.size, r.font.color.rgb = Pt(9), GREY
        t = self.doc.add_paragraph().add_run(title)
        t.bold, t.font.size, t.font.color.rgb = True, Pt(18), NAVY
        self.doc.add_paragraph().add_run(subtitle).font.color.rgb = GREY
        d = self.doc.add_paragraph().add_run(draft_note)
        d.italic, d.font.size = True, Pt(9)

    def heading(self, text: str, level: int = 1):
        h = self.doc.add_heading(text, level=level)
        for r in h.runs:
            r.font.color.rgb = NAVY
        return h

    def para(self, text: str, size: float | None = None):
        p = self.doc.add_paragraph(text)
        if size:
            for r in p.runs:
                r.font.size = Pt(size)
        return p

    def bullet(self, text: str, bold_prefix: str | None = None):
        p = self.doc.add_paragraph(style="List Bullet")
        if bold_prefix:
            p.add_run(bold_prefix).bold = True
        p.add_run(text)
        p.paragraph_format.space_after = Pt(2)
        return p

    def table(self, headers, rows, widths_cm):
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            run = c.paragraphs[0].add_run(h)
            run.bold, run.font.size, run.font.color.rgb = True, Pt(8.5), RGBColor(0xFF, 0xFF, 0xFF)
            tc = c._tc.get_or_add_tcPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), "1F3864")
            tc.append(shd)
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].paragraphs[0].add_run("" if v is None else str(v)).font.size = Pt(8.5)
        # Word and LibreOffice honour widths only with autofit off and the grid columns set as well as the cells.
        t.autofit = False
        for i, w in enumerate(widths_cm):
            t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
        self.doc.add_paragraph()
        return t

    def landscape(self):
        s = self.doc.add_section()
        s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width, s.page_height = self._h, self._w
        s.left_margin = s.right_margin = Cm(2)

    def portrait(self):
        s = self.doc.add_section()
        s.orientation = WD_ORIENT.PORTRAIT
        s.page_width, s.page_height = self._w, self._h
        s.left_margin = s.right_margin = Cm(2)

    def signoff(self):
        self.heading("Review", 2)
        self.table(["Role", "Name", "Date"],
                   [(s, "", "") for s in (self.firm.signoffs or ["Prepared by", "Reviewed by"])], [5, 7, 4])

    def save(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(path)
        return path
