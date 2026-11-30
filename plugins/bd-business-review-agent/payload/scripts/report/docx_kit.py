"""Reporting module (5): shared memo builder (python-docx), branded from config/firm-profile.json.

Extracted from the Review module's memo builder so every module's memo looks like one product.
    M = MemoDoc(profile)
    doc, para, bullet, table = M.doc, M.para, M.bullet, M.table
    ... build ...
    M.footer(["line 1", "stamp line"]); M.save(path)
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
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def rgb(hex_):
    return RGBColor(int(hex_[0:2], 16), int(hex_[2:4], 16), int(hex_[4:6], 16))


# w:rPr child order (ECMA-376): an element must be inserted after the last of these that precedes it
RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline", "shadow",
             "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing", "w", "kern",
             "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs",
             "em", "lang", "eastAsianLayout", "specVanish", "oMath"]


def _rpr_set(rpr, tag, attrs):
    """Set (or create, in schema order) a w:rPr child."""
    el = rpr.find(qn(f"w:{tag}"))
    if el is None:
        el = OxmlElement(f"w:{tag}")
        pos = RPR_ORDER.index(tag)
        prev = None
        for child in rpr:
            name = child.tag.split("}")[-1]
            if name in RPR_ORDER and RPR_ORDER.index(name) < pos:
                prev = child
        if prev is None:
            rpr.insert(0, el)
        else:
            prev.addnext(el)
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), v)
    return el


def complex_script(rpr, font):
    """Bangla is a complex script in Word: it uses the cs font, szCs, bCs and iCs, not the Latin ones. Mirror every
    Latin setting onto its complex-script twin and set the Bangla font."""
    _rpr_set(rpr, "rFonts", {"cs": font})
    for latin, cs in (("b", "bCs"), ("i", "iCs")):
        el = rpr.find(qn(f"w:{latin}"))
        if el is not None:
            _rpr_set(rpr, cs, {"val": el.get(qn("w:val")) or "1"})
    sz = rpr.find(qn("w:sz"))
    if sz is not None:
        _rpr_set(rpr, "szCs", {"val": sz.get(qn("w:val"))})
    _rpr_set(rpr, "lang", {"bidi": "bn-BD"})


class MemoDoc:
    def __init__(self, profile, lang=None):
        """lang: an i18n.Lang; Bangla sets the complex-script font (profile doc.bangla_font, default Nirmala UI)."""
        self.lang = lang
        self.bangla_font = profile["doc"].get("bangla_font", "Nirmala UI")
        p = profile["doc"]
        self.primary_hex = p["table_header"]
        self.NAVY = rgb(p["primary"])
        self.doc = doc = Document()
        sec = doc.sections[0]
        sec.left_margin = sec.right_margin = Cm(p.get("margin_cm", 2.2))
        st = doc.styles["Normal"]
        st.font.name, st.font.size = p["font"], Pt(p["size"])
        st.element.rPr.rFonts.set(qn("w:eastAsia"), p["font"])
        for lvl, size in ((1, 14), (2, 11.5)):
            h = doc.styles[f"Heading {lvl}"]
            h.font.name, h.font.size, h.font.color.rgb, h.font.bold = p["font"], Pt(size), self.NAVY, True
        if self.is_bn:
            for name in ("Normal", "Heading 1", "Heading 2", "List Bullet"):
                complex_script(doc.styles[name].element.get_or_add_rPr(), self.bangla_font)

    @property
    def is_bn(self):
        return bool(self.lang and self.lang.bn)

    def para(self, text="", bold=False, italic=False, size=None, after=4):
        p = self.doc.add_paragraph()
        if text:
            r = p.add_run(text)
            r.bold, r.italic = bold, italic
            if size:
                r.font.size = Pt(size)
        p.paragraph_format.space_after = Pt(after)
        return p

    def bullet(self, text, lead=None):
        p = self.doc.add_paragraph(style="List Bullet")
        if lead:
            p.add_run(lead).bold = True
        p.add_run(text if lead else text.lstrip())
        p.paragraph_format.space_after = Pt(2)
        return p

    @staticmethod
    def shade(cell, hex_):
        tcPr = cell._tc.get_or_add_tcPr()
        s = OxmlElement("w:shd")
        s.set(qn("w:val"), "clear")
        s.set(qn("w:color"), "auto")
        s.set(qn("w:fill"), hex_)
        tcPr.append(s)

    def table(self, headers, rows, widths=None, bold_rows=(), left=()):
        """left: column indexes kept left-aligned (text columns); other columns after the first are right-aligned."""
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            r = c.paragraphs[0].add_run(h)
            r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), RGBColor(0xFF, 0xFF, 0xFF)
            self.shade(c, self.primary_hex)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                r = cells[i].paragraphs[0].add_run(str(v))
                r.font.size = Pt(8.5)
                r.bold = ri in bold_rows
                if i and i not in left:
                    cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def cover(self, company, title, fields):
        self.para(company, bold=True, size=18, after=0).runs[0].font.color.rgb = self.NAVY
        self.para(title, bold=True, size=13, after=8)
        for k, v in fields:
            p = self.para(after=1)
            p.add_run(f"{k}: ").bold = True
            p.add_run(v)

    def footer(self, lines):
        """First line goes into the existing footer paragraph; later lines (e.g. the module stamp) are added."""
        for s in self.doc.sections:
            fp = s.footer.paragraphs[0]
            for i, line in enumerate(lines):
                p = fp if i == 0 else s.footer.add_paragraph()
                r = p.add_run(line)
                r.font.size = Pt(7)

    def save(self, path):
        import os
        import sys
        if self.is_bn:   # every run, including tables and footers
            parts = [self.doc.element.body] + [x for sec in self.doc.sections for x in (sec.footer._element, sec.header._element)]
            for part in parts:
                for r in part.iter(qn("w:r")):
                    rpr = r.find(qn("w:rPr"))
                    if rpr is None:
                        rpr = OxmlElement("w:rPr")
                        r.insert(0, rpr)
                    complex_script(rpr, self.bangla_font)
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import brlib
        return brlib.safe_save(self.doc.save, path)
