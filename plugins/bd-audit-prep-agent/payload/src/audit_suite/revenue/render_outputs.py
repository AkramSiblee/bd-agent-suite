#!/usr/bin/env python3
"""
Render the Revenue Contract Review Agent's structured JSON output into
audit-file-ready Word (.docx), Excel (.xlsx), and PDF deliverables.

The agent itself only writes JSON + Markdown (see .claude/agents/
revenue-contract-reviewer.md). This script is the conversion step that
turns that JSON into the docx/xlsx/pdf formats described in
docs/revenue/io-spec.md 2.5, without changing what the agent produces.

PDF is generated directly from the JSON with reportlab (not by converting
the .docx), since docx->pdf conversion needs MS Word or LibreOffice
installed, which this environment doesn't have.

Usage:
    python -m audit_suite.revenue.render_outputs contract  <engagement>/Working/06_Revenue_Contracts/<name>.json --out-dir <engagement>/Output/06_Revenue_Contracts
    python -m audit_suite.revenue.render_outputs portfolio <engagement>/Working/06_Revenue_Contracts/portfolio-rollup.json --out-dir <engagement>/Output/06_Revenue_Contracts

The reviewer's JSON (and its Markdown memo) are working files; only the .docx/.xlsx/.pdf go to Output.
Without --out-dir the deliverables are written next to the JSON.
"""

import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem,
)

PDF_STYLES = getSampleStyleSheet()
PDF_STYLES.add(ParagraphStyle(name="MemoBody", parent=PDF_STYLES["BodyText"], spaceAfter=6))
PDF_TABLE_STYLE = TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
])

HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def _fmt(value, default="—"):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value)


def _judgment_line(prefix, obj):
    if not obj:
        return f"{prefix}: —"
    parts = []
    if obj.get("rationale"):
        parts.append(obj["rationale"])
    cite = []
    if obj.get("standard_ref"):
        cite.append(f"Standard: {obj['standard_ref']}")
    if obj.get("clause_ref"):
        cite.append(f"Clause: {obj['clause_ref']}")
    if obj.get("confidence"):
        cite.append(f"Confidence: {obj['confidence']}")
    if cite:
        parts.append(" | ".join(cite))
    return f"{prefix}: " + "  —  ".join(parts) if parts else f"{prefix}: —"


# ---------------------------------------------------------------------------
# Word memo (narrative, per docs/revenue/io-spec.md 2.1)
# ---------------------------------------------------------------------------

