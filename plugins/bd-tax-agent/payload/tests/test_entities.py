"""Firms, AOPs, HUFs, trusts, NGOs (tools/calc_entities.py). Figures are also used in scenarios/sc13_partnership_firm.md."""
import calc_entities as e
import calc_pit as pit


def test_firm_flat_rate_ay2026_27():
    r = e.entity_tax("firm", "2026-27", 6_000_000)
    assert r["rate"] == 0.275 and r["tax"] == 1_650_000
    # no bank-transfer reduction for firms in FA 2026 Sch.2
    r2 = e.entity_tax("firm", "2026-27", 6_000_000, bank_transfer_compliant=True)
    assert r2["tax"] == 1_650_000 and r2["flags"]


def test_firm_slab_ay2025_26_and_aop_bank_rate():
    r = e.entity_tax("firm", "2025-26", 6_000_000)
    assert r["rate"] is None and r["tax"] == pit.slab_tax("2025-26", 6_000_000) == 1_365_000
    a = e.entity_tax("aop", "2025-26", 6_000_000, bank_transfer_compliant=True)
    assert a["rate"] == 0.25 and a["tax"] == 1_500_000


def test_huf_on_slab_table():
    r = e.entity_tax("huf", "2026-27", 2_000_000)
    assert r["tax"] == pit.slab_tax("2026-27", 2_000_000) == 290_000


def test_allocation_after_tax_s187():
    alloc = e.allocate_after_tax_income(6_000_000, 1_650_000, {"A": 60, "B": 40})
    assert alloc == {"A": 2_610_000, "B": 1_740_000}
    odd = e.allocate_after_tax_income(1_000_000, 0, {"A": 1, "B": 1, "C": 1})
    assert round(sum(odd.values()), 2) == 1_000_000


def test_partner_average_rate_relief_s80():
    r = e.partner_tax_with_average_rate_relief("2026-27", 1_500_000, 2_610_000)
    assert r["total_income_C"] == 4_110_000 and r["tax_on_total_A"] == 843_000
    assert r["average_rate_relief_T"] == 535_335.77 and r["tax_payable"] == 307_664.23
    # relief equals tax at the average rate on the share
    assert abs(r["average_rate_relief_T"] - r["tax_on_total_A"] * 2_610_000 / 4_110_000) < 0.01


def test_firm_computation_sc13():
    r = e.firm_computation("2026-27", 6_000_000, {"Partner A": 60, "Partner B": 40},
                           partner_other_income={"Partner A": 1_500_000, "Partner B": 800_000})
    assert r["partners"]["Partner B"]["personal"]["tax_payable"] == 133_858.27
    assert r["combined_tax"] == 2_091_522.5


def test_trust_and_ngo():
    t = e.trust_tax("2026-27", 5_000_000, charitable_house_property_applied=1_200_000)
    assert t["taxable_income"] == 3_800_000 and t["tax"] == 1_045_000
    n = e.ngo_tax("2026-27", 10_000_000, donations_spent=6_000_000, microcredit_service_charge_revolved=2_500_000)
    assert n["category"] == "non_listed_company" and n["taxable_income"] == 1_500_000 and n["tax"] == 412_500
    old = e.ngo_tax("2025-26", 1_000_000)
    assert old["category"] == "trust_aop_firm"


def test_audit_requirement_s73():
    assert "audited" in e.audit_requirement("2026-27", "firm", 120_000_000)["requirement"]
    assert "certified" in e.audit_requirement("2026-27", "firm", 40_000_000, capital=10_000_000)["requirement"]
    assert "audited" in e.audit_requirement("2026-27", "firm", 40_000_000, capital=60_000_000)["requirement"]
    assert "no audit" in e.audit_requirement("2025-26", "trust", 40_000_000)["requirement"]
    assert "IT-11CHA" in e.audit_requirement("2026-27", "aop", 1)["return_form"]


def test_bad_inputs():
    for bad in (lambda: e.entity_tax("company", "2026-27", 1),
                lambda: e.allocate_after_tax_income(1, 0, {}),
                lambda: e.allocate_after_tax_income(1, 0, {"A": -1, "B": 2})):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("expected ValueError")
