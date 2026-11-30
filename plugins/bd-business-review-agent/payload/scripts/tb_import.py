#!/usr/bin/env python3
"""
Trial-balance import: Tally (XML or Excel export) and PDF trial balances -> the 01_GL_TrialBalance contract.

Most SME clients in Bangladesh keep their books in Tally (TallyPrime / Tally.ERP 9) or send a printed / PDF trial
balance. This reads what they actually have and produces rows in the Review's standard trial-balance columns, with
an Account Type for every ledger and the checks a reviewer needs before relying on it.

Formats read
  * Tally XML export of the Trial Balance (Display > Trial Balance > Export, format XML)
  * Tally Excel export (and any Excel trial balance with Particulars / Debit / Credit but no Account Type column)
  * PDF trial balance with a text layer (Tally print-to-PDF, or another accounting package)
  * a scanned PDF or an image (PNG / JPG / TIFF) of a trial balance, read by OCR (scripts/ocr.py, Tesseract). The OCR'd
    amounts are proved by debits = credits and the Grand Total; a check lists low-confidence figures to tick. Without
    Tesseract, or when OCR finds nothing, the scan is left for Claude to read visually (LOW confidence).

How Account Type is decided (config/tally-group-map.json, then keyword rules)
  1. a ledger's Tally group (the 28 reserved groups are mapped; firms add custom groups) -> HIGH
  2. Indirect Expenses are re-sorted by keyword (selling, R&D, finance cost, else G&A) -> MEDIUM
  3. no group (a non-Tally TB): keyword rules on the account name -> MEDIUM, or LOW when nothing matches
  4. the firm's corrections in <Input>/_tb_import.json "account_type_overrides" -> HIGH (firm-confirmed)

Balances are closing balances (year-to-date for income and expenses) at the report date.

Corrections / settings file (optional; underscore prefix so the intake ignores it as an input):
  <Input>/_tb_import.json  {"entity_code": "SAF", "period": "2026-06", "currency": "BDT", "closing_stock": 1250000,
                            "account_type_overrides": {"Carriage Outward": "OpEx-S&M"}}

    python scripts/tb_import.py <file> [--entity SAF] [--period 2026-06] [--closing-stock N] [--out <file.xlsx>]

Without --out it prints the summary and checks only. With --out it writes a standard-contract workbook
(00_Company_Config, 01_GL_TrialBalance, TB_Import_Checks) that the firm can review and correct.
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
import re
import sys
from collections import OrderedDict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAP_PATH = os.path.join(ROOT, "config", "tally-group-map.json")
SETTINGS_NAME = "_tb_import.json"
TB_COLUMNS = ["Entity Code", "Period", "Account Code", "Account Name", "Account Type", "Department", "Debit", "Credit",
              "Currency", "One-Time Item", "Notes", "Source Group", "Mapping Confidence"]
TOL = 0.5
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")   # scans / photos: read by OCR (scripts/ocr.py)
sys.path.insert(0, HERE)

# Keyword rules for ledgers without a Tally group (or in a group marked "refine"). First match wins, so the more
# specific phrases come first. Each: (type, confidence, [phrases]).
KEYWORD_RULES = [
    ("Asset", "MEDIUM", ["accumulated depreciation", "accumulated amortisation", "accumulated amortization",
                         "provision for doubtful", "allowance for doubtful"]),
    ("COGS", "MEDIUM", ["cost of sales", "cost of goods", "cogs", "opening stock", "purchase", "direct material",
                        "raw material consumed", "direct labour", "direct labor", "factory", "production",
                        "carriage inward", "freight inward", "import duty", "customs duty", "power and fuel (factory)"]),
    ("Other Income", "MEDIUM", ["interest income", "interest received", "interest on fdr", "dividend income",
                                "dividend received", "gain on", "rent received", "rental income", "commission received",
                                "discount received", "exchange gain", "miscellaneous income", "other income",
                                "scrap sales"]),
    ("Other Expense", "MEDIUM", ["interest", "bank charge", "bank commission", "finance cost", "financial expense",
                                 "loss on", "exchange loss", "income tax expense", "tax expense", "penalty", "fine"]),
    ("OpEx-S&M", "MEDIUM", ["advertis", "marketing", "promotion", "sales commission", "commission on sales",
                            "carriage outward", "freight outward", "delivery", "distribution", "showroom", "sample",
                            "discount allowed", "dealer", "trade fair", "branding"]),
    ("OpEx-R&D", "MEDIUM", ["research", "product development"]),
    ("Revenue", "MEDIUM", ["sales", "revenue", "turnover", "service income", "fees earned", "export proceeds",
                           "contract income"]),
    ("Equity", "MEDIUM", ["share capital", "paid up capital", "paid-up capital", "capital account", "retained earning",
                          "reserve", "profit & loss a/c", "profit and loss account", "drawings", "share premium"]),
    ("Liability", "MEDIUM", ["payable", "creditor", "loan", "overdraft", "borrowing", "accrued", "accrual",
                             "outstanding", "provision for", "vat", "tds", "vds", "tax deducted", "wppf",
                             "advance from customer", "advance received", "security deposit received", "unearned",
                             "deferred revenue"]),
    ("Asset", "MEDIUM", ["cash", "bank", "receivable", "debtor", "inventory", "stock", "prepaid", "advance", "deposit",
                         "fdr", "equipment", "machinery", "plant", "building", "land", "vehicle", "furniture",
                         "fixture", "computer", "investment", "fixed asset", "ait", "advance income tax", "work in progress",
                         "capital work"]),
    ("OpEx-G&A", "MEDIUM", ["salary", "salaries", "wages", "rent", "utilit", "electricity", "office", "audit fee",
                            "legal", "professional fee", "depreciation", "amortisation", "amortization", "repair",
                            "maintenance", "insurance", "telephone", "internet", "printing", "stationery", "travel",
                            "conveyance", "entertainment", "fuel", "license", "licence", "registration", "fees",
                            "honorarium", "bonus", "gratuity", "provident fund", "welfare", "expense", "expenses"]),
]
SECTION_HEADINGS = {  # bare headings in a non-Tally TB set the context for the rows under them
    "assets": "Asset", "current assets": "Asset", "non current assets": "Asset", "fixed assets": "Asset",
    "liabilities": "Liability", "current liabilities": "Liability", "non current liabilities": "Liability",
    "equity": "Equity", "capital": "Equity", "shareholders equity": "Equity",
    "income": "Revenue", "revenue": "Revenue", "sales": "Revenue", "other income": "Other Income",
    "cost of sales": "COGS", "cost of goods sold": "COGS", "expenses": "OpEx-G&A", "operating expenses": "OpEx-G&A",
    "administrative expenses": "OpEx-G&A", "selling and distribution expenses": "OpEx-S&M",
    "finance costs": "Other Expense", "financial expenses": "Other Expense",
}
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"], start=1)}


# ------------------------------------------------------------------------------------------------ helpers
def norm(s):
    s = str(s or "").lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def load_map(path=MAP_PATH):
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    groups = {}
    for name, g in m["groups"].items():
        g = dict(g, name=name)
        for a in [name] + g.get("aliases", []):
            groups[norm(a)] = g
    special = {}
    for name, g in m.get("special_rows", {}).items():
        for a in [name] + g.get("aliases", []):
            special[norm(a)] = dict(g, name=name)
    return {"groups": groups, "special": special, "memo": {norm(x) for x in m.get("memo_rows", [])},
            "total": {norm(x) for x in m.get("total_rows", [])}}


AMOUNT_RE = re.compile(r"^\(?-?(?:\d{1,3}(?:,\d{2,3})*|\d+)(?:\.\d+)?\)?$")


def parse_amount(v):
    """A cell or token -> float, or None. Reads lakh grouping (1,23,45,678.00), (brackets) as negative, '-' as nil."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    if s in ("", "-", "--", "–"):
        return None
    s = re.sub(r"(?i)^(tk|bdt|৳)\.?\s*", "", s)
    if not AMOUNT_RE.match(s):
        return None
    neg = s.startswith("(") or s.startswith("-")
    x = float(s.strip("()").replace(",", "").lstrip("-"))
    return -x if neg else x


