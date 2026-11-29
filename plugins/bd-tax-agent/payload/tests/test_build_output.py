import copy
import importlib.util
import json
import os
import tempfile

_root = os.path.join(os.path.dirname(__file__), "..")
_spec = importlib.util.spec_from_file_location("build_output", os.path.join(_root, "tools", "io", "build_output.py"))
bo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bo)


def _sample():
    return json.load(open(os.path.join(_root, "tools", "io", "sample_spec.json"), encoding="utf-8"))


def _docx_text(p):
    from docx import Document
    d = Document(p)
    body = "\n".join(x.text for x in d.paragraphs)
    tables = "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
    sec = d.sections[0]
    foot_xml = sec.footer._element.xml
    return body, tables, sec, foot_xml


def test_all_formats_build_from_sample_spec():
    spec = _sample()
    out = tempfile.mkdtemp()
    for fmt, fn in bo.BUILD.items():
        p = os.path.join(out, "t." + fmt)
        fn(spec, p)
        assert os.path.getsize(p) > 5000, fmt


def test_number_formatting():
    assert bo._fmt(1377000) == "1,377,000" and bo._fmt(-154200) == "-154,200" and bo._fmt(0.5) == "0.50"
    assert bo._fmt(None) == "" and bo._fmt("x") == "x"


def test_docx_cover_toc_header_footer():
    p = os.path.join(tempfile.mkdtemp(), "r.docx")
    spec = _sample()
    bo.to_docx(spec, p)
    body, tables, sec, foot = _docx_text(p)
    assert "Contents" in body and bo.DRAFT in body
    assert all(s["heading"] in body for s in spec["sections"])
    assert "Assessment year" in tables and "2026-27" in tables          # cover meta table
    assert sec.different_first_page_header_footer                         # no header/footer on the cover
    assert "PAGE" in foot and "NUMPAGES" in foot and "Confidential" in foot
    assert spec["title"] in sec.header.paragraphs[0].text
    from docx import Document
    xml = Document(p).element.xml
    assert "TOC \\o" in xml


def test_cover_and_toc_switch_off():
    spec = _sample()
    spec["cover"] = False
    p = os.path.join(tempfile.mkdtemp(), "r.docx")
    bo.to_docx(spec, p)
    body, _, sec, _ = _docx_text(p)
    assert "Contents" not in body and not sec.different_first_page_header_footer
    assert bo.options(spec) == (False, False)
    spec2 = _sample()
    spec2["toc"] = False
    assert bo.options(spec2) == (True, False)
    assert bo.options(_sample()) == (True, True)


def test_pdf_cover_toc_and_page_x_of_y():
    import pymupdf
    p = os.path.join(tempfile.mkdtemp(), "r.pdf")
    spec = _sample()
    bo.to_pdf(spec, p)
    d = pymupdf.open(p)
    n = len(d)
    assert n >= 3
    cover, toc = d[0].get_text(), d[1].get_text()
    assert "Assessment year" in cover and "Page" not in cover            # cover has no footer
    assert "Contents" in toc and spec["sections"][0]["heading"] in toc
    assert ("Page 2 of %d" % n) in toc and "chartered accountant / tax lawyer" in toc


def test_theme_override_and_total_row():
    spec = copy.deepcopy(_sample())
    spec["theme"] = {"primary": "#7A1F3D", "firm": "Prepared by the engagement team"}
    th = bo.theme(spec)
    assert th["primary"] == "#7A1F3D" and th["accent"] == bo.DEF_THEME["accent"]
    p = os.path.join(tempfile.mkdtemp(), "r.xlsx")
    bo.to_xlsx(spec, p)
    import openpyxl
    wb = openpyxl.load_workbook(p)
    assert wb.sheetnames[0] == "Summary"
    tsheet = wb[wb.sheetnames[1]]
    assert tsheet["A1"].fill.fgColor.rgb.endswith("7A1F3D") and tsheet.freeze_panes == "A2"
    last = tsheet.max_row
    assert tsheet.cell(last, 1).font.bold and isinstance(tsheet.cell(last, 2).value, (int, float))
    assert tsheet.cell(last, 2).number_format.startswith("#,##0")


def test_pptx_long_table_continues():
    from pptx import Presentation
    spec = {"title": "T", "sections": [{"heading": "Big", "table": {
        "columns": ["Item", "BDT"], "rows": [["r%d" % i, i * 1000] for i in range(30)], "total_row": True}}]}
    p = os.path.join(tempfile.mkdtemp(), "r.pptx")
    bo.to_pptx(spec, p)
    prs = Presentation(p)
    titles = [sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame]
    assert sum("(continued)" in t for t in titles) == 2                   # 30 rows -> 3 slides of 12
    assert prs.slide_width / prs.slide_height > 1.7                       # 16:9


def test_auto_column_weights_fit_numbers():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bo", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "io", "build_output.py"))
    bo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bo)
    tb = {"columns": ["Option", "Total tax", "Refund (+) / payable (-)"],
          "rows": [["As filed (planned 5 Apr 2027)", 22668064.38, 3478574.33], ["Alt", 15632331.25, -25000]]}
    w = bo._auto_weights(tb)
    assert w[1] >= len("22,668,064.38") and w[2] >= len("3,478,574.33")   # numbers never squeezed below their width
    assert w[0] <= 48
