#!/usr/bin/env python3
"""
Generates the Phase 1 output fixtures for `sample_engagement` -- what a Claude Code session would
write after reading the 26-document population per CLAUDE.md. This is a REPRESENTATIVE SUBSET (14
of the 26 documents), chosen to exercise every engine mechanism at least once; see
README.md "Current status" for what's intentionally not extracted in this pass.

Run once to (re)populate Working/05_Leases/lease_records/. Safe to re-run --
overwrites deterministically, no randomness.
"""
import sys
from pathlib import Path

from audit_suite.core.paths import working_dir


from audit_suite.leases.schema import (  # noqa: E402
    ClassificationInputs, ComponentAllocation, DiscountRateInfo, EconomicPenaltyAnalysis,
    EmbeddedLeaseScreen, Escalation, Extracted, Flag, FxInfo, IndexResetEvent, LeaseRecord,
    ModificationTest, Money, OptionTerm, ReassessmentEvent, RelatedPartyInfo,
    ResidualValueGuarantee, SaleLeasebackAssessment, SubleaseInfo,
)

OUT_DIR = working_dir("leases") / "lease_records"   # Working/05_Leases/lease_records/
OUT_DIR.mkdir(parents=True, exist_ok=True)


def money(amount, currency="USD"):
    return Money(amount=amount, currency=currency)


def write(record: LeaseRecord):
    path = OUT_DIR / f"{record.contract_id}.json"
    path.write_text(record.model_dump_json(indent=2, exclude_none=False))
    print("wrote", path)


# --------------------------------------------------------------------------- RE-001
write(LeaseRecord(
    contract_id="RE-001", file_name="RE-001_HQ_Office_Lease_Calgary.pdf",
    counterparty="Bowview Properties Ltd.", legal_entity="Solstice Industrial Group (Canada) Inc.",
    functional_currency="CAD",
    asset_description=Extracted(value="22,400 sq ft, 6th floor, 700 Centre Street SE, Calgary",
                                 confidence="extracted", source_ref="RE-001, Section 1"),
    commencement_date="2023-07-01", expiry_date="2028-06-30", base_term_months=60,
    status_as_filed="active",
    base_payment=money(18500, "CAD"), payment_frequency="monthly",
    escalation=Escalation(kind="fixed", fixed_rate=0.025),
    options=[OptionTerm(
        option_type="renewal", term_months=60,
        stated_terms=Extracted(value="One 5-year renewal option, 9 months' notice", confidence="extracted",
                                source_ref="RE-001, Section 3"),
        analysis=EconomicPenaltyAnalysis(
            reasoning="No leasehold-improvement sunk cost was disclosed for this office space beyond "
                      "ordinary fit-out, and renewal rent resets to fair market value (no below-market "
                      "incentive to renew). No economic penalty evidence supports a reasonably-certain "
                      "conclusion on the information available.",
            conclusion="not_reasonably_certain",
        ),
    )],
    residual_value_guarantee=None,
    restoration_obligation="Restore to base building condition; no cost estimate agreed as of execution.",
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit in the lease stated; default to IBR."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
    structural_flags=[Flag(code="ARO_NO_COST_ESTIMATE",
                            description="RE-001: restoration obligation exists but no cost estimate is "
                                        "agreed -- cannot accrue an ARO amount.")],
    extraction_notes="CAD 5-10yr IBR band is not in the rate table even accounting for the renewal option "
                      "(which is concluded not reasonably certain, so base term of 5 years applies) -- "
                      "5yr falls at the boundary of the 3-5yr CAD band, which IS available (0.054); "
                      "resolves fine.",
))

