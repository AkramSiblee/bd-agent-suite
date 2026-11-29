#!/usr/bin/env python3
"""Build client deliverables (docx / pdf / xlsx / pptx) from one JSON spec.
Usage: python tools/io/build_output.py spec.json --formats docx,xlsx,pdf,pptx --out output --name label

Spec (all keys optional except title and sections; see tools/io/report_template.json):
{"title", "subtitle", "meta": {k: v},
 "cover": true, "toc": true,                       # cover page and table of contents (default on)
 "theme": {"primary": "#1F3864", "accent": "#2A9D8F", "firm": "Prepared by ...", "confidential": true},
 "kpis": [{"label", "value", "note"}],
 "sections": [{"heading", "callout", "paragraphs", "bullets",
               "table": {"columns", "rows", "total_row", "caption", "col_widths"},
               "chart": {"type": bar|grouped|stacked|line|pie, "title", "categories", "series": {name: [values]}, "unit"},
               "image": "path.png"}]}

Formatting built in: cover page (title, subtitle, client/year details, firm, confidential/draft notice), table of
contents (docx: Word TOC field pre-filled with the headings - right-click > Update field adds page numbers; pdf:
real page numbers), colour theme, running header (report title) and footer (confidential, draft notice, page X of
Y), KPI cards on the first section, shaded key-message callout with accent bar, styled tables (navy header that
repeats on each page, zebra rows, right-aligned numbers, bold shaded total row, optional column widths and caption),
charts with thousands separators and value labels, 16:9 slides (title, KPI, text, chart and table slides; long
tables continue on further slides), workbook with a Summary sheet and one formatted sheet per table (numbers stay
numeric, negatives in brackets, frozen header, fitted widths, charts embedded). With "cover": false the report
starts with a title block instead (the older layout)."""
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import json
import os
import re
import sys
import tempfile
from xml.sax.saxutils import escape

DRAFT = "Draft for review by a qualified professional (chartered accountant / tax lawyer)."
NAVY = "1F3864"
LIGHT = "DCE6F2"
DEF_THEME = {"primary": "#" + NAVY, "accent": "#2A9D8F", "firm": "", "confidential": True}
PAL = ["#1F3864", "#2A9D8F", "#E9C46A", "#E76F51", "#6C757D", "#8AB17D"]
ZEBRA = "F5F7FA"
CALLOUT_BG = "E8F5F3"
KPI_BG = "EEF3F8"
GREY = "555F6B"
PPT_TABLE_ROWS = 12


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt(v):
    if _num(v):
        return format(v, ",.0f") if float(v).is_integer() else format(v, ",.2f")
    return "" if v is None else str(v)


def _hex(h):
    return h.lstrip("#").upper()


