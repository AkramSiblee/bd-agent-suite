"""
Step 2 — Template Selection & Drafting.

Maps each validated population record to the correct letter template by
type, sub-type, and jurisdiction (docs/workflow-skill.md Step 2;
io-spec.md 1.2-1.4), and renders the letter body. Letter text bodies live
as plain-text files under templates/ (project root), keyed by
TEMPLATE_PATHS-style lookup tables below, so a firm can edit wording
without touching this module.

Design constraints carried over from the spec (do not relax these when
extending this module):
  - One generic bank letter is a compliance gap in a multi-jurisdiction
    group audit — US/UK/Canada each get their own template (CLAUDE.md
    Rule 7). An unrecognized/"Other" jurisdiction raises rather than
    falling back to a default letter.
  - Legal letters must include the unbilled/unpaid fee request and the
    "substantive attention" scope-limit framing.
  - A record with an unresolved Tier 0 or Tier 1 issue (see intake.py)
    must NOT be drafted until the issue is cleared or explicitly
    overridden by the team — drafting refuses (DraftingBlocked), it
    does not warn-and-proceed.
  - AR Positive-Blank must NEVER show the balance in the letter body —
    see templates/ar/positive_blank.txt, which has no $balance
    placeholder at all (not just a blanked-out value).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from string import Template

from . import config, rules

# ---------------------------------------------------------------------------
# Jurisdiction / template lookup tables
# ---------------------------------------------------------------------------


class Jurisdiction(str, Enum):
    US_AICPA_ABA_BAI = "US-AICPA/ABA/BAI"
    UK_ICAEW = "UK-ICAEW"
    CA_CPACANADA = "CA-CPACanada"


TEMPLATE_PATHS = {
    # Bank: (Jurisdiction, Confirmation Form Type) -> file under templates/, relative to config.TEMPLATES_DIR.
    (Jurisdiction.US_AICPA_ABA_BAI, "Standard"): "bank/us_standard.txt",
    (Jurisdiction.US_AICPA_ABA_BAI, "Expanded"): "bank/us_expanded.txt",
    (Jurisdiction.UK_ICAEW, "Standard"): "bank/uk_standard.txt",
    (Jurisdiction.UK_ICAEW, "Expanded"): "bank/uk_expanded.txt",
    (Jurisdiction.CA_CPACANADA, "Standard"): "bank/ca_standard.txt",
    (Jurisdiction.CA_CPACANADA, "Expanded"): "bank/ca_expanded.txt",
}

AR_TEMPLATE_PATHS = {
    "Positive-Standard": "ar/positive_standard.txt",
    "Positive-Blank": "ar/positive_blank.txt",
    "Negative": "ar/negative.txt",
}

LEGAL_TEMPLATE_PATHS = {
    "standard": "legal/standard.txt",
    "bring_down": "legal/bring_down.txt",
}

INTERCOMPANY_TEMPLATE_PATH = "intercompany/data_request.txt"

# Request wording for each recognized non-standard paragraph type
# (io-spec.md 1.2). An unrecognized token still renders (with a
# placeholder asking the team to supply wording) rather than being
# silently dropped from the letter.
PARAGRAPH_LIBRARY = {
    "Compensating Balance": (
        "Please state whether any compensating balance arrangements exist "
        "on the account(s) above, including the terms of any such arrangement."
    ),
    "LOC": (
        "Please confirm the terms, limit, amount drawn and amount available "
        "on any line(s) of credit or overdraft facility available to the "
        "account holder, and on any letter(s) of credit issued at its request."
    ),
    "Guarantee": (
        "Please confirm the terms and amount of any guarantee(s) or other "
        "security given to your institution in support of the account "
        "holder's obligations (including by directors, shareholders or other "
        "related parties), and of any guarantee(s) your institution has "
        "issued on the account holder's behalf."
    ),
    "Derivative": (
        "Please confirm the terms, notional amount, and fair value of any "
        "derivative instrument(s) (e.g., interest rate swap, forward "
        "contract) outstanding with the account holder."
    ),
    "Pledged Collateral": (
        "Please confirm any collateral pledged by the account holder to "
        "secure obligations to your institution, including a description "
        "and estimated value."
    ),
    "Contingent Liability": (
        "Please confirm any contingent liabilities of the account holder "
        "known to your institution not otherwise described above."
    ),
}


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class DraftingBlocked(RuntimeError):
    """Raised when a record has an unresolved Tier 0/Tier 1 issue.
    Drafting refuses outright rather than warning and proceeding."""


class NoTemplateAvailable(RuntimeError):
    """Raised when no jurisdiction/form-type template is registered for a
    record. Never falls back to a generic letter (CLAUDE.md Rule 7)."""


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass
class DraftedLetter:
    record_reference: str
    template_used: str
    body: str
    recipient_email: str
    confirmation_type: str  # "bank" | "ar" | "legal" | "legal-bring-down" | "intercompany"
    # Only meaningful when confirmation_type == "ar" — an AR Negative
    # confirmation opens on the distinct non-chased status track
    # (dispatch.py / CLAUDE.md Rule 2), never "Outstanding".
    is_negative_ar: bool = False
    # Row index in the source population tab. The record_reference alone
    # is not unique (a customer confirmed in two currencies shares a
    # name), so the tracker links back to the population row by this.
    source_row: int | None = None


@dataclass
class DraftingBatch:
    drafted: list[DraftedLetter] = field(default_factory=list)
    # (sheet, record reference, reason) for anything that could not be drafted.
    blocked: list[tuple[str, str, str]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Template rendering
# ---------------------------------------------------------------------------

_TEMPLATE_CACHE: dict[str, Template] = {}


def _load_template(relpath: str) -> Template:
    if relpath not in _TEMPLATE_CACHE:
        text = (config.TEMPLATES_DIR / relpath).read_text(encoding="utf-8")
        _TEMPLATE_CACHE[relpath] = Template(text)
    return _TEMPLATE_CACHE[relpath]


def _render(relpath: str, context: dict) -> str:
    return _load_template(relpath).substitute(context)


def _money(value: object) -> str:
    """88900 -> '88,900.00' in a letter; anything that isn't a number is left as written."""
    try:
        return f"{float(str(value).replace(',', '')):,.2f}" if str(value).strip() not in ("", "N/A") else str(value)
    except ValueError:
        return str(value)


