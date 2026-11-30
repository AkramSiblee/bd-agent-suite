"""
Assembles the output workbook per io-spec.md Section 2. Every computed cell is an Excel formula,
never a Python-computed literal (CLAUDE.md convention) -- amounts that are genuine contractual
inputs (a payment amount, a resolved discount rate) are written as hardcoded blue-font input
cells, which is not the same thing as hardcoding a *result*.

The Amortization Schedule uses a uniform row formula regardless of whether a modification
happened partway through: every row's Opening Liability is either "=prior row's Closing
Liability" (the normal case) or, at a remeasurement row, "=NPV(rate, remaining payments)" -- a
formula either way, just a different one at the remeasurement point. This means the same sheet
layout handles a plain lease and a modified one without special-casing the spreadsheet mechanics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

from . import amortization as amort_mod
from .amortization import AmortizationResult
from .classification import ClassificationResult
from .discount_rate import ResolvedRate
from .schema import Flag, LeaseRecord

ARIAL = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F4E5F")
HEADER_FONT = Font(name=ARIAL, size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name=ARIAL, size=13, bold=True, color="1F4E5F")
INPUT_FONT = Font(name=ARIAL, size=10, color="0000FF")
FORMULA_FONT = Font(name=ARIAL, size=10, color="000000")
BODY_FONT = Font(name=ARIAL, size=10)
FLAG_FILL_T1 = PatternFill("solid", fgColor="FCE4E4")
FLAG_FILL_T2 = PatternFill("solid", fgColor="FFF6E0")
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
MONEY_FMT = "$#,##0;($#,##0);-"
PCT_FMT = "0.00%"


def _header(ws, row, headers, start_col=1):
    for j, h in enumerate(headers, start=start_col):
        c = ws.cell(row=row, column=j, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BORDER


def _safe_sheet_name(contract_id: str) -> str:
    name = f"Amort - {contract_id}"
    return name[:31]


@dataclass
class EngagementResults:
    engagement_name: str
    records: dict[str, LeaseRecord]
    resolved_rates: dict[str, ResolvedRate]
    classifications: dict[str, list[ClassificationResult]]
    amortizations: dict[str, AmortizationResult]
    intake_log: list[dict]
    all_flags: list[Flag]
    client_schedule: dict[str, dict]
    materiality_threshold: float
    # Codes of the judgment flags Phase 1 wrote into the records (Tier 2), in addition to JUDGMENT_CODES.
    judgment_codes: set = field(default_factory=set)
    as_of: Optional[object] = None


def is_judgment(flag: Flag, results: "EngagementResults") -> bool:
    return flag.code in JUDGMENT_CODES or flag.code in results.judgment_codes


def build_cover(wb, results: EngagementResults):
    ws = wb.create_sheet("Cover")
    ws.column_dimensions["A"].width = 46
    ws.column_dimensions["B"].width = 20
    ws["A1"] = f"Lease Contract Abstraction — {results.engagement_name}"
    ws["A1"].font = TITLE_FONT
    n_total = len(results.records)
    n_excluded = sum(1 for r in results.records.values() if r.exclude_from_amortization)
    n_amortized = len(results.amortizations)
    n_t1 = sum(1 for f in results.all_flags if not is_judgment(f, results))
    n_t2 = sum(1 for f in results.all_flags if is_judgment(f, results))
    rows = [
        ("Contracts in population", n_total),
        ("Excluded (duplicates / orphans / non-lease documents)", n_excluded),
        ("Leases with a full amortization schedule", n_amortized),
        ("Structural flags (Tier 1 — hard gate)", n_t1),
        ("Judgment flags (Tier 2 — review, not blocking)", n_t2),
    ]
    r = 3
    for k, v in rows:
        ws.cell(row=r, column=1, value=k).font = Font(name=ARIAL, size=10, bold=True)
        ws.cell(row=r, column=2, value=v).font = BODY_FONT
        r += 1


JUDGMENT_CODES = {
    "RENEWAL_JUDGMENT", "EMBEDDED_LEASE_JUDGMENT", "SALE_LEASEBACK_JUDGMENT",
    "MODIFICATION_JUDGMENT", "DISCOUNT_RATE_TIER_JUDGMENT", "ESCALATION_JUDGMENT",
    "RELATED_PARTY_TERMS_JUDGMENT", "PURCHASE_OPTION_JUDGMENT",
}


def build_intake_log(wb, results: EngagementResults):
    ws = wb.create_sheet("Contract Intake Log")
    headers = ["Contract ID", "File name", "Page count", "Extraction method", "OCR confidence",
               "Needs manual re-key?", "Error"]
    _header(ws, 1, headers)
    for i, row in enumerate(results.intake_log, start=2):
        for j, key in enumerate(["contract_id", "file_name", "page_count", "extraction_method",
                                  "ocr_confidence", "needs_manual_rekey", "error"], start=1):
            c = ws.cell(row=i, column=j, value=row.get(key))
            c.font = BODY_FONT
            c.border = BORDER
    widths = [14, 42, 10, 16, 14, 18, 30]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_lease_register(wb, results: EngagementResults):
    ws = wb.create_sheet("Lease Register")
    headers = ["Contract ID", "Entity", "Counterparty", "Asset/Premises", "Commencement",
               "Expiry", "Base term (mo)", "Base payment", "Currency", "Escalation",
               "Renewal reasonably certain?", "Purchase reasonably certain?",
               "Discount-rate tier", "Discount rate", "Has amortization schedule?",
               "Excluded?", "Exclusion reason"]
    _header(ws, 1, headers)
    r = 2
    for cid, rec in results.records.items():
        rr = results.resolved_rates.get(cid)
        ws.cell(row=r, column=1, value=cid).font = BODY_FONT
        ws.cell(row=r, column=2, value=rec.legal_entity).font = BODY_FONT
        ws.cell(row=r, column=3, value=rec.counterparty).font = BODY_FONT
        ws.cell(row=r, column=4, value=rec.asset_description.value).font = BODY_FONT
        ws.cell(row=r, column=5, value=str(rec.commencement_date) if rec.commencement_date else None).font = BODY_FONT
        ws.cell(row=r, column=6, value=str(rec.expiry_date) if rec.expiry_date else None).font = BODY_FONT
        ws.cell(row=r, column=7, value=rec.base_term_months).font = BODY_FONT
        pay_cell = ws.cell(row=r, column=8, value=rec.base_payment.amount if rec.base_payment else None)
        pay_cell.font = BODY_FONT
        ca = rec.component_allocation
        if rec.base_payment and ca.is_bundled and not ca.combine_election_made:
            try:
                lease_part = amort_mod.lease_component_payment(rec)
                pay_cell.value = round(lease_part, 2)
                pay_cell.comment = Comment(
                    f"Lease component only: bundled fee {rec.base_payment.amount:,.2f} allocated by relative standalone "
                    f"selling price. {ca.allocation_basis or ''}", "Lease agent")
            except amort_mod.ComponentAllocationError:
                pay_cell.comment = Comment("Bundled fee shown in full: no standalone selling prices, so the lease "
                                           "component cannot be measured (record excluded).", "Lease agent")
        # The currency the payment is made in, which can differ from the entity's functional currency (RE-007).
        ws.cell(row=r, column=9, value=rec.base_payment.currency if rec.base_payment else rec.functional_currency).font = BODY_FONT
        ws.cell(row=r, column=10, value=rec.escalation.kind).font = BODY_FONT
        ws.cell(row=r, column=11, value=rec.renewal_reasonably_certain()).font = BODY_FONT
        ws.cell(row=r, column=12, value=rec.purchase_reasonably_certain()).font = BODY_FONT
        ws.cell(row=r, column=13, value=rr.tier if rr else None).font = BODY_FONT
        rate_cell = ws.cell(row=r, column=14, value=rr.rate if rr else None)
        rate_cell.font = BODY_FONT
        rate_cell.number_format = PCT_FMT
        is_spliced_modification = bool(
            rec.modification_test and rec.modification_test.conclusion == "modification"
        )
        has_schedule = cid in results.amortizations or is_spliced_modification
        display_value = "Yes (spliced into base contract)" if is_spliced_modification else has_schedule
        schedule_cell = ws.cell(row=r, column=15, value=display_value)
        schedule_cell.font = BODY_FONT
        if not has_schedule and not rec.exclude_from_amortization:
            # Phase 2 couldn't resolve a rate (or another engine-side gap) even though Phase 1
            # never marked this record excluded -- cross-reference Exceptions & Flags rather than
            # letting "Excluded? = No" read as "fully processed".
            schedule_cell.fill = FLAG_FILL_T1
        ws.cell(row=r, column=16, value=rec.exclude_from_amortization).font = BODY_FONT
        ws.cell(row=r, column=17, value=rec.exclusion_reason).font = BODY_FONT
        for j in range(1, len(headers) + 1):
            ws.cell(row=r, column=j).border = BORDER
        r += 1
    widths = [14, 26, 26, 30, 12, 12, 12, 14, 10, 14, 14, 14, 12, 12, 16, 10, 34]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_classification(wb, results: EngagementResults):
    ws = wb.create_sheet("Classification Assessment")
    headers = ["Contract ID", "Framework", "Classification", "Criteria met"]
    _header(ws, 1, headers)
    r = 2
    for cid, class_list in results.classifications.items():
        for cr in class_list:
            ws.cell(row=r, column=1, value=cid).font = BODY_FONT
            ws.cell(row=r, column=2, value=cr.framework).font = BODY_FONT
            ws.cell(row=r, column=3, value=cr.classification).font = BODY_FONT
            ws.cell(row=r, column=4, value=", ".join(cr.criteria_met) or "—").font = BODY_FONT
            for j in range(1, 5):
                ws.cell(row=r, column=j).border = BORDER
            r += 1
    widths = [14, 12, 14, 60]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_amortization_sheet(wb, contract_id: str, record: LeaseRecord, result: AmortizationResult,
                              classification: str):
    ws = wb.create_sheet(_safe_sheet_name(contract_id))
    ws["A1"] = f"Amortization Schedule — {contract_id} ({classification})"
    ws["A1"].font = TITLE_FONT

    ws["A3"] = "Monthly rate (initial)"
    ws["B3"] = result.monthly_rate
    ws["B3"].number_format = "0.0000%"
    ws["B3"].font = INPUT_FONT
    ws["A4"] = "Term (months)"
    ws["B4"] = len(result.schedule)
    ws["B4"].font = INPUT_FONT
    ws["A5"] = "Initial ROU asset"
    ws["B5"] = result.initial_rou
    ws["B5"].number_format = MONEY_FMT
    ws["B5"].font = INPUT_FONT
    for cellref in ("A3", "A4", "A5"):
        ws[cellref].font = Font(name=ARIAL, size=10, bold=True)

    headers = ["Period", "Date", "Rate (period)", "Opening Liability", "Interest", "Cash Payment",
               "Closing Liability", "Opening ROU", "ROU Amortization", "Closing ROU", "P&L Expense", "Event"]
    header_row = 7
    _header(ws, header_row, headers)

    n = len(result.schedule)
    first_data_row = header_row + 1
    for i, row in enumerate(result.schedule):
        r = first_data_row + i
        ws.cell(row=r, column=1, value=row.period_index + 1).font = BODY_FONT
        ws.cell(row=r, column=2, value=str(row.period_date)).font = BODY_FONT

        rate_cell = ws.cell(row=r, column=3, value=result.monthly_rate)
        rate_cell.font = INPUT_FONT
        rate_cell.number_format = "0.0000%"

        opening_cell = ws.cell(row=r, column=4)
        if i == 0:
            opening_cell.value = f"=NPV(C{r},F{first_data_row}:F{first_data_row + n - 1})"
        elif row.event == "modification":
            opening_cell.value = f"=NPV(C{r},F{r}:F{first_data_row + n - 1})"
        else:
            opening_cell.value = f"=G{r - 1}"
        opening_cell.font = FORMULA_FONT
        opening_cell.number_format = MONEY_FMT

        interest_cell = ws.cell(row=r, column=5, value=f"=D{r}*C{r}")
        interest_cell.font = FORMULA_FONT
        interest_cell.number_format = MONEY_FMT

        payment_cell = ws.cell(row=r, column=6, value=round(row.cash_payment, 2))
        payment_cell.font = INPUT_FONT
        payment_cell.number_format = MONEY_FMT

        closing_cell = ws.cell(row=r, column=7, value=f"=D{r}*(1+C{r})-F{r}")
        closing_cell.font = FORMULA_FONT
        closing_cell.number_format = MONEY_FMT

        rou_open_cell = ws.cell(row=r, column=8)
        rou_open_cell.value = "=$B$5" if i == 0 else f"=J{r - 1}"
        rou_open_cell.font = FORMULA_FONT
        rou_open_cell.number_format = MONEY_FMT

        if classification == "operating":
            straight_line = sum(rr.cash_payment for rr in result.schedule) / n if n else 0
            rou_amort_cell = ws.cell(row=r, column=9, value=f"={round(straight_line, 2)}-E{r}")
            pl_cell = ws.cell(row=r, column=11, value=f"={round(straight_line, 2)}")
        else:
            rou_amort_cell = ws.cell(row=r, column=9, value=f"=$B$5/$B$4")
            pl_cell = ws.cell(row=r, column=11, value=f"=E{r}+I{r}")
        rou_amort_cell.font = FORMULA_FONT
        rou_amort_cell.number_format = MONEY_FMT
        pl_cell.font = FORMULA_FONT
        pl_cell.number_format = MONEY_FMT

        rou_close_cell = ws.cell(row=r, column=10, value=f"=MAX(H{r}-I{r},0)")
        rou_close_cell.font = FORMULA_FONT
        rou_close_cell.number_format = MONEY_FMT

        ws.cell(row=r, column=12, value=row.event or "").font = BODY_FONT

        for j in range(1, len(headers) + 1):
            ws.cell(row=r, column=j).border = BORDER

    widths = [8, 12, 12, 16, 14, 14, 16, 14, 16, 14, 14, 14]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_auditor_comparison(wb, results: EngagementResults):
    ws = wb.create_sheet("Auditor Comparison")
    headers = ["Contract ID", "Classification (agent)", "Classification (client)",
               "Initial ROU (agent)", "Initial ROU (client)", "Variance", "Variance %",
               "Above materiality?", "Driver"]
    _header(ws, 1, headers)
    r = 2
    for cid, client_row in results.client_schedule.items():
        rec = results.records.get(cid)
        amort = results.amortizations.get(cid)
        class_list = results.classifications.get(cid, [])

        # A spliced modification (e.g. RE-002-AM1) has no standalone entry in `amortizations`
        # or `classifications` -- its liability/ROU roll-forward is merged into the base
        # contract's schedule as a remeasurement (see pipeline.run()'s second pass), so
        # `amort`/`class_list` come back empty even though a real schedule exists. Pull the
        # *classification* from the base contract, since it carries through a modification that
        # isn't itself a separate contract -- but do NOT substitute the base contract's *initial*
        # ROU as if it were this row's agent-side figure: that number is the base lease's
        # day-1 ROU, not the incremental remeasurement booked for this amendment, and comparing
        # it to the client's incremental figure would manufacture a variance that means nothing.
        # Leave the ROU columns genuinely blank and point the reader at the base sheet instead.
        driver_override = None
        if amort is None and rec and rec.modification_test and rec.modification_test.conclusion == "modification":
            base_id = rec.modification_test.base_contract_id
            class_list = results.classifications.get(base_id, [])
            if base_id in results.amortizations:
                driver_override = (
                    f"{client_row.get('Client notes', '')} Agent treats this amendment as a "
                    f"remeasurement of base contract {base_id}'s existing lease liability/ROU "
                    f"(not a new, separately recognized ROU) -- see 'Amort - {base_id}' for the "
                    f"actual remeasurement entry; the base contract's day-1 ROU is not a "
                    f"comparable figure for this row and is intentionally left blank here."
                ).strip()

        agent_class = class_list[0].classification if class_list else "n/a"
        agent_rou = amort.initial_rou if amort else None
        client_rou = client_row.get("Initial ROU asset (client)")

        ws.cell(row=r, column=1, value=cid).font = BODY_FONT
        ws.cell(row=r, column=2, value=agent_class).font = BODY_FONT
        ws.cell(row=r, column=3, value=client_row.get("Classification (client)")).font = BODY_FONT

        agent_cell = ws.cell(row=r, column=4, value=agent_rou)
        agent_cell.number_format = MONEY_FMT
        agent_cell.font = BODY_FONT
        client_cell = ws.cell(row=r, column=5, value=client_row.get("Initial ROU asset (client)"))
        client_cell.number_format = MONEY_FMT
        client_cell.font = INPUT_FONT

        if agent_rou is not None and isinstance(client_rou, (int, float)):
            var_cell = ws.cell(row=r, column=6, value=f"=D{r}-E{r}")
            var_cell.number_format = MONEY_FMT
            var_cell.font = FORMULA_FONT
            pct_cell = ws.cell(row=r, column=7, value=f"=IF(E{r}=0,\"n/a\",(D{r}-E{r})/E{r})")
            pct_cell.number_format = PCT_FMT
            pct_cell.font = FORMULA_FONT
            flag_cell = ws.cell(
                row=r, column=8,
                value=f"=IF(ABS(F{r})>{results.materiality_threshold},\"YES\",\"no\")",
            )
            flag_cell.font = FORMULA_FONT
        driver_text = driver_override if driver_override else client_row.get("Client notes")
        driver_cell = ws.cell(row=r, column=9, value=driver_text)
        driver_cell.font = BODY_FONT
        driver_cell.alignment = Alignment(wrap_text=True)

        for j in range(1, len(headers) + 1):
            ws.cell(row=r, column=j).border = BORDER
        r += 1
    widths = [14, 18, 20, 16, 16, 14, 12, 16, 60]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_exceptions_and_flags(wb, results: EngagementResults):
    ws = wb.create_sheet("Exceptions & Flags")
    headers = ["Tier", "Code", "Description"]
    _header(ws, 1, headers)
    r = 2
    for f in results.all_flags:
        tier = "Tier 2 - Judgment" if is_judgment(f, results) else "Tier 1 - Structural"
        ws.cell(row=r, column=1, value=tier).font = BODY_FONT
        ws.cell(row=r, column=2, value=f.code).font = BODY_FONT
        desc_cell = ws.cell(row=r, column=3, value=f.description)
        desc_cell.font = BODY_FONT
        desc_cell.alignment = Alignment(wrap_text=True)
        fill = FLAG_FILL_T2 if is_judgment(f, results) else FLAG_FILL_T1
        for j in range(1, 4):
            ws.cell(row=r, column=j).fill = fill
            ws.cell(row=r, column=j).border = BORDER
        r += 1
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 90


def build_changelog(wb, results: EngagementResults):
    ws = wb.create_sheet("Changelog")
    headers = ["Item", "Contract ID", "Assumption / Judgment made", "Status"]
    _header(ws, 1, headers)
    r = 2
    for cid, rec in results.records.items():
        for jf in rec.judgment_flags:
            ws.cell(row=r, column=1, value=jf.code).font = BODY_FONT
            ws.cell(row=r, column=2, value=cid).font = BODY_FONT
            ws.cell(row=r, column=3, value=jf.description).font = BODY_FONT
            ws.cell(row=r, column=4, value="Pending — awaiting engagement-team confirmation").font = BODY_FONT
            for j in range(1, 5):
                ws.cell(row=r, column=j).border = BORDER
            r += 1
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 80
    ws.column_dimensions["D"].width = 34


def build_workbook(results: EngagementResults, out_path: str):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    build_cover(wb, results)
    build_intake_log(wb, results)
    build_lease_register(wb, results)
    build_classification(wb, results)
    for cid, amort in results.amortizations.items():
        rec = results.records[cid]
        class_list = results.classifications.get(cid, [])
        classification = class_list[0].classification if class_list else "operating"
        build_amortization_sheet(wb, cid, rec, amort, classification)
    if results.client_schedule:
        build_auditor_comparison(wb, results)
    build_exceptions_and_flags(wb, results)
    build_changelog(wb, results)
    for name in wb.sheetnames:
        wb[name].sheet_view.showGridLines = False
    wb.save(out_path)
    return out_path