def _rgb(h):
    h = _hex(h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def theme(spec):
    th = dict(DEF_THEME)
    th.update(spec.get("theme") or {})
    return th


def options(spec):
    """(cover, toc) switches. TOC only when there is a cover and more than one section."""
    cover = spec.get("cover", True) is not False
    toc = cover and spec.get("toc", True) is not False and len(spec.get("sections", [])) > 1
    return cover, toc


def _meta_lines(spec):
    return ["%s: %s" % (k.replace("_", " ").capitalize(), v) for k, v in spec.get("meta", {}).items()]


def _meta_pairs(spec):
    return [(k.replace("_", " ").capitalize(), str(v)) for k, v in spec.get("meta", {}).items()]


def _footer_text(spec, th):
    return ("Confidential  |  " if th.get("confidential") else "") + DRAFT


def chart_png(ch, path, th=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.ticker import FuncFormatter
    th = th or DEF_THEME
    pal = [th["primary"], th["accent"]] + PAL[2:]
    cats, ser, typ = ch["categories"], ch["series"], ch.get("type", "bar")
    unit = ch.get("unit", "")
    tick = lambda x, _: format(x, ",.0f")  # noqa: E731 - axis ticks without the unit (shown on the axis label)
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=180)
    names = list(ser)
    if typ == "pie":
        v = ser[names[0]]
        _, _, ats = ax.pie(v, labels=cats, autopct="%1.0f%%", colors=pal[:len(v)], startangle=90,
                           wedgeprops={"edgecolor": "white"})
        for a in ats:
            a.set_color("white")
            a.set_fontweight("bold")
        ax.axis("equal")
    elif typ == "line":
        for i, n in enumerate(names):
            ax.plot(cats, ser[n], marker="o", color=pal[i % len(pal)], label=n, linewidth=2)
    else:
        x = np.arange(len(cats))
        k = len(names)
        w = 0.8 / (1 if typ == "stacked" else max(k, 1))
        bottom = np.zeros(len(cats))
        for i, n in enumerate(names):
            v = np.array(ser[n], float)
            if typ == "stacked":
                ax.bar(x, v, 0.6, bottom=bottom, color=pal[i % len(pal)], label=n)
                bottom += v
            else:
                bars = ax.bar(x - 0.4 + w * (i + 0.5), v, w * 0.92, color=pal[i % len(pal)], label=n)
                ax.bar_label(bars, labels=[format(a, ",.0f") for a in v], fontsize=7, padding=2)
        if typ == "stacked":
            for xi, tot in zip(x, bottom):
                ax.annotate(format(tot, ",.0f"), (xi, tot), ha="center", va="bottom", fontsize=7)
        ax.set_xticks(x)
        ax.set_xticklabels(cats, fontsize=8.5)
    if typ != "pie":
        ax.spines[["top", "right"]].set_visible(False)
        ax.yaxis.set_major_formatter(FuncFormatter(tick))
        ax.grid(axis="y", alpha=0.25)
        ax.tick_params(labelsize=8)
        if unit:
            ax.set_ylabel(unit, fontsize=8.5)
        if len(names) > 1:
            ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=len(names))
    if ch.get("title"):
        ax.set_title(ch["title"], fontsize=11, fontweight="bold", loc="left", color=th["primary"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _images(spec, th, tmp):
    """Chart PNGs (or a given image) per section index."""
    out = {}
    for i, s in enumerate(spec["sections"]):
        if s.get("chart"):
            p = os.path.join(tmp, "c%d.png" % i)
            chart_png(s["chart"], p, th)
            out[i] = p
        elif s.get("image") and os.path.exists(s["image"]):
            out[i] = s["image"]
    return out


# ---------------------------------------------------------------- Word
def _shade(cell, hex_fill):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), _hex(hex_fill))
    tcpr.append(shd)


def _borders(tbl, color="BFC7D1", sides=("top", "left", "bottom", "right", "insideH", "insideV"), sz="4"):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    b = OxmlElement("w:tblBorders")
    for e in sides:
        x = OxmlElement("w:%s" % e)
        x.set(qn("w:val"), "single")
        x.set(qn("w:sz"), sz)
        x.set(qn("w:color"), _hex(color))
        b.append(x)
    tbl._tbl.tblPr.append(b)


def _cell_left_bar(cell, color, sz="24"):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tcpr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    x = OxmlElement("w:left")
    x.set(qn("w:val"), "single")
    x.set(qn("w:sz"), sz)
    x.set(qn("w:color"), _hex(color))
    b.append(x)
    tcpr.append(b)


def _field(par, code, size=None):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    r = par.add_run()
    for kind, val in (("begin", None), (None, code), ("separate", None), ("text", "1"), ("end", None)):
        if kind == "text":
            t = OxmlElement("w:t")
            t.text = val
            r._r.append(t)
        elif kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
            r._r.append(el)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = " %s " % val
            r._r.append(el)
    if size:
        r.font.size = size
    return r


def _repeat_header(row):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    trpr = row._tr.get_or_add_trPr()
    h = OxmlElement("w:tblHeader")
    h.set(qn("w:val"), "true")
    trpr.append(h)


