"""
R13 -- Related-Party / Intercompany Entry. Skill Spec Section 6, R13.
Standard reference: ISA 550.A42 / AU-C 550; ISA 240.A47 (entries with related parties).

Ported from the audit-prep module's Rule 6 when JE testing was consolidated
into this engine. The audit-prep version hard-coded the sample engagement's
account numbers; here every trigger is configuration:

- related_party_accounts:  account codes that carry intercompany/related-party balances
- related_party_names:     named related parties (from the engagement's related-party list),
                           matched against the counterparty field and the description
- related_party_keywords:  description phrases such as "intercompany"

An entry flagged here is a population to understand (is it at arm's length,
authorised, disclosed?), never a conclusion that it is improper.
"""
from __future__ import annotations

import pandas as pd

from audit_suite.je_testing.rules._shared import text_or_blank


def _norm(values) -> list[str]:
    return [str(v).strip().lower() for v in (values or []) if str(v).strip()]


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    accounts = {str(a).strip() for a in (config.get("related_party_accounts") or []) if str(a).strip()}
    names = _norm(config.get("related_party_names"))
    keywords = _norm(config.get("related_party_keywords"))
    if not (accounts or names or keywords):
        context.setdefault("data_completeness_notes", []).append(
            "R13 (related-party/intercompany) NOT PERFORMED: no related_party_accounts, "
            "related_party_names or related_party_keywords configured.")
        return []

    flags = []
    for _, row in je_headers.iterrows():
        reasons = []
        hit_accounts = sorted(accounts.intersection(row.get("account_codes") or []))
        if hit_accounts:
            reasons.append(f"posted to related-party/intercompany account(s) {', '.join(hit_accounts)}")
        desc = text_or_blank(row.get("description")).lower()
        counterparty = text_or_blank(row.get("counterparty")).lower()
        hit_names = [n for n in names if n in counterparty or n in desc]
        if hit_names:
            reasons.append(f"counterparty/description names related party: {', '.join(hit_names)}")
        hit_kw = [k for k in keywords if k in desc]
        if hit_kw:
            reasons.append(f"description references {', '.join(repr(k) for k in hit_kw)}")
        if reasons:
            flags.append({
                "je_id": row["je_id"], "rule_id": "R13", "rule_name": "Related-Party / Intercompany Entry",
                "weight": config["rule_weights"]["R13"],
                "trigger_values": {"reasons": reasons, "amount": abs(row["amount"])},
                "standard_reference": "ISA 550.A42 / ISA 240.A47",
            })
    return flags
