"""Input loaders for the Audit Prep Agent.

Each loader reads one input from the io-spec (A1-A9) and returns model
objects. Column headers are matched case-insensitively with light fuzzy
normalization (spaces/underscores interchangeable) so the loader tolerates
minor header drift from different ERP exports -- it does not assume the
exact header strings this project's own generator used.

Every tabular input can be an Excel workbook (.xlsx) or delimited text: one
.csv/.txt/.tsv file per sheet, named after the sheet (e.g. A2_GL_Detail.csv),
comma-, tab-, pipe- or semicolon-separated. input_resolution.py decides which
files make up an input; this module reads either form into the same rows.
"""
from __future__ import annotations

import codecs
import csv
import datetime as dt
import io
import re
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import openpyxl
import yaml

from .engagement_settings import SETTINGS_FILENAME, SettingsWorkbookError, read_settings_workbook
from .models import (
    Account, GLEntry, SubledgerItem, ConfirmationRecord, AccessLogRow, EngagementConfig,
)

# Default filenames/sheet names for a v1-shaped engagement folder. Every key can
# be overridden per-engagement via engagement_config.yaml's `input_files` block
# so a differently-named client export needs a config change, not a code change.
DEFAULT_INPUT_FILES = {
    "trial_balance_and_gl_workbook": "A1_A2_TrialBalance_and_GLDetail.xlsx",
    "trial_balance_sheet": "A1_Trial_Balance",
    "gl_detail_sheet": "A2_GL_Detail",
    "subledgers_workbook": "A3_SubLedgers.xlsx",
    "subledger_sheets": {
        "AP": "AP_SubLedger",
        "AR": "AR_SubLedger",
        "FixedAssets": "FixedAssets_Register",
        "Payroll": "Payroll_SubLedger",
    },
    "prior_year_workpapers_workbook": "A5_PriorYear_Workpapers.xlsx",
    "prior_year_sheet": "A5_PriorYear_Workpapers",
    "confirmations_workbook": "A6_Bank_AR_AP_Confirmations.xlsx",
    "confirmations_sheet": "A6_Confirmations",
    "access_log_workbook": "A7_Access_Activity_Log.xlsx",
    "access_log_sheet": "A7_Access_Activity_Log",
    "pbc_request_list": "PBC_Request_List.txt",
}


class SchemaMismatchError(Exception):
    """Raised when a required column isn't found in a source file, even after
    any configured column_mapping is applied. Always states the loader, the
    missing column, and every column actually found, per the 'every flag names
    its reason' principle."""

    def __init__(self, loader_name: str, sheet_name: str, expected_column: str,
                 available_columns, path):
        self.loader_name = loader_name
        self.sheet_name = sheet_name
        self.expected_column = expected_column
        self.available_columns = list(available_columns)
        self.path = Path(path)
        super().__init__(
            f"Column '{expected_column}' expected by the '{loader_name}' loader was not found "
            f"in sheet '{sheet_name}' of {self.path.name}. Available columns: {self.available_columns}. "
            f"This usually means the client's export uses a different header name than expected. "
            f"Fix by adding a `column_mapping.{loader_name}.{expected_column}: <actual source column name>` "
            f"entry to engagement_config.yaml (or a row on the 'Column Mapping' tab of "
            f"Engagement_Settings.xlsx), or re-run with --interactive to be prompted for the mapping."
        )


class InputDataError(Exception):
    """Raised when a cell value can't be read as the type its column needs
    (an amount that isn't a number, a date in an ambiguous format, ...).
    Names the file, sheet, spreadsheet row and offending value so a reviewer
    can go straight to the cell -- the loader never guesses or skips the row."""

    def __init__(self, path, sheet_name: str, row_number: int, detail: str):
        self.path = Path(path)
        self.sheet_name = sheet_name
        self.row_number = row_number
        super().__init__(f"{self.path.name}, sheet '{sheet_name}', row {row_number}: {detail}")


def _norm(s: str) -> str:
    return str(s).strip().lower().replace(" ", "_").replace("-", "_")


