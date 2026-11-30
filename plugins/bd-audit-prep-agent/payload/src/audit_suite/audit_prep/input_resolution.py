"""Resolves which files on disk satisfy an engagement's inputs.

io_utils.py owns *parsing* a file once you know its path; this module owns
*finding* the right file in the first place. A tabular input can be one
Excel workbook or one delimited text file per sheet (see resolve_workbook_input). Every input is resolved by exact
configured filename first (today's zero-config behavior), falling back to a
single unambiguous glob match, and only raising when a human genuinely needs
to disambiguate -- at which point the error names exactly what was searched
for and how to fix it (via engagement_config.yaml's `input_files` block, or
--interactive).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .io_utils import TEXT_EXTENSIONS, TextSheets


class MissingInputError(Exception):
    """Raised when a required input file can't be found by its configured
    name, and glob-based discovery couldn't unambiguously find a substitute."""

    def __init__(self, friendly_label: str, configured_name: str, data_dir, candidates: list[str]):
        self.friendly_label = friendly_label
        self.configured_name = configured_name
        self.data_dir = Path(data_dir)
        self.candidates = candidates
        msg = f"Could not find '{friendly_label}' (expected '{configured_name}' in {self.data_dir}). "
        if candidates:
            msg += (f"Found {len(candidates)} possible match(es) but couldn't pick one "
                    f"unambiguously: {candidates}. ")
        else:
            msg += "No similarly-named files were found either. "
        msg += ("Fix by entering the correct filename on the 'Input Files' tab of "
                "Engagement_Settings.xlsx (or under `input_files` in engagement_config.yaml), or re-run with --interactive to be prompted "
                "with any discovered candidates.")
        super().__init__(msg)


class InputFileSetError(Exception):
    """Raised when the files present for an input are contradictory or
    incomplete (an Excel workbook and text files for the same input, two text
    files for one sheet, or a text-file set missing a required sheet). Not
    something --interactive can resolve by picking a filename: a person has
    to decide which files are the real ones."""


@dataclass
class ResolvedInputPaths:
    # Each tabular input is a Path (Excel workbook) or io_utils.TextSheets
    # (one .csv/.txt/.tsv file per sheet).
    trial_balance_and_gl: Path | TextSheets
    subledgers: Path | TextSheets | None  # None = the whole A3 workbook is genuinely absent (optional input)
    prior_year: Path | None  # None = no prior-year workpapers (e.g. first-year audit; optional input)
    confirmations: Path | None  # None = not provided yet, or skipped because confirmations come from --confirmation-source documents instead
    access_log: Path | None  # None = client has no access log to export (optional input)
    pbc_request_list: Path | None  # None = PBC tracking delegated to the suite's dedicated PBC module


def resolve_input_path(data_dir, configured_name: str, glob_patterns: list[str],
                        friendly_label: str, optional: bool = False) -> Path | None:
    data_dir = Path(data_dir)
    exact = data_dir / configured_name
    if exact.exists():
        return exact
    candidates = sorted({p for pat in glob_patterns for p in data_dir.glob(pat)})
    if len(candidates) == 1:
        return candidates[0]
    if optional and not candidates:
        return None
    raise MissingInputError(friendly_label, configured_name, data_dir, [c.name for c in candidates])


def find_text_sheets(data_dir, sheet_names, friendly_label: str) -> dict:
    """Returns {sheet_name: path} for every sheet supplied as its own text file.
    A file is found by the sheet's name plus .csv/.txt/.tsv, or the sheet
    setting may itself be a filename (e.g. `gl_detail_sheet: gl_export.txt`).
    Two text files for one sheet (A2_GL_Detail.csv and A2_GL_Detail.txt) are
    refused rather than picked between."""
    data_dir = Path(data_dir)
    found = {}
    for sheet in sheet_names:
        if Path(sheet).suffix.lower() in TEXT_EXTENSIONS:
            candidates = [data_dir / sheet]
        else:
            candidates = [data_dir / f"{sheet}{ext}" for ext in TEXT_EXTENSIONS]
        existing = [p for p in candidates if p.is_file()]
        if len(existing) > 1:
            raise InputFileSetError(
                f"{friendly_label}: found {len(existing)} text files for sheet '{sheet}' in "
                f"{data_dir}: {[p.name for p in existing]}. Keep only one so it's unambiguous "
                f"which data the audit used.")
        if existing:
            found[sheet] = existing[0]
    return found


