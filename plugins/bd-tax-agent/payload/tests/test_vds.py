import pytest
import calc_vat as v


def test_vds_simple_codes():
    assert v.vds_rate("S004.00") == 10
    assert v.vds_rate("S099.10") == 5
    assert v.vds_rate("S037.00") == 10


def test_vds_semiconductor_from_july_2026():
    assert v.vds_rate("S083.00", on_date="2026-06-30") is None
    assert v.vds_rate("S083.00", on_date="2026-07-01") == 15


def test_vds_multi_row_needs_condition():
    with pytest.raises(ValueError):
        v.vds_rate("S010.20")
    assert v.vds_rate("S010.20", "1,601") == 4.5
    assert v.vds_rate("S048.00", "petroleum") == 5


def test_vds_amount_and_exclusion():
    assert v.vds_amount(1_000_000, "S032.00")["vds"] == 150_000
    assert v.vds_amount(1_000_000, "S032.00", exclusion="registered_startup")["vds"] == 0
    assert v.vds_amount(1_000_000, "S999.99")["vds"] == 0