def _apply_column_mapping(row: dict, mapping: dict | None) -> dict:
    """mapping: {expected_internal_name: actual_source_column_name}. Copies
    row[actual] to row[expected] wherever the actual (normalized) source column
    is present, so existing strict lookups on the expected name are satisfied
    without every loader needing its own remapping logic."""
    if not mapping:
        return row
    out = dict(row)
    for expected, actual in mapping.items():
        actual_n = _norm(actual)
        if actual_n in row:
            out[_norm(expected)] = row[actual_n]
    return out


def _require(row: dict, key: str, *, loader_name: str, sheet_name: str, path):
    if key not in row:
        raise SchemaMismatchError(loader_name, sheet_name, key, sorted(row.keys()), path)
    return row[key]


TEXT_EXTENSIONS = (".csv", ".txt", ".tsv")
_DELIMITER_NAMES = {",": "comma", "\t": "tab", "|": "pipe", ";": "semicolon"}


@dataclass
class TextSheets:
    """Stands in for an Excel workbook when the client exported each sheet as
    its own delimited text file. `files` maps each configured sheet name to
    the file holding it; a sheet with no file is simply absent."""
    data_dir: Path
    files: dict

    @property
    def sheetnames(self) -> list[str]:
        return list(self.files)


def sheet_file(source, sheet_name: str) -> Path:
    """The concrete file holding `sheet_name`: the workbook itself for Excel,
    or that sheet's own text file."""
    if isinstance(source, TextSheets):
        if sheet_name not in source.files:
            raise KeyError(f"No text file found for sheet '{sheet_name}' in {source.data_dir} "
                           f"(expected {' or '.join(sheet_name + e for e in TEXT_EXTENSIONS)}).")
        return source.files[sheet_name]
    return Path(source)


def _read_sheet_rows(path: Path, sheet_name: str,
                     column_mapping: dict | None = None) -> list[tuple[int, dict]]:
    """Returns (spreadsheet_row_number, row_dict) pairs. Reads the whole sheet
    and closes the workbook before returning: a read-only openpyxl workbook
    otherwise holds its file handle open, which on Windows/OneDrive locks the
    client's export until the process exits. A .csv/.txt/.tsv path is read as
    delimited text instead (`sheet_name` then only labels error messages)."""
    path = Path(path)
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return _rows_to_dicts(path, sheet_name, _read_text_table(path, sheet_name), column_mapping)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        if sheet_name not in wb.sheetnames:
            raise KeyError(f"Sheet '{sheet_name}' not found in {path.name}. "
                            f"Available sheets: {wb.sheetnames}")
        rows = enumerate(wb[sheet_name].iter_rows(values_only=True), start=1)
        return _rows_to_dicts(path, sheet_name, rows, column_mapping)
    finally:
        wb.close()


def _rows_to_dicts(path: Path, sheet_name: str, numbered_rows,
                   column_mapping: dict | None) -> list[tuple[int, dict]]:
    """Shared by the Excel and text readers: first row is the header, blank
    rows are skipped, duplicate headers are refused."""
    numbered_rows = iter(numbered_rows)
    first = next(numbered_rows, None)
    if first is None:
        raise InputDataError(path, sheet_name, 1, "the sheet is empty -- expected a header row.")
    raw_header = first[1]
    # Unlabelled columns (typically trailing blanks in an ERP export) are dropped.
    header = [_norm(h) if h not in (None, "") else None for h in raw_header]
    labelled = [h for h in header if h]
    dupes = sorted({h for h in labelled if labelled.count(h) > 1})
    if dupes:
        raise InputDataError(
            path, sheet_name, 1,
            f"duplicate column header(s) {dupes} (after ignoring case/spaces/underscores). "
            f"Rename or remove one so it's unambiguous which column holds the data.")
    out = []
    for row_number, r in numbered_rows:
        if r is None or all(v in (None, "") for v in r):
            continue
        row = {h: v for h, v in zip(header, r) if h}
        out.append((row_number, _apply_column_mapping(row, column_mapping)))
    return out


