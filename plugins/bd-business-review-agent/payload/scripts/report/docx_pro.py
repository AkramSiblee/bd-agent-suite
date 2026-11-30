"""Professional Word layout for client-facing reports (business case, proposals): designed cover page, table of
contents, running header, "Page X of Y" footer, key-message callouts, numbered figures with sources, styled tables.

    D = ProDoc(firm_profile)
    D.cover_page(company, title, subtitle, tiles=[(value, label), ...], fields=[(k, v), ...], status="Draft")
    D.toc(); D.h1("1. Executive summary"); D.callout("key message"); D.body("text")
    D.figure(png, "Revenue and EBITDA", "Source: verified appraisal model"); D.grid(headers, rows, ...)
    D.running(header_text, footer_lines); D.save(path)
English only. Fields (contents, page numbers) are updated when the document is opened or exported to PDF.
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

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY, ACCENT, INK, MUTED, TINT, LINE = "0B2E4F", "2D5F95", "1F2937", "6B7280", "EEF3F6", "C9D3DF"


def rgb(h):
    return RGBColor.from_string(h.upper())


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:color"), "auto")
    s.set(qn("w:fill"), hex_)
    tcPr.append(s)


def borders(cell, **sides):
    """sides: top / bottom / left / right = (size_eighths_pt, hex) or None for none."""
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders")
        tcPr.append(b)
    for side in ("top", "left", "bottom", "right"):
        v = sides.get(side, "keep")
        if v == "keep":
            continue
        el = OxmlElement(f"w:{side}")
        if v is None:
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(v[0]))
            el.set(qn("w:color"), v[1])
        b.append(el)


def no_table_borders(t):
    tblPr = t._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        b.append(el)
    tblPr.append(b)


def cell_margins(t, top=60, bottom=60, left=100, right=100):
    tblPr = t._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(v))
        el.set(qn("w:type"), "dxa")
        m.append(el)
    tblPr.append(m)


def field(run, instr):
    for tag, text in (("begin", None), ("instr", instr), ("separate", None), ("text", "1"), ("end", None)):
        if tag == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        elif tag == "text":
            el = OxmlElement("w:t")
            el.text = text
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        run._r.append(el)


def keep_with_next(p):
    p.paragraph_format.keep_with_next = True


class ProDoc:
    def __init__(self, profile):
        self.prof = profile
        self.doc = doc = Document()
        sec = doc.sections[0]
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(2.0)
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.0)
        sec.header_distance = sec.footer_distance = Cm(1.0)
        self.width_cm = 17.0
        st = doc.styles["Normal"]
        st.font.name, st.font.size = "Calibri", Pt(10.5)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.line_spacing = 1.12
        for lvl, size, color in ((1, 16, NAVY), (2, 12.5, NAVY), (3, 11, INK)):
            h = doc.styles[f"Heading {lvl}"]
            h.font.name, h.font.size, h.font.bold, h.font.color.rgb = "Cambria", Pt(size), True, rgb(color)
            h.element.rPr.rFonts.set(qn("w:eastAsia"), "Cambria")
            h.paragraph_format.space_before = Pt(16 if lvl == 1 else 10)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
        self.fig_no = 0
        self.tab_no = 0

    # ------------------------------------------------------------------ cover and front matter
    def cover_page(self, company, title, subtitle, tiles=(), fields=(), status="", prepared_by=""):
        d = self.doc
        band = d.add_table(rows=1, cols=1)
        no_table_borders(band)
        band.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = band.rows[0].cells[0]
        c.width = Cm(self.width_cm)
        shade(c, NAVY)
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(70)
        r = p.add_run(company.upper())
        r.font.size, r.font.bold, r.font.color.rgb = Pt(11), True, rgb("CADCE8")
        r.font.name = "Calibri"
        p = c.add_paragraph()
        r = p.add_run(title)
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(28), True, rgb("FFFFFF"), "Cambria"
        p.paragraph_format.space_after = Pt(6)
        p = c.add_paragraph()
        r = p.add_run(subtitle)
        r.font.size, r.font.color.rgb = Pt(14), rgb("CADCE8")
        p.paragraph_format.space_after = Pt(60)
        if status:
            p = c.add_paragraph()
            r = p.add_run(f"  {status.upper()}  ")
            r.font.size, r.font.bold, r.font.color.rgb = Pt(8.5), True, rgb(NAVY)
            rPr = r._r.get_or_add_rPr()
            hl = OxmlElement("w:shd")
            hl.set(qn("w:val"), "clear")
            hl.set(qn("w:fill"), "F2B65A")
            rPr.append(hl)
            p.paragraph_format.space_after = Pt(18)
        d.add_paragraph().paragraph_format.space_after = Pt(10)
        if tiles:
            self.kpi_tiles(tiles)
        if fields:
            t = d.add_table(rows=0, cols=2)
            no_table_borders(t)
            cell_margins(t, 40, 40, 60, 60)
            for k, v in fields:
                row = t.add_row().cells
                row[0].width, row[1].width = Cm(4.2), Cm(12.8)
                rk = row[0].paragraphs[0].add_run(k)
                rk.font.size, rk.font.bold, rk.font.color.rgb = Pt(9), True, rgb(MUTED)
                rv = row[1].paragraphs[0].add_run(v)
                rv.font.size = Pt(9.5)
                for cc in row:
                    borders(cc, bottom=(4, LINE))
        if prepared_by:
            p = d.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            r = p.add_run(prepared_by)
            r.font.size, r.font.color.rgb, r.italic = Pt(8.5), rgb(MUTED), True
        self.page_break()

    def kpi_tiles(self, tiles, cols=None):
        cols = cols or len(tiles)
        t = self.doc.add_table(rows=1, cols=cols)
        no_table_borders(t)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell_margins(t, 120, 120, 120, 120)
        for i, (val, lab) in enumerate(tiles[:cols]):
            c = t.rows[0].cells[i]
            c.width = Cm(self.width_cm / cols)
            shade(c, TINT)
            borders(c, top=(18, ACCENT), left=(12, "FFFFFF"), right=(12, "FFFFFF"))
            p = c.paragraphs[0]
            r = p.add_run(val)
            r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(17 if cols <= 4 else 13), True, rgb(NAVY), "Cambria"
            p.paragraph_format.space_after = Pt(2)
            p2 = c.add_paragraph()
            r = p2.add_run(lab)
            r.font.size, r.font.color.rgb = Pt(8.5), rgb(MUTED)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def toc(self, title="Contents"):
        p = self.doc.add_paragraph()
        r = p.add_run(title)
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(16), True, rgb(NAVY), "Cambria"
        self._toc_para = self.doc.add_paragraph()   # filled in save(), so the .docx never opens with a blank page
        self.page_break()

    def _fill_toc(self):
        """Write the TOC field with the Heading 1 list already in its result, so the contents page lists the sections
        even before Word updates the field. Page numbers need Word's layout: the PDF export updates the field, and
        w:updateFields asks Word to update it when the .docx is opened."""
        from docx.text.paragraph import Paragraph
        heads = [p.text.strip() for p in self.doc.paragraphs
                 if p.style is not None and p.style.name == "Heading 1" and p.text.strip()]
        heads = heads or ["Right-click here and choose Update Field to build the contents."]
        first, self._toc_para = self._toc_para, None

        def add(p, kind, text=None):
            r = OxmlElement("w:r")
            if kind == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            elif kind == "text":
                rpr, sz = OxmlElement("w:rPr"), OxmlElement("w:sz")
                sz.set(qn("w:val"), "20")
                rpr.append(sz)
                r.append(rpr)
                el = OxmlElement("w:t")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), kind)
            r.append(el)
            p._p.append(r)

        add(first, "begin")
        add(first, "instr", 'TOC \\o "1-1" \\h \\z \\u')
        add(first, "separate")
        para = first
        for i, h in enumerate(heads):
            if i:
                nxt = OxmlElement("w:p")
                para._p.addnext(nxt)
                para = Paragraph(nxt, first._parent)
            para.paragraph_format.space_after = Pt(5)
            add(para, "text", h)
        add(para, "end")
        st = self.doc.settings.element
        if st.find(qn("w:updateFields")) is None:
            uf = OxmlElement("w:updateFields")
            uf.set(qn("w:val"), "true")
            st.append(uf)

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ------------------------------------------------------------------ running header / footer
    def running(self, header, footer_lines):
        for s in self.doc.sections:
            s.different_first_page_header_footer = True
            hp = s.header.paragraphs[0]
            r = hp.add_run(header)
            r.font.size, r.font.color.rgb = Pt(8), rgb(MUTED)
            pPr = hp._p.get_or_add_pPr()
            bd = OxmlElement("w:pBdr")
            b = OxmlElement("w:bottom")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), "4")
            b.set(qn("w:color"), LINE)
            bd.append(b)
            pPr.append(bd)
            fp = s.footer.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = fp.add_run("Page ")
            r.font.size = Pt(8)
            r2 = fp.add_run()
            r2.font.size = Pt(8)
            field(r2, "PAGE")
            r3 = fp.add_run(" of ")
            r3.font.size = Pt(8)
            r4 = fp.add_run()
            r4.font.size = Pt(8)
            field(r4, "NUMPAGES")
            for line in footer_lines:
                p = s.footer.add_paragraph()
                r = p.add_run(line)
                r.font.size, r.font.color.rgb = Pt(7), rgb(MUTED)
                p.paragraph_format.space_after = Pt(0)
            fpp = s.first_page_footer.paragraphs[0]
            r = fpp.add_run(footer_lines[-1] if footer_lines else "")
            r.font.size, r.font.color.rgb = Pt(7), rgb(MUTED)

    # ------------------------------------------------------------------ body
    def h1(self, text, new_page=False):
        if new_page:
            self.page_break()
        return self.doc.add_heading(text, 1)

    def h2(self, text):
        return self.doc.add_heading(text, 2)

    def body(self, text, italic=False, size=None, color=None, after=6):
        p = self.doc.add_paragraph()
        r = p.add_run(text)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = rgb(color)
        p.paragraph_format.space_after = Pt(after)
        return p

    def bullet(self, text, lead=None):
        p = self.doc.add_paragraph(style="List Bullet")
        if lead:
            p.add_run(lead + " ").bold = True
        p.add_run(text)
        p.paragraph_format.space_after = Pt(3)
        return p

    def callout(self, text, label="Key message"):
        t = self.doc.add_table(rows=1, cols=1)
        no_table_borders(t)
        cell_margins(t, 110, 110, 180, 140)
        c = t.rows[0].cells[0]
        c.width = Cm(self.width_cm)
        shade(c, TINT)
        borders(c, left=(36, ACCENT))
        p = c.paragraphs[0]
        r = p.add_run(label.upper())
        r.font.size, r.font.bold, r.font.color.rgb = Pt(7.5), True, rgb(ACCENT)
        p.paragraph_format.space_after = Pt(2)
        p = c.add_paragraph()
        r = p.add_run(text)
        r.font.size, r.font.bold, r.font.color.rgb = Pt(11), True, rgb(NAVY)
        p.paragraph_format.space_after = Pt(0)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def figure(self, path, caption, source="", width_cm=None):
        self.fig_no += 1
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        keep_with_next(p)
        p.add_run().add_picture(path, width=Cm(width_cm or self.width_cm))
        p.paragraph_format.space_after = Pt(2)
        cp = self.doc.add_paragraph()
        r = cp.add_run(f"Figure {self.fig_no}. ")
        r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), rgb(NAVY)
        r = cp.add_run(caption + (f"  Source: {source}" if source else ""))
        r.font.size, r.font.color.rgb = Pt(8.5), rgb(MUTED)
        cp.paragraph_format.space_after = Pt(10)

    def grid(self, headers, rows, widths=None, left=(0,), bold_rows=(), total_rows=(), caption=None, size=8.5,
             zebra=True):
        """Styled table: navy header, zebra rows, numbers right-aligned except columns in `left`."""
        if caption:
            self.tab_no += 1
            cp = self.doc.add_paragraph()
            keep_with_next(cp)
            r = cp.add_run(f"Table {self.tab_no}. ")
            r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), rgb(NAVY)
            r = cp.add_run(caption)
            r.font.size, r.font.color.rgb = Pt(8.5), rgb(MUTED)
            cp.paragraph_format.space_after = Pt(3)
        t = self.doc.add_table(rows=1, cols=len(headers))
        no_table_borders(t)
        cell_margins(t, 45, 45, 80, 80)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            shade(c, NAVY)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(h))
            r.bold, r.font.size, r.font.color.rgb = True, Pt(size), rgb("FFFFFF")
            if i not in left:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        trPr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trPr.append(th)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                p = cells[i].paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                r = p.add_run("" if v is None else str(v))
                r.font.size = Pt(size)
                r.bold = ri in bold_rows or ri in total_rows
                if i not in left:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                if zebra and ri % 2 == 1:
                    shade(cells[i], "F6F8FA")
                borders(cells[i], bottom=(4, LINE))
                if ri in total_rows:
                    borders(cells[i], top=(8, NAVY))
                    shade(cells[i], TINT)
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)
        return t

    def save(self, path):
        import os
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        if getattr(self, "_toc_para", None) is not None:
            self._fill_toc()
        self.doc.save(path)
        return path
