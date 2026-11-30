"""
Shared helpers for every business-review script: path resolution, input discovery, tab loading,
category matching, period/date detection, and safe file writes.

Every script imports this instead of hardcoding folder paths, so the pipeline works from any working
directory and always honours config/data-paths.json.

Folder layout: one folder per client (or test dataset) under the data root, each with its own Input and
Output subfolders -- <google_drive_root>/<active_client>/Input and .../Output. The client is chosen by
`active_client` in the config, overridden for one run by the BR_CLIENT environment variable.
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

import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "data-paths.json")


def safe_console():
    """Never crash on printing: a Windows console or pipe in cp1252 cannot encode Bangla text, the minus sign (U+2212)
    or symbols such as the gear used in manifests. Keep the stream's encoding (so a caller reading the pipe decodes it
    the way it expects) but replace characters it cannot encode instead of raising UnicodeEncodeError."""
    for stream in (sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc and enc != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except (ValueError, OSError):  # a closed or detached stream
                pass


safe_console()   # every script imports brlib, so this covers them all

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}  # a scanned / photographed TB, read by OCR
INPUT_EXTS = {".xlsx", ".xlsm", ".xls", ".csv", ".docx", ".pdf", ".pptx", ".xml"} | IMAGE_EXTS  # .xml = Tally export
# Excel lock files, Drive/OS cruft, and half-synced temp files must never be treated as inputs.
IGNORE_PREFIXES = ("~$", ".", "_")
IGNORE_NAMES = {"desktop.ini", "thumbs.db"}

# Standard categories from references/standard-input-file-templates.md.
# keywords: matched against the tab/file name; columns: the contract headers.
CATEGORIES = {
    "00_Company_Config": {
        "keywords": ["config", "entity", "entities", "setup", "company"],
        "columns": ["Entity Code", "Entity Name", "Country", "Functional Currency", "Accounting Standard",
                    "Fiscal Year Start Month", "Ownership %", "Consolidation Method", "Reporting Currency"],
        "recurring": False,
    },
    "01_GL_TrialBalance": {
        "keywords": ["gl", "trial", "tb", "ledger", "p&l", "pnl", "income", "balance sheet"],
        "columns": ["Entity Code", "Period", "Account Code", "Account Name", "Account Type", "Department",
                    "Debit", "Credit", "Currency", "One-Time Item", "Notes"],
        "recurring": True,
    },
    "02_CashBank_Position": {
        "keywords": ["cash", "bank", "treasury"],
        "columns": ["Entity Code", "Period", "Bank/Account Name", "Account Number (last 4)", "Currency",
                    "Beginning Balance", "Ending Balance", "Restricted Cash", "Notes"],
        "recurring": True,
    },
    "03_Headcount": {
        "keywords": ["headcount", "hc", "employee", "staff", "payroll", "people"],
        "columns": ["Entity Code", "Employee ID", "Department", "Job Title", "Employment Status", "Hire Date",
                    "Termination Date", "Termination Type", "FTE %", "Monthly Fully-Loaded Cost", "Currency",
                    "Country/Location"],
        "recurring": True,
    },
    "04_Revenue_Bookings": {
        "keywords": ["revenue", "bookings", "sales", "deals", "contracts", "arr"],
        "columns": ["Entity Code", "Period/Transaction Date", "Customer ID/Name", "Deal/Contract ID",
                    "Revenue Type", "Product/Segment", "Region", "Amount", "Currency", "Contract Start Date",
                    "Contract End Date", "Recurring"],
        "recurring": True,
    },
    "05_Budget_Forecast": {
        "keywords": ["budget", "forecast", "plan", "reforecast"],
        "columns": ["Entity Code", "Fiscal Year", "Period", "Account Code", "Account Name", "Account Type",
                    "Budgeted Amount", "Currency", "Version"],
        "recurring": True,
    },
    "06_FX_Rates": {
        "keywords": ["fx", "rates", "exchange", "currency"],
        "columns": ["Period", "From Currency", "To Currency", "Rate Type", "Rate", "Source"],
        "recurring": True,
        "only_if": "multi_currency",
    },
    "07_Intercompany_Detail": {
        "keywords": ["intercompany", "interco", "ic ", "related party"],
        "columns": ["Period", "Entity (From)", "Entity (To)", "Transaction Type", "Amount", "Currency",
                    "Description"],
        "recurring": True,
        "only_if": "multi_entity",
    },
    # Optional tabs: used when present, never reported as missing.
    "08_Debt_Covenants": {
        "keywords": ["debt", "covenant", "facility", "facilities", "loan", "borrowing"],
        "columns": ["Entity Code", "Period", "Facility Name", "Facility Type", "Limit", "Drawn", "Currency",
                    "Maturity Date", "Interest Rate", "Covenant Name", "Covenant Definition", "Threshold",
                    "Comparison", "Reported Value"],
        "recurring": True,
        "optional": True,
    },
    "09_Operational_KPIs": {
        "keywords": ["kpi", "operational", "metrics", "ops"],
        "columns": ["Entity Code", "Period", "Segment", "Metric", "Value", "Unit", "Notes"],
        "recurring": True,
        "optional": True,
    },
    "10_Adjustments_Events": {
        "keywords": ["adjustment", "events", "one-time", "one off", "m&a"],
        "columns": ["Entity Code", "Period", "Event Type", "Description", "Amount", "Currency", "One-Time"],
        "recurring": True,
        "optional": True,
    },
}

# Account Type values (01_GL_TrialBalance) that are P&L activity rather than balance-sheet positions.
PNL_TYPE_HINTS = ("revenue", "cogs", "cost", "opex", "expense", "income")
BS_TYPE_HINTS = ("asset", "liabilit", "equity")

# A GL export with one signed column instead of Debit/Credit (playbook 2.4).
SIGNED_AMOUNT_HEADERS = {"amount", "balance", "value", "net", "net amount", "closing balance", "ytd",
                         "ytd balance"}
EXCEL_ERRORS = {"#REF!", "#DIV/0!", "#N/A", "#VALUE!", "#NAME?", "#NUM!", "#NULL!", "#SPILL!", "#CALC!"}
SUBTOTAL_RE = re.compile(r"\b(sub)?total\b|^\s*net (income|profit|loss)\b|\bgross (profit|margin)\b|\bebitda\b",
                         re.I)
UNIT_SCALE_RE = re.compile(
    r"\b(in )?(thousands|millions|billions|lakhs?|lacs?|crores?)\b|\(\s*0{3}s?\s*\)|'0{3}s?\b|\b0{3}s\b|"
    r"(?-i:\b[A-Z]{3}\s?(k|m|mn|bn|K|M|MN|BN)\b)", re.I)  # "USD m", "EURk" -- case-sensitive, or "Item" hits
SCRATCH_TAB_RE = re.compile(r"^(sheet\d*|copy of\b|old\b|draft\b|backup\b|temp\b|test\b|scratch\b)|\(\d+\)\s*$",
                            re.I)
ADJ_PERIOD_RE = re.compile(r"^\s*\d{4}[-/.](1[3-6])\s*$|\badj(ustment)?s?\b|\bp(eriod)?\s?1[3-6]\b", re.I)


# ---------------------------------------------------------------- paths

def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def active_client(cfg=None):
    """The client/dataset folder this run works on: BR_CLIENT env var, else config active_client."""
    cfg = cfg if cfg is not None else load_config()
    return (os.environ.get("BR_CLIENT") or cfg.get("active_client") or "").strip()


def data_root(cfg=None):
    """(root_dir, using_drive): the folder that holds one subfolder per client."""
    cfg = cfg if cfg is not None else load_config()
    root = (cfg.get("google_drive_root") or "").strip()
    if root and not root.startswith("REPLACE_ME") and os.path.isdir(root):
        return os.path.normpath(root), True
    if root and not root.startswith("REPLACE_ME"):
        warn(f"google_drive_root '{root}' is not reachable (is Google Drive for Desktop running?) -- "
             f"falling back to the local data/ folder in this project.")
    return os.path.join(ROOT, "data"), False


def list_clients(cfg=None):
    """Client/dataset folders under the data root (any folder holding an Input or Output subfolder)."""
    cfg = cfg if cfg is not None else load_config()
    root, _ = data_root(cfg)
    ins, outs = cfg.get("inputs_subfolder") or "Input", cfg.get("outputs_subfolder") or "Output"
    if not os.path.isdir(root):
        return []
    return sorted(n for n in os.listdir(root) if not n.startswith(IGNORE_PREFIXES)
                  and (os.path.isdir(os.path.join(root, n, ins)) or os.path.isdir(os.path.join(root, n, outs))))


def resolve_paths(create=False):
    """Return (inputs_dir, outputs_dir, using_drive) for the active client:
    <root>/<client>/<Input>, <root>/<client>/<Output>. Without an active client (legacy config) the
    subfolders sit directly under the root. Root falls back to the project's data/ folder when Drive
    isn't configured or isn't mounted."""
    cfg = load_config()
    root, using_drive = data_root(cfg)
    client = active_client(cfg)
    base = os.path.join(root, client) if client else root
    paths = (os.path.normpath(os.path.join(base, cfg.get("inputs_subfolder") or "Input")),
             os.path.normpath(os.path.join(base, cfg.get("outputs_subfolder") or "Output")), using_drive)
    if create:
        os.makedirs(paths[0], exist_ok=True)
        os.makedirs(paths[1], exist_ok=True)
    return paths


MODULE_DIRS = {"Validation": "1_Validation", "Review": "2_Review", "Plan": "3_Plan", "Value": "4_Value",
               "Signoff": "5_Signoff", "Treasury": "6_Treasury"}


def engagement_dir(engagement, module=None, client=None, create=False):
    """Advisory Suite layout (design spec section 4.1): <outputs>/<engagement>/[<n>_<Module>/].
    `client` overrides the active client for this call only."""
    if client:
        prev = os.environ.get("BR_CLIENT")
        os.environ["BR_CLIENT"] = client
        try:
            _, outputs, _ = resolve_paths(create=create)
        finally:
            if prev is None:
                os.environ.pop("BR_CLIENT", None)
            else:
                os.environ["BR_CLIENT"] = prev
    else:
        _, outputs, _ = resolve_paths(create=create)
    path = os.path.join(outputs, str(engagement))
    if module:
        path = os.path.join(path, MODULE_DIRS.get(module, module))
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def append_manifest(engagement_root, entry):
    """Append one module-run record to <engagement_root>/_handoff/manifest.json (design spec section 4.5)."""
    import datetime as _dt
    path = os.path.join(engagement_root, "_handoff", "manifest.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    runs = []
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                runs = json.load(f).get("runs", [])
        except (OSError, ValueError):
            runs = []
    runs.append(dict(entry, at=_dt.datetime.now().isoformat(timespec="seconds")))
    safe_save(lambda p: json.dump({"runs": runs}, open(p, "w", encoding="utf-8"), indent=1), path)
    return path


def is_plan_input(path):
    """A Plan/Value module input workbook (first tab 00_Plan_Setup) -- not a Review input."""
    if not path.lower().endswith((".xlsx", ".xlsm")):
        return False
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True)
        try:
            return "00_Plan_Setup" in wb.sheetnames
        finally:
            wb.close()
    except Exception:  # noqa: BLE001 - unreadable files are reported by the profiler, not here
        return False


def list_input_files(inputs_dir):
    """Real Review input files only -- skips Excel lock files (~$...), hidden/underscore files, OS cruft, and
    Plan/Value input workbooks (which share the client's Input folder)."""
    files = []
    if not os.path.isdir(inputs_dir):
        return files
    for name in sorted(os.listdir(inputs_dir)):
        full = os.path.join(inputs_dir, name)
        if not os.path.isfile(full) or name.lower() in IGNORE_NAMES or name.startswith(IGNORE_PREFIXES):
            continue
        if os.path.splitext(name)[1].lower() in INPUT_EXTS and not is_plan_input(full):
            files.append(full)
    return files


def find_plan_budget(outputs_dir, periods):
    """Review <- Plan hand-off (design spec 5): the most recently approved Plan budget (_handoff/budget.json in any
    engagement folder of this client) that covers any of `periods`. Returns (path, budget dict) or (None, None)."""
    best = None
    if not os.path.isdir(outputs_dir):
        return None, None
    want = set(periods or [])
    for eng in os.listdir(outputs_dir):
        p = os.path.join(outputs_dir, eng, "_handoff", "budget.json")
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                b = json.load(f)
        except (OSError, ValueError):
            continue
        overlap = len(want & set(b.get("periods", [])))
        if b.get("approved") and overlap:
            key = (overlap, str(b.get("approved_on")))
            if best is None or key > best[0]:
                best = (key, p, b)
    return (best[1], best[2]) if best else (None, None)


def plan_budget_rows(outputs_dir, periods):
    """05_Budget_Forecast-shaped rows from the approved Plan budget for these periods ([] if none). Cycle scripts use
    this when the client's input has no budget tab, exactly as they would use the tab's rows."""
    path, b = find_plan_budget(outputs_dir, periods)
    if not b:
        return []
    want = set(periods)
    return [dict(r, _source=f"Plan budget {b['engagement']} ({b['budget_version']})") for r in b["rows"]
            if r["Period"] in want]


def warn(msg):
    print(f"[WARN] {msg}", file=sys.stderr)


# ---------------------------------------------------------------- client profile

BD_INCOME_YEAR_START = 7   # Bangladesh income year 1 July - 30 June (ITA 2023 s.2); banks / FIs use the calendar year


def client_profile(inputs_dir=None):
    """(profile_dict, path) for the client's Client-Profile.json, which sits in the client folder next to its Input
    folder (template: config/client-profile.template.json). ({}, None) when there is none."""
    if inputs_dir is None:
        inputs_dir = resolve_paths()[0]
    path = os.path.join(os.path.dirname(os.path.normpath(inputs_dir)), "Client-Profile.json")
    if not os.path.exists(path):
        return {}, None
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f), path
    except (OSError, ValueError) as ex:
        warn(f"{path} could not be read ({type(ex).__name__}: {ex}) -- ignored")
        return {}, None


