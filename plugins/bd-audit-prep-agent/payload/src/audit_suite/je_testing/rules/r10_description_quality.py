"""
R10 -- Description Quality. Skill Spec Section 6, R10.
Standard reference: ISA 230.

Recurring entries repeat their description by design (config
r10_excludes_entry_types) -- don't penalize a fixed monthly rent entry for
saying the same thing every month.
"""
from __future__ import annotations

import pandas as pd


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    generic_terms = [t.lower() for t in config["description_generic_terms"]]
    repeat_threshold = config["description_repeat_threshold"]
    excluded_types = set(config.get("r10_excludes_entry_types", []))

    eligible = je_headers[~je_headers["entry_type"].isin(excluded_types)]
    desc_counts = eligible["description"].fillna("").str.strip().str.lower().value_counts()

    flags = []
    for _, row in je_headers.iterrows():
        if row["entry_type"] in excluded_types:
            continue
        desc = str(row.get("description") or "").strip()
        desc_lower = desc.lower()
        reasons = []
        if desc == "":
            reasons.append("blank description")
        elif desc_lower in generic_terms:
            reasons.append(f"generic term ('{desc}')")
        if desc != "" and desc_counts.get(desc_lower, 0) > repeat_threshold:
            reasons.append(f"repeated verbatim {desc_counts[desc_lower]} times across population")

        if reasons:
            flags.append({
                "je_id": row["je_id"], "rule_id": "R10", "rule_name": "Description Quality",
                "weight": config["rule_weights"]["R10"],
                "trigger_values": {"description": desc, "reasons": reasons},
                "standard_reference": "ISA 230",
            })
    return flags
