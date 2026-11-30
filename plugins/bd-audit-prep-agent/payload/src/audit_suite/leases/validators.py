"""Tier 1 structural checks (io-spec.md Section 5) that don't require reading contract language
for meaning -- these run in `step2_validate_population`, before Phase 1 extraction, so a
duplicate or an orphan amendment never gets abstracted twice."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from typing import Optional

from .schema import Flag, LeaseRecord


@dataclass
class PopulationRow:
    contract_id: str
    file_name: str
    base_contract_id: Optional[str]
    contract_type: str
    status: str


def find_duplicate_contracts(raw_texts: dict[str, str], threshold: float = 0.80) -> list[Flag]:
    """Near-identical raw text across two different Contract IDs -- flag both, let the
    engagement team confirm which (if either) stays in the amortization population."""
    flags: list[Flag] = []
    ids = list(raw_texts.keys())
    seen_pairs = set()
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            text_a, text_b = raw_texts[a], raw_texts[b]
            if not text_a or not text_b:
                continue
            ratio = SequenceMatcher(None, text_a, text_b).ratio()
            if ratio >= threshold and (a, b) not in seen_pairs:
                seen_pairs.add((a, b))
                flags.append(Flag(
                    code="DUPLICATE_CONTRACT",
                    description=f"{a} and {b} are {ratio:.0%} textually identical -- likely a duplicate "
                                f"upload of the same executed contract. Confirm with the engagement team "
                                f"which ID (if either) should carry through to the amortization schedule.",
                ))
    return flags


def find_orphan_amendments(rows: list[PopulationRow]) -> list[Flag]:
    known_ids = {r.contract_id for r in rows}
    flags: list[Flag] = []
    for r in rows:
        looks_like_amendment = "amend" in r.contract_type.lower()
        if r.base_contract_id:
            if r.base_contract_id not in known_ids:
                flags.append(Flag(
                    code="ORPHAN_AMENDMENT",
                    description=f"{r.contract_id}: base_contract_id '{r.base_contract_id}' does not resolve "
                                f"to any contract in the population -- cannot process as a modification.",
                ))
        elif looks_like_amendment:
            flags.append(Flag(
                code="ORPHAN_AMENDMENT",
                description=f"{r.contract_id}: filed as an amendment but no base_contract_id is linked -- "
                            f"cannot process as a modification of an existing lease.",
            ))
    return flags


def check_status_conflict(record: LeaseRecord, as_of: date) -> list[Flag]:
    flags = []
    if record.status_as_filed == "active" and record.expiry_date and record.expiry_date < as_of:
        flags.append(Flag(
            code="STATUS_EXPIRY_CONFLICT",
            description=f"{record.contract_id}: population listing shows 'Active' but the contract's own "
                        f"expiry date ({record.expiry_date}) is before the processing date ({as_of}).",
        ))
    return flags


def check_missing_discount_rate(record: LeaseRecord) -> list[Flag]:
    if record.exclude_from_amortization:
        return []  # not going into the schedule anyway (a different, already-flagged reason)
    if record.discount_rate is None:
        return [Flag(code="NO_DISCOUNT_RATE",
                      description=f"{record.contract_id}: no discount-rate information supplied.")]
    return []


def check_component_ssp(record: LeaseRecord) -> list[Flag]:
    ca = record.component_allocation
    if ca.is_bundled and not ca.combine_election_made and not ca.ssp_data_available:
        return [Flag(
            code="SSP_DATA_MISSING",
            description=f"{record.contract_id}: bundles lease and non-lease components, no combine "
                        f"election, and no standalone-selling-price data supplied -- allocation cannot "
                        f"be performed.",
        )]
    return []


def run_all_record_level_checks(record: LeaseRecord, as_of: date) -> list[Flag]:
    flags: list[Flag] = []
    flags += check_status_conflict(record, as_of)
    flags += check_missing_discount_rate(record)
    flags += check_component_ssp(record)
    return flags
