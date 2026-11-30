"""
Confirmation Management Agent — I/O layout configuration.

Where things live and how the workbook is shaped: paths, sheet names,
and header-row offsets. Business-rule defaults (tolerances, cadence,
flag tiers) live in rules.py, not here — this file only ever answers
"where is it / how is it laid out", never "what should happen".
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
from audit_suite.core.paths import input_dir, output_dir

# Engagement folder layout (audit_suite.core.paths): the client's workbook and
# response log go in Input/04_Confirmations/, the workpaper is written to
# Output/04_Confirmations/.
SAMPLE_DATA_DIR = input_dir("confirmations")
OUTPUTS_DIR = output_dir("confirmations")
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"  # shipped with the package
DEFAULT_SAMPLE_WORKBOOK = SAMPLE_DATA_DIR / "confirmation-management-input-package.xlsx"

# ---------------------------------------------------------------------------
# Sheet names — must match the workbook exactly (docs/io-spec.md Section 1)
# ---------------------------------------------------------------------------
SHEET_ENGAGEMENT_SETUP = "Engagement Setup"
SHEET_BANK = "Bank Confirmation Population"
SHEET_AR = "AR Confirmation Population"
SHEET_LEGAL = "Legal Confirmation Population"
SHEET_INTERCOMPANY = "Intercompany Balance Agreement"
SHEET_GL_EXTRACT = "GL_Subledger Extract"
SHEET_RELATED_PARTY = "Related Party List"
SHEET_PRIOR_YEAR = "Prior Year Exceptions"
SHEET_ECONFIRM = "E-Confirmation Platform Export"
SHEET_FX_RATES = "FX Rates"  # optional (io-spec.md 1.8)

# Sample team-maintained Response Log (io-spec.md 1.9) — header in row 1
SAMPLE_RESPONSE_LOG = SAMPLE_DATA_DIR / "sample-response-log.csv"
RESPONSE_LOG_HEADER_ROW = 0

# Row (0-indexed, pandas `header=`) where each population tab's column
# header lives. Population tabs are written with a title (row 1), an
# optional subtitle (row 2), and the header row at Excel row 3 -> header=2.
POPULATION_HEADER_ROW = 2

# Engagement Setup is a Field/Value sheet with its header at Excel row 4,
# in columns B:C -> header=3, usecols="B:C".
ENGAGEMENT_SETUP_HEADER_ROW = 3
ENGAGEMENT_SETUP_USECOLS = "B:C"

CONFIRMATION_TYPES = ("bank", "ar", "legal", "intercompany")
