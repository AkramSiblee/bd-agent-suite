"""
Generates a narrative-style Word (.docx) summary report from an already-
produced flagged_entries.json (output of main.py). This is a read-only,
presentation-layer step -- it does not re-run the rule engine or call
OpenAI; it reformats Stage 4/5 output that already exists on disk.

Usage:
    python -m audit_suite.je_testing.generate_docx_summary \
        --flagged data/output/flagged_entries.json \
        --output data/output/JE_Testing_Summary_Report.docx
"""
from __future__ import annotations

import argparse
import json

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

# Rule names and standard references, as catalogued in docs/je_testing/Skill-Workflow-Spec.md Section 6.
RULES = {
    "R01": ("Benford's Law: first-digit deviation", "ISA 520 / ISA 240.A47"),
    "R02": ("Benford's Law: first-two-digit deviation", "ISA 520"),
    "R03": ("Round-dollar entries", "ISA 240.A47"),
    "R04": ("Weekend / after-hours posting", "ISA 240.A47"),
    "R05": ("Period-end clustering", "ISA 240.A47"),
    "R06": ("Unusual account pair", "ISA 240.A47"),
    "R07": ("Segregation of duties", "ISA 240.32, ISA 315"),
    "R08": ("Just-under-threshold amount", "ISA 240.A47"),
    "R09": ("Reversal pattern", "ISA 240.A47"),
    "R10": ("Description quality", "ISA 230"),
    "R11": ("Preparer concentration / outside normal role", "ISA 240.A47"),
    "R12": ("Manual entry in a predominantly automated account", "ISA 240.A47"),
    "R13": ("Related-party / intercompany entry", "ISA 550.A42 / ISA 240.A47"),
    "R14": ("Large entry without supporting-document reference", "ISA 240.A44 / AS 2401.61"),
    "R15": ("Restricted account posted by unauthorised role", "ISA 240.A44 / AS 2401.61"),
}



def _v(x) -> str:
    """A cell value for the report: blanks (None, NaN, 'nan', '') print as an em dash, never as 'nan'."""
    if x is None:
        return "\u2014"
    t = str(x).strip()
    return "\u2014" if t == "" or t.lower() in ("nan", "nat", "none") else t


def _grouped_issues(issues: list, limit: int = 5) -> list:
    """(code, je_id, message): population-level issues first; per-entry issues of one code listed one by one up to
    `limit`, otherwise collapsed into one line with the count and the first entry IDs."""
    out = [(i.get("error_code", ""), None, i.get("message", "")) for i in issues if not i.get("je_id")]
    by_code = {}
    for i in issues:
        if i.get("je_id"):
            by_code.setdefault(i.get("error_code", ""), []).append(i)
    for code, items in by_code.items():
        if len(items) <= limit:
            out += [(code, i["je_id"], i.get("message", "")) for i in items]
        else:
            ids = ", ".join(str(i["je_id"]) for i in items[:limit])
            out.append((code, None, f"{len(items)} entries, e.g. {ids}. First: {items[0].get('message', '')}"))
    return out

def _register_basis() -> str:
    try:
        from audit_suite.core.report_docx import register_basis
        date_, next_, status = register_basis("ISA 240")
        return (f"Knowledge register reviewed {date_}" + (f" (next review due {next_})" if next_ else "")
                + f"; ISA 240 status: {status}.")
    except Exception:  # noqa: BLE001 - the report must still be written without the register
        return "Knowledge register not available."

NAVY = RGBColor(0x1F, 0x38, 0x64)
LIGHT_BAND = "F2F5FA"
HEADER_BAND = "DCE4F0"
GRAY = RGBColor(0x59, 0x59, 0x59)
SEVERITY_COLORS = {
    "High": RGBColor(0xB0, 0x1E, 0x1E),
    "Medium": RGBColor(0xB8, 0x6A, 0x00),
    "Low": RGBColor(0x3A, 0x7A, 0x3A),
}
NUMERIC_LABELS = {
    "Population size", "Population value", "Entries flagged", "Selected for review",
    "Exception rate", "High severity", "Medium severity", "Low severity",
    "Amount", "Risk score",
}


