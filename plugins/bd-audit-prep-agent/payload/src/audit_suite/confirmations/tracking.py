"""
Step 4 — Response Tracking, Matching & Fraud-Indicator Screening.

Builds one tracker row per request (from Steps 2-3), then ingests
responses — the e-confirmation platform export (intake's optional tab)
and the team-maintained Response Log (io-spec.md 1.9) — and matches each
to its tracker row.

Status vocabulary (io-spec.md Section 9) — use these exact labels, the
workpaper/presentation layer keys off them (constants below):
  - "Outstanding"                              (positive/legal, no reply yet)
  - "Received — Clean"                          (matched, domain-verified, no variance)
  - "Received — Exception"                      (matched, variance beyond tolerance / legal limited reply)
  - "Received — Pending Review"                 (platform reports a response; no confirmed balance keyed yet)
  - "Delivered — No Reply (Expected)"           (NEGATIVE confirmations only — never "Outstanding")
  - "Received — Disagreement" (negative only)   (a negative confirmation reply reporting a difference)
  - "Suspense — Unmatched"                      (cannot be matched, or held after a Tier 0 check)
  - "Pending Component Response"                (intercompany internal request)
  - "Not Sent — Blocked"                        (Tier 0/1 gate at drafting, or no recipient on file)

Rules carried over from the spec:
  - A response whose sender domain differs from the domain the request
    was sent to is Tier 0 and held in Suspense — never auto-promoted to
    "Received — Clean", however well the stated balance matches.
  - Unmatched or ambiguous responses go to Suspense, never force-matched.
  - For AR Negative confirmations a reply is a disagreement report, not
    a routine "received" — routed to "Received — Disagreement".
  - Platform-native status codes are mapped, never shown in the tracker.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from . import config, rules, schemas
from .exception_schedule import ConsolidatedException
from .matching import extract_domain

OUTSTANDING = "Outstanding"
RECEIVED_CLEAN = "Received — Clean"
RECEIVED_EXCEPTION = "Received — Exception"
RECEIVED_PENDING = "Received — Pending Review"
NEGATIVE_NO_REPLY = "Delivered — No Reply (Expected)"
NEGATIVE_DISAGREEMENT = "Received — Disagreement"
SUSPENSE = "Suspense — Unmatched"
PENDING_COMPONENT = "Pending Component Response"
NOT_SENT = "Not Sent — Blocked"

SHEET_RESPONSE_LOG = "Response Log"

# Native e-confirmation codes -> internal vocabulary. Anything not listed
# is surfaced as a Tier 2 flag rather than guessed at.
ECONFIRM_STATUS_MAP = {
    "RESP-RECV": RECEIVED_PENDING,
    "PEND-BANK": OUTSTANDING,
    "PEND-CLIENT": OUTSTANDING,
    "SENT": OUTSTANDING,
}


@dataclass
class TrackerRow:
    record_reference: str
    confirmation_type: str  # "bank" | "ar" | "legal" | "legal-bring-down" | "intercompany"
    status: str
    response_artifact_id: str | None = None
    chase_count: int = 0
    source_row: int | None = None
    entity: str = ""
    counterparty: str = ""
    account_ref: str = ""  # bank account no. / customer name / matter — the GL extract key
    currency: str = ""
    balance: float | None = None  # amount in the request (population), local currency
    sub_type: str = ""  # bank form type / AR confirmation type / legal assertion
    is_negative: bool = False
    template_used: str = ""
    recipient_email: str = ""
    sent_date: date | None = None
    due_date: date | None = None
    gmail_draft_id: str | None = None
    drive_file_id: str | None = None
    # Response fields
    response_received_date: date | None = None
    response_channel: str = ""
    sender_email: str = ""
    confirmed_balance: float | None = None
    legal_response_type: str = ""
    # Chase fields (chase.py)
    days_outstanding: int | None = None
    chase_stage: str = ""
    last_chase_date: date | None = None
    platform_managed: bool = False  # e-confirmation platform sends its own reminders
    notes: list[str] = field(default_factory=list)
    status_history: list[tuple[date, str, str]] = field(default_factory=list)

    def set_status(self, status: str, on: date, note: str = "") -> None:
        """Every status change is kept with its date (io-spec.md Section 8:
        no overwriting prior status without a visible history)."""
        if status != self.status or not self.status_history:
            self.status_history.append((on, status, note))
        self.status = status

    @property
    def key(self) -> tuple[str, int | None, str]:
        return (self.confirmation_type, self.source_row, self.record_reference)


@dataclass
class TrackingResult:
    rows: list[TrackerRow] = field(default_factory=list)
    suspense: list[dict] = field(default_factory=list)  # unmatched responses, verbatim
    issues: list[ConsolidatedException] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _to_number(value) -> float | None:
    text = _clean(value).replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _to_date(value) -> date | None:
    text = _clean(value)
    if not text:
        return None
    try:
        return pd.to_datetime(text).date()
    except (ValueError, TypeError):
        return None


def _issue(tier, sheet, reference, description, *, entity="", topic="confirmation") -> ConsolidatedException:
    return ConsolidatedException(
        tier=tier, sheet=sheet, reference=reference, description=description,
        source_step="tracking", entity=entity, topic=topic,
    )


# ---------------------------------------------------------------------------
# Tracker construction
# ---------------------------------------------------------------------------


def _population_details(intake_result, confirmation_type: str, source_row: int | None) -> dict:
    if source_row is None:
        return {}
    if confirmation_type == "bank":
        row = intake_result.bank.loc[source_row]
        return dict(
            entity=_clean(row.get("Entity/Component Name")),
            counterparty=_clean(row.get("Bank Name")),
            account_ref=_clean(row.get("Account Number(s)")),
            currency=_clean(row.get("Local Currency")),
            balance=_to_number(row.get("GL Balance (Local Currency)")),
            sub_type=_clean(row.get("Confirmation Form Type")),
        )
    if confirmation_type == "ar":
        row = intake_result.ar.loc[source_row]
        ar_type = _clean(row.get("Confirmation Type"))
        return dict(
            entity=_clean(row.get("Entity/Component Name")),
            counterparty=_clean(row.get("Customer Name")),
            account_ref=_clean(row.get("Customer Name")),
            currency=_clean(row.get("Local Currency")),
            balance=_to_number(row.get("GL/Subledger Balance (Local Currency)")),
            sub_type=ar_type,
            is_negative=(ar_type == schemas.AR_NEGATIVE_VALUE),
        )
    if confirmation_type in ("legal", "legal-bring-down"):
        row = intake_result.legal.loc[source_row]
        return dict(
            entity=_clean(row.get("Entity/Component Name")),
            counterparty=_clean(row.get("Law Firm Name")),
            account_ref=_clean(row.get("Matter Description")),
            currency=_clean(row.get("Local Currency")),
            balance=_to_number(row.get("Estimated Exposure (Local Currency)")),
            sub_type=_clean(row.get("Asserted / Unasserted / N-A")),
        )
    if confirmation_type == "intercompany":
        row = intake_result.intercompany.loc[source_row]
        return dict(
            entity=_clean(row.get("Component A")),
            counterparty=_clean(row.get("Component B")),
            account_ref=_clean(row.get("Nature of Balance")),
            sub_type="Internal data request",
        )
    return {}


_SHEET_TO_TYPE = {
    config.SHEET_BANK: "bank",
    config.SHEET_AR: "ar",
    config.SHEET_LEGAL: "legal",
    config.SHEET_INTERCOMPANY: "intercompany",
}


def _find_population_row(intake_result, confirmation_type: str, reference: str, taken: set) -> int | None:
    """Locate a blocked record's population row from its reference string
    (drafting.blocked carries no row index). Skips rows already used so
    two same-named records map to two different rows."""
    frames = {
        "bank": (intake_result.bank, lambda r: f"{r.get('Bank Name', '')} / {r.get('Account Number(s)', '')}"),
        "ar": (intake_result.ar, lambda r: str(r.get("Customer Name", ""))),
        "legal": (intake_result.legal, lambda r: f"{r.get('Law Firm Name', '')} / {r.get('Matter Description', '')}"),
        "intercompany": (intake_result.intercompany, lambda r: f"{r.get('Component A', '')} / {r.get('Component B', '')}"),
    }
    df, ref_of = frames[confirmation_type]
    for idx, row in df.iterrows():
        if (confirmation_type, int(idx)) in taken:
            continue
        if ref_of(row) == reference:
            return int(idx)
    return None


def build_tracker(intake_result, drafting_batch, dispatch_batch, *, as_of: date | None = None) -> TrackingResult:
    """One row per request: dispatched drafts, drafts that failed dispatch
    (no recipient), and records drafting refused (Tier 0/1). Nothing in
    the population is left off the tracker."""
    as_of = as_of or date.today()
    result = TrackingResult()
    dispatched = {(d.confirmation_type, d.source_row, d.record_reference): d for d in dispatch_batch.dispatched}
    dispatch_errors = dict(dispatch_batch.errors)
    taken: set[tuple[str, int]] = set()

    for letter in drafting_batch.drafted:
        details = _population_details(intake_result, letter.confirmation_type, letter.source_row)
        row = TrackerRow(
            record_reference=letter.record_reference,
            confirmation_type=letter.confirmation_type,
            status=NOT_SENT,
            source_row=letter.source_row,
            template_used=letter.template_used,
            recipient_email=letter.recipient_email,
            **details,
        )
        if letter.source_row is not None:
            taken.add((letter.confirmation_type if letter.confirmation_type != "legal-bring-down" else "legal", letter.source_row))
        record = dispatched.get((letter.confirmation_type, letter.source_row, letter.record_reference))
        if record is not None:
            row.sent_date = record.sent_date
            row.due_date = record.due_date
            row.gmail_draft_id = record.gmail_draft_id
            row.drive_file_id = record.drive_file_id
            row.set_status(record.status, record.sent_date, "Draft created (dispatch logged)")
        else:
            reason = dispatch_errors.get(letter.record_reference, "Not dispatched")
            row.notes.append(reason)
            row.set_status(NOT_SENT, as_of, "No recipient on file — not dispatched")
            sheet = {v: k for k, v in _SHEET_TO_TYPE.items()}.get(letter.confirmation_type, config.SHEET_LEGAL)
            result.issues.append(_issue(
                rules.TIER_1_STRUCTURAL, sheet, letter.record_reference,
                "No recipient email on file — request drafted but not dispatched. Supply the contact to release it.",
                entity=row.entity, topic="group" if letter.confirmation_type == "intercompany" else "confirmation"))
        result.rows.append(row)

    for sheet, reference, reason in drafting_batch.blocked:
        confirmation_type = _SHEET_TO_TYPE.get(sheet, "")
        source_row = _find_population_row(intake_result, confirmation_type, reference, taken) if confirmation_type else None
        if source_row is not None:
            taken.add((confirmation_type, source_row))
        row = TrackerRow(
            record_reference=reference,
            confirmation_type=confirmation_type,
            status=NOT_SENT,
            source_row=source_row,
            **_population_details(intake_result, confirmation_type, source_row),
        )
        row.notes.append(reason)
        row.set_status(NOT_SENT, as_of, "Drafting refused — unresolved Tier 0/1 issue")
        result.rows.append(row)

    return result


# ---------------------------------------------------------------------------
# E-confirmation platform export
# ---------------------------------------------------------------------------


@dataclass
class PlatformStatus:
    account_ref: str
    status: str | None  # internal vocabulary, None if the native code is unrecognized
    native_code: str
    received_date: date | None
    file_url: str


def normalize_econfirmation_export(raw_rows: list[dict]) -> list[PlatformStatus]:
    """Map native platform rows to the internal vocabulary. The native
    code is kept only for the Changelog/notes — never shown as a status."""
    out = []
    for raw in raw_rows:
        code = _clean(raw.get("Status_Code")).upper()
        out.append(
            PlatformStatus(
                account_ref=_clean(raw.get("Account_Ref")),
                status=ECONFIRM_STATUS_MAP.get(code),
                native_code=code,
                received_date=_to_date(raw.get("Response_Received_Date")),
                file_url=_clean(raw.get("Response_File_URL")),
            )
        )
    return out


def apply_econfirmation_export(tracking: TrackingResult, econfirm_df: pd.DataFrame) -> None:
    if econfirm_df is None or econfirm_df.empty:
        return
    bank_rows = {r.account_ref: r for r in tracking.rows if r.confirmation_type == "bank"}
    for status in normalize_econfirmation_export(econfirm_df.to_dict("records")):
        row = bank_rows.get(status.account_ref)
        if row is None:
            tracking.suspense.append({"Source": "E-confirmation platform", "Reference": status.account_ref,
                                      "Reason": "Platform record does not match any bank request on the tracker"})
            tracking.issues.append(_issue(rules.TIER_2_GRADUATED, config.SHEET_ECONFIRM, status.account_ref,
                                          "Platform record could not be matched to a tracker row — held in Suspense."))
            continue
        if status.status is None:
            tracking.issues.append(_issue(
                rules.TIER_2_GRADUATED, config.SHEET_ECONFIRM, status.account_ref,
                f"Unrecognized platform status code '{status.native_code}' — team to classify; not mapped automatically.",
                entity=row.entity))
            continue
        if status.status == RECEIVED_PENDING and row.status == OUTSTANDING:
            row.response_channel = "Platform"
            row.response_received_date = status.received_date
            row.response_artifact_id = status.file_url or row.response_artifact_id
            row.set_status(RECEIVED_PENDING, status.received_date or date.today(),
                           "Platform reports response received — awaiting confirmed balance in Response Log")
        elif status.status == OUTSTANDING:
            row.platform_managed = True
            row.notes.append(f"Platform: still awaiting bank response ({status.native_code}); platform sends reminders")


# ---------------------------------------------------------------------------
# Response Log
# ---------------------------------------------------------------------------


def load_response_log(path: Path | str) -> pd.DataFrame:
    """Read the team's Response Log (csv or xlsx, header in row 1).
    keep_default_na=False for the same reason as intake.py (CLAUDE.md
    Rule 9) — "N/A" can be legitimate data."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, keep_default_na=False, na_values=[], dtype=str, encoding="utf-8")
    else:
        df = pd.read_excel(path, header=config.RESPONSE_LOG_HEADER_ROW, keep_default_na=False, na_values=[], dtype=str)
    missing = [c for c in schemas.RESPONSE_LOG_REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Response Log is missing required column(s): {', '.join(missing)} (io-spec.md 1.9)")
    for col in schemas.RESPONSE_LOG_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df


@dataclass
class IngestOutcome:
    row: TrackerRow | None
    issues: list[ConsolidatedException] = field(default_factory=list)
    suspense_reason: str = ""


def ingest_response(raw_response: dict, tracker_rows: list[TrackerRow]) -> IngestOutcome:
    """Match one Response Log row to its tracker row, screen the sender,
    and set the provisional status. Bank/AR balance responses stay at
    "Received — Pending Review" here; finalize_statuses() promotes them
    to Clean / Exception once reconciliation has compared the balance."""
    reference = _clean(raw_response.get("Record Reference"))
    currency = _clean(raw_response.get("Currency")).upper()
    received = _to_date(raw_response.get("Response Received Date")) or date.today()
    channel = _clean(raw_response.get("Response Channel")).title()
    sender = _clean(raw_response.get("Sender Email"))

    candidates = [r for r in tracker_rows if r.record_reference.casefold() == reference.casefold() and r.confirmation_type != "legal-bring-down"]
    if len(candidates) > 1 and currency:
        candidates = [r for r in candidates if r.currency.upper() == currency]
    if not candidates:
        # A reply nobody asked for can be the first sign of an account or balance missing from the population and the
        # GL (ISA 505 / ISA 240) — it is escalated, not parked.
        reason = "No request on the tracker matches this reference"
        return IngestOutcome(None, [_issue(rules.TIER_0_ESCALATE, SHEET_RESPONSE_LOG, reference or "(blank)",
                                           f"Response held in Suspense: {reason} — possible account or balance not in "
                                           "the confirmation population or the GL. Escalate to senior/manager; verify "
                                           "the sender and whether the item is recorded. Not force-matched.")], reason)
    if len(candidates) != 1:
        reason = "Reference matches more than one request — add Currency to disambiguate"
        return IngestOutcome(None, [_issue(rules.TIER_2_GRADUATED, SHEET_RESPONSE_LOG, reference or "(blank)",
                                           f"Response held in Suspense: {reason}. Not force-matched.")], reason)

    row = candidates[0]
    outcome = IngestOutcome(row)
    row.response_received_date = received
    row.response_channel = channel
    row.sender_email = sender
    stated_balance = _to_number(raw_response.get("Confirmed Balance"))
    row.legal_response_type = _clean(raw_response.get("Legal Response Type")).title().replace("No comment", "No Comment")
    file_ref = _clean(raw_response.get("Response File"))
    if file_ref:
        row.response_artifact_id = file_ref
    note = _clean(raw_response.get("Notes"))
    if note:
        row.notes.append(f"Response: {note}")
    topic = "legal" if row.confirmation_type == "legal" else "confirmation"

    if row.status == NOT_SENT:
        outcome.issues.append(_issue(
            rules.TIER_0_ESCALATE, SHEET_RESPONSE_LOG, row.record_reference,
            "A response was logged for a request the audit team has not sent — possible response outside the "
            "audit-controlled channel. Escalate to senior/manager; held in Suspense.", entity=row.entity, topic=topic))
        row.set_status(SUSPENSE, received, "Response to an unsent request — held pending Tier 0 review")
        outcome.suspense_reason = "Response to a request that was not sent"
        return outcome

    if channel == "Email":
        sent_domain = extract_domain(row.recipient_email)
        reply_domain = extract_domain(sender)
        if reply_domain is None or sent_domain is None or reply_domain != sent_domain:
            similarity = round(difflib.SequenceMatcher(None, reply_domain or "", sent_domain or "").ratio(), 3)
            outcome.issues.append(_issue(
                rules.TIER_0_ESCALATE, SHEET_RESPONSE_LOG, row.record_reference,
                f"Response sender domain '{reply_domain or '(none)'}' differs from the domain the request was sent to "
                f"'{sent_domain or '(none)'}' (similarity {similarity}). Escalate to senior/manager; response held in "
                "Suspense and not relied on until the sender is verified.", entity=row.entity, topic=topic))
            row.set_status(SUSPENSE, received, "Held — sender domain did not match the request")
            if stated_balance is not None:
                row.notes.append(f"Held response states {stated_balance:,.2f} — not relied on until the sender is verified")
            outcome.suspense_reason = "Sender domain differs from the request"
            return outcome

    # A confirmation is a written reply received directly by the auditor (ISA 505.7 / AU-C 505). An oral reply, or a
    # reply on a channel the team cannot evidence, is logged but never relied on.
    unusable = None
    if channel in rules.ORAL_RESPONSE_CHANNELS or not channel:
        unusable = (f"Response channel '{channel or '(blank)'}' — an oral or unrecorded reply is not a written "
                    "confirmation. Obtain a written reply direct from the confirming party; not relied on meanwhile.")
    elif channel == "Platform" and not file_ref and not row.platform_managed:
        unusable = ("Reply logged as 'Platform' but there is no response file and no matching row in the "
                    "e-confirmation platform export. Attach the platform response; not relied on meanwhile.")
    elif channel not in ("Email", "Platform") and not file_ref:
        unusable = (f"Reply by '{channel}' logged without a response file. Scan and reference the original reply "
                    "received by the audit team; not relied on meanwhile.")
    if unusable:
        outcome.issues.append(_issue(rules.TIER_1_STRUCTURAL, SHEET_RESPONSE_LOG, row.record_reference, unusable,
                                     entity=row.entity, topic=topic))
        if stated_balance is not None:
            row.notes.append(f"Reply states {stated_balance:,.2f} — not relied on until a written reply is on file")
        row.set_status(RECEIVED_PENDING, received, "Reply not usable as a written confirmation yet")
        return outcome

    # Only a response that passed the checks above carries a balance
    # into reconciliation — a held (Suspense) figure is never relied on.
    row.confirmed_balance = stated_balance

    if row.confirmation_type == "ar" and row.is_negative:
        disagrees = _clean(raw_response.get("Negative Reply — Disagrees?")).upper() == "Y"
        if (not disagrees and stated_balance is not None and row.balance is not None
                and abs(stated_balance - row.balance) >= 0.005):
            disagrees = True    # the reply states a different balance, whatever the Disagrees? column says
            row.notes.append(f"Reply states {stated_balance:,.2f} against {row.balance:,.2f} requested — treated "
                             "as a disagreement although 'Disagrees?' was not marked Y")
        if disagrees:
            outcome.issues.append(_issue(
                rules.TIER_2_GRADUATED, SHEET_RESPONSE_LOG, row.record_reference,
                "Negative-confirmation reply reports a difference from the balance in the request — variance "
                "requiring investigation.", entity=row.entity))
            row.set_status(NEGATIVE_DISAGREEMENT, received, "Negative confirmation — disagreement reply")
        else:
            row.set_status(RECEIVED_CLEAN, received, "Negative confirmation — reply agrees")
        return outcome

    if row.confirmation_type == "legal":
        if row.legal_response_type in rules.LEGAL_EXCEPTION_RESPONSE_TYPES:
            outcome.issues.append(_issue(
                rules.TIER_2_GRADUATED, SHEET_RESPONSE_LOG, row.record_reference,
                f"Legal response classified '{row.legal_response_type}' — scope of counsel's reply is narrower than "
                "requested; team to assess whether other evidence is needed.", entity=row.entity, topic="legal"))
            row.set_status(RECEIVED_EXCEPTION, received, f"Legal response: {row.legal_response_type}")
        elif row.legal_response_type == "Full":
            row.set_status(RECEIVED_CLEAN, received, "Legal response: Full")
        else:
            row.set_status(RECEIVED_PENDING, received, "Legal response logged without a response type")
        return outcome

    if row.confirmed_balance is None:
        row.set_status(RECEIVED_PENDING, received, "Response logged without a confirmed balance")
    else:
        row.set_status(RECEIVED_PENDING, received, "Confirmed balance logged — awaiting reconciliation")
    return outcome


def apply_response_log(tracking: TrackingResult, response_df: pd.DataFrame) -> None:
    if response_df is None or response_df.empty:
        return
    for raw in response_df.to_dict("records"):
        if not any(_clean(v) for v in raw.values()):
            continue
        outcome = ingest_response(raw, tracking.rows)
        tracking.issues.extend(outcome.issues)
        if outcome.suspense_reason:
            tracking.suspense.append({
                "Source": "Response Log",
                "Reference": _clean(raw.get("Record Reference")),
                "Sender": _clean(raw.get("Sender Email")),
                "Received": _clean(raw.get("Response Received Date")),
                "Confirmed Balance": _clean(raw.get("Confirmed Balance")),
                "Reason": outcome.suspense_reason,
            })


def finalize_statuses(tracking: TrackingResult, reconciliations: list, *, as_of: date | None = None) -> None:
    """Promote bank/AR responses with a confirmed balance to Clean or
    Exception using the reconciliation result for that record. Suspense
    rows are never touched — a Tier 0 hold is released only by the team."""
    as_of = as_of or date.today()
    by_key = {(r.confirmation_type, r.source_row): r for r in reconciliations if getattr(r, "source_row", None) is not None}
    for row in tracking.rows:
        if row.status != RECEIVED_PENDING or row.confirmed_balance is None:
            continue
        recon = by_key.get((row.confirmation_type, row.source_row))
        if recon is None or recon.confirmed_variance is None:
            continue
        request_off = (recon.population_variance is not None and recon.tolerance_amount is not None
                       and abs(recon.population_variance) > recon.tolerance_amount)
        if recon.within_tolerance and request_off:
            row.set_status(RECEIVED_EXCEPTION, row.response_received_date or as_of,
                           "Confirmed balance agrees with GL, but the amount in the request differed from GL beyond "
                           "tolerance — the confirming party was asked to confirm a different figure")
        elif recon.within_tolerance:
            row.set_status(RECEIVED_CLEAN, row.response_received_date or as_of, "Confirmed balance agrees with GL within tolerance")
        else:
            row.set_status(RECEIVED_EXCEPTION, row.response_received_date or as_of, "Confirmed balance differs from GL beyond tolerance")


def summarize_tracking(tracking: TrackingResult) -> str:
    lines = ["Confirmation Management Agent — Tracking Summary (Step 4)", "=" * 57]
    by_status: dict[str, int] = {}
    for r in tracking.rows:
        by_status[r.status] = by_status.get(r.status, 0) + 1
    lines.append(f"Tracker rows: {len(tracking.rows)}")
    for status, count in sorted(by_status.items()):
        lines.append(f"  {status}: {count}")
    lines.append(f"Suspense items: {len(tracking.suspense)}")
    tier0 = [i for i in tracking.issues if i.tier == rules.TIER_0_ESCALATE]
    if tier0:
        lines.append("")
        lines.append(f"Tier 0 — escalate now ({len(tier0)}):")
        for i in tier0:
            lines.append(f"  - {i.reference}: {i.description}")
    return "\n".join(lines)