def _docx_toc(d, headings, primary):
    """A Word TOC field whose cached result lists the headings (shown as is; Update field adds page numbers)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    p = d.add_paragraph()
    r = p.add_run("Contents")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(16), RGBColor(*_rgb(primary))
    note = d.add_paragraph()
    nr = note.add_run("Page numbers: in Word, right-click the list and choose Update Field.")
    nr.italic, nr.font.size = True, Pt(8)
    paras = [d.add_paragraph() for _ in headings]
    for p_, h in zip(paras, headings):
        p_.paragraph_format.space_after = Pt(4)
    first, last = paras[0], paras[-1]

    def fld(par, kind):
        run = OxmlElement("w:r")
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        run.append(el)
        par._p.append(run)

    fld(first, "begin")
    run = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = ' TOC \\o "1-1" \\h \\z \\u '
    run.append(it)
    first._p.append(run)
    fld(first, "separate")
    for p_, h in zip(paras, headings):
        rr = p_.add_run(h)
        rr.font.size = Pt(11)
    fld(last, "end")


def to_docx(spec, p):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Inches, Mm, Pt, RGBColor
    th = theme(spec)
    cover, toc = options(spec)
    P, A = RGBColor(*_rgb(th["primary"])), RGBColor(*_rgb(th["accent"]))
    G = RGBColor(*_rgb(GREY))
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(20)
    sec.top_margin, sec.bottom_margin = Mm(20), Mm(18)
    width = sec.page_width - sec.left_margin - sec.right_margin
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    st.paragraph_format.space_after = Pt(6)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    for n, sz in (("Title", 26), ("Heading 1", 15), ("Heading 2", 12.5)):
        h = d.styles[n]
        h.font.name, h.font.size, h.font.bold, h.font.color.rgb = "Calibri", Pt(sz), True, P
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia"):
            h.element.rPr.rFonts.set(qn(a), "Calibri")
    d.styles["Heading 1"].paragraph_format.space_before = Pt(16)
    d.styles["Heading 1"].paragraph_format.keep_with_next = True

    if cover:
        for _ in range(4):
            d.add_paragraph()
        bar = d.add_paragraph().add_run("━━━━━━━━━━")
        bar.font.color.rgb, bar.font.size = A, Pt(18)
        d.add_paragraph(spec["title"], style="Title")
        if spec.get("subtitle"):
            r = d.add_paragraph().add_run(spec["subtitle"])
            r.font.size, r.font.color.rgb = Pt(14), G
        d.add_paragraph()
        pairs = _meta_pairs(spec)
        if pairs:
            tb = d.add_table(rows=0, cols=2)
            tb.alignment = WD_TABLE_ALIGNMENT.LEFT
            for k, v in pairs:
                c = tb.add_row().cells
                c[0].paragraphs[0].add_run(k).bold = True
                c[1].text = v
                c[0].width, c[1].width = Inches(1.7), Inches(4.4)
            _borders(tb, "D5DAE0", sides=("insideH", "bottom"))
        if th.get("firm"):
            d.add_paragraph()
            r = d.add_paragraph().add_run(th["firm"])
            r.font.color.rgb, r.bold = G, True
        d.add_paragraph()
        r = d.add_paragraph().add_run(("CONFIDENTIAL - " if th.get("confidential") else "") + DRAFT)
        r.italic, r.font.size = True, Pt(9)
        d.add_page_break()
        if toc:
            _docx_toc(d, [s["heading"] for s in spec["sections"]], th["primary"])
            d.add_page_break()
    else:
        d.add_heading(spec["title"], 0)
        if spec.get("subtitle"):
            d.add_paragraph(spec["subtitle"])
        for line in _meta_lines(spec):
            d.add_paragraph(line).paragraph_format.space_after = Pt(0)
        d.add_paragraph(DRAFT).runs[0].italic = True

    tmp = tempfile.mkdtemp()
    imgs = _images(spec, th, tmp)
    for i, s in enumerate(spec["sections"]):
        d.add_heading(s["heading"], 1)
        if i == 0 and spec.get("kpis"):
            k = spec["kpis"]
            t = d.add_table(rows=1, cols=len(k))
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            for c, x in zip(t.rows[0].cells, k):
                _shade(c, KPI_BG)
                p0 = c.paragraphs[0]
                p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p0.add_run(str(x["value"]))
                r.bold, r.font.size, r.font.color.rgb = True, Pt(14), P
                p1 = c.add_paragraph()
                p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p1.add_run(x["label"])
                r.bold, r.font.size = True, Pt(8.5)
                if x.get("note"):
                    p2 = c.add_paragraph()
                    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    r = p2.add_run(x["note"])
                    r.font.size, r.font.color.rgb = Pt(7.5), G
            _borders(t, "FFFFFF", sz="12")
            d.add_paragraph()
        if s.get("callout"):
            box = d.add_table(rows=1, cols=1)
            c = box.rows[0].cells[0]
            _shade(c, CALLOUT_BG)
            _cell_left_bar(c, th["accent"])
            run = c.paragraphs[0].add_run("Key message: " + s["callout"])
            run.bold, run.font.color.rgb = True, P
            d.add_paragraph()
        for para in s.get("paragraphs", []):
            d.add_paragraph(para)
        for b in s.get("bullets", []):
            d.add_paragraph(b, style="List Bullet")
        tb = s.get("table")
        if tb:
            if tb.get("caption"):
                cp = d.add_paragraph()
                r = cp.add_run(tb["caption"])
                r.italic, r.font.size = True, Pt(9)
                cp.paragraph_format.keep_with_next = True
            ncol = len(tb["columns"])
            t = d.add_table(rows=1, cols=ncol)
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            _borders(t)
            cw = tb.get("col_widths")
            if not (cw and len(cw) == ncol):
                cw = [0.5 if ncol > 2 else 0.6] + [(0.5 if ncol > 2 else 0.4) / max(ncol - 1, 1)] * (ncol - 1)
            widths = [int(width * f / sum(cw)) for f in cw]
            t.autofit = False
            for col, w in zip(t.columns, widths):
                col.width = w
            for c, h, w in zip(t.rows[0].cells, tb["columns"], widths):
                _shade(c, th["primary"])
                r = c.paragraphs[0].add_run(str(h))
                r.bold, r.font.size, r.font.color.rgb = True, Pt(9.5), RGBColor(255, 255, 255)
                c.width = w
            _repeat_header(t.rows[0])
            last = len(tb["rows"]) - 1
            for ri, row in enumerate(tb["rows"]):
                cells = t.add_row().cells
                total = tb.get("total_row") and ri == last
                for c, v, w in zip(cells, row, widths):
                    c.width = w
                    r = c.paragraphs[0].add_run(_fmt(v))
                    r.font.size = Pt(9.5)
                    if _num(v):
                        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    if total:
                        r.bold = True
                        _shade(c, LIGHT)
                    elif ri % 2:
                        _shade(c, ZEBRA)
            d.add_paragraph()
        if i in imgs:
            d.add_picture(imgs[i], width=Inches(6.2))
            d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.add_paragraph(DRAFT).runs[0].italic = True

    for s_ in d.sections:
        s_.different_first_page_header_footer = cover
        hp = s_.header.paragraphs[0]
        hp.text = ""
        r = hp.add_run(spec["title"])
        r.font.size, r.font.color.rgb = Pt(8), G
        fp = s_.footer.paragraphs[0]
        fp.text = ""
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        client = spec.get("meta", {}).get("client")
        r = fp.add_run(((client + "  |  ") if client else "") + _footer_text(spec, th) + "   Page ")
        r.font.size = Pt(7.5)
        _field(fp, "PAGE", Pt(7.5))
        r = fp.add_run(" of ")
        r.font.size = Pt(7.5)
        _field(fp, "NUMPAGES", Pt(7.5))
    d.save(p)


# ---------------------------------------------------------------- Excel
def to_xlsx(spec, p):
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XI
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    th = theme(spec)
    P = _hex(th["primary"])
    hdr = PatternFill("solid", fgColor=P)
    thin = Side(style="thin", color="BFC7D1")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 48, 90
    ws["A1"] = spec["title"]
    ws["A1"].font = Font(bold=True, size=14, color=P)
    r = 2
    if spec.get("subtitle"):
        ws.cell(r, 1, spec["subtitle"]).font = Font(italic=True, color=GREY)
        r += 1
    for k, v in _meta_pairs(spec):
        ws.cell(r, 1, k).font = Font(bold=True)
        ws.cell(r, 2, v)
        r += 1
    ws.cell(r, 1, DRAFT).font = Font(italic=True)
    r += 2
    ws.cell(r, 1, "Headline figures").font = Font(bold=True, size=12, color=P)
    r += 1
    for k in spec.get("kpis", []):
        ws.cell(r, 1, k["label"]).font = Font(bold=True)
        c = ws.cell(r, 2, k["value"])
        c.font = Font(bold=True, color=P)
        c.alignment = Alignment(horizontal="left")
        if k.get("note"):
            ws.cell(r, 3, k["note"]).font = Font(italic=True, color=GREY)
        r += 1
    for s in spec["sections"]:
        texts = ([("Key message: " + s["callout"], True)] if s.get("callout") else []) + \
                [(t, False) for t in s.get("paragraphs", [])] + [("• " + b, False) for b in s.get("bullets", [])]
        if not texts:
            continue
        r += 1
        c = ws.cell(r, 1, s["heading"])
        c.font, c.fill = Font(bold=True, color="FFFFFF"), hdr
        ws.cell(r, 2).fill = hdr
        r += 1
        for t, bold in texts:
            c = ws.cell(r, 2, t)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.font = Font(bold=bold)
            ws.row_dimensions[r].height = max(15, 15 * (len(t) // 95 + 1))
            r += 1
    tmp = tempfile.mkdtemp()
    imgs = _images(spec, th, tmp)
    n = 0
    used = {"Summary"}
    for i, s in enumerate(spec["sections"]):
        tb = s.get("table")
        if not tb:
            continue
        n += 1
        nm = re.sub(r"[\[\]\*\?/\\:]", "", "%d %s" % (n, s["heading"]))[:31]
        k = 2
        while nm in used:
            nm = nm[:27] + "_%d" % k
            k += 1
        used.add(nm)
        w = wb.create_sheet(nm)
        w.sheet_view.showGridLines = False
        for ci, h in enumerate(tb["columns"], 1):
            x = w.cell(1, ci, h)
            x.font, x.fill, x.border = Font(bold=True, color="FFFFFF"), hdr, bd
            x.alignment = Alignment(wrap_text=True, vertical="center")
        last = len(tb["rows"]) + 1
        for ri, row in enumerate(tb["rows"], 2):
            for ci, v in enumerate(row, 1):
                x = w.cell(ri, ci, v)
                x.border = bd
                if _num(v):
                    x.number_format = "#,##0;(#,##0)" if float(v).is_integer() else "#,##0.00;(#,##0.00)"
                else:
                    x.alignment = Alignment(wrap_text=True, vertical="top")
                if tb.get("total_row") and ri == last:
                    x.font, x.fill = Font(bold=True), PatternFill("solid", fgColor=LIGHT)
                elif ri % 2 == 1:
                    x.fill = PatternFill("solid", fgColor=ZEBRA)
        for ci, h in enumerate(tb["columns"], 1):
            wd = max([len(str(h))] + [len(_fmt(rw[ci - 1])) for rw in tb["rows"] if ci - 1 < len(rw)])
            w.column_dimensions[L(ci)].width = min(60, max(14, wd + 3))
        w.freeze_panes = "A2"
        if i in imgs:
            im = XI(imgs[i])
            im.width, im.height = 560, 296
            w.add_image(im, "%s2" % L(len(tb["columns"]) + 2))
    for i, s in enumerate(spec["sections"]):
        if i in imgs and not s.get("table"):
            sh = wb.create_sheet(re.sub(r"[\[\]\*\?/\\:]", "", s["heading"])[:24] + " chart")
            im = XI(imgs[i])
            im.width, im.height = 640, 338
            sh.add_image(im, "B2")
    wb.save(p)


# ---------------------------------------------------------------- PDF
def to_pdf(spec, p):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate,
                                    Paragraph, Spacer, Table, TableStyle)
    from reportlab.platypus.tableofcontents import TableOfContents
    th = theme(spec)
    cover, toc = options(spec)
    Pc, Ac = colors.HexColor(th["primary"]), colors.HexColor(th["accent"])
    light = colors.HexColor("#" + LIGHT)
    grey = colors.HexColor("#" + GREY)
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=13, spaceAfter=4)
    bullet = ParagraphStyle("bl", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=2)
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=10.5, spaceAfter=0)
    cell_r = ParagraphStyle("cr", parent=cell, alignment=2)
    head = ParagraphStyle("h", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    h1 = ParagraphStyle("h1", parent=ss["Heading2"], fontSize=14, textColor=Pc, spaceBefore=10, spaceAfter=5)
    title_st = ParagraphStyle("t", parent=ss["Title"], fontSize=24, leading=29, textColor=Pc, alignment=0, spaceAfter=10)
    sub_st = ParagraphStyle("s", parent=body, fontSize=13, leading=16, textColor=grey, spaceAfter=14)
    cap = ParagraphStyle("cap", parent=body, fontName="Helvetica-Oblique", fontSize=8.5, textColor=grey)
    call = ParagraphStyle("call", parent=body, fontName="Helvetica-Bold", textColor=Pc)
    W, H = A4
    lm = rm = 18 * mm

    class Doc(BaseDocTemplate):
        def afterFlowable(self, f):
            if getattr(f, "_toc", None):
                self.notify("TOCEntry", (0, f._toc, self.page))

    class Counter:
        total = 0

    def deco_cover(c, doc):
        c.saveState()
        c.setFillColor(Pc)
        c.rect(0, H - 34 * mm, W, 34 * mm, fill=1, stroke=0)
        c.setFillColor(Ac)
        c.rect(0, H - 36 * mm, W, 2 * mm, fill=1, stroke=0)
        if th.get("firm"):
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 12)
            c.drawString(lm, H - 20 * mm, th["firm"])
        c.restoreState()

    def deco_body(c, doc):
        c.saveState()
        c.setFont("Helvetica", 7.5)
        c.setFillColor(grey)
        c.drawString(lm, H - 12 * mm, spec["title"][:110])
        c.setStrokeColor(Ac)
        c.setLineWidth(1)
        c.line(lm, H - 13.5 * mm, W - rm, H - 13.5 * mm)
        c.drawString(lm, 10 * mm, _footer_text(spec, th))
        tot = (" of %d" % Counter.total) if Counter.total else ""
        c.drawRightString(W - rm, 10 * mm, "Page %d%s" % (doc.page, tot))
        c.restoreState()

    def build(path):
        doc = Doc(path, pagesize=A4, leftMargin=lm, rightMargin=rm, topMargin=18 * mm, bottomMargin=18 * mm,
                  title=spec["title"])
        body_frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
        tpls = [PageTemplate("body", [body_frame], onPage=deco_body)]
        if cover:
            tpls.insert(0, PageTemplate("cover", [Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height - 30 * mm)],
                                        onPage=deco_cover, autoNextPageTemplate="body"))
        doc.addPageTemplates(tpls)
        width = doc.width
        story = []
        if cover:
            story += [Spacer(1, 40 * mm), Paragraph(escape(spec["title"]), title_st)]
            if spec.get("subtitle"):
                story.append(Paragraph(escape(spec["subtitle"]), sub_st))
            pairs = _meta_pairs(spec)
            if pairs:
                mt = Table([[Paragraph("<b>%s</b>" % escape(k), cell), Paragraph(escape(v), cell)] for k, v in pairs],
                           colWidths=[42 * mm, width - 42 * mm])
                mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#D5DAE0")),
                                        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
                story.append(mt)
            story += [Spacer(1, 18), Paragraph("<i>%s%s</i>" % ("CONFIDENTIAL - " if th.get("confidential") else "",
                                                               escape(DRAFT)), cap), PageBreak()]
            if toc:
                t_ = TableOfContents()
                t_.levelStyles = [ParagraphStyle("t0", fontName="Helvetica", fontSize=10.5, leading=18)]
                story += [Paragraph("Contents", h1), t_, PageBreak()]
        else:
            story.append(Paragraph(escape(spec["title"]), ParagraphStyle("tt", parent=title_st, fontSize=16, leading=20)))
            for line in _meta_lines(spec):
                story.append(Paragraph(escape(line), body))
            story.append(Paragraph("<i>%s</i>" % escape(DRAFT), body))
        tmp = tempfile.mkdtemp()
        imgs = _images(spec, th, tmp)
        for i, s in enumerate(spec["sections"]):
            hp = Paragraph(escape(s["heading"]), h1)
            hp._toc = s["heading"]
            story.append(hp)
            if i == 0 and spec.get("kpis"):
                k = spec["kpis"]
                row = [Paragraph('<para alignment="center"><font size="13" color="%s"><b>%s</b></font><br/>'
                                 '<font size="7.5"><b>%s</b></font>%s</para>'
                                 % (th["primary"], escape(str(x["value"])), escape(x["label"]),
                                    ('<br/><font size="7" color="#666666">%s</font>' % escape(x["note"])) if x.get("note") else ""),
                                 cell) for x in k]
                t = Table([row], colWidths=[width / len(k)] * len(k))
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#" + KPI_BG)),
                                       ("LINEAFTER", (0, 0), (-2, -1), 4, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                       ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
                story += [t, Spacer(1, 8)]
            if s.get("callout"):
                t = Table([[Paragraph("Key message: " + escape(s["callout"]), call)]], colWidths=[width])
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#" + CALLOUT_BG)),
                                       ("LINEBEFORE", (0, 0), (0, -1), 3, Ac), ("LEFTPADDING", (0, 0), (-1, -1), 9),
                                       ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
                story += [t, Spacer(1, 6)]
            for para in s.get("paragraphs", []):
                story.append(Paragraph(escape(para), body))
            for b in s.get("bullets", []):
                story.append(Paragraph(escape(b), bullet, bulletText="•"))
            tb = s.get("table")
            if tb:
                ncol = len(tb["columns"])
                cw = tb.get("col_widths")
                if cw and len(cw) == ncol:
                    widths = [width * f / sum(cw) for f in cw]
                else:
                    first = width * (0.5 if ncol > 2 else 0.6)
                    widths = [first] + [(width - first) / max(ncol - 1, 1)] * (ncol - 1)
                data = [[Paragraph(escape(str(h)), head) for h in tb["columns"]]]
                last = len(tb["rows"]) - 1
                for ri, row in enumerate(tb["rows"]):
                    total = tb.get("total_row") and ri == last
                    data.append([Paragraph(("<b>%s</b>" if total else "%s") % escape(_fmt(v)), cell_r if _num(v) else cell)
                                 for v in row])
                t = Table(data, colWidths=widths, repeatRows=1)
                style = [("BACKGROUND", (0, 0), (-1, 0), Pc), ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BFC7D1")),
                         ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                         ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
                for ri in range(2, len(data), 2):
                    style.append(("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#" + ZEBRA)))
                if tb.get("total_row"):
                    style.append(("BACKGROUND", (0, -1), (-1, -1), light))
                t.setStyle(TableStyle(style))
                blk = ([Paragraph(escape(tb["caption"]), cap)] if tb.get("caption") else []) + [Spacer(1, 3), t, Spacer(1, 8)]
                if len(data) < 10:
                    story.append(KeepTogether(([story.pop()] if story[-1] is hp else []) + blk))
                else:
                    story += blk
            if i in imgs:
                story += [Spacer(1, 4), Image(imgs[i], width=width * 0.9, height=width * 0.9 * 3.8 / 7.2), Spacer(1, 6)]
        story += [Spacer(1, 8), Paragraph("<i>%s</i>" % escape(DRAFT), body)]
        doc.multiBuild(story)
        return doc

    doc = build(p)
    Counter.total = doc.page  # second pass so the footer can say "Page X of Y"
    build(p)


# ---------------------------------------------------------------- PowerPoint
def to_pptx(spec, p):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt
    th = theme(spec)
    P, A = RGBColor(*_rgb(th["primary"])), RGBColor(*_rgb(th["accent"]))
    WHITE, G, INK = RGBColor(255, 255, 255), RGBColor(*_rgb(GREY)), RGBColor(0x22, 0x2B, 0x36)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]
    count = [1]

    def rect(sl, x, y, w, h, col, shape=MSO_SHAPE.RECTANGLE):
        s = sl.shapes.add_shape(shape, x, y, w, h)
        s.fill.solid()
        s.fill.fore_color.rgb = col
        s.line.fill.background()
        return s

    def text(sl, x, y, w, h, t, size=16, bold=False, col=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        tf = sl.shapes.add_textbox(x, y, w, h).text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        pr = tf.paragraphs[0]
        pr.alignment = align
        r = pr.add_run()
        r.text = t
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, "Calibri"
        r.font.color.rgb = col
        return tf

    def slide(title):
        sl = prs.slides.add_slide(blank)
        count[0] += 1
        rect(sl, 0, 0, W, Inches(0.14), P)
        rect(sl, 0, Inches(0.14), Inches(1.6), Inches(0.05), A)
        text(sl, Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.9), title, 26, True, P)
        text(sl, Inches(0.6), Inches(7.02), Inches(11), Inches(0.3),
             ("Confidential  |  " if th.get("confidential") else "") + "Draft for professional review  |  " + spec["title"][:70],
             9, False, G)
        text(sl, Inches(12), Inches(7.02), Inches(0.8), Inches(0.3), str(count[0]), 9, False, G, PP_ALIGN.RIGHT)
        return sl

    def callout(sl, y, h, t, size):
        rect(sl, Inches(0.6), y, Inches(12.1), h, RGBColor(*_rgb(CALLOUT_BG)))
        rect(sl, Inches(0.6), y, Inches(0.08), h, A)
        text(sl, Inches(0.85), y, Inches(11.7), h, "Key message: " + t, size, True, P, anchor=MSO_ANCHOR.MIDDLE)

    # title slide
    sl = prs.slides.add_slide(blank)
    rect(sl, 0, 0, W, H, P)
    rect(sl, Inches(0.8), Inches(3.55), Inches(1.8), Inches(0.07), A)
    text(sl, Inches(0.8), Inches(1.2), Inches(11.7), Inches(2.3), spec["title"], 36, True, WHITE, anchor=MSO_ANCHOR.BOTTOM)
    if spec.get("subtitle"):
        text(sl, Inches(0.8), Inches(3.8), Inches(11.5), Inches(0.8), spec["subtitle"], 20, False, RGBColor(0xDD, 0xE6, 0xEE))
    meta = _meta_lines(spec)
    tf = text(sl, Inches(0.8), Inches(4.7), Inches(11.5), Inches(1.8), meta[0] if meta else "", 14, False, RGBColor(0xBB, 0xC8, 0xD6))
    for line in meta[1:]:
        pr = tf.add_paragraph()
        r = pr.add_run()
        r.text = line
        r.font.size, r.font.color.rgb = Pt(14), RGBColor(0xBB, 0xC8, 0xD6)
    text(sl, Inches(0.8), Inches(6.6), Inches(11.5), Inches(0.5),
         (th["firm"] + "  |  " if th.get("firm") else "") + "Draft for professional review", 12, True, WHITE)

    if spec.get("kpis"):
        sl = slide("Headline figures")
        k = spec["kpis"]
        cw = int((W - Inches(1.2)) / len(k))
        for j, x in enumerate(k):
            bx = Inches(0.6) + cw * j
            rect(sl, bx, Inches(2.0), cw - Inches(0.2), Inches(2.4), RGBColor(*_rgb(KPI_BG)), MSO_SHAPE.ROUNDED_RECTANGLE)
            text(sl, bx, Inches(2.2), cw - Inches(0.2), Inches(1.1), str(x["value"]), 26, True, P, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
            text(sl, bx, Inches(3.3), cw - Inches(0.2), Inches(0.6), x["label"], 13, True, INK, PP_ALIGN.CENTER)
            if x.get("note"):
                text(sl, bx, Inches(3.85), cw - Inches(0.2), Inches(0.4), x["note"], 10, False, G, PP_ALIGN.CENTER)
        first_call = spec["sections"][0].get("callout") if spec["sections"] else None
        if first_call:
            callout(sl, Inches(5.1), Inches(1.0), first_call, 16)

    tmp = tempfile.mkdtemp()
    imgs = _images(spec, th, tmp)
    for i, s in enumerate(spec["sections"]):
        items = s.get("paragraphs", []) + s.get("bullets", [])
        call_txt = None if (i == 0 and spec.get("kpis")) else s.get("callout")  # first callout is on the KPI slide
        if items or call_txt:
            sl = slide(s["heading"])
            y = Inches(1.45)
            if call_txt:
                callout(sl, y, Inches(0.95), call_txt, 16)
                y += Inches(1.15)
            tf = sl.shapes.add_textbox(Inches(0.7), y, Inches(11.9), Inches(6.8) - y).text_frame
            tf.word_wrap = True
            size = 16 if sum(len(t) for t in items) < 650 else 13
            for j, t in enumerate(items):
                pr = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                r = pr.add_run()
                r.text = "•  " + t
                r.font.size, r.font.color.rgb = Pt(size), INK
                pr.space_after = Pt(6)
        if i in imgs:
            sl = slide(s["heading"] + " – chart")
            sl.shapes.add_picture(imgs[i], Inches(1.9), Inches(1.4), height=Inches(5.4))
        tb = s.get("table")
        if tb:
            rows_all = tb["rows"]
            chunks = [rows_all[k:k + PPT_TABLE_ROWS] for k in range(0, len(rows_all), PPT_TABLE_ROWS)] or [[]]
            ncol = len(tb["columns"])
            for ci_, rows in enumerate(chunks):
                label = s["heading"] + " – table" + (" (continued)" if ci_ else "")
                sl = slide(label)
                gt = sl.shapes.add_table(len(rows) + 1, ncol, Inches(0.6), Inches(1.45), W - Inches(1.2),
                                         Inches(0.42) * (len(rows) + 1)).table
                gt.columns[0].width = Inches(6.1 if ncol > 2 else 7.9)
                for c in range(1, ncol):
                    gt.columns[c].width = int((W - Inches(1.2) - gt.columns[0].width) / (ncol - 1))
                for c, h in enumerate(tb["columns"]):
                    cell = gt.cell(0, c)
                    cell.text = str(h)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = P
                    pr = cell.text_frame.paragraphs[0]
                    pr.font.size, pr.font.bold, pr.font.color.rgb = Pt(12), True, WHITE
                for r, row in enumerate(rows, 1):
                    is_total = tb.get("total_row") and ci_ == len(chunks) - 1 and r == len(rows)
                    for c, v in enumerate(row):
                        cell = gt.cell(r, c)
                        cell.text = _fmt(v)
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = RGBColor(*_rgb(LIGHT)) if is_total else (
                            RGBColor(*_rgb(ZEBRA)) if r % 2 == 0 else WHITE)
                        pr = cell.text_frame.paragraphs[0]
                        pr.font.size, pr.font.color.rgb = Pt(12), INK
                        pr.alignment = PP_ALIGN.RIGHT if _num(v) else PP_ALIGN.LEFT
                        pr.font.bold = bool(is_total)
    prs.save(p)


BUILD = {"docx": to_docx, "xlsx": to_xlsx, "pdf": to_pdf, "pptx": to_pptx}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--formats", default="docx,xlsx,pdf,pptx")
    ap.add_argument("--out", default="output")
    ap.add_argument("--name", default="report")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    os.makedirs(a.out, exist_ok=True)
    for f in a.formats.split(","):
        f = f.strip()
        if f not in BUILD:
            print("unknown format %r (use %s)" % (f, ",".join(BUILD)))
            return 1
        path = os.path.join(a.out, "%s.%s" % (a.name, f))
        BUILD[f](spec, path)
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
