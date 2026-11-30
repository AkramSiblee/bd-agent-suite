"""Business case narrative: the master file, figure tokens and the narrative checker (Plan module, bizcase tool).

The agent drafts the story into <engagement>/_work/business_case_narrative.json (schema below). Every figure in the
text is either a {{token}} filled from the verified capex appraisal (_handoff/capex_appraisal.json, after
verify_appraisal.py PASSED) or carries a citation [S#] to a logged source. The checker enforces that.

Schema (all text in plain English; [S1] cites source S1; {{npv}} inserts a verified model figure):
{
  "engagement": "...", "case_type": "expansion | diversification | market_entry | bmre",
  "title": "...", "company": "...", "headline": "one-sentence key message",
  "sources": [{"id": "S1", "publisher": "...", "title": "...", "url": "...", "date": "YYYY[-MM[-DD]]",
               "accessed": "YYYY-MM-DD", "quality": "official | secondary | press | client | firm", "note": "..."}],
  "sections": {"<section id>": {"key_message": "...", "paragraphs": ["..."], "bullets": ["..."], "confirmed": false}},
  "must_prove": [{"point": "<the case type's must-prove item>", "evidence": "...", "section": "<id>"}],
  "market_data": [{"label": "...", "value": 123.4, "unit": "...", "year": "2024", "source": "S1"}],
  "competitors": [{"name": "...", "position": "...", "source": "S2"}],
  "options": [{"name": "...", "description": "...", "pros": "...", "cons": "...", "verdict": "recommended | rejected"}],
  "risks": [{"risk": "...", "rating": "High | Medium | Low", "assessment": "...", "mitigant": "..."}],
  "milestones": [{"milestone": "...", "date": "...", "owner": "..."}],
  "kpis": ["..."],
  "asks": {"board": "...", "bank": "...", "investor": "..."}
}

    python scripts/bizcase/narrative.py check <engagement root>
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FRAMES_PATH = os.path.join(ROOT, "config", "business-case-frames.json")
QUALITY = {"official", "secondary", "press", "client", "firm"}
TOKEN = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
CITE = re.compile(r"\[(S\d+)(?:\s*[,;]\s*S\d+)*\]")
CITE_IDS = re.compile(r"S\d+")
# a number that needs a source: has %, Tk / BDT / USD, million / crore / lakh / bn, or is 13 or more (not a year)
NUM = re.compile(r"(?:Tk|BDT|USD|US\$|\$)\s?[\d,.]+|[\d][\d,]*(?:\.\d+)?\s?(?:%|percent|per cent|x\b|times|million|mn|"
                 r"crore|lakh|billion|bn|tonnes?|tons?|MT|kg|pcs|pieces|units)|\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|"
                 r"\b\d+\.\d+\b|\b(?:1[3-9]|[2-9]\d|\d{3,})\b", re.I)
# not figures that need a source: years and fiscal years, VDS service codes, quarters, section references and the
# 1.00x cover threshold
YEARish = re.compile(r"\b(?:FY\s?)?(?:19|20)\d{2}(?:[-/–]\d{2,4})?\b|\bFY\d{2}\b|\bS\d{3}\.\d{2}\b|\bQ[1-4]\b|"
                     r"\b[Ss]ections?\s\d+\b|\b1\.00?x")


def frames():
    return json.load(open(FRAMES_PATH, encoding="utf-8"))


def load(root):
    p = os.path.join(root, "_work", "business_case_narrative.json")
    return json.load(open(p, encoding="utf-8")), p


def model(root):
    meta = json.load(open(os.path.join(root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    rp = os.path.join(root, "_handoff", "capex_appraisal_results.json")
    ok = os.path.exists(rp) and json.load(open(rp, encoding="utf-8")).get("result") == "PASS"
    return meta, ok


def token_values(meta):
    """{token: (raw value, formatted text)} from the verified appraisal hand-off."""
    fr = frames()["tokens"]
    S, M = meta["series"]["Base"], meta["metrics"]
    nc = meta["nc"]
    ctx = {"metrics": M["Base"], "downside": M["Downside"], "upside": M["Upside"],
           "breakeven": meta["sensitivity"]["breakeven"], "terms": meta["terms"], "nc": nc, "N": meta["N"],
           "first_fy": meta["first_fy"], "cod_fy": meta["first_fy"] + nc, "peak_revenue": max(S["rev"]),
           "peak_ebitda": max(S["ebitda"]), "year1_revenue": S["rev"][nc], "peak_util": max(meta["util"]),
           "year1_util": meta["util"][0]}
    out = {}
    for tok, (path, fmt) in fr.items():
        v = ctx
        for part in path.split("."):
            v = v.get(part) if isinstance(v, dict) else None
        out[tok] = (v, fmt_value(v, fmt))
    return out


def fmt_value(v, fmt):
    if v is None:
        return "n/a"
    if fmt == "tk":
        sign = "-" if v < 0 else ""
        return f"{sign}Tk {abs(v) / 1e6:,.1f} million" if abs(v) >= 1e6 else f"{sign}Tk {abs(v):,.0f}"
    if fmt == "pct2":
        return f"{v:.2%}"
    if fmt == "pct1":
        return f"{v:.1%}"
    if fmt == "pct0":
        return f"{v:.0%}"
    if fmt == "x":
        return f"{v:.2f}x"
    if fmt == "years":
        return f"{v:.1f} years"
    if fmt == "drop":
        return f"{1 - v:.1%}"
    if fmt == "rise":
        return f"{v - 1:.1%}"
    if fmt == "int":
        return f"{int(v)}"
    return str(v)


def fill(text, tv):
    return TOKEN.sub(lambda m: tv[m.group(1)][1] if m.group(1) in tv else m.group(0), text)


def strip_cites(text):
    return CITE.sub("", text)


def _texts(nar):
    """(where, text) for every narrative string."""
    for sid, sec in (nar.get("sections") or {}).items():
        for k in ("key_message",):
            if sec.get(k):
                yield f"{sid}.{k}", sec[k]
        for i, p in enumerate(sec.get("paragraphs") or []):
            yield f"{sid}.p{i + 1}", p
        for i, b in enumerate(sec.get("bullets") or []):
            yield f"{sid}.b{i + 1}", b
    if nar.get("headline"):
        yield "headline", nar["headline"]
    for key in ("options", "risks", "competitors"):
        for i, item in enumerate(nar.get(key) or []):
            for f, v in item.items():
                if isinstance(v, str) and f not in ("source", "verdict", "rating", "name"):
                    yield f"{key}[{i + 1}].{f}", v
    for i, m in enumerate(nar.get("must_prove") or []):
        yield f"must_prove[{i + 1}]", m.get("evidence", "")
    for k, v in (nar.get("asks") or {}).items():
        yield f"asks.{k}", v
    for i, k in enumerate(nar.get("kpis") or []):
        yield f"kpis[{i + 1}]", k


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z(\"'“])", text) if s.strip()]


def check(root):
    """Returns (checks, nar). checks: list of (level FAIL / WARN / PASS, item, detail)."""
    fr = frames()
    nar, _ = load(root)
    meta, ok = model(root)
    tv = token_values(meta)
    out = []
    add = lambda lv, item, det="": out.append((lv, item, det))  # noqa: E731
    add("PASS" if ok else "FAIL", "Financial model verified", "verify_appraisal.py PASSED" if ok else
        "the capex appraisal has not passed verify_appraisal.py: no narrative figure can be used")
    ctype = nar.get("case_type")
    if ctype not in fr["types"]:
        add("FAIL", "Case type", f"'{ctype}' is not one of {', '.join(fr['types'])}")
        return out, nar
    src_ids = {s.get("id") for s in nar.get("sources") or []}
    used = set()
    # sources
    for s in nar.get("sources") or []:
        miss = [k for k in ("id", "publisher", "title", "quality") if not s.get(k)]
        if miss:
            add("FAIL", f"Source {s.get('id', '?')}", f"missing {', '.join(miss)}")
        elif s["quality"] not in QUALITY:
            add("FAIL", f"Source {s['id']}", f"quality '{s['quality']}' not in {sorted(QUALITY)}")
        elif s["quality"] not in ("client", "firm") and not s.get("url"):
            add("FAIL", f"Source {s['id']}", "a public source needs its URL")
        elif s["quality"] not in ("client", "firm") and not s.get("accessed"):
            add("WARN", f"Source {s['id']}", "no access date")
    # sections
    secs = nar.get("sections") or {}
    for sd in fr["sections"]:
        sec = secs.get(sd["id"])
        if not sec or not (sec.get("paragraphs") or sec.get("bullets")):
            add("FAIL", f"Section '{sd['title']}'", "missing or empty")
            continue
        words = sum(len(strip_cites(fill(t, tv)).split()) for t in (sec.get("paragraphs") or []) + (sec.get("bullets") or []))
        if words < sd.get("min_words", 0):
            add("WARN", f"Section '{sd['title']}'", f"{words} words; at least {sd['min_words']} expected")
        if sd.get("needs_citations"):
            bad = [i + 1 for i, p in enumerate(sec.get("paragraphs") or []) if not CITE.search(p)]
            if bad:
                add("FAIL", f"Section '{sd['title']}'", f"paragraph(s) {bad} have no source citation")
        if not sec.get("confirmed"):
            add("WARN", f"Section '{sd['title']}'", "not yet confirmed by the client")
    fin = secs.get("financials") or {}
    ntok = sum(len(TOKEN.findall(t)) for t in (fin.get("paragraphs") or []) + (fin.get("bullets") or []))
    if ntok < 3:
        add("FAIL", "Financial case", "fewer than 3 model figures ({{tokens}}): the figures must come from the verified model")
    summ = " ".join((secs.get("summary") or {}).get("paragraphs") or [])
    if not any(t in summ for t in ("{{npv}}", "{{irr}}", "{{eq_irr}}")):
        add("FAIL", "Executive summary", "must state the return ({{npv}} or {{irr}})")
    # tokens, citations and untraced figures
    for where, text in _texts(nar):
        for tk in TOKEN.findall(text):
            if tk not in tv:
                add("FAIL", f"Unknown figure token {{{{{tk}}}}}", where)
        for c in CITE.finditer(text):
            for sid in CITE_IDS.findall(c.group(0)):
                used.add(sid)
                if sid not in src_ids:
                    add("FAIL", f"Citation [{sid}]", f"{where}: no such source")
        for sent in sentences(text):
            body = YEARish.sub("", TOKEN.sub("", sent))
            nums = NUM.findall(body)
            if nums and not CITE.search(sent):
                add("FAIL", "Figure without a source", f"{where}: '{nums[0].strip()}' in \"{sent[:110]}\"")
    for m in nar.get("market_data") or []:
        if m.get("source") not in src_ids:
            add("FAIL", f"Market figure '{m.get('label')}'", "no valid source")
        else:
            used.add(m["source"])
    for c in nar.get("competitors") or []:
        if c.get("source"):
            used.add(c["source"])
    unused = sorted(src_ids - used)
    if unused:
        add("WARN", "Sources not cited", ", ".join(unused))
    # the case type's must-prove points
    need = fr["types"][ctype]["must_prove"]
    have = [m for m in nar.get("must_prove") or [] if m.get("evidence") and m.get("section") in secs]
    if len(have) < len(need):
        add("FAIL", "Must-prove points", f"{len(have)} of {len(need)} addressed with evidence: " + "; ".join(need))
    # consistency of tone with the numbers
    M = meta["metrics"]["Base"]
    text_all = " ".join(t for _, t in _texts(nar)).lower()
    if M["npv"] < 0 and re.search(r"positive (npv|net present value)|creates value|meets the hurdle", text_all):
        add("FAIL", "Story contradicts the numbers", "the text claims value creation but the Base NPV is negative")
    if M["dscr_min"] < 1 and re.search(r"comfortabl|fully cover|amply", text_all):
        add("FAIL", "Story contradicts the numbers", "the text describes comfortable cover but the minimum DSCR is below 1.00x")
    for aud in fr["audiences"]:
        if not (nar.get("asks") or {}).get(aud):
            add("WARN", f"Ask for {aud}", "not written")
    if not [x for x in out if x[0] == "FAIL"]:
        add("PASS", "Narrative checks", "every figure is a verified model token or cited; all sections present")
    return out, nar


def main(argv):
    if len(argv) < 2 or argv[0] != "check":
        print(__doc__)
        return 2
    checks, _ = check(argv[1])
    for lv, item, det in checks:
        if lv != "PASS" or item in ("Narrative checks", "Financial model verified"):
            print(f"[QA] {lv}: {item}" + (f" -- {det}" if det else ""))
    f = sum(1 for c in checks if c[0] == "FAIL")
    w = sum(1 for c in checks if c[0] == "WARN")
    print(f"[QA] Business case narrative: {f} FAIL, {w} WARN -> {'FAIL' if f else 'PASS'}")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
