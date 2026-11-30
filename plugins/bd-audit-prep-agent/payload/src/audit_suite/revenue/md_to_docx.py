#!/usr/bin/env python3
"""
One-off converter: turn the test-package sample contracts (currently
Markdown stand-ins) into .docx, so the test corpora look like what a real
user would actually hand the agent (docs/revenue/io-spec.md 1.1 accepts PDF/DOCX/TXT,
not Markdown).

Handles the small subset of Markdown actually used in <engagement>/Input/06_Revenue_Contracts/:
headings (#, ##, ###), **bold**, *italic*, pipe tables, horizontal rules
(---), and plain paragraphs. Not a general-purpose Markdown engine.

Usage:
    python -m audit_suite.revenue.md_to_docx <file.md> [<file.md> ...]

Writes <file>.docx next to each input and leaves the .md untouched (the
caller deletes the .md afterwards if a full swap is wanted).
"""

import re
import sys
from pathlib import Path

from docx import Document

BOLD_ITALIC_RE = re.compile(r"(\*\*.+?\*\*|\*.+?\*)")


def add_inline_runs(paragraph, text):
    for chunk in BOLD_ITALIC_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**"):
            paragraph.add_run(chunk[2:-2]).bold = True
        elif chunk.startswith("*") and chunk.endswith("*"):
            paragraph.add_run(chunk[1:-1]).italic = True
        else:
            paragraph.add_run(chunk)


def convert(md_path: Path) -> Path:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.strip() in ("---", "***", "___"):
            doc.add_paragraph("_" * 60)
        elif line.strip().startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            i -= 1
            rows = [
                [c.strip() for c in row.strip("|").split("|")]
                for row in table_lines
                if not re.match(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$", row)
            ]
            if rows:
                table = doc.add_table(rows=0, cols=len(rows[0]))
                table.style = "Light Grid Accent 1"
                for r, row_data in enumerate(rows):
                    cells = table.add_row().cells
                    for c, val in enumerate(row_data):
                        cells[c].text = val
                        if r == 0:
                            for p in cells[c].paragraphs:
                                for run in p.runs:
                                    run.bold = True
        else:
            p = doc.add_paragraph()
            add_inline_runs(p, line)

        i += 1

    out_path = md_path.with_suffix(".docx")
    doc.save(out_path)
    return out_path


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    for arg in sys.argv[1:]:
        out = convert(Path(arg))
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
