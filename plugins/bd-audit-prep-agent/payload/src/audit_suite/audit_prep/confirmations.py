"""Module 7 — Confirmation Tracking.

Classifies each confirmation record and flags the exception patterns named
in the skill-and-workflow spec: no response on a positive confirmation
(requires alternative procedures), amount disagreements, and no-response
on a negative confirmation later assessed as individually significant (a
control-design gap, not just a missing reply).

This module consumes ALREADY-STRUCTURED confirmation records (Input A6).
Extracting those records from a scanned PDF or bank-specific form format is
a separate, LLM-assisted step -- see `extract_confirmation_from_document()`
below, which is an intentionally-unimplemented extension point (the
skill-and-workflow spec's Module 7 regional note: standardized confirmation
forms vary by market, so this extraction logic is jurisdiction-specific and
belongs in Claude Code / an LLM call, not hard-coded parsing rules here).
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import ConfirmationRecord


@dataclass
class ConfirmationException:
    document_type: str
    counterparty: str
    exception_type: str
    detail: str


NO_RESPONSE_MARKERS = ("no response", "not received", "no reply")
DISAGREEMENT_MARKERS = ("disagree", "disputed", "dispute", "vs. gl")


def classify_confirmation(record: ConfirmationRecord, individually_significant_threshold: float,
                          currency: str = "") -> ConfirmationException | None:
    cur = f"{currency} " if currency else ""
    note = (record.note or "").lower()
    no_response = any(m in note for m in NO_RESPONSE_MARKERS)
    disagreement = any(m in note for m in DISAGREEMENT_MARKERS)

    if record.response_type == "Positive" and no_response:
        return ConfirmationException(
            document_type=record.document_type, counterparty=record.counterparty,
            exception_type="NoResponse-Positive",
            detail="No response received on a positive confirmation -- alternative procedures required "
                   "(ISA 505 / AU-C 505 / AS 2310).")

    if record.response_type == "Positive" and disagreement:
        return ConfirmationException(
            document_type=record.document_type, counterparty=record.counterparty,
            exception_type="AmountDisagreement",
            detail=f"Confirmed balance disagrees with GL: {record.note}")

    if (record.response_type == "Negative" and no_response
            and record.stated_balance >= individually_significant_threshold):
        return ConfirmationException(
            document_type=record.document_type, counterparty=record.counterparty,
            exception_type="NegativeConfirmationOnSignificantBalance",
            detail=(f"No response on a negative confirmation of {cur}{record.stated_balance:,.2f}, "
                    f"at/above the individually-significant threshold ({cur}{individually_significant_threshold:,.2f}) "
                    f"-- negative confirmations are not appropriate for individually significant balances; "
                    f"flag as a control-design gap and perform alternative procedures."))

    # Bank statements with an unexplained (non-reconciling-item) difference
    if record.document_type == "BankStatement" and "difference" in note and "deposit in transit" not in note \
            and "outstanding" not in note:
        return ConfirmationException(
            document_type=record.document_type, counterparty=record.counterparty,
            exception_type="UnexplainedBankDifference", detail=record.note)

    return None


def run_confirmation_tracking(
    records: list[ConfirmationRecord],
    individually_significant_threshold: float,
    currency: str = "",
) -> tuple[list[ConfirmationException], list[ConfirmationRecord]]:
    exceptions = []
    clean = []
    for r in records:
        exc = classify_confirmation(r, individually_significant_threshold, currency)
        if exc:
            exceptions.append(exc)
        else:
            clean.append(r)
    return exceptions, clean


def extract_confirmation_from_document(document_bytes: bytes, document_type: str,
                                        jurisdiction_country: str) -> ConfirmationRecord:
    """Extension point: parse a scanned/PDF confirmation into a
    ConfirmationRecord. Deliberately unimplemented here -- the correct
    parser depends on which regional standard form (if any) the document
    follows (see the skill-and-workflow spec's Module 7 regional note), so
    this is meant to be wired to an LLM document-extraction call in Claude
    Code, not hard-coded per format."""
    raise NotImplementedError(
        "Wire this to an LLM document-extraction call (e.g. Claude with vision) "
        "once real scanned confirmations are available. Until then, feed this "
        "module already-structured ConfirmationRecord objects (Input A6)."
    )
