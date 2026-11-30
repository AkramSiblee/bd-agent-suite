"""
Stage 6 -- Deliverables. See Skill Spec Section 5.6 and IO Spec Section 9
for the exact schemas implemented here.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
NAVY = "1F3864"
BAND_FILL_COLOR = "F2F5FA"
HEADER_FILL = PatternFill(start_color=NAVY, end_color=NAVY, fill_type="solid")
HEADER_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
BODY_FONT = Font(name=FONT, size=10)
BAND_FILL = PatternFill(start_color=BAND_FILL_COLOR, end_color=BAND_FILL_COLOR, fill_type="solid")
THIN = Side(style="thin", color="D9D9D9")
CELL_BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# Per-column display rules for tabular (list-of-dict) sheets, keyed by header name.
COLUMN_RULES = {
    "Amount": {"number_format": "#,##0.00", "align": "right"},
    "Population_Value": {"number_format": "#,##0.00", "align": "right"},
    "Risk_Score": {"number_format": "#,##0", "align": "center"},
    "Date": {"number_format": "yyyy-mm-dd", "align": "center"},
    "Time": {"number_format": "hh:mm:ss", "align": "center"},
    "Debit_Account": {"align": "center"},
    "Credit_Account": {"align": "center"},
    "Currency": {"align": "center"},
    "Entity": {"align": "center"},
    "Severity_Band": {"align": "center"},
    "Entry_Type": {"align": "center"},
    "Selected_For_Review": {"align": "center"},
    "Known_Limitation": {"align": "center"},
}
BOOL_DISPLAY_COLUMNS = {"Selected_For_Review", "Known_Limitation"}

# Metric-specific number formats for the Population Summary key/value sheet.
POP_SUMMARY_NUMBER_FORMATS = {
    "population_size": "#,##0",
    "population_value": "#,##0.00",
    "count_flagged": "#,##0",
    "count_reviewed": "#,##0",
    "exception_rate_pct": '0.00"%"',
    "high_severity_count": "#,##0",
    "medium_severity_count": "#,##0",
    "low_severity_count": "#,##0",
}


def _estimate_row_height(row: dict, wrap_columns: set[str], widths: list[int], headers: list[str],
                          chars_per_line_factor: float = 1.8, line_height: float = 14.0,
                          min_height: float = 18.0, max_height: float = 300.0) -> float:
    """Rough auto-fit: estimate wrapped line count per wrap column from its
    column width, take the worst case, convert to a row height in points.
    Not pixel-exact -- Excel's own font metrics differ -- but keeps typical
    narrative/description cells from being clipped without inflating every
    row to fit the longest cell in the sheet."""
    max_lines = 1
    for h in wrap_columns:
        if h not in headers:
            continue
        text = str(row.get(h, "") or "")
        if not text:
            continue
        width = widths[headers.index(h)] if headers.index(h) < len(widths) else 20
        chars_per_line = max(int(width * chars_per_line_factor), 10)
        lines = math.ceil(len(text) / chars_per_line)
        # account for explicit newlines too
        lines = max(lines, text.count("\n") + 1)
        max_lines = max(max_lines, lines)
    return min(max(max_lines * line_height, min_height), max_height)


def _write_sheet(wb: Workbook, name: str, rows: list[dict], widths: list[int] | None = None,
                  wrap_columns: set[str] | None = None, autofit_rows: bool = False):
    ws = wb.create_sheet(name)
    if not rows:
        ws.append(["(no rows)"])
        return ws
    headers = list(rows[0].keys())
    wrap_columns = wrap_columns or set()
    widths = widths or [max(14, min(len(h) + 4, 40)) for h in headers]

    ws.append(headers)
    for row in rows:
        values = []
        for h in headers:
            v = row.get(h, "")
            if h in BOOL_DISPLAY_COLUMNS and isinstance(v, bool):
                v = "Yes" if v else "No"
            values.append(v)
        ws.append(values)
        if autofit_rows:
            ws.row_dimensions[ws.max_row].height = _estimate_row_height(row, wrap_columns, widths, headers)

    last_col = len(headers)
    last_row = ws.max_row

    for c in range(1, last_col + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = CELL_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 24

    for r in range(2, last_row + 1):
        banded = (r % 2 == 0)
        for c in range(1, last_col + 1):
            header = headers[c - 1]
            cell = ws.cell(row=r, column=c)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if banded:
                cell.fill = BAND_FILL
            rule = COLUMN_RULES.get(header, {})
            if "number_format" in rule:
                cell.number_format = rule["number_format"]
            align_h = rule.get("align", "left")
            cell.alignment = Alignment(horizontal=align_h, vertical="top",
                                        wrap_text=header in wrap_columns)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(last_col)}{last_row}"
    for c, w in enumerate(widths[:last_col], start=1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.sheet_view.showGridLines = False
    return ws


def _write_kv_sheet(wb: Workbook, name: str, pairs: list[tuple[str, object, str | None]],
                     widths: list[int] | None = None, wrap_value: bool = True):
    """Metric/Value sheet where each row's Value can carry its own
    number_format (e.g. percentages, counts, currency), unlike the generic
    column-typed `_write_sheet`."""
    ws = wb.create_sheet(name)
    widths = widths or [26, 90]
    ws.append(["Metric", "Value"])
    for label, value, number_format in pairs:
        ws.append([label, value])
        if number_format:
            ws.cell(row=ws.max_row, column=2).number_format = number_format

    for c in (1, 2):
        cell = ws.cell(row=1, column=c)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = CELL_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22

    for r in range(2, ws.max_row + 1):
        banded = (r % 2 == 0)
        label_cell, value_cell = ws.cell(row=r, column=1), ws.cell(row=r, column=2)
        for cell in (label_cell, value_cell):
            cell.border = CELL_BORDER
            if banded:
                cell.fill = BAND_FILL
        label_cell.font = Font(name=FONT, size=10, bold=True)
        label_cell.alignment = Alignment(horizontal="left", vertical="top")
        value_cell.font = BODY_FONT
        wrap = wrap_value and isinstance(value_cell.value, str) and len(value_cell.value) > 60
        value_cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=wrap)
        if wrap:
            ws.row_dimensions[r].height = _estimate_row_height(
                {"Value": value_cell.value}, {"Value"}, widths, ["Metric", "Value"])

    ws.freeze_panes = "A2"
    for c, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.sheet_view.showGridLines = False
    return ws


def build_flagged_rows(scored_jes: list, je_headers: pd.DataFrame, narratives: dict) -> list[dict]:
    headers_idx = je_headers.set_index("je_id")
    rows = []
    for s in sorted(scored_jes, key=lambda x: -x.risk_score):
        h = headers_idx.loc[s.je_id]
        narr = narratives.get(s.je_id, {})
        has_time = h.get("time_data_available", True) and h["posting_time"] not in (None, "")
        rows.append({
            "JE_ID": s.je_id,
            "Date": h["posting_date"],
            "Time": h["posting_time"] if has_time else "N/A",
            "Entity": h.get("entity_id"),
            "Preparer": h["preparer_id"],
            "Approver": h.get("approver_id") or "",
            "Debit_Account": h.get("primary_debit_account"),
            "Credit_Account": h.get("primary_credit_account"),
            "Amount": round(float(h["amount"]), 2),
            "Currency": h.get("currency"),
            "Entry_Type": h.get("entry_type"),
            "Description": h.get("description"),
            "Risk_Score": s.risk_score,
            "Severity_Band": s.severity_band,
            "Selected_For_Review": s.selected_for_review,
            "Known_Limitation": s.known_limitation,
            "Cluster_ID": s.cluster_id or "",
            "Cluster_Reason": s.cluster_reason or "",
            "Rules_Triggered": ", ".join(sorted({f.rule_id for f in s.rules_triggered})),
            "Narrative_Explanation": narr.get("narrative", ""),
            "Recommended_Next_Step": narr.get("recommended_next_step", ""),
        })
    return rows


def build_population_summary(je_headers: pd.DataFrame, scored_jes: list,
                               validation_issues: list, config: dict,
                               methodology_version: str = "1.0") -> dict:
    total_n = len(je_headers)
    total_value = float(je_headers["amount"].sum())
    reviewed = [s for s in scored_jes if s.selected_for_review]
    completeness_notes = _completeness_notes(validation_issues)
    dominant_patterns = []
    cluster_ids = {s.cluster_id for s in scored_jes if s.cluster_id}
    for cid in cluster_ids:
        members = [s for s in scored_jes if s.cluster_id == cid]
        dominant_patterns.append(f"{cid}: {len(members)} entries -- {members[0].cluster_reason}")

    return {
        "methodology_version": methodology_version,
        "run_timestamp": datetime.utcnow().isoformat(),
        "population_size": total_n,
        "population_value": round(total_value, 2),
        "count_flagged": len(scored_jes),
        "count_reviewed": len(reviewed),
        "exception_rate_pct": round(len(scored_jes) / total_n * 100, 2) if total_n else 0,
        "high_severity_count": sum(1 for s in scored_jes if s.severity_band == "High"),
        "medium_severity_count": sum(1 for s in scored_jes if s.severity_band == "Medium"),
        "low_severity_count": sum(1 for s in scored_jes if s.severity_band == "Low"),
        "dominant_patterns": dominant_patterns,
        "data_completeness_notes": completeness_notes,
    }


PER_ENTRY_DETAIL_LIMIT = 5


def _completeness_notes(validation_issues: list) -> list[str]:
    """Population-level warnings first (scope notes a reader must see), then per-entry warnings grouped by code:
    up to PER_ENTRY_DETAIL_LIMIT of one code are listed one by one; more collapse into one line with the count and
    the first entry IDs (e.g. a single-sided GL extract gives an E002 for every entry)."""
    warnings = [i for i in validation_issues if i.severity == "warning"]
    notes = [f"[{i.error_code}] {i.message}" for i in warnings if i.je_id is None]
    by_code: dict[str, list] = {}
    for i in warnings:
        if i.je_id is not None:
            by_code.setdefault(i.error_code, []).append(i)
    for code, items in by_code.items():
        if len(items) <= PER_ENTRY_DETAIL_LIMIT:
            notes += [f"[{code}] {i.message}" for i in items]
        else:
            ids = ", ".join(str(i.je_id) for i in items[:PER_ENTRY_DETAIL_LIMIT])
            notes.append(f"[{code}] {len(items)} entries, e.g. {ids}. First: {items[0].message}")
    return notes


def export_all(scored_jes: list, je_headers: pd.DataFrame, narratives: dict,
                validation_issues: list, config: dict, output_dir: str,
                population_narrative: str = "", methodology_version: str = "1.0", working_dir=None):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    flagged_rows = build_flagged_rows(scored_jes, je_headers, narratives)
    summary = build_population_summary(je_headers, scored_jes, validation_issues, config,
                                        methodology_version)
    summary["summary_narrative"] = population_narrative

    # ---- Excel workbook ----
    wb = Workbook()
    wb.remove(wb.active)
    _write_sheet(wb, "Flagged_JEs", flagged_rows,
                 widths=[16, 11, 9, 9, 11, 11, 12, 12, 12, 9, 10, 30, 10, 12, 14,
                         14, 22, 24, 14, 55, 40],
                 wrap_columns={"Description", "Cluster_Reason", "Narrative_Explanation",
                               "Recommended_Next_Step"},
                 autofit_rows=True)

    pop_pairs = []
    for k, v in summary.items():
        number_format = POP_SUMMARY_NUMBER_FORMATS.get(k)
        display_value = "\n".join(v) if isinstance(v, list) else v
        pop_pairs.append((k, display_value, number_format))
    _write_kv_sheet(wb, "Population_Summary", pop_pairs, widths=[26, 100])

    rule_config_rows = [{"Parameter": k, "Value": (json.dumps(v) if isinstance(v, (list, dict)) else v)}
                         for k, v in config.items()]
    _write_sheet(wb, "Rule_Configuration_Used", rule_config_rows, widths=[36, 60],
                 wrap_columns={"Value"}, autofit_rows=True)

    methodology_rows = [
        {"Standard": "ISA 240.32 / AU-C 240.32", "Requirement": "Test journal entries and other adjustments for evidence of management override of controls", "Covered_By": "Full rule catalog (R01-R15)"},
        {"Standard": "ISA 240.A47", "Requirement": "Unusual timing, unusual authority, round numbers", "Covered_By": "R03, R04, R05, R08, R09, R11, R12, R15"},
        {"Standard": "ISA 550 / AU-C 550", "Requirement": "Identify and test related-party transactions", "Covered_By": "R13"},
        {"Standard": "ISA 240.A44 / AS 2401.61", "Requirement": "Entries lacking support; entries to unusual accounts by unexpected individuals", "Covered_By": "R14, R15, R11"},
        {"Standard": "ISA 520 / AU-C 520", "Requirement": "Analytical procedures incl. digit-frequency analysis", "Covered_By": "R01, R02"},
        {"Standard": "ISA 230 / AU-C 230", "Requirement": "Documentation sufficient for an experienced auditor with no prior connection", "Covered_By": "This deliverable set + Rule_Configuration_Used tab"},
    ]
    _write_sheet(wb, "Methodology_Standards_Mapping", methodology_rows, widths=[26, 65, 40],
                 wrap_columns={"Requirement"}, autofit_rows=True)

    wb.save(output_path / "flagged_jes_workpaper.xlsx")

    # ---- JSON export (IO Spec Section 9.3) ----
    json_payload = {
        "methodology_version": methodology_version,
        "run_timestamp": summary["run_timestamp"],
        "population_summary": summary,
        "flagged_entries": flagged_rows,
        "validation_issues": [
            {"error_code": i.error_code, "severity": i.severity, "je_id": i.je_id,
             "message": i.message, "field": i.field}
            for i in validation_issues
        ],
    }
    work_path = Path(working_dir) if working_dir else output_path
    work_path.mkdir(parents=True, exist_ok=True)
    with open(work_path / "flagged_entries.json", "w") as f:
        json.dump(json_payload, f, indent=2, default=str)

    return output_path / "flagged_jes_workpaper.xlsx", work_path / "flagged_entries.json"
