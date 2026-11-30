"""Deep market / sector research: the research file and its checker (Plan module, research tool).

The agent researches and records everything in <engagement>/_work/market_research.json:
{
  "engagement": "...", "title": "...", "question": "what the research must answer",
  "scope": {"sector": "...", "definition": "products / HS or BSIC codes covered", "geography": "Bangladesh",
            "period": "FY2021-FY2026", "as_of": "YYYY-MM-DD"},
  "sources": [{"id": "S1", "publisher": "...", "title": "...", "url": "...", "date": "YYYY[-MM[-DD]]",
               "accessed": "YYYY-MM-DD", "quality": "official | filing | association | research | press | secondary | client",
               "quoted_from": "S#  (when this source only repeats another)", "note": "..."}],
  "findings": [{"id": "F1", "dimension": "<research-frames dimension id>", "claim": "plain-English statement",
                "subject": "what the figure measures, e.g. installed capacity",
                "value": 123.4, "unit": "...", "year": "2024", "sources": ["S1", "S3"],
                "confidence": "high | medium | low", "note": "definition, method, caveats"}],
  "market_share": [{"table": "Cement: installed capacity, 2024", "metric": "capacity | revenue | volume",
                    "year": "2024", "unit": "million tonnes", "rows": [{"company": "...", "value": 10.2, "share": 0.12,
                    "sources": ["S2"]}], "total": 100.0, "total_sources": ["S2"]}],
  "regulations": [{"instrument": "...", "issuer": "...", "date": "...", "effect": "...", "applies_to": "...", "sources": ["S5"]}],
  "incentives": [{"incentive": "...", "legal_basis": "Act / SRO / circular and section", "conditions": "...",
                  "value": "...", "sources": ["S6"]}],
  "prospects": [{"text": "...", "findings": ["F3"]}], "challenges": [...], "opportunities": [...],
  "conflicts": [{"topic": "...", "detail": "S1 says X, S4 says Y; why they differ", "findings": ["F2"]}],
  "gaps": ["what could not be found or read, and where it might be"],
  "summary": ["the five to eight things a reader must know"]
}

    python scripts/research/research.py check <engagement root>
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

import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FRAMES = os.path.join(ROOT, "config", "research-frames.json")
STRONG = {"official", "filing"}


def frames():
    return json.load(open(FRAMES, encoding="utf-8"))


def load(root):
    return json.load(open(os.path.join(root, "_work", "market_research.json"), encoding="utf-8"))


def year_of(s):
    m = re.search(r"(19|20)\d{2}", str(s or ""))
    return int(m.group(0)) if m else None


def check(root, today=None):
    return check_data(load(root), today)


def check_data(R, today=None, require_all_dimensions=True):
    fr = frames()
    out = []
    add = lambda lv, item, det="": out.append((lv, item, det))  # noqa: E731
    src = {s.get("id"): s for s in R.get("sources") or []}
    qual = set(fr["quality"])
    today_y = year_of(today or (R.get("scope") or {}).get("as_of")) or 2026
    for s in src.values():
        miss = [k for k in ("id", "publisher", "title", "quality") if not s.get(k)]
        if miss:
            add("FAIL", f"Source {s.get('id', '?')}", f"missing {', '.join(miss)}")
        elif s["quality"] not in qual:
            add("FAIL", f"Source {s['id']}", f"quality '{s['quality']}' not in {sorted(qual)}")
        elif s["quality"] != "client" and not s.get("url"):
            add("FAIL", f"Source {s['id']}", "a public source needs its URL")
        if s.get("quoted_from") and s["quoted_from"] not in src:
            add("FAIL", f"Source {s['id']}", f"quoted_from {s['quoted_from']} is not a source")
    used = set()

    def refs(where, ids, need=1):
        ids = ids or []
        bad = [i for i in ids if i not in src]
        if bad:
            add("FAIL", where, f"unknown source(s) {bad}")
        if len(ids) < need:
            add("FAIL", where, "no source")
        used.update(i for i in ids if i in src)
        return [src[i] for i in ids if i in src]

    def independent(ss):
        """Distinct publishers, not counting a source that only quotes another in the set."""
        ids = {s["id"] for s in ss}
        pubs = {s["publisher"].strip().lower() for s in ss if not (s.get("quoted_from") in ids)}
        return len(pubs)

    F = {f.get("id"): f for f in R.get("findings") or []}
    dims = {d["id"] for d in fr["dimensions"]}
    for f in F.values():
        w = f"Finding {f.get('id')}"
        if f.get("dimension") not in dims:
            add("FAIL", w, f"dimension '{f.get('dimension')}' not in {sorted(dims)}")
        ss = refs(w, f.get("sources"))
        if f.get("value") is not None and (not f.get("unit") or not f.get("year")):
            add("FAIL", w, "a figure needs its unit and year")
        conf = f.get("confidence")
        if conf not in ("high", "medium", "low"):
            add("FAIL", w, "confidence must be high, medium or low")
        elif conf == "high" and (independent(ss) < 2 or not any(s["quality"] in STRONG for s in ss)):
            add("FAIL", w, "HIGH needs two independent publishers, one official or a company filing "
                           f"(has {independent(ss)} independent; qualities {[s['quality'] for s in ss]})")
        elif conf == "medium" and not (any(s["quality"] in STRONG | {"association"} for s in ss) or independent(ss) >= 2):
            add("FAIL", w, "MEDIUM needs one official / filing / association source or two independent sources")
        y = year_of(f.get("year"))
        if y and today_y - y > fr["stale_years"]:
            add("WARN", w, f"figure from {y}: older than {fr['stale_years']} years; say so in the text")
    # conflicts: the same dimension / unit / year with values more than the tolerance apart must be recorded
    groups = defaultdict(list)
    for f in F.values():
        if isinstance(f.get("value"), (int, float)):
            if not f.get("subject"):
                add("WARN", f"Finding {f.get('id')}", "a figure needs a subject (what it measures) so conflicts can be checked")
                continue
            groups[(str(f["subject"]).strip().lower(), (f.get("unit") or "").lower(), str(f.get("year")))].append(f)
    recorded = {fid for c in R.get("conflicts") or [] for fid in c.get("findings") or []}
    for k, fs in groups.items():
        vals = [f["value"] for f in fs]
        if len(fs) > 1 and min(vals) > 0 and max(vals) / min(vals) - 1 > fr["conflict_tolerance"]:
            missing = [f["id"] for f in fs if f["id"] not in recorded]   # every finding in the group must be covered
            if missing:
                add("FAIL", "Unrecorded conflict", f"{[f['id'] for f in fs]} ({k[0]}, {k[1]}, {k[2]}): {vals} differ by more "
                                                   f"than {fr['conflict_tolerance']:.0%}; record it under conflicts")
    # market share tables
    if not R.get("market_share"):
        add("WARN", "Market share", "no market-share table: record why under gaps")
    for t in R.get("market_share") or []:
        w = f"Share table '{t.get('table')}'"
        if t.get("metric") not in ("capacity", "revenue", "volume", "sales", "production"):
            add("FAIL", w, "metric must be capacity, revenue, volume, sales or production")
        if not t.get("year"):
            add("FAIL", w, "no year")
        shares = []
        for r in t.get("rows") or []:
            refs(f"{w} / {r.get('company')}", r.get("sources"))
            sh = r.get("share")
            if sh is None and t.get("total") and r.get("value") is not None:
                sh = r["value"] / t["total"]
            if sh is not None:
                shares.append(sh)
        tot = sum(shares)
        if tot > 1 + fr["share_tolerance"]:
            add("FAIL", w, f"shares add to {tot:.1%}, more than 100%")
        elif shares and tot < 1 - fr["share_tolerance"] and not any("other" in str(r.get("company")).lower() for r in t["rows"]):
            add("WARN", w, f"shares add to {tot:.1%}: add an 'Others' row or explain the total")
        if t.get("total") is not None:
            refs(f"{w} total", t.get("total_sources"))
    # regulations and incentives
    for i, g in enumerate(R.get("regulations") or [], start=1):
        ss = refs(f"Regulation {i} ({g.get('instrument', '')[:40]})", g.get("sources"))
        if ss and not any(s["quality"] == "official" for s in ss):
            add("WARN", f"Regulation {i} ({g.get('instrument', '')[:40]})", "not read from an official text (gazette, regulator, bdlaws)")
    for i, g in enumerate(R.get("incentives") or [], start=1):
        w = f"Incentive {i} ({g.get('incentive', '')[:40]})"
        ss = refs(w, g.get("sources"))
        if not g.get("legal_basis"):
            add("FAIL", w, "no legal basis (Act / SRO / circular and section)")
        elif ss and not any(s["quality"] == "official" for s in ss):
            add("WARN", w, "legal basis not read from the official text")
    # prospects / challenges / opportunities must rest on findings
    for key in ("prospects", "challenges", "opportunities"):
        items = R.get(key) or []
        if not items:
            add("FAIL", key.capitalize(), "none recorded")
        for i, it in enumerate(items, start=1):
            if not it.get("findings") or any(x not in F for x in it["findings"]):
                add("FAIL", f"{key.capitalize()} {i}", "must cite the finding(s) it rests on")
    for d in fr["dimensions"] if require_all_dimensions else []:
        if d["required"] and not any(f.get("dimension") == d["id"] for f in F.values()) and \
                not (d["id"] in ("regulation", "incentives") and R.get("regulations" if d["id"] == "regulation" else "incentives")):
            if not any(d["title"].lower() in str(g).lower() or d["id"] in str(g).lower() for g in R.get("gaps") or []):
                add("FAIL", f"Dimension '{d['title']}'", "no finding and not listed as a gap")
    unused = sorted(set(src) - used)
    if unused:
        add("WARN", "Sources not used", ", ".join(unused))
    if not R.get("summary"):
        add("FAIL", "Summary", "no summary")
    conf = defaultdict(int)
    for f in F.values():
        conf[f.get("confidence")] += 1
    if not [x for x in out if x[0] == "FAIL"]:
        add("PASS", "Research checks", f"{len(F)} findings ({conf['high']} high, {conf['medium']} medium, {conf['low']} low), "
                                       f"{len(src)} sources, {len(R.get('gaps') or [])} gaps recorded")
    return out, R


def main(argv):
    if len(argv) < 2 or argv[0] != "check":
        print(__doc__)
        return 2
    checks, _ = check(argv[1])
    for lv, item, det in checks:
        print(f"[QA] {lv}: {item}" + (f" -- {det}" if det else ""))
    f = sum(1 for c in checks if c[0] == "FAIL")
    print(f"[QA] Market research: {f} FAIL, {sum(1 for c in checks if c[0] == 'WARN')} WARN -> {'FAIL' if f else 'PASS'}")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