def render_contract_docx(data: dict, out_path: Path) -> None:
    doc = Document()

    doc.add_heading(f"Contract Review Memo — {data.get('contract_id', 'Unknown Contract')}", level=0)
    doc.add_paragraph("IFRS 15 / ASC 606 Revenue Recognition Review", style="Subtitle")

    # Contract summary
    doc.add_heading("Contract Summary", level=1)
    parties = data.get("parties", {}) or {}
    term = data.get("term", {}) or {}
    summary_tbl = doc.add_table(rows=0, cols=2)
    summary_tbl.style = "Light Grid Accent 1"
    for label, value in [
        ("Customer", parties.get("customer")),
        ("Reporting entity", parties.get("entity")),
        ("Term start", term.get("start")),
        ("Term end", term.get("end")),
        ("Renewal terms", term.get("renewal_terms")),
    ]:
        row = summary_tbl.add_row().cells
        row[0].text = label
        row[1].text = _fmt(value)

    docs_list = data.get("documents", []) or []
    if docs_list:
        doc.add_paragraph()
        doc.add_paragraph("Document inventory:", style="Intense Quote")
        doc_tbl = doc.add_table(rows=1, cols=4)
        doc_tbl.style = "Light Grid Accent 1"
        hdr = doc_tbl.rows[0].cells
        for i, h in enumerate(["File", "Role", "Structural function", "Pages"]):
            hdr[i].text = h
        for d in docs_list:
            row = doc_tbl.add_row().cells
            row[0].text = _fmt(d.get("file"))
            row[1].text = _fmt(d.get("role"))
            row[2].text = _fmt(d.get("structural_function"))
            row[3].text = _fmt(d.get("pages"))

    # Open items
    open_items = data.get("open_items", []) or []
    doc.add_heading("Open Items", level=1)
    if open_items:
        for item in open_items:
            doc.add_paragraph(
                f"{item.get('description', '')} (referenced in: {_fmt(item.get('referenced_in'))})",
                style="List Bullet",
            )
    else:
        doc.add_paragraph("None identified.")

    # Step 1
    doc.add_heading("Step 1 — Identification & Combination", level=1)
    ca = data.get("combination_assessment") or {}
    doc.add_paragraph(f"Combined: {_fmt(ca.get('combined'))}")
    doc.add_paragraph(_judgment_line("Assessment", ca))

    # Step 2
    doc.add_heading("Step 2 — Performance Obligations", level=1)
    pos = data.get("performance_obligations", []) or []
    if pos:
        po_tbl = doc.add_table(rows=1, cols=6)
        po_tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(["PO", "Description", "Distinct", "Material right", "Series", "Confidence"]):
            po_tbl.rows[0].cells[i].text = h
        for po in pos:
            row = po_tbl.add_row().cells
            row[0].text = _fmt(po.get("po_id"))
            row[1].text = _fmt(po.get("description"))
            row[2].text = _fmt(po.get("distinct"))
            row[3].text = _fmt(po.get("material_right"))
            row[4].text = _fmt(po.get("series_treatment"))
            row[5].text = _fmt(po.get("confidence"))
        doc.add_paragraph()
        for po in pos:
            doc.add_paragraph(
                f"{po.get('po_id', '')}: {_judgment_line('Rationale', po)}", style="List Bullet"
            )
    else:
        doc.add_paragraph("No performance obligations recorded.")

    # Step 3
    doc.add_heading("Step 3 — Transaction Price", level=1)
    tp = data.get("transaction_price", {}) or {}
    doc.add_paragraph(f"Fixed amount: {_fmt(tp.get('fixed'))}")
    var_components = tp.get("variable_components", []) or []
    if var_components:
        doc.add_paragraph("Variable consideration components:", style="Intense Quote")
        vc_tbl = doc.add_table(rows=1, cols=5)
        vc_tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(["Type", "Estimation method", "Amount", "Constraint applied", "Confidence"]):
            vc_tbl.rows[0].cells[i].text = h
        for vc in var_components:
            row = vc_tbl.add_row().cells
            row[0].text = _fmt(vc.get("type"))
            row[1].text = _fmt(vc.get("estimation_method"))
            row[2].text = _fmt(vc.get("amount"))
            row[3].text = _fmt(vc.get("constraint_applied"))
            row[4].text = _fmt(vc.get("confidence"))
        for vc in var_components:
            doc.add_paragraph(_judgment_line(_fmt(vc.get("type"), "Component"), vc), style="List Bullet")
    fc = tp.get("financing_component", {}) or {}
    doc.add_paragraph(f"Significant financing component present: {_fmt(fc.get('present'))} — {_fmt(fc.get('rationale'))}")
    ncc = tp.get("non_cash_consideration", {}) or {}
    doc.add_paragraph(f"Non-cash consideration present: {_fmt(ncc.get('present'))} (fair value: {_fmt(ncc.get('fair_value'))})")
    cptc = tp.get("consideration_payable_to_customer", {}) or {}
    doc.add_paragraph(
        f"Consideration payable to customer present: {_fmt(cptc.get('present'))} — "
        f"distinct benefit received: {_fmt(cptc.get('distinct_benefit_received'))} — {_fmt(cptc.get('treatment'))}"
    )

    # Step 4
    doc.add_heading("Step 4 — SSP Allocation", level=1)
    alloc = data.get("allocation", []) or []
    if alloc:
        alloc_tbl = doc.add_table(rows=1, cols=5)
        alloc_tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(["PO", "SSP", "SSP method", "Allocated price", "Confidence"]):
            alloc_tbl.rows[0].cells[i].text = h
        for a in alloc:
            row = alloc_tbl.add_row().cells
            row[0].text = _fmt(a.get("po_id"))
            row[1].text = _fmt(a.get("ssp"))
            row[2].text = _fmt(a.get("ssp_method"))
            row[3].text = _fmt(a.get("allocated_price"))
            row[4].text = _fmt(a.get("confidence"))
    else:
        doc.add_paragraph("No allocation table recorded.")

    # Step 5
    doc.add_heading("Step 5 — Recognition", level=1)
    recog = data.get("recognition", []) or []
    if recog:
        for r in recog:
            doc.add_paragraph(
                f"{r.get('po_id', '')}: {_fmt(r.get('pattern'))} — {_fmt(r.get('method'))} "
                f"(Confidence: {_fmt(r.get('confidence'))})",
                style="List Bullet",
            )
            if r.get("rationale"):
                doc.add_paragraph(r["rationale"])
    else:
        doc.add_paragraph("No recognition conclusions recorded.")

    # Modifications
    mods = data.get("modifications", []) or []
    if mods:
        doc.add_heading("Modification Analysis", level=1)
        for m in mods:
            doc.add_paragraph(
                f"{_fmt(m.get('amendment_ref'))}: {_fmt(m.get('classification'))} "
                f"(Confidence: {_fmt(m.get('confidence'))})",
                style="List Bullet",
            )
            if m.get("rationale"):
                doc.add_paragraph(m["rationale"])

    # Principal / agent
    pa = data.get("principal_agent") or {}
    if pa.get("applicable"):
        doc.add_heading("Principal / Agent & Licensing", level=1)
        doc.add_paragraph(f"Conclusion: {_fmt(pa.get('conclusion'))} (Confidence: {_fmt(pa.get('confidence'))})")
        for ind in pa.get("indicators", []) or []:
            doc.add_paragraph(ind, style="List Bullet")

    # Management comparison
    mgmt = data.get("management_comparison", []) or []
    if mgmt:
        doc.add_heading("Management's Stated Position", level=1)
        mc_tbl = doc.add_table(rows=1, cols=4)
        mc_tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(["Topic", "Management position", "Agent conclusion", "Divergent"]):
            mc_tbl.rows[0].cells[i].text = h
        for m in mgmt:
            row = mc_tbl.add_row().cells
            row[0].text = _fmt(m.get("topic"))
            row[1].text = _fmt(m.get("management_position"))
            row[2].text = _fmt(m.get("agent_conclusion"))
            row[3].text = _fmt(m.get("divergent"))

    # Red flags
    doc.add_heading("Red-Flag Register", level=1)
    flags = data.get("red_flags", []) or []
    if flags:
        rf_tbl = doc.add_table(rows=1, cols=6)
        rf_tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(["Category", "Severity", "Clause ref", "Standard ref", "Excerpt", "Suggested response"]):
            rf_tbl.rows[0].cells[i].text = h
        for f in flags:
            row = rf_tbl.add_row().cells
            row[0].text = _fmt(f.get("category"))
            row[1].text = _fmt(f.get("severity"))
            row[2].text = _fmt(f.get("clause_ref"))
            row[3].text = _fmt(f.get("standard_ref"))
            row[4].text = _fmt(f.get("excerpt"))
            row[5].text = _fmt(f.get("suggested_response"))
    else:
        doc.add_paragraph("No red flags identified.")

    # Disclosure support
    ds = data.get("disclosure_support") or {}
    if ds:
        doc.add_heading("Disclosure Support Schedule", level=1)
        doc.add_paragraph("Disaggregation categories: " + ", ".join(ds.get("disaggregation_categories", []) or []) or "—")
        for label, key in [
            ("Contract balance inputs", "contract_balance_inputs"),
            ("Remaining PO schedule inputs", "remaining_po_schedule_inputs"),
            ("Significant judgments inputs", "significant_judgments_inputs"),
        ]:
            val = ds.get(key)
            doc.add_paragraph(f"{label}: {json.dumps(val) if val else '—'}")

    for section in doc.sections:
        section.footer.paragraphs[0].text = "Generated by the Revenue Contract Review Agent — for engagement team review."
        section.footer.paragraphs[0].runs[0].font.size = Pt(8)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)


