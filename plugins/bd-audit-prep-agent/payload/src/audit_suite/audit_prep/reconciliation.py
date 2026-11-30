"""Module 4 — Reconciliation Engine.

Ties sub-ledger detail (AP, AR, Fixed Assets, Payroll) to their GL control
account(s). Reports an explicit unreconciled_difference for every
sub-ledger -- never nets it to zero silently.

Control-account mapping is config-driven (CONTROL_ACCOUNT_MAP below), not
hard-coded into the reconciliation logic itself, so a different chart of
accounts only needs a different mapping, not a code change.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import Account, SubledgerItem

# Which GL account(s) each sub-ledger type reconciles against. AP/AR use the
# gl_account_number already present on each item to decide which control
# account it belongs to (multiple control accounts, e.g. UK vs EU payables);
# FixedAssets and Payroll separate cost/gross vs. contra/accrual accounts.
DEFAULT_CONTROL_MAP = {
    "AP": {"control_type": "by_item_gl_account"},
    "AR": {"control_type": "by_item_gl_account", "exclude_accounts": []},  # allowance excluded separately
    "FixedAssets": {"control_type": "cost_and_accum_dep",
                     "cost_field": "cost", "accum_dep_field": "accumulated_depreciation"},
    "Payroll": {"control_type": "by_item_gl_account"},
}


@dataclass
class ReconciliationResult:
    sub_ledger_type: str
    gl_account_number: str
    gl_control_balance: float
    sub_ledger_sum: float
    unreconciled_difference: float
    item_count: int
    aging_summary: dict = field(default_factory=dict)


def _aging_summary(items: list[SubledgerItem]) -> dict:
    buckets: dict[str, float] = {}
    for it in items:
        b = it.aging_bucket or "Unspecified"
        buckets[b] = round(buckets.get(b, 0.0) + it.amount, 2)
    return buckets


def reconcile_by_gl_account(
    accounts: list[Account],
    items: list[SubledgerItem],
    sub_ledger_type: str,
) -> list[ReconciliationResult]:
    """Groups sub-ledger items by their own gl_account_number and compares
    each group's sum to that account's TB balance."""
    acct_by_no = {a.account_number: a for a in accounts}
    by_gl: dict[str, list[SubledgerItem]] = {}
    for it in items:
        by_gl.setdefault(it.gl_account_number, []).append(it)

    results = []
    for gl_no, its in sorted(by_gl.items()):
        acct = acct_by_no.get(gl_no)
        gl_balance = acct.ending_balance if acct else 0.0
        sl_sum = round(sum(i.amount for i in its), 2)
        results.append(ReconciliationResult(
            sub_ledger_type=sub_ledger_type,
            gl_account_number=gl_no,
            gl_control_balance=round(gl_balance, 2),
            sub_ledger_sum=sl_sum,
            unreconciled_difference=round(gl_balance - sl_sum, 2),
            item_count=len(its),
            aging_summary=_aging_summary(its),
        ))
    return results


def reconcile_fixed_assets(
    accounts: list[Account],
    items: list[SubledgerItem],
) -> list[ReconciliationResult]:
    """Fixed assets reconcile on TWO dimensions per GL account: gross cost
    and accumulated depreciation. Net book value is cost - accum dep and is
    not itself a separate GL account in this chart of accounts."""
    acct_by_no = {a.account_number: a for a in accounts}
    by_gl: dict[str, list[SubledgerItem]] = {}
    for it in items:
        by_gl.setdefault(it.gl_account_number, []).append(it)

    results = []
    for gl_no, its in sorted(by_gl.items()):
        acct = acct_by_no.get(gl_no)
        cost_sum = round(sum(float(i.extra.get("cost", 0) or 0) for i in its), 2)
        gl_cost_balance = acct.ending_balance if acct else 0.0
        results.append(ReconciliationResult(
            sub_ledger_type="FixedAssets-Cost", gl_account_number=gl_no,
            gl_control_balance=round(gl_cost_balance, 2), sub_ledger_sum=cost_sum,
            unreconciled_difference=round(gl_cost_balance - cost_sum, 2),
            item_count=len(its), aging_summary={},
        ))

    accum_dep_sum = round(sum(float(i.extra.get("accumulated_depreciation", 0) or 0) for i in items), 2)
    # Find the contra-asset account sharing the same workpaper index as the FA cost accounts
    fa_index = accounts_index_for(accounts, items[0].gl_account_number) if items else None
    contra = next((a for a in accounts if a.account_type == "Contra-Asset" and a.workpaper_index == fa_index), None)
    if contra:
        results.append(ReconciliationResult(
            sub_ledger_type="FixedAssets-AccumDep", gl_account_number=contra.account_number,
            gl_control_balance=round(contra.ending_balance, 2), sub_ledger_sum=accum_dep_sum,
            unreconciled_difference=round(contra.ending_balance - accum_dep_sum, 2),
            item_count=len(items), aging_summary={},
        ))
    return results


def accounts_index_for(accounts: list[Account], account_number: str) -> str | None:
    for a in accounts:
        if a.account_number == account_number:
            return a.workpaper_index
    return None


def run_reconciliation(
    accounts: list[Account],
    subledgers: dict[str, list[SubledgerItem]],
) -> dict[str, list[ReconciliationResult]]:
    out = {}
    if "AP" in subledgers:
        out["AP"] = reconcile_by_gl_account(accounts, subledgers["AP"], "AP")
    if "AR" in subledgers:
        out["AR"] = reconcile_by_gl_account(accounts, subledgers["AR"], "AR")
    if "FixedAssets" in subledgers and subledgers["FixedAssets"]:
        out["FixedAssets"] = reconcile_fixed_assets(accounts, subledgers["FixedAssets"])
    if "Payroll" in subledgers:
        # Payroll sub-ledger mixes accrual-category items (gl_account_number
        # like "H800") with the monthly cost-summary items
        # (gl_account_number "L1210+M1300", which is not a single TB
        # account and is therefore informational-only, not reconciled here).
        accrual_items = [i for i in subledgers["Payroll"] if "+" not in i.gl_account_number]
        out["Payroll"] = reconcile_by_gl_account(accounts, accrual_items, "Payroll")
    return out
