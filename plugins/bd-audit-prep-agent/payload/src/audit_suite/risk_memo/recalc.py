"""Recalculate a workbook's formulas with LibreOffice and check for error cells.

openpyxl writes formulas without results, so the risk matrix must be recalculated before anyone
relies on its totals. LibreOffice's convert-to-xlsx into the same folder would overwrite the
source mid-read, so this converts into a temporary folder and then replaces the file.

    python -m audit_suite.risk_memo.recalc <workbook.xlsx> [--pdf <memo.docx>]

Exit code 1 if LibreOffice is missing, the conversion fails, or any cell shows #NAME?, #REF!,
#VALUE!, #DIV/0! or #N/A. --pdf also writes a PDF copy of a Word memo next to it.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import openpyxl

ERRORS = ("#NAME?", "#REF!", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "#NULL!")
CANDIDATES = ["soffice", "libreoffice", r"C:\Program Files\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"]


def soffice() -> str | None:
    for c in CANDIDATES:
        found = shutil.which(c) or (c if Path(c).is_file() else None)
        if found:
            return found
    return None


def _convert(src: Path, fmt: str, outdir: Path) -> Path:
    exe = soffice()
    if not exe:
        raise RuntimeError("LibreOffice (soffice) not found - install it to recalculate and make PDFs.")
    r = subprocess.run([exe, "--headless", "--convert-to", fmt, "--outdir", str(outdir), str(src)],
                       capture_output=True, text=True, timeout=300)
    out = outdir / f"{src.stem}.{fmt}"
    if r.returncode != 0 or not out.is_file():
        raise RuntimeError(f"LibreOffice could not convert {src.name}: {r.stderr.strip() or r.stdout.strip()}")
    return out


def recalc(path: Path) -> list[str]:
    """Recalculate `path` in place; return the cells that show an error value."""
    path = Path(path)
    with tempfile.TemporaryDirectory() as tmp:
        out = _convert(path, "xlsx", Path(tmp))
        shutil.copy2(out, path)
    wb = openpyxl.load_workbook(path, data_only=True)
    return [f"{ws.title}!{c.coordinate} {c.value}" for ws in wb.worksheets for row in ws.iter_rows()
            for c in row if isinstance(c.value, str) and c.value.strip() in ERRORS]


def pdf(docx: Path) -> Path:
    docx = Path(docx)
    with tempfile.TemporaryDirectory() as tmp:
        out = _convert(docx, "pdf", Path(tmp))
        dest = docx.with_suffix(".pdf")
        shutil.copy2(out, dest)
    return dest


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Recalculate a workbook with LibreOffice and check for error cells.")
    p.add_argument("workbook", type=Path)
    p.add_argument("--pdf", type=Path, default=None, help="Also write a PDF copy of this Word memo.")
    a = p.parse_args(argv)
    try:
        errors = recalc(a.workbook)
        if a.pdf:
            print(f"Wrote {pdf(a.pdf)}")
    except RuntimeError as e:
        print(f"FAILED - {e}", file=sys.stderr)
        return 1
    if errors:
        print("ERROR CELLS after recalculation:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    print(f"Recalculated {a.workbook} - no error cells.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
