"""Module 5 — JE Testing.

Implements the 8 fraud-risk criteria from ISA 240 / AU-C 240 / AS 2401 as
independent, named, threshold-configurable rules. Every flagged entry
reports WHICH rule(s) it triggered -- never a single opaque risk score --
so the reviewing auditor can assess rather than rubber-stamp.

Each rule function has the same signature: (entry, context) -> bool. This
makes the rule set genuinely extensible (Module 5's spec explicitly calls
for this): adding a firm-specific or industry-specific rule means writing
one more function and adding it to RULES, not touching the engine.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict, Counter

from audit_suite.core import calendars
from .models import GLEntry, EngagementConfig

# Weekends and public holidays come from audit_suite.core.calendars, keyed by the engagement's
# jurisdiction_country (Bangladesh: Friday-Saturday weekend; holiday lists in knowledge/calendars/).


@dataclass
class RuleContext:
    """Precomputed lookups every rule may need, built once per run."""
    allow_listed_preparers: tuple
    allow_listed_description_substrings: tuple
    round_dollar_threshold: float
    large_entry_no_doc_threshold: float
    preparer_role_map: dict  # user_id -> role/normal_je_role classification
    posting_role_users: set  # user_ids expected to post JEs at all
    role_data_available: bool = True  # False = no A7 access log, so Rules 1-2 can't be evaluated
    country: str | None = None  # jurisdiction_country: sets the weekend and the holiday calendar


@dataclass
class JEFlag:
    entry_id: str
    rule: str
    detail: str


def is_allow_listed(entry: GLEntry, ctx: RuleContext) -> bool:
    if entry.prepared_by in ctx.allow_listed_preparers:
        return True
    desc = (entry.description or "").lower()
    return any(sub.lower() in desc for sub in ctx.allow_listed_description_substrings)


# --- Rule 1: unusual account/user combination -----------------------------
# Contra-asset (system/controller-adjusted) accounts should only be touched
# by finance staff at controller level or above; anyone else posting there
# is the "unrelated account for that user" pattern this rule targets.
SENIOR_FINANCE_KEYWORDS = ("controller", "accountant", "cfo", "chief financial officer")


def rule_unusual_account_or_user(entry: GLEntry, ctx: RuleContext, account_type: str) -> str | None:
    if account_type != "Contra-Asset":
        return None
    role = (ctx.preparer_role_map.get(entry.prepared_by, "") or "").lower()
    if not any(k in role for k in SENIOR_FINANCE_KEYWORDS) and entry.prepared_by not in ctx.allow_listed_preparers:
        return (f"Posted to a system/controller-adjusted contra-asset account by "
                f"{entry.prepared_by} (role: {ctx.preparer_role_map.get(entry.prepared_by, 'unknown')})")
    return None


# --- Rule 2: entry by a user outside their normal posting pattern ---------
def rule_outside_normal_role(entry: GLEntry, ctx: RuleContext) -> str | None:
    if entry.prepared_by and entry.prepared_by not in ctx.posting_role_users:
        role = ctx.preparer_role_map.get(entry.prepared_by, "unknown role")
        return f"Preparer {entry.prepared_by} ({role}) has no JE-prepare permission on file"
    return None


# --- Rule 3a: top-side / period-end entries to sensitive accounts ---------
TOPSIDE_SENSITIVE_TYPES = {"Equity"}


TOPSIDE_FINAL_DAYS = 4   # the period-end date and the three days before it (31 Dec: 28-31 Dec; 30 Jun: 27-30 Jun)


def rule_topside_period_end(entry: GLEntry, ctx: RuleContext, account_type: str, fiscal_period_end=None) -> str | None:
    """The final days of the engagement's own financial year (Bangladesh: usually 30 June), not of December."""
    if account_type not in TOPSIDE_SENSITIVE_TYPES:
        return None
    if fiscal_period_end is None:
        in_window = entry.posting_date.month == 12 and entry.posting_date.day >= 28
    else:
        in_window = 0 <= (fiscal_period_end - entry.posting_date).days < TOPSIDE_FINAL_DAYS
    if in_window:
        return "Top-side entry to an equity account in the final days of the period"
    return None


