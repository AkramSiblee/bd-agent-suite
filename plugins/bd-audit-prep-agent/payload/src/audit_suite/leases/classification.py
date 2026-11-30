"""ASC 842 lessee classification (Step 8). IFRS 16 lessees use a single on-balance-sheet model --
there is no classification test to run; `classify` returns "single_model" for that framework so
the workbook can state it explicitly rather than leaving the field blank (io-spec.md 2.1)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .schema import Flag, LeaseRecord

Classification = Literal["finance", "operating", "single_model"]


@dataclass
class ClassificationResult:
    framework: Literal["ASC842", "IFRS16"]
    classification: Classification
    criteria_met: list[str] = field(default_factory=list)
    flags: list[Flag] = field(default_factory=list)


def classify_asc842(record: LeaseRecord) -> ClassificationResult:
    ci = record.classification_inputs
    met = []

    if ci.ownership_transfers:
        met.append("ownership_transfers")
    if record.purchase_reasonably_certain() or ci.purchase_option_reasonably_certain:
        met.append("purchase_option_reasonably_certain")
    if ci.lease_term_major_part_of_economic_life:
        met.append("lease_term_major_part_of_economic_life")
    if ci.pv_substantially_all_fair_value:
        met.append("pv_substantially_all_fair_value")
    if ci.asset_specialized_no_alternative_use:
        met.append("asset_specialized_no_alternative_use")

    flags = []
    all_none = all(
        v is None
        for v in (
            ci.ownership_transfers,
            ci.purchase_option_reasonably_certain,
            ci.lease_term_major_part_of_economic_life,
            ci.pv_substantially_all_fair_value,
            ci.asset_specialized_no_alternative_use,
        )
    )
    if all_none:
        flags.append(Flag(
            code="CLASSIFICATION_INPUTS_MISSING",
            description=f"{record.contract_id}: none of the five ASC 842 classification criteria were "
                        f"assessed during extraction.",
        ))

    classification: Classification = "finance" if met else "operating"
    return ClassificationResult(framework="ASC842", classification=classification, criteria_met=met, flags=flags)


def classify_ifrs16(record: LeaseRecord) -> ClassificationResult:
    return ClassificationResult(framework="IFRS16", classification="single_model", criteria_met=[], flags=[])


def classify(record: LeaseRecord, frameworks: list[str]) -> list[ClassificationResult]:
    results = []
    if "ASC842" in frameworks:
        results.append(classify_asc842(record))
    if "IFRS16" in frameworks:
        results.append(classify_ifrs16(record))
    return results