def resolve_workbook_input(data_dir, configured_name: str, glob_patterns: list[str],
                           friendly_label: str, sheet_names: list[str], optional: bool = False,
                           require_all_sheets: bool = False):
    """Resolves a tabular input that may be an Excel workbook or one text file
    per sheet. Returns a Path (workbook), a TextSheets, or None (optional and
    absent). Both forms present at once is refused: the two could hold
    different data, and the run must never silently use the wrong one."""
    data_dir = Path(data_dir)
    text_files = find_text_sheets(data_dir, sheet_names, friendly_label)
    if not text_files:
        return resolve_input_path(data_dir, configured_name, glob_patterns, friendly_label, optional)
    workbook = resolve_input_path(data_dir, configured_name, glob_patterns, friendly_label, optional=True)
    if workbook is not None:
        raise InputFileSetError(
            f"{friendly_label}: found both the Excel workbook '{workbook.name}' and text file(s) "
            f"{sorted(p.name for p in text_files.values())} in {data_dir}. Keep only one format "
            f"(move the other out of the folder) so it's unambiguous which data the audit used.")
    missing = [s for s in sheet_names if s not in text_files]
    if require_all_sheets and missing:
        raise InputFileSetError(
            f"{friendly_label}: found {sorted(p.name for p in text_files.values())} but no text file "
            f"for {missing} in {data_dir}. When supplying text files, every sheet needs its own "
            f"file named after the sheet ({' or '.join(missing[0] + e for e in TEXT_EXTENSIONS)}).")
    return TextSheets(data_dir=data_dir, files=text_files)


def resolve_all_inputs(data_dir, config, skip_confirmations: bool = False,
                       skip_pbc: bool = False) -> ResolvedInputPaths:
    f = config.input_files
    return ResolvedInputPaths(
        trial_balance_and_gl=resolve_workbook_input(
            data_dir, f["trial_balance_and_gl_workbook"],
            ["*TrialBalance*GLDetail*.xlsx", "A1*.xlsx"], "Trial Balance & GL Detail workbook",
            [f["trial_balance_sheet"], f["gl_detail_sheet"]], require_all_sheets=True),
        subledgers=resolve_workbook_input(
            data_dir, f["subledgers_workbook"],
            ["*SubLedger*.xlsx", "A3*.xlsx"], "Sub-ledgers workbook",
            list(f["subledger_sheets"].values()), optional=True),
        prior_year=resolve_workbook_input(
            data_dir, f["prior_year_workpapers_workbook"],
            ["*PriorYear*.xlsx", "A5*.xlsx"], "Prior-year workpapers workbook",
            [f["prior_year_sheet"]], optional=True),
        confirmations=None if skip_confirmations else resolve_workbook_input(
            data_dir, f["confirmations_workbook"],
            ["*Confirmation*.xlsx", "A6*.xlsx"], "Confirmations workbook",
            [f["confirmations_sheet"]], optional=True),
        access_log=resolve_workbook_input(
            data_dir, f["access_log_workbook"],
            ["*Access*.xlsx", "A7*.xlsx"], "Access/Activity Log workbook",
            [f["access_log_sheet"]], optional=True),
        pbc_request_list=None if skip_pbc else resolve_input_path(
            data_dir, f["pbc_request_list"],
            ["PBC*.txt", "PBC*.docx", "PBC*.md", "*PBC*"], "PBC Request List"),
    )