# --- Rule 3b: post-close / backdated entries ------------------------------
def rule_post_close_backdated(entry: GLEntry, ctx: RuleContext, fiscal_period_end) -> str | None:
    if entry.posting_date > fiscal_period_end and entry.effective_date and entry.effective_date <= fiscal_period_end:
        return (f"Posted {entry.posting_date.isoformat()}, after period end "
                f"({fiscal_period_end.isoformat()}), but backdated to effective date "
                f"{entry.effective_date.isoformat()}")
    return None


# --- Rule 4: round-dollar / patterned amounts -----------------------------
def rule_round_dollar(entry: GLEntry, ctx: RuleContext) -> str | None:
    if ctx.round_dollar_threshold <= 0:
        return None
    if entry.amount > 0 and entry.amount % ctx.round_dollar_threshold == 0 and entry.amount >= 10000:
        return f"Amount {entry.amount:,.2f} is an exact multiple of {ctx.round_dollar_threshold:,.0f}"
    return None


# --- Rule 5: missing / generic description --------------------------------
GENERIC_DESCRIPTIONS = {"misc", "n/a", "na", "adjustment", "various", "reclass", "other"}


def rule_missing_or_generic_description(entry: GLEntry, ctx: RuleContext) -> str | None:
    desc = (entry.description or "").strip().lower()
    if desc == "":
        return "Description field is empty"
    if desc in GENERIC_DESCRIPTIONS:
        return f'Description is generic/boilerplate ("{entry.description}")'
    return None


# --- Rule 6: intercompany / related-party ---------------------------------
RELATED_PARTY_ACCOUNT_PREFIXES = ("P1600", "P1610", "I930")


def rule_related_party(entry: GLEntry, ctx: RuleContext) -> str | None:
    if entry.account_number in RELATED_PARTY_ACCOUNT_PREFIXES:
        return f"Posted to a related-party/intercompany account ({entry.account_number})"
    desc = (entry.description or "").lower()
    if "intercompany" in desc or "related party" in desc or "related-party" in desc:
        return "Description references an intercompany/related-party transaction"
    return None


# --- Rule 7: weekend / holiday postings ------------------------------------
def rule_weekend_or_holiday(entry: GLEntry, ctx: RuleContext) -> str | None:
    d = entry.posting_date
    if calendars.is_weekend(d, ctx.country):
        return f"Posted on a weekend ({d.strftime('%A')}, {d.isoformat()})"
    holiday = calendars.holidays(ctx.country).get(d)
    if holiday:
        return f"Posted on a public holiday ({holiday}, {d.isoformat()})"
    return None


# --- Rule 8: large entries with no supporting-document reference ----------
def rule_large_no_doc_ref(entry: GLEntry, ctx: RuleContext) -> str | None:
    if entry.amount >= ctx.large_entry_no_doc_threshold and not (entry.supporting_doc_ref or "").strip():
        return (f"Amount {entry.amount:,.2f} exceeds the no-doc-ref threshold "
                f"({ctx.large_entry_no_doc_threshold:,.0f}) with no supporting_doc_ref on file")
    return None


