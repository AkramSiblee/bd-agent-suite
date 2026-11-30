"""QA module (6): Bangladesh tax-table loader, lookup and audit.

Used by the Plan and Value modules to fetch a rate in force on a date, and by QA to report on the table's
health. Every value comes from config/bangladesh-tax-tables.json; nothing here contains a rate.

    python scripts/qa/tax_tables.py                                   # audit the table as of today
    python scripts/qa/tax_tables.py --as-of 2027-06-30                # audit as of another date
    python scripts/qa/tax_tables.py --lookup corp_rate 2026-09-30 non_listed_company
    python scripts/qa/tax_tables.py --corp non_listed_company 2026-09-30 --cashless   # rate after the cashless reduction
    python scripts/qa/tax_tables.py --categories                      # list company / turnover / VAT categories

Keyed items (several entries for one item, told apart by a key inside the value) are looked up with the key:
corp_rate and turnover_tax_rate by "category", vat_rate by "regime", dep_class by "class".

Exit codes: 0 = no FAIL (WARNs allowed), 1 = FAIL (schema error, overlapping entries, unknown source),
2 = lookup found nothing.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLE_PATH = os.path.join(ROOT, "config", "bangladesh-tax-tables.json")
REQUIRED = ("id", "jurisdiction", "item", "value", "unit", "effective_from", "effective_to", "source",
            "source_quality", "status", "verified_on")
JURISDICTIONS = {"BD"}
KEY_FIELDS = ("category", "regime", "class", "pool")
MODULE = "QA"


def _d(s):
    return dt.date.fromisoformat(s) if s else None


def load(path=TABLE_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _covers(e, on):
    lo, hi = _d(e["effective_from"]), _d(e["effective_to"])
    return (lo is None or lo <= on) and (hi is None or on <= hi)


def _key(e):
    v = e["value"]
    if isinstance(v, dict):
        for k in KEY_FIELDS:
            if k in v:
                return str(v[k])
    return None


def lookup(item, jurisdiction, on, table=None, allow_proposed=False, key=None, hold_last=False):
    """Return the single entry for item/jurisdiction (and key, for keyed items) in force on date `on`.

    hold_last=True: if `on` falls after the last entry's effective_to (e.g. a projection year beyond the rates the
    Finance Act has fixed), return a copy of that last entry with "held_from" set, so the caller can disclose that
    the rate is assumed unchanged. Raises LookupError if none, or if more than one matches (an overlap is a table defect)."""
    table = table or load()
    on = _d(on) if isinstance(on, str) else on
    cands = [e for e in table["entries"] if e["item"] == item and e["jurisdiction"] == jurisdiction
             and (key is None or _key(e) == str(key)) and (allow_proposed or e["status"] != "proposed")]
    hits = [e for e in cands if _covers(e, on)]
    if not hits and hold_last:
        past = [e for e in cands if e["effective_to"] and _d(e["effective_to"]) < on]
        if past:
            last = dict(max(past, key=lambda e: _d(e["effective_to"])))
            last["held_from"] = last["effective_to"]
            return last
    if not hits:
        raise LookupError(f"No {item} entry{' for ' + str(key) if key else ''} ({jurisdiction}) on {on}")
    if len(hits) > 1:
        raise LookupError(f"Overlapping {item} entries ({jurisdiction}) on {on}: {[h['id'] for h in hits]}")
    return hits[0]


def categories(item, table=None):
    """Keys available for a keyed item, e.g. categories('corp_rate')."""
    table = table or load()
    return sorted({_key(e) for e in table["entries"] if e["item"] == item and _key(e)})


def dep_class(cls, table=None):
    """Third Schedule tax-depreciation (or amortisation) class entry, e.g. dep_class('PM')."""
    table = table or load()
    for e in table["entries"]:
        if e["item"] == "dep_class" and e["value"]["class"] == str(cls):
            return e
    raise LookupError(f"Tax depreciation class {cls} not in table (known: {', '.join(categories('dep_class', table))})")


def corp_rate(category, on, cashless=False, table=None, hold_last=False):
    """Corporate income-tax rate for a company category on a date, after the cashless reduction if it applies.

    "held" in the result is True when hold_last carried the last enacted rate past its effective_to."""
    table = table or load()
    base = lookup("corp_rate", "BD", on, table, key=category, hold_last=hold_last)
    rate, entries, red = base["value"]["rate"], [base["id"]], 0.0
    quality = [base["source_quality"]]
    held = "held_from" in base
    if cashless and base["value"].get("cashless_reduction_eligible"):
        ce = lookup("corp_rate_cashless_reduction", "BD", on, table, hold_last=hold_last)
        held = held or "held_from" in ce
        if category in ce["value"]["applies_to"]:
            red = ce["value"]["reduction"]
            entries.append(ce["id"])
            quality.append(ce["source_quality"])
    return {"category": category, "on": str(on), "base_rate": rate, "cashless_reduction": red,
            "rate": round(rate - red, 6), "entries": entries, "held": held,
            "source_quality": "official" if all(q == "official" for q in quality) else "secondary"}


def turnover_rate(category, on, table=None):
    """Turnover-tax rate on gross receipts (Income Tax Act 2023 as amended by the Finance Act 2026)."""
    return lookup("turnover_tax_rate", "BD", on, table, key=category)


def vat_rate(regime, on, table=None):
    """VAT rate for a regime: standard (15%), trade, turnover (VAT-Act turnover tax) or exempt."""
    return lookup("vat_rate", "BD", on, table, key=regime)


def audit(as_of=None, table=None):
    """Return a list of (level, entry_id, message). level is FAIL / WARN / INFO."""
    table = table or load()
    as_of = as_of or dt.date.today()
    months = table["_meta"].get("staleness_months", 12)
    sources = table["_meta"].get("sources", {})
    out = []
    ids = set()
    for e in table["entries"]:
        missing = [k for k in REQUIRED if k not in e]
        eid = e.get("id", "?")
        if missing:
            out.append(("FAIL", eid, f"missing fields {missing}"))
            continue
        if eid in ids:
            out.append(("FAIL", eid, "duplicate id"))
        ids.add(eid)
        if e["jurisdiction"] not in JURISDICTIONS:
            out.append(("FAIL", eid, f"unknown jurisdiction {e['jurisdiction']}"))
        if e["source"] not in sources:
            out.append(("FAIL", eid, f"source key {e['source']} not in _meta.sources"))
        lo, hi = _d(e["effective_from"]), _d(e["effective_to"])
        if lo and hi and lo > hi:
            out.append(("FAIL", eid, "effective_from after effective_to"))
        verified = _d(e["verified_on"])
        stale_on = verified.replace(year=verified.year + months // 12) if months % 12 == 0 else \
            verified + dt.timedelta(days=round(months * 30.44))
        if as_of > stale_on:
            out.append(("WARN", eid, f"stale: verified {verified}, re-verify after {stale_on}"))
        if e["source_quality"] != "official":
            out.append(("WARN", eid, f"secondary source ({sources.get(e['source'], {}).get('publisher', '?')}); "
                                     "needs an official citation"))
        if e["status"] == "proposed":
            out.append(("INFO", eid, "proposed measure: excluded from lookups unless a scenario allows it"))
        if e.get("todo"):
            out.append(("INFO", eid, "TODO: " + e["todo"]))
    # overlap check per item/jurisdiction/key
    groups = {}
    for e in table["entries"]:
        if e.get("status") == "proposed":
            continue
        groups.setdefault((e["item"], e["jurisdiction"], _key(e)), []).append(e)
    for key, es in groups.items():
        for i, a in enumerate(es):
            for b in es[i + 1:]:
                alo, ahi = _d(a["effective_from"]) or dt.date.min, _d(a["effective_to"]) or dt.date.max
                blo, bhi = _d(b["effective_from"]) or dt.date.min, _d(b["effective_to"]) or dt.date.max
                if alo <= bhi and blo <= ahi:
                    out.append(("FAIL", a["id"], f"overlaps {b['id']} for {key[0]} {key[2] or ''}".rstrip()))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--as-of", help="Audit date (default today), ISO format")
    ap.add_argument("--lookup", nargs="+", metavar="ARG", help="ITEM DATE [KEY]")
    ap.add_argument("--corp", nargs=2, metavar=("CATEGORY", "DATE"))
    ap.add_argument("--cashless", action="store_true", help="with --corp: all transactions through banks")
    ap.add_argument("--categories", action="store_true")
    ap.add_argument("--allow-proposed", action="store_true")
    a = ap.parse_args(argv)
    table = load()
    if a.categories:
        for item in ("corp_rate", "turnover_tax_rate", "vat_rate", "dep_class"):
            print(f"{item}: {', '.join(categories(item, table))}")
        return 0
    if a.lookup:
        if len(a.lookup) not in (2, 3):
            ap.error("--lookup needs ITEM DATE [KEY]")
        item, on = a.lookup[0], a.lookup[1]
        key = a.lookup[2] if len(a.lookup) == 3 else None
        try:
            e = lookup(item, "BD", on, table=table, allow_proposed=a.allow_proposed, key=key)
        except LookupError as ex:
            print(f"[{MODULE}] {ex}")
            return 2
        src = table["_meta"]["sources"][e["source"]]
        print(json.dumps(e["value"]), f"| {e['id']} | {e['source_quality']} | {src['title']} ({src['url']})")
        return 0
    if a.corp:
        try:
            r = corp_rate(a.corp[0], a.corp[1], cashless=a.cashless, table=table)
        except LookupError as ex:
            print(f"[{MODULE}] {ex}")
            return 2
        print(json.dumps(r, indent=1))
        return 0
    as_of = _d(a.as_of) if a.as_of else dt.date.today()
    res = audit(as_of, table)
    n = len(table["entries"])
    for lvl in ("FAIL", "WARN", "INFO"):
        rows = [r for r in res if r[0] == lvl]
        for _, eid, msg in rows:
            print(f"[{MODULE}] {lvl:4} {eid:24} {msg}")
    fails = sum(1 for r in res if r[0] == "FAIL")
    warns = sum(1 for r in res if r[0] == "WARN")
    print(f"\n[{MODULE}] Bangladesh tax table: {n} entries, as of {as_of}: {fails} FAIL, {warns} WARN -> "
          f"{'FAIL' if fails else ('PASS with warnings' if warns else 'PASS')}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
