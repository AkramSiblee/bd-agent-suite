"""
Confirmation Management Agent — business-rule defaults.

Everything here is a FALLBACK ONLY. The authoritative values for a given
engagement always come from the "Engagement Setup" tab of the input
workbook (docs/io-spec.md Section 1.1) — nothing in this file should be
treated as a hardcoded engagement decision. Kept separate from config.py
(which only answers "where/how is the workbook laid out") so a reviewer
can see every audit-judgment-adjacent default in one place.
"""

from dataclasses import dataclass


@dataclass
class Tolerances:
    bank_absolute: float = 500.0
    bank_pct: float = 0.005
    ar_absolute: float = 250.0
    ar_pct: float = 0.01
    intercompany_absolute: float = 1000.0
    intercompany_pct: float = 0.01


@dataclass
class Cadence:
    """Business-day chase intervals. Negative AR confirmations are never
    chased regardless of these values — see docs/workflow-skill.md Section 5
    and chase.py's is_chase_eligible()."""
    bank_ar_first: int = 10
    bank_ar_second: int = 20
    bank_ar_escalate: int = 30
    legal_first: int = 25
    legal_escalate: int = 40


DEFAULT_TOLERANCES = Tolerances()
DEFAULT_CADENCE = Cadence()

# How an absolute and a percentage threshold combine: "greater" |
# "lesser" | "absolute" (percentage ignored). Bank/AR take this from
# Engagement Setup's own wording ("whichever is greater"). Engagement
# Setup has no intercompany field, so the intercompany default is the
# absolute amount alone: both sides of an elimination should agree, and
# a percentage of a small balance (e.g. 1% of a 16k cross-shipment) is
# too tight to be meaningful. Logged to the Changelog for the team to
# confirm.
INTERCOMPANY_TOLERANCE_BASIS = "absolute"

# Legal response classifications surfaced as Tier 2 (workflow-skill.md
# Step 6) — a classification for the team, severity left to them.
LEGAL_EXCEPTION_RESPONSE_TYPES = ("Limited", "No Comment")

# ---------------------------------------------------------------------------
# Standard references for the Exception Schedule, keyed by topic and by the
# framework family an entity's "Component Framework — <entity>" field names
# (Engagement Setup). Standard-level only — no paragraph numbers, which
# vary by edition and are the engagement team's to cite.
# ---------------------------------------------------------------------------
# "ISA" is the IAASB text as adopted in Bangladesh (by ICAB, under the FRC); "ISA (UK)" only where the
# engagement names the UK version.
STANDARD_REFERENCES = {
    "confirmation": {"ISA": "ISA 505", "ISA (UK)": "ISA (UK) 505", "AU-C": "AU-C 505", "CAS": "CAS 505"},
    "related_party": {"ISA": "ISA 550", "ISA (UK)": "ISA (UK) 550", "AU-C": "AU-C 550", "CAS": "CAS 550"},
    "legal": {"ISA": "ISA 501", "ISA (UK)": "ISA (UK) 501", "AU-C": "AU-C 501", "CAS": "CAS 501"},
    "group": {"ISA": "ISA 600 (Revised)", "ISA (UK)": "ISA (UK) 600 (Revised)", "AU-C": "AU-C 600", "CAS": "CAS 600"},
}

# ---------------------------------------------------------------------------
# Flag tiers — see docs/io-spec.md Section 7
# ---------------------------------------------------------------------------
TIER_0_ESCALATE = "Tier 0 — Immediate Escalation"
TIER_1_STRUCTURAL = "Tier 1 — Structural"
TIER_2_GRADUATED = "Tier 2 — Graduated"

# A confirmation is a written reply received directly by the auditor (ISA 505.7 / AU-C 505.06). Replies logged on these
# channels are recorded but never relied on until a written reply is on file.
ORAL_RESPONSE_CHANNELS = ("Phone", "Telephone", "Call", "Verbal", "Oral", "Voicemail", "Meeting")