def _decode_text_file(path: Path, sheet_name: str) -> str:
    """UTF-8 (with or without BOM) or UTF-16 with BOM (Excel's 'Unicode Text'
    export). Anything else is refused rather than guessed: a wrong guess
    garbles names and descriptions without any visible error."""
    raw = path.read_bytes()
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        line = raw[:e.start].count(b"\n") + 1
        raise InputDataError(
            path, sheet_name, line,
            f"the file isn't UTF-8 text (byte 0x{raw[e.start]:02X} can't be read). It was probably "
            f"saved in an older Windows encoding. Re-save it as UTF-8 -- in Excel: "
            f"Save As > 'CSV UTF-8 (Comma delimited)'.") from None


def _detect_delimiter(path: Path, sheet_name: str, header_line: str) -> str:
    """Picks the separator that splits the header row into the most columns.
    A tie, or no separator at all, is refused rather than guessed."""
    counts = {d: len(next(csv.reader([header_line], delimiter=d))) for d in _DELIMITER_NAMES}
    best = max(counts.values())
    winners = [d for d, n in counts.items() if n == best]
    if best < 2:
        raise InputDataError(
            path, sheet_name, 1,
            "couldn't find a column separator in the header row -- expected columns separated "
            "by commas, tabs, pipes (|) or semicolons.")
    if len(winners) > 1:
        names = " and ".join(_DELIMITER_NAMES[d] for d in winners)
        raise InputDataError(
            path, sheet_name, 1,
            f"the header row splits into {best} columns on both {names}, so it's unclear which "
            f"separates the columns. Re-export using a single separator.")
    return winners[0]


def _read_text_table(path: Path, sheet_name: str) -> list[tuple[int, tuple]]:
    """Reads a delimited text file into numbered rows (header = row 1, as it
    would appear if opened in Excel). Empty cells become None so blanks behave
    exactly as they do in a workbook. A row with more values than the header
    has columns is refused -- it almost always means an unquoted separator
    inside a value has shifted every column after it."""
    text = _decode_text_file(path, sheet_name)
    header_line = text.splitlines()[0] if text.strip() else ""
    if not header_line.strip():
        raise InputDataError(path, sheet_name, 1, "the file is empty or its first line is blank "
                                                  "-- expected a header row on line 1.")
    delimiter = _detect_delimiter(path, sheet_name, header_line)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    out = []
    width = None
    try:
        for row_number, values in enumerate(reader, start=1):
            if width is None:
                width = len(values)
            if len(values) > width:
                if any(v.strip() for v in values[width:]):
                    raise InputDataError(
                        path, sheet_name, row_number,
                        f"this row has {len(values)} values but the header has {width} columns. "
                        f"Usually a value (e.g. a description) contains an unquoted "
                        f"{_DELIMITER_NAMES[delimiter]}; put that value in double quotes or re-export.")
                values = values[:width]
            values = values + [""] * (width - len(values))
            out.append((row_number, tuple(v if v.strip() else None for v in values)))
    except csv.Error as e:
        raise InputDataError(path, sheet_name, reader.line_num,
                             f"the file couldn't be read as delimited text: {e}.") from None
    return out


_EXCEL_EPOCH = dt.date(1899, 12, 30)
_TEXT_DATE_FORMATS = ("%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%d-%B-%Y", "%b %d %Y", "%B %d %Y")


def _to_date(v) -> dt.date | None:
    """Accepts real dates, ISO strings, Excel serial numbers and month-name
    text ("31 Dec 2025"). Numeric slash/dot dates like 03/04/2025 are refused:
    they mean different days in UK and US exports, and guessing would put
    entries in the wrong period."""
    if v in (None, ""):
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 1 <= v < 2958466:  # Excel's valid serial range (1900-01-01 .. 9999-12-31)
            return _EXCEL_EPOCH + dt.timedelta(days=int(v))
        raise ValueError(f"{v!r} is not a valid date")
    s = str(v).strip()
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        pass
    cleaned = s.replace(",", " ")
    cleaned = " ".join(cleaned.split())
    for fmt in _TEXT_DATE_FORMATS:
        try:
            return dt.datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"{s!r} is not a recognised date -- use YYYY-MM-DD (e.g. 2025-12-31), "
        f"a real Excel date, or a month name (e.g. 31 Dec 2025)")


