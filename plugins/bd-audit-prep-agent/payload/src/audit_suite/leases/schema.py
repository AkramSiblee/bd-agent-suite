"""
The Phase 1 <-> Phase 2 contract.

A `LeaseRecord` is what a Claude Code session writes, one JSON file per contract, to
`extracted/<engagement>/lease_records/<contract_id>.json`, after reading the actual PDF and
applying `skills/workflow-skill.md` Steps 2-7. Phase 2 (this codebase's engine) only ever reads
these records -- it never re-derives a judgment call from raw text.

Every field that came from reading a document carries a `confidence` and, when `extracted`, a
`source_ref` (e.g. "RE-001_HQ_Office_Lease_Calgary.pdf, Section 2"). This is what makes Phase 1
auditable despite not being code: a reviewer can trace every number back to a page reference or
see it was inferred, and every judgment call model below requires a `reasoning` string rather
than a bare conclusion.
"""
from __future__ import annotations

from datetime import date
from typing import Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, Field, model_validator

Confidence = Literal["extracted", "inferred", "not_found"]

T = TypeVar("T")


class Extracted(BaseModel, Generic[T]):
    """A single field pulled from a contract, with its provenance."""

    value: Optional[T] = None
    confidence: Confidence = "not_found"
    source_ref: Optional[str] = None

    @model_validator(mode="after")
    def _require_source_ref_when_extracted(self):
        if self.confidence == "extracted" and not self.source_ref:
            raise ValueError("confidence='extracted' requires a source_ref (file + page/section)")
        return self


class Money(BaseModel):
    amount: float
    currency: str
    is_thousands: bool = False

    def to_base_units(self) -> float:
        return self.amount * 1000 if self.is_thousands else self.amount


# --------------------------------------------------------------------------- option analysis

class EconomicPenaltyAnalysis(BaseModel):
    """Step 5: structured, shown-not-just-concluded reasonably-certain test."""

    sunk_cost: Optional[Money] = None
    relocation_or_disruption_cost: Optional[Money] = None
    contractual_penalty: Optional[Money] = None
    remaining_payments_if_not_exercised: Optional[Money] = None
    penalty_to_remaining_payments_ratio: Optional[float] = None
    reasoning: str
    conclusion: Literal["reasonably_certain", "not_reasonably_certain"]


class OptionTerm(BaseModel):
    option_type: Literal["renewal", "purchase", "termination"]
    stated_terms: Extracted[str] = Field(default_factory=Extracted)
    term_months: Optional[int] = None
    price: Optional[Money] = None  # for purchase options
    analysis: Optional[EconomicPenaltyAnalysis] = None


# --------------------------------------------------------------------------- embedded lease

class EmbeddedLeaseScreen(BaseModel):
    """Step 4: full three-part test, applied to non-standalone-lease contracts."""

    applicable: bool  # False for contracts that are already standalone leases
    identified_asset: Optional[bool] = None
    identified_asset_reasoning: Optional[str] = None
    substantially_all_economic_benefits: Optional[bool] = None
    economic_benefits_reasoning: Optional[str] = None
    right_to_direct_use: Optional[bool] = None
    direct_use_reasoning: Optional[str] = None
    conclusion: Literal["embedded_lease_present", "embedded_lease_absent", "not_applicable"]


# --------------------------------------------------------------------------- sale-leaseback / sublease / related-party

class SaleLeasebackAssessment(BaseModel):
    is_sale_leaseback: bool
    control_transferred: Optional[bool] = None
    reasoning: Optional[str] = None
    conclusion: Literal["qualifies_as_sale", "financing_arrangement", "not_applicable"]


class SubleaseInfo(BaseModel):
    is_sublease_of_head_lease: bool = False  # this record IS a sublease
    head_lease_contract_id: Optional[str] = None
    has_sublease_out: bool = False  # this record's asset IS subleased to a third party
    sublease_contract_id: Optional[str] = None
    sublease_classification: Optional[Literal["finance", "operating"]] = None


class RelatedPartyInfo(BaseModel):
    is_related_party: bool = False
    relationship: Optional[str] = None
    priced_at_market: Optional[bool] = None


# --------------------------------------------------------------------------- modification / component / discount rate

class DiscountRateInfo(BaseModel):
    tier: Literal["implicit", "ibr", "risk_free"]
    rate: Optional[float] = None
    implicit_rate_determinable: bool = False
    reasoning: str


class ModificationTest(BaseModel):
    is_amendment: bool
    base_contract_id: Optional[str] = None
    base_contract_resolved: Optional[bool] = None  # set False by validators if base_contract_id doesn't resolve
    effective_date: Optional[date] = None
    priced_at_standalone_price: Optional[bool] = None
    grants_additional_right_of_use: Optional[bool] = None
    reasoning: Optional[str] = None
    conclusion: Literal["modification", "separate_contract", "not_applicable"] = "not_applicable"

    # Only populated when conclusion == "modification" -- what changes about the BASE lease's
    # remaining schedule as of effective_date. A "separate_contract" conclusion needs none of
    # this: it is scheduled independently like any standalone lease, keyed by its own contract_id.
    revised_expiry_date: Optional[date] = None
    revised_total_monthly_payment: Optional[Money] = None
    new_discount_rate: Optional[DiscountRateInfo] = None


