"""
Step 6 — Complex-Scenario & Exception Flagging (consolidation layer).

intake.py produces Tier 0/1/2 ValidationIssue objects at load time
(missing fields, domain screening, related-party cross-check, blank
expanded paragraphs, near-duplicate names). This module consolidates
those with the exceptions that can only be known AFTER tracking and
reconciliation have run:
  - response sender-domain mismatches and unmatched responses (tracking.py)
  - legal response type = Limited / No Comment (tracking.py)
  - negative-confirmation disagreement replies (tracking.py)
  - non-response past the final chase tier (chase.py)
  - balance variance beyond tolerance, FX gates (reconciliation.py)
  - intercompany variance beyond tolerance (reconciliation.py)
Non-original response indicators (photocopy, missing letterhead) are
manual team input and are not automated here.

Rule carried over from the spec: every exception in the final schedule
carries its tier, its originating standard reference, and is phrased as
a variance requiring investigation — never as a conclusion that only the
engagement team is positioned to reach. `consolidate()` enforces the
wording rule rather than trusting every caller to remember it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import config, rules
from .intake import ValidationIssue

# Words that state a conclusion the agent is never positioned to reach
# (CLAUDE.md Rule 5). consolidate() raises if any issue text uses them.
_CONCLUSION_WORDS = re.compile(r"\b(error|errors|misstatement|misstated|fraudulent)\b", re.IGNORECASE)

_TIER_ORDER = {rules.TIER_0_ESCALATE: 0, rules.TIER_1_STRUCTURAL: 1, rules.TIER_2_GRADUATED: 2}


@dataclass
class ConsolidatedException(ValidationIssue):
    source_step: str = "intake"  # "intake" | "tracking" | "chase" | "reconciliation"
    entity: str = ""
    topic: str = "confirmation"  # key into rules.STANDARD_REFERENCES
    standard_reference: str = ""


def framework_family(entity: str, engagement: dict) -> str | None:
    """Map an entity to the framework family ("AU-C" | "ISA" | "CAS")
    named in its Engagement Setup "Component Framework — <entity>" field.
    Entity keys in the sample carry a suffix ("Meridian Supply Co. (US
    Parent)"), so match on prefix."""
    if not entity:
        return None
    for key, value in engagement.items():
        key_s = str(key)
        if not key_s.startswith("Component Framework") or "—" not in key_s:
            continue
        named_entity = key_s.split("—", 1)[1].strip().split(" (")[0]
        if named_entity == entity.strip():
            text = str(value).strip()
            for family in ("AU-C", "ISA (UK)", "ISA", "CAS"):
                if text.startswith(family):
                    return family
            if text.upper().startswith("BSA"):   # Bangladesh Standards on Auditing: the ISA text
                return "ISA"
    return None


def standard_reference(topic: str, entity: str, engagement: dict) -> str:
    refs = rules.STANDARD_REFERENCES.get(topic, rules.STANDARD_REFERENCES["confirmation"])
    family = framework_family(entity, engagement)
    if family:
        return refs[family]
    return " / ".join(refs.values())


def _infer_topic(issue: ValidationIssue) -> str:
    text = issue.description.lower()
    if "related party" in text:
        return "related_party"
    if issue.sheet == config.SHEET_LEGAL or "legal" in text or "counsel" in text:
        return "legal"
    if issue.sheet == config.SHEET_INTERCOMPANY or "intercompany" in text:
        return "group"
    return "confirmation"


def _entity_for_intake_issue(issue: ValidationIssue, intake_result) -> str:
    """Intake issues carry a reference string, not an entity. Find the
    population row it came from so the right framework's standard is
    cited; fall back to blank (all frameworks listed) if ambiguous."""
    if intake_result is None:
        return ""
    ref = issue.reference.strip().lower()
    candidates = []
    for df, cols in (
        (intake_result.bank, ("Account Number(s)", "Bank Name")),
        (intake_result.ar, ("Customer Name",)),
        (intake_result.legal, ("Law Firm Name", "Matter Description")),
    ):
        if df is None or df.empty:
            continue
        for _, row in df.iterrows():
            values = [str(row.get(c, "")).strip().lower() for c in cols]
            joined = " / ".join(values)
            if ref in values or ref == joined or ref == " / ".join(reversed(values)) or any(v and v in ref for v in values[:1]):
                candidates.append(str(row.get("Entity/Component Name", "")))
    unique = sorted(set(c for c in candidates if c))
    return unique[0] if len(unique) == 1 else ""


def _check_wording(issue: ValidationIssue) -> None:
    match = _CONCLUSION_WORDS.search(issue.description)
    if match:
        raise ValueError(
            f"Exception text states a conclusion ('{match.group(0)}') — describe it as a variance requiring "
            f"investigation instead (CLAUDE.md Rule 5): {issue.description!r}"
        )


