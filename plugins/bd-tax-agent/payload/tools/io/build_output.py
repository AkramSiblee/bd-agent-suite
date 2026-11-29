#!/usr/bin/env python3
"""Build client deliverables (docx / pdf / xlsx / pptx) from one JSON spec.
Usage: python tools/io/build_output.py spec.json --formats docx,xlsx,pdf,pptx --out output --name label

Spec: {"title", "meta": {...}, "kpis": [{"label","value"}], "sections": [{"heading", "callout", "paragraphs",
"bullets", "table": {"columns", "rows", "total_row"}, "chart": {"type": bar|grouped|stacked|line|pie,
"categories", "series": {name: [values]}, "unit"}}]}. See tools/io/report_template.json.

Formatting built in: title block with client/year details, KPI cards, shaded key-message callout, styled tables
(header row, right-aligned numbers, bold total row, page-width columns), charts with thousands separators,
"draft for review" notice, page numbers (docx/pdf), KPI and table slides (pptx), number formats (xlsx)."""
import argparse
import json
import os
import sys
import tempfile
from xml.sax.saxutils import escape

DRAFT = "Draft for review by a qualified professional (chartered accountant / tax lawyer)."
NAVY = "1F3864"
LIGHT = "DCE6F2"


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt(v):
    if _num(v):
        return format(v, ",.0f") if float(v).is_integer() else format(v, ",.2f")
    return str(v)


def _meta_lines(spec):
    return ["%s: %s" % (k.replace("_", " ").capitalize(), v) for k, v in spec.get("meta", {}).items()]


def chart_png(ch, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    cats, series = ch["categories"], ch["series"]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    n = len(series)
    w = 0.8 / max(n, 1)
    if ch.get("type") == "pie":
        name = next(iter(series))
        ax.pie(series[name], labels=cats, autopct="%1.0f%%")
    elif ch.get("type") == "line":
        for k, v in series.items():
            ax.plot(cats, v, marker="o", label=k)
        ax.legend()
    else:
        bottom = [0] * len(cats)
        for i, (k, v) in enumerate(series.items()):
            if ch.get("type") == "stacked":
                ax.bar(cats, v, bottom=bottom, label=k)
                bottom = [a + b for a, b in zip(bottom, v)]
            else:
                bars = ax.bar([j + i * w for j in range(len(cats))], v, w, label=k)
                ax.bar_label(bars, labels=[format(x, ",.0f") for x in v], fontsize=7)
        if ch.get("type") != "stacked":
            ax.set_xticks([j + w * (n - 1) / 2 for j in range(len(cats))])
            ax.set_xticklabels(cats)
        ax.legend(fontsize=8)
    if ch.get("type") != "pie":
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: format(x, ",.0f")))
        ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylabel(ch.get("unit", ""))
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------- Word
def _shade(cell, hex_fill):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def _page_number_footer(section, text):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    p = section.footer.paragraphs[0]
    p.text = text + "   Page "
    run = p.add_run()
    for kind, val in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = val
        run._r.append(el)


def to_docx(spec, p):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    d.add_heading(spec["title"], 0)
    for line in _meta_lines(spec):
        d.add_paragraph(line).paragraph_format.space_after = Pt(0)
    d.add_paragraph(DRAFT).runs[0].italic = True
    if spec.get("kpis"):
        t = d.add_table(rows=1, cols=len(spec["kpis"]))
        for c, k in zip(t.rows[0].cells, spec["kpis"]):
            _shade(c, LIGHT)
            c.paragraphs[0].text = ""
            r = c.paragraphs[0].add_run(k["label"])
            r.font.size = Pt(8.5)
            r2 = c.add_paragraph().add_run(str(k["value"]))
            r2.bold, r2.font.size = True, Pt(13)
            r2.font.color.rgb = RGBColor.from_string(NAVY)
    tmp = tempfile.mkdtemp()
    for i, s in enumerate(spec["sections"]):
        d.add_heading(s["heading"], 1)
        if s.get("callout"):
            box = d.add_table(rows=1, cols=1)
            _shade(box.rows[0].cells[0], LIGHT)
            run = box.rows[0].cells[0].paragraphs[0].add_run("Key message: " + s["callout"])
            run.bold = True
            d.add_paragraph()
        for para in s.get("paragraphs", []):
            d.add_paragraph(para)
        for b in s.get("bullets", []):
            d.add_paragraph(b, style="List Bullet")
        tb = s.get("table")
        if tb:
            t = d.add_table(rows=1, cols=len(tb["columns"]))
            t.style = "Table Grid"
            for c, h in zip(t.rows[0].cells, tb["columns"]):
                _shade(c, NAVY)
                r = c.paragraphs[0].add_run(str(h))
                r.bold, r.font.color.rgb = True, RGBColor(255, 255, 255)
            last = len(tb["rows"]) - 1
            for ri, row in enumerate(tb["rows"]):
                cells = t.add_row().cells
                for c, v in zip(cells, row):
                    r = c.paragraphs[0].add_run(_fmt(v))
                    if _num(v):
                        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    if tb.get("total_row") and ri == last:
                        r.bold = True
                        _shade(c, LIGHT)
            d.add_paragraph()
        if s.get("chart"):
            from docx.shared import Inches
            png = os.path.join(tmp, "c%d.png" % i)
            chart_png(s["chart"], png)
            d.add_picture(png, width=Inches(6))
    d.add_paragraph(DRAFT).runs[0].italic = True
    _page_number_footer(d.sections[0], spec.get("meta", {}).get("client", "") + " – " + DRAFT[:5])
    d.save(p)


