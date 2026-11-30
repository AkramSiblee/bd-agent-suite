#!/usr/bin/env python3
"""
OCR for scanned trial balances and bank statements (Tesseract).

Clients often send a scanned or photographed trial balance or bank statement: a PDF with no text layer, or an image.
This module gives the readers (tb_import.py, treasury/statements.py) the same word list a text-layer PDF gives
(text, x0, x1, top, bottom in PDF points), so they parse a scan exactly as they parse a text PDF. The figures are
then proved by the controls the readers already run: debits = credits and agreement to the Grand Total for a trial
balance, the running balance on every row for a bank statement. OCR output is never relied on without those checks.

    words = pdf_words(path)     # {"pages": [[word, ...], ...], "ocr": bool, "conf": mean %, "low": [...], "error": str}

Tesseract (free, open source) must be installed once on the firm's PC:
    winget install --id UB-Mannheim.TesseractOCR -e
or the installer from https://github.com/UB-Mannheim/tesseract/wiki. If it is somewhere unusual, set the environment
variable BR_TESSERACT to the full path of tesseract.exe. Python packages: pytesseract, pypdfium2, Pillow.

    python scripts/ocr.py <file.pdf|.png|.jpg>     # prints the OCR'd lines and the confidence, for a quick look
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

import os
import re
import shutil
import statistics
import sys

DPI = 300
LOW_CONF = 80          # a word below this confidence is listed for the reviewer to tick
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")
_NUMERIC_LOOKALIKE = re.compile(r"^[\(\-]?[\dOoIl|,.]+[\)]?(Dr|Cr)?\.?$")
INSTALL_HINT = ("install Tesseract OCR once on this PC (winget install --id UB-Mannheim.TesseractOCR -e) or set "
                "BR_TESSERACT to tesseract.exe; otherwise ask the client for the Excel / Tally export")


def find_tesseract():
    """Path to tesseract.exe, or None."""
    cands = [os.environ.get("BR_TESSERACT"), shutil.which("tesseract"),
             r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
             "/usr/bin/tesseract", "/usr/local/bin/tesseract", "/opt/homebrew/bin/tesseract"]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def available():
    if not find_tesseract():
        return False
    try:
        import pytesseract  # noqa: F401
        import pypdfium2  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    return True


_LOOK = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "|": "1"})


def fix_numeric(t):
    """Undo the usual OCR slips inside an amount: O->0, l/I/| ->1, and a speck read as a trailing '.' or ','.
    Only tokens with at least one real digit that are digits once mapped are touched, so 'Oil' or 'Loan' stay."""
    t = re.sub(r"(?<=\d)[.,;:'`]+$", "", t)
    if not _NUMERIC_LOOKALIKE.match(t) or not re.search(r"\d", t):
        return t
    body, suf = (t[:-2], t[-2:]) if t[-2:] in ("Dr", "Cr") else (t, "")
    mapped = body.translate(_LOOK)
    if sum(ch.isdigit() for ch in mapped) < max(1, len(mapped) // 2):
        return t
    return mapped + suf


def deskew(g):
    """Straighten a slightly tilted scan (up to 3 degrees): the angle whose row profile is sharpest wins. Column
    and indentation positions depend on it -- a 0.4 degree tilt moves the x position by about 6 pt down an A4 page."""
    import numpy as np
    from PIL import Image
    small = g.copy()
    small.thumbnail((1000, 1400))
    a = (np.asarray(small) < 140).astype(np.uint8) * 255
    probe = Image.fromarray(a)
    best, best_score = 0.0, -1.0
    for ang in [x / 10 for x in range(-30, 31)]:
        prof = np.asarray(probe.rotate(ang, resample=Image.NEAREST, fillcolor=0)).sum(axis=1).astype(float)
        score = float(np.square(np.diff(prof)).sum())
        if score > best_score:
            best, best_score = ang, score
    return g.rotate(best, resample=Image.BICUBIC, fillcolor=255) if abs(best) >= 0.1 else g


def _ocr_image(img, scale):
    """PIL image -> words in PDF points. Words on one Tesseract line share that line's top, so the readers' line
    grouping (a 2.5 pt tolerance) keeps a row together even when a scan is slightly tilted."""
    import pytesseract
    from PIL import ImageOps
    pytesseract.pytesseract.tesseract_cmd = find_tesseract()
    g = ImageOps.autocontrast(img.convert("L"))
    try:
        osd = pytesseract.image_to_osd(g, output_type=pytesseract.Output.DICT)
        if osd.get("rotate") in (90, 180, 270) and float(osd.get("orientation_conf", 0)) > 2:
            g = g.rotate(-osd["rotate"], expand=True)
    except Exception:  # noqa: BLE001 -- too little text for orientation detection: read as is
        pass
    g = deskew(g)
    d = pytesseract.image_to_data(g, config="--psm 6 -c preserve_interword_spaces=1",
                                  output_type=pytesseract.Output.DICT)
    lines = {}
    for k, t in enumerate(d["text"]):
        t = str(t).strip()
        if not t or (not re.search(r"[A-Za-z0-9&%/()\-]", t)):   # blanks and specks read as punctuation
            continue
        key = (d["block_num"][k], d["par_num"][k], d["line_num"][k])
        lines.setdefault(key, []).append(k)
    words = []
    for key, ks in lines.items():
        top = min(d["top"][k] for k in ks) / scale
        bottom = max(d["top"][k] + d["height"][k] for k in ks) / scale
        for k in ks:
            words.append({"text": fix_numeric(str(d["text"][k]).strip()), "x0": d["left"][k] / scale,
                          "x1": (d["left"][k] + d["width"][k]) / scale, "top": top, "bottom": bottom,
                          "conf": float(d["conf"][k]), "fontname": ""})
    return words


def pdf_words(path, **extract_kw):
    """Words per page from the text layer; when there is none (a scan) or the file is an image, from OCR."""
    ext = os.path.splitext(path)[1].lower()
    pages = []
    if ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_words(**extract_kw))
        if sum(len(p) for p in pages):
            return {"pages": pages, "ocr": False, "conf": None, "low": [], "error": None}
    elif ext not in IMAGE_EXT:
        return {"pages": [], "ocr": False, "conf": None, "low": [], "error": "not a PDF or image"}
    if not available():
        return {"pages": [], "ocr": False, "conf": None, "low": [], "error": "no text layer and OCR is not available: "
                + INSTALL_HINT}
    scale = DPI / 72.0
    pages = []
    if ext == ".pdf":
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(path)
        try:
            for i in range(len(doc)):
                pages.append(_ocr_image(doc[i].render(scale=scale).to_pil(), scale))
        finally:
            doc.close()
    else:
        from PIL import Image
        img = Image.open(path)
        dpi = (img.info.get("dpi") or (DPI, DPI))[0] or DPI
        pages.append(_ocr_image(img, float(dpi) / 72.0))
    confs = [w["conf"] for p in pages for w in p if w["conf"] >= 0]
    low = [(i + 1, w["text"], w["conf"]) for i, p in enumerate(pages) for w in p
           if 0 <= w["conf"] < LOW_CONF and re.search(r"\d", w["text"])]
    return {"pages": pages, "ocr": True, "conf": round(statistics.mean(confs), 1) if confs else 0.0, "low": low,
            "error": None if confs else "OCR found no text"}


def ocr_note(res, n=8):
    """One-line description of an OCR read for a check message."""
    low = res.get("low") or []
    s = f"read by OCR from a scan: mean word confidence {res.get('conf')}%"
    if low:
        s += f"; {len(low)} figure(s) below {LOW_CONF}%: " + ", ".join(f"p{p} '{t}' ({c:.0f}%)" for p, t, c in low[:n])
        s += " ..." if len(low) > n else ""
    return s


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print(__doc__)
        return 2
    print(f"[OCR] tesseract: {find_tesseract() or 'NOT FOUND'}")
    res = pdf_words(argv[0], x_tolerance=1.5)
    if res["error"]:
        print(f"[OCR] {res['error']}")
        return 1
    print(f"[OCR] {'OCR' if res['ocr'] else 'text layer'}; " + (ocr_note(res) if res["ocr"] else ""))
    for i, p in enumerate(res["pages"], 1):
        print(f"--- page {i}")
        lines = {}
        for w in p:
            lines.setdefault(round(w["top"]), []).append(w)
        for top in sorted(lines):
            print("  " + " ".join(w["text"] for w in sorted(lines[top], key=lambda w: w["x0"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
