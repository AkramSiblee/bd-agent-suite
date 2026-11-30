"""Model context: places rows on tabs, resolves references between them, and writes every formula at the end.

Rows are laid out first (so any tab can reference any other tab, in any order); formulas are written by flush().
Year index i: 0 = opening column D, 1..5 = FY1..FY5 (columns E..I).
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

from openpyxl.styles import Alignment

from xl import (FMT, LABEL_COL, NOTE_COL, OPEN_COL, NYEARS, font, label, section as _section, style_value, ycol)


def q(title):
    return f"'{title}'" if any(ch in title for ch in " &-()") else title


class Ctx:
    def __init__(self, wb):
        self.wb = wb
        self.rows = {}          # key -> (sheet title, row)
        self.scalars = {}       # key -> absolute reference text (with sheet)
        self.pending = []       # (ws, row, col, formula_fn, fmt, kind)
        self.ws, self.r = None, None
        self._cur = None

    # ------------------------------------------------------------------ layout
    def use(self, ws, row):
        self.ws, self.r = ws, row

    def gap(self, n=1):
        self.r += n

    def section(self, text):
        _section(self.ws, self.r, text)
        self.r += 1

    def line(self, key, text, unit, fmt, f, kind="formula", opening=None, note=None, indent=1, bold=None):
        """f(i) -> formula text (without '=') for year i = 1..5; opening() -> formula for column D (or None)."""
        if key in self.rows:
            raise KeyError(f"duplicate row key {key}")
        self.rows[key] = (self.ws.title, self.r)
        if unit and "CCY" in unit:
            unit = unit.replace("CCY", getattr(self, "ccy", "BDT"))
        label(self.ws, self.r, text, unit, bold=kind in ("total", "grand") if bold is None else bold,
              indent=0 if kind in ("total", "grand") else indent, note=note)
        if opening is not None:
            self.pending.append((self.ws, self.r, OPEN_COL, lambda i, o=opening: o(), fmt, kind))
        for i in range(1, NYEARS + 1):
            self.pending.append((self.ws, self.r, OPEN_COL + i, f, fmt, kind))
        self.r += 1
        return self.r - 1

    def cell_formula(self, ws, row, col, f, fmt, kind="formula"):
        """A single formula cell (f takes no arguments)."""
        self.pending.append((ws, row, col, lambda i, f=f: f(), fmt, kind))

    # ------------------------------------------------------------------ references
    def ref(self, key, i, absolute=False):
        sheet, row = self.rows[key]
        col = ycol(i)
        a = f"${col}${row}" if absolute else f"{col}{row}"
        return a if sheet == self._cur else f"{q(sheet)}!{a}"

    def prev(self, key, i):
        return self.ref(key, i - 1)

    def rng(self, key, i0=1, i1=NYEARS):
        sheet, row = self.rows[key]
        a = f"{ycol(i0)}{row}:{ycol(i1)}{row}"
        return a if sheet == self._cur else f"{q(sheet)}!{a}"

    def d(self, key, i):
        """Live (selected-scenario) driver."""
        return self.ref("drv:" + key, i)

    def s(self, key):
        """Scalar input or scalar result, absolute reference."""
        sheet, a = self.scalars[key]
        return a if sheet == self._cur else f"{q(sheet)}!{a}"

    def set_scalar(self, key, ws, row, col):
        from openpyxl.utils import get_column_letter
        self.scalars[key] = (ws.title, f"${get_column_letter(col)}${row}")

    # ------------------------------------------------------------------ write
    def flush(self):
        for ws, row, col, f, fmt, kind in self.pending:
            self._cur = ws.title
            text = f(col - OPEN_COL)
            if text is None:
                continue
            c = ws.cell(row, col, "=" + text)
            k = kind
            if kind == "formula" and "!" in text:
                k = "link"
            style_value(c, fmt, k)
            if col <= LABEL_COL + 1:
                c.alignment = Alignment(horizontal="left")
        self.pending = []
        self._cur = None


def write_years_header(ctx, ws, row, opening_label="Opening", note_label=None, first_fy_key="first_fy"):
    """Navy header band whose year labels are formulas on the Company tab's first fiscal year."""
    from xl import header_band
    header_band(ws, row, ["", "Unit", opening_label] + [""] * NYEARS)
    for i in range(1, NYEARS + 1):
        ctx.cell_formula(ws, row, OPEN_COL + i, lambda i=i: f'"FY"&{ctx.s(f"fy{i}")}', "text")
    if note_label is not None:
        header_band(ws, row, [note_label], first_col=NOTE_COL)
    # restyle header formulas after flush: done in finalize_headers
    ctx.__dict__.setdefault("_headers", []).append((ws, row))


def finalize_headers(ctx):
    for ws, row in getattr(ctx, "_headers", []):
        for i in range(1, NYEARS + 1):
            c = ws.cell(row, OPEN_COL + i)
            c.font = font("FFFFFF", bold=True)
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.number_format = FMT["text"]
    for ws in ctx.wb.worksheets:
        ws.cell(1, LABEL_COL).alignment = Alignment(horizontal="left")
