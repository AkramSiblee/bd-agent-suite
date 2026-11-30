"""Module 9 — Variance Narrative Generator.

Deterministically flags which accounts moved beyond a materiality-linked
threshold vs. the prior period, then drafts a narrative for each. The
threshold decision (which accounts need a narrative) is pure arithmetic
and never touches an LLM; the draft *prose* is where an LLM adds value.

This module ships with a working, dependency-free template drafter so the
pipeline produces real output with zero setup. `LLMNarrativeDrafter` is the
extension point for wiring in a real Claude call from Claude Code -- pass
any object implementing `draft(account, variance_pct, variance_amt,
prior_narrative) -> str` as the `drafter` argument to get materially
better prose without touching the flagging logic.

Every narrative -- template or LLM-drafted -- is labeled "draft: requires
preparer review and sign-off" per the skill-and-workflow spec; this module
never presents a narrative as final.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import Account


@dataclass
class VarianceNarrative:
    account_number: str
    account_name: str
    variance_amount: float
    variance_percent: float | None
    draft_narrative: str
    preparer_sign_off: str = ""  # blank; filled in by the human reviewer


class NarrativeDrafter(Protocol):
    def draft(self, account: Account, variance_amount: float,
              variance_percent: float | None, prior_narrative: str) -> str: ...


class TemplateNarrativeDrafter:
    """Zero-dependency default: states the facts plainly. Genuinely usable
    as a first-pass draft, not just a placeholder -- but still explicitly
    labeled as a draft, same as an LLM-drafted one would be."""

    def draft(self, account: Account, variance_amount: float,
              variance_percent: float | None, prior_narrative: str) -> str:
        direction = "increased" if variance_amount >= 0 else "decreased"
        pct_str = f" ({abs(variance_percent):.1%})" if variance_percent is not None else ""
        base = (f"{account.account_name} ({account.account_number}) {direction} by "
                f"{account.currency} {abs(variance_amount):,.2f}{pct_str} versus the prior period "
                f"(from {account.currency} {account.prior_period_balance:,.2f} to "
                f"{account.currency} {account.ending_balance:,.2f}).")
        if prior_narrative:
            base += f" Prior-year context on file: {prior_narrative}"
        else:
            base += " No prior-year narrative on file for this account -- preparer input needed."
        return base


class LLMNarrativeDrafter:
    """Extension point for a real LLM call (e.g. from Claude Code). Not
    wired to any API here by design -- see module docstring."""

    def __init__(self, complete_fn):
        """complete_fn(prompt: str) -> str, e.g. a thin wrapper around the
        Anthropic API or Claude Code's own model access."""
        self._complete_fn = complete_fn

    def draft(self, account: Account, variance_amount: float,
              variance_percent: float | None, prior_narrative: str) -> str:
        pct_str = f"{variance_percent:+.1%}" if variance_percent is not None else "n/a"
        prompt = (
            f"Draft a one-sentence audit workpaper variance explanation for "
            f"{account.account_name} ({account.account_number}), which moved from "
            f"{account.currency} {account.prior_period_balance:,.2f} to "
            f"{account.currency} {account.ending_balance:,.2f} "
            f"({variance_amount:+,.2f}, {pct_str}). "
            f"Prior-year note on file: {prior_narrative or 'none'}. "
            f"Professional tone, no speculation beyond the data given."
        )
        return self._complete_fn(prompt)


def should_flag(account: Account, flag_abs: float, flag_pct: float) -> bool:
    if account.account_type == "Memo":
        return False
    variance = account.ending_balance - account.prior_period_balance
    if abs(variance) >= flag_abs:
        return True
    if account.prior_period_balance:
        pct = abs(variance / account.prior_period_balance)
        if pct >= flag_pct:
            return True
    return False


def run_variance_narrative(
    accounts: list[Account],
    prior_narratives: dict[str, str],
    flag_abs: float,
    flag_pct: float,
    drafter: NarrativeDrafter | None = None,
) -> list[VarianceNarrative]:
    drafter = drafter or TemplateNarrativeDrafter()
    results = []
    for acct in accounts:
        if not should_flag(acct, flag_abs, flag_pct):
            continue
        variance = round(acct.ending_balance - acct.prior_period_balance, 2)
        pct = (variance / abs(acct.prior_period_balance)) if acct.prior_period_balance else None
        narrative = drafter.draft(acct, variance, pct, prior_narratives.get(acct.account_number, ""))
        results.append(VarianceNarrative(
            account_number=acct.account_number, account_name=acct.account_name,
            variance_amount=variance, variance_percent=round(pct, 4) if pct is not None else None,
            draft_narrative=f"[DRAFT -- requires preparer review and sign-off] {narrative}",
        ))
    return results