def _format_non_standard_paragraphs(raw_value: object) -> str:
    """Render the Non-Standard Paragraphs Requested multi-select into a
    bulleted request list. A blank value on an Expanded form is a Tier 2
    clarification flag (see intake.py), not a hard gate — this still
    drafts, with an explicit placeholder rather than silently omitting
    the section."""
    text = "" if raw_value is None else str(raw_value).strip()
    if not text:
        return "  - [No non-standard paragraph selected — pending team clarification; see Tier 2 flag.]\n"
    tokens = [t.strip() for t in re.split(r"[;,]", text) if t.strip()]
    lines = []
    for token in tokens:
        if token.upper() == "NONE":
            continue
        request_text = PARAGRAPH_LIBRARY.get(token)
        if request_text is None:
            request_text = "[Team to supply the specific request wording for this non-standard paragraph type.]"
        lines.append(f"  - {token}: {request_text}")
    if not lines:
        return "  - [\"None\" selected — no non-standard paragraphs requested.]\n"
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Blocking-issue gate
# ---------------------------------------------------------------------------

_BLOCKING_TIERS = {rules.TIER_0_ESCALATE, rules.TIER_1_STRUCTURAL}


def _blocking_issues(issues, sheet: str, *reference_candidates: str) -> list:
    """Match a record to its intake issues by EXACT equality against the
    same reference-string conventions intake.py itself builds (e.g.
    "Bank Name / Account Number" for a Tier 1 gate, bare account number
    for a Tier 0 domain flag) — records don't yet have a stable ID, that
    arrives once dispatch.py assigns one. A prior version matched by
    substring on a single field like bank name, which incorrectly
    blocked every account at a bank whenever any one of that bank's
    accounts had an unrelated Tier 1 issue — exact match against the
    full reference string a caller must pass avoids that."""
    candidates = {c.strip().lower() for c in reference_candidates if c}
    if not candidates:
        return []
    return [
        issue
        for issue in issues
        if issue.tier in _BLOCKING_TIERS and issue.sheet == sheet and issue.reference.strip().lower() in candidates
    ]


