"""Suite_Index.xlsx: one page that tells a reviewer what every module did on this run.

Sheets
- Suite_Index     module, audit phase, status, what still needs a person, links to every output
- Run_Log         each step: command, exit code, duration, log file
- Input_Register  every input file each module read, with size and SHA-256, so a reviewer
                  can prove which version of the client's data the run used
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from audit_suite import __version__
from audit_suite.core.paths import input_dir
from audit_suite.core.registry import REGISTRY

F = "Arial"
NAVY = "1F3864"
STATUS_FILL = {"COMPLETED": "C6E0B4", "AWAITING ANALYST": "FFE699", "HALTED (fail-closed)": "F8CBAD",
               "FAILED": "F8CBAD", "BLOCKED - INPUTS MISSING": "F8CBAD", "NOT INSTALLED": "D9D9D9", "NOT IN SCOPE": "EDEDED", "NOT RUN THIS TIME": "EDEDED"}
thin = Side(style="thin", color="BFBFBF")
BOX = Border(top=thin, bottom=thin, left=thin, right=thin)


def _input_roots(module: str, home: Path, cfg: dict) -> list[Path]:
    """Everything the user supplied for this module: its whole Input folder."""
    roots = [input_dir(module, home)]
    if module == "je_testing" and cfg.get("source") == "audit_prep_gl":
        roots = [input_dir(module, home)]   # the converted GL itself is registered under audit_prep
    return roots


def _files(root: Path):
    if root.is_file():
        yield root
    elif root.is_dir():
        yield from sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith(("~$", ".")) and p.name != "README.md")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _hdr(ws, row, cols, widths=None):
    for i, c in enumerate(cols, 1):
        x = ws.cell(row, i, c)
        x.font = Font(name=F, size=9, bold=True, color="FFFFFF"); x.fill = PatternFill("solid", fgColor=NAVY)
        x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BOX
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _cell(ws, r, c, v, bold=False, wrap=True, fill=None):
    x = ws.cell(r, c, v)
    x.font = Font(name=F, size=9, bold=bold); x.border = BOX
    x.alignment = Alignment(wrap_text=wrap, vertical="top")
    if fill:
        x.fill = PatternFill("solid", fgColor=fill)
    return x


def _rel(target: Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(target, base)).as_posix()
    except ValueError:  # different drive on Windows
        return target.as_uri()


def write_index(result, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    base = path.parent
    wb = Workbook()
    ws = wb.active; ws.title = "Suite_Index"; ws.sheet_view.showGridLines = False
    ws["A1"] = "Audit Prep Agent - Run Index"; ws["A1"].font = Font(name=F, size=14, bold=True, color=NAVY)
    meta = [("Engagement", result.manifest.name),
            ("Status date (as of)", result.manifest.as_of.isoformat() if result.manifest.as_of else "today (not pinned - set engagement.as_of for a reproducible re-run)"),
            ("Run started (UTC)", result.started.strftime("%Y-%m-%d %H:%M:%S")),
            ("Run finished (UTC)", result.finished.strftime("%Y-%m-%d %H:%M:%S")),
            ("Suite version", __version__),
            ("Suite home", str(result.home))]
    for i, (k, v) in enumerate(meta, 3):
        ws.cell(i, 1, k).font = Font(name=F, size=9, bold=True); ws.cell(i, 2, v).font = Font(name=F, size=9)
    r0 = 3 + len(meta) + 1
    cols = ["Phase", "Module", "Status", "Detail / next action", "Outputs (click to open)", "What it does"]
    _hdr(ws, r0, cols, [18, 34, 22, 60, 60, 60])
    r = r0 + 1
    first = r
    for m in result.modules:
        spec = REGISTRY[m.module]
        _cell(ws, r, 1, spec.phase); _cell(ws, r, 2, spec.title, bold=True)
        _cell(ws, r, 3, m.status, bold=True, fill=STATUS_FILL.get(m.status))
        _cell(ws, r, 4, m.detail or "")
        _cell(ws, r, 6, spec.summary)
        if m.outputs:
            first_out = _cell(ws, r, 5, "\n".join(_rel(p, base) for p in m.outputs))
            first_out.hyperlink = _rel(m.outputs[0], base)
            first_out.font = Font(name=F, size=9, color="0563C1", underline="single")
        else:
            _cell(ws, r, 5, "-")
        ws.row_dimensions[r].height = max(30, 13 * max(1, len(m.outputs)))
        r += 1
    last = r - 1
    r += 1
    ws.cell(r, 1, "Summary").font = Font(name=F, size=10, bold=True, color=NAVY)
    for i, s in enumerate(["COMPLETED", "AWAITING ANALYST", "HALTED (fail-closed)", "FAILED", "BLOCKED - INPUTS MISSING"], r + 1):
        _cell(ws, i, 1, s); _cell(ws, i, 2, f'=COUNTIF($C${first}:$C${last},"{s}")')
    note = r + 7
    ws.cell(note, 1, ("Statuses describe whether each module ran, not audit conclusions. A COMPLETED module can still "
                      "report exceptions, flags or variances for the engagement team to evaluate.")).font = Font(name=F, size=8, italic=True)

    # Run log
    lg = wb.create_sheet("Run_Log"); lg.sheet_view.showGridLines = False
    _hdr(lg, 1, ["Module", "Step", "Exit code", "Seconds", "Log file", "Command"], [16, 50, 10, 10, 30, 120])
    r = 2
    for m in result.modules:
        for s in m.steps:
            _cell(lg, r, 1, m.module); _cell(lg, r, 2, s.label); _cell(lg, r, 3, s.returncode)
            _cell(lg, r, 4, round(s.seconds, 1))
            c = _cell(lg, r, 5, s.log.name); c.hyperlink = _rel(s.log, base)
            _cell(lg, r, 6, " ".join(s.argv), wrap=False)
            r += 1

    # Input register
    ir = wb.create_sheet("Input_Register"); ir.sheet_view.showGridLines = False
    _hdr(ir, 1, ["Module", "File (relative to suite home)", "Bytes", "SHA-256"], [16, 80, 12, 70])
    r = 2
    for m in result.modules:
        if m.status in ("NOT IN SCOPE", "NOT INSTALLED", "NOT RUN THIS TIME"):
            continue
        cfg = result.manifest.modules[m.module]
        for root in _input_roots(m.module, result.home, cfg):
            for f in _files(root):
                _cell(ir, r, 1, m.module); _cell(ir, r, 2, _rel(f, result.home), wrap=False)
                _cell(ir, r, 3, f.stat().st_size); _cell(ir, r, 4, _sha256(f), wrap=False)
                r += 1

    for sheet in wb.worksheets:
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1; sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)
    return path
