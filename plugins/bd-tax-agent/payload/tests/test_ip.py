import datetime as dt

import calc_ip as c


def test_trademark():
    d = c.trademark_dates("2026-12-01")
    assert d["expiry"] == dt.date(2033, 12, 1) and d["restoration_deadline"] == dt.date(2034, 12, 1)
    assert c.trademark_dates("2026-12-01", renewals=1)["expiry"] == dt.date(2043, 12, 1)
    assert c.trademark_opposition_deadline("2027-01-31") == dt.date(2027, 3, 31)


def test_patent_design_copyright():
    assert c.patent_expiry("2027-03-15") == dt.date(2047, 3, 15)
    assert not c.pharma_product_patentable("2028-01-01")
    assert c.pharma_product_patentable("2029-11-24")
    # if graduation slipped past 2033, the general LDC waiver end (1 Jan 2033) would govern
    assert not c.pharma_product_patentable("2032-12-31", ldc_graduation=dt.date(2034, 1, 1))
    assert c.pharma_product_patentable("2033-01-01", ldc_graduation=dt.date(2034, 1, 1))
    assert c.design_dates("2027-01-01", 3)["expiry"] == dt.date(2052, 1, 1)
    try:
        c.design_dates("2027-01-01", 4)
        assert False
    except ValueError:
        pass
    assert c.copyright_expiry_year(2000) == 2060


def test_aml():
    assert c.ml_offence_fine(300_000)["fine"] == 1_000_000
    assert c.ml_offence_fine(5_000_000)["fine"] == 10_000_000
    assert c.reporting_org_fine_range() == {"min": 50_000, "max": 2_500_000}
