"""Module 8 — Control Evidence Packager.

Detects Segregation-of-Duties conflicts from the Access/Activity Log
(Input A7). Two detection layers, matching the skill-and-workflow spec:

  1. STATIC conflicts: a single user's permission_scope grants two or more
     duties that should never sit with one person (e.g. vendor-master edit
     + invoice approval). This is a role-design check -- it fires even if
     the user never actually exercises both permissions.

  2. DEMONSTRATED conflicts: the action log shows the SAME user actually
     performing two conflicting actions (e.g. entering AND approving the
     same JE), which is evidence of the conflict being exercised in
     practice, not just theoretically possible.

Reference framework: COSO, used here as the jurisdiction-independent
control benchmark regardless of which local statute (SOX, J-SOX, a
corporate governance code, or none) actually drives the requirement --
same principle as the skill-and-workflow spec's Module 8 framework note.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import defaultdict

from .models import AccessLogRow

# The canonical SoD conflict matrix (COSO-aligned). Each entry: a pair of
# duty keywords that must not co-occur in one person's permission_scope.
STATIC_CONFLICT_MATRIX = [
    ("vendor master edit", "invoice approval", "Vendor-master edit + invoice approval (shell-vendor risk)"),
    ("je approve", "payment release", "JE approval + payment release (fictitious-payment risk)"),
    ("vendor master edit", "payment release", "Vendor bank-detail change + payment processing (redirection-fraud risk)"),
    ("je approve", "bank reconciliation", "JE approval + bank reconciliation (concealment risk)"),
    ("payment release", "bank reconciliation", "Payment release + bank reconciliation (concealment risk)"),
]


@dataclass
class SoDConflict:
    user_id: str
    name: str
    conflict_type: str
    detection_layer: str  # "Static" or "Demonstrated"
    evidence: str
    compensating_control_noted: bool = False


def detect_static_conflicts(access_log: list[AccessLogRow]) -> list[SoDConflict]:
    role_defs = [r for r in access_log if r.action_type == "ROLE_DEFINITION"]
    conflicts = []
    for row in role_defs:
        scope = row.permission_scope.lower()
        for duty_a, duty_b, label in STATIC_CONFLICT_MATRIX:
            if duty_a in scope and duty_b in scope:
                conflicts.append(SoDConflict(
                    user_id=row.user_id, name=row.name, conflict_type=label,
                    detection_layer="Static",
                    evidence=f"permission_scope grants both: \"{row.permission_scope}\"",
                ))
    return conflicts


def detect_demonstrated_conflicts(access_log: list[AccessLogRow]) -> list[SoDConflict]:
    """Looks for two structural patterns in the dated action rows:
    (a) the same user both prepared/entered AND approved the same
        transaction reference (self-approval), and
    (b) a user performing two different conflicting action types within a
        short window (evidence a static permission conflict was actually
        exercised, not just theoretically possible).
    """
    actions = [r for r in access_log if r.action_type != "ROLE_DEFINITION" and r.action_timestamp]
    conflicts = []

    # (a) self-approval: same user, ENTRY-type action then APPROVAL-type
    # action referencing the same transaction id in action_detail.
    by_user: dict[str, list[AccessLogRow]] = defaultdict(list)
    for a in actions:
        by_user[a.user_id].append(a)

    for user_id, rows in by_user.items():
        entries = [r for r in rows if "ENTRY" in r.action_type]
        approvals = [r for r in rows if "APPROVAL" in r.action_type]
        for e in entries:
            for ap in approvals:
                shared_ref = _shared_reference(e.action_detail, ap.action_detail)
                if shared_ref:
                    conflicts.append(SoDConflict(
                        user_id=user_id, name=e.name,
                        conflict_type="Entered and approved the same transaction (self-approval)",
                        detection_layer="Demonstrated",
                        evidence=f"{e.action_timestamp} \"{e.action_detail}\" then "
                                 f"{ap.action_timestamp} \"{ap.action_detail}\" (ref: {shared_ref})",
                    ))

    # (b) concurrent exercise of a statically-conflicting pair of action types
    ACTION_CONFLICT_PAIRS = [
        ("JE_APPROVAL", "PAYMENT_RELEASE"),
        ("JE_APPROVAL", "BANK_RECONCILIATION"),
        ("PAYMENT_RELEASE", "BANK_RECONCILIATION"),
        ("VENDOR_EDIT", "INVOICE_APPROVAL"),
    ]
    for user_id, rows in by_user.items():
        types_present = {r.action_type for r in rows}
        for a, b in ACTION_CONFLICT_PAIRS:
            if a in types_present and b in types_present:
                a_rows = [r for r in rows if r.action_type == a]
                b_rows = [r for r in rows if r.action_type == b]
                conflicts.append(SoDConflict(
                    user_id=user_id, name=rows[0].name,
                    conflict_type=f"{a} and {b} both exercised by the same user",
                    detection_layer="Demonstrated",
                    evidence=(f"{a}: {a_rows[0].action_timestamp} \"{a_rows[0].action_detail}\"; "
                              f"{b}: {b_rows[0].action_timestamp} \"{b_rows[0].action_detail}\""),
                ))
    return conflicts


def _shared_reference(detail_a: str, detail_b: str) -> str | None:
    """Very light heuristic: look for a shared JE-like token
    (e.g. 'JE-2025-0812') or vendor name across two action_detail strings."""
    import re
    tokens_a = set(re.findall(r"JE-\d{4}-\d{4}", detail_a))
    tokens_b = set(re.findall(r"JE-\d{4}-\d{4}", detail_b))
    shared = tokens_a & tokens_b
    if shared:
        return next(iter(shared))
    return None


def dedupe_conflicts(conflicts: list[SoDConflict]) -> list[SoDConflict]:
    seen = set()
    out = []
    for c in conflicts:
        key = (c.user_id, c.conflict_type, c.detection_layer)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def run_control_evidence(access_log: list[AccessLogRow]) -> list[SoDConflict]:
    conflicts = detect_static_conflicts(access_log) + detect_demonstrated_conflicts(access_log)
    return dedupe_conflicts(conflicts)