_CURRENCY_SYMBOLS = "£$€¥৳"
_THOUSANDS = re.compile(r"\d{1,3}(,\d{3})+(\.\d*)?")
# Bangladeshi / South Asian (lakh-crore) grouping: 12,34,567.00 = 1,234,567.00.
_LAKH = re.compile(r"\d{1,2}(,\d{2})*,\d{3}(\.\d*)?")
# Currency words BD exports put before or after the amount: "Tk 1,250", "BDT 1,250", "1,250 Tk."
_CURRENCY_WORDS = re.compile(r"^(?:BDT|Tk\.?|Taka)\s*|\s*(?:BDT|Tk\.?|Taka)$", re.IGNORECASE)


def _to_float(v, default=0.0) -> float:
    """Accepts numbers and the text forms ERP exports commonly produce:
    thousands separators, currency symbols, and accounting-style negatives
    "(1,234.56)" or trailing-minus "1234.56-". Anything else is refused."""
    if v in (None, ""):
        return default
    if isinstance(v, bool):
        raise ValueError(f"{v!r} is not an amount")
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s == "":
        return default
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative, s = True, s[1:-1].strip()
    elif s.endswith("-"):
        negative, s = True, s[:-1].strip()
    s = _CURRENCY_WORDS.sub("", s).strip()
    s = s.strip(_CURRENCY_SYMBOLS).strip()
    if s.startswith("(") and s.endswith(")") and not negative:   # "Tk (1,250)", "৳(5,00,000)"
        negative, s = True, s[1:-1].strip()
    s = s.strip(_CURRENCY_SYMBOLS).replace(" ", "")
    if s.startswith("-") and s[1:2] in tuple(_CURRENCY_SYMBOLS):
        s = "-" + s[2:]
    if "," in s:
        if not (_THOUSANDS.fullmatch(s.lstrip("+-")) or _LAKH.fullmatch(s.lstrip("+-"))):
            raise ValueError(
                f"{v!r} has a comma that isn't a thousands separator. If it's a decimal comma "
                f"(e.g. 1234,56) re-export with a full stop as the decimal point -- the tool "
                f"won't guess, as reading it wrongly would change the amount 100-fold")
        s = s.replace(",", "")
    try:
        f = float(s)
    except ValueError:
        raise ValueError(f"{v!r} is not a number") from None
    if f != f or f in (float("inf"), float("-inf")):
        raise ValueError(f"{v!r} is not a finite number")
    return -f if negative else f


