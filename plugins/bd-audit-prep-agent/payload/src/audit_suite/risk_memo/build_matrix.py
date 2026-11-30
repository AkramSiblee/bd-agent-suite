"""Render a risk matrix JSON payload to an Excel workbook.

Usage: python -m audit_suite.risk_memo.build_matrix <data.json> <output.xlsx>

Expected JSON shape (all row lists are lists of dicts keyed by column header;
column order in each sheet follows the io-spec's Excel tab structure):
{
  "group_audit": bool,
  "risk_register": [{"Entity/Component": str, "Account": str, "Assertion": str,
                      "Transaction type": str, "Inherent risk factor(s) triggered": str,
                      "Likelihood": str, "Magnitude": str, "Combined rating": str,
                      "Control risk": str, "Combined RMM": str,
                      "Significant risk (Y/N + criterion met)": str,
                      "Rationale": str, "Source": str}, ...],
  "group_rollup": [{"Component": str, "Ownership %": num, "Materiality Allocated": num or str,
                    "Match": [str, ...]}, ...],   # Match: register Entity/Component labels for this component (default: [Component])
  "itgc_coverage": [{"System/Service Org": str, "Coverage Type": str,
                      "Gap Identified (Y/N)": str, "CUEC Addressed (Y/N)": str,
                      "Notes": str}, ...],
  "escalation_log": [{"Item": str, "Trigger type": str, "Consultation required": str,
                       "Status": str}, ...],
  "changelog": [{"Item": str, "Description": str, "Status (Pending/Resolved)": str,
                 "Impact if unresolved": str}, ...],
  "source_index": [{"Reference": str, "Type": str, "Location": str}, ...]
}

Every roll-up or percentage cell is written as a formula string referencing
the underlying data range — openpyxl does not evaluate formulas or cache
results, so the workbook must be recalculated (e.g. via a headless
LibreOffice convert-to-xlsx pass) before the numbers are trustworthy.
"""
import json
import sys
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font


def _write_table(ws, headers, rows):
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append([row.get(h, "") for h in headers])
    return len(rows) + 1  # last row number (1-indexed, header = row 1)


def _col(headers, name):
    return get_column_letter(headers.index(name) + 1)


class RatingScaleError(ValueError):
    """A register row's rating does not follow the firm's rating scale."""


def check_ratings(rows: list[dict], scale) -> list[str]:
    """Every row that states a likelihood and magnitude must use the scale's levels, and its
    'Combined rating' must be the grid's rating for that pair. Returns the problems found."""
    levels_l = {l for l, _ in scale.likelihood}
    levels_m = {m for m, _ in scale.magnitude}
    problems = []
    for i, r in enumerate(rows, 1):
        lik, mag = str(r.get("Likelihood") or "").strip(), str(r.get("Magnitude") or "").strip()
        if not lik and not mag:
            continue
        ref = r.get("Account") or f"row {i}"
        if lik not in levels_l:
            problems.append(f"{ref}: likelihood '{lik}' is not a level of the scale ({', '.join(sorted(levels_l))})")
            continue
        if mag not in levels_m:
            problems.append(f"{ref}: magnitude '{mag}' is not a level of the scale ({', '.join(sorted(levels_m))})")
            continue
        expected = scale.rating(lik, mag)
        given = str(r.get("Combined rating") or "").strip()
        if given != expected:
            problems.append(f"{ref}: combined rating '{given}' but the scale gives '{expected}' for {lik} x {mag}")
    return problems