def split_drcr(v):
    """'1,25,000.00 Dr' -> (125000.0, 'Dr'); plain amounts -> (x, None)."""
    if v is None or isinstance(v, (int, float)):
        return (float(v), None) if isinstance(v, (int, float)) else (None, None)
    m = re.match(r"^\s*(.*?)\s*(Dr|Cr)\.?\s*$", str(v), re.I)
    if m:
        a = parse_amount(m.group(1))
        return (a, m.group(2).capitalize()) if a is not None else (None, None)
    return parse_amount(v), None


def find_period(text):
    """'1-Jul-2025 to 30-Jun-2026' / 'as at 30 June 2026' / '30/06/2026' -> '2026-06' (the last date stated)."""
    t = str(text or "")
    found = []
    for d, mon, y in re.findall(r"(\d{1,2})[-\s/.]([A-Za-z]{3,9})[-\s/.,]*(\d{2,4})", t):
        mm = _MONTHS.get(mon[:3].lower())
        if mm:
            yy = int(y) + (2000 if len(y) == 2 else 0)
            found.append((yy, mm))
    for d, mm, y in re.findall(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", t):
        if 1 <= int(mm) <= 12:
            found.append((int(y), int(mm)))  # Bangladesh writes DD/MM/YYYY
    for mon, d, y in re.findall(r"([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})", t):
        mm = _MONTHS.get(mon[:3].lower())
        if mm:
            found.append((int(y), mm))
    if not found:
        return None
    y, m = found[-1]
    return f"{y:04d}-{m:02d}"


def entity_code_from(name):
    words = [w for w in re.findall(r"[A-Za-z]+", str(name or "")) if w.lower() not in
             ("ltd", "limited", "plc", "pvt", "private", "the", "and", "of", "co", "company", "bd", "bangladesh")]
    return "".join(w[0] for w in words[:4]).upper() or "ENT1"


# ------------------------------------------------------------------------------------------------ readers
# Each reader returns dict(rows=[{name, code, dr, cr, level}], preamble=str, source_format=str) or None.
def read_tally_xml(path):
    import xml.etree.ElementTree as ET
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"&#(?:[0-8]|1[124-9]|2\d|3[01]);", "", text)          # control characters Tally sometimes writes
    text = re.sub(r"<\?xml[^>]*\?>", "", text, count=1)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    rows, name = [], None
    for el in root.iter():
        if el.tag == "DSPACCNAME":
            name = (el.findtext("DSPDISPNAME") or "").strip()
        elif el.tag == "DSPACCINFO" and name is not None:
            def amt(tag):
                x = el.find(f".//{tag}")
                v = parse_amount(x.text) if x is not None and x.text else None
                return abs(v) if v else 0.0
            dr, cr = amt("DSPCLDRAMTA"), amt("DSPCLCRAMTA")
            rows.append({"name": name, "code": None, "dr": dr, "cr": cr, "level": None})
            name = None
    if not rows:
        return None
    return {"rows": rows, "preamble": "", "source_format": "Tally XML"}


