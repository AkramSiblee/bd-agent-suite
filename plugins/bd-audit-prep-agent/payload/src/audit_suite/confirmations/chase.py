"""
Step 5 — Chase Cadence.

Drafts chase emails (Gmail DRAFTS only, via dispatch.create_draft_and_log)
for positive and legal requests still Outstanding past the cadence
interval, and flags those past the final interval for escalation.

CRITICAL RULE (docs/workflow-skill.md Section 5 and Section 7 Quality
Standards; CLAUDE.md Rule 2): AR Negative confirmations are NEVER
chased. Per ISA 505/AU-C 505, a non-reply to a negative confirmation is
the expected outcome, not evidence of anything, and is not queued for
follow-up. Every entry point in this module filters negative AR rows out
BEFORE any days-outstanding arithmetic runs — the tracker's
"Delivered — No Reply (Expected)" status is not relied on as the only
gate.

This step is stateless: chase_count is the number of reminder points
the request has passed as of the run date, and a draft is created only
for the reminder currently due. Re-running on the same as-of date
creates the same draft again, so run it once per chase cycle.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import config, rules, schemas
from .dispatch import DispatchError, create_draft_and_log
from .exception_schedule import ConsolidatedException
from .templates import DraftedLetter, _auditor_signoff, _render

CHASE_TEMPLATE_PATH = "chase/reminder.txt"
_CHASEABLE_TYPES = ("bank", "ar", "legal", "legal-bring-down")


@dataclass
class ChaseLogEntry:
    record_reference: str
    confirmation_type: str
    entity: str
    recipient_email: str
    sent_date: date | None
    chase_date: date
    business_days_outstanding: int
    tier: str  # "first" | "second" | "escalate"
    gmail_draft_id: str | None
    drive_file_id: str | None
    note: str = ""


@dataclass
class ChaseBatch:
    log: list[ChaseLogEntry] = field(default_factory=list)
    issues: list[ConsolidatedException] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    cadence: rules.Cadence = field(default_factory=rules.Cadence)
    letters: list = field(default_factory=list)   # the reminders drafted this run (written to Word by letters_doc)


# ---------------------------------------------------------------------------
# Eligibility and cadence
# ---------------------------------------------------------------------------


def _is_negative_ar(tracker_row, population_row, confirmation_type: str) -> bool:
    if confirmation_type != "ar":
        return False
    if population_row is not None and population_row.get("Confirmation Type") == schemas.AR_NEGATIVE_VALUE:
        return True
    return bool(getattr(tracker_row, "is_negative", False))


def is_chase_eligible(tracker_row, population_row, confirmation_type: str) -> bool:
    # Negative AR first — before anything else is looked at (CLAUDE.md Rule 2).
    if _is_negative_ar(tracker_row, population_row, confirmation_type):
        return False
    if confirmation_type not in _CHASEABLE_TYPES:
        return False
    return tracker_row.status == "Outstanding"


def due_chase_tier(days_outstanding: int, confirmation_type: str, cadence: rules.Cadence = rules.DEFAULT_CADENCE) -> str | None:
    if confirmation_type in ("legal", "legal-bring-down"):
        if days_outstanding >= cadence.legal_escalate:
            return "escalate"
        if days_outstanding >= cadence.legal_first:
            return "first"
        return None
    if days_outstanding >= cadence.bank_ar_escalate:
        return "escalate"
    if days_outstanding >= cadence.bank_ar_second:
        return "second"
    if days_outstanding >= cadence.bank_ar_first:
        return "first"
    return None


def reminders_sent_by(tier: str | None, confirmation_type: str) -> int:
    """Reminder emails a request has had once it reaches `tier`."""
    if tier is None:
        return 0
    if confirmation_type in ("legal", "legal-bring-down"):
        return 1
    return {"first": 1, "second": 2, "escalate": 2}[tier]


def business_days_between(start: date, end: date, country: str | None = None) -> int:
    """Business days after `start` up to and including `end` (0 if end <= start), skipping the
    engagement country's weekend. No holiday calendar — see dispatch.add_business_days."""
    if end <= start:
        return 0
    from audit_suite.core import calendars
    return calendars.business_days_between(start, end, country or calendars.engagement_country())