# --------------------------------------------------------------------------- RE-002 (base)
write(LeaseRecord(
    contract_id="RE-002", file_name="RE-002_Distribution_Warehouse_Lease_Ohio.pdf",
    counterparty="Heartland Logistics Realty LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    asset_description=Extracted(value="185,000 sq ft distribution facility, Columbus, OH",
                                 confidence="extracted", source_ref="RE-002, Section 1"),
    commencement_date="2022-01-01", expiry_date="2028-12-31", base_term_months=84,
    status_as_filed="active",
    base_payment=money(42000), payment_frequency="monthly",
    escalation=Escalation(kind="index_linked", index_name="CPI-U", index_floor=0.02, index_cap=0.05),
    options=[OptionTerm(
        option_type="purchase",
        stated_terms=Extracted(value="Right of first refusal at FMV if Lessor elects to sell",
                                confidence="extracted", source_ref="RE-002, Section 3"),
        analysis=EconomicPenaltyAnalysis(
            reasoning="A right of first refusal at fair market value, contingent on the Lessor's own "
                      "election to sell, is not a bargain purchase option and creates no economic "
                      "incentive to exercise -- it is not exercisable at Lessee's discretion at all.",
            conclusion="not_reasonably_certain",
        ),
    )],
    index_reset_events=[IndexResetEvent(
        reset_date="2025-01-01",
        unadjusted_index_change=0.061,
        applied_rate_after_floor_cap=0.05,
        source_ref="RE-002-CPI-NOTICE_Annual_Rent_Adjustment_Notice_Year3.pdf",
    )],
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit in the lease stated; default to IBR."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
    extraction_notes="Initial measurement treats the CPI floor (2%) as in-substance-fixed escalation per "
                      "amortization.py's generate_monthly_payments. The Dec 2024 notice capped the actual "
                      "reset at 5% -- see RE-002-AM1 for how the modification splice picks up the "
                      "post-2024 rent level; a full production build would also apply a standalone "
                      "index-reset remeasurement at the 2025 anniversary independent of the amendment.",
))

# --------------------------------------------------------------------------- RE-002-AM1 (modification)
write(LeaseRecord(
    contract_id="RE-002-AM1", file_name="RE-002-AM1_First_Amendment_Warehouse_Lease.pdf",
    base_contract_id="RE-002",
    counterparty="Heartland Logistics Realty LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    modification_test=ModificationTest(
        is_amendment=True, base_contract_id="RE-002", base_contract_resolved=True,
        effective_date="2024-05-01",
        priced_at_standalone_price=False,
        grants_additional_right_of_use=True,
        reasoning="The expansion space's negotiated rent ($6,600/mo) is materially below the parties' own "
                  "stated standalone market rate for that space ($11,000/mo) -- priced below standalone "
                  "selling price, so this is a modification of the existing lease, not a separate "
                  "contract, per ASC 842-10-25-8.",
        conclusion="modification",
        revised_expiry_date="2030-12-31",
        revised_total_monthly_payment=money(54000),  # approximate blended total at modification date
    ),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="Reassessed at the modification's effective date; "
                                                          "same IBR band applies (5-10yr USD)."),
    extraction_notes="revised_total_monthly_payment is an approximation of the combined base+expansion rent "
                      "at the modification date for this scaffold; a production pass should carry forward "
                      "the exact escalated base rent plus the $6,600 expansion rent.",
))

# --------------------------------------------------------------------------- RE-002-AM2 (separate contract)
write(LeaseRecord(
    contract_id="RE-002-AM2", file_name="RE-002-AM2_Second_Amendment_Warehouse_Lease.pdf",
    counterparty="Heartland Logistics Realty LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    asset_description=Extracted(value="40,000 sq ft freestanding cold-storage facility, adjacent parcel",
                                 confidence="extracted", source_ref="RE-002-AM2, Section 1"),
    commencement_date="2025-10-01", expiry_date="2030-12-31", base_term_months=63,
    modification_test=ModificationTest(
        is_amendment=True, base_contract_id="RE-002", base_contract_resolved=True,
        effective_date="2025-10-01", priced_at_standalone_price=True, grants_additional_right_of_use=True,
        reasoning="Independently appraised at prevailing standalone market rate for comparable "
                  "cold-storage space -- priced at standalone selling price, so this grants an additional "
                  "right of use accounted for as a SEPARATE lease contract per ASC 842-10-25-9, not a "
                  "modification of RE-002.",
        conclusion="separate_contract",
    ),
    base_payment=money(19500), payment_frequency="monthly",
    escalation=Escalation(kind="none"),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="New, independent lease -- current IBR at "
                                                          "commencement, 5-10yr USD band."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
))

