import calc_fdi as f


def test_royalty_and_franchise():
    assert f.royalty_fee_cap("operation", 1_200_000_000) == 72_000_000
    assert f.franchise_fee_schedule(500_000) == [250_000, 150_000, 100_000]
    assert f.franchise_fee_schedule(80_000) == [80_000]


def test_branch_and_remittance():
    assert f.branch_office_eligible(profitable_last_3_years=True, net_assets_usd=150_000)["eligible"]
    assert not f.branch_office_eligible(accumulated_profits=True, net_assets_usd=500_000)["eligible"]
    assert f.branch_office_eligible(associate_undertaking_usd=10_000_000)["eligible"]
    assert not f.branch_office_eligible(proprietorship=True, associate_undertaking_usd=20_000_000)["eligible"]
    assert f.office_inward_remittance(2) == 55_000


def test_visa_ratio_valuation():
    assert f.pi_visa_eligible(100_000, 40_000)
    assert not f.pi_visa_eligible(100_000, 30_000)
    assert not f.pi_visa_eligible(150_000, 50_000, industrial=True, renewal=True, total_investment_usd=150_000)
    assert f.foreign_worker_limit(200, "industrial", "operation") == 10
    assert f.foreign_worker_limit(200, "industrial", "implementation") == 20
    assert f.share_transfer_route(5_000_000).startswith("AD bank – no valuation")
    assert f.share_transfer_route(500_000_000, nav_value_bdt=600_000_000).startswith("AD bank – NAV")
    assert f.share_transfer_route(500_000_000).endswith("independent valuation")
    assert "Bangladesh Bank" in f.share_transfer_route(2_000_000_000)
