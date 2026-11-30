"""
R07 -- Segregation of Duties Violation. Skill Spec Section 6, R07.
Standard reference: ISA 240.32, ISA 315.

Entities in config['known_sod_limitation_entities'] still trigger this
rule (it IS technically true that preparer == approver), but the trigger
is tagged `known_limitation: True` so scoring.py can route it to
cross-reference rather than surfacing it as a new finding each run. See
Skill Spec Section 9 -- this is the Apex-vs-Whitfield contrast in the
QA answer key (tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx). Don't suppress the flag entirely; a known
limitation is still evidence, just not NEW evidence.

The blank-approver check only applies to entry_type == "manual". System-
generated, recurring, and intercompany postings are approved implicitly
by the automated process/control that created them -- a blank Approved By
field on a system-generated AR invoice is normal, not a control gap.
Flagging every automated posting here would swamp the real signal (see
README "Known Limitations" if you're tuning this further).
"""
from __future__ import annotations

import pandas as pd

REQUIRES_EXPLICIT_APPROVER = {"manual"}


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    known_limitation_entities = set(config.get("known_sod_limitation_entities", []))

    flags = []
    for _, row in je_headers.iterrows():
        preparer = row.get("preparer_id")
        approver = row.get("approver_id")
        same_person = pd.notna(preparer) and pd.notna(approver) and str(preparer) == str(approver)
        blank_approver = (
            (pd.isna(approver) or str(approver).strip() == "")
            and row.get("entry_type") in REQUIRES_EXPLICIT_APPROVER
        )

        if same_person or blank_approver:
            is_known = row.get("entity_id") in known_limitation_entities
            flags.append({
                "je_id": row["je_id"], "rule_id": "R07",
                "rule_name": "Segregation of Duties Violation",
                "weight": config["rule_weights"]["R07"],
                "trigger_values": {
                    "preparer_id": preparer, "approver_id": approver,
                    "reason": "same preparer and approver" if same_person else "approver blank",
                    "known_limitation": is_known,
                },
                "standard_reference": "ISA 240.32, ISA 315",
            })
    return flags
