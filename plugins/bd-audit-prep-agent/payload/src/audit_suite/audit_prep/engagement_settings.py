"""Engagement Settings workbook -- the spreadsheet alternative to engagement_config.yaml.

Most audit teams don't edit YAML. This module lets them fill in the same
engagement settings in an ordinary Excel workbook (`Engagement_Settings.xlsx`)
instead: one row per setting, a plain-English explanation next to each, and
dropdowns where the value comes from a fixed list.

Both formats produce the identical raw dict, which io_utils.load_engagement_config
turns into an EngagementConfig -- so the pipeline behaves exactly the same
whichever one an engagement folder contains. An engagement folder must contain
one or the other, never both (see io_utils.find_engagement_config).

Create a blank template, or convert an existing YAML file, with:

    python -m audit_suite.audit_prep.engagement_settings --out Engagement_Settings.xlsx
    python -m audit_suite.audit_prep.engagement_settings --from-yaml data/x/engagement_config.yaml --out data/x/Engagement_Settings.xlsx
"""
from __future__ import annotations

import argparse
import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

SETTINGS_FILENAME = "Engagement_Settings.xlsx"
SETTINGS_SHEET = "Settings"
INPUT_FILES_SHEET = "Input Files"
COLUMN_MAPPING_SHEET = "Column Mapping"


class SettingsWorkbookError(Exception):
    """Raised when the settings workbook is missing a required value or has
    a value that can't be read. The message names every problem row, in plain
    language, so the user knows exactly which cell to fix."""


@dataclass(frozen=True)
class Setting:
    section: str
    label: str
    key: str                  # dotted path into the raw config dict, e.g. "materiality.overall"
    kind: str                 # text | date | amount | percent | integer | list
    required: bool
    help: str
    default: object = None
    choices: tuple = ()


