"""
Step 8 — Workpaper & Summary Generation.

Assembles the Excel deliverable per docs/io-spec.md Section 6 — one
workbook, these tabs in this order:

  1. Cover / Engagement Summary  (incl. per-component roll-up, EQCR call-outs, pre-delivery checklist)
  2. Bank Tracker
  3. AR Tracker            (Negative rows use the distinct status vocabulary — never "Outstanding")
  4. Legal Tracker
  5. Intercompany Matching
  6. Exception Schedule    (all tiers, standard reference included; Suspense list beneath)
  7. Reconciliation Detail
  8. Unconfirmed / Alternative-Procedures Candidates
  9. Chase Log
  10. Changelog

Formatting standards (io-spec.md Sections 8-9):
  - Arial throughout; bold header row with a fill colour.
  - Status colour coding: Outstanding=amber, Received-Clean=green,
    Exception=red, Suspense=grey, Negative-No-Reply=neutral blue.
  - Tier 0 items get a distinct purple marker, separate from routine Tier 2.
  - Every translated (FX) figure carries its rate source as a cell comment.
  - Reconciliation and intercompany variance columns are Excel formulas,
    not hardcoded results, so a reviewer can trace every variance back to
    its inputs. The file is recalculated with LibreOffice headless when
    available so cached values exist for tools that don't recalculate.
  - Trackers are grouped by component (a band row per entity), never one
    flattened cross-entity list.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config, rules
from . import tracking as trk
from .exception_schedule import PRIOR_YEAR_PREFIX

FONT = "Arial"
NAVY = "1F3864"
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
BAND_FILL = PatternFill("solid", fgColor="D9E1F2")
INPUT_FILL = PatternFill("solid", fgColor="FFFFFF")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

STATUS_FILLS = {
    trk.OUTSTANDING: "FFE699",
    trk.RECEIVED_CLEAN: "C6EFCE",
    trk.RECEIVED_EXCEPTION: "FFC7CE",
    trk.NEGATIVE_DISAGREEMENT: "FFC7CE",
    trk.RECEIVED_PENDING: "FFF2CC",
    trk.SUSPENSE: "D9D9D9",
    trk.NEGATIVE_NO_REPLY: "DDEBF7",
    trk.PENDING_COMPONENT: "FFE699",
    trk.NOT_SENT: "BFBFBF",
}
TIER_FILLS = {
    rules.TIER_0_ESCALATE: ("7030A0", "FFFFFF"),  # distinct purple — never confused with routine red
    rules.TIER_1_STRUCTURAL: ("F4B084", "000000"),
    rules.TIER_2_GRADUATED: ("FCE4D6", "000000"),
}
TIER_LABELS = {rules.TIER_0_ESCALATE: "▲ TIER 0 — ESCALATE", rules.TIER_1_STRUCTURAL: "Tier 1", rules.TIER_2_GRADUATED: "Tier 2"}
NUM = "#,##0.00;[Red](#,##0.00);-"
RATE = "0.0000"


# ---------------------------------------------------------------------------
# Cell helpers
# ---------------------------------------------------------------------------


def _font(**kw) -> Font:
    return Font(name=FONT, size=kw.pop("size", 10), **kw)


def _title(ws, title: str, subtitle: str) -> None:
    ws["A1"] = title
    ws["A1"].font = _font(size=14, bold=True, color=NAVY)
    ws["A2"] = subtitle
    ws["A2"].font = _font(size=9, italic=True, color="595959")


def _headers(ws, row: int, headers: list[str], widths: list[int]) -> None:
    for col, (text, width) in enumerate(zip(headers, widths), 1):
        cell = ws.cell(row, col, text)
        cell.font = _font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[row].height = 30
    ws.freeze_panes = ws.cell(row + 1, 1)


def _write_row(ws, row: int, values: list, *, formats: dict[int, str] | None = None) -> None:
    formats = formats or {}
    for col, value in enumerate(values, 1):
        cell = ws.cell(row, col, value)
        cell.font = _font()
        cell.border = BORDER
        cell.alignment = Alignment(vertical="top", wrap_text=isinstance(value, str) and len(value) > 40)
        if col in formats:
            cell.number_format = formats[col]


def _band(ws, row: int, text: str, ncols: int) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row, col)
        cell.fill = BAND_FILL
        cell.border = BORDER
    ws.cell(row, 1, text).font = _font(bold=True, color=NAVY)


def _status_fill(cell, status: str) -> None:
    color = STATUS_FILLS.get(status)
    if color:
        cell.fill = PatternFill("solid", fgColor=color)


def _tier_cell(cell, tier: str | None) -> None:
    if not tier:
        return
    bg, fg = TIER_FILLS[tier]
    cell.value = TIER_LABELS[tier]
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = _font(bold=True, color=fg)


def _d(value) -> str | None:
    return value.isoformat() if isinstance(value, date) else (value or None)


def _history(row) -> str:
    return "\n".join(f"{d.isoformat() if d else ''} {status}" + (f" — {note}" if note else "") for d, status, note in row.status_history)


def _worst_tier_by_reference(exceptions) -> dict[str, str]:
    order = {rules.TIER_0_ESCALATE: 0, rules.TIER_1_STRUCTURAL: 1, rules.TIER_2_GRADUATED: 2}
    out: dict[str, str] = {}
    for e in exceptions:
        ref = e.reference.strip().lower()
        if ref not in out or order[e.tier] < order[out[ref]]:
            out[ref] = e.tier
    return out


def _row_tier(row, tiers: dict[str, str]) -> str | None:
    order = {rules.TIER_0_ESCALATE: 0, rules.TIER_1_STRUCTURAL: 1, rules.TIER_2_GRADUATED: 2}
    found = [tiers[k] for k in (row.record_reference.strip().lower(), row.account_ref.strip().lower(), row.counterparty.strip().lower()) if k in tiers]
    return min(found, key=lambda t: order[t]) if found else None


def _grouped(rows):
    """Yield (entity, rows) in entity order — one band per component."""
    entities = sorted({r.entity for r in rows})
    for entity in entities:
        yield entity, [r for r in rows if r.entity == entity]


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------


def _tracker_tab(ws, title, rows, tiers, columns, value_fn, formats, status_col):
    _title(ws, title, "Grouped by component. Status colours per io-spec.md Section 9; ▲ marks a Tier 0 item.")
    headers = ["Flag"] + [c[0] for c in columns]
    widths = [18] + [c[1] for c in columns]
    _headers(ws, 3, headers, widths)
    r = 4
    for entity, group in _grouped(rows):
        _band(ws, r, entity or "(entity not identified)", len(headers))
        r += 1
        for row in group:
            _write_row(ws, r, [None] + value_fn(row), formats={k + 1: v for k, v in formats.items()})
            _tier_cell(ws.cell(r, 1), _row_tier(row, tiers))
            _status_fill(ws.cell(r, status_col + 1), row.status)
            r += 1
    return r


def _bank_tab(wb, tracking, tiers):
    ws = wb.create_sheet("Bank Tracker")
    cols = [("Bank", 24), ("Account(s)", 26), ("Template", 20), ("Form", 10), ("Ccy", 6), ("Balance in request", 16),
            ("Recipient", 30), ("Status", 24), ("Draft created", 12), ("First chase due", 12), ("Business days outstanding", 11),
            ("Chase stage", 10), ("Reminders", 9), ("Response received", 12), ("Channel", 9), ("Sender", 28),
            ("Confirmed balance", 16), ("Response file", 30), ("Letter file (Drive)", 30), ("Gmail draft", 26), ("Notes", 40), ("Status history", 50)]

    def values(r):
        return [r.counterparty, r.account_ref, r.template_used, r.sub_type, r.currency, r.balance, r.recipient_email, r.status,
                _d(r.sent_date), _d(r.due_date), r.days_outstanding, r.chase_stage, r.chase_count or None,
                _d(r.response_received_date), r.response_channel, r.sender_email, r.confirmed_balance, r.response_artifact_id,
                r.drive_file_id, r.gmail_draft_id, "\n".join(r.notes), _history(r)]

    rows = [r for r in tracking.rows if r.confirmation_type == "bank"]
    _tracker_tab(ws, "Bank Tracker", rows, tiers, cols, values, {6: NUM, 17: NUM}, 8)


def _ar_tab(wb, tracking, tiers):
    ws = wb.create_sheet("AR Tracker")
    cols = [("Customer", 30), ("Confirmation type", 16), ("Ccy", 6), ("Balance in request", 16), ("Recipient", 30),
            ("Status", 28), ("Draft created", 12), ("First chase due", 12), ("Business days outstanding", 11), ("Chase stage", 10),
            ("Reminders", 9), ("Response received", 12), ("Sender", 28), ("Confirmed / stated balance", 16), ("Response file", 26),
            ("Letter file (Drive)", 30), ("Notes", 40), ("Status history", 50)]

    def values(r):
        # Negative rows: no chase columns at all — never shown as owed a follow-up.
        chase = [None, None, None, None] if r.is_negative else [_d(r.due_date), r.days_outstanding, r.chase_stage, r.chase_count or None]
        return [r.counterparty, r.sub_type, r.currency, r.balance, r.recipient_email, r.status, _d(r.sent_date), *chase,
                _d(r.response_received_date), r.sender_email, r.confirmed_balance, r.response_artifact_id, r.drive_file_id,
                "\n".join(r.notes), _history(r)]

    rows = [r for r in tracking.rows if r.confirmation_type == "ar"]
    _tracker_tab(ws, "AR Tracker", rows, tiers, cols, values, {4: NUM, 14: NUM}, 6)


def _legal_tab(wb, tracking, tiers, intake_result):
    ws = wb.create_sheet("Legal Tracker")
    cols = [("Law firm", 24), ("Matter", 44), ("Letter", 11), ("Asserted / Unasserted", 12), ("Management's assessment", 16),
            ("Estimated exposure", 16), ("Ccy", 6), ("Unbilled / unpaid fees", 14), ("Substantive attention", 12), ("Recipient", 30),
            ("Status", 24), ("Draft created", 12), ("Business days outstanding", 11), ("Chase stage", 10), ("Response received", 12),
            ("Response type", 12), ("Notes", 40), ("Status history", 50)]

    def values(r):
        pop = intake_result.legal.loc[r.source_row] if r.source_row is not None else {}
        exposure = pop.get("Estimated Exposure (Local Currency)", "") if len(pop) else ""
        return [r.counterparty, r.account_ref, "Bring-down" if r.confirmation_type == "legal-bring-down" else "Original",
                r.sub_type, str(pop.get("Management's Assessment", "")) if len(pop) else "",
                exposure if exposure not in ("", None) else None, r.currency,
                pop.get("Unbilled/Unpaid Fees at Period-End (Local Currency)") if len(pop) else None,
                str(pop.get("Substantive Attention Confirmed?", "")) if len(pop) else "", r.recipient_email, r.status,
                _d(r.sent_date), r.days_outstanding, r.chase_stage, _d(r.response_received_date), r.legal_response_type,
                "\n".join(r.notes), _history(r)]

    rows = [r for r in tracking.rows if r.confirmation_type in ("legal", "legal-bring-down")]
    _tracker_tab(ws, "Legal Tracker", rows, tiers, cols, values, {6: NUM, 8: NUM}, 11)


def _intercompany_tab(wb, recon, tracking, group_ccy, fx_source):
    ws = wb.create_sheet("Intercompany Matching")
    _title(ws, "Intercompany Matching", "ISA 600-adjacent balance agreement — each side in its own currency, then both translated at the same rate date. Likely cause is proposed, not concluded.")
    headers = ["Component A", "Balance A", "Ccy A", "Rate A", f"A in {group_ccy}", "Component B", "Balance B", "Ccy B", "Rate B",
               f"B in {group_ccy}", f"Variance ({group_ccy})", f"Tolerance ({group_ccy})", "Within tolerance?", "Likely cause (proposed)",
               "Nature of balance", "Rate date", "Request status (A / B side)"]
    _headers(ws, 3, headers, [26, 14, 6, 9, 14, 26, 14, 6, 9, 14, 14, 12, 10, 50, 40, 11, 36])
    status_by_side = {}
    for row in tracking.rows:
        if row.confirmation_type == "intercompany":
            status_by_side.setdefault(row.source_row, []).append(row.status)
    r = 4
    for ic in recon.intercompany:
        _write_row(ws, r, [
            ic.component_a, ic.balance_a, ic.currency_a, ic.rate_a, f'=IF(D{r}="","",B{r}*D{r})',
            ic.component_b, ic.balance_b, ic.currency_b, ic.rate_b, f'=IF(I{r}="","",G{r}*I{r})',
            f'=IF(OR(E{r}="",J{r}=""),"",E{r}-J{r})', ic.tolerance_amount,
            f'=IF(K{r}="","Not assessed",IF(ABS(K{r})<=L{r},"Yes","No"))', ic.likely_cause, ic.nature,
            _d(ic.rate_date), " / ".join(status_by_side.get(ic.source_row, [])),
        ], formats={2: NUM, 4: RATE, 5: NUM, 7: NUM, 9: RATE, 10: NUM, 11: NUM, 12: NUM})
        for col in (5, 10, 11):
            ws.cell(r, col).comment = Comment(f"Translated at the {ic.rate_date} rate. FX Rate Source: {ic.fx_rate_source or fx_source}", "Confirmation Agent")
        if ic.within_tolerance is False:
            ws.cell(r, 13).fill = PatternFill("solid", fgColor=STATUS_FILLS[trk.RECEIVED_EXCEPTION])
        r += 1


def _exception_tab(wb, exceptions, tracking):
    ws = wb.create_sheet("Exception Schedule")
    _title(ws, "Exception Schedule", "Every flag is a variance or gap requiring investigation — never a conclusion. Disposition columns are for the engagement team.")
    headers = ["#", "Tier", "Step", "Entity", "Area", "Reference", "Description", "Standard", "Team disposition", "Reviewer", "Date"]
    _headers(ws, 3, headers, [5, 24, 13, 24, 26, 36, 70, 22, 30, 14, 11])
    r = 4
    for n, e in enumerate(exceptions, 1):
        _write_row(ws, r, [n, None, e.source_step, e.entity, e.sheet, e.reference, e.description, e.standard_reference, None, None, None])
        _tier_cell(ws.cell(r, 2), e.tier)
        ws.cell(r, 7).alignment = Alignment(wrap_text=True, vertical="top")
        r += 1

    r += 2
    ws.cell(r, 1, "Suspense list — responses not matched to a request, or held pending a Tier 0 review").font = _font(bold=True, color=NAVY)
    r += 1
    sus_headers = ["#", "Source", "Reference", "Sender", "Received", "Stated balance", "Reason held"]
    for col, text in enumerate(sus_headers, 1):
        cell = ws.cell(r, col, text)
        cell.font = _font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.border = BORDER
    r += 1
    for n, item in enumerate(tracking.suspense, 1):
        _write_row(ws, r, [n, item.get("Source"), item.get("Reference"), item.get("Sender"), item.get("Received"),
                           item.get("Confirmed Balance"), item.get("Reason")])
        for col in range(1, 8):
            ws.cell(r, col).fill = PatternFill("solid", fgColor=STATUS_FILLS[trk.SUSPENSE])
        r += 1
    if not tracking.suspense:
        ws.cell(r, 1, "None").font = _font(italic=True)


def _reconciliation_tab(wb, recon, group_ccy, fx_source):
    ws = wb.create_sheet("Reconciliation Detail")
    _title(ws, "Reconciliation Detail", "Local currency first. Variance, tolerance and translated columns are formulas — trace any figure to its inputs. Tested variance = confirmed vs GL where a response exists, else request vs GL.")
    headers = ["Type", "Entity", "Reference", "Ccy", "Balance in request", "GL @ confirmation date", "Request − GL",
               "Confirmed balance", "Confirmed − GL", "Variance tested", "Abs. tolerance (local)", "Tolerance %", "Basis",
               "Tolerance amount", "Within tolerance?", "Rollforward required", "GL @ period-end", "Rollforward movement",
               "Rate @ confirmation date", "Rate @ period-end", f"Tested variance in {group_ccy} @ conf. rate",
               f"Tested variance in {group_ccy} @ PE rate", "FX-only variance?", "FX rate source", "Notes"]
    _headers(ws, 3, headers, [7, 24, 36, 6, 15, 15, 13, 15, 13, 13, 12, 9, 9, 13, 10, 10, 15, 13, 10, 10, 14, 14, 9, 40, 36])
    r = 4
    for x in sorted(recon.results, key=lambda x: (x.confirmation_type, x.entity, x.record_reference)):
        foreign = x.currency.upper() != group_ccy
        _write_row(ws, r, [
            x.confirmation_type.upper(), x.entity, x.record_reference, x.currency, x.population_balance, x.gl_confirmation_date,
            f'=IF(OR(E{r}="",F{r}=""),"",E{r}-F{r})',
            x.confirmed_balance,
            f'=IF(OR(H{r}="",F{r}=""),"",H{r}-F{r})',
            f'=IF(I{r}<>"",I{r},G{r})',
            x.tolerance_abs_local, x.tolerance_pct, x.tolerance_basis,
            f'=IF(F{r}="","",IF(M{r}="absolute",K{r},IF(M{r}="lesser",MIN(K{r},L{r}*ABS(F{r})),MAX(K{r},L{r}*ABS(F{r})))))',
            f'=IF(OR(J{r}="",N{r}=""),"",IF(ABS(J{r})<=N{r},"Yes","No"))',
            "Y" if x.rollforward_required else "N", x.gl_period_end,
            f'=IF(OR(P{r}<>"Y",Q{r}="",F{r}=""),"",Q{r}-F{r})',
            x.rate_confirmation_date, x.rate_period_end,
            f'=IF(OR(J{r}="",S{r}=""),"",J{r}*S{r})',
            f'=IF(OR(J{r}="",T{r}=""),"",J{r}*T{r})',
            "Yes" if x.is_fx_only_variance else "No",
            x.fx_rate_source if foreign else "Group currency — no translation",
            "\n".join(x.notes),
        ], formats={5: NUM, 6: NUM, 7: NUM, 8: NUM, 9: NUM, 10: NUM, 11: NUM, 12: "0.0%", 14: NUM, 17: NUM, 18: NUM,
                    19: RATE, 20: RATE, 21: NUM, 22: NUM})
        if foreign:
            for col in (19, 20, 21, 22):
                ws.cell(r, col).comment = Comment(f"FX Rate Source: {x.fx_rate_source}", "Confirmation Agent")
        if x.within_tolerance is False:
            ws.cell(r, 15).fill = PatternFill("solid", fgColor=STATUS_FILLS[trk.RECEIVED_EXCEPTION])
        r += 1


def _unconfirmed_tab(wb, tracking):
    ws = wb.create_sheet("Unconfirmed-Alt Procedures")
    _title(ws, "Unconfirmed / Alternative-Procedures Candidates",
           "Positive and legal requests without a usable response as of the run date. Candidates only — the agent does not select or perform alternative procedures.")
    headers = ["Type", "Entity", "Reference", "Status", "Business days outstanding", "Chase stage", "Balance / exposure", "Ccy",
               "Why listed", "Alternative procedure performed", "Evidence reference", "Reviewer"]
    _headers(ws, 3, headers, [10, 24, 44, 26, 11, 10, 15, 6, 44, 34, 24, 14])
    r = 4
    for row in tracking.rows:
        if row.is_negative or row.confirmation_type == "intercompany":
            continue
        if row.status == trk.OUTSTANDING:
            why = "No response past the final reminder point" if row.chase_stage == "escalate" else "No response yet"
        elif row.status == trk.SUSPENSE:
            why = "Response held pending Tier 0 review — not relied on"
        elif row.status == trk.NOT_SENT:
            why = "Request not sent (Tier 0/1 gate or no recipient)"
        elif row.status == trk.RECEIVED_PENDING:
            why = "Response reported but no confirmed balance / type logged"
        else:
            continue
        _write_row(ws, r, [row.confirmation_type.upper(), row.entity, row.record_reference, row.status, row.days_outstanding,
                           row.chase_stage, row.balance, row.currency, why, None, None, None], formats={7: NUM})
        _status_fill(ws.cell(r, 4), row.status)
        r += 1


def _chase_tab(wb, chase_batch):
    ws = wb.create_sheet("Chase Log")
    _title(ws, "Chase Log", "Positive and legal requests only — negative AR confirmations are never chased. Drafts only; a person sends each one.")
    headers = ["Chase date", "Type", "Entity", "Reference", "Recipient", "Original draft date", "Business days outstanding",
               "Reminder", "Gmail draft", "Letter file (Drive)", "Note"]
    _headers(ws, 3, headers, [11, 10, 24, 44, 30, 12, 11, 10, 30, 30, 44])
    r = 4
    for e in chase_batch.log if chase_batch else []:
        _write_row(ws, r, [_d(e.chase_date), e.confirmation_type.upper(), e.entity, e.record_reference, e.recipient_email,
                           _d(e.sent_date), e.business_days_outstanding, e.tier, e.gmail_draft_id, e.drive_file_id, e.note])
        r += 1


def _changelog_tab(wb, assumptions: list[tuple[str, str, str]]):
    ws = wb.create_sheet("Changelog")
    _title(ws, "Changelog", "Every assumption the agent made during this run. The team accepts or overrides each one; none is final until reviewed.")
    headers = ["#", "Assumption / flag", "Tier", "Record(s) affected", "Status", "Reviewer", "Date"]
    _headers(ws, 3, headers, [5, 90, 10, 30, 22, 14, 11])
    for n, (text, tier, affected) in enumerate(assumptions, 1):
        _write_row(ws, 3 + n, [n, text, tier, affected, "Pending", None, None])
        ws.cell(3 + n, 2).alignment = Alignment(wrap_text=True, vertical="top")


def _cover_tab(wb, intake_result, tracking, exceptions, recon, chase_batch, *, as_of, dry_run, changelog_count):
    ws = wb.active
    ws.title = "Cover"
    eng = intake_result.engagement
    ws.column_dimensions["A"].width = 38
    for col in "BCDEFGHIJ":
        ws.column_dimensions[col].width = 16
    ws["A1"] = f"{eng.get('Client Name', '')} — External Confirmations Workpaper"
    ws["A1"].font = _font(size=16, bold=True, color=NAVY)
    ws["A2"] = "Prepared by the Confirmation Management Agent — DRAFT for engagement team review. Flags are variances requiring investigation, not conclusions."
    ws["A2"].font = _font(size=9, italic=True, color="595959")

    r = 4
    facts = [
        ("Engagement code", eng.get("Engagement Code", "")),
        ("Period-end date", eng.get("Period-End Date", "")),
        ("Confirmation date — Bank / AR / Legal", f"{eng.get('Confirmation Date (Bank)', '')} / {eng.get('Confirmation Date (AR)', '')} / {eng.get('Confirmation Date (Legal)', '')}"),
        ("Group reporting currency", eng.get("Group Reporting Currency", "")),
        ("Group materiality", eng.get("Group Materiality", "")),
        ("FX rate source", eng.get("FX Rate Source & Convention", "")),
        ("Status as of", as_of.isoformat()),
        ("Run mode", "DRY RUN — no Gmail drafts or Drive files were created" if dry_run else "LIVE — Gmail drafts and Drive files created (nothing sent)"),
        ("Engagement partner / manager / EQCR", f"{eng.get('Engagement Partner', '')} / {eng.get('Engagement Manager', '')} / {eng.get('EQCR', '')}"),
    ]
    for label, value in facts:
        ws.cell(r, 1, label).font = _font(bold=True)
        ws.cell(r, 2, str(value)).font = _font()
        r += 1

    # Frameworks and component materiality by entity
    r += 1
    ws.cell(r, 1, "Components").font = _font(size=12, bold=True, color=NAVY)
    r += 1
    # Framework text is long: it spans B:F, materiality spans G:H.
    for col, text in ((1, "Entity"), (2, "Framework"), (7, "Component materiality")):
        c = ws.cell(r, col, text)
        c.font, c.fill, c.border = _font(bold=True, color="FFFFFF"), HEADER_FILL, BORDER
    for col in (3, 4, 5, 6, 8):
        ws.cell(r, col).fill = HEADER_FILL
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
    ws.merge_cells(start_row=r, start_column=7, end_row=r, end_column=8)
    r += 1
    for key, value in eng.items():
        key_s = str(key)
        if key_s.startswith("Component Framework") and "—" in key_s:
            entity = key_s.split("—", 1)[1].strip()
            base = entity.split(" (")[0]
            materiality = next((v for k, v in eng.items() if str(k).startswith("Component Materiality") and base in str(k)), "")
            _write_row(ws, r, [entity, str(value), None, None, None, None, str(materiality), None])
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
            ws.merge_cells(start_row=r, start_column=7, end_row=r, end_column=8)
            r += 1

    # Response status by type
    r += 1
    ws.cell(r, 1, "Response status by type").font = _font(size=12, bold=True, color=NAVY)
    r += 1
    cols = ["Type", "Requests", "Not sent", "Sent", "Responses", "Clean", "Exception / disagreement", "Suspense", "Awaiting reply", "Response rate"]
    for col, text in enumerate(cols, 1):
        c = ws.cell(r, col, text)
        c.font, c.fill, c.border = _font(bold=True, color="FFFFFF"), HEADER_FILL, BORDER
        c.alignment = Alignment(wrap_text=True)
    r += 1
    groups = [
        ("Bank", lambda x: x.confirmation_type == "bank"),
        ("AR — positive", lambda x: x.confirmation_type == "ar" and not x.is_negative),
        ("AR — negative", lambda x: x.confirmation_type == "ar" and x.is_negative),
        ("Legal — original", lambda x: x.confirmation_type == "legal"),
        ("Legal — bring-down", lambda x: x.confirmation_type == "legal-bring-down"),
        ("Intercompany", lambda x: x.confirmation_type == "intercompany"),
    ]
    received = {trk.RECEIVED_CLEAN, trk.RECEIVED_EXCEPTION, trk.NEGATIVE_DISAGREEMENT, trk.RECEIVED_PENDING}
    for label, pred in groups:
        rows = [x for x in tracking.rows if pred(x)]
        not_sent = sum(x.status == trk.NOT_SENT for x in rows)
        sent = len(rows) - not_sent
        responses = sum(x.status in received for x in rows)
        clean = sum(x.status == trk.RECEIVED_CLEAN for x in rows)
        exc = sum(x.status in (trk.RECEIVED_EXCEPTION, trk.NEGATIVE_DISAGREEMENT) for x in rows)
        suspense = sum(x.status == trk.SUSPENSE for x in rows)
        waiting = sum(x.status in (trk.OUTSTANDING, trk.PENDING_COMPONENT) for x in rows)
        rate = f"=IF(D{r}=0,\"\",E{r}/D{r})" if label != "AR — negative" else "n/a — no reply expected"
        _write_row(ws, r, [label, len(rows), not_sent, sent, responses, clean, exc, suspense, waiting, rate], formats={10: "0%"})
        r += 1

    # Exceptions by tier and component
    r += 1
    ws.cell(r, 1, "Exceptions by component").font = _font(size=12, bold=True, color=NAVY)
    r += 1
    for col, text in enumerate(["Entity", "Tier 0", "Tier 1", "Tier 2", "Total"], 1):
        c = ws.cell(r, col, text)
        c.font, c.fill, c.border = _font(bold=True, color="FFFFFF"), HEADER_FILL, BORDER
    r += 1
    first = r
    for entity in sorted({e.entity or "(not identified)" for e in exceptions}):
        items = [e for e in exceptions if (e.entity or "(not identified)") == entity]
        counts = [sum(e.tier == t for e in items) for t in (rules.TIER_0_ESCALATE, rules.TIER_1_STRUCTURAL, rules.TIER_2_GRADUATED)]
        _write_row(ws, r, [entity, *counts, f"=SUM(B{r}:D{r})"])
        if counts[0]:
            _tier_cell(ws.cell(r, 2), rules.TIER_0_ESCALATE)
            ws.cell(r, 2).value = counts[0]
        r += 1
    _write_row(ws, r, ["Total", f"=SUM(B{first}:B{r - 1})", f"=SUM(C{first}:C{r - 1})", f"=SUM(D{first}:D{r - 1})", f"=SUM(E{first}:E{r - 1})"])
    for col in range(1, 6):
        ws.cell(r, col).font = _font(bold=True)
    r += 2

    # EQCR call-outs
    ws.cell(r, 1, "For EQCR attention").font = _font(size=12, bold=True, color=NAVY)
    r += 1
    callouts = [f"Tier 0: {e.reference} — {e.description}" for e in exceptions if e.tier == rules.TIER_0_ESCALATE]
    callouts += [f"Recurring from prior year: {e.reference} — {e.description}" for e in exceptions
                 if e.description.startswith(PRIOR_YEAR_PREFIX + " (still open")]
    callouts += _legal_materiality_callouts(intake_result)
    callouts += [f"Intercompany: {ic.record_reference} differs by {ic.variance:,.2f} {eng.get('Group Reporting Currency', '')} — beyond tolerance"
                 for ic in recon.intercompany if ic.within_tolerance is False]
    for text in callouts or ["None"]:
        c = ws.cell(r, 1, f"• {text}")
        c.font = _font()
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=10)
        ws.row_dimensions[r].height = 28
        r += 1
    r += 1

    # Pre-delivery checklist (io-spec.md Section 10)
    ws.cell(r, 1, "Pre-delivery checklist (io-spec.md Section 10)").font = _font(size=12, bold=True, color=NAVY)
    r += 1
    not_sent = sum(x.status == trk.NOT_SENT for x in tracking.rows)
    tier1 = sum(e.tier == rules.TIER_1_STRUCTURAL for e in exceptions)
    tier0 = sum(e.tier == rules.TIER_0_ESCALATE for e in exceptions)
    unreconciled = [x for x in recon.results if x.confirmed_balance is not None and x.confirmed_variance is None]
    negative_outstanding = sum(x.is_negative and x.status == trk.OUTSTANDING for x in tracking.rows)
    negative_chased = sum(1 for e in (chase_batch.log if chase_batch else []) for x in tracking.rows
                          if x.is_negative and x.record_reference == e.record_reference)
    checks = [
        ("Population counts and $ coverage reconcile to expected sample and FS caption", "Team to confirm — no expected-sample totals supplied"),
        ("'Not Sent — Blocked' queue empty or accepted by team", f"{not_sent} item(s) — team to resolve or accept"),
        ("All Tier 1 structural flags resolved or overridden and logged", f"{tier1} open"),
        ("All Tier 0 items escalated and acknowledged, named reviewer on file", f"{tier0} open — reviewer to sign in Exception Schedule"),
        ("Reconciliation complete for every received record", "Complete" if not unreconciled else f"{len(unreconciled)} not reconciled"),
        ("Intercompany matching complete with likely-cause note", f"{len(recon.intercompany)} pair(s) matched"),
        ("No negative confirmation labeled 'Outstanding' or in the Chase Log", "Pass" if not negative_outstanding and not negative_chased else "FAIL"),
        ("Unconfirmed / alternative-procedures list reviewed and dated", "Team to complete"),
        ("Changelog populated — no 'Pending' rows left unaddressed", f"{changelog_count} Pending"),
        ("All outbound emails are drafts only, from the audit-team mailbox", "Pass — agent has no send path" + (" (dry run)" if dry_run else "")),
    ]
    for col, text in enumerate(["Check", "Status"], 1):
        c = ws.cell(r, col, text)
        c.font, c.fill, c.border = _font(bold=True, color="FFFFFF"), HEADER_FILL, BORDER
    r += 1
    for check, status in checks:
        _write_row(ws, r, [check, status])
        ws.cell(r, 1).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1


def _parse_amount(text) -> float | None:
    import re

    match = re.search(r"(\d[\d,]*(?:\.\d+)?)", str(text or ""))
    return float(match.group(1).replace(",", "")) if match else None


def _legal_materiality_callouts(intake_result) -> list[str]:
    """Legal exposures above the entity's component materiality (same
    currency comparison only — no translation assumed)."""
    eng = intake_result.engagement
    out = []
    for _, row in intake_result.legal.iterrows():
        exposure = _parse_amount(row.get("Estimated Exposure (Local Currency)"))
        if exposure is None:
            continue
        entity = str(row.get("Entity/Component Name", ""))
        currency = str(row.get("Local Currency", "")).strip().upper()
        mat_text = next((str(v) for k, v in eng.items() if str(k).startswith("Component Materiality") and entity in str(k)), "")
        materiality = _parse_amount(mat_text)
        if currency and currency not in mat_text.upper():
            continue  # materiality stated in another currency — no translation assumed
        if materiality and exposure > materiality:
            out.append(f"Legal: {row.get('Law Firm Name')} — {row.get('Matter Description')} — estimated exposure "
                       f"{row.get('Local Currency')} {exposure:,.0f} exceeds component materiality ({mat_text})")
    return out


# ---------------------------------------------------------------------------
# Recalculation
# ---------------------------------------------------------------------------


def _find_soffice() -> str | None:
    for name in ("soffice", "soffice.exe", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in (Path("C:/Program Files/LibreOffice/program/soffice.exe"), Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")):
        if candidate.exists():
            return str(candidate)
    return None


def recalculate(path: Path) -> bool:
    """Round-trip the workbook through LibreOffice headless so every
    formula has a cached value (CLAUDE.md: cached-but-unrecalculated
    formulas read back as blank in most downstream tools). Returns False
    if LibreOffice isn't available — Excel still recalculates on open."""
    soffice = _find_soffice()
    if not soffice:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, str(path)],
                           check=True, capture_output=True, timeout=180)
        except (subprocess.SubprocessError, OSError):
            return False
        produced = Path(tmp) / path.name
        if not produced.exists():
            return False
        shutil.copyfile(produced, path)
    return True


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def build_workpaper(intake_result, tracker_state, exceptions, reconciliations, out_path: Path = None, *,
                    chase_batch=None, assumptions: list[tuple[str, str, str]] | None = None,
                    as_of: date | None = None, dry_run: bool = True, recalc: bool = True) -> Path:
    """Write the workpaper. `tracker_state` is a tracking.TrackingResult,
    `reconciliations` a reconciliation.ReconciliationBatch, `exceptions`
    the consolidated list from exception_schedule.consolidate()."""
    out_path = Path(out_path or (config.OUTPUTS_DIR / f"{intake_result.engagement.get('Engagement Code', 'engagement')}_Confirmation_Workpaper.xlsx"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    as_of = as_of or date.today()
    eng = intake_result.engagement
    group_ccy = str(eng.get("Group Reporting Currency", "")).strip().upper()
    fx_source = str(eng.get("FX Rate Source & Convention", "")).strip()
    assumptions = list(assumptions or [])
    tiers = _worst_tier_by_reference(exceptions)

    wb = Workbook()
    _cover_tab(wb, intake_result, tracker_state, exceptions, reconciliations, chase_batch,
               as_of=as_of, dry_run=dry_run, changelog_count=len(assumptions))
    _bank_tab(wb, tracker_state, tiers)
    _ar_tab(wb, tracker_state, tiers)
    _legal_tab(wb, tracker_state, tiers, intake_result)
    _intercompany_tab(wb, reconciliations, tracker_state, group_ccy, fx_source)
    _exception_tab(wb, exceptions, tracker_state)
    _reconciliation_tab(wb, reconciliations, group_ccy, fx_source)
    _unconfirmed_tab(wb, tracker_state)
    _chase_tab(wb, chase_batch)
    _changelog_tab(wb, assumptions)
    wb.calculation.fullCalcOnLoad = True
    wb.save(out_path)

    if recalc and not recalculate(out_path):
        # Re-open and record the gap in the Changelog rather than failing silently.
        from openpyxl import load_workbook

        wb = load_workbook(out_path)
        ws = wb["Changelog"]
        n = ws.max_row - 2
        _write_row(ws, ws.max_row + 1, [n, "Workbook not recalculated (LibreOffice not found) — formulas compute when opened in Excel; "
                                          "tools that read cached values will see blanks until then.", "", "Whole workbook", "Pending", None, None])
        wb.save(out_path)
    return out_path