def _shade_cell(cell, hex_color: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shd)


def _set_cell_borders(cell, color="D9D9D9", sz="4"):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), sz)
        el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def _set_font(run, size=10, bold=False, color=None, name="Calibri"):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color


def _add_heading(doc: Document, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = NAVY
        run.font.name = "Calibri"
    return h


def _add_kv_table(doc: Document, rows: list[tuple[str, str]], key_width=Cm(4.5), value_width=Cm(12)):
    table = doc.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    for i, (k, v) in enumerate(rows):
        cells = table.add_row().cells
        cells[0].width = key_width
        cells[1].width = value_width
        banded = i % 2 == 1
        for c, cell in enumerate(cells):
            _set_cell_borders(cell)
            _shade_cell(cell, LIGHT_BAND if banded else "FFFFFF")
        p0 = cells[0].paragraphs[0]
        run0 = p0.add_run(str(k))
        _set_font(run0, size=9.5, bold=True, color=NAVY)

        p1 = cells[1].paragraphs[0]
        run1 = p1.add_run(str(v))
        _set_font(run1, size=9.5)
        if k in NUMERIC_LABELS:
            p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    return table


def _fmt_amount(value, currency: str = "") -> str:
    try:
        return f"{float(value):,.2f}" + (f" {currency}" if currency else "")
    except (TypeError, ValueError):
        return str(value)


def build_report(payload: dict, output_path: str):
    pop = payload["population_summary"]
    entries = payload["flagged_entries"]
    validation_issues = payload.get("validation_issues", [])

    doc = Document()

    # Base body style for anything not explicitly styled below.
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    for section in doc.sections:
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)

    title = doc.add_heading("JE Testing & Anomaly Screener", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in title.runs:
        run.font.color.rgb = NAVY
        run.font.name = "Calibri"

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_font(subtitle.add_run("Summary Report"), size=15, color=GRAY)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_font(meta.add_run(
        f"Methodology v{pop.get('methodology_version', '?')}   |   "
        f"Run: {str(pop.get('run_timestamp', '?'))[:16].replace('T', ' ')}"), size=9, color=GRAY)

    rule = doc.add_paragraph()
    rule_run = rule.add_run("─" * 65)
    _set_font(rule_run, size=8, color=RGBColor(0xC0, 0xC0, 0xC0))
    rule.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # -- Scope & Methodology -------------------------------------------------
    _add_heading(doc, "Scope & Methodology")
    p = doc.add_paragraph()
    _set_font(p.add_run(
        "This report presents the results of automated journal entry testing "
        "for fraud-risk / management-override characteristics, performed per "
        "ISA 240.32, AU-C 240.32, and PCAOB AS 2401. Every finding below is "
        "produced by deterministic, reproducible rule logic; the narrative "
        "text explains an already-determined finding and introduces no new "
        "fact or judgment. This tool surfaces evidence -- it does not make "
        "materiality or fraud-risk-response determinations. Those remain the "
        "responsibility of the auditor."), size=10.5)

    # -- Population Summary ---------------------------------------------------
    _add_heading(doc, "Population Summary")
    _add_kv_table(doc, [
        ("Population size", f"{pop.get('population_size', 0):,} entries"),
        ("Population value", _fmt_amount(pop.get("population_value", 0))),
        ("Entries flagged", f"{pop.get('count_flagged', 0):,}"),
        ("Selected for review", f"{pop.get('count_reviewed', 0):,}"),
        ("Exception rate", f"{pop.get('exception_rate_pct', 0):,.2f}%"),
        ("High severity", f"{pop.get('high_severity_count', 0):,}"),
        ("Medium severity", f"{pop.get('medium_severity_count', 0):,}"),
        ("Low severity", f"{pop.get('low_severity_count', 0):,}"),
    ])
    doc.add_paragraph()
    if pop.get("summary_narrative"):
        p = doc.add_paragraph()
        _set_font(p.add_run(pop["summary_narrative"]), size=10.5)

    # -- Data Completeness / Quality Notes ------------------------------------
    if validation_issues:
        _add_heading(doc, "Data-Quality Notes")
        p = doc.add_paragraph()
        _set_font(p.add_run(
            "The following items were identified during validation and may "
            "affect the reliability of specific rule results. They are "
            "disclosed here rather than silently resolved:"), size=10.5)
        for code, je, message in _grouped_issues(validation_issues):
            p = doc.add_paragraph(style="List Bullet")
            prefix = f"[{code}]" + (f" {je} -- " if je else " ")
            _set_font(p.add_run(prefix), size=10, bold=True, color=NAVY)
            _set_font(p.add_run(message), size=10)

    # -- Key Findings (entries selected for review) ---------------------------
    reviewed = [e for e in entries if e.get("Selected_For_Review")]
    reviewed.sort(key=lambda e: SEVERITY_ORDER.get(e.get("Severity_Band"), 99))

    _add_heading(doc, f"Key Findings — Entries Selected for Review ({len(reviewed)})")
    for idx, e in enumerate(reviewed):
        h = doc.add_heading(level=2)
        _set_font(h.add_run(f"{e.get('JE_ID')}   "), size=12, bold=True, color=NAVY)
        sev = e.get("Severity_Band", "")
        _set_font(h.add_run(f"{sev} severity"), size=12, bold=True,
                  color=SEVERITY_COLORS.get(sev, GRAY))
        _set_font(h.add_run(f"  (score {e.get('Risk_Score')})"), size=11, color=GRAY)

        _add_kv_table(doc, [
            ("Date", e.get("Date", "")),
            ("Entity", e.get("Entity", "")),
            ("Preparer / Approver", f"{_v(e.get('Preparer'))} / {_v(e.get('Approver'))}"),
            ("Accounts (Dr / Cr)", f"{_v(e.get('Debit_Account'))} / {_v(e.get('Credit_Account'))}"),
            ("Amount", _fmt_amount(e.get("Amount", 0), e.get("Currency", ""))),
            ("Description", e.get("Description", "")),
            ("Rules triggered", e.get("Rules_Triggered", "")),
        ])
        doc.add_paragraph()

        if e.get("Narrative_Explanation"):
            p = doc.add_paragraph()
            _set_font(p.add_run("Narrative: "), size=10.5, bold=True, color=NAVY)
            _set_font(p.add_run(e["Narrative_Explanation"]), size=10.5)

        if e.get("Recommended_Next_Step"):
            p = doc.add_paragraph()
            _set_font(p.add_run("Recommended next step: "), size=10.5, bold=True, color=NAVY)
            _set_font(p.add_run(e["Recommended_Next_Step"]), size=10.5)

        if idx < len(reviewed) - 1:
            divider = doc.add_paragraph()
            drun = divider.add_run("─" * 65)
            _set_font(drun, size=8, color=RGBColor(0xD9, 0xD9, 0xD9))
        doc.add_paragraph()

    # -- Results by rule ---------------------------------------------------------
    from collections import Counter
    by_rule = Counter(r.strip() for e in entries for r in str(e.get("Rules_Triggered", "")).split(",") if r.strip())
    sel_rule = Counter(r.strip() for e in entries if e.get("Selected_For_Review")
                       for r in str(e.get("Rules_Triggered", "")).split(",") if r.strip())
    _add_heading(doc, "Results by Rule")
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for i, h in enumerate(("Rule", "Test", "Entries flagged", "Of which selected", "Standard")):
        c = t.rows[0].cells[i]
        c.text = ""
        _set_font(c.paragraphs[0].add_run(h), size=9, bold=True, color=NAVY)
        _shade_cell(c, HEADER_BAND)
    for rid, (name, ref) in RULES.items():
        cells = t.add_row().cells
        for i, v in enumerate((rid, name, by_rule.get(rid, 0), sel_rule.get(rid, 0), ref)):
            cells[i].text = ""
            _set_font(cells[i].paragraphs[0].add_run(str(v)), size=9)
    t.autofit = False
    for i, w in enumerate((1.2, 6.8, 2.4, 2.4, 3.8)):
        t.columns[i].width = Cm(w)
        for row in t.rows:
            row.cells[i].width = Cm(w)
    doc.add_paragraph()

    patterns = pop.get("dominant_patterns") or []
    if patterns:
        _add_heading(doc, "Recurring Patterns")
        doc.add_paragraph("Groups of flagged entries that share a preparer and week, or an account pair. A pattern is a "
                          "lead for the engagement team, not a conclusion.")
        for ptn in patterns[:15]:
            doc.add_paragraph(str(ptn), style="List Bullet")

    not_done = [v for v in validation_issues if v.get("error_code") == "RULE_NOT_PERFORMED"]
    if not_done:
        _add_heading(doc, "Tests Not Performed or Limited")
        for v in not_done:
            doc.add_paragraph(str(v.get("message", "")), style="List Bullet")

    # -- Next steps and basis ----------------------------------------------------
    _add_heading(doc, "Next Steps for the Engagement Team")
    for text in (
        f"Obtain support for the {pop.get('count_reviewed', 0)} entries selected for review (above) and document the "
        "response to each: business rationale, approval and supporting documents.",
        "Resolve the data-quality notes before relying on the rule results for the affected entries or entities.",
        "Where a test was not performed or was limited, decide on an alternative procedure (e.g. inquiry and "
        "inspection for an entity with no posting times).",
        "Consider whether the recurring patterns call for an extended selection or a discussion with management.",
    ):
        doc.add_paragraph(text, style="List Bullet")
    _add_heading(doc, "Basis")
    for text in (
        "Standards: ISA 240 / AU-C 240 / PCAOB AS 2401 (testing journal entries for management override), ISA 520 "
        "(digit analysis), ISA 550 (related parties). " + _register_basis(),
        "Rules 1-15 are deterministic and reproducible from the same input and configuration (Skill Spec Section 6). "
        "Routine intercompany funding legs are exempt from R03/R06 when configured (routine_intercompany_* settings); "
        "intercompany scrutiny is R13's role once the related-party accounts are configured.",
        "The workbook flagged_jes_workpaper.xlsx holds every flagged entry, the population summary, the rule "
        "configuration and the data-quality log behind this report.",
    ):
        doc.add_paragraph(text, style="List Bullet")
    _add_heading(doc, "Review")
    st = doc.add_table(rows=1, cols=3)
    st.style = "Table Grid"
    for i, h in enumerate(("Role", "Name", "Date")):
        st.rows[0].cells[i].text = h
    for role in ("Prepared by", "Reviewed by (Engagement Manager)", "Approved by (Engagement Partner)"):
        st.add_row().cells[0].text = role

    # -- Footer disclaimer ------------------------------------------------------
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_font(footer.add_run(
        "This report is generated by an automated screening tool. It is not "
        "a conclusion of fraud, materiality, or audit opinion. Findings "
        "require corroboration and professional judgment by the engagement "
        "team before inclusion in the audit file."), size=9, color=GRAY)
    footer.runs[0].italic = True

    doc.save(output_path)


def main():
    ap = argparse.ArgumentParser(description="Generate a .docx summary report from flagged_entries.json")
    ap.add_argument("--flagged", required=True, help="Path to flagged_entries.json")
    ap.add_argument("--output", required=True, help="Path to write the .docx report")
    args = ap.parse_args()

    with open(args.flagged, "r", encoding="utf-8") as f:
        payload = json.load(f)

    build_report(payload, args.output)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
