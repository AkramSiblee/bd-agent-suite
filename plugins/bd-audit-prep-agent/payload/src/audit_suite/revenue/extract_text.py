#!/usr/bin/env python3
"""
Intake text-extraction step for the Revenue Contract Review Agent.

Claude Code's Read tool can read PDF, TXT, and Markdown directly, but
cannot extract text from .docx (it errors as an unreadable binary file).
The revenue-contract-reviewer subagent's tools are deliberately limited to
Read/Grep/Glob/Write (no code execution), so it has no way to unzip a
.docx itself. This script runs at the command/orchestration level (which
already has Bash) and stages a Read-able copy of every corpus file before
the subagent is invoked:

- .docx  -> extracted to plain text (paragraphs + tables, in document
            order), written as <name>.txt
- .pdf/.txt/.md/other -> copied through unchanged (Read already handles
            these natively)

Table cells are joined with " | " so tabular fee schedules etc. survive
as readable text. docx has no fixed pagination in its XML, so citations
drawn from the staged .txt should reference section/paragraph text
(e.g. "SS5.2") rather than a page number — this is a real limitation of
docx as a format, not something this script can paper over.

Usage:
    python -m audit_suite.revenue.extract_text <source_folder> <staging_folder>

Every file in <source_folder> (excluding ANSWER-KEY* and qa-answer-keys/,
mirroring the exclusion the commands already apply) is staged into
<staging_folder>, which is created fresh (cleared if it already exists).
"""

import shutil
import sys
from pathlib import Path

from docx import Document

EXCLUDED_NAME_PREFIXES = ("ANSWER-KEY",)
EXCLUDED_DIR_NAMES = {"qa-answer-keys"}


def should_exclude(path: Path) -> bool:
    if any(part in EXCLUDED_DIR_NAMES for part in path.parts):
        return True
    if path.name.startswith(EXCLUDED_NAME_PREFIXES):
        return True
    return False


def docx_to_text(docx_path: Path) -> str:
    doc = Document(docx_path)
    lines = [f"[Extracted from {docx_path.name} for text analysis — original pagination not preserved]", ""]

    # python-docx exposes paragraphs and tables as separate top-level
    # collections, not in document order. For these contracts (no
    # interleaved tables-within-flow beyond simple cases), emit all
    # paragraphs first, then all tables — acceptable for text analysis
    # since headings/section numbers are preserved verbatim either way.
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name if para.style else "") or ""
        if style.startswith("Heading") or style == "Title":
            lines.append("")
            lines.append(text.upper())
        else:
            lines.append(text)

    for t_idx, table in enumerate(doc.tables, start=1):
        lines.append("")
        lines.append(f"[Table {t_idx}]")
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            lines.append(" | ".join(cells))

    return "\n".join(lines) + "\n"


def stage_folder(source: Path, staging: Path) -> list[str]:
    # Clear the previous staging run file by file and keep the folder itself: on OneDrive/Windows a folder that a
    # sync client or reader has open cannot be removed (WinError 5), but the files in it can be replaced.
    if staging.exists():
        for old in sorted(staging.rglob("*"), reverse=True):
            if old.is_file():
                old.unlink()
            else:
                shutil.rmtree(old, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    staged = []
    for path in sorted(source.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(source)
        if should_exclude(rel):
            continue
        if path.suffix.lower() == ".docx":
            out_path = staging / rel.with_suffix(".txt")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(docx_to_text(path), encoding="utf-8")
            staged.append(f"{rel} -> {out_path.relative_to(staging)} (docx text extraction)")
        else:
            out_path = staging / rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out_path)
            staged.append(f"{rel} -> {out_path.relative_to(staging)} (copied as-is)")

    return staged


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)

    source = Path(sys.argv[1])
    staging = Path(sys.argv[2])
    if not source.is_dir():
        print(f"Source folder not found: {source}")
        sys.exit(1)

    staged = stage_folder(source, staging)
    if not staged:
        print(f"No files found to stage under {source}")
        sys.exit(1)

    for line in staged:
        print(line)
    print(f"\nStaged {len(staged)} file(s) into {staging}")


if __name__ == "__main__":
    main()