# ---------------------------------------------------------------------------
# Excel workbook (per docs/revenue/io-spec.md 2.5: memo tab + red-flag register tab
# + disclosure support tab [+ portfolio rollup tab in batch mode])
# ---------------------------------------------------------------------------

def _write_table(ws, start_row, headers, rows):
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=c, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
    for r, row_data in enumerate(rows, start=start_row + 1):
        for c, value in enumerate(row_data, start=1):
            ws.cell(row=r, column=c, value=value)
    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 22
    return start_row + 1 + len(rows)


def render_contract_xlsx(data: dict, out_path: Path) -> None:
    wb = Workbook()

    # --- Memo summary tab ---
    ws = wb.active
    ws.title = "Memo Summary"
    parties = data.get("parties", {}) or {}
    term = data.get("term", {}) or {}
    ca = data.get("combination_assessment") or {}
    ws.append(["Contract ID", data.get("contract_id", "")])
    ws.append(["Customer", _fmt(parties.get("customer"))])
    ws.append(["Entity", _fmt(parties.get("entity"))])
    ws.append(["Term start", _fmt(term.get("start"))])
    ws.append(["Term end", _fmt(term.get("end"))])
    ws.append(["Combined contracts?", _fmt(ca.get("combined"))])
    ws.append(["Combination rationale", _fmt(ca.get("rationale"))])
    ws.append(["Combination standard ref", _fmt(ca.get("standard_ref"))])
    ws.append(["Combination confidence", _fmt(ca.get("confidence"))])
    ws.append([])
    row = ws.max_row + 1
    pos = data.get("performance_obligations", []) or []
    row = _write_table(
        ws, row,
        ["PO ID", "Description", "Distinct", "Material right", "Series", "Standard ref", "Clause ref", "Confidence"],
        [[p.get("po_id"), p.get("description"), _fmt(p.get("distinct")), _fmt(p.get("material_right")),
          _fmt(p.get("series_treatment")), p.get("standard_ref"), p.get("clause_ref"), p.get("confidence")]
         for p in pos],
    )
    ws.cell(row=row + 1, column=1, value="Allocation")
    row = _write_table(
        ws, row + 2,
        ["PO ID", "SSP", "SSP method", "Allocated price", "Confidence"],
        [[a.get("po_id"), a.get("ssp"), a.get("ssp_method"), a.get("allocated_price"), a.get("confidence")]
         for a in data.get("allocation", []) or []],
    )
    ws.cell(row=row + 1, column=1, value="Recognition")
    _write_table(
        ws, row + 2,
        ["PO ID", "Pattern", "Method", "Confidence"],
        [[r.get("po_id"), r.get("pattern"), r.get("method"), r.get("confidence")]
         for r in data.get("recognition", []) or []],
    )
    ws.column_dimensions["B"].width = 60

    # --- Red-flag register tab ---
    rf_ws = wb.create_sheet("Red-Flag Register")
    flags = data.get("red_flags", []) or []
    _write_table(
        rf_ws, 1,
        ["Category", "Severity", "Clause ref", "Standard ref", "Excerpt", "Suggested response", "Memo section affected"],
        [[f.get("category"), f.get("severity"), f.get("clause_ref"), f.get("standard_ref"),
          f.get("excerpt"), f.get("suggested_response"), f.get("memo_section_affected")]
         for f in flags],
    )

    # --- Disclosure support tab ---
    ds_ws = wb.create_sheet("Disclosure Support")
    ds = data.get("disclosure_support") or {}
    ds_ws.append(["Field", "Value"])
    ds_ws["A1"].font = HEADER_FONT
    ds_ws["B1"].font = HEADER_FONT
    ds_ws["A1"].fill = HEADER_FILL
    ds_ws["B1"].fill = HEADER_FILL
    ds_ws.append(["Disaggregation categories", ", ".join(ds.get("disaggregation_categories", []) or [])])
    ds_ws.append(["Contract balance inputs", json.dumps(ds.get("contract_balance_inputs")) if ds.get("contract_balance_inputs") else ""])
    ds_ws.append(["Remaining PO schedule inputs", json.dumps(ds.get("remaining_po_schedule_inputs")) if ds.get("remaining_po_schedule_inputs") else ""])
    ds_ws.append(["Significant judgments inputs", json.dumps(ds.get("significant_judgments_inputs")) if ds.get("significant_judgments_inputs") else ""])
    ds_ws.column_dimensions["A"].width = 30
    ds_ws.column_dimensions["B"].width = 80

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)


