"""Capital-raising suite: the document design layer (Word), built on scripts/report/docx_pro.ProDoc.

Adds what investor and lender documents need on top of the professional report layout:
  * confidentiality marking in the running header and on the cover;
  * numbered sections registered against the family checklist (config/capital-docs.json), so the QA step can prove
    every required section is present;
  * an investment / credit highlights panel, a term-sheet table, a risk matrix with ratings and mitigants;
  * the disclaimers page (approved texts from config/firm-profile.json), the sign-off block and the figure-register
    annex that ties every number to its source.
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

import json
import os
import sys

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, "report"))
from docx_pro import ACCENT, INK, LINE, MUTED, NAVY, TINT, ProDoc, borders, cell_margins, no_table_borders, rgb, shade  # noqa: E402,F401

CFG_PATH = os.path.join(ROOT, "config", "capital-docs.json")
RATING_FILL = {"High": "F8D7DA", "Medium": "FFF1D6", "Low": "D9F2E3"}


def config():
    return json.load(open(CFG_PATH, encoding="utf-8"))


class CapitalDoc(ProDoc):
    def __init__(self, profile, family, doc_id, fb=None):
        super().__init__(profile)
        self.cfg = config()
        self.family, self.doc_id, self.fb = family, doc_id, fb
        self.spec = self.cfg["families"][family]["documents"][doc_id]
        self.sections_done = []
        self.sec_no = 0

    # ------------------------------------------------------------------ structure
    def section(self, sid, title=None, new_page=False):
        """Numbered heading for a checklist section."""
        spec = {s["id"]: s for s in self.spec["sections"]}
        if sid not in spec:
            raise KeyError(f"section '{sid}' is not in the {self.family}/{self.doc_id} checklist")
        self.sec_no += 1
        self.sections_done.append(sid)
        if self.fb:
            self.fb.extra_allowed.add(str(self.sec_no))
        return self.h1(f"{self.sec_no}. {title or spec[sid]['title']}", new_page=new_page)

    def sub(self, text):
        if self.fb:
            for tok in text.split()[:1]:
                if tok.replace(".", "").isdigit():
                    self.fb.allow_text(tok)
        return self.h2(text)

    def confidential_header(self, company, doc_title):
        conf = self.cfg["confidentiality"]
        self.running(f"{company}  |  {doc_title}  |  {conf}",
                     [self.prof.get("firm_name", ""), conf])

    # ------------------------------------------------------------------ panels
    def highlights(self, items, cols=2):
        """items: [(title, text)] -> boxed panel, 2 columns."""
        rows = (len(items) + cols - 1) // cols
        t = self.doc.add_table(rows=rows, cols=cols)
        no_table_borders(t)
        cell_margins(t, 110, 110, 130, 130)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, (title, text) in enumerate(items):
            c = t.rows[i // cols].cells[i % cols]
            c.width = Cm(self.width_cm / cols)
            shade(c, TINT)
            borders(c, left=(24, ACCENT), top=(6, "FFFFFF"), bottom=(6, "FFFFFF"), right=(12, "FFFFFF"))
            p = c.paragraphs[0]
            r = p.add_run(title)
            r.bold, r.font.size, r.font.color.rgb, r.font.name = True, Pt(10.5), rgb(NAVY), "Cambria"
            p.paragraph_format.space_after = Pt(3)
            p2 = c.add_paragraph()
            r = p2.add_run(text)
            r.font.size = Pt(9)
            p2.paragraph_format.space_after = Pt(0)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def term_sheet(self, rows, caption="Indicative terms"):
        """rows: [(term, text)] -> two-column table with shaded labels."""
        if caption:
            self.tab_no += 1
            cp = self.doc.add_paragraph()
            r = cp.add_run(f"Table {self.tab_no}. ")
            r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), rgb(NAVY)
            r = cp.add_run(caption)
            r.font.size, r.font.color.rgb = Pt(8.5), rgb(MUTED)
        t = self.doc.add_table(rows=0, cols=2)
        no_table_borders(t)
        cell_margins(t, 55, 55, 90, 90)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for k, v in rows:
            c = t.add_row().cells
            c[0].width, c[1].width = Cm(4.6), Cm(self.width_cm - 4.6)
            shade(c[0], TINT)
            r = c[0].paragraphs[0].add_run(k)
            r.bold, r.font.size, r.font.color.rgb = True, Pt(9), rgb(NAVY)
            r = c[1].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9)
            for cc in c:
                borders(cc, bottom=(4, LINE))
                cc.paragraphs[0].paragraph_format.space_after = Pt(0)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def risk_matrix(self, risks, caption="Key risks and mitigants"):
        """risks: [{'risk','rating','assessment','mitigant'}]"""
        t = self.grid(["Risk", "Rating", "Assessment", "Mitigant"],
                      [[r.get("risk", ""), r.get("rating", ""), r.get("assessment", ""), r.get("mitigant", "")] for r in risks],
                      widths=[3.6, 1.6, 5.9, 5.9], left=(0, 1, 2, 3), caption=caption, zebra=False)
        for i, r in enumerate(risks):
            fill = RATING_FILL.get(str(r.get("rating", "")).title())
            if fill:
                shade(t.rows[i + 1].cells[1], fill)
        return t

    # ------------------------------------------------------------------ front and back matter
    def disclaimers(self, keys, extra=()):
        d = self.prof.get("disclaimers", {})
        self.h2("Important notice")
        for k in keys:
            if d.get(k):
                self.body(d[k], size=8.5, color=INK)
        for t in extra:
            self.body(t, size=8.5)
        approved = self.prof.get("approved_by")
        if not approved:
            self.body("Disclaimer wording: DRAFT pending approval by the firm's quality-control partner.",
                      italic=True, size=8, color=MUTED)

    def signoff(self, roles=("Prepared by (firm)", "Reviewed by (engagement partner)", "Approved by the Company (director)")):
        self.h2("Sign-off")
        t = self.doc.add_table(rows=1, cols=3)
        no_table_borders(t)
        for i, h in enumerate(["Role", "Name and signature", "Date"]):
            c = t.rows[0].cells[i]
            shade(c, NAVY)
            r = c.paragraphs[0].add_run(h)
            r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), rgb("FFFFFF")
        for role in roles:
            c = t.add_row().cells
            c[0].paragraphs[0].add_run(role).font.size = Pt(9)
            for cc in c:
                borders(cc, bottom=(4, LINE))
            t.rows[-1].height = Cm(1.1)
        for row in t.rows:
            row.cells[0].width, row.cells[1].width, row.cells[2].width = Cm(6), Cm(7.5), Cm(3.5)

    def figure_register(self, fb):
        """Single figures one per row; year series grouped into one row each (full list in _work/*_figures.json)."""
        import re as _re
        rows, groups = [], {}
        for r in fb.register:
            m = _re.match(r"(.+)\[(\d+)\]$", r["key"])
            if m:
                g = groups.setdefault(m.group(1), {"n": 0, "first": r["text"], "last": r["text"],
                                                   "src": _re.sub(r",\s*FY\d{4}$", "", r["source"])})
                g["n"] += 1
                g["last"] = r["text"]
                if g["n"] == 1:
                    rows.append(("group", m.group(1)))
            else:
                rows.append(("one", r))
        out = []
        for kind, r in rows:
            if kind == "one":
                out.append([r["key"], r["text"], r["source"]])
            else:
                g = groups[r]
                out.append([r, f"{g['n']} years: {g['first']} ... {g['last']}", g["src"] + " (each year)"])
        self.body("Every figure in this document is listed below with its source. Model figures come from the verified "
                  "appraisal workbook (Excel recalculation = independent Python engine); year-by-year series are shown "
                  "as one line each.", size=8.5)
        self.grid(["Key", "As printed", "Source"], out, widths=[4.2, 4.3, 8.5], left=(0, 1, 2), size=7.5)