SETTINGS: tuple[Setting, ...] = (
    # --- Engagement ---------------------------------------------------------
    Setting("Engagement", "Engagement ID", "engagement_id", "text", True,
            "Your firm's reference for this audit, e.g. ENG-2025-ABC-001."),
    Setting("Engagement", "Client name", "client_name", "text", True,
            "The client's legal name as it should appear on the workpapers."),
    Setting("Engagement", "Entity ID", "entity_id", "text", True,
            "Short code for the legal entity being audited, e.g. ABC-UK-01."),
    Setting("Engagement", "Country (2-letter code)", "jurisdiction_country", "text", True,
            "Country of the audited entity, as a 2-letter code: BD for Bangladesh (GB, US, CA, IN ...). "
            "It sets the weekend (BD: Friday-Saturday) and the public-holiday calendar."),
    Setting("Engagement", "Financial year start", "fiscal_period_start", "date", True,
            "First day of the year being audited."),
    Setting("Engagement", "Financial year end", "fiscal_period_end", "date", True,
            "Last day of the year being audited."),
    Setting("Engagement", "Compare against", "comparative_period", "text", False,
            "What the variance analysis compares this year's balances to.",
            "PriorYear", ("PriorYear", "Budget", "Both")),
    Setting("Engagement", "Reporting currency", "functional_currency", "text", True,
            "3-letter currency code the ledgers are kept in, e.g. BDT (Bangladesh Taka), USD, GBP."),
    # --- Standards ----------------------------------------------------------
    Setting("Standards", "Auditing standards", "standards_framework", "text", True,
            "Which auditing standards apply. Pick 'ISA-National-Variant' for a country's "
            "own version of ISA (e.g. ISA (UK)) and name it in the next row.",
            None, ("ISA", "ISA-National-Variant", "US-GAAS", "US-PCAOB", "Other")),
    Setting("Standards", "Local standards name", "local_standards_variant", "text", False,
            "Only if you chose ISA-National-Variant above, e.g. 'ISA as adopted in Bangladesh', ISA (UK), CAS, SA.", ""),
    Setting("Standards", "Accounting framework", "accounting_framework", "text", True,
            "The framework the financial statements are prepared under.",
            None, ("IFRS", "IFRS-for-SMEs", "US-GAAP", "Local-GAAP")),
    Setting("Standards", "Workpaper referencing", "workpaper_index_scheme", "text", False,
            "Standard = the usual A-Q workpaper index letters.", "Standard", ("Standard", "FirmCustom")),
    Setting("Standards", "How amounts are signed in the GL", "amount_sign_convention", "text", False,
            "DebitCreditPair = amounts are always positive and a separate D/C column says which side. "
            "Signed = debits positive, credits negative.",
            "DebitCreditPair", ("DebitCreditPair", "Signed")),
    # --- Materiality ----------------------------------------------------------
    Setting("Materiality", "Overall materiality", "materiality.overall", "amount", True,
            "Overall materiality for the financial statements, in the reporting currency."),
    Setting("Materiality", "Performance materiality", "materiality.performance", "amount", True,
            "Performance materiality, in the reporting currency."),
    Setting("Materiality", "Clearly trivial threshold", "materiality.clearly_trivial", "amount", True,
            "Differences below this amount are treated as clearly trivial."),
    # --- Sampling -------------------------------------------------------------
    Setting("Sampling", "Confidence level", "sampling.confidence_level", "percent", False,
            "How confident the sample results need to be, e.g. 95%.", 0.95),
    Setting("Sampling", "Expected error rate", "sampling.expected_error_rate", "percent", False,
            "The error rate you expect to find, usually based on last year's testing, e.g. 1%.", 0.0),
    Setting("Sampling", "Tolerable misstatement (% of performance materiality)",
            "sampling_defaults.tolerable_misstatement_pct_of_performance_materiality", "percent", False,
            "Tolerable misstatement for sampling, as a percentage of performance materiality. "
            "100% = equal to performance materiality.", 1.0),
    Setting("Sampling", "Random seed", "sampling_defaults.random_seed", "integer", False,
            "Any whole number. Re-using the same number reproduces the exact same sample, "
            "so a reviewer can re-perform it. Change it only if you deliberately want a new sample.",
            20260916),
    # --- Confirmations --------------------------------------------------------
    Setting("Confirmations", "Individually significant balance", "confirmations.individually_significant_threshold",
            "amount", False, "Customer/supplier/bank balances at or above this amount are always "
            "selected for confirmation.", 60000),
    # --- Journal entry testing -----------------------------------------------
    Setting("Journal entry testing", "Round-amount test", "je_testing.round_dollar_threshold", "amount", False,
            "Entries that are an exact multiple of this amount are flagged as round-sum entries.", 1000),
    Setting("Journal entry testing", "Large entry with no supporting document",
            "je_testing.large_entry_no_doc_threshold", "amount", False,
            "Entries above this amount with no supporting document reference are flagged.", 25000),
    Setting("Journal entry testing", "Manual entry approval limit", "je_testing.manual_je_approval_threshold",
            "amount", False, "Manual entries above this amount must show an approver.", 15000),
    Setting("Journal entry testing", "Preparers to exclude", "je_testing.allow_listed_preparers", "list", False,
            "User IDs whose postings are routine system postings, not manual entries. "
            "Separate several with a semicolon ( ; ).", []),
    Setting("Journal entry testing", "Descriptions to exclude", "je_testing.allow_listed_descriptions_contains",
            "list", False, "Entries whose description contains any of these phrases are treated as routine. "
            "Separate several with a semicolon ( ; ).", []),
    # --- Variance analysis ----------------------------------------------------
    Setting("Variance analysis", "Flag movements of at least (amount)", "variance_narrative.flag_if_abs_variance_gte",
            "amount", False, "Account movements of this amount or more get a variance explanation.", 50000),
    Setting("Variance analysis", "Flag movements of at least (%)", "variance_narrative.flag_if_pct_variance_gte",
            "percent", False, "Account movements of this percentage or more get a variance explanation.", 0.15),
)

