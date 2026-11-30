"""Module 2 — PBC Tracker.

Parses the auditor's PBC request list into structured line items and
tracks fulfillment status, auto-linking items to the artifact that already
satisfies them where a simple keyword match finds one.

Every audit firm's PBC template looks different (see the skill-and-workflow
spec's Module 2 note), so this module's DEFAULT parser targets one common,
realistic shape: a numbered list under section headers, each line ending
in an em-dash + due date --

    **A — Cash**
    6. Bank statements for all accounts as at 31 December 2025 — due 2026-01-30

For a firm template that doesn't fit this shape, `PBCParser` is a Protocol
-- swap in an LLM-assisted parser (a real Claude call from Claude Code)
without touching the tracker logic below it. That LLM step is exactly the
"LLM-assisted parsing" the skill-and-workflow spec calls for in Module 2;
this regex parser is the free, zero-setup default that already handles the
sample engagement's list correctly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

LINE_RE = re.compile(
    r"^\s*(?P<num>\d+)\.\s+(?P<text>.+?)\s*(?:—|--)\s*due\s+(?P<due>\d{4}-\d{2}-\d{2})\s*(?:\*.*)?$"
)
SECTION_RE = re.compile(r"^\*\*(?P<section>[^*]+)\*\*$")


@dataclass
class PBCItem:
    item_number: str
    section: str
    description: str
    due_date: str
    status: str = "Outstanding"
    fulfilling_artifact: str = ""
    workpaper_index: str = ""


class PBCParser(Protocol):
    def parse(self, raw_text: str) -> list[PBCItem]: ...


class RegexPBCParser:
    """Default parser for the "N. text — due YYYY-MM-DD" shape under
    "**Section**" headers, as produced by the sample engagement's PBC
    list. Returns items in document order; unmatched lines are skipped
    (not silently invented as items)."""

    def parse(self, raw_text: str) -> list[PBCItem]:
        items = []
        current_section = "General"
        for line in raw_text.splitlines():
            line = line.strip()
            sec_match = SECTION_RE.match(line)
            if sec_match:
                current_section = sec_match.group("section").strip()
                continue
            m = LINE_RE.match(line)
            if m:
                items.append(PBCItem(
                    item_number=m.group("num"),
                    section=current_section,
                    description=m.group("text").strip(),
                    due_date=m.group("due"),
                    workpaper_index=_index_from_section(current_section),
                ))
        return items


def _index_from_section(section: str) -> str:
    """'A — Cash' -> 'A'; 'General' -> ''; 'G/H — Payables...' -> 'G/H'."""
    m = re.match(r"^([A-QI]+(?:/[A-Q]+)*)\s*—", section)
    return m.group(1) if m else ""


# Keyword -> artifact name, used for simple auto-linking. Real firm
# templates vary enormously in wording, so this is intentionally a coarse,
# extensible first pass -- add pairs as needed, or replace with LLM
# matching for messier PBC lists.
ARTIFACT_KEYWORDS = [
    ("trial balance", "A1 Trial Balance (Module 1 output)"),
    ("general ledger", "A2 GL Detail / Module 5 JE Testing Exception Report"),
    ("bank statement", "A6 Bank Confirmations / Module 7 Confirmation Status Report"),
    ("bank confirmation", "Module 7 Confirmation Status Report"),
    ("bank reconciliation", "Module 4 Reconciliation Package (Cash)"),
    ("ar aged", "Module 3 Lead Schedule B (AR) + aging in A3 AR Sub-ledger"),
    ("customer confirmation", "Module 7 Confirmation Status Report (AR)"),
    ("inventory listing", "A3 Sub-ledgers (no inventory sub-ledger in v1 scope — flag as gap)"),
    ("fixed asset register", "A3 Fixed Assets Register / Module 4 Reconciliation Package"),
    ("ap aged", "Module 3 Lead Schedule G (AP) + aging in A3 AP Sub-ledger"),
    ("vendor confirmation", "Module 7 Confirmation Status Report (AP)"),
    ("payroll summary", "A3 Payroll Sub-ledger"),
    ("journal entry listing", "Module 5 JE Testing Exception Report (full population available on request)"),
    ("access", "Module 8 SoD/Control Conflict Report"),
    ("doa matrix", "Module 8 SoD/Control Conflict Report + Org_DOA_Contracts.docx"),
    ("related-party", "Module 5 JE Testing (Rule 6) + P1600/I930 lead schedule lines"),
    ("related party", "Module 5 JE Testing (Rule 6) + P1600/I930 lead schedule lines"),
]


def auto_link(items: list[PBCItem]) -> list[PBCItem]:
    for item in items:
        desc_lower = item.description.lower()
        for keyword, artifact in ARTIFACT_KEYWORDS:
            if keyword in desc_lower:
                item.fulfilling_artifact = artifact
                item.status = "N/A - Out of Scope" if "gap" in artifact.lower() else "Provided"
                break
    return items


def run_pbc_tracker(raw_text: str, parser: PBCParser | None = None) -> list[PBCItem]:
    parser = parser or RegexPBCParser()
    items = parser.parse(raw_text)
    return auto_link(items)