class ComponentAllocation(BaseModel):
    is_bundled: bool = False
    combine_election_made: bool = False
    lease_component_ssp: Optional[Money] = None
    nonlease_component_ssp: Optional[Money] = None
    allocation_basis: Optional[str] = None
    ssp_data_available: bool = True


class ResidualValueGuarantee(BaseModel):
    guaranteed_amount: Optional[Money] = None
    probable_amount_owed: Optional[Money] = None


class FxInfo(BaseModel):
    is_foreign_currency: bool = False
    functional_currency: str
    commencement_fx_rate_to_group_currency: Optional[float] = None
    period_end_fx_rates: dict[str, float] = Field(default_factory=dict)  # ISO date -> rate to group currency


class Escalation(BaseModel):
    kind: Literal["none", "fixed", "index_linked"] = "none"
    fixed_rate: Optional[float] = None
    index_name: Optional[str] = None
    index_floor: Optional[float] = None
    index_cap: Optional[float] = None
    # Month (counted from commencement, 0-based) of the first increase; later increases follow every 12 months.
    # None = the usual first anniversary (12). "Fixed for four years, then +3% a year" is 48.
    first_increase_month: Optional[int] = None


class ReassessmentEvent(BaseModel):
    trigger_date: date
    description: str
    source_ref: Optional[str] = None
    changes_conclusion: Optional[str] = None  # e.g. "renewal now reasonably certain"


class IndexResetEvent(BaseModel):
    reset_date: date
    unadjusted_index_change: Optional[float] = None
    applied_rate_after_floor_cap: float
    source_ref: Optional[str] = None


class ClassificationInputs(BaseModel):
    ownership_transfers: Optional[bool] = None
    purchase_option_reasonably_certain: Optional[bool] = None
    lease_term_major_part_of_economic_life: Optional[bool] = None
    pv_substantially_all_fair_value: Optional[bool] = None
    asset_specialized_no_alternative_use: Optional[bool] = None


class Flag(BaseModel):
    code: str
    description: str


# --------------------------------------------------------------------------- top-level record

class LeaseRecord(BaseModel):
    contract_id: str
    file_name: str
    base_contract_id: Optional[str] = None  # set if this document is an amendment/notice/memo
    counterparty: str
    asset_description: Extracted[str] = Field(default_factory=Extracted)
    legal_entity: str
    functional_currency: str
    related_party: RelatedPartyInfo = Field(default_factory=RelatedPartyInfo)

    commencement_date: Optional[date] = None
    expiry_date: Optional[date] = None
    base_term_months: Optional[int] = None
    status_as_filed: Literal["active", "expired", "terminated"] = "active"
    status_conflict_flag: bool = False

    is_embedded_lease_candidate: bool = False
    embedded_lease_screen: Optional[EmbeddedLeaseScreen] = None

    modification_test: Optional[ModificationTest] = None
    sale_leaseback: Optional[SaleLeasebackAssessment] = None
    sublease: SubleaseInfo = Field(default_factory=SubleaseInfo)
    component_allocation: ComponentAllocation = Field(default_factory=ComponentAllocation)

    base_payment: Optional[Money] = None
    payment_frequency: Literal["monthly", "quarterly", "annual"] = "monthly"
    escalation: Escalation = Field(default_factory=Escalation)
    variable_payment_basis: Optional[str] = None

    options: list[OptionTerm] = Field(default_factory=list)
    residual_value_guarantee: Optional[ResidualValueGuarantee] = None
    initial_direct_costs: Optional[Money] = None
    incentives: Optional[Money] = None
    restoration_obligation: Optional[str] = None

    discount_rate: Optional[DiscountRateInfo] = None
    fx: Optional[FxInfo] = None
    classification_inputs: ClassificationInputs = Field(default_factory=ClassificationInputs)

    short_term_candidate: bool = False
    low_value_candidate: bool = False
    low_value_asset_value: Optional[Money] = None

    reassessment_events: list[ReassessmentEvent] = Field(default_factory=list)
    index_reset_events: list[IndexResetEvent] = Field(default_factory=list)

    structural_flags: list[Flag] = Field(default_factory=list)
    judgment_flags: list[Flag] = Field(default_factory=list)

    # Set true by step2_validate_population (duplicates) or Phase 1 (orphan amendments,
    # subsequent-event memos that aren't leases themselves) -- excluded contracts still get a
    # LeaseRecord and a flag, they just don't flow into the amortization schedule.
    exclude_from_amortization: bool = False
    exclusion_reason: Optional[str] = None

    extraction_notes: Optional[str] = None

    def renewal_reasonably_certain(self) -> bool:
        return any(
            o.option_type == "renewal" and o.analysis and o.analysis.conclusion == "reasonably_certain"
            for o in self.options
        )

    def purchase_reasonably_certain(self) -> bool:
        return any(
            o.option_type == "purchase" and o.analysis and o.analysis.conclusion == "reasonably_certain"
            for o in self.options
        )