# ---------------------------------------------------------------- Excel
def to_xlsx(spec, p):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.append([spec["title"]])
    ws["A1"].font = Font(bold=True, size=13)
    for line in _meta_lines(spec):
        ws.append([line])
    ws.append([DRAFT])
    ws.append([])
    ws.append(["Headline figures", ""])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    for k in spec.get("kpis", []):
        ws.append([k["label"], k["value"]])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 48, 28
    hdr_fill = PatternFill("solid", fgColor=NAVY)
    n = 0
    for s in spec["sections"]:
        tb = s.get("table")
        if not tb:
            continue
        n += 1
        w = wb.create_sheet(("%d %s" % (n, s["heading"]))[:31].replace("/", "-").replace(":", ""))
        w.append(tb["columns"])
        for c in w[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), hdr_fill
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for row in tb["rows"]:
            w.append(row)
        for r in w.iter_rows(min_row=2):
            for c in r:
                if _num(c.value):
                    c.number_format = "#,##0;(#,##0)"
                else:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
        if tb.get("total_row"):
            for c in w[w.max_row]:
                c.font = Font(bold=True)
        w.column_dimensions["A"].width = 60
        for col in "BCDEFG":
            w.column_dimensions[col].width = 22
    wb.save(p)


# ---------------------------------------------------------------- PDF
def to_pdf(spec, p):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    ss = getSampleStyleSheet()
    navy, light = colors.HexColor("#" + NAVY), colors.HexColor("#" + LIGHT)
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=12.5)
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=10.5)
    cell_r = ParagraphStyle("cr", parent=cell, alignment=2)
    head = ParagraphStyle("h", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    width = A4[0] - 36 * mm
    story = [Paragraph(escape(spec["title"]), ParagraphStyle("t", parent=ss["Title"], fontSize=16, textColor=navy))]
    for line in _meta_lines(spec):
        story.append(Paragraph(escape(line), body))
    story.append(Paragraph("<i>%s</i>" % escape(DRAFT), body))
    if spec.get("kpis"):
        k = spec["kpis"]
        row = [Paragraph("<font size=7.5>%s</font><br/><b><font size=11 color='#%s'>%s</font></b>"
                         % (escape(x["label"]), NAVY, escape(str(x["value"]))), cell) for x in k]
        t = Table([row], colWidths=[width / len(k)] * len(k))
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), light), ("BOX", (0, 0), (-1, -1), 0.5, navy),
                               ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [Spacer(1, 6), t]
    tmp = tempfile.mkdtemp()
    for i, s in enumerate(spec["sections"]):
        story += [Spacer(1, 8), Paragraph(escape(s["heading"]), ParagraphStyle("h2", parent=ss["Heading2"], textColor=navy))]
        if s.get("callout"):
            t = Table([[Paragraph("<b>Key message:</b> " + escape(s["callout"]), body)]], colWidths=[width])
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), light), ("BOX", (0, 0), (-1, -1), 0.8, navy),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
            story += [t, Spacer(1, 4)]
        for para in s.get("paragraphs", []):
            story.append(Paragraph(escape(para), body))
        for b in s.get("bullets", []):
            story.append(Paragraph(escape(b), body, bulletText="•"))
        tb = s.get("table")
        if tb:
            ncol = len(tb["columns"])
            first = width * (0.5 if ncol > 2 else 0.6)
            cw = [first] + [(width - first) / (ncol - 1)] * (ncol - 1)
            data = [[Paragraph(escape(str(h)), head) for h in tb["columns"]]]
            for row in tb["rows"]:
                data.append([Paragraph(escape(_fmt(v)), cell_r if _num(v) else cell) for v in row])
            t = Table(data, colWidths=cw, repeatRows=1)
            style = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), navy),
                     ("VALIGN", (0, 0), (-1, -1), "TOP")]
            if tb.get("total_row"):
                style += [("BACKGROUND", (0, -1), (-1, -1), light)]
                data[-1] = [Paragraph("<b>%s</b>" % escape(_fmt(v)), cell_r if _num(v) else cell) for v in tb["rows"][-1]]
                t = Table(data, colWidths=cw, repeatRows=1)
            t.setStyle(TableStyle(style))
            story += [Spacer(1, 4), t]
        if s.get("chart"):
            png = os.path.join(tmp, "c%d.png" % i)
            chart_png(s["chart"], png)
            story += [Spacer(1, 6), Image(png, width=width * 0.85, height=width * 0.85 / 2)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(18 * mm, 10 * mm, DRAFT)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, "Page %d" % doc.page)
        canvas.restoreState()

    SimpleDocTemplate(p, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=18 * mm).build(story, onFirstPage=footer, onLaterPages=footer)