# --------------------------------------------------------------------------- RE-002-DUP (excluded)
write(LeaseRecord(
    contract_id="RE-002-DUP", file_name="RE-002-DUP_Warehouse_Lease_Ohio_v2_signed.pdf",
    counterparty="Heartland Logistics Realty LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    exclude_from_amortization=True,
    exclusion_reason="Near-identical text to RE-002 (see validation_flags.json DUPLICATE_CONTRACT) -- "
                      "same executed lease uploaded twice under a different filename.",
))

# --------------------------------------------------------------------------- SVC-003 (embedded lease present)
write(LeaseRecord(
    contract_id="SVC-003", file_name="SVC-003_DataCenter_Colocation_Hosting_MSA.pdf",
    counterparty="Meridian Colocation Services Inc.", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD", is_embedded_lease_candidate=True,
    asset_description=Extracted(value="Dedicated Cabinets 14-17, Suite B, Denver CO", confidence="extracted",
                                 source_ref="SVC-003, Section 2"),
    commencement_date="2023-03-01", expiry_date="2028-02-28", base_term_months=60,
    base_payment=money(9400), payment_frequency="monthly", escalation=Escalation(kind="none"),
    embedded_lease_screen=EmbeddedLeaseScreen(
        applicable=True,
        identified_asset=True,
        identified_asset_reasoning="Specific, named cabinets are identified. Vendor's relocation right "
                                    "(Section 4.3) is triggerable only for operational/maintenance/"
                                    "capacity reasons and requires an equal-or-superior replacement -- a "
                                    "narrow, practical-ability-only substitution right that does not "
                                    "defeat identification (ASC 842-10-15-16 / IFRS 16.B18-20).",
        substantially_all_economic_benefits=True,
        economic_benefits_reasoning="Cabinets are used exclusively for Client's equipment for the Term; "
                                     "Vendor has no right to use them for any other customer.",
        right_to_direct_use=True,
        direct_use_reasoning="Client decides what equipment is installed, its configuration, and timing "
                              "of changes (Section 6.2) -- Client directs how and for what purpose the "
                              "asset is used.",
        conclusion="embedded_lease_present",
    ),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit; default to IBR, 5-10yr USD band."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
))

# --------------------------------------------------------------------------- SVC-004 (embedded lease absent)
write(LeaseRecord(
    contract_id="SVC-004", file_name="SVC-004_Dedicated_Fleet_Transportation_Services_Agreement.pdf",
    counterparty="Continental Carrier Solutions", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD", is_embedded_lease_candidate=True,
    embedded_lease_screen=EmbeddedLeaseScreen(
        applicable=True,
        identified_asset=False,
        identified_asset_reasoning="Carrier may substitute any trailer at its sole discretion, at any "
                                    "time, without consent, from a system-wide fleet of 400+ trailers, and "
                                    "decides day-to-day which specific trailers serve Customer's routes. "
                                    "This is a substantive substitution right (Carrier has both the "
                                    "practical ability to substitute and would benefit economically from "
                                    "doing so) -- no specific trailer is identified.",
        substantially_all_economic_benefits=None, economic_benefits_reasoning=None,
        right_to_direct_use=None, direct_use_reasoning=None,
        conclusion="embedded_lease_absent",
    ),
    exclude_from_amortization=True,
    exclusion_reason="Embedded-lease screen concluded absent (substantive substitution right defeats "
                      "identified asset) -- this is a services contract, not a lease.",
))

# --------------------------------------------------------------------------- SLB-005 (qualifies as sale)
write(LeaseRecord(
    contract_id="SLB-005", file_name="SLB-005_Sale_and_Leaseback_Manufacturing_Facility_TX.pdf",
    counterparty="Prairie Capital Real Estate Fund IV, LP", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    asset_description=Extracted(value="Manufacturing facility, 1180 Industrial Parkway, Waco, TX",
                                 confidence="extracted", source_ref="SLB-005, Section 1"),
    commencement_date="2024-09-12", expiry_date="2039-09-11", base_term_months=180,
    base_payment=money(115000), payment_frequency="monthly", escalation=Escalation(kind="none"),
    sale_leaseback=SaleLeasebackAssessment(
        is_sale_leaseback=True, control_transferred=True,
        reasoning="Sale price is independently appraised fair value; title and all risks/rewards of "
                  "ownership transfer at closing; no repurchase option or obligation of any kind -- "
                  "control transfers per ASC 606 / IFRS 15, so the sale qualifies and the leaseback is "
                  "accounted for as a new lease.",
        conclusion="qualifies_as_sale",
    ),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit; IBR, 10-15yr USD band."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
))