def _parse_cutoff(value) -> date | None:
    match = re.match(r"\s*(\d{4}-\d{2}-\d{2})", str(value or ""))
    return date.fromisoformat(match.group(1)) if match else None


_CADENCE_PART = re.compile(r"(1st|2nd|escalate)\s*:\s*(\d+)", re.IGNORECASE)


def parse_cadence(engagement: dict) -> tuple[rules.Cadence, list[str]]:
    """Engagement Setup cadence fields are free text ("1st: 10 / 2nd: 20 /
    Escalate: 30 — positive confirmations only"). Anything not parsed
    falls back to rules.py and is logged as an assumption."""
    cadence = rules.Cadence()
    assumptions = []
    bank_ar = {k.lower(): int(v) for k, v in _CADENCE_PART.findall(str(engagement.get("Chase Cadence — Bank/AR (business days)", "")))}
    legal = {k.lower(): int(v) for k, v in _CADENCE_PART.findall(str(engagement.get("Chase Cadence — Legal (business days)", "")))}
    for attr, source, key in (
        ("bank_ar_first", bank_ar, "1st"), ("bank_ar_second", bank_ar, "2nd"), ("bank_ar_escalate", bank_ar, "escalate"),
        ("legal_first", legal, "1st"), ("legal_escalate", legal, "escalate"),
    ):
        if key in source:
            setattr(cadence, attr, source[key])
        else:
            assumptions.append(f"Chase cadence '{attr}' not found in Engagement Setup — defaulted to "
                               f"{getattr(cadence, attr)} business days; team to confirm.")
    return cadence, assumptions


# ---------------------------------------------------------------------------
# Drafting
# ---------------------------------------------------------------------------

_TYPE_LABEL = {
    "bank": "Bank Confirmation Request",
    "ar": "Accounts Receivable Confirmation Request",
    "legal": "Letter of Audit Inquiry",
    "legal-bring-down": "Bring-Down Letter of Audit Inquiry",
}


def draft_chase_email(tracker_row, tier: str, *, engagement: dict, chase_date: date) -> DraftedLetter:
    number = reminders_sent_by(tier, tracker_row.confirmation_type)
    label = "second reminder" if number == 2 else "reminder"
    if tracker_row.confirmation_type == "bank":
        item = f"Account(s) {tracker_row.account_ref}"
    elif tracker_row.confirmation_type == "ar":
        item = f"Balance due to {tracker_row.entity} as of {engagement.get('Confirmation Date (AR)', '')}"
    else:
        item = f"Matter: {tracker_row.account_ref}"
    body = _render(CHASE_TEMPLATE_PATH, {
        "reminder_label": label.upper(),
        "chase_date": chase_date.isoformat(),
        "counterparty": tracker_row.counterparty,
        "subject_line": _TYPE_LABEL.get(tracker_row.confirmation_type, "Audit Confirmation Request"),
        "entity_name": tracker_row.entity,
        "sent_date": tracker_row.sent_date.isoformat() if tracker_row.sent_date else "(date of original request)",
        "client_name": engagement.get("Client Name", ""),
        "item_description": item,
        "auditor_signoff": _auditor_signoff(engagement),
    })
    return DraftedLetter(
        record_reference=f"{tracker_row.record_reference} ({label})",
        template_used=CHASE_TEMPLATE_PATH,
        body=body,
        recipient_email=tracker_row.recipient_email,
        confirmation_type=tracker_row.confirmation_type,
        source_row=tracker_row.source_row,
    )


