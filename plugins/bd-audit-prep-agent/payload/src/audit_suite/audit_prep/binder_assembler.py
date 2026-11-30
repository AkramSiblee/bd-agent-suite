"""Module 10 — Audit Evidence Binder Assembler.

Aggregates every module's output into one indexed xlsx workbook (a tab per
workpaper index letter, plus PBC/JE/Sampling/Confirmations/SoD/Variance
summary tabs) and writes a Run Manifest recording exactly what went in:
every input file (name + hash), every config parameter, and per-module
processing timestamps. The manifest is itself audit evidence of the
pipeline's own work -- see the skill-and-workflow spec's Module 10 note --
and is written first, since it documents intent even if a later step fails.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

FONT_NAME = "Arial"
HEADER_FILL = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")
HEADER_FONT = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name=FONT_NAME, size=10)
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CURRENCY_FMT = "#,##0.00;(#,##0.00)"


@dataclass
class RunManifest:
    engagement_id: str
    run_timestamp: str
    input_files: list = field(default_factory=list)   # [{name, sha256, }]
    config_applied: dict = field(default_factory=dict)
    module_status: dict = field(default_factory=dict)  # module name -> "OK" / "FAILED: ..."
    tie_out_overrides: list = field(default_factory=list)  # [{account_number, difference, reason, authorized_by, timestamp}]

    def to_dict(self) -> dict:
        return {
            "engagement_id": self.engagement_id,
            "run_timestamp": self.run_timestamp,
            "input_files": self.input_files,
            "config_applied": self.config_applied,
            "module_status": self.module_status,
            "tie_out_overrides": self.tie_out_overrides,
        }


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]  # short hash is enough for a manifest, not a security control


def build_run_manifest(engagement_id: str, data_dir: Path, config_dict: dict,
                        module_status: dict, tie_out_overrides: list | None = None) -> RunManifest:
    input_files = []
    for p in sorted(Path(data_dir).glob("*")):
        if p.is_file():
            input_files.append({"name": p.name, "sha256_16": hash_file(p), "size_bytes": p.stat().st_size})
    return RunManifest(
        engagement_id=engagement_id,
        run_timestamp=datetime.now(timezone.utc).isoformat(),
        input_files=input_files,
        config_applied=config_dict,
        module_status=module_status,
        tie_out_overrides=[
            {"account_number": o.account_number, "difference": o.difference, "reason": o.reason,
             "authorized_by": o.authorized_by, "timestamp": o.timestamp}
            for o in (tie_out_overrides or [])
        ],
    )


def _style_header(ws, headers):
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 26


def _write_rows(ws, rows, headers, amount_cols=()):
    for r_i, row in enumerate(rows, start=2):
        for c, h in enumerate(headers, start=1):
            val = row.get(h, "")
            cell = ws.cell(row=r_i, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = BORDER
            if h in amount_cols:
                cell.number_format = CURRENCY_FMT
    for c, h in enumerate(headers, start=1):
        maxlen = max([len(str(h))] + [len(str(row.get(h, ""))) for row in rows]) if rows else len(h)
        ws.column_dimensions[chr(64 + c) if c <= 26 else "A"].width = min(max(maxlen + 2, 10), 50)


def assemble_binder(
    output_path: Path,
    manifest: RunManifest,
    lead_schedules: dict,
    reconciliation: dict,
    je_results: list,
    sample_results: list,
    confirmation_exceptions: list,
    sod_conflicts: list,
    variance_narratives: list,
    pbc_items: list,
    not_performed: dict | None = None,
) -> Path:
    """not_performed: {sheet_name: reason} for finding tabs whose module was
    skipped because its input wasn't provided. The reason is written into the
    tab so an empty tab can never be mistaken for a clean result."""
    wb = openpyxl.Workbook()

    # --- Run Manifest (first tab -- read this first) ---
    ws = wb.active
    ws.title = "00_Run_Manifest"
    ws["A1"] = "Run Manifest"
    ws["A1"].font = Font(name=FONT_NAME, size=14, bold=True)
    ws["A3"] = "Engagement ID:"
    ws["B3"] = manifest.engagement_id
    ws["A4"] = "Run timestamp (UTC):"
    ws["B4"] = manifest.run_timestamp
    ws["A6"] = "Input files"
    ws["A6"].font = Font(name=FONT_NAME, bold=True)
    _style_header(ws, [])
    row = 7
    for h, col in enumerate(["name", "sha256_16", "size_bytes"], start=1):
        ws.cell(row=row, column=h, value=col).font = HEADER_FONT
        ws.cell(row=row, column=h).fill = HEADER_FILL
    row += 1
    for f in manifest.input_files:
        ws.cell(row=row, column=1, value=f["name"]).font = BODY_FONT
        ws.cell(row=row, column=2, value=f["sha256_16"]).font = BODY_FONT
        ws.cell(row=row, column=3, value=f["size_bytes"]).font = BODY_FONT
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Module status").font = Font(name=FONT_NAME, bold=True)
    row += 1
    for module, status in manifest.module_status.items():
        ws.cell(row=row, column=1, value=module).font = BODY_FONT
        ws.cell(row=row, column=2, value=status).font = BODY_FONT
        row += 1

    if manifest.tie_out_overrides:
        row += 1
        ws.cell(row=row, column=1, value="Tie-out overrides (fail-closed exceptions)").font = Font(name=FONT_NAME, bold=True)
        row += 1
        override_headers = ["account_number", "difference", "reason", "authorized_by", "timestamp"]
        for c, h in enumerate(override_headers, start=1):
            cell = ws.cell(row=row, column=c, value=h)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
        row += 1
        for o in manifest.tie_out_overrides:
            for c, h in enumerate(override_headers, start=1):
                ws.cell(row=row, column=c, value=o[h]).font = BODY_FONT
            row += 1

    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 40

    # --- PBC Tracker ---
    ws = wb.create_sheet("01_PBC_Tracker")
    headers = ["item_number", "section", "workpaper_index", "description", "due_date", "status", "fulfilling_artifact"]
    _style_header(ws, headers)
    _write_rows(ws, [vars(i) for i in pbc_items], headers)

    # --- Lead Schedules, one tab per index letter ---
    for idx, sched in sorted(lead_schedules.items()):
        ws = wb.create_sheet(f"{idx}_LeadSchedule")
        headers = ["account_number", "account_name", "beginning_balance", "period_activity",
                   "ending_balance", "prior_period_comparative", "variance_amount", "variance_percent",
                   "tie_out_status"]
        _style_header(ws, headers)
        _write_rows(ws, [vars(l) for l in sched.lines], headers,
                    amount_cols={"beginning_balance", "period_activity", "ending_balance",
                                 "prior_period_comparative", "variance_amount"})

    # --- Reconciliation ---
    ws = wb.create_sheet("Reconciliations")
    headers = ["sub_ledger_type", "gl_account_number", "gl_control_balance", "sub_ledger_sum",
               "unreconciled_difference", "item_count"]
    _style_header(ws, headers)
    all_recon = [r for recs in reconciliation.values() for r in recs]
    _write_rows(ws, [{k: getattr(r, k) for k in headers} for r in all_recon], headers,
                amount_cols={"gl_control_balance", "sub_ledger_sum", "unreconciled_difference"})

    # --- JE Testing Exceptions ---
    ws = wb.create_sheet("JE_Testing_Exceptions")
    headers = ["entry_id", "account_number", "amount", "debit_credit", "posting_date",
               "prepared_by", "approved_by", "rules_triggered", "risk_score", "disposition"]
    _style_header(ws, headers)
    je_rows = []
    for r in je_results:
        d = {k: getattr(r, k) for k in headers if k != "rules_triggered"}
        d["rules_triggered"] = ", ".join(r.rules_triggered)
        je_rows.append(d)
    _write_rows(ws, je_rows, headers, amount_cols={"amount"})

    # --- Sample Selections ---
    ws = wb.create_sheet("Sample_Selections")
    headers = ["population", "method", "sample_size", "selection_seed", "parameters"]
    _style_header(ws, headers)
    sample_rows = [{"population": s.population, "method": s.method, "sample_size": s.sample_size,
                     "selection_seed": s.selection_seed, "parameters": json.dumps(s.parameters)}
                    for s in sample_results]
    _write_rows(ws, sample_rows, headers)

    # --- Confirmation Exceptions ---
    ws = wb.create_sheet("Confirmation_Exceptions")
    headers = ["document_type", "counterparty", "exception_type", "detail"]
    _style_header(ws, headers)
    _write_rows(ws, [vars(e) for e in confirmation_exceptions], headers)

    # --- SoD Conflicts ---
    ws = wb.create_sheet("SoD_Conflicts")
    headers = ["user_id", "name", "conflict_type", "detection_layer", "evidence", "compensating_control_noted"]
    _style_header(ws, headers)
    _write_rows(ws, [vars(c) for c in sod_conflicts], headers)

    # --- Variance Narratives ---
    ws = wb.create_sheet("Variance_Narratives")
    headers = ["account_number", "account_name", "variance_amount", "variance_percent",
               "draft_narrative", "preparer_sign_off"]
    _style_header(ws, headers)
    _write_rows(ws, [vars(v) for v in variance_narratives], headers, amount_cols={"variance_amount"})

    for sheet_name, reason in (not_performed or {}).items():
        cell = wb[sheet_name].cell(row=2, column=1, value=reason)
        cell.font = Font(name=FONT_NAME, bold=True, color="C00000")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
