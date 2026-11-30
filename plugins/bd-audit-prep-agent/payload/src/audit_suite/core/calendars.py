"""Working week and public holidays, by country. One place for every module that counts business days
or flags a weekend / holiday posting.

Bangladesh's weekend is Friday and Saturday, not Saturday and Sunday. Before this module the binder's
JE Rule 7, the JE screener's R04 and the confirmation / PBC chase clocks all assumed Sat-Sun, so a
Bangladesh engagement would have flagged every Sunday posting and missed every Friday one.

Holiday lists are knowledge, not code: `knowledge/calendars/<CC>_public_holidays.csv`
(columns Date, Holiday_Name, Status). Lines starting with '#' are notes. A file whose notes contain
"INCOMPLETE" is reported as such, so a screen never implies it checked holidays it doesn't know about.
"""
from __future__ import annotations

import csv
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from audit_suite.core.paths import REPO_ROOT

CALENDAR_DIR = REPO_ROOT / "knowledge" / "calendars"

# Python weekday numbers: Monday=0 ... Sunday=6.
SAT_SUN = frozenset({5, 6})
FRI_SAT = frozenset({4, 5})
WEEKENDS = {
    "BD": FRI_SAT,   # Bangladesh: Friday and Saturday
    "SA": FRI_SAT,   # Saudi Arabia: Friday and Saturday
}
DEFAULT_WEEKEND = SAT_SUN


def _cc(country: str | None) -> str:
    c = str(country or "").strip().upper()
    return "GB" if c == "UK" else c


def weekend_days(country: str | None) -> frozenset[int]:
    """The weekend for a 2-letter country code. Unknown or missing country: Saturday and Sunday."""
    return WEEKENDS.get(_cc(country), DEFAULT_WEEKEND)


def weekend_label(country: str | None) -> str:
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return " and ".join(names[d] for d in sorted(weekend_days(country)))


def is_weekend(d: date, country: str | None = None) -> bool:
    return d.weekday() in weekend_days(country)


@lru_cache(maxsize=None)
def _load(country: str) -> tuple[dict, bool]:
    path = CALENDAR_DIR / f"{country}_public_holidays.csv"
    if not country or not path.is_file():
        return {}, False
    lines = path.read_text(encoding="utf-8").splitlines()
    incomplete = any(l.lstrip().startswith("#") and "INCOMPLETE" in l for l in lines)
    rows = csv.DictReader(l for l in lines if l.strip() and not l.lstrip().startswith("#"))
    return {date.fromisoformat(r["Date"].strip()): r["Holiday_Name"].strip() for r in rows}, incomplete


def holidays(country: str | None) -> dict[date, str]:
    """Public holidays known for the country ({} if there is no calendar file)."""
    return dict(_load(_cc(country))[0])


def calendar_note(country: str | None) -> str | None:
    """Plain-language caveat to print beside any holiday check, or None if the calendar is complete."""
    cc = _cc(country)
    known, incomplete = _load(cc)
    if not known:
        return f"No public-holiday calendar for {cc or 'this engagement'}: holidays are not checked, weekends only."
    if incomplete:
        return (f"The {cc} holiday calendar is incomplete (knowledge/calendars/{cc}_public_holidays.csv): "
                "postings on holidays not yet listed are not flagged.")
    return None


def is_business_day(d: date, country: str | None = None, *, with_holidays: bool = False) -> bool:
    if is_weekend(d, country):
        return False
    return not (with_holidays and d in _load(_cc(country))[0])


def add_business_days(start: date, n: int, country: str | None = None) -> date:
    current, step, remaining = start, (1 if n >= 0 else -1), abs(n)
    while remaining > 0:
        current += timedelta(days=step)
        if is_business_day(current, country):
            remaining -= 1
    return current


def business_days_between(start: date, end: date, country: str | None = None) -> int:
    """Business days after `start` up to and including `end`, signed (negative if end < start)."""
    if end == start:
        return 0
    step, count, current = (1 if end > start else -1), 0, start
    while current != end:
        current += timedelta(days=step)
        if is_business_day(current, country):
            count += step
    return count


@lru_cache(maxsize=8)
def _engagement_country(home: str) -> str | None:
    try:
        from audit_suite.core.jurisdiction import settings_jurisdiction
        s = settings_jurisdiction(Path(home)) or {}
    except Exception:
        return None
    return s.get("country") or None


def engagement_country(home: Path | None = None) -> str | None:
    """The engagement's country from Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx, if recorded."""
    from audit_suite.core.paths import suite_home
    return _engagement_country(str(Path(home or suite_home()).resolve()))