def run_chase(
    tracking,
    engagement: dict,
    *,
    as_of: date,
    drive_folder_id: str,
    sender: str,
    dry_run: bool = True,
) -> ChaseBatch:
    cadence, assumptions = parse_cadence(engagement)
    batch = ChaseBatch(assumptions=assumptions, cadence=cadence)
    bring_down_cutoff = _parse_cutoff(engagement.get("Bring-Down Letter Cutoff"))

    for row in tracking.rows:
        # Rule 2: negative AR out first, before any days-outstanding math.
        if _is_negative_ar(row, None, row.confirmation_type):
            continue
        if not is_chase_eligible(row, None, row.confirmation_type) or row.sent_date is None:
            continue

        # A bring-down letter's cycle starts at the cutoff date, not when it was drafted.
        clock_start = row.sent_date
        if row.confirmation_type == "legal-bring-down" and bring_down_cutoff and bring_down_cutoff > clock_start:
            clock_start = bring_down_cutoff
        days = business_days_between(clock_start, as_of)
        row.days_outstanding = days
        tier = due_chase_tier(days, row.confirmation_type, cadence)
        row.chase_count = reminders_sent_by(tier, row.confirmation_type)
        row.chase_stage = tier or ""
        if tier is None:
            continue

        topic = "legal" if row.confirmation_type.startswith("legal") else "confirmation"
        if tier == "escalate":
            batch.issues.append(ConsolidatedException(
                tier=rules.TIER_2_GRADUATED,
                sheet=config.SHEET_LEGAL if topic == "legal" else (config.SHEET_BANK if row.confirmation_type == "bank" else config.SHEET_AR),
                reference=row.record_reference,
                description=(f"No response {days} business days after the request, past the final reminder point — "
                             "escalate to the engagement manager; candidate for alternative procedures."),
                source_step="chase", entity=row.entity, topic=topic))
            batch.log.append(ChaseLogEntry(row.record_reference, row.confirmation_type, row.entity, row.recipient_email,
                                           row.sent_date, as_of, days, tier, None, None, "Escalation flag — no email drafted"))
            continue

        if row.platform_managed:
            batch.log.append(ChaseLogEntry(row.record_reference, row.confirmation_type, row.entity, row.recipient_email,
                                           row.sent_date, as_of, days, tier, None, None,
                                           "Reminder handled by the e-confirmation platform — no email drafted"))
            continue

        letter = draft_chase_email(row, tier, engagement=engagement, chase_date=as_of)
        try:
            record = create_draft_and_log(letter, cadence_days=None, drive_folder_id=drive_folder_id, sender=sender,
                                          dispatch_date=as_of, dry_run=dry_run)
        except DispatchError as exc:
            batch.log.append(ChaseLogEntry(row.record_reference, row.confirmation_type, row.entity, row.recipient_email,
                                           row.sent_date, as_of, days, tier, None, None, f"Not drafted: {exc}"))
            continue
        row.last_chase_date = as_of
        batch.letters.append(letter)
        row.status_history.append((as_of, row.status, f"Chase drafted — {tier} reminder"))
        batch.log.append(ChaseLogEntry(row.record_reference, row.confirmation_type, row.entity, row.recipient_email,
                                       row.sent_date, as_of, days, tier, record.gmail_draft_id, record.drive_file_id))
    return batch


def summarize_chase(batch: ChaseBatch, *, as_of: date, dry_run: bool) -> str:
    lines = ["Confirmation Management Agent — Chase Summary (Step 5)", "=" * 54]
    lines.append(f"As of {as_of.isoformat()}" + (" — DRY RUN, no Gmail drafts created" if dry_run else ""))
    by_tier: dict[str, int] = {}
    for entry in batch.log:
        by_tier[entry.tier] = by_tier.get(entry.tier, 0) + 1
    lines.append(f"Chase actions: {len(batch.log)} " + ", ".join(f"{k}={v}" for k, v in sorted(by_tier.items())))
    lines.append("Negative AR confirmations are excluded before any days-outstanding calculation (never chased).")
    for a in batch.assumptions:
        lines.append(f"  Assumption: {a}")
    return "\n".join(lines)