# Friendly names for the file-name overrides (keys match io_utils.DEFAULT_INPUT_FILES).
INPUT_FILE_LABELS: tuple[tuple[str, str], ...] = (
    ("trial_balance_and_gl_workbook", "Trial Balance + GL workbook (file name)"),
    ("trial_balance_sheet", "Trial Balance tab name"),
    ("gl_detail_sheet", "GL Detail tab name"),
    ("subledgers_workbook", "Sub-ledgers workbook (file name)"),
    ("subledger_sheets.AP", "Accounts Payable sub-ledger tab name"),
    ("subledger_sheets.AR", "Accounts Receivable sub-ledger tab name"),
    ("subledger_sheets.FixedAssets", "Fixed Asset register tab name"),
    ("subledger_sheets.Payroll", "Payroll sub-ledger tab name"),
    ("prior_year_workpapers_workbook", "Prior-year workpapers workbook (file name)"),
    ("prior_year_sheet", "Prior-year workpapers tab name"),
    ("confirmations_workbook", "Confirmations workbook (file name)"),
    ("confirmations_sheet", "Confirmations tab name"),
    ("access_log_workbook", "System access log workbook (file name)"),
    ("access_log_sheet", "System access log tab name"),
    ("pbc_request_list", "PBC request list (file name)"),
)

_HEADER_FILL = PatternFill("solid", fgColor="1F3864")
_SECTION_FILL = PatternFill("solid", fgColor="D9E1F2")
_INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_WRAP = Alignment(wrap_text=True, vertical="top")


# ---------------------------------------------------------------------------
# dotted-key helpers
# ---------------------------------------------------------------------------
def _get(raw: dict, dotted: str, default=None):
    node = raw
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def _set(raw: dict, dotted: str, value) -> None:
    parts = dotted.split(".")
    node = raw
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------
def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _parse_value(setting: Setting, v):
    """Converts one cell to the type the config expects. Raises ValueError
    with a plain-English reason on anything it can't read."""
    kind = setting.kind
    if kind == "text":
        return str(v).strip()
    if kind == "date":
        if isinstance(v, dt.datetime):
            return v.date().isoformat()
        if isinstance(v, dt.date):
            return v.isoformat()
        try:
            return dt.date.fromisoformat(str(v).strip()[:10]).isoformat()
        except ValueError:
            raise ValueError(f"'{v}' is not a date -- enter it as a date, e.g. 2025-12-31")
    if kind in ("amount", "integer"):
        text = str(v).replace(",", "").strip() if isinstance(v, str) else v
        try:
            number = float(text)
        except (TypeError, ValueError):
            raise ValueError(f"'{v}' is not a number -- enter digits only, e.g. 145000")
        if kind == "integer":
            if number != int(number):
                raise ValueError(f"'{v}' must be a whole number")
            return int(number)
        return number
    if kind == "percent":
        if isinstance(v, str):
            text = v.strip()
            try:
                return float(text.rstrip("%").strip()) / 100 if text.endswith("%") else float(text)
            except ValueError:
                raise ValueError(f"'{v}' is not a percentage -- enter it like 95%")
        return float(v)
    if kind == "list":
        return [p.strip() for p in str(v).split(";") if p.strip()]
    raise ValueError(f"unknown setting kind '{kind}'")


