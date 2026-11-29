import calc_land as l


def test_non_agri_rounding_and_rate():
    assert l.ldt_non_agricultural(5.3, "uma", "residential") == 90
    assert l.ldt_non_agricultural(10, "ka", "commercial") == 3000


def test_agri_threshold_whole_holding():
    assert l.ldt_agricultural(825) == 0
    assert l.ldt_agricultural(900) == 1800


def test_land_transfer_tax_rule6():
    # Gulshan residential RAJUK plot (Kha), 5 decimals, deed 1 crore: max(5% x 1cr = 5 lakh, 5 x 3.5 lakh = 17.5 lakh)
    assert l.land_transfer_tax(1, "kha", 5, 10_000_000) == 1_750_000
    # upazila land, 20 decimals, deed 8 lakh: max(16,000, 10,000)
    assert l.land_transfer_tax("upazila", None, 20, 800_000) == 16_000


def test_structure_transfer_tax_rule6():
    assert l.structure_transfer_tax("ka_gha", 150, 12_000_000) == 960_000