# --------------------------------------------------------------------------- SLB-006 (financing, excluded)
write(LeaseRecord(
    contract_id="SLB-006", file_name="SLB-006_Sale_and_Leaseback_Equipment.pdf",
    counterparty="Keystone Equipment Finance Corp.", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    sale_leaseback=SaleLeasebackAssessment(
        is_sale_leaseback=True, control_transferred=False,
        reasoning="Seller-Lessee holds a fixed-price repurchase option ($320,000) expected to be "
                  "substantially below the Equipment's fair value at exercise -- a purchase option at "
                  "other than fair value precludes sale accounting under ASC 842-40-25-1 / IFRS 16.99. "
                  "Control does not transfer; account for as a financing arrangement.",
        conclusion="financing_arrangement",
    ),
    exclude_from_amortization=True,
    exclusion_reason="Concluded a financing arrangement, not a sale-leaseback -- outside this agent's "
                      "lease-accounting scope (workflow-skill.md non-triggers); route to the engagement "
                      "team's financial-instruments testing instead.",
))

# --------------------------------------------------------------------------- RP-008 (related party)
write(LeaseRecord(
    contract_id="RP-008", file_name="RP-008_Executive_Parking_Facility_Lease.pdf",
    counterparty="Whitfield Family Holdings LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    related_party=RelatedPartyInfo(
        is_related_party=True,
        relationship="Controlled by a trust for the benefit of the family of the CEO",
        priced_at_market=False,
    ),
    commencement_date="2020-01-01", expiry_date="2029-12-31", base_term_months=120,
    base_payment=money(14000), payment_frequency="monthly", escalation=Escalation(kind="none"),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit; IBR, 10-15yr USD band."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
    judgment_flags=[Flag(code="RELATED_PARTY_TERMS_JUDGMENT",
                          description="RP-008: accounted for on legally enforceable (below-market) terms, "
                                      "not re-priced to market; flagged for disclosure attention.")],
))

# --------------------------------------------------------------------------- EQ-014 (FX + RVG, missing band)
write(LeaseRecord(
    contract_id="EQ-014", file_name="EQ-014_Manufacturing_Equipment_Lease_Germany.pdf",
    counterparty="Rheinmetall Leasing GmbH", legal_entity="Solstice Industrial Group GmbH",
    functional_currency="EUR",
    commencement_date="2024-03-01", expiry_date="2030-02-28", base_term_months=72,
    base_payment=money(11200, "EUR"), payment_frequency="monthly", escalation=Escalation(kind="none"),
    residual_value_guarantee=ResidualValueGuarantee(
        guaranteed_amount=money(180000, "EUR"), probable_amount_owed=money(65000, "EUR"),
    ),
    fx=FxInfo(
        is_foreign_currency=True, functional_currency="EUR",
        commencement_fx_rate_to_group_currency=1.0850,
        period_end_fx_rates={"2024-12-31": 1.0390, "2025-12-31": 1.0520, "2026-06-30": 1.0705},
    ),
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit; default to IBR."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=False,
    ),
    extraction_notes="EUR IBR table only covers 0-3yr; this is a 6-year lease -- Tier 2 (IBR) cannot be "
                      "resolved from the supplied table. Flagged structurally rather than extrapolated.",
))