def read_settings_workbook(path: Path) -> dict:
    """Returns the same raw dict shape yaml.safe_load produces from
    engagement_config.yaml. Every problem found is reported together, so the
    user can fix the workbook in one pass rather than one error per run."""
    path = Path(path)
    wb = openpyxl.load_workbook(path, data_only=True)
    if SETTINGS_SHEET not in wb.sheetnames:
        raise SettingsWorkbookError(
            f"{path.name} has no '{SETTINGS_SHEET}' tab. Start from a fresh template: "
            f"python -m audit_suite.audit_prep.engagement_settings --out {SETTINGS_FILENAME}")

    by_key = {s.key: s for s in SETTINGS}
    by_label = {s.label.strip().lower(): s for s in SETTINGS}
    found: dict[str, tuple[int, object]] = {}
    for row_idx, row in enumerate(wb[SETTINGS_SHEET].iter_rows(min_row=2, values_only=True), start=2):
        row = tuple(row) + (None,) * 5
        label, value, key = row[1], row[2], row[4]
        setting = by_key.get(str(key).strip()) if key else None
        if setting is None and label:
            setting = by_label.get(str(label).strip().lower())
        if setting is not None:
            found[setting.key] = (row_idx, value)

    raw: dict = {}
    problems: list[str] = []
    for s in SETTINGS:
        row_idx, value = found.get(s.key, (None, None))
        where = f"row {row_idx}" if row_idx else "row missing"
        if _blank(value):
            if s.required:
                problems.append(f"'{s.label}' ({where}) is required but empty.")
            elif s.default is not None:
                _set(raw, s.key, s.default)
            continue
        try:
            _set(raw, s.key, _parse_value(s, value))
        except ValueError as e:
            problems.append(f"'{s.label}' ({where}): {e}.")
    if problems:
        raise SettingsWorkbookError(
            f"{path.name} needs fixing before the run can start:\n  - " + "\n  - ".join(problems))

    if INPUT_FILES_SHEET in wb.sheetnames:
        label_to_key = {label.lower(): key for key, label in INPUT_FILE_LABELS}
        for row in wb[INPUT_FILES_SHEET].iter_rows(min_row=2, values_only=True):
            row = tuple(row) + (None,) * 4
            label, value, key = row[0], row[1], row[3]
            key = str(key).strip() if key else label_to_key.get(str(label or "").strip().lower())
            if key and not _blank(value):
                _set(raw.setdefault("input_files", {}), key, str(value).strip())

    if COLUMN_MAPPING_SHEET in wb.sheetnames:
        for row in wb[COLUMN_MAPPING_SHEET].iter_rows(min_row=2, values_only=True):
            row = tuple(row) + (None,) * 3
            loader, expected, actual = row[0], row[1], row[2]
            if _blank(loader) or _blank(expected) or _blank(actual):
                continue
            raw.setdefault("column_mapping", {}).setdefault(str(loader).strip(), {})[
                str(expected).strip()] = str(actual).strip()
    return raw


# ---------------------------------------------------------------------------
# Writing (template generation / YAML conversion / interactive persistence)
# ---------------------------------------------------------------------------
def _display_value(s: Setting, v):
    if v is None:
        return None
    if s.kind == "date":
        return dt.date.fromisoformat(str(v)[:10]) if not isinstance(v, dt.date) else v
    if s.kind == "list":
        return "; ".join(str(x) for x in v) if v else None
    return v


def _write_header(ws, headers, widths):
    ws.append(headers)
    for i, (cell, width) in enumerate(zip(ws[1], widths), start=1):
        cell.fill, cell.font, cell.alignment = _HEADER_FILL, _HEADER_FONT, _WRAP
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = width
    ws.freeze_panes = "A2"


