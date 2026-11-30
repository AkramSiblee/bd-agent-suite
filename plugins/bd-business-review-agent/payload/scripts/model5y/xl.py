"""House style and layout helpers for the 5-year integrated model (Plan module, model5y).

Conventions (stated on the Cover tab of every model):
  - Blue text on pale yellow = input (the ONLY typed numbers in the workbook; all on the input tabs)
  - Black text              = formula on the same tab
  - Green text              = formula that links to another tab
  - Every calculation tab uses the same column layout: B label, C unit, D opening / FY0, E..I = FY1..FY5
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

from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

FONT = "Arial"
NAVY, TEAL, INK, MUTED = "1F3864", "14808C", "1F2937", "6B7280"
F_INPUT, F_LINK = "0000CC", "007A33"
FILL_INPUT = PatternFill("solid", fgColor="FFF7D6")
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_SECTION = PatternFill("solid", fgColor="DCE6F1")
FILL_SUB = PatternFill("solid", fgColor="F2F5F9")
FILL_KPI = PatternFill("solid", fgColor="EEF3F6")
FILL_OK = PatternFill("solid", fgColor="D9F2E3")
FILL_BAD = PatternFill("solid", fgColor="F8D7DA")
THIN = Side(style="thin", color="8EA1B8")
HAIR = Side(style="hair", color="C9D3DF")
DOUBLE = Side(style="double", color=NAVY)

FMT = {
    "money": '#,##0_);(#,##0);"–"_)',
    "money2": '#,##0.00_);(#,##0.00);"–"_)',
    "pct": '0.0%_);(0.0%);"–"_)',
    "pct2": '0.00%_);(0.00%);"–"_)',
    "count": '#,##0_);(#,##0);"–"_)',
    "ratio": '0.00"x"_);(0.00"x");"–"_)',
    "num2": '0.00_);(0.00);"–"_)',
    "factor": '0.0000_);(0.0000);"–"_)',
    "year": "0",
    "text": "@",
    "date": "yyyy-mm-dd",
}

LABEL_COL, UNIT_COL, OPEN_COL, FIRST_YEAR_COL = 2, 3, 4, 5  # B, C, D, E..
NYEARS = 5
NOTE_COL = FIRST_YEAR_COL + NYEARS + 1  # K (J is a spacer)


def ycol(i):
    """Column letter for year index i (0 = opening column D, 1..5 = FY1..FY5)."""
    return get_column_letter(OPEN_COL + i)


def font(color=INK, bold=False, size=10, italic=False):
    return Font(name=FONT, size=size, bold=bold, italic=italic, color=color)


def setup_sheet(ws, title, subtitle, client, tab_color=None, widths=None, landscape=True):
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    if tab_color:
        ws.sheet_properties.tabColor = tab_color
    ws.column_dimensions["A"].width = 2
    for col, w in (widths or {"B": 46, "C": 11, "D": 13, "E": 13, "F": 13, "G": 13, "H": 13, "I": 13, "J": 2, "K": 48}).items():
        ws.column_dimensions[col].width = w
    ws["B1"] = client
    ws["B1"].font = font(MUTED, size=9)
    ws["B2"] = title
    ws["B2"].font = Font(name=FONT, size=15, bold=True, color=NAVY)
    ws["B3"] = subtitle
    ws["B3"].font = font(MUTED, italic=True, size=9)
    ws.row_dimensions[2].height = 22
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.oddFooter.left.text = "&8&A"
    ws.oddFooter.right.text = "&8Page &P of &N"


def header_band(ws, row, labels, first_col=LABEL_COL, height=18):
    """Navy band with white bold labels; labels is a list aligned from first_col."""
    for j, lab in enumerate(labels):
        c = ws.cell(row, first_col + j, lab)
        c.font = font("FFFFFF", bold=True)
        c.fill = FILL_HEAD
        c.alignment = Alignment(horizontal="left" if j == 0 else "center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = height


def year_header(ws, row, years, opening_label="Opening", unit_label="Unit", note_label=None):
    labels = ["", unit_label, opening_label] + [f"FY{y}" for y in years]
    header_band(ws, row, labels)
    if note_label is not None:
        header_band(ws, row, [note_label], first_col=NOTE_COL)


def section(ws, row, text, last_col=None, fill=FILL_SECTION):
    last_col = last_col or (FIRST_YEAR_COL + NYEARS - 1)
    for c in range(LABEL_COL, last_col + 1):
        ws.cell(row, c).fill = fill
    ws.cell(row, LABEL_COL, text).font = font(NAVY, bold=True)


def style_value(cell, fmt, kind="formula"):
    """kind: input | formula | link | total | grand."""
    cell.number_format = FMT.get(fmt, fmt)
    cell.alignment = Alignment(horizontal="right")
    if kind == "input":
        cell.font = font(F_INPUT)
        cell.fill = FILL_INPUT
        cell.border = Border(left=HAIR, right=HAIR, top=HAIR, bottom=HAIR)
    elif kind == "link":
        cell.font = font(F_LINK)
    else:
        cell.font = font(INK, bold=kind in ("total", "grand"))
    if kind == "total":
        cell.border = Border(top=THIN)
    if kind == "grand":
        cell.border = Border(top=THIN, bottom=DOUBLE)


def label(ws, row, text, unit="", bold=False, indent=0, note=None):
    c = ws.cell(row, LABEL_COL, text)
    c.font = font(INK, bold=bold)
    c.alignment = Alignment(indent=indent)
    u = ws.cell(row, UNIT_COL, unit)
    u.font = font(MUTED, size=9)
    u.alignment = Alignment(horizontal="center")
    if note:
        n = ws.cell(row, NOTE_COL, note)
        n.font = font(MUTED, size=9, italic=True)
        n.alignment = Alignment(wrap_text=False)


def kind_of(formula, sheet_title):
    """Green if the formula pulls from another tab, black otherwise."""
    return "link" if isinstance(formula, str) and "!" in formula else "formula"


def dropdown(ws, cell, options):
    dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(ws[cell])


def ok_flag_format(ws, rng):
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"OK"'], fill=FILL_OK,
                                                  font=Font(name=FONT, color="0F5132", bold=True)))
    tl = rng.split(":")[0].replace("$", "")
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND({tl}<>"OK",{tl}<>"n/a",{tl}<>"")'], fill=FILL_BAD,
                                                   font=Font(name=FONT, color="842029", bold=True)))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"n/a"'], font=Font(name=FONT, color=MUTED)))


def negative_red(ws, rng):
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f"{rng.split(':')[0]}<0"], font=Font(name=FONT, color="C00000")))


def note_block(ws, row, lines, col=LABEL_COL, width_cols=10, size=10):
    """Write paragraphs in merged rows. Returns next free row."""
    for text in lines:
        bold = text.startswith("##")
        t = text.lstrip("# ").rstrip()
        ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + width_cols - 1)
        c = ws.cell(row, col, t)
        c.font = Font(name=FONT, size=size + (1 if bold else 0), bold=bold, color=NAVY if bold else INK)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        est = max(1, int(len(t) / 150) + 1)
        ws.row_dimensions[row].height = 15 * est + (4 if bold else 0)
        row += 1
    return row