def _to_id(v) -> str:
    """Account numbers / IDs: Excel often stores 1000 as the float 1000.0,
    which would otherwise become the string '1000.0' and silently fail to
    match the same account read as text elsewhere."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _row_value(row: dict, key: str, convert, *, required: bool, loader_name: str,
               sheet_name: str, path, row_number: int):
    """Fetches and converts one cell, turning a conversion failure into an
    InputDataError that names the column and row."""
    if required:
        raw = _require(row, key, loader_name=loader_name, sheet_name=sheet_name, path=path)
    else:
        raw = row.get(key)
    try:
        return convert(raw)
    except ValueError as e:
        raise InputDataError(path, sheet_name, row_number, f"column '{key}': {e}") from None


# ---------------------------------------------------------------------------
# A9 Engagement Configuration
# ---------------------------------------------------------------------------
def _merge_input_files(raw_input_files: dict) -> dict:
    """Merge an engagement's `input_files` overrides onto DEFAULT_INPUT_FILES,
    so an engagement folder that omits the block entirely gets exactly today's
    hardcoded filenames -- zero-change for every existing engagement."""
    merged = dict(DEFAULT_INPUT_FILES)
    merged.update({k: v for k, v in raw_input_files.items() if k != "subledger_sheets"})
    merged["subledger_sheets"] = {
        **DEFAULT_INPUT_FILES["subledger_sheets"],
        **raw_input_files.get("subledger_sheets", {}),
    }
    return merged


YAML_CONFIG_FILENAME = "engagement_config.yaml"


def find_engagement_config(data_dir: Path) -> Path:
    """Returns the engagement folder's settings file: either the Excel
    Engagement_Settings.xlsx (for non-technical users) or engagement_config.yaml.
    Having both is refused rather than silently picking one -- the two could
    disagree on materiality, and a run must never use the wrong numbers."""
    data_dir = Path(data_dir)
    xlsx = data_dir / SETTINGS_FILENAME
    yml = data_dir / YAML_CONFIG_FILENAME
    if xlsx.exists() and yml.exists():
        raise SettingsWorkbookError(
            f"{data_dir} contains both {SETTINGS_FILENAME} and {YAML_CONFIG_FILENAME}. "
            f"Keep only the one you maintain (move or delete the other) so there is a single "
            f"source of truth for materiality and thresholds.")
    if xlsx.exists():
        return xlsx
    if yml.exists():
        return yml
    raise SettingsWorkbookError(
        f"No engagement settings found in {data_dir}. Add an {SETTINGS_FILENAME} "
        f"(create a blank one with: python -m audit_suite.audit_prep.engagement_settings "
        f"--out \"{xlsx}\") or an {YAML_CONFIG_FILENAME}.")


def load_engagement_config(path: Path) -> EngagementConfig:
    """Loads either settings format. `path` may be the settings file itself
    or the engagement folder (in which case find_engagement_config picks it)."""
    path = Path(path)
    if path.is_dir():
        path = find_engagement_config(path)
    if path.suffix.lower() == ".xlsx":
        raw = read_settings_workbook(path)
    else:
        with open(path, encoding="utf-8") as f:
            try:
                raw = yaml.safe_load(f)
            except yaml.YAMLError as e:
                raise SettingsWorkbookError(f"{path.name} is not valid YAML: {e}") from None
    if not isinstance(raw, dict):
        raise SettingsWorkbookError(f"{path.name} is empty or not a settings mapping.")
    missing = [k for k in _REQUIRED_SETTINGS if raw.get(k) in (None, "")]
    if missing:
        raise SettingsWorkbookError(
            f"{path.name} is missing required setting(s): {missing}. Every engagement must "
            f"state these explicitly -- the tool never assumes them.")
    try:
        config = _config_from_raw(raw)
    except (ValueError, TypeError, AttributeError) as e:
        raise SettingsWorkbookError(f"{path.name} has an invalid setting value: {e}") from None
    problems = _config_problems(config)
    if problems:
        raise SettingsWorkbookError(
            f"{path.name} has inconsistent settings:\n  - " + "\n  - ".join(problems))
    return config


_REQUIRED_SETTINGS = ("engagement_id", "client_name", "jurisdiction_country",
                      "fiscal_period_start", "fiscal_period_end", "standards_framework",
                      "accounting_framework", "functional_currency", "entity_id")


def _config_problems(c: EngagementConfig) -> list[str]:
    """Sanity checks on values that would otherwise produce a plausible-looking
    but wrong binder (e.g. a sample sized off a performance materiality larger
    than overall materiality). Each message says what's wrong in audit terms."""
    p = []
    if c.fiscal_period_end <= c.fiscal_period_start:
        p.append(f"fiscal_period_end ({c.fiscal_period_end}) must be after "
                 f"fiscal_period_start ({c.fiscal_period_start}).")
    if c.overall_materiality <= 0:
        p.append(f"overall materiality must be greater than zero (got {c.overall_materiality:g}).")
    if not 0 < c.performance_materiality <= c.overall_materiality:
        p.append(f"performance materiality ({c.performance_materiality:g}) must be greater than zero "
                 f"and no more than overall materiality ({c.overall_materiality:g}).")
    if not 0 <= c.clearly_trivial_threshold <= c.performance_materiality:
        p.append(f"clearly trivial threshold ({c.clearly_trivial_threshold:g}) must be between zero "
                 f"and performance materiality ({c.performance_materiality:g}).")
    if not 0 < c.confidence_level < 1:
        p.append(f"sampling confidence level must be between 0 and 1, e.g. 0.95 (got {c.confidence_level:g}).")
    if not 0 <= c.expected_error_rate < 1:
        p.append(f"expected error rate must be between 0 and 1 (got {c.expected_error_rate:g}).")
    for label, v in [("je_testing.round_dollar_threshold", c.je_round_dollar_threshold),
                     ("je_testing.large_entry_no_doc_threshold", c.je_large_entry_no_doc_threshold),
                     ("je_testing.manual_je_approval_threshold", c.je_manual_approval_threshold),
                     ("variance_narrative.flag_if_abs_variance_gte", c.variance_flag_abs),
                     ("variance_narrative.flag_if_pct_variance_gte", c.variance_flag_pct),
                     ("confirmations.individually_significant_threshold",
                      c.confirmations_individually_significant_threshold)]:
        if v < 0:
            p.append(f"{label} must not be negative (got {v:g}).")
    if c.je_round_dollar_threshold == 0:
        p.append("je_testing.round_dollar_threshold must be greater than zero -- every amount "
                 "is a multiple of zero, so every entry would be flagged.")
    if not 0 < c.sampling_tolerable_misstatement_pct <= 1:
        p.append("sampling_defaults.tolerable_misstatement_pct_of_performance_materiality must be "
                 f"between 0 and 1 (got {c.sampling_tolerable_misstatement_pct:g}).")
    return p