def write_settings_workbook(raw: dict | None, path: Path) -> Path:
    """Writes a settings workbook. raw=None writes a blank template (required
    values empty, optional ones pre-filled with the pipeline's defaults)."""
    from .io_utils import DEFAULT_INPUT_FILES  # local import: io_utils imports this module

    raw = raw or {}
    wb = openpyxl.Workbook()

    # --- Instructions ---------------------------------------------------------
    ws = wb.active
    ws.title = "How to fill this in"
    ws.column_dimensions["A"].width = 110
    lines = [
        ("Engagement Settings", Font(bold=True, size=14)),
        ("This workbook tells the Audit Prep Agent about the engagement: who the client is, which "
         "year is being audited, materiality, and the thresholds each test uses.", None),
        ("", None),
        ("1. Go to the 'Settings' tab and fill in every yellow cell in the 'Your value' column. "
         "Rows marked Required must not be left empty.", None),
        ("2. Optional rows already show a sensible default. Change them only if your engagement "
         "calls for it -- or clear the cell to use the default.", None),
        ("3. Where a cell has a dropdown arrow, pick from the list.", None),
        ("4. 'Input Files' and 'Column Mapping' are only needed if the client's files are named "
         "differently from the standard ones. Leave them empty otherwise.", None),
        ("5. Save this file as 'Engagement_Settings.xlsx' in the engagement's data folder, next to "
         "the client's exports. Don't also keep an engagement_config.yaml in that folder.", None),
        ("", None),
        ("Don't rename the tabs, and don't edit the grey 'Internal key' column -- the tool uses it "
         "to find each setting.", Font(italic=True)),
    ]
    for text, font in lines:
        ws.append([text])
        cell = ws.cell(row=ws.max_row, column=1)
        cell.alignment = Alignment(wrap_text=True)
        if font:
            cell.font = font

    # --- Settings ---------------------------------------------------------------
    ws = wb.create_sheet(SETTINGS_SHEET)
    _write_header(ws, ["Section", "Setting", "Your value", "What this means", "Internal key", "Required?"],
                  [22, 42, 26, 80, 30, 11])
    for s in SETTINGS:
        value = _get(raw, s.key)
        if value is None and not raw:
            value = s.default
        ws.append([s.section, s.label, _display_value(s, value), s.help, s.key,
                   "Required" if s.required else "Optional"])
        r = ws.max_row
        value_cell = ws.cell(row=r, column=3)
        value_cell.fill = _INPUT_FILL
        value_cell.alignment = Alignment(horizontal="left")
        if s.kind == "date":
            value_cell.number_format = "yyyy-mm-dd"
        elif s.kind == "amount":
            value_cell.number_format = "#,##0.00"
        elif s.kind == "percent":
            value_cell.number_format = "0.0%"
        ws.cell(row=r, column=1).fill = _SECTION_FILL
        ws.cell(row=r, column=4).alignment = _WRAP
        ws.cell(row=r, column=5).font = Font(color="808080")
        if s.choices:
            dv = DataValidation(type="list", formula1='"' + ",".join(s.choices) + '"', allow_blank=True,
                                errorStyle="warning", error="Not one of the usual choices -- keep it anyway?")
            ws.add_data_validation(dv)
            dv.add(value_cell)

    # --- Input Files --------------------------------------------------------
    ws = wb.create_sheet(INPUT_FILES_SHEET)
    _write_header(ws, ["What", "Your file / tab name (leave blank for the standard name)",
                       "Standard name", "Internal key"], [44, 48, 40, 30])
    overrides = raw.get("input_files", {})
    for key, label in INPUT_FILE_LABELS:
        ws.append([label, _get(overrides, key), _get(DEFAULT_INPUT_FILES, key), key])
        ws.cell(row=ws.max_row, column=2).fill = _INPUT_FILL
        ws.cell(row=ws.max_row, column=4).font = Font(color="808080")

    # --- Column Mapping -----------------------------------------------------
    ws = wb.create_sheet(COLUMN_MAPPING_SHEET)
    _write_header(ws, ["Data file (loader name)", "Column the tool expects", "Column name in the client's file"],
                  [28, 30, 40])
    for loader, mapping in raw.get("column_mapping", {}).items():
        for expected, actual in mapping.items():
            ws.append([loader, expected, actual])
    ws.append([])
    ws.append(["Only needed if a client export uses different column headings. The run's error "
               "message tells you the exact loader name and expected column to enter here."])
    ws.cell(row=ws.max_row, column=1).font = Font(italic=True, color="808080")

    wb.active = wb.sheetnames.index(SETTINGS_SHEET)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def _export_yaml(engagement_dir: Path, out: Path) -> int:
    import yaml
    from audit_suite.audit_prep.io_utils import find_engagement_config
    src = find_engagement_config(engagement_dir)
    if src.suffix.lower() == ".xlsx":
        raw = read_settings_workbook(src)
    else:
        raw = yaml.safe_load(src.read_text(encoding="utf-8"))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    header = f"# Exported from {src.name} by audit_suite.audit_prep.engagement_settings. Change {src.name}, not this file."
    out.write_text(header + "\n" + yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    print(f"Wrote {out}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Create an Engagement Settings workbook (the Excel alternative to engagement_config.yaml).")
    parser.add_argument("--out", type=Path, default=Path(SETTINGS_FILENAME),
                        help=f"Where to write the workbook (default: {SETTINGS_FILENAME}).")
    parser.add_argument("--from-yaml", type=Path, default=None,
                        help="Pre-fill the workbook from an existing engagement_config.yaml.")
    parser.add_argument("--export-yaml-from", type=Path, default=None, metavar="ENGAGEMENT_DIR",
                        help="Instead: read the settings in ENGAGEMENT_DIR (Engagement_Settings.xlsx or "
                             "engagement_config.yaml) and write them to --out as YAML, for other modules.")
    args = parser.parse_args(argv)
    if args.export_yaml_from:
        return _export_yaml(args.export_yaml_from, args.out)
    raw = None
    if args.from_yaml:
        import yaml
        with open(args.from_yaml, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    write_settings_workbook(raw, args.out)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