def read_excel_tb(path, sheet=None, require_tally_shape=False):
    """An Excel trial balance laid out as Particulars | (Opening | Transactions |) Closing Debit | Credit, or with a
    single balance column carrying Dr / Cr. Returns None if the sheet is not shaped like that."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    sheets = [wb[sheet]] if sheet else wb.worksheets
    for ws in sheets:
        res = _excel_sheet(ws, require_tally_shape)
        if res:
            res["sheet"] = ws.title
            return res
    return None


def _excel_sheet(ws, require_tally_shape):
    grid = [[c for c in row] for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 5000))]
    if not grid:
        return None
    vals = [[c.value for c in row] for row in grid]
    name_col = hdr_row = None
    for i, r in enumerate(vals[:20]):
        for j, v in enumerate(r):
            if isinstance(v, str) and norm(v) in ("particulars", "account name", "ledger", "ledger name", "account",
                                                   "account head", "name of account", "head of account"):
                name_col, hdr_row = j, i
                break
        if name_col is not None:
            break
    if name_col is None:
        return None
    # header block = hdr_row and the row below (Tally puts Debit / Credit under a merged "Closing Balance")
    block = vals[hdr_row:hdr_row + 2]
    heads = {}
    for r in block:
        for j, v in enumerate(r):
            if isinstance(v, str) and v.strip():
                heads.setdefault(j, []).append(norm(v))
    if any("account type" in " ".join(h) for h in heads.values()):
        return None  # already in the contract shape: the normal loader handles it
    dr_cols = [j for j, h in heads.items() if any(x in ("debit", "dr", "debit amount", "debit tk", "debit bdt") for x in h)]
    cr_cols = [j for j, h in heads.items() if any(x in ("credit", "cr", "credit amount", "credit tk", "credit bdt") for x in h)]
    code_col = next((j for j, h in heads.items() if any(x in ("account code", "code", "gl code", "a c code", "ac code")
                                                         for x in h)), None)
    bal_col = None
    if dr_cols and cr_cols:
        closing = [j for j, h in heads.items() if any("closing" in x for x in h)]
        if closing:
            c0 = min(closing)
            dr_cols = [j for j in dr_cols if j >= c0] or dr_cols
            cr_cols = [j for j in cr_cols if j >= c0] or cr_cols
        dr_col, cr_col = max(dr_cols), max(cr_cols)
    else:
        bal_col = next((j for j, h in heads.items() if any(x in ("closing balance", "balance", "amount", "net balance")
                                                            for x in h)), None)
        if bal_col is None:
            return None
        dr_col = cr_col = None
    pre = " | ".join(str(c) for r in vals[:hdr_row] for c in r if c not in (None, ""))
    if require_tally_shape and "trial balance" not in pre.lower():
        return None
    first = hdr_row + (2 if any(isinstance(v, str) and norm(v) in ("debit", "credit", "dr", "cr")
                                for v in (vals[hdr_row + 1] if hdr_row + 1 < len(vals) else [])) else 1)
    rows = []
    for i in range(first, len(vals)):
        r = vals[i]
        nm = r[name_col] if name_col < len(r) else None
        if nm in (None, "") or not str(nm).strip():
            continue
        raw = str(nm)
        cell = grid[i][name_col]
        indent = int(getattr(cell.alignment, "indent", 0) or 0) if cell.alignment else 0
        lead = len(raw) - len(raw.lstrip(" "))
        if bal_col is not None:
            a, side = split_drcr(r[bal_col] if bal_col < len(r) else None)
            if a is None:
                dr = cr = None
            elif side == "Cr" or (side is None and a < 0):
                dr, cr = 0.0, abs(a)
            else:
                dr, cr = abs(a), 0.0
        else:
            dr = parse_amount(r[dr_col]) if dr_col < len(r) else None
            cr = parse_amount(r[cr_col]) if cr_col < len(r) else None
        code = r[code_col] if code_col is not None and code_col < len(r) else None
        rows.append({"name": raw.strip(), "code": str(code).strip() if code not in (None, "") else None,
                     "dr": abs(dr) if dr else (0.0 if cr is not None else None),
                     "cr": abs(cr) if cr else (0.0 if dr is not None else None),
                     "level": indent * 4 + lead, "bold": bool(cell.font and cell.font.b)})
    levels = {r["level"] for r in rows}
    if len(levels) <= 1:
        for r in rows:
            r["level"] = None  # no indentation information: fall back to the group map
    return {"rows": rows, "preamble": pre, "source_format": "Excel trial balance"}


def read_pdf_tb(path):
    """Text-layer PDF trial balance. Columns are located from the Debit / Credit header words; amounts are assigned to
    the nearest header by their right edge; indentation (x position of the name) gives the group / ledger level."""
    import ocr
    res = ocr.pdf_words(path, keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5)
    lines_all, words_total = [], 0
    for words in res["pages"]:
        words_total += len(words)
        lines = []
        for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
            if lines and abs(lines[-1]["top"] - w["top"]) <= 2.5:
                lines[-1]["words"].append(w)
            else:
                lines.append({"top": w["top"], "words": [w]})
        for ln in lines:
            ln["words"].sort(key=lambda w: w["x0"])
        lines_all.append(lines)
    if words_total == 0:
        return {"rows": [], "preamble": "", "source_format": "PDF (scanned, no text layer)", "scanned": True,
                "ocr_error": res["error"]}
    rows, pre, cols = [], [], None
    code_re = re.compile(r"^\d{3,}[\d\-./]*$")
    for lines in lines_all:
        page_cols = None
        for ln in lines:
            texts = [w["text"] for w in ln["words"]]
            low = [norm(t) for t in texts]
            if ("debit" in low or "dr" in low) and ("credit" in low or "cr" in low) and not any(
                    parse_amount(t) is not None for t in texts):
                drs = [w for w in ln["words"] if norm(w["text"]) in ("debit", "dr")]
                crs = [w for w in ln["words"] if norm(w["text"]) in ("credit", "cr")]
                page_cols = cols = {"dr": max(drs, key=lambda w: w["x1"]), "cr": max(crs, key=lambda w: w["x1"])}
                continue
            if page_cols is None and cols is None:
                pre.append(" ".join(texts))
                continue
            c = page_cols or cols
            amounts, name_words, side_next = [], [], {}
            for k, w in enumerate(ln["words"]):
                t = w["text"]
                if norm(t) in ("dr", "cr") and amounts and k == amounts[-1][2] + 1:
                    side_next[len(amounts) - 1] = t.capitalize()[:2]
                    continue
                a = parse_amount(t)
                if a is not None and w["x0"] > c["dr"]["x0"] - 120:
                    amounts.append((a, w, k))
                elif not amounts:
                    name_words.append(w)
            if not name_words:
                continue
            code = None
            if code_re.match(name_words[0]["text"]) and len(name_words) > 1:
                code = name_words[0]["text"]
                name_words = name_words[1:]
            name = " ".join(w["text"] for w in name_words).strip()
            if norm(name) in ("particulars", "account name", "page", "continued") or re.match(r"(?i)^page \d+", name):
                continue
            dr = cr = None
            for i, (a, w, _) in enumerate(amounts):
                side = side_next.get(i)
                if side is None:
                    ddr, dcr = abs(w["x1"] - c["dr"]["x1"]), abs(w["x1"] - c["cr"]["x1"])
                    side = "Dr" if ddr <= dcr else "Cr"
                    if a < 0:
                        side = "Cr" if side == "Dr" else "Dr"
                if side == "Dr":
                    dr = abs(a)
                else:
                    cr = abs(a)
            rows.append({"name": name, "code": code,
                         "dr": dr if dr is not None else (0.0 if cr is not None else None),
                         "cr": cr if cr is not None else (0.0 if dr is not None else None),
                         "level": round(name_words[0]["x0"] / 3) * 3,
                         "bold": "bold" in str(name_words[0].get("fontname", "")).lower()})
    if cols is None:
        return None
    out = {"rows": rows, "preamble": " | ".join(pre), "source_format": "PDF trial balance"}
    if res["ocr"]:
        # OCR positions jitter by a point or two: snap indentation levels that are within 4 pt to one level
        xs = sorted({r["level"] for r in rows if r["level"] is not None})
        snap, base_x = {}, None
        for x in xs:
            if base_x is None or x - base_x > 4:
                base_x = x
            snap[x] = base_x
        for r in rows:
            r["level"] = snap.get(r["level"], r["level"])
        out.update(source_format="Scanned trial balance (OCR)", ocr=res)
    return out


# ------------------------------------------------------------------------------------------------ structure
def build_tree(rows, gmap):
    """Nodes with parent / children. Uses indentation when the source has it; otherwise the Tally group map (reserved
    subgroups under their parent, everything else under the latest group), then splits out unknown sub-totals."""
    nodes = []
    for i, r in enumerate(rows):
        n = dict(r, idx=i, children=[], parent=None)
        key = norm(r["name"])
        n["group"] = gmap["groups"].get(key)
        n["special"] = gmap["special"].get(key)
        n["memo"] = key in gmap["memo"]
        n["total"] = key in gmap["total"] or key.startswith("grand total")
        nodes.append(n)
    # headings and repeated page titles carry no amounts: they set context in convert() but are never parents here
    body = [n for n in nodes if not n["total"] and not n["memo"] and (n["dr"] is not None or n["cr"] is not None)]
    if all(n["level"] is not None for n in body) and len({n["level"] for n in body}) > 1:
        stack = []
        for n in body:
            while stack and stack[-1]["level"] >= n["level"]:
                stack.pop()
            if stack:
                n["parent"] = stack[-1]
                stack[-1]["children"].append(n)
            stack.append(n)
        return nodes, "indentation"
    current = {}   # level-0 group, current subgroup
    for n in body:
        g = n["group"]
        if n["special"]:
            current = {}
            continue
        if g and g.get("level") == 0:
            current = {"top": n}
            continue
        if g and g.get("parent"):
            top = current.get("top")
            if top is not None and norm(top["name"]) == norm(g["parent"]):
                n["parent"] = top
                top["children"].append(n)
            current = {"top": current.get("top"), "sub": n}
            continue
        holder = current.get("sub") or current.get("top")
        if holder is not None:
            n["parent"] = holder
            holder["children"].append(n)
    _split_subtotals(body)
    return nodes, "group map"


def _net(n):
    return (n["dr"] or 0.0) - (n["cr"] or 0.0)


def _split_subtotals(body):
    """Without indentation a client's own subgroup looks like a ledger followed by its ledgers. When an unmapped row's
    balance equals the sum of the rows right after it (same parent), treat it as a subgroup of them."""
    for parent in [n for n in body if n["children"]]:
        kids = parent["children"]
        i = 0
        while i < len(kids):
            k = kids[i]
            if k["group"] is None and abs(_net(k)) > TOL:
                s, j = 0.0, i + 1
                while j < len(kids) and kids[j]["group"] is None:
                    s += _net(kids[j])
                    j += 1
                    if abs(s - _net(k)) <= TOL and j - i > 2:
                        sub = kids[i + 1:j]
                        for x in sub:
                            x["parent"] = k
                        k["children"] = sub
                        del kids[i + 1:j]
                        break
            i += 1


def classify_name(name, context=None):
    s = " " + norm(name) + " "
    for typ, conf, phrases in KEYWORD_RULES:
        for p in phrases:
            if " " + norm(p) in s:
                return typ, conf, f"keyword '{p}'"
    if context:
        return context, "MEDIUM", "section heading"
    return None, "LOW", "no group and no keyword match"


def refine(name, base):
    typ, conf, why = classify_name(name)
    if typ in ("OpEx-S&M", "OpEx-R&D", "Other Expense"):
        return typ, "MEDIUM", f"Indirect Expenses, {why}"
    return base, "MEDIUM", "Indirect Expenses, no selling / R&D / finance keyword: G&A"


def ancestors(n):
    out, p = [], n["parent"]
    while p is not None:
        out.append(p)
        p = p["parent"]
    return out


# ------------------------------------------------------------------------------------------------ convert
def convert(path, settings=None, gmap=None):
    """Read `path` and return a dict: rows (contract), checks, meta. None if the file is not a trial balance this
    module can read."""
    settings = dict(settings or {})
    gmap = gmap or load_map()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xml":
        src = read_tally_xml(path)
    elif ext == ".pdf" or ext in IMAGE_EXT:
        src = read_pdf_tb(path)
    elif ext in (".xlsx", ".xlsm"):
        src = read_excel_tb(path, require_tally_shape=settings.get("require_tally_shape", False))
    else:
        return None
    if src is None:
        return None
    if src.get("scanned"):
        return {"rows": [], "checks": [_chk("TB import: text layer", "FAIL", "Scanned PDF with no text layer and OCR "
                                            f"could not read it ({src.get('ocr_error') or 'no text found'}): Claude "
                                            "reads it visually (LOW confidence) or the client sends the Tally export")],
                "meta": {"source_format": src["source_format"], "scanned": True}}
    nodes, how = build_tree(src["rows"], gmap)
    pre = src.get("preamble", "")
    company = settings.get("entity_name") or (pre.split(" | ")[0].strip() if pre else "")
    period = settings.get("period") or find_period(pre)
    entity = settings.get("entity_code") or entity_code_from(company)
    ccy = settings.get("currency") or "BDT"
    overrides = {norm(k): v for k, v in (settings.get("account_type_overrides") or {}).items()}
    checks, out = [], []
    grand = next((n for n in nodes if n["total"] and norm(n["name"]).startswith("grand total")), None) or \
        next((n for n in reversed(nodes) if n["total"]), None)
    memo_stock = next((n for n in nodes if n["memo"]), None)
    sec_ctx = None
    root_net = {}   # net balance per top-level row: the report's Grand Total adds these, not the gross ledgers
    for n in nodes:
        if n["total"] or n["memo"]:
            continue
        has_amt = n["dr"] is not None or n["cr"] is not None
        if not has_amt:
            sec_ctx = SECTION_HEADINGS.get(norm(n["name"]), sec_ctx)
            continue
        if n["children"]:
            kid_sum = sum(_net(k) for k in n["children"])
            if abs(kid_sum - _net(n)) > TOL:
                checks.append(_chk(f"TB import: group '{n['name']}' = its ledgers", "REVIEW",
                                   f"group {_net(n):,.2f} vs ledgers {kid_sum:,.2f}: the ledgers are used"))
            continue
        if abs(_net(n)) <= 0.005 and not (n["dr"] or n["cr"]):
            continue
        path_groups = [a for a in ancestors(n) if a["group"]]
        grp = n["group"] or (path_groups[0]["group"] if path_groups else None)
        grp_path = " > ".join(a["name"] for a in reversed(ancestors(n)))
        if n["special"]:
            typ, conf, why = n["special"]["type"], n["special"].get("confidence", "HIGH"), n["special"].get("note", "")
        elif grp:
            typ, conf, why = grp["type"], grp.get("confidence", "HIGH"), f"Tally group {grp['name']}"
            if grp.get("note"):
                why += f": {grp['note']}"
            if grp.get("refine"):
                typ, conf, why = refine(n["name"], grp["type"])
        else:
            typ, conf, why = classify_name(n["name"], sec_ctx)
            if typ is None:
                typ = "OpEx-G&A" if _net(n) > 0 else "Other Income"
                why = f"no group or keyword: guessed {typ} from the {'debit' if _net(n) > 0 else 'credit'} balance"
        ov = overrides.get(norm(n["name"]))
        if ov:
            typ, conf, why = ov, "HIGH", "firm correction (_tb_import.json)"
        anc = ancestors(n)
        root = anc[-1]["idx"] if anc else n["idx"]
        root_net[root] = root_net.get(root, 0.0) + _net(n)
        out.append(_row(entity, period, n.get("code"), n["name"], typ, n["dr"] or 0.0, n["cr"] or 0.0, ccy,
                        f"Closing balance at {period or 'report date'} (year to date for income and expenses); {why}",
                        grp_path, conf))
    # closing stock: Tally's trial balance shows Opening Stock but not closing stock (it is a valuation, not a ledger)
    opening_stock = any(n["special"] and n["special"]["name"] == "Opening Stock" for n in nodes)
    cs = settings.get("closing_stock")
    cs_src = "_tb_import.json" if cs is not None else None
    if cs is None and memo_stock is not None and (memo_stock["dr"] or memo_stock["cr"]):
        cs, cs_src = (memo_stock["dr"] or memo_stock["cr"]), "the report's Closing Stock line"
    if cs is not None:
        cs = float(cs)
        note = f"Closing stock from {cs_src}; adjusts cost of sales"
        out.append(_row(entity, period, None, "Closing stock (inventory)", "Asset", cs, 0.0, ccy, note, "Closing stock",
                        "HIGH" if cs_src == "_tb_import.json" else "MEDIUM"))
        out.append(_row(entity, period, None, "Closing stock (cost of sales)", "COGS", 0.0, cs, ccy, note, "Closing stock",
                        "HIGH" if cs_src == "_tb_import.json" else "MEDIUM"))
        checks.append(_chk("TB import: closing stock", "PASS", f"{cs:,.2f} from {cs_src} (inventory and cost of sales)"))
    elif opening_stock:
        checks.append(_chk("TB import: closing stock", "FAIL",
                           "The TB has Opening Stock but no closing stock: cost of sales and inventory are wrong until "
                           "the client gives the closing stock value (Tally Stock Summary) -> closing_stock in "
                           "_tb_import.json"))
    tdr = sum(r["Debit"] for r in out)
    tcr = sum(r["Credit"] for r in out)
    checks.insert(0, _chk("TB import: debits = credits", "PASS" if abs(tdr - tcr) <= TOL else "FAIL",
                          f"debits {tdr:,.2f}, credits {tcr:,.2f}, difference {tdr - tcr:,.2f}"))
    if grand is not None and (grand["dr"] or grand["cr"]):
        # the closing-stock pair added above is not in the report's total; each top-level group is netted
        g_dr, g_cr = grand["dr"] or 0.0, grand["cr"] or 0.0
        sd = sum(v for v in root_net.values() if v > 0)
        sc = -sum(v for v in root_net.values() if v < 0)
        ok = abs(sd - g_dr) <= TOL and abs(sc - g_cr) <= TOL
        checks.insert(1, _chk("TB import: agrees to the report's Grand Total", "PASS" if ok else "FAIL",
                              f"imported, netted by top-level group: Dr {sd:,.2f} / Cr {sc:,.2f}; Grand Total Dr "
                              f"{g_dr:,.2f} / Cr {g_cr:,.2f}"
                              + ("" if ok else " -- a group may be counted twice or a page missed; export the TB "
                                 "ledger-wise (Tally: F12 / Ctrl+B 'Show ledgers', or Alt+F5 Detailed)")))
    else:
        checks.insert(1, _chk("TB import: agrees to the report's Grand Total", "REVIEW", "no Grand Total line found"))
    if src.get("ocr"):
        import ocr
        proved = checks[0]["result"] == "PASS" and checks[1]["result"] == "PASS"
        checks.insert(2, _chk("TB import: scanned TB read by OCR", "REVIEW" if proved else "FAIL",
                              ocr.ocr_note(src["ocr"]) + (
                                  ". Debits = credits and the Grand Total agree, so the amounts are proved in total; "
                                  "tick account names and any listed figure against the paper TB" if proved else
                                  ". The totals do not prove: compare the listed low-confidence figures with the paper "
                                  "TB and correct them, or get the Tally export")))
    checks.append(_chk("TB import: period", "PASS" if period else "FAIL",
                       f"{period} ({'_tb_import.json' if settings.get('period') else 'from the report heading'})"
                       if period else "no date in the heading: set period in _tb_import.json"))
    checks.append(_chk("TB import: entity code", "PASS" if settings.get("entity_code") else "REVIEW",
                       f"{entity}" + ("" if settings.get("entity_code") else f" (derived from '{company or 'no name'}'; "
                                                                             "set entity_code in _tb_import.json)")))
    by = {}
    for r in out:
        by.setdefault(r["Mapping Confidence"], []).append(r)
    for lvl, res in (("MEDIUM", "REVIEW"), ("LOW", "FAIL")):
        if by.get(lvl):
            checks.append(_chk(f"TB import: {lvl} account-type mappings", res,
                               f"{len(by[lvl])} ledger(s): " + "; ".join(f"{r['Account Name']} -> {r['Account Type']}"
                                                                         for r in by[lvl][:12])
                               + (" ..." if len(by[lvl]) > 12 else "")
                               + ". Confirm, or correct in _tb_import.json account_type_overrides"))
    meta = {"source_format": src["source_format"], "structure": how, "company": company, "entity_code": entity,
            "period": period, "currency": ccy, "ledgers": len(out), "sheet": src.get("sheet"),
            "preamble": pre}
    return {"rows": out, "checks": checks, "meta": meta}


def _row(entity, period, code, name, typ, dr, cr, ccy, notes, grp, conf):
    return OrderedDict([("Entity Code", entity), ("Period", period), ("Account Code", code), ("Account Name", name),
                        ("Account Type", typ), ("Department", None), ("Debit", round(dr, 2)), ("Credit", round(cr, 2)),
                        ("Currency", ccy), ("One-Time Item", None), ("Notes", notes), ("Source Group", grp or None),
                        ("Mapping Confidence", conf)])


def _chk(check, result, detail):
    return {"check": check, "scope": "trial-balance import", "result": result, "detail": detail}


def load_settings(path):
    """<Input>/_tb_import.json next to the file, if present."""
    p = os.path.join(os.path.dirname(os.path.abspath(path)), SETTINGS_NAME)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def sniff(path):
    """Cheap test used by the intake: is this file one tb_import should handle?"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xml":
        try:
            head = open(path, "rb").read(4000)
            head = head.decode("utf-16") if head[:2] in (b"\xff\xfe", b"\xfe\xff") else head.decode("utf-8", "replace")
            return "DSPACCNAME" in head or "ENVELOPE" in head.upper()
        except (OSError, UnicodeDecodeError):
            return False
    return ext == ".pdf"


