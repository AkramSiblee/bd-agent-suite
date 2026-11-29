import calc_land as l


def test_conveyance_and_cap():
    assert l.stamp_duty("conveyance", 10_000_000) == 150_000
    assert l.stamp_duty("conveyance", 2_000_000_000) == 20_000_000


def test_gift_relatives():
    assert l.stamp_duty("gift", 50_000_000, relation="full_sibling") == 1000
    assert l.stamp_duty("gift", 1_000_000, relation="nephew") == 15_000


def test_bank_mortgage_tiers():
    assert l.stamp_duty("mortgage", 4_000_000, mortgage_to_bank=True) == 2000
    assert l.stamp_duty("mortgage", 30_000_000, mortgage_to_bank=True) == 25_000


def test_poa_for_consideration_floor_and_cap():
    assert l.stamp_duty("power_of_attorney", 100_000, poa_kind="irrevocable_for_consideration") == 10_000
    assert l.stamp_duty("power_of_attorney", 50_000_000, poa_kind="irrevocable_for_consideration") == 100_000
