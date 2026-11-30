"""
R14 -- Large Entry Without Supporting-Document Reference. Skill Spec Section 6, R14.
Standard reference: ISA 240.A44 / AS 2401.61 (support for entries selected for testing).

Ported from the audit-prep module's Rule 8. Needs the optional
`document_reference` column (IO Spec Section 4, v1.1). If the client's export
has no such column at all, the rule is NOT PERFORMED and says so -- a missing
column is not evidence that every entry is unsupported.

Threshold: `large_entry_no_doc_threshold` (absolute JE amount). Set it per
engagement, typically by reference to performance materiality.
"""
from __future__ import annotations

import pandas as pd

from audit_suite.je_testing.rules._shared import text_or_blank


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    threshold = config.get("large_entry_no_doc_threshold")
    notes = context.setdefault("data_completeness_notes", [])
    if threshold in (None, ""):
        notes.append("R14 (large entry without document reference) NOT PERFORMED: "
                     "large_entry_no_doc_threshold is not configured.")
        return []
    if "document_reference" not in context.get("available_optional_fields", set()):
        notes.append("R14 (large entry without document reference) NOT PERFORMED: the GL export has "
                     "no supporting-document reference column (e.g. Doc_Ref, Invoice_Number). "
                     "Map one in the mapping config's field_mapping as 'document_reference'.")
        return []

    flags = []
    for _, row in je_headers.iterrows():
        amount = abs(row["amount"])
        if amount >= float(threshold) and not text_or_blank(row.get("document_reference")):
            flags.append({
                "je_id": row["je_id"], "rule_id": "R14", "rule_name": "Large Entry Without Document Reference",
                "weight": config["rule_weights"]["R14"],
                "trigger_values": {"amount": amount, "threshold": float(threshold), "document_reference": None},
                "standard_reference": "ISA 240.A44 / AS 2401.61",
            })
    return flags