# ------------------------------------------------------------------------------------------------ write
def write_workbook(res, out_path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    head = PatternFill("solid", fgColor="D9E1F2")
    m = res["meta"]

    def sheet(title, hdr, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(hdr)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), head
        for r in rows:
            ws.append(r)
        for i, h in enumerate(hdr, start=1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = max(12, min(60, len(str(h)) + 6))
        return ws

    sheet("00_Company_Config", ["Entity Code", "Entity Name", "Country", "Functional Currency", "Accounting Standard",
                                "Fiscal Year Start Month", "Ownership %", "Consolidation Method", "Reporting Currency"],
          [[m["entity_code"], m["company"], "BD", m["currency"], "IFRS", 7, 1.0, "Parent", m["currency"]]], first=True)
    ws = sheet("01_GL_TrialBalance", TB_COLUMNS, [list(r.values()) for r in res["rows"]])
    ws.column_dimensions["D"].width, ws.column_dimensions["K"].width, ws.column_dimensions["L"].width = 40, 70, 34
    for row in ws.iter_rows(min_row=2, min_col=7, max_col=8):
        for c in row:
            c.number_format = "#,##0.00"
    ws = sheet("TB_Import_Checks", ["Check", "Result", "Detail"], [[c["check"], c["result"], c["detail"]]
                                                                     for c in res["checks"]])
    ws.column_dimensions["A"].width, ws.column_dimensions["C"].width = 48, 110
    ws.append([])
    ws.append(["Source", m["source_format"], f"structure from {m['structure']}; {m['ledgers']} ledgers; "
                                             "Prepared by: Review module (trial-balance import)"])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    wb.save(out_path)
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--entity")
    ap.add_argument("--entity-name")
    ap.add_argument("--period", help="YYYY-MM (default: from the report heading)")
    ap.add_argument("--currency")
    ap.add_argument("--closing-stock", type=float)
    ap.add_argument("--settings", help=f"settings JSON (default: {SETTINGS_NAME} next to the file)")
    ap.add_argument("--out", help="write a standard-contract workbook here")
    a = ap.parse_args(argv)
    st = json.load(open(a.settings, encoding="utf-8")) if a.settings else load_settings(a.file)
    for k, v in (("entity_code", a.entity), ("entity_name", a.entity_name), ("period", a.period),
                 ("currency", a.currency), ("closing_stock", a.closing_stock)):
        if v is not None:
            st[k] = v
    res = convert(a.file, st)
    if res is None:
        print(f"[Review] {os.path.basename(a.file)} is not a trial balance tb_import can read "
              "(Tally XML / Excel / text PDF).")
        return 2
    m = res["meta"]
    print(f"[Review] {m['source_format']}: {m.get('company') or '(no company name)'} | entity {m.get('entity_code')} | "
          f"period {m.get('period')} | {len(res['rows'])} ledgers | structure from {m.get('structure', '-')}")
    for c in res["checks"]:
        print(f"[Review] {c['result']:4s} {c['check']}: {c['detail']}")
    if a.out:
        print("[Review] wrote", write_workbook(res, a.out))
    return 1 if any(c["result"] == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
