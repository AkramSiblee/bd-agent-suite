"""The engagement folder layout, the single source of truth for where files live.

Every engagement is one folder (the "engagement home"):

    <engagement>/
      suite.yaml                 which modules run, and module-specific choices
      Input/                     the user puts client documents here, one folder per module
        01_Risk_Assessment/  02_Fraud_Brainstorming/  03_PBC_Requests/  04_Confirmations/
        05_Leases/  06_Revenue_Contracts/  07_JE_Testing/  08_Audit_Prep_Binder/
      Output/                    deliverables land here, same folder names
        00_Suite_Index/          Suite_Index.xlsx
        01_Risk_Assessment/ ... 08_Audit_Prep_Binder/
      Working/                   intermediate files exchanged between the engine and Claude
        00_Suite_Index/          suite_status.json and run logs
        01_Risk_Assessment/ ... (extracted text, judgment JSON, generated config)

Modules resolve every path through input_dir / output_dir / working_dir, never
through their own package location.

The engagement home is resolved in this order:
1. the AUDIT_SUITE_HOME environment variable (set by the orchestrator for every step;
   set it yourself to run one module alone against an engagement),
2. sample_engagement/ in the repository checkout (the demo engagement),
3. the current working directory.
"""
from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1]          # src/audit_suite
REPO_ROOT = PACKAGE_DIR.parents[1]                          # checkout root (dev installs)
SAMPLE_HOME = REPO_ROOT / "sample_engagement"
# Bangladesh sample (Bonolota Knit Composite Ltd, fictional): binder + JE screen, BDT, 30 June year-end.
BD_SAMPLE_HOME = REPO_ROOT / "sample_engagement_bd"
# Where a firm keeps its client engagements inside the product: engagements/<Client_Name_FY>/.
# Everything a firm puts in here is gitignored except the empty template and READMEs.
ENGAGEMENTS_DIR = REPO_ROOT / "engagements"
TEMPLATE_NAME = "_TEMPLATE_Client_Name_FY2026"


def resolve_engagement(arg: str | os.PathLike) -> Path:
    """Turn what the user typed into an engagement folder.

    A bare name ("Client_ABC_FY2026") means engagements/<name>/ in the product folder;
    anything with a path separator, or an existing folder, is used as a path."""
    raw = str(arg)
    p = Path(raw).expanduser()
    if p.is_absolute() or any(sep in raw for sep in ("/", "\\")) or p.exists():
        return p.resolve()
    return (ENGAGEMENTS_DIR / raw).resolve()

# module key -> folder name used under Input/, Output/ and Working/ (audit order).
MODULE_FOLDERS: dict[str, str] = {
    "risk_memo": "01_Risk_Assessment",
    "fraud_risk": "02_Fraud_Brainstorming",
    "pbc": "03_PBC_Requests",
    "confirmations": "04_Confirmations",
    "leases": "05_Leases",
    "revenue": "06_Revenue_Contracts",
    "je_testing": "07_JE_Testing",
    "audit_prep": "08_Audit_Prep_Binder",
}
MODULES = tuple(MODULE_FOLDERS)
SUITE_FOLDER = "00_Suite_Index"


def suite_home() -> Path:
    env = os.environ.get("AUDIT_SUITE_HOME")
    if env:
        return Path(env).expanduser().resolve()
    if SAMPLE_HOME.is_dir():
        return SAMPLE_HOME
    return Path.cwd()


def _folder(module: str) -> str:
    if module not in MODULE_FOLDERS:
        raise ValueError(f"Unknown module {module!r}; expected one of {MODULES}")
    return MODULE_FOLDERS[module]


def input_dir(module: str, home: Path | None = None) -> Path:
    """Where the user puts this module's client documents."""
    return Path(home or suite_home()) / "Input" / _folder(module)


def output_dir(module: str, home: Path | None = None) -> Path:
    """Where this module's deliverables are written."""
    return Path(home or suite_home()) / "Output" / _folder(module)


def working_dir(module: str, home: Path | None = None) -> Path:
    """Intermediate files: extracted text, judgment JSON written in-session, generated config."""
    return Path(home or suite_home()) / "Working" / _folder(module)


def suite_output_dir(home: Path | None = None) -> Path:
    """Suite_Index.xlsx: the engagement index the team reads."""
    return Path(home or suite_home()) / "Output" / SUITE_FOLDER


def suite_working_dir(home: Path | None = None) -> Path:
    """suite_status.json (read by /run-engagement) and the step logs: machine files, kept out of Output/."""
    return Path(home or suite_home()) / "Working" / SUITE_FOLDER