# --------------------------------------------------------------------------- EQ-015 (implicit rate)
write(LeaseRecord(
    contract_id="EQ-015", file_name="EQ-015_Specialized_Manufacturing_Equipment_Lease.pdf",
    counterparty="Precision Capital Leasing Corp.", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    commencement_date="2024-02-01", expiry_date="2029-01-31", base_term_months=60,
    base_payment=money(27800), payment_frequency="monthly", escalation=Escalation(kind="none"),
    residual_value_guarantee=ResidualValueGuarantee(
        guaranteed_amount=money(95000), probable_amount_owed=money(95000),
    ),
    initial_direct_costs=money(12000),
    discount_rate=DiscountRateInfo(
        tier="implicit", rate=0.0784, implicit_rate_determinable=True,
        reasoning="Solved via IRR: the rate at which PV(60 monthly payments of $27,800 + $95,000 "
                  "guaranteed residual) equals the contract's stated $1,450,000 fair value is "
                  "approximately 7.84%. Fair value, guaranteed residual value, and IDC are all stated "
                  "in the contract, so the implicit rate is determinable without undue cost or effort "
                  "per ASC 842-10-20 / IFRS 16 Appendix A.",
    ),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=True,
        asset_specialized_no_alternative_use=False,
    ),
))

# --------------------------------------------------------------------------- RETAIL-019 (economic penalty + reassessment)
write(LeaseRecord(
    contract_id="RETAIL-019", file_name="RETAIL-019_Flagship_Store_Lease.pdf",
    counterparty="Fifth & Main Retail Holdings LLC", legal_entity="Solstice Industrial Group Inc.",
    functional_currency="USD",
    asset_description=Extracted(value="Ground-floor flagship retail space, 88 Fifth Avenue",
                                 confidence="extracted", source_ref="RETAIL-019, Section 1"),
    commencement_date="2021-07-01", expiry_date="2026-06-30", base_term_months=60,
    base_payment=money(95000), payment_frequency="monthly", escalation=Escalation(kind="none"),
    options=[OptionTerm(
        option_type="renewal", term_months=60,
        stated_terms=Extracted(value="Renewal subject to Landlord's reasonable consent; no 'reasonably "
                                      "certain' language used", confidence="extracted",
                                source_ref="RETAIL-019, Section 3"),
        analysis=EconomicPenaltyAnalysis(
            sunk_cost=money(4100000),
            relocation_or_disruption_cost=money(4100000),
            reasoning="Approximately $4.1M of flagship-format leasehold improvements are substantially "
                      "unrecoverable on vacating, and relocating the concept would require a comparable "
                      "buildout plus an estimated 9-12 months of lost flagship-format sales. The "
                      "economic penalty of not renewing is severe relative to the incremental cost of "
                      "renewing, despite the contract's own non-committal renewal language -- reasonably "
                      "certain to renew.",
            conclusion="reasonably_certain",
        ),
    )],
    reassessment_events=[ReassessmentEvent(
        trigger_date="2025-11-04",
        description="Public Q3 2025 earnings-call announcement of a 10-year flagship commitment to this "
                     "location, including a disclosed intention to renew at the June 2026 expiry.",
        source_ref="RETAIL-019-EVENT_Subsequent_Event_Memo.pdf",
        changes_conclusion="Reinforces the reasonably-certain renewal conclusion already reached via the "
                            "economic-penalty analysis -- no change in direction, additional corroborating "
                            "evidence.",
    )],
    discount_rate=DiscountRateInfo(tier="ibr", reasoning="No rate implicit; IBR. Lease term used for the "
                                                          "rate-band lookup includes the reasonably-certain "
                                                          "renewal (10 years total), landing in the "
                                                          "5-10yr USD band."),
    classification_inputs=ClassificationInputs(
        ownership_transfers=False, purchase_option_reasonably_certain=False,
        lease_term_major_part_of_economic_life=False, pv_substantially_all_fair_value=False,
        asset_specialized_no_alternative_use=True,
    ),
))

# --------------------------------------------------------------------------- AMEND-ORPHAN (excluded)
write(LeaseRecord(
    contract_id="AMEND-ORPHAN", file_name="AMEND-ORPHAN_Amendment_to_Lease.pdf",
    counterparty="Unclear from file", legal_entity="Unclear from file", functional_currency="USD",
    exclude_from_amortization=True,
    exclusion_reason="References 'the Lease Agreement dated on or about March 2022' with no contract "
                      "reference number or resolvable base_contract_id, and Schedule A (the rent/term "
                      "detail) was not included in the file as received -- cannot process as a "
                      "modification of any specific base lease.",
))

print(f"\n{len(list(OUT_DIR.glob('*.json')))} lease_record fixtures in {OUT_DIR}")