def _require_no_blocking_issues(issues, sheet: str, *reference_candidates: str) -> None:
    blocking = _blocking_issues(issues, sheet, *reference_candidates)
    if blocking:
        descriptions = "; ".join(f"[{i.tier}] {i.description}" for i in blocking)
        raise DraftingBlocked(f"Unresolved blocking issue(s) for {reference_candidates[0]}: {descriptions}")


# ---------------------------------------------------------------------------
# Drafting
# ---------------------------------------------------------------------------


def draft_bank_letter(row, engagement: dict, issues: list) -> DraftedLetter:
    bank_name = row.get("Bank Name", "")
    account_numbers = row.get("Account Number(s)", "")
    _require_no_blocking_issues(
        issues,
        config.SHEET_BANK,
        f"{bank_name} / {account_numbers}",  # Tier 1 reference convention
        str(account_numbers),  # Tier 0 domain-flag reference convention
    )

    raw_jurisdiction = str(row.get("Jurisdiction / Template Standard", "")).strip()
    try:
        jurisdiction = Jurisdiction(raw_jurisdiction)
    except ValueError as exc:
        raise NoTemplateAvailable(
            f"No bank confirmation form for jurisdiction '{raw_jurisdiction}' (account {account_numbers}). "
            f"Available: {', '.join(j.value for j in Jurisdiction)}. Prepare this request on your firm's form for that "
            "jurisdiction (or through the e-confirmation platform) and log the reply in the Response Log; the product "
            "never falls back to another country's letter."
        ) from exc

    form_type = str(row.get("Confirmation Form Type", "")).strip()
    relpath = TEMPLATE_PATHS.get((jurisdiction, form_type))
    if relpath is None:
        raise NoTemplateAvailable(
            f"No template registered for ({jurisdiction.value}, '{form_type}') — account {account_numbers}."
        )

    context = {
        "confirmation_date": engagement.get("Confirmation Date (Bank)", ""),
        "client_name": engagement.get("Client Name", ""),
        "entity_name": row.get("Entity/Component Name", ""),
        "bank_name": bank_name,
        "account_numbers": account_numbers,
        "currency": str(row.get("Local Currency", "")).strip().upper(),
        "gl_balance": _money(row.get("GL Balance (Local Currency)", "")),
        "auditor_signoff": _client_signoff(engagement, str(row.get("Entity/Component Name", ""))),
    }
    if form_type == "Expanded":
        context["non_standard_paragraphs"] = _format_non_standard_paragraphs(row.get("Non-Standard Paragraphs Requested"))

    body = _render(relpath, context)
    return DraftedLetter(
        record_reference=f"{bank_name} / {account_numbers}",
        template_used=relpath,
        body=body,
        recipient_email=str(row.get("Bank Contact Email", "")),
        confirmation_type="bank",
    )


def draft_ar_letter(row, engagement: dict, issues: list) -> DraftedLetter:
    customer_name = row.get("Customer Name", "")
    _require_no_blocking_issues(issues, config.SHEET_AR, str(customer_name))

    confirmation_type = str(row.get("Confirmation Type", "")).strip()
    relpath = AR_TEMPLATE_PATHS.get(confirmation_type)
    if relpath is None:
        raise NoTemplateAvailable(f"No AR template registered for Confirmation Type '{confirmation_type}' — {customer_name}.")

    context = {
        "confirmation_date": engagement.get("Confirmation Date (AR)", ""),
        "client_name": engagement.get("Client Name", ""),
        "entity_name": row.get("Entity/Component Name", ""),
        "customer_name": customer_name,
        "currency": str(row.get("Local Currency", "")).strip().upper(),
        "auditor_signoff": _client_signoff(engagement, str(row.get("Entity/Component Name", ""))),
    }
    # Positive-Blank's template has no $balance placeholder at all — never
    # pass the balance into that render, so a future template edit can't
    # accidentally leak it back in via a stray key.
    if confirmation_type != "Positive-Blank":
        context["balance"] = _money(row.get("GL/Subledger Balance (Local Currency)", ""))

    body = _render(relpath, context)
    return DraftedLetter(
        record_reference=customer_name,
        template_used=relpath,
        body=body,
        recipient_email=str(row.get("Customer Contact Email", "")),
        confirmation_type="ar",
        is_negative_ar=(confirmation_type == "Negative"),
    )


