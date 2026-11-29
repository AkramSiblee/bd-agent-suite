#!/usr/bin/env python3
"""Extract text from client inputs: txt/md/csv/json, pdf, docx, xlsx, pptx, images (OCR), audio (whisper).
Usage: python3 tools/io/extract_input.py input/ | input/file.pdf
Bangla OCR needs Tesseract with the 'ben' language pack; legacy Bijoy/SutonnyMJ PDFs produce mojibake text and need
conversion (keep raw and converted text side by side)."""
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

import os
import subprocess
import sys


def read_text(p):
    return open(p, encoding="utf-8", errors="replace").read()


def read_pdf(p):
    try:
        out = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True, timeout=120).stdout
    except Exception:
        out = ""
    if len(out.strip()) < 40:
        out = ocr_pdf(p)
    return out


def ocr_pdf(p):
    try:
        import pytesseract
        from pdf2image import convert_from_path
        return "\n".join(pytesseract.image_to_string(im, lang="ben+eng") for im in convert_from_path(p))
    except Exception as e:
        return "[scanned PDF: OCR unavailable (%s). Install pytesseract, pdf2image, Tesseract with 'ben']" % e


def read_docx(p):
    from docx import Document
    d = Document(p)
    parts = [x.text for x in d.paragraphs]
    for t in d.tables:
        for r in t.rows:
            parts.append(" | ".join(c.text for c in r.cells))
    return "\n".join(parts)


def read_xlsx(p):
    from openpyxl import load_workbook
    wb = load_workbook(p, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append("## sheet: %s" % ws.title)
        for row in ws.iter_rows(values_only=True):
            if any(c is not None for c in row):
                out.append(" | ".join("" if c is None else str(c) for c in row))
    return "\n".join(out)


def read_pptx(p):
    from pptx import Presentation
    out = []
    for i, s in enumerate(Presentation(p).slides, 1):
        out.append("## slide %d" % i)
        for sh in s.shapes:
            if sh.has_text_frame:
                out.append(sh.text_frame.text)
    return "\n".join(out)


def read_image(p):
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(p), lang="ben+eng")
    except Exception as e:
        return "[image: OCR unavailable (%s). Open the image directly]" % e


def read_audio(p):
    try:
        import whisper
        return whisper.load_model("base").transcribe(p)["text"]
    except Exception:
        return "[audio: install openai-whisper and ffmpeg, or provide a transcript]"


READERS = {".txt": read_text, ".md": read_text, ".csv": read_text, ".json": read_text, ".pdf": read_pdf,
           ".docx": read_docx, ".xlsx": read_xlsx, ".pptx": read_pptx, ".png": read_image, ".jpg": read_image,
           ".jpeg": read_image, ".mp3": read_audio, ".wav": read_audio, ".m4a": read_audio}


def extract(path):
    ext = os.path.splitext(path)[1].lower()
    fn = READERS.get(ext)
    if fn is None:
        return "[unsupported file type %s]" % ext
    return fn(path)


def main(argv):
    target = argv[1] if len(argv) > 1 else "input"
    files = [target] if os.path.isfile(target) else sorted(
        os.path.join(r, f) for r, _, fs in os.walk(target) for f in fs if not f.startswith((".", "_")) and f != "README.md")
    for f in files:
        print("=" * 70 + "\nFILE: %s\n" % f + "=" * 70)
        print(extract(f))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
