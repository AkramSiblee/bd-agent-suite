"""
R09 -- Reversal Pattern. Skill Spec Section 6, R09.
Standard reference: ISA 240.A47.

Expect a high false-positive rate on this rule alone -- correcting entries
are common. It's most useful combined with other flags (see scoring.py's
clustering step, which groups entries by preparer+week).
"""
from __future__ import annotations

from datetime import timedelta

import pandas as pd


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    window_days = config["reversal_window_days"]

    flags = []
    by_entity = je_headers.groupby("entity_id") if "entity_id" in je_headers.columns else [(None, je_headers)]
    for entity_id, group in by_entity:
        group = group.sort_values("posting_date")
        records = group.to_dict("records")
        used = set()
        for i, rec_a in enumerate(records):
            if rec_a["je_id"] in used:
                continue
            for rec_b in records[i + 1:]:
                if rec_b["je_id"] in used:
                    continue
                days_apart = (rec_b["posting_date"] - rec_a["posting_date"]).days
                if days_apart > window_days:
                    break
                same_amount = abs(abs(rec_a["amount"]) - abs(rec_b["amount"])) < 0.01
                opposite_accounts = (rec_a["primary_debit_account"] == rec_b["primary_credit_account"]
                                     and rec_a["primary_credit_account"] == rec_b["primary_debit_account"])
                if same_amount and opposite_accounts and days_apart >= 0:
                    for rec, role in [(rec_a, "original"), (rec_b, "reversal")]:
                        flags.append({
                            "je_id": rec["je_id"], "rule_id": "R09",
                            "rule_name": "Reversal Pattern",
                            "weight": config["rule_weights"]["R09"],
                            "trigger_values": {
                                "role": role, "amount": abs(rec["amount"]),
                                "days_apart": days_apart,
                                "paired_je_id": rec_b["je_id"] if role == "original" else rec_a["je_id"],
                            },
                            "standard_reference": "ISA 240.A47",
                        })
                    used.add(rec_a["je_id"])
                    used.add(rec_b["je_id"])
                    break
    return flags
