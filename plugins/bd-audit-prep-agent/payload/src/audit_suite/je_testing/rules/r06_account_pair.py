"""
R06 -- Unusual/Novel Account Pair. Skill Spec Section 6, R06.
Standard reference: ISA 240.A47.

TODO (see README "Known Limitations"): this builds its pair-frequency
baseline from the SAME loaded population rather than a persisted
trailing-12-month history. Fine for testing against the validation file;
wire to a real historical store before production use.

Honors the acquisition grace period from Skill Spec Section 9: an entity
acquired/onboarded within `new_entity_grace_period_months` of the run date
is exempt from R06, because its pairings are new to the population purely
because the entity is new -- not because the pairing is suspicious. See the
Apex scenario in the QA answer key (tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx).
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from audit_suite.je_testing.rules._shared import entities_in_grace_period as _entities_in_grace_period
from audit_suite.je_testing.rules._shared import routine_intercompany_accounts, touches


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    min_occurrences = config["account_pair_min_occurrences"]
    grace_months = config["new_entity_grace_period_months"]
    entities_df = context["reference_tables"].get("entity_structure_sheet", pd.DataFrame())
    run_date = context.get("run_date", date.today())

    graced_entities = _entities_in_grace_period(entities_df, run_date, grace_months)

    pairs = je_headers.groupby(["primary_debit_account", "primary_credit_account"]).size()
    intercompany = routine_intercompany_accounts(context, "R06")

    flags = []
    for _, row in je_headers.iterrows():
        entity_id = row.get("entity_id")
        if entity_id in graced_entities or touches(row, intercompany):
            continue
        pair_key = (row["primary_debit_account"], row["primary_credit_account"])
        if any(pd.isna(k) or str(k).strip() in ("", "nan") for k in pair_key):
            continue  # single-sided entry (no contra leg in the extract): nothing to pair -- disclosed via E002
        count = pairs.get(pair_key, 0)
        if count < min_occurrences:
            flags.append({
                "je_id": row["je_id"], "rule_id": "R06", "rule_name": "Unusual Account Pair",
                "weight": config["rule_weights"]["R06"],
                "trigger_values": {"debit_account": pair_key[0], "credit_account": pair_key[1],
                                    "occurrences_in_population": int(count)},
                "standard_reference": "ISA 240.A47",
            })
    return flags
