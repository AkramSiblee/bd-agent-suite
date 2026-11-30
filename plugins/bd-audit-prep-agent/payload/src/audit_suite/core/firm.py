"""The audit firm's own settings, kept in knowledge/firm/ as plain Excel files the firm edits once.

- Firm_Profile.xlsx   - name, address, logo, sign-off titles: the letterhead on every memo.
- Risk_Rating_Scale.xlsx - likelihood and magnitude levels, the combined-rating grid and the
                          significant-risk criteria used by the risk assessment module.

    python -m audit_suite.core.firm --write-defaults   # (re)create both files with the product defaults

Both files ship pre-filled with the product's defaults (a fictional 'Sample CPA LLP' and an ISA 315-based
scale) so the demo works; each firm replaces them. Every output names the scale version it used.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from audit_suite.core.paths import REPO_ROOT

FIRM_DIR = REPO_ROOT / "knowledge" / "firm"
PROFILE = FIRM_DIR / "Firm_Profile.xlsx"
SCALE = FIRM_DIR / "Risk_Rating_Scale.xlsx"

F_HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FILL_HEAD = PatternFill("solid", fgColor="1F3864")
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
F_NOTE = Font(name="Arial", size=9, italic=True, color="5A6478")
WRAP = Alignment(wrap_text=True, vertical="top")

PROFILE_FIELDS = [
    ("Firm name", "Sample CPA LLP", "Shown at the top of every memo."),
    ("Address line 1", "100 Example Street, Suite 200", ""),
    ("Address line 2", "Calgary, Alberta T2P 0A1", ""),
    ("Phone / email / website", "", "Optional."),
    ("Logo file", "", "Optional. File name of a .png or .jpg placed in this folder, e.g. logo.png."),
    ("Preparer title", "Prepared by", "Label of the first sign-off line."),
    ("Reviewer title", "Reviewed by (Engagement Manager)", "Label of the second sign-off line."),
    ("Approver title", "Approved by (Engagement Partner)", "Label of the third sign-off line. Leave blank to omit."),
    ("Memo footer", "Confidential - prepared for the engagement file. Draft until signed off.", ""),
]

DEFAULT_SCALE = {
    "version": "Product default 1.0 (ISA 315 (Revised 2019) based) - not yet adopted by the firm",
    "likelihood": [
        ("Remote", "The chance of the misstatement occurring is slight."),
        ("Possible", "A reasonable possibility: more than remote but not likely."),
        ("Probable", "The misstatement is likely to occur, or has occurred before without confirmed remediation."),
    ],
    "magnitude": [
        ("Immaterial", "Could not reasonably exceed performance materiality, individually or in aggregate, and not material by nature."),
        ("Moderate", "Could exceed performance materiality but not overall materiality."),
        ("Material", "Could exceed overall materiality, or is material by nature (e.g. fraud, related parties, disclosures)."),
    ],
    # rows = likelihood, columns = magnitude
    "grid": {
        ("Remote", "Immaterial"): "Low", ("Remote", "Moderate"): "Low", ("Remote", "Material"): "Moderate",
        ("Possible", "Immaterial"): "Low", ("Possible", "Moderate"): "Moderate", ("Possible", "Material"): "Elevated",
        ("Probable", "Immaterial"): "Moderate", ("Probable", "Moderate"): "Elevated", ("Probable", "Material"): "Significant",
    },
    "significant_criteria": [
        "New or unusual transaction",
        "Judgment-intensive, or an estimate with high estimation uncertainty",
        "Fraud-related (including the presumed risks: revenue recognition and management override)",
        "Related-party transaction outside the normal course of business",
        "Non-routine transaction",
    ],
}


@dataclass
class FirmProfile:
    name: str = "[Firm name]"
    address: list[str] = field(default_factory=list)
    logo: Path | None = None
    signoffs: list[str] = field(default_factory=lambda: ["Prepared by", "Reviewed by"])
    footer: str = ""


@dataclass
class RatingScale:
    version: str
    likelihood: list[tuple[str, str]]
    magnitude: list[tuple[str, str]]
    grid: dict[tuple[str, str], str]
    significant_criteria: list[str]

    def rating(self, likelihood: str, magnitude: str) -> str | None:
        return self.grid.get((likelihood.strip(), magnitude.strip()))


def _rows(ws, min_row=2):
    return [r for r in ws.iter_rows(min_row=min_row, values_only=True) if r and r[0] not in (None, "")]


def load_profile(path: Path | None = None) -> FirmProfile:
    path = Path(path or PROFILE)
    if not path.is_file():
        return FirmProfile()
    ws = openpyxl.load_workbook(path, data_only=True)["Firm Profile"]
    v = {str(r[0]).strip(): (str(r[1]).strip() if r[1] not in (None, "") else "") for r in _rows(ws)}
    logo = path.parent / v["Logo file"] if v.get("Logo file") else None
    return FirmProfile(
        name=v.get("Firm name") or "[Firm name]",
        address=[x for x in (v.get("Address line 1"), v.get("Address line 2"), v.get("Phone / email / website")) if x],
        logo=logo if logo and logo.is_file() else None,
        signoffs=[x for x in (v.get("Preparer title"), v.get("Reviewer title"), v.get("Approver title")) if x],
        footer=v.get("Memo footer", ""),
    )


def load_scale(path: Path | None = None) -> RatingScale:
    path = Path(path or SCALE)
    if not path.is_file():
        d = DEFAULT_SCALE
        return RatingScale(d["version"] + " (file missing - built-in default)", d["likelihood"], d["magnitude"],
                           dict(d["grid"]), d["significant_criteria"])
    wb = openpyxl.load_workbook(path, data_only=True)
    version = str(wb["Version"]["B2"].value or "").strip() or "unversioned"
    lik = [(str(a).strip(), str(b or "").strip()) for a, b, *_ in _rows(wb["Likelihood"])]
    mag = [(str(a).strip(), str(b or "").strip()) for a, b, *_ in _rows(wb["Magnitude"])]
    g = wb["Grid"]
    heads = [str(c.value).strip() for c in g[1][1:] if c.value]
    grid = {}
    for r in g.iter_rows(min_row=2, values_only=True):
        if r[0]:
            for m, val in zip(heads, r[1:]):
                grid[(str(r[0]).strip(), m)] = str(val).strip()
    crit = [str(r[0]).strip() for r in _rows(wb["Significant Risk Criteria"])]
    problems = [f"Grid has no rating for {l} x {m}" for l, _ in lik for m, _ in mag if (l, m) not in grid]
    if problems:
        raise ValueError(f"{path.name}: " + "; ".join(problems))
    return RatingScale(version, lik, mag, grid, crit)


def _head(ws, labels, widths):
    for i, (label, w) in enumerate(zip(labels, widths), 1):
        c = ws.cell(row=1, column=i, value=label)
        c.font, c.fill, c.alignment = F_HEAD, FILL_HEAD, WRAP
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w


def write_defaults(folder: Path | None = None) -> tuple[Path, Path]:
    folder = Path(folder or FIRM_DIR)
    folder.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Firm Profile"
    _head(ws, ["Field", "Value", "Guidance"], [26, 60, 60])
    for r, (k, v, g) in enumerate(PROFILE_FIELDS, 2):
        ws.cell(row=r, column=1, value=k).font = Font(name="Arial", size=10, bold=True)
        c = ws.cell(row=r, column=2, value=v or None)
        c.fill, c.alignment = FILL_INPUT, WRAP
        ws.cell(row=r, column=3, value=g).font = F_NOTE
    ws.cell(row=len(PROFILE_FIELDS) + 3, column=1,
            value="Replace the sample values with your firm's. Every memo the product drafts uses this letterhead.").font = F_NOTE
    profile = folder / "Firm_Profile.xlsx"
    wb.save(profile)

    d = DEFAULT_SCALE
    wb = openpyxl.Workbook()
    v = wb.active
    v.title = "Version"
    _head(v, ["Item", "Value"], [28, 80])
    for r, (k, val) in enumerate([("Scale version", d["version"]), ("Approved by", None), ("Approval date", None),
                                  ("How to change", "Edit the yellow cells on each tab and update the version above. "
                                   "Every risk memo states the version it used.")], 2):
        v.cell(row=r, column=1, value=k).font = Font(name="Arial", size=10, bold=True)
        c = v.cell(row=r, column=2, value=val)
        c.fill, c.alignment = FILL_INPUT, WRAP
    for name, items in (("Likelihood", d["likelihood"]), ("Magnitude", d["magnitude"])):
        ws = wb.create_sheet(name)
        _head(ws, ["Level", "Definition"], [16, 100])
        for r, (lvl, defn) in enumerate(items, 2):
            ws.cell(row=r, column=1, value=lvl).fill = FILL_INPUT
            c = ws.cell(row=r, column=2, value=defn)
            c.fill, c.alignment = FILL_INPUT, WRAP
    g = wb.create_sheet("Grid")
    mags = [m for m, _ in d["magnitude"]]
    _head(g, ["Likelihood \\ Magnitude"] + mags, [24] + [18] * len(mags))
    for r, (lik, _) in enumerate(d["likelihood"], 2):
        g.cell(row=r, column=1, value=lik).font = Font(name="Arial", size=10, bold=True)
        for cidx, m in enumerate(mags, 2):
            g.cell(row=r, column=cidx, value=d["grid"][(lik, m)]).fill = FILL_INPUT
    g.cell(row=len(d["likelihood"]) + 3, column=1,
           value="The grid informs the rating; it never decides a significant risk on its own (see Significant Risk Criteria).").font = F_NOTE
    s = wb.create_sheet("Significant Risk Criteria")
    _head(s, ["Criterion (a significant risk must meet at least one)"], [100])
    for r, c in enumerate(d["significant_criteria"], 2):
        s.cell(row=r, column=1, value=c).fill = FILL_INPUT
    scale = folder / "Risk_Rating_Scale.xlsx"
    wb.save(scale)
    return profile, scale


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Firm profile and risk rating scale (knowledge/firm/).")
    p.add_argument("--write-defaults", action="store_true", help="(Re)create both files with the product defaults.")
    p.add_argument("--folder", type=Path, default=None)
    a = p.parse_args(argv)
    if a.write_defaults:
        for f in write_defaults(a.folder):
            print(f"Wrote {f}")
    s = load_scale(SCALE if not a.folder else a.folder / "Risk_Rating_Scale.xlsx")
    print(f"Rating scale: {s.version}; {len(s.grid)} grid cells; {len(s.significant_criteria)} significant-risk criteria")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
