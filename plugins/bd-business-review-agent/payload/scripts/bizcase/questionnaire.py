"""Business case interview questionnaire (Plan module, bizcase tool).

    python scripts/bizcase/questionnaire.py make <out.xlsx> --type expansion|diversification|market_entry|bmre
        [--company "<name>"] [--project "<project>"]
    python scripts/bizcase/questionnaire.py read <filled.xlsx> <engagement root>
        -> <engagement>/_work/business_case_interview.json (what the agent drafts from)

The firm sends the workbook to the client. Each question says why it is asked; the client answers, names the evidence
it can attach, and the agent drafts the narrative from the answers plus cited market research.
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
import json
import os
import sys

import openpyxl
from openpyxl.styles import Alignment

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "model5y"))
sys.path.insert(0, HERE)
import narrative  # noqa: E402
from xl import FILL_INPUT, F_INPUT, MUTED, NAVY, font, header_band, setup_sheet  # noqa: E402

TITLES = {s["id"]: s["title"] for s in narrative.frames()["sections"]}


def questions(ctype):
    fr = narrative.frames()
    qs = list(fr["interview"]) + list(fr["type_questions"].get(ctype, []))
    order = [s["id"] for s in fr["sections"]]
    return sorted(qs, key=lambda q: order.index(q["section"]))


def make(path, ctype, company="", project=""):
    fr = narrative.frames()
    t = fr["types"][ctype]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Interview"
    setup_sheet(ws, f"Business case interview: {t['label']}", f"{company} {('- ' + project) if project else ''}. "
                "Answer in your own words; name any document you can attach as evidence.", company or "",
                widths={"A": 2, "B": 24, "C": 5, "D": 62, "E": 34, "F": 60, "G": 34, "H": 11})
    ws["B4"] = f"The question this business case must answer: {t['core_question']}"
    ws["B4"].font = font(NAVY, bold=True)
    header_band(ws, 6, ["Topic", "#", "Question", "Why we ask", "Your answer", "Evidence you can attach", "Confirmed"])
    r = 7
    for i, q in enumerate(questions(ctype), start=1):
        ws.cell(r, 2, TITLES[q["section"]]).font = font(size=9)
        ws.cell(r, 3, i).font = font(size=9)
        ws.cell(r, 4, q["q"]).font = font()
        ws.cell(r, 5, q["why"]).font = font(MUTED, size=9, italic=True)
        for col in (6, 7, 8):
            c = ws.cell(r, col)
            c.fill, c.font = FILL_INPUT, font(F_INPUT)
        for col in range(2, 9):
            ws.cell(r, col).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 1, q["section"]).font = font(MUTED, size=6)
        ws.row_dimensions[r].height = 48
        r += 1
    ws.column_dimensions["A"].hidden = True
    ws.freeze_panes = "D7"
    ev = wb.create_sheet("What we must prove")
    setup_sheet(ev, "What this business case must prove", "Banks and investors look for evidence on each point; list "
                "what you have.", company or "", widths={"A": 2, "B": 80, "C": 60})
    header_band(ev, 5, ["Point", "Evidence available (document, data, contract)"])
    for i, p in enumerate(t["must_prove"]):
        ev.cell(6 + i, 2, p).font = font()
        c = ev.cell(6 + i, 3)
        c.fill, c.font = FILL_INPUT, font(F_INPUT)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path


def read(path, root):
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Interview"]
    rows = []
    for row in ws.iter_rows(min_row=7, values_only=True):
        if not row[3]:
            continue
        rows.append({"section": row[0], "q": row[3], "answer": row[5], "evidence": row[6],
                     "confirmed": str(row[7] or "").lower().startswith("y")})
    title = str(ws["B2"].value or "")
    ctype = next((k for k, v in narrative.frames()["types"].items() if v["label"] in title), None)
    mp = [{"point": r[1], "evidence": r[2]} for r in wb["What we must prove"].iter_rows(min_row=6, values_only=True) if r[1]]
    out = {"module": "Plan", "source": os.path.abspath(path), "case_type": ctype, "answers": rows, "must_prove": mp,
           "unanswered": [r["q"] for r in rows if not r["answer"]]}
    os.makedirs(os.path.join(root, "_work"), exist_ok=True)
    p = os.path.join(root, "_work", "business_case_interview.json")
    json.dump(out, open(p, "w", encoding="utf-8"), indent=1, default=str)
    return p, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["make", "read"])
    ap.add_argument("path")
    ap.add_argument("root", nargs="?")
    ap.add_argument("--type", default="expansion", choices=list(narrative.frames()["types"]))
    ap.add_argument("--company", default="")
    ap.add_argument("--project", default="")
    a = ap.parse_args(argv)
    if a.cmd == "make":
        print("[Plan] Interview questionnaire:", make(a.path, a.type, a.company, a.project))
    else:
        p, out = read(a.path, a.root)
        print(f"[Plan] Interview read: {len(out['answers'])} questions, {len(out['unanswered'])} unanswered -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
