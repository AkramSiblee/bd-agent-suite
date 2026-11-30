"""
utils — shared helpers for the PBC List Tracker & Client Chase Agent scripts.
"""
from __future__ import annotations

import datetime as dt
import re


def parse_date(value) -> dt.date | None:
    """Accepts a date, datetime, or YYYY-MM-DD string; returns a date or None."""
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        value = value.strip()
        m = re.match(r"^\d{4}-\d{2}-\d{2}", value)
        if m:
            return dt.date.fromisoformat(m.group(0))
    return None


def add_business_days(start: dt.date, days: int) -> dt.date:
    """Adds N business days (Mon-Fri) to a date. Does not account for holidays —
    holiday calendars are entity/jurisdiction-specific and should be layered in
    by whoever operationalizes this for a live engagement."""
    current = start
    remaining = days
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    while remaining > 0:
        current += dt.timedelta(days=step)
        if current.weekday() < 5:  # Mon-Fri
            remaining -= 1
    return current


def business_days_between(start: dt.date, end: dt.date, country: str | None = None) -> int:
    """Counts business days strictly between two dates (end - start), signed, skipping the engagement
    country's weekend (Bangladesh: Friday-Saturday). `country` defaults to Engagement_Settings.xlsx."""
    from audit_suite.core import calendars
    return calendars.business_days_between(start, end, country or calendars.engagement_country())


def normalize_entity(name: str) -> str:
    """Normalizes entity name variants (e.g. trailing punctuation, casing) so
    matching across files with slightly different spellings still works."""
    if not name:
        return ""
    n = name.strip().rstrip(".")
    return n


# --- Entities come from the engagement's own Entity Roster, never from code -----------------------
# (Input/03_PBC_Requests/engagement_setup/Engagement_Setup_Package.xlsx -> Working/03_PBC_Requests/config/
# entity_roster.json). Variants are derived: case, punctuation, legal suffix, and a short name with the
# word shared by every entity removed ("Meridian Europe GmbH" -> "Europe"). The roster's optional
# "Aliases" column adds names no rule can derive (e.g. "APAC").
LEGAL_SUFFIXES = ("s.a. de c.v.", "sa de cv", "pte ltd", "pty ltd", "sdn bhd", "gmbh", "inc", "ltd", "llc", "llp",
                  "plc", "co", "corp", "ab", "ag", "sa", "bv", "nv", "srl", "spa", "kk", "oy", "as", "limited",
                  "company", "corporation", "incorporated")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_\-/.,()]", " ", str(text or "").lower())).strip()


def _strip_suffix(name: str) -> str:
    n = _norm(name)
    changed = True
    while changed:
        changed = False
        for suf in sorted((_norm(s) for s in LEGAL_SUFFIXES), key=len, reverse=True):
            if n.endswith(" " + suf):
                n, changed = n[: -len(suf) - 1].strip(), True
    return n


def load_roster(path=None) -> list[dict]:
    from audit_suite.core.paths import working_dir
    path = path or working_dir("pbc") / "config" / "entity_roster.json"
    try:
        import json
        with open(path, encoding="utf-8") as f:
            return [r for r in json.load(f) if r.get("entity")]
    except FileNotFoundError:
        return []


def _short_names(names: list[str]) -> dict[str, str]:
    """Canonical name -> short name in its original capitalisation ("Meridian Asia Pacific Pte Ltd" ->
    "Asia Pacific"): legal suffix removed, and the leading word removed when every entity shares it."""
    suffix_words = {w for s in LEGAL_SUFFIXES for w in _norm(s).split()}
    cores = {}
    for n in names:
        words = re.sub(r"[.,]", " ", n).split()
        while len(words) > 1 and words[-1].lower() in suffix_words:
            words.pop()
        cores[n] = words
    firsts = {w[0].lower() for w in cores.values() if w}
    common = len(cores) > 1 and len(firsts) == 1
    return {n: " ".join(w[1:] if common and len(w) > 1 else w) for n, w in cores.items()}


def entity_index(roster: list[dict] | None = None) -> dict[str, str]:
    """Normalised variant -> canonical entity name."""
    roster = roster if roster is not None else load_roster()
    names = [str(r["entity"]).strip() for r in roster]
    shorts = _short_names(names) if names else {}
    index: dict[str, str] = {}
    for r in roster:
        name = str(r["entity"]).strip()
        aliases = [a.strip() for a in re.split(r"[;,]", str(r.get("aliases") or "")) if a.strip()]
        for v in [name, _strip_suffix(name), shorts.get(name, "")] + aliases:
            if _norm(v):
                index.setdefault(_norm(v), name)
    return index


def entity_markers(roster: list[dict] | None = None) -> dict[str, list[str]]:
    """Canonical name -> the short names a note may use to refer to it (short name and aliases)."""
    roster = roster if roster is not None else load_roster()
    shorts = _short_names([str(r["entity"]).strip() for r in roster]) if roster else {}
    out = {}
    for r in roster:
        name = str(r["entity"]).strip()
        aliases = [a.strip() for a in re.split(r"[;,]", str(r.get("aliases") or "")) if a.strip()]
        out[name] = [m for m in [shorts.get(name, "")] + aliases if m]
    return out


def parent_entity(roster: list[dict] | None = None) -> str | None:
    roster = roster if roster is not None else load_roster()
    for r in roster:
        if re.search(r"parent|group lead", str(r.get("component_type") or ""), re.I):
            return str(r["entity"]).strip()
    return None


def canonical_entity(name: str) -> str | None:
    """The roster's spelling of an entity name written any other way, or None if it is not on the roster."""
    if not name:
        return None
    index = entity_index()
    return index.get(_norm(name)) or index.get(_strip_suffix(name))


def entity_from_filename(filename: str) -> str | None:
    """Which roster entity a file belongs to, from its name: the longest entity name, short name or alias
    found in it as whole words; 'parent' or 'group' means the parent entity. None if unclear."""
    stem = _norm(re.sub(r"\.[a-z0-9]+$", "", filename, flags=re.I))
    hits = [(len(v), canon) for v, canon in entity_index().items()
            if re.search(r"(?<![a-z0-9])" + re.escape(v) + r"(?![a-z0-9])", stem)]
    if hits:
        best = max(hits)[0]
        winners = {c for length, c in hits if length == best}
        return winners.pop() if len(winners) == 1 else None
    if re.search(r"(?<![a-z])(parent|group)(?![a-z])", stem):
        return parent_entity()
    return None


ITEM_ID_PATTERN = re.compile(r"\b[A-Z]{2,8}(?:-[A-Z]{2,8}){0,3}-\d{2,3}\b")


def find_item_ids(text: str) -> list[str]:
    """Finds all PBC-style Item IDs in a block of text, e.g. REV-01, PEN-DE-01,
    ITGC-APAC-02, SMP-PAY-DE-01. Order-preserving, de-duplicated."""
    seen = []
    for match in ITEM_ID_PATTERN.finditer(text or ""):
        token = match.group(0)
        if token not in seen:
            seen.append(token)
    return seen
