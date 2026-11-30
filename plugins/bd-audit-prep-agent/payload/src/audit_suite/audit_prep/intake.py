"""Module 1 — Intake & Normalization.

Ties every account's GL Detail activity back to the Trial Balance. This is
the fail-closed gate the rest of the pipeline depends on: an account that
doesn't tie is reported, not silently absorbed.

TOLERANCE: a small absolute tolerance (default 0.05 in functional-currency
units) absorbs ordinary penny-level floating-point/rounding drift from
summing many 2-decimal-place entries -- it is not a materiality judgment
and should not be confused with one.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict

from .models import Account, GLEntry

DEFAULT_TIE_OUT_TOLERANCE = 0.05


@dataclass
class TieOutResult:
    account_number: str
    account_name: str
    required_net_movement: float
    gl_detail_net_movement: float
    difference: float
    status: str  # "PASS" or "FAIL"
    gl_entry_count: int


@dataclass
class TieOutOverride:
    """A human's explicit, reasoned decision to proceed past one account's
    tie-out failure. The account's TieOutResult.status stays 'FAIL' -- this
    record changes only whether the pipeline halts, never the finding itself."""
    account_number: str
    difference: float
    reason: str
    authorized_by: str
    timestamp: str  # ISO-8601 UTC


@dataclass
class IntakeResult:
    accounts: list[Account]
    gl_entries: list[GLEntry]
    tie_out_results: list[TieOutResult]
    failed_accounts: list[TieOutResult] = field(default_factory=list)
    overridden_accounts: list[TieOutOverride] = field(default_factory=list)

    @property
    def all_tied(self) -> bool:
        return len(self.failed_accounts) == 0


def run_tie_out_check(
    accounts: list[Account],
    gl_entries: list[GLEntry],
    tolerance: float = DEFAULT_TIE_OUT_TOLERANCE,
) -> list[TieOutResult]:
    by_account: dict[str, list[GLEntry]] = defaultdict(list)
    for e in gl_entries:
        by_account[e.account_number].append(e)

    results = []
    for acct in accounts:
        if acct.account_type == "Memo":
            continue
        entries = by_account.get(acct.account_number, [])
        movement = sum(e.contribution(acct.normal_side) for e in entries)
        required = acct.required_net_movement()
        diff = round(required - movement, 2)
        status = "PASS" if abs(diff) <= tolerance else "FAIL"
        results.append(TieOutResult(
            account_number=acct.account_number,
            account_name=acct.account_name,
            required_net_movement=round(required, 2),
            gl_detail_net_movement=round(movement, 2),
            difference=diff,
            status=status,
            gl_entry_count=len(entries),
        ))
    return results


def run_intake(
    accounts: list[Account],
    gl_entries: list[GLEntry],
    tolerance: float = DEFAULT_TIE_OUT_TOLERANCE,
    fail_closed: bool = True,
    overrides: list[TieOutOverride] | None = None,
) -> IntakeResult:
    """Entry point for Module 1. Raises TieOutError if fail_closed=True and
    any account fails to tie -- callers that want to inspect failures
    without raising should pass fail_closed=False and check
    result.failed_accounts themselves.

    `overrides` is a per-account, reasoned escape hatch: an account named in
    `overrides` is excluded from the fail-closed raise (but its TieOutResult
    keeps status="FAIL" -- the finding is never rewritten as a pass, only the
    pipeline's willingness to proceed changes). Any other still-failing
    account still halts the pipeline even with fail_closed=True. This is
    independent of the blanket fail_closed=False escape hatch -- both may be
    used, but overrides are the accountable, reasoned mechanism."""
    tie_out = run_tie_out_check(accounts, gl_entries, tolerance)
    failed = [r for r in tie_out if r.status == "FAIL"]
    override_accts = {o.account_number for o in (overrides or [])}
    overridden = [o for o in (overrides or []) if o.account_number in {r.account_number for r in failed}]
    still_failed = [r for r in failed if r.account_number not in override_accts]
    result = IntakeResult(accounts=accounts, gl_entries=gl_entries,
                           tie_out_results=tie_out, failed_accounts=still_failed,
                           overridden_accounts=overridden)
    if fail_closed and still_failed:
        names = ", ".join(f"{r.account_number} (diff={r.difference:,.2f})" for r in still_failed)
        raise TieOutError(
            f"{len(still_failed)} account(s) failed to tie to the Trial Balance: {names}. "
            f"Pipeline halted per the fail-closed principle -- resolve or explicitly "
            f"override before proceeding.",
            failed_accounts=still_failed,
        )
    return result


class TieOutError(Exception):
    """Raised when Module 1's fail-closed tie-out check finds a discrepancy."""

    def __init__(self, message: str, failed_accounts: list[TieOutResult] | None = None):
        super().__init__(message)
        self.failed_accounts = failed_accounts or []