def _config_from_raw(raw: dict) -> EngagementConfig:
    mat = raw.get("materiality", {})
    samp = raw.get("sampling", {})
    je = raw.get("je_testing", {})
    samp_def = raw.get("sampling_defaults", {})
    var = raw.get("variance_narrative", {})
    conf = raw.get("confirmations", {})
    return EngagementConfig(
        engagement_id=raw["engagement_id"],
        client_name=raw["client_name"],
        jurisdiction_country=raw["jurisdiction_country"],
        fiscal_period_start=_to_date(raw["fiscal_period_start"]),
        fiscal_period_end=_to_date(raw["fiscal_period_end"]),
        comparative_period=raw.get("comparative_period", "PriorYear"),
        standards_framework=raw["standards_framework"],
        local_standards_variant=raw.get("local_standards_variant", ""),
        accounting_framework=raw["accounting_framework"],
        overall_materiality=_to_float(mat.get("overall")),
        performance_materiality=_to_float(mat.get("performance")),
        clearly_trivial_threshold=_to_float(mat.get("clearly_trivial")),
        confidence_level=_to_float(samp.get("confidence_level"), 0.95),
        expected_error_rate=_to_float(samp.get("expected_error_rate"), 0.0),
        functional_currency=raw["functional_currency"],
        workpaper_index_scheme=raw.get("workpaper_index_scheme", "Standard"),
        amount_sign_convention=raw.get("amount_sign_convention", "DebitCreditPair"),
        entity_id=raw["entity_id"],
        je_round_dollar_threshold=_to_float(je.get("round_dollar_threshold"), 1000.0),
        je_large_entry_no_doc_threshold=_to_float(je.get("large_entry_no_doc_threshold"), 25000.0),
        je_manual_approval_threshold=_to_float(je.get("manual_je_approval_threshold"), 15000.0),
        je_allow_listed_preparers=tuple(je.get("allow_listed_preparers", [])),
        je_allow_listed_description_substrings=tuple(je.get("allow_listed_descriptions_contains", [])),
        sampling_tolerable_misstatement_pct=_to_float(
            samp_def.get("tolerable_misstatement_pct_of_performance_materiality"), 1.0),
        sampling_random_seed=int(samp_def.get("random_seed", 20260916)),
        variance_flag_abs=_to_float(var.get("flag_if_abs_variance_gte"), 50000.0),
        variance_flag_pct=_to_float(var.get("flag_if_pct_variance_gte"), 0.15),
        confirmations_individually_significant_threshold=_to_float(
            conf.get("individually_significant_threshold"), 60000.0),
        input_files=_merge_input_files(raw.get("input_files", {})),
        column_mapping=raw.get("column_mapping", {}),
    )


# ---------------------------------------------------------------------------
# A1 Trial Balance
# ---------------------------------------------------------------------------
def _text(v) -> str:
    return "" if v is None else str(v).strip()


def load_trial_balance(path: Path, sheet_name: str = "A1_Trial_Balance",
                        column_mapping: dict | None = None) -> list[Account]:
    path = sheet_file(path, sheet_name)
    out = []
    kw = dict(loader_name="trial_balance", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, **kw)
        out.append(Account(
            account_number=get("account_number", _to_id, required=True),
            account_name=get("account_name", _text, required=True),
            account_type=get("account_type", _text, required=True),
            workpaper_index=get("workpaper_index", _text, required=True),
            ending_balance=get("ending_balance", _to_float, required=True),
            prior_period_balance=get("prior_period_balance", _to_float, required=True),
            currency=get("currency", _text, required=False),
            entity_id=get("entity_id", _text, required=False),
        ))
    return out


