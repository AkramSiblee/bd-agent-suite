import calc_ownermgr as om
from calc_corporate import company_rate
from calc_individual import individual_tax

AY = "2026-27"


def test_dividend_rate_from_wht_table():
    assert om.dividend_rate_individual(AY) == 0.15
    assert om.dividend_rate_individual("2027-28") == 0.15


def test_all_salary_vs_all_dividend_sc14():
    r = om.compare_extraction(AY, 10_000_000, 100_000_000, 3_000_000)
    sal, div = r["options"]["all_salary"], r["options"]["all_dividend"]
    rate = company_rate("non_listed_company", AY, True)
    assert sal["company_tax"] == round(7_000_000 * rate, 2) == 1_750_000
    assert div["company_tax"] == round(10_000_000 * rate, 2) == 2_500_000
    assert sal["personal_tax_on_extraction"] == individual_tax(AY, salary={"basic": 3_000_000})["total_tax"] == 415_000
    assert div["dividend_tax"] == 450_000
    assert sal["total_tax"] == 2_165_000 and div["total_tax"] == 2_950_000
    assert r["cheapest"] in ("all_salary", "best_mix")
    assert r["options"]["best_mix"]["total_tax"] <= sal["total_tax"]
    # same gross draw: cash to owner + personal tax = draw
    for o in r["options"].values():
        assert round(o["cash_to_owner_after_tax"] + o["personal_tax_on_extraction"], 2) == 3_000_000


def test_dividend_capped_by_post_tax_profit():
    try:
        om.extraction_option(AY, 1_000_000, 10_000_000, 0, 5_000_000)
    except ValueError as e:
        assert "post-tax profit" in str(e)
        return
    raise AssertionError("expected ValueError")


def test_other_income_raises_salary_cost():
    a = om.extraction_option(AY, 10_000_000, 100_000_000, 2_000_000, 0)
    b = om.extraction_option(AY, 10_000_000, 100_000_000, 2_000_000, 0, other_personal_income=5_000_000)
    assert b["personal_tax_on_salary"] >= a["personal_tax_on_salary"]


def test_share_vs_asset_sale():
    r = om.share_vs_asset_sale(AY, share_price=50_000_000, share_cost=10_000_000, share_face_value=10_000_000,
                               holding_years=8, asset_price=50_000_000, asset_tax_base=20_000_000)
    assert r["share_sale"]["capital_gains_tax"] == 6_000_000 and r["share_sale"]["s134_collection"] == 6_000_000
    assert r["share_sale"]["net_to_owner"] == 44_000_000
    assert r["asset_sale"]["company_tax"] == 4_500_000 and r["asset_sale"]["dividend_tax"] == 6_825_000
    assert r["asset_sale"]["net_to_owner"] == 38_675_000 and r["better"] == "share_sale"


def test_short_holding_share_gain_goes_to_slab():
    r = om.share_vs_asset_sale(AY, share_price=5_000_000, share_cost=4_000_000, share_face_value=4_000_000,
                               holding_years=2, asset_price=5_000_000, asset_tax_base=4_000_000)
    assert r["share_sale"]["capital_gains_tax"] == individual_tax(AY, other_slab=1_000_000)["total_tax"]
