"""Treasury module: read a bank statement (Excel, CSV, text-layer PDF, or a scan / photo via OCR) into transactions.

Bangladeshi bank exports differ in wording but share one shape: a heading block (bank, branch, account number,
period), then rows of Date | Particulars (Narration / Description) | Cheque or reference | Withdrawal (Debit) |
Deposit (Credit) | Balance. Some use a single Amount column with Dr / Cr. This reader finds the header row by those
words, reads dates as DD/MM/YYYY or DD-MMM-YYYY (the Bangladesh convention), and checks the running balance on every
row, so a missing page or a mis-read amount shows up as a balance break instead of a wrong cash figure.

    read_statement(path) -> {"rows": [...], "account_hint": "1234", "opening": x, "closing": y, "start", "end",
                             "checks": [...], "source_format": ...}  or None if the file is not a statement.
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

import csv
import datetime as dt
import os
import re
import sys

TOL = 0.5
H_DATE = ("date", "txn date", "transaction date", "trans date", "posting date", "value date", "tran date")
H_DESC = ("particulars", "description", "narration", "details", "transaction details", "remarks", "transaction particulars")
H_REF = ("cheque no", "chq no", "cheque", "chq", "ref", "reference", "ref no", "instrument no", "cheque/ref")
H_DR = ("withdrawal", "withdrawals", "debit", "dr", "debit amount", "withdrawal amount", "debit (bdt)", "withdrawal (bdt)")
H_CR = ("deposit", "deposits", "credit", "cr", "credit amount", "deposit amount", "credit (bdt)", "deposit (bdt)")
H_BAL = ("balance", "running balance", "closing balance", "available balance", "balance (bdt)")
H_AMT = ("amount", "transaction amount")
AMOUNT_HEADS = ("withdrawal", "debit", "deposit", "credit", "balance", "amount")
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def norm(s):
    return re.sub(r"[^a-z0-9/()]+", " ", str(s or "").lower()).strip()


def amount(v):
    """Cell -> (value, 'Dr'|'Cr'|None). Reads 1,23,456.00, (1,234), 1,234.00 Dr."""
    if v is None:
        return None, None
    if isinstance(v, (int, float)):
        return float(v), None
    s = str(v).strip().replace(" ", "")
    side = None
    m = re.match(r"^(.*?)\s*(Dr|Cr)\.?$", s, re.I)
    if m:
        s, side = m.group(1).strip(), m.group(2).capitalize()
    s = re.sub(r"(?i)^(tk|bdt|usd)\.?\s*", "", s)
    if s in ("", "-", "--"):
        return None, side
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    s = s.strip("()").lstrip("-").replace(",", "")
    try:
        x = float(s)
    except ValueError:
        return None, None
    return (-x if neg else x), side


def to_date(v):
    """Statement date -> date. Bangladesh banks print DD/MM/YYYY, DD-MM-YY or DD-MMM-YYYY; never MM/DD."""
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v or "").strip()
    m = re.match(r"^(\d{1,2})[-/. ]([A-Za-z]{3})[A-Za-z]*[-/. ,]+(\d{2,4})", s)
    if m and m.group(2).lower()[:3] in MON:
        y = int(m.group(3))
        return dt.date(y + 2000 if y < 100 else y, MON[m.group(2).lower()[:3]], int(m.group(1)))
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", s)
    if m:
        y = int(m.group(3))
        try:
            return dt.date(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def _find(heads, names):
    for j, h in heads.items():
        if h in names:
            return j
    return None


def _from_grid(grid, source_format):
    """grid: list of row lists (values). Locate the header, read rows, check balances."""
    hdr = None
    for i, r in enumerate(grid[:40]):
        cells = {j: norm(v) for j, v in enumerate(r) if v not in (None, "")}
        if _find(cells, H_DATE) is not None and _find(cells, H_DESC) is not None and (
                _find(cells, H_BAL) is not None or _find(cells, H_DR) is not None):
            hdr, heads = i, cells
            break
    if hdr is None:
        return None
    cd, cdesc, cref = _find(heads, H_DATE), _find(heads, H_DESC), _find(heads, H_REF)
    cdr, ccr, cbal, camt = _find(heads, H_DR), _find(heads, H_CR), _find(heads, H_BAL), _find(heads, H_AMT)
    pre = " | ".join(str(v) for r in grid[:hdr] for v in r if v not in (None, ""))
    rows, opening = [], None
    for r in grid[hdr + 1:]:
        g = lambda j: r[j] if j is not None and j < len(r) else None  # noqa: E731
        desc = str(g(cdesc) or "").strip()
        d = to_date(g(cd))
        bal = amount(g(cbal))[0] if cbal is not None else None
        if d is None:
            if re.search(r"(?i)opening|balance b/f|brought forward|balance forward", desc + " " + str(g(cd) or "")):
                opening = bal if bal is not None else opening
            continue
        if re.search(r"(?i)^(opening balance|balance b/?f|brought forward|balance forward)", desc):
            opening = bal
            continue
        if re.search(r"(?i)^(closing balance|total|balance c/?f|carried forward)", desc):
            continue
        dr = amount(g(cdr))[0] if cdr is not None else None
        cr = amount(g(ccr))[0] if ccr is not None else None
        if camt is not None and dr is None and cr is None:
            a, side = amount(g(camt))
            if a is not None:
                if side == "Dr" or (side is None and a < 0):
                    dr = abs(a)
                else:
                    cr = abs(a)
        dr, cr = abs(dr or 0.0), abs(cr or 0.0)
        if not dr and not cr and bal is None:
            continue
        rows.append({"date": d, "description": desc, "ref": str(g(cref) or "").strip() or None, "debit": dr,
                     "credit": cr, "balance": bal})
    if not rows:
        return None
    checks = []
    if opening is None and rows[0]["balance"] is not None:
        opening = rows[0]["balance"] - rows[0]["credit"] + rows[0]["debit"]
        checks.append(("REVIEW", "No opening balance line: derived from the first row"))
    breaks = []
    run = opening
    for k, r in enumerate(rows):
        run = (run or 0.0) + r["credit"] - r["debit"]
        if r["balance"] is not None:
            if abs(run - r["balance"]) > TOL:
                breaks.append(f"{r['date']:%d %b %Y} '{r['description'][:30]}': expected {run:,.2f}, statement {r['balance']:,.2f}")
                run = r["balance"]   # resynchronise so one break is reported once
    order = all(rows[k]["date"] >= rows[k - 1]["date"] for k in range(1, len(rows)))
    checks.append(("PASS" if not breaks else "FAIL",
                   "Running balance agrees on every row" if not breaks else
                   f"{len(breaks)} balance break(s): " + "; ".join(breaks[:3]) + " -- a missing row or page, or a mis-read amount"))
    checks.append(("PASS" if order else "REVIEW", "Dates in order" if order else "Dates out of order (check DD/MM reading)"))
    closing = rows[-1]["balance"] if rows[-1]["balance"] is not None else run
    # statement period from the heading ("Statement Period: 23/11/2026 to 20/12/2026", "From 01-Nov-2026 To ...")
    p_start, p_end = rows[0]["date"], rows[-1]["date"]
    m = re.search(r"(?i)(?:period|from)\D{0,15}?(\d{1,2}[-/. ][\w]{2,9}[-/. ,]+\d{2,4})\s*(?:to|-|–)\s*"
                  r"(\d{1,2}[-/. ][\w]{2,9}[-/. ,]+\d{2,4})", pre)
    if m and to_date(m.group(1)) and to_date(m.group(2)):
        p_start, p_end = min(p_start, to_date(m.group(1))), max(p_end, to_date(m.group(2)))
    acct = None
    m = re.search(r"(?i)(?:a/?c|account)\s*(?:no\.?|number|#)?\s*[:.]?\s*([0-9][0-9 \-]{5,})", pre)
    if m:
        acct = re.sub(r"\D", "", m.group(1))[-4:]
    ccy = "USD" if re.search(r"\bUSD\b", pre) else ("EUR" if re.search(r"\bEUR\b", pre) else
                                                    ("GBP" if re.search(r"\bGBP\b", pre) else "BDT"))
    return {"rows": rows, "opening": opening, "closing": closing, "start": p_start, "end": p_end,
            "account_hint": acct, "currency_hint": ccy, "preamble": pre, "source_format": source_format,
            "checks": checks}


def read_statement(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        try:
            for ws in wb.worksheets:
                res = _from_grid([list(r) for r in ws.iter_rows(values_only=True)], "Excel statement")
                if res:
                    return res
        finally:
            wb.close()
        return None
    if ext == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            return _from_grid([r for r in csv.reader(f)], "CSV statement")
    if ext == ".pdf" or ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        return _from_pdf(path)   # a scan or a photo is read by OCR (scripts/ocr.py)
    return None


def _from_pdf(path):
    """Text-layer PDF, or a scan / image via OCR: rebuild a grid by assigning each word to the header column whose span covers it."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import ocr
    res = ocr.pdf_words(path, x_tolerance=1.5, keep_blank_chars=False)
    grid_all = []
    cols = None
    for words in res["pages"]:
        if not words:
            continue
        lines = []
        for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
            if lines and abs(lines[-1][0] - w["top"]) <= 2.5:
                lines[-1][1].append(w)
            else:
                lines.append([w["top"], [w]])
        for _, ws in lines:
            ws.sort(key=lambda w: w["x0"])
            text = " ".join(w["text"] for w in ws)
            low = norm(text)
            if cols is None or ("balance" in low and ("date" in low.split() or low.startswith("date"))):
                if "balance" in low and "date" in low:
                    # header: column anchors from header words (multi-word headers keep the first word's x0)
                    anchors = []
                    for w in ws:
                        t = norm(w["text"])
                        if t in ("date", "particulars", "description", "narration", "details", "cheque", "chq",
                                 "ref", "reference", "withdrawal", "debit", "deposit", "credit", "balance"):
                            anchors.append((w["x0"], w["x1"], w["text"]))
                    cols = sorted(anchors)
                    grid_all.append([a[2] for a in cols])
                    continue
                if cols is None:
                    grid_all.append([text])
                    continue
            # data line: text columns by left edge, number columns by right edge. A number counts as an amount only
            # inside the amount columns' area, so '9.1' in 'MUSHAK 9.1' stays in the narration.
            row = [None] * len(cols)
            num_x0 = min([c[0] for c in cols if norm(c[2]) in AMOUNT_HEADS] or [0])
            for w in ws:
                is_num = amount(w["text"])[0] is not None and re.search(r"\d", w["text"]) and w["x1"] > num_x0
                if is_num and ("," in w["text"] or "." in w["text"]):
                    j = min(range(len(cols)), key=lambda k: abs(cols[k][1] - w["x1"]))
                else:
                    j = max([k for k in range(len(cols)) if cols[k][0] <= w["x0"] + 2] or [0])
                row[j] = w["text"] if row[j] is None else f"{row[j]} {w['text']}"
            grid_all.append(row)
    if not grid_all:
        return None
    out = _from_grid(grid_all, "Scanned statement (OCR)" if res["ocr"] else "PDF statement")
    if out and res["ocr"]:
        bal_ok = any(lvl == "PASS" and m.startswith("Running balance") for lvl, m in out["checks"])
        out["checks"].insert(0, ("REVIEW" if bal_ok else "FAIL", "OCR: " + ocr.ocr_note(res) + (
            " -- the running balance agrees on every row, so the amounts are proved; tick dates and narrations"
            if bal_ok else " -- the running balance does not prove: compare the listed figures with the statement, "
                           "or get the bank's Excel / CSV export")))
        out["ocr"] = {"conf": res["conf"], "low": len(res["low"])}
    return out
