"""Reporting module (5): shared deck builder (python-pptx), branded from config/firm-profile.json.

Extracted from the Review module's deck builder so every module's deck looks like one product.
    D = Deck(profile, footer="Company | FY | CCY | basis")
    tb, bullets, rect, new_slide, stat, chart, table = D.tb, D.bullets, D.rect, D.new_slide, D.stat, D.chart, D.table
    NAVY, TEAL, AMBER, INK, MUTED, TINT, WHITE = D.NAVY, D.TEAL, D.AMBER, D.INK, D.MUTED, D.TINT, D.WHITE
    ... build ...
    D.save(path)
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

import os
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt


def rgb(hex_):
    return RGBColor(int(hex_[0:2], 16), int(hex_[2:4], 16), int(hex_[4:6], 16))


# a:rPr children that must come after a:latin / a:ea / a:cs (ECMA-376 CT_TextCharacterProperties)
_AFTER_CS = ("sym", "hlinkClick", "hlinkMouseOver", "rtl", "extLst")


def complex_script(rpr, font):
    """Set the complex-script (Bangla) typeface on a run's a:rPr, in schema order."""
    cs = rpr.find(qn("a:cs"))
    if cs is None:
        cs = rpr.makeelement(qn("a:cs"), {})
        anchor = rpr.find(qn("a:ea")) if rpr.find(qn("a:ea")) is not None else rpr.find(qn("a:latin"))
        if anchor is not None:
            anchor.addnext(cs)
        else:
            later = next((c for c in rpr if c.tag.split("}")[-1] in _AFTER_CS), None)
            if later is not None:
                later.addprevious(cs)
            else:
                rpr.append(cs)
    cs.set("typeface", font)