def draft_legal_letter(
    row,
    engagement: dict,
    issues: list,
    *,
    is_bring_down: bool = False,
    original_letter_date: str | None = None,
) -> DraftedLetter:
    law_firm_name = row.get("Law Firm Name", "")
    matter_description = row.get("Matter Description", "")
    _require_no_blocking_issues(issues, config.SHEET_LEGAL, f"{law_firm_name} / {matter_description}")

    if is_bring_down and not original_letter_date:
        raise ValueError(
            "original_letter_date is required for a bring-down letter — pass the date the original letter "
            "was dispatched (from the tracker, once dispatch.py/tracking.py exist)."
        )

    context = {
        "confirmation_date": engagement.get("Confirmation Date (Legal)", ""),
        "client_name": engagement.get("Client Name", ""),
        "entity_name": row.get("Entity/Component Name", ""),
        "law_firm_name": law_firm_name,
        "matter_description": matter_description,
        "period_end_date": engagement.get("Period-End Date", ""),
        "auditor_signoff": _client_signoff(engagement, str(row.get("Entity/Component Name", ""))),
    }

    if is_bring_down:
        relpath = LEGAL_TEMPLATE_PATHS["bring_down"]
        context["original_letter_date"] = original_letter_date
        # A bring-down letter is dated at the bring-down cutoff, not at the original letter's date.
        cutoff = str(engagement.get("Bring-Down Letter Cutoff", "")).strip()[:10]
        if cutoff:
            context["confirmation_date"] = cutoff
    else:
        relpath = LEGAL_TEMPLATE_PATHS["standard"]
        context["assertion_status"] = row.get("Asserted / Unasserted / N-A", "")
        context["managements_assessment"] = (str(row.get("Management's Assessment", "")).strip()
                                             or MISSING.format("MANAGEMENT'S ASSESSMENT NOT PROVIDED"))
        exposure = str(row.get("Estimated Exposure (Local Currency)", "")).strip()
        currency = str(row.get("Local Currency", "")).strip().upper()
        if not exposure:
            context["exposure"] = MISSING.format("ESTIMATED EXPOSURE NOT PROVIDED")
        elif _money(exposure) == exposure:      # text such as "Unable to estimate"
            context["exposure"] = exposure
        else:
            context["exposure"] = f"{currency} {_money(exposure)}"
        context["currency"] = currency
        context["unbilled_fees"] = _money(row.get("Unbilled/Unpaid Fees at Period-End (Local Currency)", ""))
        from .exception_schedule import framework_family
        family = framework_family(str(row.get("Entity/Component Name", "")), engagement)
        context["counsel_policy"] = _counsel_policy(family)
        context["unasserted_paragraph"] = UNASSERTED_US if family == "AU-C" else ""

    body = _render(relpath, context)
    return DraftedLetter(
        record_reference=f"{law_firm_name} / {matter_description}",
        template_used=relpath,
        body=body,
        recipient_email=str(row.get("Law Firm Contact Email", "")),
        confirmation_type="legal-bring-down" if is_bring_down else "legal",
    )


