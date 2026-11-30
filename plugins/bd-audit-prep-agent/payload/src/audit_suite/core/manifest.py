"""suite.yaml: the one settings file for an engagement.

It sits at the root of the engagement folder, next to Input/, Output/ and
Working/ (see audit_suite.core.paths), and says which modules run plus a few
module-specific choices. Client documents are not configured here: each module
reads whatever is in its own Input/<NN_Module>/ folder. Audit settings
(materiality, thresholds, cadences ...) stay in each module's own settings files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from audit_suite.core.paths import MODULE_FOLDERS, MODULES

MANIFEST_NAME = "suite.yaml"

# Per-module settings and their defaults. File names are relative to the module's Input folder.
MODULE_DEFAULTS: dict[str, dict] = {
    "risk_memo": {"enabled": True},
    "fraud_risk": {"enabled": True},
    "pbc": {"enabled": True},
    "confirmations": {"enabled": True, "input": "confirmation-management-input-package.xlsx",
                      "responses": None, "adapter": None, "stop_after": "workpaper", "dispatch_date": None},
    "leases": {"enabled": True},
    "revenue": {"enabled": True},
    "je_testing": {"enabled": True, "source": "file", "input": None, "sheet": None, "mapping": None,
                   "engagement_config": None, "narrative": False},
    "audit_prep": {"enabled": True, "continue_on_tie_out_failure": False, "skip_findings_report": False,
                   "tie_out_overrides": None},
}

# Settings from the earlier per-module workspace layout, now replaced by the Input/ folders.
_REMOVED = {"engagement", "input_dir", "package", "corpus_root", "run_name", "config"}

TEMPLATE = """# Audit Prep Agent - engagement settings.
#
# Put each module's client documents in its folder under Input/ (see the README in
# each folder); deliverables appear in the matching folder under Output/.
#   Input/01_Risk_Assessment  02_Fraud_Brainstorming  03_PBC_Requests  04_Confirmations
#         05_Leases  06_Revenue_Contracts  07_JE_Testing  08_Audit_Prep_Binder
# File names below are relative to that module's Input folder.
engagement:
  name: {name}
  # Status date for chase cadences and workpapers (YYYY-MM-DD). Leave blank for today.
  # Set it explicitly to make a re-run reproducible.
  as_of:

modules:
  risk_memo:            # 01 Planning - ISA 315 memo + risk matrix (drafted with Claude: /generate-risk-memo)
    enabled: true
  fraud_risk:           # 02 Planning - ISA 240 brainstorming memo + register (judgment step with Claude)
    enabled: true
  pbc:                  # 03 Requests - PBC list, receipt matching, chase drafts
    enabled: true
  confirmations:        # 04 Evidence - bank / AR / legal / intercompany confirmations (draft-only)
    enabled: true
    input: confirmation-management-input-package.xlsx
    responses:          # optional Response Log file name (csv/xlsx)
    adapter:            # optional intake adapter for non-standard client workbooks
    stop_after: workpaper
    dispatch_date:      # date the requests were sent (YYYY-MM-DD); blank = the first run's date, remembered
  leases:               # 05 Evidence - IFRS 16 / ASC 842 (contract reading with Claude, then recalculation)
    enabled: true
  revenue:              # 06 Evidence - IFRS 15 / ASC 606; one sub-folder per contract package
    enabled: true
  je_testing:           # 07 Fieldwork - 15-rule JE screen (the binder's JE testing stays the record)
    enabled: true
    source: file              # file = the GL export in Input/07; audit_prep_gl = screen the binder's GL
    input:                    # GL export file name (blank = the only .xlsx/.csv in the folder)
    sheet:                    # GL sheet name if the workbook has several
    # column_mapping.json and engagement_config.yaml in Working/07 are picked up automatically
    narrative: false          # true = opt-in LLM explanations (needs OPENAI_API_KEY; not reproducible)
  audit_prep:           # 08 Fieldwork + binder - tie-out, leads, recs, JE testing, sampling, SoD, variances
    enabled: true
    # Per-account approvals of tie-out breaks (account, accepted difference, reason, authoriser),
    # e.g. tie_out_overrides.yaml in Working/08. Preferred over the blanket switch below.
    tie_out_overrides:
    continue_on_tie_out_failure: false   # blanket: proceed past ANY break (logged); avoid for real files
"""


class ManifestError(ValueError):
    pass


@dataclass
class SuiteManifest:
    path: Path
    name: str
    as_of: date | None
    modules: dict[str, dict] = field(default_factory=dict)

    def enabled(self, module: str) -> bool:
        return bool(self.modules[module]["enabled"])


def _as_date(value, where: str) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ManifestError(f"{where}: expected a date YYYY-MM-DD, got {value!r}") from exc


def load_manifest(home: Path) -> SuiteManifest:
    path = Path(home) / MANIFEST_NAME
    if not path.is_file():
        raise ManifestError(f"No {MANIFEST_NAME} in {home}. Create one with: audit-suite init {home}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    eng = raw.get("engagement") or {}
    mods_raw = raw.get("modules") or {}
    unknown = set(mods_raw) - set(MODULES)
    if unknown:
        raise ManifestError(f"{path}: unknown module(s) {sorted(unknown)}; expected {list(MODULES)}")
    modules = {}
    for m in MODULES:
        given = mods_raw.get(m) or {}
        bad = set(given) - set(MODULE_DEFAULTS[m])
        if bad & _REMOVED:
            raise ManifestError(f"{path}: modules.{m}: setting(s) {sorted(bad & _REMOVED)} were removed - put the "
                                f"module's documents in Input/{MODULE_FOLDERS[m]}/ instead and delete these lines")
        if bad:
            raise ManifestError(f"{path}: modules.{m} has unknown setting(s) {sorted(bad)}; "
                                f"allowed: {sorted(MODULE_DEFAULTS[m])}")
        merged = {**MODULE_DEFAULTS[m], **{k: v for k, v in given.items() if v is not None}}
        if m in mods_raw and mods_raw[m] is None:
            merged["enabled"] = True
        modules[m] = merged
    modules["confirmations"]["dispatch_date"] = _as_date(modules["confirmations"]["dispatch_date"],
                                                         "modules.confirmations.dispatch_date")
    return SuiteManifest(path=path, name=str(eng.get("name") or Path(home).name),
                         as_of=_as_date(eng.get("as_of"), "engagement.as_of"), modules=modules)


def write_template(home: Path, name: str) -> Path:
    path = Path(home) / MANIFEST_NAME
    path.write_text(TEMPLATE.format(name=name), encoding="utf-8")
    return path
