"""
R03 -- Round-Dollar Entries. Skill Spec Section 6, R03.
Standard reference: ISA 240.A47.
"""
from __future__ import annotations

import pandas as pd

from audit_suite.je_testing.rules._shared import routine_intercompany_accounts, touches


def _trailing_zero_count(amount: float) -> int:
    s = str(int(round(abs(amount))))
    return len(s) - len(s.rstrip("0"))


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    floor = config["round_dollar_floor"]
    zero_count_req = config["round_dollar_zero_count"]
    materiality = config.get("performance_materiality")
    materiality_pct = config.get("materiality_linkage_pct", 0)

    intercompany = routine_intercompany_accounts(context, "R03")
    flags = []
    for _, row in je_headers.iterrows():
        if touches(row, intercompany):
            continue
        amount = abs(row["amount"])
        zeros = _trailing_zero_count(amount)
        materiality_trigger = (
            materiality is not None and amount >= materiality_pct * materiality
        )
        if (amount >= floor and zeros >= zero_count_req) or (materiality_trigger and zeros >= zero_count_req):
            flags.append({
                "je_id": row["je_id"], "rule_id": "R03", "rule_name": "Round-Dollar Entry",
                "weight": config["rule_weights"]["R03"],
                "trigger_values": {"amount": amount, "trailing_zero_count": zeros},
                "standard_reference": "ISA 240.A47",
            })
    return flags