def profile_fy_start(profile):
    """Fiscal-year start month from a client profile: income_year_start_month, else the month after
    fiscal_year_end ("06-30" -> 7). None when the profile states neither."""
    try:
        m = int(float(str(profile.get("income_year_start_month")).strip()))
        if 1 <= m <= 12:
            return m
    except (TypeError, ValueError):
        pass
    fye = str(profile.get("fiscal_year_end") or "").strip()
    m = re.match(r"^(\d{1,2})[-/]\d{1,2}$", fye)
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(1)) % 12 + 1
    return None


# ---------------------------------------------------------------- loading

def _norm(s):
    return re.sub(r"[^a-z0-9%]+", " ", str(s).lower()).strip()


def _find_header_row(rows, scan=15):
    """Exports often have title rows above the real header. Pick the first row, within the first
    `scan` rows, with the most non-empty text cells."""
    best_i, best_n = 0, -1
    for i, r in enumerate(rows[:scan]):
        n = sum(1 for c in r if isinstance(c, str) and c.strip())
        if n > best_n:
            best_i, best_n = i, n
    return best_i


def load_tables(path):
    """Yield (source_label, tab_name, headers, list_of_row_dicts, meta) for every tab of an Excel file
    (or a CSV). meta = {"hidden": bool, "preamble": text of any title rows above the header} -- the
    preamble is where exports usually state unit scale ("USD '000") and currency.
    Non-tabular formats (docx/pdf/pptx) yield nothing here -- they need Claude-driven extraction."""
    ext = os.path.splitext(path)[1].lower()
    base = os.path.basename(path)
    if ext in (".xml", ".pdf") or ext in IMAGE_EXTS:
        # Tally XML, a PDF trial balance, or a scan / photo of one (OCR) -> 01_GL_TrialBalance rows (scripts/tb_import.py)
        t = _imported_tb(path, base)
        if t:
            yield t
        return
    if ext == ".csv":
        import csv
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = [tuple(r) for r in csv.reader(f)]
        yield from _rows_to_table(base, rows)
        return
    if ext not in (".xlsx", ".xlsm"):
        return
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            label = base if len(wb.worksheets) == 1 else f"{base} :: {ws.title}"
            hidden = getattr(ws, "sheet_state", "visible") != "visible"
            if not hidden and _looks_like_unmapped_tb(rows):
                # a Tally / accounting-package TB export (Particulars, Debit, Credit; no Account Type)
                t = _imported_tb(path, label, sheet=ws.title)
                if t:
                    yield t
                    continue
            for t in _rows_to_table(label, rows, tab_name=ws.title, hidden=hidden, sheet=ws.title):
                yield t
    finally:
        wb.close()