# ---------------------------------------------------------------- PowerPoint
def to_pptx(spec, p):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    navy = RGBColor.from_string(NAVY)

    def title_slide(text):
        sl = prs.slides.add_slide(prs.slide_layouts[5])
        sl.shapes.title.text = text
        tt = sl.shapes.title
        tt.left, tt.top, tt.width, tt.height = Inches(0.6), Inches(0.4), Inches(12.1), Inches(0.9)
        sl.shapes.title.text_frame.paragraphs[0].font.size = Pt(28)
        return sl

    s0 = prs.slides.add_slide(prs.slide_layouts[0])
    s0.shapes.title.text = spec["title"]
    t0, sub0 = s0.shapes.title, s0.placeholders[1]
    t0.left, t0.top, t0.width, t0.height = Inches(0.8), Inches(1.6), Inches(11.7), Inches(1.9)
    sub0.left, sub0.top, sub0.width, sub0.height = Inches(0.8), Inches(3.8), Inches(11.7), Inches(2.6)
    sub = s0.placeholders[1].text_frame
    for j, line in enumerate(_meta_lines(spec) + ["Draft for professional review"]):
        pr = sub.paragraphs[0] if j == 0 else sub.add_paragraph()
        pr.text = line
        pr.font.size = Pt(14)
    if spec.get("kpis"):
        sl = title_slide("Headline figures")
        k = spec["kpis"]
        wdt = 12.3 / len(k)
        for j, x in enumerate(k):
            box = sl.shapes.add_textbox(Inches(0.5 + j * wdt), Inches(2.2), Inches(wdt - 0.2), Inches(2))
            tf = box.text_frame
            tf.word_wrap = True
            tf.text = x["label"]
            tf.paragraphs[0].font.size = Pt(14)
            pr = tf.add_paragraph()
            pr.text = str(x["value"])
            pr.font.size, pr.font.bold, pr.font.color.rgb = Pt(26), True, navy
    tmp = tempfile.mkdtemp()
    for i, s in enumerate(spec["sections"]):
        text = ([("Key message: " + s["callout"], True)] if s.get("callout") else []) + \
               [(t, False) for t in s.get("paragraphs", []) + s.get("bullets", [])]
        if text:
            sl = title_slide(s["heading"])
            tf = sl.shapes.add_textbox(Inches(0.6), Inches(1.5), Inches(12.1), Inches(5.4)).text_frame
            tf.word_wrap = True
            size = 18 if sum(len(t) for t, _ in text) < 600 else 14
            for j, (t, bold) in enumerate(text):
                pr = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                pr.text = ("" if bold else "• ") + t
                pr.font.size, pr.font.bold = Pt(size), bold
                pr.space_after = Pt(6)
        tb = s.get("table")
        if tb:
            sl = title_slide(s["heading"] + " – table")
            rows, cols = len(tb["rows"]) + 1, len(tb["columns"])
            shp = sl.shapes.add_table(rows, cols, Inches(0.5), Inches(1.5), Inches(12.3), Inches(0.4) * rows)
            tbl = shp.table
            tbl.columns[0].width = Inches(6.3 if cols > 2 else 8)
            for c in range(1, cols):
                tbl.columns[c].width = int((Inches(12.3) - tbl.columns[0].width) / (cols - 1))
            for c, h in enumerate(tb["columns"]):
                tbl.cell(0, c).text = str(h)
            for r, row in enumerate(tb["rows"], start=1):
                for c, v in enumerate(row):
                    tbl.cell(r, c).text = _fmt(v)
                    para = tbl.cell(r, c).text_frame.paragraphs[0]
                    para.font.size = Pt(12)
                    if tb.get("total_row") and r == rows - 1:
                        para.font.bold = True
        if s.get("chart"):
            sl = title_slide(s["heading"] + " – chart")
            png = os.path.join(tmp, "c%d.png" % i)
            chart_png(s["chart"], png)
            sl.shapes.add_picture(png, Inches(2.2), Inches(1.4), width=Inches(9))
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
        path = os.path.join(a.out, "%s.%s" % (a.name, f.strip()))
        BUILD[f.strip()](spec, path)
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
