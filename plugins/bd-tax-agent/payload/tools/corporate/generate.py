"""Generate the RJSC documents, client emails and a deadline list from a filled corporate intake workbook.

Usage: python tools/corporate/generate.py input/<file>.xlsx [--out output/<name>] [--keep-notes]
(default output folder: output/<company>/<transaction_type>/)
- Picks the document set for the transaction type; drops blocks marked {"only": [...]} for other company types.
- Fills the data tables from the Directors, Shareholders and Transactions sheets.
- Drops preparer notes unless --keep-notes. Every document keeps the legal-review header.
- Writes deadlines.md (tools/calc_corporate_filings.py) and _missing_fields.md. A field left blank stays as
  {{field}} in the document and is listed - the generator never invents names, addresses, dates or share numbers.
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import copy
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import build_templates as bt  # noqa: E402
import intake  # noqa: E402
from calc_corporate_filings import (TRANSACTIONS, corpfile_deadlines, corpfile_fees,  # noqa: E402
                                    corpfile_label)
from corp_comm_specs import COMM_NOTE, COMM_TEMPLATES  # noqa: E402
from template_specs import TEMPLATES  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PH = re.compile(r"\{\{([a-z0-9_]+)\}\}")
DOC_SETS = {
    "incorporation_private": ["01", "02", "03", "17", "18", "21"],
    "incorporation_public": ["01", "02", "03", "17", "18", "21"],
    "incorporation_opc": ["01", "02", "03", "17", "18", "19", "21"],
    "allotment": ["04", "05", "06", "17", "18", "21"],
    "share_transfer": ["07", "08", "09", "17", "18", "21"],
    "director_appointment": ["02", "03"],
    "director_resignation": ["10", "03"],
    "special_resolution": ["11", "12"],
    "authorised_capital_increase": ["11", "13"],
    "registered_office_change": ["20"],
    "agm_annual": ["14", "15", "16", "18", "21"],
}
TYPE_TEXT = {"private": "private company limited by shares", "public": "public company limited by shares",
             "opc": "one person company"}
MONEY = {"auditor_fee", "transfer_price", "authorised_capital_old", "authorised_capital_new"}


def _money(s):
    try:
        return format(float(str(s).replace(",", "")), ",.0f")
    except ValueError:
        return s


def derive(values, calc, tables, tx):
    v = dict(values)
    ct = v.get("company_type") or {"incorporation_private": "private", "incorporation_public": "public",
                                   "incorporation_opc": "opc"}.get(tx, "")
    if ct not in TYPE_TEXT:
        raise ValueError("company_type must be private, public or opc")
    v["company_type"] = ct
    v.setdefault("company_type_text", TYPE_TEXT[ct])
    names = [d["Name"] for d in tables["directors"] if d.get("Name")]
    for i in (1, 2):
        v.setdefault("director_%d_name" % i, names[i - 1] if len(names) >= i else "")
    if names:
        v.setdefault("director_names", ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1])
    sh = [s["Name"] for s in tables["shareholders"] if s.get("Name")]
    for i in (1, 2):
        v.setdefault("shareholder_%d_name" % i, sh[i - 1] if len(sh) >= i else "")
    if ct == "opc" and sh:
        v.setdefault("sole_member_name", sh[0])
    if "incorporation_date_value" in calc and "incorporation_date" not in v:
        v["incorporation_date"] = intake._fmt(calc["incorporation_date_value"])
    if "transfer_price_value" in calc:
        v.setdefault("transfer_price", str(calc["transfer_price_value"]))
    for k in MONEY:
        if k in v:
            v[k] = _money(v[k])
    holder = v.get("transferee_name") if tx == "share_transfer" else v.get("allottee_name")
    if holder:
        v.setdefault("holder_name", holder)
    v.setdefault("transaction_label", corpfile_label(tx))
    return v


def adapt(t, ct, values, keep_notes, missing):
    t = copy.deepcopy(t)
    blocks = []

    def fill(s):
        def sub(m):
            k = m.group(1)
            if values.get(k):
                return values[k]
            missing.setdefault(k, set()).add(t["id"])
            return m.group(0)
        return PH.sub(sub, s)

    for b in t["blocks"]:
        b = list(b)
        if b and isinstance(b[-1], dict):
            if ct not in b[-1].get("only", [ct]):
                continue
            b = b[:-1]
        if b[0] == "note" and not keep_notes:
            continue
        if b[0] == "sig":
            keep = []
            for s in b[1]:
                m = PH.fullmatch(s.strip())
                if m and m.group(1) in values and values[m.group(1)] == "":
                    continue  # e.g. second director line when there is one director
                keep.append(fill(s))
            b[1] = keep
        elif b[0] == "email":
            b[1], b[2], b[3] = fill(b[1]), fill(b[2]), [fill(x) for x in b[3]]
        elif b[0] in ("check", "qa"):
            b[1] = [fill(x) for x in b[1]]
        elif b[0] in ("h", "p", "res", "note"):
            b[1] = fill(b[1])
        blocks.append(tuple(b))
    t["blocks"] = blocks
    return t


def deadlines_md(tx, ct, values, calc):
    lines = ["# RJSC deadlines and fees - %s (%s)" % (values.get("company_name", ""), corpfile_label(tx)), "",
             "Computed by tools/calc_corporate_filings.py (Companies Act 1994 periods [V]; RJSC fee pages 26 Jul 2023 "
             "[V-office]). [verify] = not confirmed. Check the RJSC fee calculator on the day of filing.", "",
             "| Filing | Form | Section | Due |", "|---|---|---|---|"]
    rows = []
    ev = calc.get("event_date")
    if ev is None:
        lines.append("| Enter event_date in the workbook to compute the deadlines | - | - | - |")
    else:
        rows = corpfile_deadlines(tx, ev, incorporation_date=calc.get("incorporation_date_value"),
                                  financial_year_end=calc.get("financial_year_end_date"))
        for r in rows:
            lines.append("| %s | %s | %s | %s |" % (r["filing"], r["form"], r["section"], r["due"] or "[verify] " + r["source"]))
    fees = corpfile_fees(tx, ct, authorised_capital=calc.get("authorised_capital_value"),
                         transfer_price=calc.get("transfer_price_value"))
    lines += ["", "| Fee or duty | BDT |", "|---|---|"]
    for label, amt in fees["items"]:
        lines.append("| %s | %s |" % (label, format(amt, ",.2f") if amt is not None else "[verify]"))
    lines.append("| **Total (known items)** | **%s** |" % format(fees["total"], ",.2f"))
    lines += [""] + ["- " + n for n in fees["notes"]]
    return "\n".join(lines) + "\n", rows, fees


def generate(xlsx, out=None, keep_notes=False):
    values, calc, tables = intake.read_workbook(xlsx)
    tx = values.get("transaction_type")
    if tx not in DOC_SETS:
        raise ValueError("Fields sheet needs a valid transaction_type: one of %s" % ", ".join(sorted(TRANSACTIONS)))
    values = derive(values, calc, tables, tx)
    ct = values["company_type"]
    md, rows, fees = deadlines_md(tx, ct, values, calc)
    if rows:
        values.setdefault("follow_up_deadlines", "; ".join("%s (%s) by %s" % (r["form"], r["section"], r["due"])
                                                           for r in rows if r["due"]))
    if "transfer_price_value" in calc:
        for label, amt in fees["items"]:
            if label.startswith("Stamp duty on the transfer") and amt is not None:
                values.setdefault("stamp_duty_amount", format(amt, ",.0f"))
    name = re.sub(r"[^A-Za-z0-9]+", "_", values.get("company_name", "company")).strip("_") or "company"
    out = out or os.path.join(ROOT, "output", name, tx)  # one folder per transaction, so deadlines and missing fields are not overwritten
    os.makedirs(out, exist_ok=True)
    missing, written = {}, []
    ids = DOC_SETS[tx]
    for t in TEMPLATES:
        if t["id"][:2] in ids:
            fn = os.path.join(out, t["id"] + ".docx")
            bt.build_doc(adapt(t, ct, values, keep_notes, missing), fn, tables)
            written.append(fn)
    for t in COMM_TEMPLATES:
        tt = dict(t)
        tt.setdefault("header", COMM_NOTE)
        tt.setdefault("note_when", "sending")
        fn = os.path.join(out, "comm_" + t["id"] + ".docx")
        bt.build_doc(adapt(tt, ct, values, keep_notes, missing), fn, tables)
        written.append(fn)
    with open(os.path.join(out, "deadlines.md"), "w", encoding="utf-8") as f:
        f.write(md)
    miss = ["# Fields still to fill", "", "Fill them in the workbook and rerun, or complete the documents by hand. "
            "Do not guess names, addresses, dates or share numbers.", ""]
    miss += ["- `%s` - used in %s" % (k, ", ".join(sorted(v))) for k, v in sorted(missing.items())]
    empty = [s for s in ("directors", "shareholders", "transactions") if not tables[s]]
    if empty:
        miss += ["", "Empty sheets (their tables are left blank): " + ", ".join(empty)]
    with open(os.path.join(out, "_missing_fields.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(miss) + "\n")
    return {"out": out, "written": written, "missing": sorted(missing)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--out")
    ap.add_argument("--keep-notes", action="store_true")
    a = ap.parse_args()
    r = generate(a.xlsx, a.out, a.keep_notes)
    print("%d documents written to %s; %d fields missing (see _missing_fields.md)" % (len(r["written"]), r["out"], len(r["missing"])))
