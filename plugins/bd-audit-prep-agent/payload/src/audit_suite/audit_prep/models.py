"""Core data models shared across all Audit Prep Agent modules.

These are deliberately plain dataclasses (no ORM, no pandas dependency baked
into the model layer) so every module can be unit tested with in-memory
objects, independent of how the data was loaded.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class EngagementConfig:
    engagement_id: str
    client_name: str
    jurisdiction_country: str
    fiscal_period_start: date
    fiscal_period_end: date
    comparative_period: str
    standards_framework: str
    local_standards_variant: str
    accounting_framework: str
    overall_materiality: float
    performance_materiality: float
    clearly_trivial_threshold: float
    confidence_level: float
    expected_error_rate: float
    functional_currency: str
    workpaper_index_scheme: str
    amount_sign_convention: str
    entity_id: str
    je_round_dollar_threshold: float = 1000.0
    je_large_entry_no_doc_threshold: float = 25000.0
    je_manual_approval_threshold: float = 15000.0
    je_allow_listed_preparers: tuple = field(default_factory=tuple)
    je_allow_listed_description_substrings: tuple = field(default_factory=tuple)
    sampling_tolerable_misstatement_pct: float = 1.0
    sampling_random_seed: int = 20260916
    variance_flag_abs: float = 50000.0
    variance_flag_pct: float = 0.15
    confirmations_individually_significant_threshold: float = 60000.0
    input_files: dict = field(default_factory=dict)
    column_mapping: dict = field(default_factory=dict)


@dataclass
class Account:
    account_number: str
    account_name: str
    account_type: str          # Asset / Liability / Equity / Revenue / Expense / Contra-Asset / Memo
    workpaper_index: str
    ending_balance: float
    prior_period_balance: float
    currency: str
    entity_id: str

    @property
    def normal_side(self) -> str:
        """Debit or Credit -- which side increases this account's reported balance."""
        if self.account_type in ("Asset", "Expense"):
            return "Debit"
        if self.account_type in ("Liability", "Equity", "Revenue", "Contra-Asset"):
            return "Credit"
        return "N/A"  # Memo accounts

    @property
    def is_pnl(self) -> bool:
        return self.account_type in ("Revenue", "Expense")

    def required_net_movement(self) -> float:
        """Net movement (in reporting-magnitude terms) the GL Detail must sum to."""
        if self.account_type == "Memo":
            return 0.0
        if self.is_pnl:
            return self.ending_balance
        return self.ending_balance - self.prior_period_balance


@dataclass
class GLEntry:
    entry_id: str
    account_number: str
    posting_date: date
    amount: float               # always positive; debit_credit carries the sign
    debit_credit: str           # "D" or "C"
    description: str
    prepared_by: str
    effective_date: Optional[date] = None
    approved_by: str = ""
    source_module: str = ""
    supporting_doc_ref: str = ""

    def contribution(self, normal_side: str) -> float:
        """Signed contribution to the account's reporting-magnitude balance."""
        if normal_side == "Debit":
            return self.amount if self.debit_credit == "D" else -self.amount
        else:
            return self.amount if self.debit_credit == "C" else -self.amount


@dataclass
class SubledgerItem:
    sub_ledger_type: str         # AP / AR / FixedAssets / Payroll
    item_id: str
    gl_account_number: str
    amount: float
    transaction_date: Optional[date] = None
    counterparty: str = ""
    status: str = ""
    aging_bucket: str = ""
    extra: dict = field(default_factory=dict)  # category-specific fields (cost, NBV, etc.)


@dataclass
class ConfirmationRecord:
    document_type: str          # BankStatement / ARConfirmation / APConfirmation
    counterparty: str
    stated_balance: float
    as_of_date: Optional[date]
    response_type: str = ""     # Positive / Negative / ""
    confirmation_protocol: str = ""
    note: str = ""


@dataclass
class AccessLogRow:
    user_id: str
    name: str
    role: str = ""
    permission_scope: str = ""
    action_timestamp: str = ""
    action_type: str = ""
    action_detail: str = ""
    sod_flag: str = ""
