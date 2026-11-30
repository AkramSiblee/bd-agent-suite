"""
R04 -- Weekend / After-Hours Posting. Skill Spec Section 6, R04.
R05 -- Period-End Clustering. Skill Spec Section 6, R05.
Standard reference: ISA 240.A47.

R04 consults the Holiday_Calendar reference table -- a naive weekday-only
check misses statutory holidays that fall on a weekday (see the
Christmas-Day scenario in the QA answer key (tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx)). It is also
scoped to entry types in config['r04_applies_to_entry_types'] (default:
manual only) since automated batch jobs on weekends are routine, not a
control-override signal.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pandas as pd

from audit_suite.core.calendars import is_weekend as _is_weekend


def _build_holiday_lookup(holidays_df: pd.DataFrame) -> dict[date, str]:
    lookup = {}
    if holidays_df is None or holidays_df.empty:
        return lookup
    for _, row in holidays_df.iterrows():
        d = pd.to_datetime(row["Date"]).date()
        lookup[d] = row.get("Applies_To", "Both")
    return lookup


def _is_holiday(d: date, country: str, holiday_lookup: dict) -> bool:
    applies = holiday_lookup.get(d)
    if applies is None:
        return False
    return applies == "Both" or applies == country


def evaluate_r04(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    holidays_df = context["reference_tables"].get("holiday_calendar_sheet", pd.DataFrame())
    entity_country = context.get("entity_country", {})
    holiday_lookup = _build_holiday_lookup(holidays_df)

    biz_start = datetime.strptime(config["business_hours_start"], "%H:%M").time()
    biz_end = datetime.strptime(config["business_hours_end"], "%H:%M").time()
    applies_to = set(config["r04_applies_to_entry_types"])

    flags = []
    for _, row in je_headers.iterrows():
        if row["entry_type"] not in applies_to:
            continue
        # E004 (no posting time for this entity): weekend and statutory-holiday tests need only the date, so they
        # still run; only the after-hours part is suppressed (and disclosed) -- see validation.py.
        time_ok = row.get("time_data_available", True)
        d = row["posting_date"]
        t = row["posting_time"] if time_ok else None
        country = entity_country.get(row.get("entity_id"), None)

        is_weekend = _is_weekend(d, country)  # Bangladesh: Friday-Saturday
        is_holiday = country is not None and _is_holiday(d, country, holiday_lookup)
        is_after_hours = t is not None and (t < biz_start or t > biz_end)

        if is_weekend or is_holiday or is_after_hours:
            reason = []
            if is_weekend:
                reason.append("weekend")
            if is_holiday:
                reason.append("statutory holiday")
            if is_after_hours:
                reason.append("outside business hours")
            flags.append({
                "je_id": row["je_id"], "rule_id": "R04",
                "rule_name": "Weekend / After-Hours Posting",
                "weight": config["rule_weights"]["R04"],
                "trigger_values": {"posting_date": str(d), "posting_time": str(t),
                                    "reason": ", ".join(reason)},
                "standard_reference": "ISA 240.A47",
            })
    return flags


def evaluate_r05(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    config = context["config"]
    window_days = config["period_end_window_days"]
    period_end_dates = [pd.to_datetime(d).date() for d in config["period_end_dates"]]
    exclude_types = set(config.get("r05_period_end_excludes_entry_types", []))

    flags = []
    for _, row in je_headers.iterrows():
        d = row["posting_date"]
        for pe in period_end_dates:
            if 0 <= (pe - d).days <= window_days and d <= pe:
                flags.append({
                    "je_id": row["je_id"], "rule_id": "R05",
                    "rule_name": "Period-End Clustering",
                    "weight": config["rule_weights"]["R05"],
                    "trigger_values": {"posting_date": str(d), "period_end": str(pe)},
                    "standard_reference": "ISA 240.A47",
                })
                break
    return flags


def evaluate(je_headers: pd.DataFrame, context: dict) -> list[dict]:
    return evaluate_r04(je_headers, context) + evaluate_r05(je_headers, context)