# ---------------------------------------------------------------------------
# A2 GL Detail
# ---------------------------------------------------------------------------
_DEBIT_CREDIT = {"D": "D", "DR": "D", "DEBIT": "D", "C": "C", "CR": "C", "CREDIT": "C"}


def load_gl_detail(path: Path, sheet_name: str = "A2_GL_Detail",
                    column_mapping: dict | None = None) -> list[GLEntry]:
    path = sheet_file(path, sheet_name)
    out = []
    kw = dict(loader_name="gl_detail", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, **kw)
        posting_date = get("posting_date", _to_date, required=True)
        if posting_date is None:
            raise InputDataError(path, sheet_name, row_number, "column 'posting_date' is blank.")
        dc_raw = get("debit_credit", _text, required=True).upper()
        if dc_raw not in _DEBIT_CREDIT:
            raise InputDataError(
                path, sheet_name, row_number,
                f"column 'debit_credit' is {dc_raw!r} -- expected D or C (or Dr/Cr, Debit/Credit).")
        out.append(GLEntry(
            entry_id=get("entry_id", _to_id, required=True),
            account_number=get("account_number", _to_id, required=True),
            posting_date=posting_date,
            effective_date=get("effective_date", _to_date, required=False),
            amount=get("amount", _to_float, required=True),
            debit_credit=_DEBIT_CREDIT[dc_raw],
            description=get("description", _text, required=False),
            prepared_by=get("prepared_by", _text, required=False),
            approved_by=get("approved_by", _text, required=False),
            source_module=get("source_module", _text, required=False),
            supporting_doc_ref=get("supporting_doc_ref", _text, required=False),
        ))
    return out


# ---------------------------------------------------------------------------
# A3 Sub-ledgers
# ---------------------------------------------------------------------------
_SUBLEDGER_KNOWN_COLUMNS = {"sub_ledger_type", "item_id", "gl_account_number", "amount",
                            "transaction_date", "counterparty", "status", "aging_bucket"}
_SUBLEDGER_AMOUNT_EXTRAS = ("cost", "accumulated_depreciation", "net_book_value")


def load_subledger(path: Path, sheet_name: str,
                   column_mapping: dict | None = None) -> list[SubledgerItem]:
    path = sheet_file(path, sheet_name)
    out = []
    kw = dict(loader_name="subledger", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, required=False, **kw)
        extra = {k: v for k, v in row.items() if k not in _SUBLEDGER_KNOWN_COLUMNS}
        # Fixed-asset amounts that Module 4 sums: converted here so text exports
        # ("£1,234", "(500)") read the same as Excel numbers, and a bad value
        # names its row instead of failing later inside the reconciliation.
        for key in _SUBLEDGER_AMOUNT_EXTRAS:
            if extra.get(key) not in (None, ""):
                extra[key] = get(key, _to_float)
        out.append(SubledgerItem(
            sub_ledger_type=get("sub_ledger_type", _text),
            item_id=get("item_id", _to_id),
            gl_account_number=get("gl_account_number", _to_id),
            amount=get("amount", _to_float),
            transaction_date=get("transaction_date", _to_date),
            counterparty=get("counterparty", _text),
            status=get("status", _text),
            aging_bucket=get("aging_bucket", _text),
            extra={k: v for k, v in extra.items() if v not in (None, "")},
        ))
    return out


