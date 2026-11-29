"""Build the Bangladesh corporate (RJSC) Word templates from template_specs.py and corp_comm_specs.py.

Usage: python tools/corporate/build_templates.py [--out templates/corporate] [--comms-out templates/corporate/communications]
Writes one .docx per template and a README.md index (templates and placeholders) in each folder.
Needs python-docx (requirements.txt).
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from template_specs import FOOTER, REVIEW_NOTE, TEMPLATES  # noqa: E402

VERSION = "2026-11-29"
PH = re.compile(r"\{\{([a-z0-9_]+)\}\}")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BLANK_DATA_ROWS = 6


def placeholders(t):
    found = []
    for b in t["blocks"]:
        if b[0] == "data":
            continue
        for part in b[1:]:
            for s in (part if isinstance(part, list) else [part]):
                if isinstance(s, str):
                    for m in PH.findall(s):
                        if m not in found:
                            found.append(m)
    return found


def _table(d, heads, rows):
    from docx.shared import Pt
    tb = d.add_table(rows=len(rows) + 1, cols=len(heads))
    tb.style = "Table Grid"
    for i, h in enumerate(heads):
        c = tb.rows[0].cells[i]
        c.text = h
        for r in c.paragraphs[0].runs:
            r.font.bold = True
            r.font.size = Pt(8)
    for ri, row in enumerate(rows, 1):
        for ci, v in enumerate(row):
            c = tb.rows[ri].cells[ci]
            c.text = v
            for r in c.paragraphs[0].runs:
                r.font.size = Pt(8)
    d.add_paragraph()


def build_doc(t, path, tables=None):
    """tables: {source: [dict rows]} used to fill ("data", ...) blocks; None leaves blank rows (template)."""
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    sec = d.sections[0]
    if t.get("landscape"):
        from docx.enum.section import WD_ORIENT
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    hr = sec.header.paragraphs[0].add_run(t.get("header", REVIEW_NOTE))
    hr.font.size = Pt(8)
    hr.font.bold = True
    hr.font.color.rgb = RGBColor(0xA0, 0x10, 0x10)
    fr = sec.footer.paragraphs[0].add_run(FOOTER.format(version=VERSION) + "  [" + t["id"] + "]")
    fr.font.size = Pt(7)
    fr.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    title = d.add_heading(t["title"], level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    n = 0
    for b in t["blocks"]:
        k = b[0]
        if k == "h":
            d.add_heading(b[1], level=2)
        elif k == "p":
            d.add_paragraph(b[1])
        elif k == "res":
            n += 1
            d.add_paragraph("%d. %s" % (n, b[1]))
        elif k == "note":
            r = d.add_paragraph().add_run("Preparer note (delete before " + t.get("note_when", "signing") + "): " + b[1])
            r.italic = True
            r.font.size = Pt(9)
            r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
        elif k == "table":
            _table(d, b[1], [[""] * len(b[1]) for _ in range(b[2])])
        elif k == "data":
            heads, source, keys = b[1], b[2], b[3]
            src = (tables or {}).get(source)
            if src:
                rows = [[str(r.get(key, "") or "") for key in keys] for r in src]
            else:
                rows = [[""] * len(heads) for _ in range(BLANK_DATA_ROWS)]
            _table(d, heads, rows)
        elif k == "sig":
            for s in b[1]:
                d.add_paragraph("\n______________________________")
                d.add_paragraph(s)
        elif k == "check":
            for item in b[1]:
                d.add_paragraph("☐  " + item)
        elif k == "qa":
            tb = d.add_table(rows=len(b[1]), cols=2)
            tb.style = "Table Grid"
            for i, q in enumerate(b[1]):
                tb.rows[i].cells[0].text = q
                for r in tb.rows[i].cells[0].paragraphs[0].runs:
                    r.font.size = Pt(9)
            d.add_paragraph()
        elif k == "email":
            d.add_heading(b[1], level=2)
            d.add_paragraph().add_run("Subject: " + b[2]).bold = True
            for line in b[3]:
                d.add_paragraph(line)
        elif k == "break":
            d.add_page_break()
        else:
            raise ValueError("unknown block type " + k)
    d.save(path)


def _strip_only(t):
    """Template build: keep every block, drop the {"only": [...]} markers."""
    t = dict(t)
    t["blocks"] = [tuple(b[:-1]) if b and isinstance(b[-1], dict) else b for b in t["blocks"]]
    return t


def build(out):
    os.makedirs(out, exist_ok=True)
    lines = ["# Corporate (RJSC) document templates (Word)", "", "> " + REVIEW_NOTE, "",
             "Generated by `tools/corporate/build_templates.py` from `tools/corporate/template_specs.py` (version %s). "
             "Edit the spec, not the .docx files, then rebuild. Placeholders `{{name}}` are filled by "
             "`tools/corporate/generate.py` from `templates/Corporate_Intake_Workbook.xlsx`; tables marked as data tables are "
             "filled from the Directors, Shareholders and Transactions sheets. Preparer notes (blue italics) are dropped by the "
             "generator unless `--keep-notes`." % VERSION, "",
             "| File | Use | Placeholders |", "|---|---|---|"]
    for t in TEMPLATES:
        fn = t["id"] + ".docx"
        build_doc(_strip_only(t), os.path.join(out, fn))
        lines.append("| `%s` - %s | %s | %s |" % (fn, t["title"], t["use"], ", ".join("`%s`" % p for p in placeholders(t))))
    lines += ["", "Law: `domains/company_law_formation.md`, `company_law_governance_reporting.md`, "
              "`company_law_ownership_change.md`; deadlines and fees: `tools/calc_company_law.py`, `tools/calc_corporate_filings.py`."]
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return [t["id"] for t in TEMPLATES]


def build_comms(out):
    from corp_comm_specs import COMM_NOTE, COMM_TEMPLATES
    os.makedirs(out, exist_ok=True)
    lines = ["# Corporate services client communications (Word)", "", "> " + COMM_NOTE, "",
             "Generated by `tools/corporate/build_templates.py` from `tools/corporate/corp_comm_specs.py` (version %s)." % VERSION, "",
             "| File | Use | Placeholders |", "|---|---|---|"]
    for t in COMM_TEMPLATES:
        tt = dict(t)
        tt.setdefault("header", COMM_NOTE)
        tt.setdefault("note_when", "sending")
        fn = t["id"] + ".docx"
        build_doc(_strip_only(tt), os.path.join(out, fn))
        lines.append("| `%s` - %s | %s | %s |" % (fn, t["title"], t["use"], ", ".join("`%s`" % p for p in placeholders(t))))
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return [t["id"] for t in COMM_TEMPLATES]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "templates", "corporate"))
    ap.add_argument("--comms-out", default=os.path.join(ROOT, "templates", "corporate", "communications"))
    a = ap.parse_args()
    print("%d templates written to %s" % (len(build(a.out)), a.out))
    print("%d communication templates written to %s" % (len(build_comms(a.comms_out)), a.comms_out))