def render_portfolio_xlsx(data: dict, out_path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Portfolio Rollup"
    ws.append(["Contracts reviewed", data.get("contracts_reviewed", "")])
    ws.append(["Total variable consideration exposure", data.get("total_variable_consideration_exposure", "")])
    ws.append(["High-severity contracts", ", ".join(data.get("high_severity_contracts", []) or [])])
    ws.append([])
    row = ws.max_row + 1
    heatmap = data.get("red_flag_heatmap", {}) or {}
    row = _write_table(ws, row, ["Category", "Count"], [[k, v] for k, v in heatmap.items()])
    ws.cell(row=row + 1, column=1, value="Risk-stratified list")
    _write_table(
        ws, row + 2,
        ["Contract ID", "Risk score"],
        [[r.get("contract_id"), r.get("risk_score")] for r in data.get("risk_stratified_list", []) or []],
    )
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 30

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)


# ---------------------------------------------------------------------------
# PDF memo (narrative, generated directly from JSON — see module docstring
# for why this doesn't go via the .docx)
# ---------------------------------------------------------------------------

def _p(text, style="MemoBody"):
    return Paragraph(_fmt(text).replace("\n", "<br/>"), PDF_STYLES[style])


def _pdf_table(headers, rows, col_widths=None):
    data = [[Paragraph(f"<b>{h}</b>", PDF_STYLES["BodyText"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(_fmt(v), PDF_STYLES["BodyText"]) for v in row])
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(PDF_TABLE_STYLE)
    return t


def render_contract_pdf(data: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_path), pagesize=letter,
        topMargin=0.6 * inch, bottomMargin=0.6 * inch,
        leftMargin=0.6 * inch, rightMargin=0.6 * inch,
    )
    story = []
    story.append(Paragraph(f"Contract Review Memo — {data.get('contract_id', 'Unknown Contract')}", PDF_STYLES["Title"]))
    story.append(Paragraph("IFRS 15 / ASC 606 Revenue Recognition Review", PDF_STYLES["Heading3"]))
    story.append(Spacer(1, 12))

    parties = data.get("parties", {}) or {}
    term = data.get("term", {}) or {}
    story.append(Paragraph("Contract Summary", PDF_STYLES["Heading1"]))
    story.append(_pdf_table(
        ["Field", "Value"],
        [
            ["Customer", parties.get("customer")],
            ["Reporting entity", parties.get("entity")],
            ["Term start", term.get("start")],
            ["Term end", term.get("end")],
            ["Renewal terms", term.get("renewal_terms")],
        ],
        col_widths=[1.8 * inch, 4.7 * inch],
    ))
    story.append(Spacer(1, 12))

    docs_list = data.get("documents", []) or []
    if docs_list:
        story.append(Paragraph("Document Inventory", PDF_STYLES["Heading2"]))
        story.append(_pdf_table(
            ["File", "Role", "Structural function", "Pages"],
            [[d.get("file"), d.get("role"), d.get("structural_function"), d.get("pages")] for d in docs_list],
        ))
        story.append(Spacer(1, 12))

    open_items = data.get("open_items", []) or []
    story.append(Paragraph("Open Items", PDF_STYLES["Heading1"]))
    if open_items:
        story.append(ListFlowable(
            [ListItem(_p(f"{it.get('description', '')} (referenced in: {_fmt(it.get('referenced_in'))})")) for it in open_items],
            bulletType="bullet",
        ))
    else:
        story.append(_p("None identified."))
    story.append(Spacer(1, 12))

    ca = data.get("combination_assessment") or {}
    story.append(Paragraph("Step 1 — Identification & Combination", PDF_STYLES["Heading1"]))
    story.append(_p(f"Combined: {_fmt(ca.get('combined'))}"))
    story.append(_p(_judgment_line("Assessment", ca)))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Step 2 — Performance Obligations", PDF_STYLES["Heading1"]))
    pos = data.get("performance_obligations", []) or []
    if pos:
        story.append(_pdf_table(
            ["PO", "Description", "Distinct", "Material right", "Series", "Confidence"],
            [[p.get("po_id"), p.get("description"), _fmt(p.get("distinct")), _fmt(p.get("material_right")),
              _fmt(p.get("series_treatment")), p.get("confidence")] for p in pos],
        ))
        for po in pos:
            story.append(_p(f"<b>{_fmt(po.get('po_id'))}</b>: {_judgment_line('Rationale', po)}"))
    else:
        story.append(_p("No performance obligations recorded."))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Step 3 — Transaction Price", PDF_STYLES["Heading1"]))
    tp = data.get("transaction_price", {}) or {}
    story.append(_p(f"Fixed amount: {_fmt(tp.get('fixed'))}"))
    var_components = tp.get("variable_components", []) or []
    if var_components:
        story.append(_pdf_table(
            ["Type", "Estimation method", "Amount", "Constraint applied", "Confidence"],
            [[vc.get("type"), vc.get("estimation_method"), vc.get("amount"),
              _fmt(vc.get("constraint_applied")), vc.get("confidence")] for vc in var_components],
        ))
        for vc in var_components:
            story.append(_p(_judgment_line(_fmt(vc.get("type"), "Component"), vc)))
    fc = tp.get("financing_component", {}) or {}
    story.append(_p(f"Significant financing component present: {_fmt(fc.get('present'))} — {_fmt(fc.get('rationale'))}"))
    ncc = tp.get("non_cash_consideration", {}) or {}
    story.append(_p(f"Non-cash consideration present: {_fmt(ncc.get('present'))} (fair value: {_fmt(ncc.get('fair_value'))})"))
    cptc = tp.get("consideration_payable_to_customer", {}) or {}
    story.append(_p(
        f"Consideration payable to customer present: {_fmt(cptc.get('present'))} — "
        f"distinct benefit received: {_fmt(cptc.get('distinct_benefit_received'))} — {_fmt(cptc.get('treatment'))}"
    ))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Step 4 — SSP Allocation", PDF_STYLES["Heading1"]))
    alloc = data.get("allocation", []) or []
    if alloc:
        story.append(_pdf_table(
            ["PO", "SSP", "SSP method", "Allocated price", "Confidence"],
            [[a.get("po_id"), a.get("ssp"), a.get("ssp_method"), a.get("allocated_price"), a.get("confidence")] for a in alloc],
        ))
    else:
        story.append(_p("No allocation table recorded."))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Step 5 — Recognition", PDF_STYLES["Heading1"]))
    recog = data.get("recognition", []) or []
    if recog:
        story.append(_pdf_table(
            ["PO", "Pattern", "Method", "Confidence"],
            [[r.get("po_id"), r.get("pattern"), r.get("method"), r.get("confidence")] for r in recog],
        ))
        for r in recog:
            if r.get("rationale"):
                story.append(_p(r["rationale"]))
    else:
        story.append(_p("No recognition conclusions recorded."))
    story.append(Spacer(1, 12))

    mods = data.get("modifications", []) or []
    if mods:
        story.append(Paragraph("Modification Analysis", PDF_STYLES["Heading1"]))
        for m in mods:
            story.append(_p(
                f"<b>{_fmt(m.get('amendment_ref'))}</b>: {_fmt(m.get('classification'))} "
                f"(Confidence: {_fmt(m.get('confidence'))}) — {_fmt(m.get('rationale'))}"
            ))
        story.append(Spacer(1, 12))

    pa = data.get("principal_agent") or {}
    if pa.get("applicable"):
        story.append(Paragraph("Principal / Agent & Licensing", PDF_STYLES["Heading1"]))
        story.append(_p(f"Conclusion: {_fmt(pa.get('conclusion'))} (Confidence: {_fmt(pa.get('confidence'))})"))
        indicators = pa.get("indicators", []) or []
        if indicators:
            story.append(ListFlowable([ListItem(_p(ind)) for ind in indicators], bulletType="bullet"))
        story.append(Spacer(1, 12))

    mgmt = data.get("management_comparison", []) or []
    if mgmt:
        story.append(Paragraph("Management's Stated Position", PDF_STYLES["Heading1"]))
        story.append(_pdf_table(
            ["Topic", "Management position", "Agent conclusion", "Divergent"],
            [[m.get("topic"), m.get("management_position"), m.get("agent_conclusion"), _fmt(m.get("divergent"))] for m in mgmt],
        ))
        story.append(Spacer(1, 12))

    story.append(Paragraph("Red-Flag Register", PDF_STYLES["Heading1"]))
    flags = data.get("red_flags", []) or []
    if flags:
        story.append(_pdf_table(
            ["Category", "Severity", "Clause ref", "Standard ref", "Excerpt", "Suggested response"],
            [[f.get("category"), f.get("severity"), f.get("clause_ref"), f.get("standard_ref"),
              f.get("excerpt"), f.get("suggested_response")] for f in flags],
        ))
    else:
        story.append(_p("No red flags identified."))
    story.append(Spacer(1, 12))

    ds = data.get("disclosure_support") or {}
    if ds:
        story.append(Paragraph("Disclosure Support Schedule", PDF_STYLES["Heading1"]))
        story.append(_p("Disaggregation categories: " + (", ".join(ds.get("disaggregation_categories", []) or []) or "—")))
        for label, key in [
            ("Contract balance inputs", "contract_balance_inputs"),
            ("Remaining PO schedule inputs", "remaining_po_schedule_inputs"),
            ("Significant judgments inputs", "significant_judgments_inputs"),
        ]:
            val = ds.get(key)
            story.append(_p(f"{label}: {json.dumps(val) if val else '—'}"))

    doc.build(story)


def render_portfolio_pdf(data: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out_path), pagesize=letter, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    story = [Paragraph("Portfolio Rollup", PDF_STYLES["Title"]), Spacer(1, 12)]

    story.append(_pdf_table(
        ["Field", "Value"],
        [
            ["Contracts reviewed", data.get("contracts_reviewed", "")],
            ["Total variable consideration exposure", data.get("total_variable_consideration_exposure", "")],
            ["High-severity contracts", ", ".join(data.get("high_severity_contracts", []) or [])],
        ],
        col_widths=[2.5 * inch, 4 * inch],
    ))
    story.append(Spacer(1, 12))

    heatmap = data.get("red_flag_heatmap", {}) or {}
    if heatmap:
        story.append(Paragraph("Red-Flag Heatmap", PDF_STYLES["Heading2"]))
        story.append(_pdf_table(["Category", "Count"], [[k, v] for k, v in heatmap.items()]))
        story.append(Spacer(1, 12))

    risk_list = data.get("risk_stratified_list", []) or []
    if risk_list:
        story.append(Paragraph("Risk-Stratified List", PDF_STYLES["Heading2"]))
        story.append(_pdf_table(
            ["Contract ID", "Risk score"],
            [[r.get("contract_id"), r.get("risk_score")] for r in risk_list],
        ))

    doc.build(story)


def main():
    args = sys.argv[1:]
    out_dir = None
    if "--out-dir" in args:
        k = args.index("--out-dir")
        out_dir = Path(args[k + 1])
        del args[k:k + 2]
    if len(args) != 2 or args[0] not in ("contract", "portfolio"):
        print(__doc__)
        sys.exit(1)

    kind, json_path = args[0], Path(args[1])
    out_dir = out_dir or json_path.parent
    if not json_path.exists():
        print(f"Input JSON not found: {json_path}")
        sys.exit(1)

    data = json.loads(json_path.read_text(encoding="utf-8"))
    stem = json_path.stem

    if kind == "contract":
        docx_path = out_dir / (f"{stem}-memo.docx")
        xlsx_path = out_dir / (f"{stem}-workbook.xlsx")
        pdf_path = out_dir / (f"{stem}-memo.pdf")
        render_contract_docx(data, docx_path)
        render_contract_xlsx(data, xlsx_path)
        render_contract_pdf(data, pdf_path)
        print(f"Wrote {docx_path}")
        print(f"Wrote {xlsx_path}")
        print(f"Wrote {pdf_path}")
    else:
        xlsx_path = out_dir / (f"{stem}.xlsx")
        pdf_path = out_dir / (f"{stem}.pdf")
        render_portfolio_xlsx(data, xlsx_path)
        render_portfolio_pdf(data, pdf_path)
        print(f"Wrote {xlsx_path}")
        print(f"Wrote {pdf_path}")


if __name__ == "__main__":
    main()