class Deck:
    def __init__(self, profile, footer, lang=None):
        """lang: an i18n.Lang; Bangla sets the complex-script typeface (profile deck.bangla_font, default Nirmala UI)
        on every run when the deck is saved."""
        self.lang = lang
        self.bangla_font = profile["deck"].get("bangla_font", "Nirmala UI")
        p = profile["deck"]
        self.NAVY, self.TEAL, self.AMBER = rgb(p["primary"]), rgb(p["accent"]), rgb(p["highlight"])
        self.INK, self.MUTED, self.TINT, self.WHITE = rgb(p["ink"]), rgb(p["muted"]), rgb(p["tint"]), RGBColor(0xFF, 0xFF, 0xFF)
        self.DARK_TEXT, self.DARK_PANEL = rgb(p["dark_text"]), rgb(p["dark_panel"])
        self.SERIES = [self.NAVY, self.TEAL, rgb(p["series3"]), self.AMBER]
        self.HEAD, self.BODY = p["head_font"], p["body_font"]
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.BLANK = self.prs.slide_layouts[6]
        self.FOOT = footer
        self.count = [0]

    def tb(self, slide, x, y, w, h, text="", size=14, bold=False, color=None, font=None, align=PP_ALIGN.LEFT,
           anchor=MSO_ANCHOR.TOP, italic=False):
        color = self.INK if color is None else color
        font = self.BODY if font is None else font
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.05)
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = text
        f = r.font
        f.size, f.bold, f.italic, f.name, f.color.rgb = Pt(size), bold, italic, font, color
        return box

    def bullets(self, slide, x, y, w, h, items, size=14, color=None, space=8):
        color = self.INK if color is None else color
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        for i, it in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            lead, text = it if isinstance(it, tuple) else (None, it)
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.22)))
            pPr.set("indent", str(-Inches(0.22)))
            bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            pPr.append(bu)
            p.space_after = Pt(space)
            if lead:
                r = p.add_run()
                r.text = lead + " "
                r.font.bold, r.font.size, r.font.name, r.font.color.rgb = True, Pt(size), self.BODY, color
            r = p.add_run()
            r.text = text
            r.font.size, r.font.name, r.font.color.rgb = Pt(size), self.BODY, color
        return box

    def rect(self, slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
        s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        s.fill.solid()
        s.fill.fore_color.rgb = fill
        s.line.fill.background()
        s.shadow.inherit = False
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
            s.adjustments[0] = 0.08
        return s

    def new_slide(self, title, kicker=None, dark=False, notes=""):
        s = self.prs.slides.add_slide(self.BLANK)
        self.count[0] += 1
        if dark:
            bg = s.background.fill
            bg.solid()
            bg.fore_color.rgb = self.NAVY
        if title:
            self.tb(s, 0.6, 0.35, 12.1, 0.8, title, 30, True, self.WHITE if dark else self.NAVY, self.HEAD)
        if kicker:
            self.tb(s, 0.6, 1.1, 12.1, 0.5, kicker, 15, False, self.DARK_TEXT if dark else self.MUTED, self.BODY,
                    italic=True)
        self.tb(s, 0.6, 7.0, 10.8, 0.3, self.FOOT, 9, color=self.DARK_TEXT if dark else self.MUTED)
        self.tb(s, 12.1, 7.0, 0.7, 0.3, str(self.count[0]), 9, color=self.DARK_TEXT if dark else self.MUTED,
                align=PP_ALIGN.RIGHT)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    def stat(self, slide, x, y, w, h, value, label, fill=None, vcolor=None, lcolor=None, vsize=28):
        fill = self.TINT if fill is None else fill
        vcolor = self.NAVY if vcolor is None else vcolor
        lcolor = self.MUTED if lcolor is None else lcolor
        self.rect(slide, x, y, w, h, fill)
        self.tb(slide, x + 0.2, y + 0.15, w - 0.4, h * 0.55, value, vsize, True, vcolor, self.HEAD, anchor=MSO_ANCHOR.BOTTOM)
        self.tb(slide, x + 0.2, y + h * 0.6, w - 0.4, h * 0.4, label, 12, False, lcolor, self.BODY)

    def style_chart(self, ch, legend=True, labels=False, fmt='#,##0', pct_axis=False):
        ch.font.size, ch.font.name = Pt(11), self.BODY
        ch.font.color.rgb = self.MUTED
        if self.lang and self.lang.bn:
            complex_script(ch.font._rPr, self.bangla_font)
        ch.has_legend = legend
        if legend:
            ch.legend.position = XL_LEGEND_POSITION.BOTTOM
            ch.legend.include_in_layout = False
            ch.legend.font.size = Pt(11)
            if self.lang and self.lang.bn:
                complex_script(ch.legend.font._rPr, self.bangla_font)
        try:
            va = ch.value_axis
            va.has_major_gridlines = True
            va.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
            va.format.line.fill.background()
            va.tick_labels.number_format = fmt
            va.tick_labels.number_format_is_linked = False
            ch.category_axis.format.line.color.rgb = RGBColor(0xD1, 0xD5, 0xDB)
            ch.category_axis.has_major_gridlines = False
        except Exception:  # noqa: BLE001 - pie charts have no axes
            pass
        for i, s in enumerate(ch.plots[0].series):
            col = self.SERIES[i % len(self.SERIES)]
            if ch.chart_type in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS):
                s.format.line.color.rgb = col
                s.format.line.width = Pt(2.5)
                s.smooth = False
            else:
                s.invert_if_negative = False  # otherwise negative bars render hollow
                s.format.fill.solid()
                s.format.fill.fore_color.rgb = col
        has_neg = any(v is not None and v < 0 for s in ch.plots[0].series for v in s.values)
        if ch.chart_type == XL_CHART_TYPE.BAR_CLUSTERED or (has_neg and ch.chart_type in (
                XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.COLUMN_STACKED)):
            ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW  # keep labels clear of negative bars
        if labels:
            pl = ch.plots[0]
            pl.has_data_labels = True
            pl.data_labels.number_format = fmt
            pl.data_labels.number_format_is_linked = False
            pl.data_labels.font.size = Pt(11)
            pl.data_labels.font.color.rgb = self.INK

    def chart(self, slide, kind, cats, series, x, y, w, h, **kw):
        cd = CategoryChartData()
        cd.categories = cats
        for name, vals in series:
            cd.add_series(name, vals)
        gf = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        self.style_chart(gf.chart, **kw)
        return gf.chart

    def table(self, slide, x, y, w, rows, col_w, size=12, row_h=0.36, bold_rows=(), hdr=None, left_cols=(0,)):
        hdr = self.NAVY if hdr is None else hdr
        t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w),
                                   Inches(row_h * len(rows))).table
        for j, cw in enumerate(col_w):
            t.columns[j].width = Inches(cw)
        for i, row in enumerate(rows):
            t.rows[i].height = Inches(row_h)
            for j, v in enumerate(row):
                c = t.cell(i, j)
                c.margin_top = c.margin_bottom = Inches(0.03)
                c.fill.solid()
                c.fill.fore_color.rgb = hdr if i == 0 else (self.TINT if i % 2 == 0 else self.WHITE)
                p = c.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT if j in left_cols or not i else PP_ALIGN.RIGHT
                r = p.add_run()
                r.text = str(v)
                r.font.size, r.font.name = Pt(size), self.BODY
                r.font.bold = i == 0 or i in bold_rows
                r.font.color.rgb = self.WHITE if i == 0 else self.INK
        return t

    def stamp_note(self, slide, text, dark=False):
        """Small module-stamp line above the footer (attribution, design spec 4.3)."""
        return self.tb(slide, 0.6, 6.72, 12.1, 0.28, text, 8, color=self.DARK_TEXT if dark else self.MUTED, italic=True)

    def save(self, path):
        if self.lang and self.lang.bn:
            for slide in self.prs.slides:
                for el in slide._element.iter(qn("a:r")):
                    complex_script(el.get_or_add_rPr(), self.bangla_font)
                notes = slide.notes_slide if slide.has_notes_slide else None
                if notes is not None:
                    for el in notes._element.iter(qn("a:r")):
                        complex_script(el.get_or_add_rPr(), self.bangla_font)
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import brlib
        return brlib.safe_save(self.prs.save, path)
