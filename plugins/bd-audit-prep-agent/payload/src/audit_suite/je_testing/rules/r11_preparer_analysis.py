"""
R11 -- Preparer Concentration (a) / Outside Normal Role (b).
Skill Spec Section 6, R11. Standard reference: ISA 240.A47.

TODO (see README "Known Limitations"): R11(a)'s z-score baseline is
computed against the same loaded population's own preparer volumes. A
real engagement should compare against each preparer's own trailing
history, not just their peers within this one file.

R11(b) requires a roster match. A preparer_id with no roster entry (E008,
flagged in validation.py) is skipped here, not silently passed or failed --
the caller should already have surfaced the data-quality note.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def evaluate_r11a(je_headers: pd.DataFrame, config: dict) -> list[dict]:
    z_threshold = config["preparer_zscore_threshold"]
    by_preparer = je_headers.groupby("preparer_id").agg(
        volume=("je_id", "count"), value=("amount", lambda s: s.abs().sum()))
    if len(by_preparer) < 3:
        return []
    for col in ("volume", "value"):
        mean, std = by_preparer[col].mean(), by_preparer[col].std()
        by_preparer[f"{col}_z"] = 0.0 if std == 0 else (by_preparer[col] - mean) / std

    flags = []
    outliers = by_preparer[(by_preparer["volume_z"].abs() > z_threshold) |
                            (by_preparer["value_z"].abs() > z_threshold)]
    for preparer_id in outliers.index:
        for _, row in je_headers[je_headers["preparer_id"] == preparer_id].iterrows():
            flags.append({
                "je_id": row["je_id"], "rule_id": "R11",
                "rule_name": "Preparer Concentration (statistical outlier)",
                "weight": config["rule_weights"]["R11"],
                "trigger_values": {
                    "preparer_id": preparer_id,
                    "volume_z": round(float(outliers.loc[preparer_id, "volume_z"]), 2),
                    "value_z": round(float(outliers.loc[preparer_id, "value_z"]), 2),
                },
                "standard_reference": "ISA 240.A47",
            })
    return flags


def evaluate_r11b(je_headers: pd.DataFrame, config: dict, roster: pd.DataFrame) -> list[dict]:
    if roster is None or roster.empty or "Normally_Posts_JEs" not in roster.columns:
        return []
    outside_role = set(
        roster.loc[roster["Normally_Posts_JEs"].astype(str).str.upper() == "N", "Preparer_ID"].astype(str)
    )
    known_preparers = set(roster["Preparer_ID"].astype(str))

    flags = []
    for _, row in je_headers.iterrows():
        preparer_id = str(row.get("preparer_id"))
        if preparer_id not in known_preparers:
            continue  # E008 -- already disclosed in validation.py, not evaluable here
        if preparer_id in outside_role:
            flags.append({
                "je_id": row["je_id"], "rule_id": "R11",
                "rule_name": "Preparer Outside Normal Role",
                "weight": config["rule_weights"]["R11"],
                "trigger_values": {"preparer_id": preparer_id},
                "standard_reference": "ISA 240.A47",
            })
    return flags


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    roster = context["reference_tables"].get("preparer_roster_sheet", pd.DataFrame())
    return evaluate_r11a(je_headers, config) + evaluate_r11b(je_headers, config, roster)
