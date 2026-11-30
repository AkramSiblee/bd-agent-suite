"""
privacy_gate.py

Implements the data-privacy hard gate described in docs/skill-workflow.md
Step 7 and docs/io-spec.md Part B8: a Sensitive-but-not-Restricted item can
still be blocked from a plain email attachment if it carries personal data
under a cross-border-restricted regime (e.g., GDPR). This check is orthogonal
to (and runs before) the confidentiality-tier check.

Usage as a library:
    from privacy_gate import check_transmission
    result = check_transmission(entity="Meridian Europe GmbH",
                                 data_type_hint="payroll register",
                                 channel="email_attachment")
    # result.blocked -> True/False, result.reason -> str
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from audit_suite.core.paths import input_dir, output_dir, working_dir  # noqa: E402

INPUT = input_dir("pbc")    # Input/03_PBC_Requests/: audit_programs/, engagement_setup/, fieldwork/, submissions/
WORK = working_dir("pbc")   # Working/03_PBC_Requests/: config/, extracted_items.json, submission_classifications.json
OUTPUT = output_dir("pbc")  # Output/03_PBC_Requests/: Master_Tracker.xlsx (and the dashboard / run summary)
RULES_PATH = WORK / "config" / "data_privacy_rules.json"


@dataclass
class PrivacyCheckResult:
    blocked: bool
    reason: str
    required_handling: str | None = None
    matched_rule: dict | None = None


def resolve_same_as_above(rules: list[dict]) -> list[dict]:
    """A cell reading 'Same as above' takes the value of the previous rule for the same entity, as a reader
    of the setup workbook would. Without this, such a rule never blocks anything."""
    out, prev = [], {}
    for r in rules:
        r = dict(r)
        last = prev.get(r.get("entity"))
        for k, v in list(r.items()):
            if last and isinstance(v, str) and re.match(r"\s*same as above", v, re.I):
                r[k] = last.get(k)
        prev[r.get("entity")] = r
        out.append(r)
    return out


def _load_rules() -> list[dict]:
    return resolve_same_as_above(json.loads(RULES_PATH.read_text(encoding="utf-8")))


# Words too generic to identify personal data on their own ("register" alone would send the fixed
# asset register to the secure portal along with the payroll register).
GENERIC = {"data", "register", "registers", "listing", "listings", "schedule", "schedules", "report", "reports",
           "record", "records", "support", "information", "details", "file", "files", "document", "documents",
           "list", "statement", "statements", "originates", "including", "related"}


def _matches_data_type(hint: str, rule_data_type: str) -> bool:
    """A rule's data type ('Payroll register / statutory contribution data') is a set of alternatives. One
    matches when every meaningful word of it appears in the hint: 'payroll' must appear; 'register' is not
    enough. Qualifiers after 'for' or in brackets are ignored ('Employee census for actuarial valuation')."""
    hint_words = set(re.findall(r"[a-z]+", (hint or "").lower()))
    head = re.split(r"\(|\bfor\b", (rule_data_type or "").lower())[0]
    for alt in re.split(r"/|\bor\b|;", head):
        words = [w for w in re.findall(r"[a-z]+", alt) if len(w) > 3 and w not in GENERIC]
        if words and all(any(h == w or h.startswith(w) or w.startswith(h) and len(h) > 4 for h in hint_words) for w in words):
            return True
    return False


def check_transmission(entity: str, data_type_hint: str, channel: str, rules: list[dict] | None = None) -> PrivacyCheckResult:
    """
    entity: canonical entity name (see utils.canonical_entity)
    data_type_hint: free-text description of what's being sent (filename,
        item description, or explicit data-type tag)
    channel: "email_attachment" | "secure_portal" | "sheet_reference" | other
    """
    rules = rules if rules is not None else _load_rules()

    for rule in rules:
        if rule.get("entity") != entity:
            continue
        if rule.get("contains_personal_data") not in ("Yes", "Varies"):
            continue
        if not _matches_data_type(data_type_hint, rule.get("data_type", "")):
            continue

        handling = (rule.get("required_handling") or "").lower()
        # A rule blocks plain email specifically when its handling text says so
        blocks_email = "never attach" in handling or "must be uploaded" in handling or "secure portal only" in handling
        if channel == "email_attachment" and blocks_email:
            return PrivacyCheckResult(
                blocked=True,
                reason=(
                    f"'{data_type_hint}' for {entity} is flagged under {rule.get('applicable_regime')} "
                    f"— cross-border transfer rule: {rule.get('cross_border_transfer_rule')}"
                ),
                required_handling=rule.get("required_handling"),
                matched_rule=rule,
            )
        else:
            return PrivacyCheckResult(
                blocked=False,
                reason=f"Personal data under {rule.get('applicable_regime')}, but channel '{channel}' is permitted.",
                required_handling=rule.get("required_handling"),
                matched_rule=rule,
            )

    return PrivacyCheckResult(blocked=False, reason="No matching data-privacy rule — standard handling applies.")


if __name__ == "__main__":
    # Smoke test against the two Submission_Log.xlsx scenarios this
    # gate is meant to catch/pass — see tests/test_privacy_gate for the
    # asserted version of this.
    cases = [
        ("Meridian Europe GmbH", "Lohnbuchhaltung payroll register", "email_attachment"),
        ("Meridian Europe GmbH", "employee census for actuarial valuation", "secure_portal"),
        ("Meridian Asia Pacific Pte Ltd", "employee data listing", "email_attachment"),
        ("Meridian Manufacturing Co.", "employee data", "email_attachment"),
    ]
    for entity, hint, channel in cases:
        r = check_transmission(entity, hint, channel)
        print(f"[{'BLOCKED' if r.blocked else 'ALLOWED'}] {entity} / {hint!r} via {channel}: {r.reason}")
