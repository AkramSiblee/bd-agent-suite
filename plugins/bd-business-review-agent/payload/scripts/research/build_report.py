"""Market / sector research report (Word and PDF) from the checked research file (Reporting from Plan).

    python scripts/research/build_report.py <engagement root> [--draft] [--as-of YYYY-MM-DD] [--no-pdf]

Reads <engagement>/_work/market_research.json, runs the research checks (refuses on FAIL unless --draft) and writes
3_Plan/<eng>_Market_Research_<CCY or BDT>.docx (+ PDF) and _handoff/market_research.json (the findings, for the
business case and the Plan module). English only.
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
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "report"), os.path.join(SCRIPTS, "bizcase")):
    sys.path.insert(0, p)
import brlib  # noqa: E402
import charts  # noqa: E402
import research as rs  # noqa: E402
from docx_pro import ProDoc  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

CONF = {"high": "High", "medium": "Medium", "low": "Low"}


def build(root, draft=False, as_of=None, pdf=True):
    checks, R = rs.check(root)
    fails = [c for c in checks if c[0] == "FAIL"]
    if fails and not draft:
        raise SystemExit("[Reporting] Research checks FAIL; fix them or build with --draft:\n  - "
                         + "\n  - ".join(f"{i}: {d}" for _, i, d in fails[:15]))
    fr = rs.frames()
    prof = firm_profile()
    as_of = as_of or (R.get("scope") or {}).get("as_of") or dt.date.today().isoformat()
    eng = R.get("engagement") or os.path.basename(os.path.normpath(root))
    st = reporting_stamp("Plan", eng, as_of, ["Market research"])
    num = {s["id"]: i + 1 for i, s in enumerate(R["sources"])}
    ref = lambda ids: "[" + ", ".join(str(num[i]) for i in ids if i in num) + "]" if ids else ""  # noqa: E731
    F = {f["id"]: f for f in R["findings"]}
    work = os.path.join(root, "_work", "charts")
    os.makedirs(work, exist_ok=True)
    scope = R.get("scope") or {}
    status = "DRAFT - research checks open" if fails else "Research as at " + as_of
    conf = defaultdict(int)
    for f in R["findings"]:
        conf[f["confidence"]] += 1
    D = ProDoc(prof)
    D.cover_page(scope.get("sector") or "", R.get("title", ""), R.get("question", ""),
                 tiles=[(str(len(R["findings"])), "findings"), (f"{conf['high']} / {conf['medium']} / {conf['low']}", "high / medium / low"),
                        (str(len(R["sources"])), "sources read"), (str(len(R.get("gaps") or [])), "gaps stated")],
                 fields=[("Scope", f"{scope.get('definition', '')}; {scope.get('geography', '')}; {scope.get('period', '')}"),
                         ("Method", "sources read in full and graded (official, company filing, association, research, press); "
                                    "HIGH confidence needs two independent publishers, one official or a filing; conflicts "
                                    "and gaps reported"), ("Date", as_of)],
                 status=status, prepared_by=f"Prepared by {prof['firm_name']}.")
    D.toc()
    D.running(f"{R.get('title', '')}  |  market research", [f"Research as at {as_of} | sources numbered in Appendix A | "
                                                            "confidence: High / Medium / Low", st])
    D.h1("1. Summary")
    D.callout(R.get("question", ""), "The question")
    for s in R.get("summary") or []:
        D.bullet(s)
    D.h1("2. Scope, sources and confidence")
    D.body(f"Sector: {scope.get('sector', '')}. Definition: {scope.get('definition', '')}. Geography: "
           f"{scope.get('geography', '')}. Period: {scope.get('period', '')}.")
    D.body("Every finding below names its sources and a confidence grade. " + " ".join(
        f"{k.capitalize()}: {v}." for k, v in fr["confidence"].items()))
    c_mix = charts.confidence_mix(R["findings"], [d for d in fr["dimensions"] if any(f["dimension"] == d["id"] for f in R["findings"])],
                                  os.path.join(work, "conf_mix.png"))
    D.figure(c_mix, "How well supported each part of the research is.", "the research file")
    n = 3
    groups = defaultdict(list)
    for f in R["findings"]:
        if isinstance(f.get("value"), (int, float)) and f.get("subject"):
            groups[(f["subject"], (f.get("unit") or "").replace(" a year", ""))].append(f)
    for d in fr["dimensions"]:
        fs = [f for f in R["findings"] if f["dimension"] == d["id"]]
        regs = R.get("regulations") if d["id"] == "regulation" else R.get("incentives") if d["id"] == "incentives" else None
        if not fs and not regs and d["id"] not in ("incentives", "regulation"):
            continue
        D.h1(f"{n}. {d['title']}", new_page=d["id"] in ("share", "regulation"))
        n += 1
        if d["id"] == "size":
            series = [(k, v) for k, v in groups.items() if len({str(x["year"]) for x in v}) >= 2 and v[0]["dimension"] == "size"]
            by_unit = defaultdict(list)
            for (subj, unit), v in groups.items():
                if v[0]["dimension"] == "size":
                    by_unit[unit].append(subj)
            for unit, subs in by_unit.items():
                pts = [f for f in R["findings"] if f.get("subject") in subs and (f.get("unit") or "").replace(" a year", "") == unit]
                if len({str(f["year"]) for f in pts}) >= 2:
                    pth = charts.subject_series(pts, subs[:3], unit, " vs ".join(subs[:3]).capitalize(),
                                                os.path.join(work, f"size_{len(os.listdir(work))}.png"))
                    D.figure(pth, f"{', '.join(subs[:3]).capitalize()} by year (each point cited below).",
                             ref(sorted({s for f in pts for s in f['sources']})))
            _ = series
        if d["id"] == "share":
            for i, t in enumerate(R.get("market_share") or []):
                pth = charts.share_bars(t, os.path.join(work, f"share_{i}.png"))
                D.figure(pth, f"{t['table']} ({t['metric']}).", ref(sorted({s for r in t['rows'] for s in r['sources']})))
                D.grid(["Company", "Share", "Source"], [[r["company"], f"{r['share']:.1%}" if r.get("share") is not None else "",
                                                         ref(r["sources"])] for r in t["rows"]], widths=[10, 3.5, 3.5],
                       caption=f"{t['table']}: metric {t['metric']}, {t['year']}.")
        if fs:
            D.grid(["Finding", "Figure", "Year", "Confidence", "Sources"],
                   [[f["claim"] + (f"  Note: {f['note']}" if f.get("note") else ""),
                     (f"{f['value']:,.2f}".rstrip("0").rstrip(".") + ("%" if f.get("unit") == "%" else f" {f.get('unit', '')}")) if isinstance(f.get("value"), (int, float)) else "",
                     str(f.get("year") or ""), CONF[f["confidence"]], ref(f["sources"])] for f in fs],
                   widths=[9.4, 2.6, 1.6, 1.8, 1.6], left=(0, 3, 4), size=8)
        if d["id"] == "regulation":
            D.grid(["Instrument", "Issuer / date", "What it does", "Applies to", "Src"],
                   [[g["instrument"], f"{g.get('issuer', '')}, {g.get('date', '')}", g.get("effect", ""), g.get("applies_to", ""),
                     ref(g["sources"])] for g in R.get("regulations") or []], widths=[3.8, 2.8, 6.2, 3, 1.2], left=(0, 1, 2, 3),
                   size=8, caption="Rules that shape the sector.")
        if d["id"] == "incentives":
            if R.get("incentives"):
                D.grid(["Incentive", "Legal basis", "Conditions", "Value", "Src"],
                       [[g["incentive"], g["legal_basis"], g.get("conditions", ""), g.get("value", ""), ref(g["sources"])]
                        for g in R["incentives"]], widths=[4, 3.6, 4.6, 3.6, 1.2], left=(0, 1, 2, 3), size=8)
            else:
                D.body("No incentive specific to the sector was found in a legal text; see the gaps in section "
                       "'Conflicts and gaps'.", italic=True)
    for key, title in (("prospects", "Prospects"), ("challenges", "Challenges"), ("opportunities", "Opportunities")):
        D.h1(f"{n}. {title}: what the findings add up to", new_page=key == "prospects")
        n += 1
        for it in R.get(key) or []:
            srcs = sorted({s for fid in it["findings"] for s in F[fid]["sources"]})
            grades = "/".join(sorted({CONF[F[fid]['confidence']] for fid in it['findings']}))
            D.bullet(f"{it['text']} (findings {', '.join(it['findings'])}; confidence {grades}) {ref(srcs)}")
    D.h1(f"{n}. Conflicts and gaps")
    for c in R.get("conflicts") or []:
        D.bullet(c["detail"], c["topic"] + ":")
    D.h2("What could not be found or read")
    for g in R.get("gaps") or []:
        D.bullet(g)
    D.h1("Appendix A. Sources", new_page=True)
    D.grid(["#", "Source", "Date", "Quality"],
           [[str(num[s["id"]]), f"{s['publisher']}: {s['title']}  {s.get('url', '')}" + (f"  (accessed {s['accessed']})" if s.get("accessed") else ""),
             s.get("date", ""), s["quality"]] for s in R["sources"]], widths=[0.8, 12.2, 2, 2], left=(0, 1, 2, 3), size=7.5)
    D.h1("Basis of preparation")
    D.bullet("Desk research from published sources, each read in full, as at the date shown. Figures are reported as the "
             "sources give them; the firm's own arithmetic is marked. The research is not an audit or a market survey.")
    D.bullet(prof["disclaimers"]["management_information"])
    out_dir = os.path.join(root, brlib.MODULE_DIRS["Plan"])
    os.makedirs(out_dir, exist_ok=True)
    path = D.save(os.path.join(out_dir, f"{eng}_Market_Research.docx"))
    pdfs = {}
    if pdf:
        from build_business_case import export_pdfs
        pdfs = export_pdfs([path])
    hd = os.path.join(root, "_handoff")
    os.makedirs(hd, exist_ok=True)
    json.dump({"module": "Plan", "tool": "research", "engagement": eng, "as_of": as_of, "status": status,
               "title": R.get("title"), "sources": R["sources"], "findings": R["findings"],
               "market_share": R.get("market_share"), "regulations": R.get("regulations"), "incentives": R.get("incentives"),
               "checks": [{"level": a, "item": b, "detail": c} for a, b, c in checks]},
              open(os.path.join(hd, "market_research.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    brlib.append_manifest(root, {"module": "Plan", "version": "1.0", "step": "market_research_checked",
                                 "inputs": ["_work/market_research.json"], "outputs": ["_handoff/market_research.json"],
                                 "as_of": as_of, "result": "FAIL" if fails else "PASS"})
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "market_research",
                                 "inputs": ["_work/market_research.json"],
                                 "outputs": [os.path.relpath(p, root) for p in [path] + list(pdfs.values())],
                                 "result": status, "type": "⚙ Script + 🧠 research"})
    return path, pdfs, status


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    path, pdfs, status = build(a.root, a.draft, a.as_of, pdf=not a.no_pdf)
    print(f"[Reporting] Market research ({status}): {path}")
    for p in pdfs.values():
        print("  pdf:", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
