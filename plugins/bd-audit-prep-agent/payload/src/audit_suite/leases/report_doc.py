"""Word findings report for the lease module: summary first, then the detail, next to the workbook.

Output/05_Leases/Lease_Findings_Report.docx is written on every Phase 2 run from the same EngagementResults the
workbook is built from -- no figure is computed here that the engine did not compute, and every flag keeps the wording
Phase 1 or the engine gave it (a flag is a variance or an open point, never a conclusion).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import openpyxl
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from audit_suite.core.firm import load_profile
from audit_suite.core.paths import REPO_ROOT

NAVY = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x5A, 0x64, 0x78)
REPORT_NAME = "Lease_Findings_Report.docx"


# --------------------------------------------------------------------------- inputs
def _group_profile(ancillary: Path | None) -> dict:
    out = {}
    if not ancillary or not Path(ancillary).is_file():
        return out
    try:
        ws = openpyxl.load_workbook(ancillary, data_only=True, read_only=True)["Entity & Group Profile"]
        for row in ws.iter_rows(values_only=True):
            if row and row[0] and len(row) > 1 and row[1] is not None:
                out.setdefault(str(row[0]).strip(), str(row[1]).strip())
    except (KeyError, OSError, ValueError):
        pass
    return out


def _register() -> tuple[str, str, str]:
    """(last review date, next review due, status text for IFRS 16 / ASC 842) from knowledge/REGISTER.md."""
    path = REPO_ROOT / "knowledge" / "REGISTER.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return "not found", "", "knowledge register not found"
    m = re.search(r"Last full review: \*\*(\d{4}-\d{2}-\d{2})\*\*.*?Next review due: \*\*(\d{4}-\d{2}-\d{2})\*\*", text)
    row = next((ln for ln in text.splitlines() if ln.startswith("| IFRS 16")), "")
    cells = [c.strip() for c in row.strip("|").split("|")] if row else []
    status = cells[3] if len(cells) > 3 else "not recorded"
    return (m.group(1), m.group(2), status) if m else ("not recorded", "", status)


def _abstraction_log(out_path) -> dict:
    """Working/05_Leases/abstraction_log.json: documents handled without a record of their own."""
    import json
    from audit_suite.core.paths import working_dir
    try:
        return {k: v for k, v in json.loads((working_dir("leases") / "abstraction_log.json").read_text(encoding="utf-8")).items()
                if str(v).strip()}
    except (OSError, ValueError):
        return {}


# --------------------------------------------------------------------------- figures
def _liability_at(amort, as_of: date | None):
    """Closing liability of the last period on or before the as-of date (None before commencement)."""
    if amort is None or not amort.schedule:
        return None
    rows = [r for r in amort.schedule if as_of is None or r.period_date <= as_of]
    if not rows:
        return None
    return rows[-1].closing_liability


def _status(cid, rec, results) -> str:
    if rec.exclude_from_amortization:
        return "Held back / excluded"
    if rec.modification_test and rec.modification_test.conclusion == "modification":
        return f"Spliced into {rec.modification_test.base_contract_id}"
    if cid in results.amortizations:
        return "Measured"
    return "Not measured (see findings)"


def _classification(cid, results) -> str:
    cl = results.classifications.get(cid) or []
    asc = next((c.classification for c in cl if c.framework == "ASC842"), None)
    return asc.title() if asc else "-"


def _money(v, ccy=""):
    return "-" if v is None else f"{ccy} {v:,.0f}".strip()


# --------------------------------------------------------------------------- docx helpers
def _shade(cell, hex_fill):
    tc = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc.append(shd)


def _table(doc, headers, rows, widths_cm):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold, run.font.size, run.font.color.rgb = True, Pt(8.5), RGBColor(0xFF, 0xFF, 0xFF)
        _shade(c, "1F3864")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run("" if v is None else str(v))
            run.font.size = Pt(8.5)
    t.autofit = False   # widths are honoured only with autofit off and the grid columns set too
    for i, w in enumerate(widths_cm):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(widths_cm):
            row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def _heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for r in h.runs:
        r.font.color.rgb = NAVY
    return h


def _bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_prefix:
        p.add_run(bold_prefix).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(2)
    return p


# --------------------------------------------------------------------------- report
def build_report(results, out_path: Path, ancillary: Path | None = None) -> Path:
    from .workbook_builder import is_judgment

    profile = _group_profile(ancillary)
    firm = load_profile()
    reg_date, reg_next, reg_status = _register()
    as_of = results.as_of
    recs = results.records

    measured = [c for c, r in recs.items() if _status(c, r, results) == "Measured"]
    held = [c for c, r in recs.items() if r.exclude_from_amortization]
    tier1 = [f for f in results.all_flags if not is_judgment(f, results)]
    tier2 = [f for f in results.all_flags if is_judgment(f, results)]

    by_ccy_initial, by_ccy_now = defaultdict(float), defaultdict(float)
    for cid in measured:
        rec, am = recs[cid], results.amortizations[cid]
        ccy = rec.base_payment.currency if rec.base_payment else rec.functional_currency
        by_ccy_initial[ccy] += am.initial_liability
        now = _liability_at(am, as_of)
        if now is not None:
            by_ccy_now[ccy] += now

    comparison = []
    for cid, row in results.client_schedule.items():
        am = results.amortizations.get(cid)
        client = row.get("Initial ROU asset (client)")
        if am is not None and isinstance(client, (int, float)):
            var = am.initial_rou - client
            comparison.append((cid, am.initial_rou, client, var, abs(var) > results.materiality_threshold,
                               row.get("Client notes") or ""))

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2)
    # The body-level section is always the LAST one, so keep the portrait size now, before adding sections.
    page_w, page_h = sec.page_width, sec.page_height
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)

    # ---- title block
    p = doc.add_paragraph()
    r = p.add_run(firm.name if not firm.name.startswith("[") else "Audit working paper")
    r.font.size, r.font.color.rgb = Pt(9), GREY
    t = doc.add_paragraph()
    tr = t.add_run("Lease Accounting Review — Findings Report")
    tr.bold, tr.font.size, tr.font.color.rgb = True, Pt(18), NAVY
    sub = doc.add_paragraph()
    sub.add_run(f"{profile.get('Group', results.engagement_name)} · IFRS 16 / ASC 842 · position at "
                f"{as_of.isoformat() if as_of else 'the run date'}").font.color.rgb = GREY
    d = doc.add_paragraph()
    dr = d.add_run("DRAFT for engagement-team review. Every flag below is a variance or an open point requiring "
                   "the team's judgment — not a conclusion.")
    dr.italic, dr.font.size = True, Pt(9)

    # ---- 1. summary
    _heading(doc, "1. Summary")
    log = _abstraction_log(out_path)
    n_docs = len(results.intake_log) or len(recs)
    doc.add_paragraph(
        f"{n_docs} documents were read. They produced {len(recs)} lease records, and {len(log)} document(s) are "
        f"explained without a record of their own (section 4). "
        f"{len(measured)} leases were measured "
        f"with a full liability and right-of-use schedule; {len(held)} are held back or excluded, each with its reason "
        f"in section 4. The review raised {len(tier1)} structural points (Tier 1 — data or documents needed before a "
        f"figure can be relied on) and {len(tier2)} judgment points (Tier 2 — reviewer to agree the conclusion).")
    rows = [("Documents in the population", len(results.intake_log) or len(recs)),
            ("Lease records written", len(recs)),
            ("Leases measured (schedule produced)", len(measured)),
            ("Held back or excluded", len(held)),
            ("Tier 1 structural points", len(tier1)),
            ("Tier 2 judgment points", len(tier2))]
    for ccy in sorted(by_ccy_initial):
        rows.append((f"Initial lease liabilities measured ({ccy})", _money(by_ccy_initial[ccy], ccy)))
        rows.append((f"Lease liability at {as_of.isoformat() if as_of else 'as-of'} ({ccy})", _money(by_ccy_now.get(ccy), ccy)))
    _table(doc, ["Measure", "Result"], rows, [11, 6])

    _heading(doc, "Key messages", 2)
    for cid in held:
        _bullet(doc, f" {recs[cid].exclusion_reason}", bold_prefix=f"{cid} held back:")
    above = [c for c in comparison if c[4]]
    if above:
        _bullet(doc, f" {len(above)} lease(s) differ from the client's schedule by more than the materiality threshold "
                     f"(initial ROU asset): {', '.join(c[0] for c in above)}. See section 5.",
                bold_prefix="Client schedule:")
    finance = [c for c in measured if _classification(c, results) == "Finance"]
    if finance:
        _bullet(doc, f" {', '.join(finance)} classified as finance leases under ASC 842 (IFRS 16 has a single model).",
                bold_prefix="Classification:")
    if tier1:
        _bullet(doc, f" {len(tier1)} structural point(s) need data or documents from the client or the team (section 6).",
                bold_prefix="Open data points:")

    # ---- 2. results (landscape: nine columns)
    land = doc.add_section()
    land.orientation = WD_ORIENT.LANDSCAPE
    land.page_width, land.page_height = page_h, page_w
    land.left_margin = land.right_margin = Cm(2)
    _heading(doc, "2. Lease-by-lease results")
    doc.add_paragraph("Amounts are in each lease's payment currency and are not translated. Liability at the as-of "
                      "date is the closing balance of the last month on or before that date.").runs[0].font.size = Pt(9)
    rows = []
    for cid, rec in sorted(recs.items()):
        am = results.amortizations.get(cid)
        rr = results.resolved_rates.get(cid)
        ccy = rec.base_payment.currency if rec.base_payment else rec.functional_currency
        rows.append((cid, rec.counterparty, ccy,
                     f"{rec.commencement_date or '-'} to {rec.expiry_date or '-'}",
                     _classification(cid, results),
                     f"{rr.rate:.2%} ({rr.tier})" if rr and rr.rate else "-",
                     _money(am.initial_liability) if am else "-",
                     _money(_liability_at(am, as_of)) if am else "-",
                     _status(cid, rec, results)))
    _table(doc, ["Contract", "Counterparty", "Ccy", "Term", "ASC 842", "Rate", "Initial liability",
                 "Liability at as-of", "Status"], rows, [2.4, 4.6, 1.1, 4.4, 1.8, 2.8, 2.6, 2.6, 3.4])

    port = doc.add_section()
    port.orientation = WD_ORIENT.PORTRAIT
    port.page_width, port.page_height = page_w, page_h
    port.left_margin = port.right_margin = Cm(2)

    # ---- 3. key judgments
    _heading(doc, "3. Key judgments made in reading the contracts")
    doc.add_paragraph("Phase 1 (reading the contracts) records every judgment with its reasoning and clause "
                      "reference; the engine then calculates. The judgments a reviewer should agree:")
    for f in tier2:
        _bullet(doc, f" {f.description}", bold_prefix=f"{f.code.replace('_', ' ').title()}:")

    # ---- 4. held back
    _heading(doc, "4. Documents held back, excluded, or explained without a record")
    _table(doc, ["Contract", "Reason"], [(c, recs[c].exclusion_reason or "-") for c in held]
           + [(k, f"No separate record: {v}") for k, v in sorted(log.items())], [3, 14])

    # ---- 5. comparison
    _heading(doc, "5. Comparison with the client's schedule")
    if comparison:
        doc.add_paragraph(f"Materiality threshold for this comparison: {results.materiality_threshold:,.0f}. A "
                          "difference is a variance to investigate, not a conclusion on which figure is right.")
        _table(doc, ["Contract", "Initial ROU (recalculated)", "Initial ROU (client)", "Difference", "Above threshold?",
                     "Client note"],
               [(c, _money(a), _money(b), _money(v), "YES" if big else "no", note) for c, a, b, v, big, note in comparison],
               [2.2, 2.8, 2.8, 2.4, 1.8, 5.4])
    else:
        doc.add_paragraph("No client-prepared schedule was supplied, or none of its rows could be compared.")

    # ---- 6. decisions and data needed
    _heading(doc, "6. Data and decisions needed from the engagement team")
    for f in tier1:
        _bullet(doc, f" {f.description}", bold_prefix=f"{f.code.replace('_', ' ').title()}:")
    asks = [f for f in tier2 if re.search(r"\bconfirm|team to|needs the team|obtain\b", f.description, re.I)]
    for f in asks:
        _bullet(doc, f" {f.description}", bold_prefix="Confirm — ")

    # ---- 7. basis
    _heading(doc, "7. Basis, scope and limitations")
    for text in (
        f"Standards: IFRS 16 Leases (including the 2024 sale-and-leaseback amendment, effective 1 January 2024) and "
        f"ASC 842 Leases; register status: {reg_status}. Knowledge register reviewed {reg_date}"
        + (f" (next review due {reg_next})" if reg_next else "") + ". Where ASC 842 is shown as Unverified, run "
        "/update-knowledge before relying on recent ASC 842 updates.",
        f"Framework selector for this engagement: {profile.get('Framework selector', 'not stated')}. Lessee accounting "
        "only; subleases are recorded against the head lease.",
        "Method: contracts were read and abstracted into structured records with reasoning (Phase 1); discount rates, "
        "classification and the amortisation schedules were then calculated by deterministic code with no AI "
        "involvement (Phase 2). The workbook Lease_Abstraction_Output.xlsx holds every schedule as live formulas.",
        "Discount rates come from the client's IBR table and, where elected, the risk-free curve; no rate is "
        "extrapolated or assumed. Bundled fees are split by relative standalone selling price only when prices are "
        "supplied.",
        "Scanned documents without a text layer were read from the page image and are flagged for agreement to the "
        "original.",
    ):
        _bullet(doc, " " + text)

    # sign-off
    _heading(doc, "Review", 2)
    _table(doc, ["Role", "Name", "Date"], [(s, "", "") for s in (firm.signoffs or ["Prepared by", "Reviewed by"])],
           [5, 7, 4])

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path