def build_matrix(data: dict, output_path: str, scale=None) -> None:
    """scale defaults to the firm's knowledge/firm/Risk_Rating_Scale.xlsx. Fails closed if a
    register row's rating does not follow it."""
    from audit_suite.core.firm import load_scale
    scale = scale or load_scale()
    problems = check_ratings(data.get("risk_register", []), scale)
    if problems:
        raise RatingScaleError("Risk ratings do not follow the firm's rating scale (" + scale.version + "):\n  - "
                               + "\n  - ".join(problems))
    wb = Workbook()
    wb.remove(wb.active)

    register_headers = [
        "Entity/Component", "Account", "Assertion", "Transaction type",
        "Inherent risk factor(s) triggered", "Likelihood", "Magnitude",
        "Combined rating", "Control risk", "Combined RMM",
        "Significant risk (Y/N + criterion met)", "Rationale", "Source",
    ]
    reg_rows = data.get("risk_register", [])
    ws = wb.create_sheet("Risk Register")
    reg_last = _write_table(ws, register_headers, reg_rows)
    sig_col = _col(register_headers, "Significant risk (Y/N + criterion met)")
    acct_col = _col(register_headers, "Account")

    summary_row = reg_last + 2
    ws.cell(row=summary_row, column=1, value="Total risks identified")
    ws.cell(row=summary_row, column=2,
            value=f"=COUNTA({acct_col}2:{acct_col}{reg_last})")
    ws.cell(row=summary_row + 1, column=1, value="Significant risks")
    ws.cell(row=summary_row + 1, column=2,
            value=f'=COUNTIF({sig_col}2:{sig_col}{reg_last},"Y*")')
    ws.cell(row=summary_row + 2, column=1, value="% of risks rated significant")
    ws.cell(row=summary_row + 2, column=2,
            value=f"=IFERROR(B{summary_row + 1}/B{summary_row},0)")
    ws.cell(row=summary_row + 2, column=2).number_format = "0%"

    if data.get("group_audit") and data.get("group_rollup"):
        rollup_headers = ["Component", "Ownership %", "Materiality Allocated",
                          "Risk Count", "Significant Risk Count"]
        rollup_rows = data["group_rollup"]
        ws2 = wb.create_sheet("Group Roll-up")
        ws2.append(rollup_headers)
        for cell in ws2[1]:
            cell.font = Font(bold=True)
        entity_col = _col(register_headers, "Entity/Component")
        for r in rollup_rows:
            row_idx = ws2.max_row + 1
            ws2.append([r.get("Component", ""), r.get("Ownership %", ""),
                       r.get("Materiality Allocated", ""), "", ""])
            comp = r.get("Component", "")
            # "Match": every Entity/Component label in the register that belongs to this component
            # (e.g. ["Group", "Group consolidation", "Group payroll"]); defaults to the component's name.
            labels = r.get("Match") or [comp]
            ent = f"'Risk Register'!{entity_col}2:{entity_col}{reg_last}"
            sig = f"'Risk Register'!{sig_col}2:{sig_col}{reg_last}"
            ws2.cell(row=row_idx, column=4,
                     value="=" + "+".join(f'COUNTIF({ent},"{lab}")' for lab in labels))
            ws2.cell(row=row_idx, column=5,
                     value="=" + "+".join(f'COUNTIFS({ent},"{lab}",{sig},"Y*")' for lab in labels))
        last_data_row = ws2.max_row
        total_row = last_data_row + 2
        ws2.cell(row=total_row, column=1, value="Group total")
        # Only total materiality when every allocation is a number: amounts given as text
        # (another currency, "not yet allocated") must not be summed into a misleading total.
        allocations = [r.get("Materiality Allocated") for r in rollup_rows]
        if allocations and all(isinstance(a, (int, float)) and not isinstance(a, bool) for a in allocations):
            ws2.cell(row=total_row, column=3, value=f"=SUM(C2:C{last_data_row})")
        else:
            ws2.cell(row=total_row, column=3, value="Not totalled - see each component (currencies differ or not allocated)")
        ws2.cell(row=total_row, column=4,
                 value=f"=SUM(D2:D{last_data_row})")
        ws2.cell(row=total_row, column=5,
                 value=f"=SUM(E2:E{last_data_row})")
        # Control: every register row must roll up to a component. A label that matches no
        # component (a typo, or a missing "Match" entry) shows here instead of vanishing.
        ws2.cell(row=total_row + 1, column=1, value="Risks not assigned to any component (should be 0)")
        ws2.cell(row=total_row + 1, column=4,
                 value=f"=COUNTA('Risk Register'!{acct_col}2:{acct_col}{reg_last})-D{total_row}")

    itgc_headers = ["System/Service Org", "Coverage Type",
                    "Gap Identified (Y/N)", "CUEC Addressed (Y/N)", "Notes"]
    ws3 = wb.create_sheet("ITGC & Service Org Coverage Map")
    itgc_last = _write_table(ws3, itgc_headers, data.get("itgc_coverage", []))
    gap_col = _col(itgc_headers, "Gap Identified (Y/N)")
    ws3.cell(row=itgc_last + 2, column=1, value="Open coverage gaps")
    ws3.cell(row=itgc_last + 2, column=2,
             value=f'=COUNTIF({gap_col}2:{gap_col}{itgc_last},"Y*")')

    esc_headers = ["Item", "Trigger type", "Consultation required", "Status"]
    ws4 = wb.create_sheet("Escalation Log")
    esc_last = _write_table(ws4, esc_headers, data.get("escalation_log", []))
    status_col = _col(esc_headers, "Status")
    ws4.cell(row=esc_last + 2, column=1, value="Open items")
    ws4.cell(row=esc_last + 2, column=2,
             value=f'=COUNTIF({status_col}2:{status_col}{esc_last},"Open")')

    change_headers = ["Item", "Description", "Status (Pending/Resolved)",
                      "Impact if unresolved"]
    ws5 = wb.create_sheet("Changelog")
    _write_table(ws5, change_headers, data.get("changelog", []))

    src_headers = ["Reference", "Type", "Location"]
    ws6 = wb.create_sheet("Source Index")
    _write_table(ws6, src_headers, data.get("source_index", []))

    for ws in wb.worksheets:
        for col_cells in ws.columns:
            length = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
            ws.column_dimensions[col_cells[0].column_letter].width = min(max(length + 2, 12), 60)

    # The scale the ratings were checked against, so the workbook shows its own basis
    sc = wb.create_sheet("Rating Scale")
    sc.append(["Scale version", scale.version])
    sc.append([])
    sc.append(["Likelihood", "Definition"])
    for lvl, d in scale.likelihood:
        sc.append([lvl, d])
    sc.append([])
    sc.append(["Magnitude", "Definition"])
    for lvl, d in scale.magnitude:
        sc.append([lvl, d])
    sc.append([])
    mags = [m for m, _ in scale.magnitude]
    sc.append(["Likelihood \\ Magnitude"] + mags)
    for lvl, _ in scale.likelihood:
        sc.append([lvl] + [scale.rating(lvl, m) for m in mags])
    sc.append([])
    sc.append(["Significant-risk criteria (at least one must be met; the grid alone never decides)"])
    for c in scale.significant_criteria:
        sc.append([c])
    for row in sc.iter_rows():
        if row[0].value in ("Scale version", "Likelihood", "Magnitude", "Likelihood \\ Magnitude") or \
                str(row[0].value or "").startswith("Significant-risk criteria"):
            for c in row:
                c.font = Font(bold=True)
    sc.column_dimensions["A"].width = 30
    sc.column_dimensions["B"].width = 90

    wb.save(output_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m audit_suite.risk_memo.build_matrix <data.json> <output.xlsx>")
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        payload = json.load(f)
    try:
        build_matrix(payload, sys.argv[2])
    except RatingScaleError as e:
        print(f"NOT WRITTEN - {e}", file=sys.stderr)
        sys.exit(1)
    print(f"Wrote {sys.argv[2]}")
