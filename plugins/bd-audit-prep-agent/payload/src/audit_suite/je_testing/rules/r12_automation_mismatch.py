"""
R12 -- Manual Entry in a Predominantly-Automated Account.
Skill Spec Section 6, R12. Standard reference: ISA 240.A47.

The automation-rate reference is a single, consolidated-group figure per
account (Chart_of_Accounts.Pct_Historically_System_Generated). A newly
acquired entity that hasn't yet integrated with the group's automated
posting will look anomalous against that consolidated baseline on every
single entry it posts -- not because any one entry is suspicious, but
because the baseline doesn't reflect that entity's own reality yet. Entities
within the acquisition grace period (same window as R06, Skill Spec
Section 9) are excluded here for that reason. TODO: a more precise fix is
an entity-level automation baseline once enough of that entity's own
history accumulates -- see README "Known Limitations".
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from audit_suite.je_testing.rules._shared import entities_in_grace_period


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    threshold = config["manual_in_automated_account_pct"]
    coa = context["reference_tables"].get("chart_of_accounts_sheet", pd.DataFrame())
    if coa is None or coa.empty or "Pct_Historically_System_Generated" not in coa.columns:
        return []

    entities_df = context["reference_tables"].get("entity_structure_sheet", pd.DataFrame())
    run_date = context.get("run_date", date.today())
    graced_entities = entities_in_grace_period(
        entities_df, run_date, config["new_entity_grace_period_months"])

    automation_lookup = dict(zip(
        coa["Account_Code"].astype(str),
        coa["Pct_Historically_System_Generated"].astype(float) / 100.0,
    ))

    flags = []
    for _, row in je_headers.iterrows():
        if row["entry_type"] != "manual":
            continue
        if row.get("entity_id") in graced_entities:
            continue
        for account in [row.get("primary_debit_account"), row.get("primary_credit_account")]:
            pct_auto = automation_lookup.get(str(account))
            if pct_auto is not None and pct_auto >= threshold:
                flags.append({
                    "je_id": row["je_id"], "rule_id": "R12",
                    "rule_name": "Manual Entry in a Predominantly-Automated Account",
                    "weight": config["rule_weights"]["R12"],
                    "trigger_values": {"account": account,
                                        "historical_automation_pct": round(pct_auto * 100, 1)},
                    "standard_reference": "ISA 240.A47",
                })
                break
    return flags
