"""
R08 -- Just-Under-Threshold Amount. Skill Spec Section 6, R08.
Standard reference: ISA 240.A47.

Requires an approval-limit matrix per entity+role. Entities without one
(E007, see validation.py) are suppressed here with disclosure via
context['entities_missing_approval_limits'] -- never silently skipped
with no trace.
"""
from __future__ import annotations

import pandas as pd


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    proximity_pct = config["just_under_threshold_pct"]
    approval_limits = context["reference_tables"].get("approval_limits_sheet", pd.DataFrame())
    roster = context["reference_tables"].get("preparer_roster_sheet", pd.DataFrame())
    missing_entities = set(context.get("entities_missing_approval_limits", []))

    flags = []
    if approval_limits is None or approval_limits.empty or roster is None or roster.empty:
        return flags

    # role lookup: preparer_id -> role
    role_lookup = dict(zip(roster["Preparer_ID"].astype(str), roster["Role"]))
    # limit lookup: (entity_id, role) -> limit
    limit_lookup = {
        (str(r["Entity_ID"]), str(r["Role"])): float(r["Approval_Limit"])
        for _, r in approval_limits.iterrows()
    }

    for _, row in je_headers.iterrows():
        entity_id = row.get("entity_id")
        if entity_id in missing_entities:
            continue
        preparer_id = str(row.get("preparer_id"))
        role = role_lookup.get(preparer_id)
        if role is None:
            continue
        limit = limit_lookup.get((str(entity_id), role))
        if limit is None:
            continue
        amount = abs(row["amount"])
        lower_bound = limit * (1 - proximity_pct)
        if lower_bound <= amount < limit:
            flags.append({
                "je_id": row["je_id"], "rule_id": "R08",
                "rule_name": "Just-Under-Threshold Amount",
                "weight": config["rule_weights"]["R08"],
                "trigger_values": {"amount": amount, "approval_limit": limit,
                                    "preparer_role": role},
                "standard_reference": "ISA 240.A47",
            })
    return flags
