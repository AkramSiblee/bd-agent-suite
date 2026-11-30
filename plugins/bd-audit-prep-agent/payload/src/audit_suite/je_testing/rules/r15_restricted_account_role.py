"""
R15 -- Restricted Account Posted by Unauthorised Role. Skill Spec Section 6, R15.
Standard reference: ISA 240.A44 (entries made to unrelated, unusual or seldom-used
accounts) / AS 2401.61 (entries by individuals who typically do not make entries).

Ported from the audit-prep module's Rule 1. Some accounts (contra-assets,
reserves, equity, system-adjusted balances) should only be posted by finance
staff at controller level or above. Different from R11(b): R11(b) asks "does
this person normally post journals at all?"; R15 asks "may this person's role
post to *this* account?".

Configuration:
- restricted_accounts:            account codes only authorised roles may post to
- restricted_account_categories:  Chart_of_Accounts Account_Category values treated the same way
- authorised_role_keywords:       Preparer_Roster Role substrings that are authorised

Needs the Preparer_Roster reference table (Role column). Without it, or with no
restricted accounts configured, the rule is NOT PERFORMED and says why.
"""
from __future__ import annotations

import pandas as pd

from audit_suite.je_testing.rules._shared import text_or_blank


def _restricted_codes(config: dict, coa: pd.DataFrame) -> set[str]:
    codes = {str(a).strip() for a in (config.get("restricted_accounts") or []) if str(a).strip()}
    cats = {str(c).strip().lower() for c in (config.get("restricted_account_categories") or [])}
    if cats and coa is not None and not coa.empty and {"Account_Code", "Account_Category"} <= set(coa.columns):
        mask = coa["Account_Category"].astype(str).str.strip().str.lower().isin(cats)
        codes |= set(coa.loc[mask, "Account_Code"].astype(str).str.strip())
    return codes


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    tables = context.get("reference_tables", {})
    notes = context.setdefault("data_completeness_notes", [])
    restricted = _restricted_codes(config, tables.get("chart_of_accounts_sheet"))
    if not restricted:
        notes.append("R15 (restricted account posted by unauthorised role) NOT PERFORMED: no "
                     "restricted_accounts or restricted_account_categories configured (or none matched "
                     "the Chart_of_Accounts).")
        return []
    roster = tables.get("preparer_roster_sheet")
    if roster is None or roster.empty or not {"Preparer_ID", "Role"} <= set(roster.columns):
        notes.append("R15 (restricted account posted by unauthorised role) NOT PERFORMED: no "
                     "Preparer_Roster with Preparer_ID and Role columns was supplied, so roles are unknown.")
        return []

    roles = dict(zip(roster["Preparer_ID"].astype(str).str.strip(), roster["Role"].astype(str)))
    authorised = [k.lower() for k in (config.get("authorised_role_keywords") or [])]
    flags = []
    for _, row in je_headers.iterrows():
        hit = sorted(restricted.intersection(row.get("account_codes") or []))
        if not hit:
            continue
        preparer = text_or_blank(row.get("preparer_id"))
        role = roles.get(preparer)
        if role is not None and any(k in role.lower() for k in authorised):
            continue
        flags.append({
            "je_id": row["je_id"], "rule_id": "R15", "rule_name": "Restricted Account Posted by Unauthorised Role",
            "weight": config["rule_weights"]["R15"],
            "trigger_values": {"restricted_accounts": hit, "preparer_id": preparer,
                               "role": role if role is not None else "not on roster"},
            "standard_reference": "ISA 240.A44 / AS 2401.61",
        })
    return flags
