"""Bangladesh edition: the working week, holidays, citations and jurisdiction names follow the
engagement's country. Bangladesh's weekend is Friday-Saturday, so a Sunday posting is ordinary and a
Friday one is not."""
from datetime import date

import pandas as pd

from audit_suite.core import calendars
from audit_suite.core.jurisdiction import AUDITING, FRAMEWORKS, COUNTRIES, _first

FRI, SAT, SUN, MON = date(2025, 11, 7), date(2025, 11, 8), date(2025, 11, 9), date(2025, 11, 10)
THU = date(2025, 11, 6)


def test_bangladesh_weekend_is_friday_and_saturday():
    assert calendars.weekend_label("BD") == "Friday and Saturday"
    assert calendars.is_weekend(FRI, "BD") and calendars.is_weekend(SAT, "BD")
    assert not calendars.is_weekend(SUN, "BD")
    assert calendars.is_weekend(SUN, "GB") and not calendars.is_weekend(FRI, "GB")
    assert calendars.weekend_days(None) == calendars.SAT_SUN          # unknown country: unchanged default


def test_business_days_skip_the_bangladesh_weekend():
    assert calendars.add_business_days(THU, 1, "BD") == SUN
    assert calendars.add_business_days(THU, 1, "GB") == FRI
    assert calendars.business_days_between(THU, MON, "BD") == 2      # Sun, Mon
    assert calendars.business_days_between(MON, THU, "BD") == -2
    from audit_suite.pbc.utils import business_days_between as pbc_days
    from audit_suite.confirmations.dispatch import add_business_days as conf_add
    assert pbc_days(THU, MON, country="BD") == 2 and conf_add(THU, 1, country="BD") == SUN


def test_bangladesh_holiday_calendar_is_loaded_and_says_it_is_incomplete():
    bd = calendars.holidays("BD")
    assert bd[date(2025, 12, 16)] == "Victory Day" and date(2026, 2, 21) in bd
    assert "incomplete" in calendars.calendar_note("BD")
    assert calendars.holidays("GB")[date(2025, 12, 25)] == "Christmas Day"
    assert calendars.calendar_note("GB") is None
    assert "not checked" in calendars.calendar_note("ZZ")


def _entry(d):
    from audit_suite.audit_prep.models import GLEntry
    return GLEntry(entry_id="JE1", account_number="4000", posting_date=d, amount=100.0,
                   debit_credit="D", description="x", prepared_by="u1")


def _ctx(country):
    from audit_suite.audit_prep.je_testing import RuleContext
    return RuleContext((), (), 1e12, 1e12, {}, set(), country=country)


def test_binder_rule7_uses_the_engagement_country():
    from audit_suite.audit_prep.je_testing import rule_weekend_or_holiday as rule7
    assert "weekend" in rule7(_entry(FRI), _ctx("BD")) and rule7(_entry(SUN), _ctx("BD")) is None
    assert "Victory Day" in rule7(_entry(date(2025, 12, 16)), _ctx("BD"))
    assert rule7(_entry(date(2025, 4, 21)), _ctx("BD")) is None     # Easter Monday: a UK holiday is not a BD one
    assert "Easter Monday" in rule7(_entry(date(2025, 4, 21)), _ctx("GB"))


def test_je_screen_r04_uses_the_entity_country():
    from audit_suite.je_testing.rules.r04_r05_timing import evaluate_r04
    headers = pd.DataFrame([{"je_id": j, "entry_type": "manual", "posting_date": d, "posting_time": None,
                             "entity_id": "E1", "time_data_available": True}
                            for j, d in (("fri", FRI), ("sun", SUN))])
    config = {"business_hours_start": "07:00", "business_hours_end": "19:00",
              "r04_applies_to_entry_types": ["manual"], "rule_weights": {"R04": 1}}
    flagged = lambda c: {f["je_id"] for f in evaluate_r04(headers, {"config": config, "reference_tables": {},
                                                                    "entity_country": {"E1": c}})}
    assert flagged("BD") == {"fri"} and flagged("GB") == {"sun"}


def test_bangladesh_names_are_recognised_by_the_jurisdiction_check():
    assert _first("Dhaka, Bangladesh", COUNTRIES) == "BD"
    assert _first("BFRS as adopted by ICAB", FRAMEWORKS) == "IFRS"
    assert _first("Bangladesh Standards on Auditing (BSA)", AUDITING) == "ISA"


def test_confirmations_cite_plain_isa_unless_the_engagement_names_isa_uk():
    from audit_suite.confirmations.exception_schedule import standard_reference
    key = "Component Framework — Padma Textiles Ltd (BD)"
    assert standard_reference("confirmation", "Padma Textiles Ltd", {key: "ISA / IFRS"}) == "ISA 505"
    assert standard_reference("legal", "Padma Textiles Ltd", {key: "BSA 501 / IAS 37"}) == "ISA 501"
    assert standard_reference("legal", "Padma Textiles Ltd", {key: "ISA (UK) 501"}) == "ISA (UK) 501"


def test_amounts_in_taka_and_lakh_grouping_are_read():
    import pytest
    from audit_suite.audit_prep.io_utils import _to_float
    assert _to_float("12,34,567.50") == 1_234_567.50
    assert _to_float("Tk 1,250") == 1_250 and _to_float("BDT 12,34,567") == 1_234_567
    assert _to_float("1,250 Tk.") == 1_250 and _to_float("\u09f3(5,00,000)") == -500_000
    assert _to_float("1,234,567.5") == 1_234_567.5          # international grouping still read
    for ambiguous in ("1,2345", "12,34,56", "1234,56"):
        with pytest.raises(ValueError):
            _to_float(ambiguous)


def test_topside_rule_uses_the_engagements_own_year_end():
    from audit_suite.audit_prep.je_testing import rule_topside_period_end as rule3a
    june = date(2025, 6, 30)
    assert rule3a(_entry(date(2025, 6, 28)), _ctx("BD"), "Equity", june)
    assert rule3a(_entry(date(2025, 6, 26)), _ctx("BD"), "Equity", june) is None
    assert rule3a(_entry(date(2024, 12, 30)), _ctx("BD"), "Equity", june) is None   # December is mid-year here
    assert rule3a(_entry(date(2025, 12, 29)), _ctx("GB"), "Equity", date(2025, 12, 31))
