"""Capital-raising suite: the release QA step. Runs on every document before it leaves the firm.

Checks (FAIL blocks release; REVIEW needs a reviewer's note; PASS / INFO for the record):
  1. model verified      the appraisal workbook passed Excel recalculation = Python (capex_appraisal_results PASS)
  2. narrative           the business-case narrative checker has no FAIL (every figure a token or cited)
  3. sections            every section the family checklist requires is in the document (config/capital-docs.json)
  4. figures tie out     every number printed in the document is in the figure register, the checked narrative or the
                         deal facts (years, dates and counts up to 31 excepted)
  5. route open          the client screened ELIGIBLE (or ELIGIBLE SUBJECT TO CONFIRMATIONS) for the family's route
                         (scripts/fundraise/routes.py hand-off), if one was given
  6. deal facts          facts used but missing ('to be confirmed') and facts without evidence
  7. notice and stamps   disclaimers, sign-off block and the 'Prepared by: <Module> module' attribution line present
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

from docx import Document

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SCRIPTS, "bizcase"))
import narrative as nar_mod  # noqa: E402
from factbase import NUMBER, STANDARDS, norm_num  # noqa: E402

YEARS = re.compile(r"\b(?:FY\s?)?(?:19|20)\d{2}(?:[-/–]\d{2,4})?\b|\bFY\d{2}\b|"
                   r"\b\d{1,2}\s(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s(?:19|20)\d{2}\b")
REF = re.compile(r"\b(?:BRPD|FEPD|FEID|DFIM|SMESPD|ACD|FID|CL|Circular(?: Letter)?(?: No\.)?|s\.|ss\.|para|paras|rule|"
                 r"r\.|Act No\.|SRO|Schedule|section|sections|ISRS|IFRS|IAS|ISA)\s?[\d./()a-z-]+", re.I)


def doc_text(path):
    d = Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                parts.append(c.text)
    for s in d.sections:
        for p in list(s.header.paragraphs) + list(s.footer.paragraphs):
            parts.append(p.text)
    return "\n".join(parts)


def untraced_numbers(text, allowed):
    """Numbers in text not in `allowed` (normalized), ignoring years / dates / rule references / counts <= 31."""
    clean = STANDARDS.sub(" ", REF.sub(" ", YEARS.sub(" ", text)))
    out = []
    for line in clean.split("\n"):
        for m in NUMBER.finditer(line):
            raw = m.group(0).rstrip(",.")
            n = norm_num(raw)
            try:
                if "." not in n and int(n) <= 31:
                    continue
            except ValueError:
                pass
            if n not in allowed:
                out.append((raw, line.strip()[:110]))
    return out


def run(docx_path, cdoc, fb, facts=None, routes_path=None, family_routes=(), route_status=None, narrative="business_case",
        forbid=(), route_note=None):
    """route_status: {route id: status} from routes.evaluate (overrides routes_path); narrative: 'business_case' |
    'equity' | None; forbid: strings that must not appear (e.g. the company name in an anonymous teaser);
    route_note: text that turns a NOT ELIGIBLE route result into REVIEW (a readiness document)."""
    checks = []

    def add(level, check, detail):
        checks.append({"check": check, "result": level, "detail": detail})

    # 1 model
    add("PASS" if fb.verified else "FAIL", "Model verified",
        "appraisal workbook: Excel recalculation = Python engine (PASS)" if fb.verified else
        "capex_appraisal_results.json is missing or not PASS: run scripts/capex/verify_appraisal.py")
    # 2 narrative
    if narrative == "equity":
        if fb.equity_nar:
            nc = fb.check_narrative(fb.equity_nar)
            f = [c for c in nc if c[0] == "FAIL"]
            add("FAIL" if f else "PASS", "Equity narrative", "; ".join(f"{c[1]}: {c[2]}" for c in f[:4]) if f else nc[0][2])
        else:
            add("FAIL", "Equity narrative", "no _work/capital_equity_narrative.json: the agent drafts the equity story first")
    elif narrative is None:
        pass
    elif fb.nar:
        nc, _ = nar_mod.check(fb.root)
        f = [c for c in nc if c[0] == "FAIL"]
        add("FAIL" if f else "PASS", "Narrative checker",
            "; ".join(f"{c[1]}: {c[2]}" for c in f[:4]) if f else "every narrative figure is a model token or cited")
    else:
        add("REVIEW", "Narrative checker", "no business-case narrative: the document uses model figures and deal facts only")
    # 3 sections
    req = [s["id"] for s in cdoc.spec["sections"]]
    miss = [s for s in req if s not in cdoc.sections_done]
    add("FAIL" if miss else "PASS", "Required sections",
        f"missing: {', '.join(miss)}" if miss else f"all {len(req)} sections present ({cdoc.family} / {cdoc.doc_id})")
    # 4 figures
    text = doc_text(docx_path)
    bad = untraced_numbers(text, fb.allowed_numbers())
    seen, uniq = set(), []
    for raw, ctx in bad:
        if raw not in seen:
            seen.add(raw)
            uniq.append((raw, ctx))
    add("FAIL" if uniq else "PASS", "Every figure ties to a source",
        ("; ".join(f"'{r}' in \"{c}\"" for r, c in uniq[:6]) + (f" (+{len(uniq) - 6} more)" if len(uniq) > 6 else ""))
        if uniq else f"{len(fb.register)} registered figures; no untraced number")
    # 5 route
    if route_status is not None:
        st = {k: v for k, v in route_status.items() if k in family_routes}
        ok = [k for k, v in st.items() if v.startswith("ELIGIBLE")]
        no = [k for k, v in st.items() if v.startswith("NOT ELIGIBLE")]
        if ok:
            add("PASS", "Fund-raising route open", f"eligible: {', '.join(ok)}")
        elif st and len(no) == len(st):
            add("REVIEW" if route_note else "FAIL", "Fund-raising route open",
                f"not eligible: {', '.join(st)}" + (f" -- {route_note}" if route_note else ""))
        else:
            add("REVIEW", "Fund-raising route open", f"route screen needs data or confirmation: {st}")
    elif routes_path and os.path.exists(routes_path):
        rs = {r["route"]: r for r in json.load(open(routes_path, encoding="utf-8"))["routes"]}
        st = {rid: rs[rid]["status"] for rid in family_routes if rid in rs}
        ok = [k for k, v in st.items() if v.startswith("ELIGIBLE")]
        no = [k for k, v in st.items() if v.startswith("NOT ELIGIBLE")]
        if ok:
            add("PASS", "Fund-raising route open", f"eligible: {', '.join(ok)}")
        elif st and len(no) == len(st):
            add("FAIL", "Fund-raising route open", f"not eligible: {st}")
        else:
            add("REVIEW", "Fund-raising route open", f"route screen needs data or confirmation: {st or family_routes}")
    else:
        add("REVIEW", "Fund-raising route open", "route screen not run for this client (scripts/fundraise/routes.py)")
    # 6 facts
    if facts is not None:
        m, ne = facts.missing(), facts.no_evidence()
        add("REVIEW" if m else "PASS", "Deal facts complete", f"printed 'to be confirmed': {', '.join(m)}" if m else
            "every fact used is filled in")
        add("REVIEW" if ne else "PASS", "Deal facts evidenced", f"no evidence given: {', '.join(ne[:12])}"
            + (f" (+{len(ne) - 12} more)" if len(ne) > 12 else "") if ne else "every fact has a source")
    # forbidden text (anonymous documents)
    for f_ in forbid:
        if f_ and f_.lower() in text.lower():
            add("FAIL", "Anonymity", f"'{f_}' appears in an anonymous document")
    if forbid:
        if not any(c["check"] == "Anonymity" for c in checks):
            add("PASS", "Anonymity", "the company is not named")
    # 7 notice and stamps
    add("PASS" if "Important notice" in text else "FAIL", "Disclaimers", "important notice page present")
    add("PASS" if "Sign-off" in text else "FAIL", "Sign-off block", "firm and company sign-off present")
    add("PASS" if re.search(r"Prepared by: \w+ module", text) else "FAIL", "Attribution stamp",
        "'Prepared by: <Module> module' line present")
    return checks


def summary(checks):
    f = sum(c["result"] == "FAIL" for c in checks)
    r = sum(c["result"] == "REVIEW" for c in checks)
    return "FAIL" if f else ("PASS WITH REVIEW ITEMS" if r else "PASS"), f, r


def write_xlsx(path, title, checks):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "QA"
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=13, color="0B2E4F")
    res, f, r = summary(checks)
    ws["A2"] = f"Result: {res} ({f} FAIL, {r} REVIEW)"
    ws.append([])
    ws.append(["Check", "Result", "Detail", "Reviewer note"])
    for c in ws[4]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0B2E4F")
    fills = {"FAIL": "F8D7DA", "REVIEW": "FFF1D6", "PASS": "D9F2E3"}
    for c in checks:
        ws.append([c["check"], c["result"], c["detail"], ""])
        ws.cell(ws.max_row, 2).fill = PatternFill("solid", fgColor=fills.get(c["result"], "FFFFFF"))
        ws.cell(ws.max_row, 3).alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABCD", (30, 12, 100, 40)):
        ws.column_dimensions[col].width = w
    wb.save(path)
    return path
