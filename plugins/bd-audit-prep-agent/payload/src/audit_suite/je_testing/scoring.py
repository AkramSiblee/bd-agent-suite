"""
Stage 4 -- Composite Risk Scoring & Clustering. See Skill Spec Section 5.4
and Section 7, and IO Spec Section 7 for the output schema this produces.
"""
from __future__ import annotations

from collections import defaultdict

import pandas as pd

from audit_suite.je_testing.schemas import RuleFlag, ScoredJE


def aggregate_flags(raw_flags: list[dict]) -> dict[str, list[RuleFlag]]:
    by_je = defaultdict(list)
    for f in raw_flags:
        by_je[f["je_id"]].append(RuleFlag(
            je_id=f["je_id"], rule_id=f["rule_id"], rule_name=f["rule_name"],
            weight=f["weight"], trigger_values=f["trigger_values"],
            standard_reference=f["standard_reference"],
        ))
    return by_je


def compute_score(flags_for_je: list[RuleFlag], config: dict) -> int:
    score = sum(f.weight for f in flags_for_je)
    rule_ids = {f.rule_id for f in flags_for_je}
    if "R05" in rule_ids and len(rule_ids) > 1:
        score += config.get("r05_combined_bonus", 0)
    return score


def severity_band(score: int, config: dict, has_sod_hard_flag: bool) -> str:
    if has_sod_hard_flag:
        return "High"
    if score >= config["severity_high_score_floor"]:
        return "High"
    if score >= config["severity_medium_score_floor"]:
        return "Medium"
    return "Low"


def cluster_flagged(je_headers: pd.DataFrame, flagged_ids: set, config: dict) -> dict[str, tuple[str, str]]:
    """
    Simple clustering: group flagged entries sharing the same preparer AND
    the same ISO week, or the same debit/credit account pair. Returns
    {je_id: (cluster_id, reason)}. Extend with a real clustering algorithm
    (e.g. DBSCAN on a richer feature vector) if the simple grouping proves
    too coarse for a given engagement.
    """
    flagged = je_headers[je_headers["je_id"].isin(flagged_ids)].copy()
    if flagged.empty:
        return {}
    flagged["iso_week"] = flagged["posting_date"].apply(lambda d: f"{d.isocalendar()[0]}-W{d.isocalendar()[1]:02d}")

    clusters: dict[str, tuple[str, str]] = {}

    by_prep_week = flagged.groupby(["preparer_id", "iso_week"])
    for (preparer_id, week), group in by_prep_week:
        if len(group) >= 2:
            cluster_id = f"PREP-{preparer_id}-{week}"
            for je_id in group["je_id"]:
                clusters[je_id] = (cluster_id, "same preparer + same week")

    by_pair = flagged.groupby(["primary_debit_account", "primary_credit_account"])
    for (debit_acct, credit_acct), group in by_pair:
        if len(group) >= 3:
            cluster_id = f"PAIR-{debit_acct}-{credit_acct}"
            for je_id in group["je_id"]:
                if je_id not in clusters:
                    clusters[je_id] = (cluster_id, "same account pair, repeated")

    return clusters


def score_population(je_headers: pd.DataFrame, raw_flags: list[dict], config: dict) -> list[ScoredJE]:
    by_je = aggregate_flags(raw_flags)
    flagged_ids = set(by_je.keys())
    clusters = cluster_flagged(je_headers, flagged_ids, config)

    scored = []
    for je_id in je_headers["je_id"]:
        flags_for_je = by_je.get(je_id, [])
        if not flags_for_je:
            continue
        score = compute_score(flags_for_je, config)
        has_sod_hard_flag = any(
            f.rule_id == "R07" and not f.trigger_values.get("known_limitation", False)
            for f in flags_for_je
        )
        is_known_limitation = any(
            f.rule_id == "R07" and f.trigger_values.get("known_limitation", False)
            for f in flags_for_je
        )
        band = severity_band(score, config, has_sod_hard_flag)
        cluster_id, cluster_reason = clusters.get(je_id, (None, None))
        scored.append(ScoredJE(
            je_id=je_id, risk_score=score, severity_band=band, percentile_rank=0.0,
            cluster_id=cluster_id, cluster_reason=cluster_reason,
            selected_for_review=False, rules_triggered=flags_for_je,
            known_limitation=is_known_limitation,
        ))

    if scored:
        scores = sorted(s.risk_score for s in scored)
        n = len(scores)
        for s in scored:
            rank = sum(1 for x in scores if x <= s.risk_score) / n * 100
            s.percentile_rank = round(rank, 1)

        cutoff_pct = config["review_population_pct"]
        target_n = max(1, round(len(je_headers) * cutoff_pct))
        cutoff = min(target_n, len(scored))
        for s in sorted(scored, key=lambda x: -x.risk_score)[:cutoff]:
            s.selected_for_review = True

    return scored