def load_all_subledgers(path: Path, sheet_names: dict | None = None,
                        column_mapping: dict | None = None) -> tuple[dict[str, list[SubledgerItem]], list[str]]:
    """Loads each of the 4 sub-ledgers independently. Per io-spec.md, A3 is
    'optional per sub-ledger' -- a sheet genuinely missing from the workbook
    degrades that one sub-ledger to an empty list plus a logged gap, rather
    than failing the entire A3 load over one absent sheet."""
    sheet_names = sheet_names or DEFAULT_INPUT_FILES["subledger_sheets"]
    if isinstance(path, TextSheets):
        available = set(path.sheetnames)
    else:
        wb = openpyxl.load_workbook(path, read_only=True)
        try:
            available = set(wb.sheetnames)
        finally:
            wb.close()
    out: dict[str, list[SubledgerItem]] = {}
    gaps: list[str] = []
    for ledger, sheet in sheet_names.items():
        if sheet in available:
            out[ledger] = load_subledger(path, sheet, column_mapping)
        else:
            out[ledger] = []
            where = (f"no {sheet}.csv/.txt/.tsv file in {Path(path.data_dir).name}"
                     if isinstance(path, TextSheets) else f"not found in {Path(path).name}")
            gaps.append(
                f"{ledger} sub-ledger sheet '{sheet}' {where} -- "
                f"degraded to zero items. Confirm with the client whether this sub-ledger "
                f"genuinely doesn't apply to this engagement or the export was incomplete."
            )
    return out, gaps


# ---------------------------------------------------------------------------
# A5 Prior-year workpapers (narratives keyed by account number)
# ---------------------------------------------------------------------------
def load_prior_year_narratives(path: Path, sheet_name: str = "A5_PriorYear_Workpapers",
                               column_mapping: dict | None = None) -> dict[str, str]:
    path = sheet_file(path, sheet_name)
    out = {}
    kw = dict(loader_name="prior_year", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, **kw)
        narrative = get("prior_period_narrative", _text, required=False)
        if narrative:
            out[get("account_number", _to_id, required=True)] = narrative
    return out


# ---------------------------------------------------------------------------
# A6 Confirmations
# ---------------------------------------------------------------------------
def load_confirmations(path: Path, sheet_name: str = "A6_Confirmations",
                        column_mapping: dict | None = None) -> list[ConfirmationRecord]:
    path = sheet_file(path, sheet_name)
    out = []
    kw = dict(loader_name="confirmations", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, **kw)
        out.append(ConfirmationRecord(
            document_type=get("document_type", _text, required=True),
            counterparty=get("counterparty", _text, required=True),
            stated_balance=get("stated_balance", _to_float, required=True),
            as_of_date=get("as_of_date", _to_date, required=False),
            response_type=get("response_type", _text, required=False),
            confirmation_protocol=get("confirmation_protocol", _text, required=False),
            note=get("note", _text, required=False),
        ))
    return out


# ---------------------------------------------------------------------------
# A7 Access / Activity Log
# ---------------------------------------------------------------------------
def load_access_log(path: Path, sheet_name: str = "A7_Access_Activity_Log",
                    column_mapping: dict | None = None) -> list[AccessLogRow]:
    path = sheet_file(path, sheet_name)
    out = []
    kw = dict(loader_name="access_log", sheet_name=sheet_name, path=path)
    for row_number, row in _read_sheet_rows(path, sheet_name, column_mapping):
        get = partial(_row_value, row, row_number=row_number, required=False, **kw)
        out.append(AccessLogRow(
            user_id=get("user_id", _to_id),
            name=get("name", _text),
            role=get("role", _text),
            permission_scope=get("permission_scope", _text),
            action_timestamp=get("action_timestamp", _text),
            action_type=get("action_type", _text),
            action_detail=get("action_detail", _text),
            sod_flag=get("sod_flag", _text),
        ))
    return out


# ---------------------------------------------------------------------------
# A4 PBC Request List (free text -> line items). Deterministic regex parser
# tuned for the common "N. Item text -- due YYYY-MM-DD" firm-template shape;
# see pbc_tracker.py for where an LLM-assisted parser would plug in for
# firm templates this regex doesn't fit.
# ---------------------------------------------------------------------------
def load_pbc_raw_text(path: Path) -> str:
    """The PBC request list as plain text. Accepts a Word document (.docx), as a firm usually
    sends it, or a text file (.txt / .md)."""
    path = Path(path)
    if path.suffix.lower() == ".docx":
        from docx import Document
        doc = Document(str(path))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            lines += [" | ".join(c.text for c in row.cells) for row in table.rows]
        return "\n".join(lines)
    return path.read_text(encoding="utf-8")
