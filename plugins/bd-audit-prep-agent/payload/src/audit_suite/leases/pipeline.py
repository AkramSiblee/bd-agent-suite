"""Phase 2 orchestrator: loads Phase 1 output (lease_records/*.json) and the ancillary Excel
inputs, runs the deterministic engine end to end, and builds the output workbook. Zero LLM calls
-- see docs/dev-notes.md."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from dateutil.relativedelta import relativedelta

from . import amortization as amort_mod
from . import validators
from .classification import classify
from .discount_rate import resolve_discount_rate
from .io_loader import (
    load_client_schedule,
    load_ibr_bands,
    load_materiality_threshold,
    load_population_listing,
    load_risk_free_bands,
)
from .schema import Flag, LeaseRecord
from .workbook_builder import EngagementResults, build_workbook

FRAMEWORKS = ["ASC842", "IFRS16"]


def months_between(d1: date, d2: date) -> int:
    delta = relativedelta(d2, d1)
    return delta.years * 12 + delta.months


def load_lease_records(records_dir: Path) -> dict[str, LeaseRecord]:
    """Phase 1 records: Working/05_Leases/lease_records/<contract_id>.json."""
    out = {}
    for path in sorted(records_dir.glob("*.json")):
        data = json.loads(path.read_text())
        rec = LeaseRecord.model_validate(data)
        out[rec.contract_id] = rec
    return out


def derive_judgment_flags(record: LeaseRecord) -> list[Flag]:
    flags = []
    for opt in record.options:
        if opt.analysis:
            flags.append(Flag(
                code="RENEWAL_JUDGMENT" if opt.option_type == "renewal" else "PURCHASE_OPTION_JUDGMENT",
                description=f"{record.contract_id}: {opt.option_type} option concluded "
                            f"'{opt.analysis.conclusion}'. {opt.analysis.reasoning}",
            ))
    if record.embedded_lease_screen and record.embedded_lease_screen.applicable:
        flags.append(Flag(
            code="EMBEDDED_LEASE_JUDGMENT",
            description=f"{record.contract_id}: embedded-lease screen concluded "
                        f"'{record.embedded_lease_screen.conclusion}'.",
        ))
    if record.sale_leaseback and record.sale_leaseback.is_sale_leaseback:
        flags.append(Flag(
            code="SALE_LEASEBACK_JUDGMENT",
            description=f"{record.contract_id}: sale-leaseback concluded "
                        f"'{record.sale_leaseback.conclusion}'. {record.sale_leaseback.reasoning or ''}",
        ))
    if record.modification_test and record.modification_test.conclusion != "not_applicable":
        flags.append(Flag(
            code="MODIFICATION_JUDGMENT",
            description=f"{record.contract_id}: amendment concluded "
                        f"'{record.modification_test.conclusion}'. {record.modification_test.reasoning or ''}",
        ))
    if record.discount_rate and record.discount_rate.tier != "ibr":
        flags.append(Flag(
            code="DISCOUNT_RATE_TIER_JUDGMENT",
            description=f"{record.contract_id}: used '{record.discount_rate.tier}' tier rather than "
                        f"the IBR default. {record.discount_rate.reasoning}",
        ))
    if record.related_party.is_related_party:
        flags.append(Flag(
            code="RELATED_PARTY_TERMS_JUDGMENT",
            description=f"{record.contract_id}: related-party lease accounted for on its legally "
                        f"enforceable terms without re-pricing to market.",
        ))
    return flags


def build_base_lease_schedule(record, resolved_rate, as_of):
    term_months = record.base_term_months
    probable_rvg = (
        record.residual_value_guarantee.probable_amount_owed.to_base_units()
        if record.residual_value_guarantee and record.residual_value_guarantee.probable_amount_owed
        else 0.0
    )
    idc = record.initial_direct_costs.to_base_units() if record.initial_direct_costs else 0.0
    incentives = record.incentives.to_base_units() if record.incentives else 0.0
    class_list = classify(record, FRAMEWORKS)
    classification = class_list[0].classification if class_list else "operating"
    result = amort_mod.build_schedule(
        record=record,
        classification=classification,
        annual_rate=resolved_rate.rate,
        term_months=term_months,
        commencement=record.commencement_date,
        initial_direct_costs=idc,
        incentives=incentives,
        probable_rvg=probable_rvg,
    )
    return result, class_list, classification


def splice_modification(base_result, base_record, amendment_record, base_rate):
    mod = amendment_record.modification_test
    effective_idx = months_between(base_record.commencement_date, mod.effective_date)
    new_expiry = mod.revised_expiry_date
    new_total_term = months_between(base_record.commencement_date, new_expiry)
    remaining_months = new_total_term - effective_idx
    new_payment = (
        mod.revised_total_monthly_payment.to_base_units()
        if mod.revised_total_monthly_payment else amort_mod.lease_component_payment(base_record)
    )
    remaining_payments = amort_mod.generate_monthly_payments(new_payment, remaining_months, base_record.escalation)
    new_rate = mod.new_discount_rate.rate if mod.new_discount_rate and mod.new_discount_rate.rate else base_rate
    return amort_mod.apply_modification_remeasurement(
        base_result, at_period_index=effective_idx, new_annual_rate=new_rate,
        remaining_payments=remaining_payments,
    )


def run(as_of: date, engagement: str = "engagement", input_root: Path | None = None,
        work_root: Path | None = None, out_root: Path | None = None) -> str:
    """Phase 2 for one engagement.

    input_root  Input/05_Leases/    contracts/ + the ancillary workbook (*.xlsx)
    work_root   Working/05_Leases/  raw_text/, lease_records/, validation_flags.json
    out_root    Output/05_Leases/   Lease_Abstraction_Output.xlsx
    Each defaults to the engagement folder layout (audit_suite.core.paths)."""
    from audit_suite.core.paths import input_dir, output_dir, working_dir
    input_root = Path(input_root or input_dir("leases"))
    work_root = Path(work_root or working_dir("leases"))
    out_root = Path(out_root or output_dir("leases"))
    ancillary_path = next(input_root.glob("*.xlsx"))

    population = load_population_listing(str(ancillary_path))
    ibr_bands = load_ibr_bands(str(ancillary_path))
    rf_bands = load_risk_free_bands(str(ancillary_path))
    materiality = load_materiality_threshold(str(ancillary_path))
    client_schedule = load_client_schedule(str(ancillary_path))

    records = load_lease_records(work_root / "lease_records")

    all_flags: list[Flag] = []
    validation_flags_path = work_root / "validation_flags.json"
    if validation_flags_path.exists():
        all_flags += [Flag.model_validate(f) for f in json.loads(validation_flags_path.read_text())]
    else:
        all_flags += validators.find_orphan_amendments(
            [validators.PopulationRow(p.contract_id, p.file_name, p.base_contract_id, p.contract_type, p.status)
             for p in population]
        )

    resolved_rates = {}
    judgment_codes: set[str] = set()
    classifications = {}
    amortizations = {}

    # First pass: resolve rates + build a standalone schedule for every non-excluded, non-amendment record
    for cid, rec in records.items():
        all_flags += validators.run_all_record_level_checks(rec, as_of)
        # Phase 1 findings written into the record travel with the engine's own flags (they used to be dropped).
        phase1_judgment = list(rec.judgment_flags)
        judgment_codes.update(f.code for f in phase1_judgment)
        all_flags += list(rec.structural_flags) + phase1_judgment
        derived = derive_judgment_flags(rec)
        all_flags += [Flag(code=jf.code, description=jf.description) for jf in derived]
        rec.judgment_flags = phase1_judgment + derived

        if rec.exclude_from_amortization:
            continue
        is_modification_amendment = (
            rec.modification_test is not None and rec.modification_test.conclusion == "modification"
        )
        if is_modification_amendment:
            continue  # handled in the second pass, spliced onto the base record's schedule
        if rec.commencement_date is None or rec.base_term_months is None or rec.base_payment is None:
            continue  # incomplete extraction -- structural flags already raised above

        rr = resolve_discount_rate(rec, ibr_bands, rf_bands)
        resolved_rates[cid] = rr
        all_flags += rr.flags
        if rr.rate is None:
            continue

        try:
            result, class_list, classification = build_base_lease_schedule(rec, rr, as_of)
        except amort_mod.ComponentAllocationError as exc:
            all_flags.append(Flag(code="COMPONENT_ALLOCATION_UNRESOLVED", description=str(exc)))
            continue
        amortizations[cid] = result
        classifications[cid] = class_list

    # Second pass: splice modifications onto their base record's schedule
    for cid, rec in records.items():
        mod = rec.modification_test
        if not mod or mod.conclusion != "modification":
            continue
        base_id = mod.base_contract_id
        base_result = amortizations.get(base_id)
        base_record = records.get(base_id)
        base_rate = resolved_rates.get(base_id)
        if not (base_result and base_record and base_rate and base_rate.rate):
            all_flags.append(Flag(
                code="MODIFICATION_BASE_UNRESOLVED",
                description=f"{cid}: cannot splice modification -- base contract '{base_id}' has no "
                            f"resolved schedule.",
            ))
            continue
        amortizations[base_id] = splice_modification(base_result, base_record, rec, base_rate.rate)

    intake_log = _load_intake_log(work_root)

    results = EngagementResults(
        engagement_name=engagement,
        records=records,
        resolved_rates=resolved_rates,
        classifications=classifications,
        amortizations=amortizations,
        intake_log=intake_log,
        all_flags=all_flags,
        client_schedule=client_schedule,
        materiality_threshold=materiality,
        judgment_codes=judgment_codes,
        as_of=as_of,
    )

    out_root.mkdir(parents=True, exist_ok=True)
    out_path = out_root / "Lease_Abstraction_Output.xlsx"
    build_workbook(results, str(out_path))
    # The Word findings report (summary + detail) goes next to the workbook on every run.
    from .report_doc import REPORT_NAME, build_report
    build_report(results, out_root / REPORT_NAME, ancillary=ancillary_path)
    return str(out_path)


def _load_intake_log(work_root: Path) -> list[dict]:
    manifest_path = work_root / "raw_text" / "_manifest.json"
    if not manifest_path.exists():
        return []
    return json.loads(manifest_path.read_text())
