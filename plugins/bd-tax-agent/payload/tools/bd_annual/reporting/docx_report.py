"""Tax_Planning_Report.docx: title block, key figures, computation, schedules, recommendations, flags, limitations."""
import os
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from .narrative import COMPUTATION_KEYS, LABELS, fmt

NAVY = "1F3864"
SHADE = "D9E1F2"
BOLD_ROWS = {"taxable_income", "total_tax", "balance_payable"}

LIMITATIONS = ("Company rates and turnover-tax rates are taken from the Finance Act 2026 gazette (Schedule 2) and SRO 324/2026, "
               "applied per the NBR Income Tax Paripatra 2026-27 [V]; depreciation rates from the Third Schedule and expense caps "
               "from s.55 as stored in the knowledge base. Figures depend on the intake as supplied. Conventions tagged [verify] "
               "in the flags (part-year depreciation, entertainment base, turnover-tax carry-forward, advance-tax estimate) should "
               "be confirmed. Not modelled: balancing gains or losses on disposals, s.71 unabsorbed depreciation, transfer-pricing "
               "adjustments, tax-holiday and reduced-rate sources, the s.163(6) proportional reduction for exempt income. Rates can "
               "change by SRO during the year - check the latest NBR notifications before filing.")


def _shade(cell, color):
    tc = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tc.append(shd)


def _rich(par, text):
    text = text.replace("`", "")  # markdown code marks (file names) print as plain text
    for k, part in enumerate(re.split(r"\*\*", text)):
        if part:
            par.add_run(part).bold = (k % 2 == 1)


def _table(d, headers, rows, num_cols=(), bold_rows=()):
    t = d.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold, run.font.color.rgb, run.font.size = True, RGBColor(0xFF, 0xFF, 0xFF), Pt(9)
        _shade(c, NAVY)
    for ri, r in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(r):
            p = cells[i].paragraphs[0]
            run = p.add_run(fmt(v) if isinstance(v, (int, float)) and i in num_cols else str(v))
            run.font.size = Pt(9)
            if i in num_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if ri in bold_rows:
                run.bold = True
                _shade(cells[i], SHADE)
    return t


def _footer(d):
    p = d.sections[0].footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("Draft for review by a qualified professional (chartered accountant / tax lawyer) - page ").font.size = Pt(8)
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        r.font.size = Pt(8)
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r._r.append(el)


def build_report(res, rec_text, out):
    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10)
    _footer(d)
    d.add_heading("Company Income Tax Planning Report", 0)
    d.add_paragraph("%s - assessment year %s (income year %s). Draft for review by a qualified professional "
                    "(chartered accountant / tax lawyer)." % (res["company_name"], res["assessment_year"], res["income_year"]))
    meta = "Company rate applied: %.1f%% %s; turnover-tax rate %.1f%%." % (res["rate"] * 100, res["rate_tag"], res.get("turnover_rate", 0) * 100)
    if res.get("due_date"):
        meta = "Return due date: %s. " % res["due_date"] + meta
    d.add_paragraph(meta)
    d.add_heading("Key figures", 1)
    refund = res.get("refund_or_carry_forward", 0.0) > 0
    _table(d, ["Taxable income", "Total tax", "Credits", "Refund or carry-forward" if refund else "Balance payable"],
           [[res["taxable_income"], res["total_tax"], res["credits"],
             res["refund_or_carry_forward"] if refund else res["balance_payable"]]], num_cols=(0, 1, 2, 3))
    d.add_heading("Computation", 1)
    keys = [k for k in COMPUTATION_KEYS if res.get(k) or k in BOLD_ROWS or k in ("normal_tax", "turnover_tax", "liability")]
    _table(d, ["Item", "BDT"], [[LABELS[k], res.get(k, 0.0)] for k in keys], num_cols=(1,),
           bold_rows={i for i, k in enumerate(keys) if k in BOLD_ROWS})
    if res.get("depreciation_schedule"):
        d.add_heading("Tax depreciation (Third Schedule)", 2)
        _table(d, ["Asset", "Rate", "Opening WDV", "Additions", "Allowance", "Closing WDV"],
               [[r["description"], "%.1f%%" % (r["rate"] * 100), r["opening_wdv"], r["additions"], r["allowance"], r["closing_wdv"]]
                for r in res["depreciation_schedule"]], num_cols=(2, 3, 4, 5))
    if any(r["disallowed"] for r in res.get("disallowance_items", [])):
        d.add_heading("Inadmissible expenses (s.55)", 2)
        _table(d, ["Item", "Claimed", "Allowed", "Disallowed"],
               [[r["label"], r["claimed"], r["allowed"], r["disallowed"]] for r in res["disallowance_items"]], num_cols=(1, 2, 3))
    if res.get("loss_schedule"):
        d.add_heading("Losses brought forward (s.70)", 2)
        _table(d, ["Loss of AY", "Brought forward", "Last year of use", "Used", "Carried forward"],
               [[r["assessment_year"] + (" (expired)" if r["expired"] else ""), r["brought_forward"], r["last_year_of_use"],
                 r["used"], r["carried_forward"]] for r in res["loss_schedule"]], num_cols=(1, 3, 4))
    plan = res.get("advance_tax_plan") or {}
    if plan.get("required"):
        d.add_heading("Advance tax - next income year (s.155)", 2)
        _table(d, ["Due date", "Instalment (BDT)"], [[i["due"], i["amount"]] for i in plan["instalments"]], num_cols=(1,))
    d.add_heading("Recommendations", 1)
    for para in rec_text.strip().splitlines():
        if para.strip():
            _rich(d.add_paragraph(), para.strip())
    d.add_heading("Flags", 1)
    for x in res["flags"]:
        _rich(d.add_paragraph(style="List Bullet"), x)
    d.add_heading("Limitations", 1)
    d.add_paragraph(LIMITATIONS)
    path = os.path.join(out, "Tax_Planning_Report.docx")
    d.save(path)
    return path
