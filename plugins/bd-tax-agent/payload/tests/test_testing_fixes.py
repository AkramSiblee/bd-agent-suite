from datetime import date

import calc_land as l
import calc_withholding as w


def test_stamp_gift_relation_aliases():
    for rel in ("brother", "sister", "son", "daughter", "wife", "father", "full_sibling"):
        assert l.stamp_duty("gift", 10_000_000, relation=rel) == 1000
    assert l.stamp_duty("gift", 10_000_000, relation="nephew") == 150_000


def test_treaty_caps():
    assert w.treaty_cap("Japan", "dividend", qualifying=True) == 0.10
    assert w.treaty_cap("Italy", "interest", payee_is_bank=True) == 0.10
    assert w.treaty_cap("Belgium", "royalties") == 0.10
    assert w.treaty_cap("Japan", "technical_fees") is None


def test_nonresident_rate_needs_certificate():
    d = date(2026, 12, 1)
    assert w.nonresident_rate("nr_dividend_company_fund_trust", "Japan", "dividend", d, qualifying=True)["rate"] == 0.2
    r = w.nonresident_rate("nr_dividend_company_fund_trust", "Japan", "dividend", d, qualifying=True,
                           has_board_certificate=True)
    assert r["rate"] == 0.10 and r["basis"] == "treaty cap"
