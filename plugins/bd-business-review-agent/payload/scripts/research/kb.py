"""Industry knowledge base for market research (Plan module, research tool).

Each industry in config/industries.json has knowledge/industries/<id>.json:
  - "source_map": where the evidence lives (statistics series, regulator, association, listed companies, laws,
    incentive instruments, HS codes, known gaps), each with quality and access notes
  - a verified baseline in the research-file format (sources, findings, market_share, regulations, incentives,
    prospects / challenges / opportunities, conflicts, gaps, summary); every finding has "review_by" (YYYY-MM-DD)
  - "last_reviewed"

    python scripts/research/kb.py status                 coverage and freshness dashboard
    python scripts/research/kb.py check <id | all>       the research checks on each baseline
    python scripts/research/kb.py seed <id> <engagement root> [--question "..."] [--as-of YYYY-MM-DD]
        start an engagement's _work/market_research.json from the baseline (stale findings marked for re-check)
    python scripts/research/kb.py absorb <engagement root> <id>
        fold an engagement's checked research back into the knowledge base (newer evidence replaces older on the
        same subject and year; new sources renumbered)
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
import copy
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import research as rs  # noqa: E402

KB = os.path.join(ROOT, "knowledge", "industries")
REG = os.path.join(ROOT, "config", "industries.json")
LISTS = ("market_share", "regulations", "incentives", "prospects", "challenges", "opportunities", "conflicts")


def registry():
    return json.load(open(REG, encoding="utf-8"))


def path(i):
    return os.path.join(KB, f"{i}.json")


def load(i):
    p = path(i)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def save(i, d):
    os.makedirs(KB, exist_ok=True)
    json.dump(d, open(path(i), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def stale(f, today):
    rb = f.get("review_by")
    return bool(rb) and dt.date.fromisoformat(rb) < today


def check_one(i, today=None):
    d = load(i)
    if not d:
        return None, [("FAIL", "Missing", f"no knowledge/industries/{i}.json")]
    out, _ = rs.check_data(d, today)
    t = dt.date.fromisoformat(today) if today else dt.date.today()
    for f in d.get("findings") or []:
        if not f.get("review_by"):
            out.append(("FAIL", f"Finding {f.get('id')}", "no review_by date"))
        elif stale(f, t):
            out.append(("WARN", f"Finding {f.get('id')}", f"past its review date {f['review_by']}: re-verify before use"))
    sm = d.get("source_map") or []
    if len(sm) < 5:
        out.append(("FAIL", "Source map", f"{len(sm)} entries; at least 5 expected"))
    return d, out


def status(today=None):
    t = dt.date.fromisoformat(today) if today else dt.date.today()
    rows = []
    for ind in registry()["industries"]:
        d, chk = check_one(ind["id"], today)
        if d is None:
            rows.append((ind["batch"], ind["id"], "-", "-", "-", "-", "-", "not started"))
            continue
        F = d.get("findings") or []
        conf = {c: sum(1 for f in F if f.get("confidence") == c) for c in ("high", "medium", "low")}
        fails = sum(1 for c in chk if c[0] == "FAIL")
        rows.append((ind["batch"], ind["id"], len(F), f"{conf['high']}/{conf['medium']}/{conf['low']}",
                     sum(1 for f in F if stale(f, t)), len(d.get("sources") or []), len(d.get("source_map") or []),
                     "FAIL" if fails else f"ok, reviewed {d.get('last_reviewed', '?')}"))
    print(f"{'B':2s} {'industry':24s} {'facts':>5s} {'H/M/L':>9s} {'stale':>5s} {'srcs':>4s} {'map':>4s}  status")
    for r in rows:
        print(f"{r[0]:<2} {r[1]:24s} {str(r[2]):>5s} {str(r[3]):>9s} {str(r[4]):>5s} {str(r[5]):>4s} {str(r[6]):>4s}  {r[7]}")
    return rows


def seed(i, root, question=None, as_of=None):
    d = load(i)
    if not d:
        raise SystemExit(f"[Plan] No knowledge base for '{i}'.")
    t = dt.date.fromisoformat(as_of) if as_of else dt.date.today()
    R = {k: copy.deepcopy(d.get(k)) for k in ("title", "scope", "sources", "findings", "summary", "gaps") + LISTS}
    R["engagement"] = os.path.basename(os.path.normpath(root))
    R["question"] = question or d.get("question") or ""
    R["scope"] = dict(R.get("scope") or {}, as_of=t.isoformat())
    R["seeded_from"] = {"industry": i, "last_reviewed": d.get("last_reviewed")}
    for f in R["findings"]:
        if stale(f, t):
            f["note"] = (f.get("note", "") + " STALE in the knowledge base: re-verify before relying on it.").strip()
            f["confidence"] = "low"
    os.makedirs(os.path.join(root, "_work"), exist_ok=True)
    p = os.path.join(root, "_work", "market_research.json")
    json.dump(R, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return p


def absorb(root, i, today=None):
    """Merge an engagement's research into the knowledge base; returns counts."""
    E = rs.load(root)
    chk, _ = rs.check_data(E, today)
    if any(c[0] == "FAIL" for c in chk):
        raise SystemExit("[Plan] The engagement research has FAILs: fix them before adding it to the knowledge base.")
    d = load(i) or {"id": i, "source_map": [], "sources": [], "findings": [], "summary": [], "gaps": []}
    t = dt.date.fromisoformat(today) if today else dt.date.today()
    # sources: match by URL, else add with a new id
    by_url = {s.get("url"): s["id"] for s in d["sources"] if s.get("url")}
    n = max([int(s["id"][1:]) for s in d["sources"]] or [0])
    remap = {}
    for s in E.get("sources") or []:
        if s.get("url") in by_url:
            remap[s["id"]] = by_url[s["url"]]
            continue
        n += 1
        ns = dict(s, id=f"S{n}")
        if ns.get("quoted_from"):
            ns["quoted_from"] = remap.get(ns["quoted_from"], ns["quoted_from"])
        d["sources"].append(ns)
        remap[s["id"]] = ns["id"]
    rmap = lambda ids: [remap.get(x, x) for x in ids or []]  # noqa: E731
    key = lambda f: (str(f.get("subject") or f.get("claim")).lower(), str(f.get("year")))  # noqa: E731
    have = {key(f): k for k, f in enumerate(d["findings"])}
    fn = max([int(f["id"][1:]) for f in d["findings"]] or [0])
    added = replaced = 0
    idmap = {}
    for f in E.get("findings") or []:
        nf = dict(f, sources=rmap(f.get("sources")))
        nf.setdefault("review_by", (t + dt.timedelta(days=365)).isoformat())
        nf["note"] = nf.get("note", "").replace(" STALE in the knowledge base: re-verify before relying on it.", "")
        if key(f) in have:
            k = have[key(f)]
            nf["id"] = d["findings"][k]["id"]
            d["findings"][k] = nf
            replaced += 1
        else:
            fn += 1
            nf["id"] = f"F{fn}"
            d["findings"].append(nf)
            added += 1
        idmap[f["id"]] = nf["id"]
    for lst in LISTS:
        for it in E.get(lst) or []:
            it = copy.deepcopy(it)
            if "sources" in it:
                it["sources"] = rmap(it["sources"])
            for r in it.get("rows") or []:
                r["sources"] = rmap(r.get("sources"))
            if "total_sources" in it:
                it["total_sources"] = rmap(it["total_sources"])
            if "findings" in it:
                it["findings"] = [idmap.get(x, x) for x in it["findings"]]
            cur = d.setdefault(lst, [])
            if it not in cur:
                cur.append(it)
    d["last_reviewed"] = t.isoformat()
    save(i, d)
    return {"added": added, "replaced": replaced, "sources": len(d["sources"])}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "check", "seed", "absorb"])
    ap.add_argument("a", nargs="?")
    ap.add_argument("b", nargs="?")
    ap.add_argument("--question")
    ap.add_argument("--as-of")
    x = ap.parse_args(argv)
    if x.cmd == "status":
        status(x.as_of)
    elif x.cmd == "check":
        ids = [i["id"] for i in registry()["industries"]] if x.a in (None, "all") else [x.a]
        bad = 0
        for i in ids:
            d, chk = check_one(i, x.as_of)
            if d is None:
                continue
            f = [c for c in chk if c[0] == "FAIL"]
            bad += bool(f)
            print(f"[QA] {i}: {'FAIL' if f else 'PASS'}" + ("".join(f"\n    {c[1]}: {c[2]}" for c in f[:8])))
        return 1 if bad else 0
    elif x.cmd == "seed":
        print("[Plan] Seeded:", seed(x.a, x.b, x.question, x.as_of))
    else:
        print("[Plan] Absorbed:", absorb(x.a, x.b, x.as_of))
    return 0


if __name__ == "__main__":
    sys.exit(main())