def evaluate_entry(entry: GLEntry, ctx: RuleContext, account_type: str, fiscal_period_end) -> list[JEFlag]:
    if is_allow_listed(entry, ctx):
        return []
    flags = []
    checks = []
    if ctx.role_data_available:
        # Without a user/role roster every preparer would look unauthorized, so
        # these two rules are skipped (and reported as not performed) rather
        # than flagging every entry.
        checks += [
            ("Rule1-UnusualAccountOrUser", rule_unusual_account_or_user(entry, ctx, account_type)),
            ("Rule2-OutsideNormalRole", rule_outside_normal_role(entry, ctx)),
        ]
    checks += [
        ("Rule3a-TopsidePeriodEnd", rule_topside_period_end(entry, ctx, account_type, fiscal_period_end)),
        ("Rule3b-PostCloseBackdated", rule_post_close_backdated(entry, ctx, fiscal_period_end)),
        ("Rule4-RoundDollar", rule_round_dollar(entry, ctx)),
        ("Rule5-MissingOrGenericDescription", rule_missing_or_generic_description(entry, ctx)),
        ("Rule6-RelatedParty", rule_related_party(entry, ctx)),
        ("Rule7-WeekendOrHoliday", rule_weekend_or_holiday(entry, ctx)),
        ("Rule8-LargeNoDocRef", rule_large_no_doc_ref(entry, ctx)),
    ]
    for rule_name, detail in checks:
        if detail:
            flags.append(JEFlag(entry_id=entry.entry_id, rule=rule_name, detail=detail))
    return flags


@dataclass
class JETestingResult:
    entry_id: str
    account_number: str
    amount: float
    debit_credit: str
    posting_date: str
    prepared_by: str
    approved_by: str
    rules_triggered: list[str]
    risk_score: int
    disposition: str = "Open"


POSTING_CAPABLE_KEYWORDS = (
    "je prepare", "invoice entry", "cash application", "payroll processing",
    "data entry", "ar posting", "recurring auto-posting",
)


ROLE_BASED_RULES = ("Rule1-UnusualAccountOrUser", "Rule2-OutsideNormalRole")


def build_rule_context(config: EngagementConfig, access_log: list | None) -> RuleContext:
    """access_log: list[AccessLogRow] as loaded from Input A7, or None when
    the engagement has no access log (ROLE_BASED_RULES are then skipped). Posting
    authority and role are derived directly from each user's
    ROLE_DEFINITION row (permission_scope text) -- no separate hardcoded
    roster required, so this works against any client's access-log export
    that follows the A7 schema. A role counts as posting-capable if its
    permission_scope mentions any recognized transaction-entry capability
    (not just the literal phrase "JE Prepare") -- an "Invoice Entry Only"
    clerk legitimately creates GL entries even though they can't approve
    them; that distinction is what SoD testing (Module 8) is for, not
    Rule 2 here."""
    role_defs = [r for r in (access_log or []) if r.action_type == "ROLE_DEFINITION"]
    role_map = {r.user_id: r.role for r in role_defs}
    posting_users = {r.user_id for r in role_defs
                      if any(k in r.permission_scope.lower() for k in POSTING_CAPABLE_KEYWORDS)}
    return RuleContext(
        allow_listed_preparers=config.je_allow_listed_preparers,
        allow_listed_description_substrings=config.je_allow_listed_description_substrings,
        round_dollar_threshold=config.je_round_dollar_threshold,
        large_entry_no_doc_threshold=config.je_large_entry_no_doc_threshold,
        preparer_role_map=role_map,
        posting_role_users=posting_users,
        role_data_available=access_log is not None,
        country=config.jurisdiction_country,
    )


def run_je_testing(
    gl_entries: list[GLEntry],
    accounts: list,
    config: EngagementConfig,
    access_log: list | None,
) -> list[JETestingResult]:
    ctx = build_rule_context(config, access_log)
    acct_type_by_no = {a.account_number: a.account_type for a in accounts}
    results = []
    for entry in gl_entries:
        acct_type = acct_type_by_no.get(entry.account_number, "")
        flags = evaluate_entry(entry, ctx, acct_type, config.fiscal_period_end)
        if not flags:
            continue
        rules = [f.rule for f in flags]
        results.append(JETestingResult(
            entry_id=entry.entry_id, account_number=entry.account_number,
            amount=entry.amount, debit_credit=entry.debit_credit,
            posting_date=entry.posting_date.isoformat(), prepared_by=entry.prepared_by,
            approved_by=entry.approved_by, rules_triggered=rules, risk_score=len(rules),
        ))
    return results