def consolidate(
    intake_issues: list[ValidationIssue],
    *other_issue_lists: list[ValidationIssue],
    engagement: dict | None = None,
    intake_result=None,
) -> list[ConsolidatedException]:
    """Merge intake issues (already tiered) with issues raised by the
    later steps. Preserves tier, adds source_step/entity/standard
    reference, de-duplicates identical rows, and sorts Tier 0 first."""
    engagement = engagement or (intake_result.engagement if intake_result is not None else {})
    merged: list[ConsolidatedException] = []
    seen: set[tuple] = set()

    def add(issue: ValidationIssue, default_step: str) -> None:
        _check_wording(issue)
        if isinstance(issue, ConsolidatedException):
            item = issue
        else:
            item = ConsolidatedException(
                tier=issue.tier,
                sheet=issue.sheet,
                reference=issue.reference,
                description=issue.description,
                source_step=default_step,
                entity=_entity_for_intake_issue(issue, intake_result),
                topic=_infer_topic(issue),
            )
        if not item.standard_reference:
            item.standard_reference = standard_reference(item.topic, item.entity, engagement)
        key = (item.tier, item.sheet, item.reference, item.description)
        if key in seen:
            return
        seen.add(key)
        merged.append(item)

    for issue in intake_issues:
        add(issue, "intake")
    for issue_list in other_issue_lists:
        for issue in issue_list:
            add(issue, getattr(issue, "source_step", "intake"))

    merged.sort(key=lambda i: (_TIER_ORDER.get(i.tier, 9), i.sheet, i.reference))
    return merged


PRIOR_YEAR_PREFIX = "Prior-year confirmation exception"
_OPEN_DISPOSITION = re.compile(r"unresolved|recur|carried|expected|not yet|pending|open", re.IGNORECASE)


def _neutral(text: str) -> str:
    """Client text quoted into the schedule still follows Rule 5."""
    return _CONCLUSION_WORDS.sub("difference", str(text))


def prior_year_followups(intake_result, tracker_rows) -> list[ConsolidatedException]:
    """Link each row of the Prior Year Exceptions tab to this year's request for the same item, so a recurring
    dispute, timing difference or limited legal reply is read against last year's (ISA 505 / ISA 315 — prior-period
    information). An item still open last year, or expected to recur, goes to Tier 1 and the EQCR call-outs."""
    from .matching import normalize_name
    out: list[ConsolidatedException] = []
    py = getattr(intake_result, "prior_year", None)
    if py is None or py.empty:
        return out
    cols = list(py.columns)
    desc_col = next((c for c in cols if "Exception Description" in str(c)), None)
    for _, r in py.iterrows():
        item = str(r.get("Item", "")).strip()
        if not item:
            continue
        item_n = normalize_name(item)
        matches = []
        for row in tracker_rows:
            keys = {normalize_name(row.counterparty), normalize_name(row.account_ref)} - {""}
            if any(k and (k in item_n or (len(item_n) > 4 and item_n in k)) for k in keys):
                matches.append(row)
        disposition = str(r.get("Disposition", "")).strip()
        open_item = bool(_OPEN_DISPOSITION.search(disposition))
        this_year = ("; ".join(sorted({f"{m.record_reference} — {m.status}" for m in matches}))
                     or "no request for this item in this year's populations — confirm whether that is intended")
        out.append(ConsolidatedException(
            tier=rules.TIER_1_STRUCTURAL if open_item else rules.TIER_2_GRADUATED,
            sheet=config.SHEET_PRIOR_YEAR, reference=item,
            description=_neutral(f"{PRIOR_YEAR_PREFIX}{' (still open / expected to recur)' if open_item else ''}: "
                                 f"{r.get(desc_col, '') if desc_col else ''} Disposition: {disposition or '(blank)'}. "
                                 f"This year: {this_year}."),
            source_step="intake", entity=str(r.get("Entity", "")), topic="confirmation"))
    return out


def summarize_exceptions(exceptions: list[ConsolidatedException]) -> str:
    lines = ["Confirmation Management Agent — Exception Schedule (Step 6)", "=" * 60]
    for tier in (rules.TIER_0_ESCALATE, rules.TIER_1_STRUCTURAL, rules.TIER_2_GRADUATED):
        items = [e for e in exceptions if e.tier == tier]
        by_step: dict[str, int] = {}
        for e in items:
            by_step[e.source_step] = by_step.get(e.source_step, 0) + 1
        detail = ", ".join(f"{k}={v}" for k, v in sorted(by_step.items()))
        lines.append(f"{tier}: {len(items)}" + (f"  ({detail})" if detail else ""))
    return "\n".join(lines)