TB_NAME_HEADERS = {"particulars", "account name", "ledger", "ledger name", "account head", "name of account",
                   "head of account"}


def _looks_like_unmapped_tb(rows):
    """Header area has a ledger-name column and Debit / Credit (or a closing balance) but no Account Type."""
    cells = {_norm(c) for r in rows[:20] if r for c in r if isinstance(c, str) and c.strip()}
    return bool(cells & TB_NAME_HEADERS) and "account type" not in cells and (
        ({"debit", "dr"} & cells and {"credit", "cr"} & cells) or "closing balance" in cells)


def _imported_tb(path, label, sheet=None):
    """Run scripts/tb_import.py on a file (or one sheet) and return a load_tables() tuple, or None. The import's own
    checks travel in meta["conversion_checks"] so the Data Validation Report shows them."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tb_import
    if path.lower().endswith(".xml") and not tb_import.sniff(path):
        return None
    st = tb_import.load_settings(path)
    try:
        if sheet:
            src_res = tb_import.read_excel_tb(path, sheet=sheet)
            res = tb_import.convert(path, st) if src_res else None
        else:
            res = tb_import.convert(path, st)
    except Exception as ex:  # noqa: BLE001 - a malformed export is reported, not fatal
        warn(f"trial-balance import of {label} failed: {type(ex).__name__}: {ex}")
        return None
    if not res or (not res["rows"] and not res["meta"].get("scanned")):
        return None
    if res["meta"].get("scanned"):
        return None  # no text layer and no OCR: left for Claude's visual extraction
    m = res["meta"]
    meta = {"hidden": False, "preamble": m.get("preamble", ""), "conversion": {k: v for k, v in m.items() if k != "preamble"},
            "conversion_checks": res["checks"]}
    return (f"{label} [imported: {m['source_format']}]", "01_GL_TrialBalance (imported)", list(tb_import.TB_COLUMNS),
            [dict(r) for r in res["rows"]], meta)


def _rows_to_table(label, rows, tab_name=None, hidden=False, sheet=None):
    """meta["row_numbers"][i] is the 1-based sheet row of data row i (header and blank rows skipped) and meta["sheet"]
    the sheet name, so a check can point at a cell (e.g. an Excel error value) instead of only naming the tab."""
    numbered = [(i + 1, r) for i, r in enumerate(rows) if r is not None]
    if not numbered:
        yield (label, tab_name or label, [], [], {"hidden": hidden, "preamble": "", "row_numbers": [], "sheet": sheet})
        return
    rows = [r for _, r in numbered]
    hi = _find_header_row(rows)
    headers = [str(h).strip() if h is not None else f"col{i+1}" for i, h in enumerate(rows[hi])]
    preamble = " | ".join(str(c) for r in rows[:hi] for c in r if c not in (None, ""))
    data, row_numbers = [], []
    for n, r in numbered[hi + 1:]:
        if any(c not in (None, "") for c in r):
            data.append(dict(zip(headers, r)))
            row_numbers.append(n)
    yield (label, tab_name or label, headers, data, {"hidden": hidden, "preamble": preamble,
                                                      "row_numbers": row_numbers, "sheet": sheet})


# ---------------------------------------------------------------- classification

def classify(name, headers):
    """Return (category or None, confidence 'HIGH'|'MEDIUM'|'LOW', header_coverage 0-1, column_map).
    column_map maps contract column -> actual header found in the tab."""
    hn = {_norm(h): h for h in headers}
    nname = _norm(name)
    best = (None, 0.0, 0, {}, 0.0)
    for cat, spec in CATEGORIES.items():
        colmap = {c: hn[_norm(c)] for c in spec["columns"] if _norm(c) in hn}
        matched = len(colmap)
        if cat == "01_GL_TrialBalance" and "Debit" not in colmap and "Credit" not in colmap and \
                SIGNED_AMOUNT_HEADERS & set(hn):
            matched += 2  # a signed amount column stands in for the Debit/Credit pair
        coverage = matched / len(spec["columns"])
        prefix = cat.split("_")[0] + "_"
        name_hit = 2 if nname.replace(" ", "_").startswith(prefix) or _norm(cat[3:]) in nname else (
            1 if any(_norm(k) in nname for k in spec["keywords"]) else 0)
        score = coverage + 0.15 * name_hit
        if score > best[1]:
            best = (cat, score, name_hit, colmap, coverage)
    if best[0] is None:
        return None, "LOW", 0.0, {}
    cat, _, name_hit, colmap, coverage = best
    if coverage >= 0.8 or (coverage >= 0.6 and name_hit):
        conf = "HIGH"
    elif coverage >= 0.4 or (name_hit and coverage >= 0.2):
        conf = "MEDIUM"
    else:
        return None, "LOW", coverage, colmap
    return cat, conf, coverage, colmap


# ---------------------------------------------------------------- periods & dates

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def to_period(val, day_first=None):
    """Best-effort conversion of a cell to 'YYYY-MM'. Returns None if it can't be read.
    day_first: True for DD/MM/YYYY, False for MM/DD/YYYY, None = guess (DD/MM if unambiguous)."""
    if val is None or val == "":
        return None
    if isinstance(val, (datetime, date)):
        return f"{val.year:04d}-{val.month:02d}"
    s = str(val).strip()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?", s)
    if m:
        # Period 13-16 (audit/adjustment periods) is not a calendar month -- leave it to ADJ_PERIOD_RE.
        return f"{m.group(1)}-{int(m.group(2)):02d}" if 1 <= int(m.group(2)) <= 12 else None
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if day_first is None:
            day_first = a > 12 or b <= 12
        month = b if day_first else a
        return f"{y}-{month:02d}" if 1 <= month <= 12 else None
    m = re.match(r"^([A-Za-z]{3})[A-Za-z]*[-\s']*(\d{2,4})$", s)
    if m and m.group(1).lower() in _MONTHS:
        y = m.group(2)
        y = ("20" + y) if len(y) == 2 else y
        return f"{y}-{_MONTHS[m.group(1).lower()]:02d}"
    return None


def month_range(first, last):
    """Every 'YYYY-MM' from first to last inclusive."""
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def fiscal_year(period, fy_start_month=1):
    """Fiscal year a 'YYYY-MM' falls in, labelled by the calendar year it ends in."""
    y, m = int(period[:4]), int(period[5:7])
    return y if fy_start_month == 1 or m < fy_start_month else y + 1


def date_order_evidence(values):
    """Inspect string dates like 03/04/2025. Returns 'DD/MM', 'MM/DD', 'CONFLICT', 'AMBIGUOUS', or None
    (no slash-style string dates present). Native Excel dates are never ambiguous."""
    dd = mm = n = 0
    for v in values:
        if not isinstance(v, str):
            continue
        m = re.match(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{2,4}", v)
        if not m:
            continue
        n += 1
        a, b = int(m.group(1)), int(m.group(2))
        dd += a > 12
        mm += b > 12
    if n == 0:
        return None
    if dd and mm:
        return "CONFLICT"
    if dd:
        return "DD/MM"
    if mm:
        return "MM/DD"
    return "AMBIGUOUS"


def period_label(periods, fy_start_month=1):
    """Derive the cycle label from the set of 'YYYY-MM' periods covered: '2025-FY', '2026-Q1', '2026-03'."""
    ps = sorted(p for p in periods if p)
    if not ps:
        return "UNKNOWN-PERIOD"
    last = ps[-1]
    y, mth = int(last[:4]), int(last[5:7])
    fiscal_idx = (mth - fy_start_month) % 12 + 1  # 1..12 within the fiscal year
    fy = y if fy_start_month == 1 else (y + 1 if mth >= fy_start_month else y)
    if len(ps) >= 12 and fiscal_idx == 12:
        return f"{fy}-FY"
    if fiscal_idx % 3 == 0 and len(ps) >= 3:
        return f"{fy}-Q{fiscal_idx // 3}"
    return last


# ---------------------------------------------------------------- safe writes

def safe_save(save_fn, path):
    """Write via a temp file in the same folder, then atomically replace -- so Drive never syncs a
    half-written file. If the target is locked (open in Excel/Word/PowerPoint), save alongside it with
    a timestamp suffix instead of failing the whole cycle. Returns the path actually written."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    stem, ext = os.path.splitext(os.path.basename(path))
    fd, tmp = tempfile.mkstemp(prefix=f"_{stem}.", suffix=ext, dir=folder)
    os.close(fd)
    try:
        save_fn(tmp)
        try:
            os.replace(tmp, path)
            return path
        except PermissionError:
            alt = os.path.join(folder, f"{stem}_{datetime.now():%Y%m%d-%H%M%S}{ext}")
            os.replace(tmp, alt)
            warn(f"{os.path.basename(path)} is open/locked -- saved as {os.path.basename(alt)} instead. "
                 f"Close the file and re-run to write the canonical name.")
            return alt
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def counter_summary(values, limit=8):
    c = Counter(v for v in values if v not in (None, ""))
    items = [str(k) for k, _ in sorted(c.items(), key=lambda kv: str(kv[0]))]
    return ", ".join(items[:limit]) + (f" (+{len(items) - limit} more)" if len(items) > limit else "")