def draft_intercompany_requests(row, engagement: dict, issues: list) -> list[DraftedLetter]:
    """Intercompany is a two-sided *internal* data request, not a
    third-party confirmation letter (io-spec.md 1.5) — one draft per
    component, each asking that component to state its own side. Neither
    side's contact email is captured on the Intercompany Balance
    Agreement tab, so recipient_email is left blank with an explicit note
    in the body; the team must supply the internal contact before
    dispatch."""
    component_a = row.get("Component A", "")
    component_b = row.get("Component B", "")
    _require_no_blocking_issues(issues, config.SHEET_INTERCOMPANY, f"{component_a} / {component_b}")

    base_context = {
        "confirmation_date": engagement.get("Confirmation Date (AR)", engagement.get("Period-End Date", "")),
        "period_end_date": engagement.get("Period-End Date", ""),
        "component_a": component_a,
        "component_b": component_b,
        "nature_of_balance": row.get("Nature of Balance", ""),
        "auditor_signoff": _auditor_signoff(engagement),
    }

    sides = [
        (component_a, component_b, row.get("Component A Balance", ""), row.get("Currency A", "")),
        (component_b, component_a, row.get("Component B Balance", ""), row.get("Currency B", "")),
    ]

    drafts = []
    for recipient_component, counterparty_component, balance, currency in sides:
        context = dict(
            base_context,
            recipient_component=recipient_component,
            counterparty_component=counterparty_component,
            recipient_balance=balance,
            recipient_currency=currency,
        )
        body = _render(INTERCOMPANY_TEMPLATE_PATH, context)
        drafts.append(
            DraftedLetter(
                record_reference=f"{component_a} / {component_b} ({recipient_component} side)",
                template_used=INTERCOMPANY_TEMPLATE_PATH,
                body=body,
                recipient_email="",
                confirmation_type="intercompany",
            )
        )
    return drafts


def _auditor_signoff(engagement: dict) -> str:
    """Sign-off for the audit team's own correspondence (reminders, intercompany data requests)."""
    partner = engagement.get("Engagement Partner", "")
    return f"Please direct correspondence to the audit team.\n{partner}\nEngagement Partner"


MISSING = "[{} — complete before sending]"


def auditor_reply_details(engagement: dict) -> list[str]:
    """Where the confirming party must reply: the audit firm, never the client. From Engagement Setup ('Audit Firm
    Name', 'Auditor Reply Address', 'Auditor Reply Email'), falling back to the firm profile (knowledge/firm/)."""
    from audit_suite.core.firm import load_profile
    profile = load_profile()
    firm = str(engagement.get("Audit Firm Name", "")).strip() or (profile.name if not profile.name.startswith("[") else "")
    address = str(engagement.get("Auditor Reply Address", "")).strip() or "; ".join(profile.address[:2])
    email = str(engagement.get("Auditor Reply Email", "")).strip()
    return [firm or MISSING.format("AUDIT FIRM NAME"), address or MISSING.format("AUDITOR REPLY ADDRESS"),
            email or MISSING.format("AUDITOR REPLY EMAIL"),
            f"Attention: {engagement.get('Engagement Partner', '') or MISSING.format('ENGAGEMENT PARTNER')}"]


def _client_signoff(engagement: dict, entity: str) -> str:
    """Bank, AR and legal requests are the client's letter (ISA 505 / AU-C 505): the client authorises the
    confirming party to reply, and the reply goes directly to the auditor."""
    signatory = str(engagement.get("Client Authorised Signatory", "")).strip() or "Authorised signatory"
    lines = ["Our auditors' reply details:", *("  " + x for x in auditor_reply_details(engagement)), "",
             "Yours faithfully,", "", "", "______________________________", signatory,
             f"For and on behalf of {entity or engagement.get('Client Name', '')}"]
    return "\n".join(lines)


def _counsel_policy(family: str | None) -> str:
    if family == "AU-C":
        return ("Consistent with the American Bar Association's Statement of Policy Regarding Lawyers' Responses to\n"
                "Auditors' Requests for Information (1975), your response may be limited to matters to which you\n"
                "have given substantive attention on our behalf.")
    if family == "CAS":
        return ("This request is made in accordance with the Joint Policy Statement of the Canadian Bar Association\n"
                "and CPA Canada concerning communications with law firms regarding claims and possible claims.")
    return ("Your response may be limited to matters to which you have given substantive attention on our behalf,\n"
            "in line with the professional guidance on lawyers' responses to audit inquiries in your jurisdiction.")


