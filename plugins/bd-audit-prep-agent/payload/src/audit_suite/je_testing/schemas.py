"""
Dataclasses matching the schemas defined in docs/IO-Spec.md.

Keep these in lockstep with the spec: a field added/removed/retyped here
without a matching IO Spec Section 11 version note is a breaking change by
definition, whether or not anyone notices immediately.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time
from typing import Optional


# ---- IO Spec Section 4: Normalized JE Record (one row per GL line) ----
@dataclass
class NormalizedJELine:
    je_id: str
    line_id: str
    entity_id: Optional[str]
    posting_date: date
    posting_time: Optional[time]
    time_data_available: bool
    preparer_id: str
    approver_id: Optional[str]
    account_code: str
    debit_amount: float
    credit_amount: float
    amount: float  # signed: debit positive, credit negative
    currency: str
    description: Optional[str]
    entry_type: str  # manual | system | recurring | intercompany
    source_module: Optional[str]
    period: str
    validation_flags: list = field(default_factory=list)


# ---- IO Spec Section 10.1: Data Validation Error ----
@dataclass
class ValidationIssue:
    error_code: str
    severity: str  # "blocking" | "warning"
    je_id: Optional[str]
    message: str
    field: Optional[str] = None


# ---- IO Spec Section 6: Rule Evaluation (per triggered rule, per JE) ----
@dataclass
class RuleFlag:
    je_id: str
    rule_id: str
    rule_name: str
    weight: int
    trigger_values: dict
    standard_reference: str


# ---- IO Spec Section 7: Scored JE Record (one row per je_id) ----
@dataclass
class ScoredJE:
    je_id: str
    risk_score: int
    severity_band: str  # High | Medium | Low
    percentile_rank: float
    cluster_id: Optional[str]
    cluster_reason: Optional[str]
    selected_for_review: bool
    rules_triggered: list  # list[RuleFlag]
    known_limitation: bool = False  # True if entity is in known_sod_limitation_entities etc.


# ---- IO Spec Section 8: LLM Narrative output (per flagged entry) ----
@dataclass
class NarratedJE:
    je_id: str
    narrative: str
    recommended_next_step: str
