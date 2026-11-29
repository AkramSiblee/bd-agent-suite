import calc_gift as g


def test_family_gift_exempt():
    assert g.gift_tax([(10_000_000, "son")])["gift_tax"] == 0


def test_small_gift_below_threshold():
    assert g.gift_tax([(20_000, "friend")])["gift_tax"] == 0


def test_nephew_land_50_lakh():
    # 4,980,000 taxable: 25,000 + 100,000 + 300,000 + 20% x 1,480,000
    assert g.gift_tax([(5_000_000, "nephew")])["gift_tax"] == 721_000


def test_nephew_flat_1_crore():
    assert g.gift_tax([(10_000_000, "nephew")])["gift_tax"] == 1_721_000
