"""Shared helpers used by more than one rule module."""
from __future__ import annotations

from datetime import date

import pandas as pd


def entities_in_grace_period(entities_df: pd.DataFrame, run_date: date, grace_months: int) -> set:
    """
    Entities acquired/onboarded within `grace_months` of run_date. Used by
    R06 (novel account pairs) and R12 (automation-mismatch) -- a newly
    acquired entity's pairings AND its historical automation profile are
    both artifacts of it being new to the consolidated population, not
    genuine anomalies. See Skill Spec Section 9.
    """
    if entities_df is None or entities_df.empty or "Acquisition_Date" not in entities_df.columns:
        return set()
    graced = set()
    for _, row in entities_df.iterrows():
        acq = row.get("Acquisition_Date")
        if pd.isna(acq) or acq == "":
            continue
        acq_date = pd.to_datetime(acq).date()
        months_since = (run_date.year - acq_date.year) * 12 + (run_date.month - acq_date.month)
        if months_since <= grace_months:
            graced.add(row.get("Entity_ID"))
    return graced


def routine_intercompany_accounts(context: dict, rule_id: str) -> set:
    """Account codes whose chart-of-accounts name marks them as intercompany, when `rule_id` is listed in
    `routine_intercompany_exempt_rules`. A funding leg between group entities is a routine round-sum, once-a-period
    pairing (Skill Spec Section 6, R03 and R06 false-positive drivers); it is not novel or suspicious merely for
    that. Scrutiny of intercompany and related-party entries belongs to R13 once the engagement configures it.
    Empty when the engagement has no chart of accounts or turns the exemption off."""
    config = context["config"]
    if rule_id not in (config.get("routine_intercompany_exempt_rules") or []):
        return set()
    keywords = [k.lower() for k in (config.get("routine_intercompany_keywords") or []) if k]
    coa = context.get("reference_tables", {}).get("chart_of_accounts_sheet")
    if not keywords or coa is None or getattr(coa, "empty", True):
        return set()
    code_col = next((c for c in coa.columns if "code" in str(c).lower()), coa.columns[0])
    name_col = next((c for c in coa.columns if "name" in str(c).lower()), None)
    if name_col is None:
        return set()
    return {str(r[code_col]).strip() for _, r in coa.iterrows()
            if any(k in str(r[name_col]).lower() for k in keywords)}


def touches(row, accounts: set) -> bool:
    return bool(accounts) and (str(row.get("primary_debit_account")).strip() in accounts
                               or str(row.get("primary_credit_account")).strip() in accounts)


def text_or_blank(value) -> str:
    """Cell value as stripped text; None, NaN and whitespace all become "".

    Blank spreadsheet cells arrive as NaN, which is truthy and stringifies to
    "nan" -- testing `value or ""` would treat a blank cell as present."""
    if value is None:
        return ""
    try:
        import pandas as _pd
        if _pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()
