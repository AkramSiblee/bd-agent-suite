"""Module 3 — Lead Schedules & Roll-Forwards.

Produces one lead schedule per workpaper index letter: beginning balance +
period activity = ending balance, tied to the TB, with prior-period
comparative and variance. This module trusts Module 1's tie-out result for
each account (an account that failed Module 1 still gets a schedule here,
clearly marked, so the reviewer sees it rather than losing it silently).
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import defaultdict

from .models import Account, GLEntry
from .intake import run_tie_out_check


@dataclass
class LeadScheduleLine:
    account_number: str
    account_name: str
    beginning_balance: float
    period_activity: float
    ending_balance: float
    prior_period_comparative: float
    variance_amount: float
    variance_percent: float | None
    tie_out_status: str


@dataclass
class LeadSchedule:
    workpaper_index: str
    lines: list[LeadScheduleLine]

    @property
    def ending_balance_total(self) -> float:
        return round(sum(l.ending_balance for l in self.lines), 2)

    @property
    def prior_period_total(self) -> float:
        return round(sum(l.prior_period_comparative for l in self.lines), 2)


def build_lead_schedules(
    accounts: list[Account],
    gl_entries: list[GLEntry],
) -> dict[str, LeadSchedule]:
    tie_out_by_account = {r.account_number: r for r in run_tie_out_check(accounts, gl_entries)}

    by_index: dict[str, list[LeadScheduleLine]] = defaultdict(list)
    for acct in accounts:
        if acct.account_type == "Memo":
            continue
        beginning = 0.0 if acct.is_pnl else acct.prior_period_balance
        ending = acct.ending_balance
        activity = round(ending - beginning, 2)
        variance = round(ending - acct.prior_period_balance, 2)
        pct = (variance / abs(acct.prior_period_balance)) if acct.prior_period_balance else None
        tie = tie_out_by_account.get(acct.account_number)
        status = tie.status if tie else "N/A"
        by_index[acct.workpaper_index].append(LeadScheduleLine(
            account_number=acct.account_number,
            account_name=acct.account_name,
            beginning_balance=round(beginning, 2),
            period_activity=activity,
            ending_balance=round(ending, 2),
            prior_period_comparative=round(acct.prior_period_balance, 2),
            variance_amount=variance,
            variance_percent=round(pct, 4) if pct is not None else None,
            tie_out_status=status,
        ))

    return {idx: LeadSchedule(workpaper_index=idx, lines=lines)
            for idx, lines in sorted(by_index.items())}