UNASSERTED_US = (
    "\nWe understand that whenever, in the course of performing legal services for us with respect to a matter\n"
    "recognised to involve an unasserted possible claim or assessment that may call for financial statement\n"
    "disclosure, you have formed a professional conclusion that we must disclose or consider disclosure, you will,\n"
    "as a matter of professional responsibility to us, so advise us and consult with us concerning the question\n"
    "of such disclosure. Please confirm whether our understanding is correct.\n")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def _with_row(letter: DraftedLetter, idx) -> DraftedLetter:
    letter.source_row = int(idx)
    return letter


def draft_all(intake_result) -> DraftingBatch:
    """Draft every record in an IntakeResult. Records with an unresolved
    Tier 0/Tier 1 issue, or an unmapped jurisdiction/form-type/
    confirmation-type, are collected in .blocked rather than raising —
    one bad record must not stop the whole run."""
    batch = DraftingBatch()
    engagement = intake_result.engagement
    issues = intake_result.issues

    for idx, row in intake_result.bank.iterrows():
        ref = f"{row.get('Bank Name', '')} / {row.get('Account Number(s)', '')}"
        try:
            batch.drafted.append(_with_row(draft_bank_letter(row, engagement, issues), idx))
        except (DraftingBlocked, NoTemplateAvailable) as exc:
            batch.blocked.append((config.SHEET_BANK, ref, str(exc)))

    for idx, row in intake_result.ar.iterrows():
        ref = str(row.get("Customer Name", ""))
        try:
            batch.drafted.append(_with_row(draft_ar_letter(row, engagement, issues), idx))
        except (DraftingBlocked, NoTemplateAvailable) as exc:
            batch.blocked.append((config.SHEET_AR, ref, str(exc)))

    for idx, row in intake_result.legal.iterrows():
        ref = f"{row.get('Law Firm Name', '')} / {row.get('Matter Description', '')}"
        try:
            batch.drafted.append(_with_row(draft_legal_letter(row, engagement, issues), idx))
            if str(row.get("Bring-Down Letter Required?", "")).strip().upper() == "Y":
                # No dispatch tracker exists yet (Step 3) to source the actual
                # sent date, so the original confirmation date stands in —
                # replace with the tracker's real sent date once dispatch.py
                # and tracking.py exist.
                batch.drafted.append(
                    _with_row(
                        draft_legal_letter(
                            row,
                            engagement,
                            issues,
                            is_bring_down=True,
                            original_letter_date=engagement.get("Confirmation Date (Legal)", ""),
                        ),
                        idx,
                    )
                )
        except (DraftingBlocked, NoTemplateAvailable) as exc:
            batch.blocked.append((config.SHEET_LEGAL, ref, str(exc)))

    for idx, row in intake_result.intercompany.iterrows():
        ref = f"{row.get('Component A', '')} / {row.get('Component B', '')}"
        try:
            batch.drafted.extend(_with_row(d, idx) for d in draft_intercompany_requests(row, engagement, issues))
        except (DraftingBlocked, NoTemplateAvailable) as exc:
            batch.blocked.append((config.SHEET_INTERCOMPANY, ref, str(exc)))

    return batch


def summarize_drafting(batch: DraftingBatch) -> str:
    lines = ["Confirmation Management Agent — Drafting Summary (Step 2)", "=" * 58]
    by_type: dict[str, int] = {}
    for d in batch.drafted:
        by_type[d.confirmation_type] = by_type.get(d.confirmation_type, 0) + 1
    lines.append(f"Drafted: {len(batch.drafted)} " + ", ".join(f"{k}={v}" for k, v in sorted(by_type.items())))
    lines.append(f"Blocked (unresolved Tier 0/Tier 1 issue or unmapped template): {len(batch.blocked)}")
    for sheet, ref, reason in batch.blocked:
        lines.append(f"  - [{sheet}] {ref}: {reason}")
    return "\n".join(lines)
