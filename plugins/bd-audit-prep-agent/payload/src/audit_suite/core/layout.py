"""Create an engagement's Input/ Output/ Working/ folders and its Folder_Guide.txt, which tells
the user what to put in each Input folder and what comes out of each Output folder.

Input/ and Output/ hold only client documents and deliverables: no READMEs, no placeholders."""
from __future__ import annotations

from pathlib import Path

from audit_suite.core.paths import MODULE_FOLDERS, SUITE_FOLDER, input_dir, output_dir, suite_output_dir, working_dir

# What each module writes to its Output folder, and how its judgment step (if any) is done.
OUTPUTS = {
    "risk_memo": ("Risk Assessment Memo (.docx/.pdf) and Risk Matrix (.xlsx)",
                  "Drafted with Claude: /generate-risk-memo (or /run-engagement)."),
    "fraud_risk": ("Fraud Brainstorming Memo (.docx), Fraud Risk Register and Escalation Log (.xlsx), pre-session "
                   "checklists (.docx), handoff files for the JE and risk-memo modules",
                   "Topic-coverage judgment with Claude (fraud-risk-brainstorming-documenter skill), then the engine exports."),
    "pbc": ("Master_Tracker.xlsx (every PBC item and its status, review queue, chase log), PBC_Dashboard.xlsx "
            "(progress, overdue by materiality, vendor and disputed lanes) and Chase_Letters_<date>.docx (draft letters "
            "for the team to send)",
            "The engine works out statuses and who to chase; Claude drafts the letters with /run-pbc-chase "
            "(drafts only - nothing is ever sent)."),
    "confirmations": ("<Engagement>_Confirmation_Workpaper.xlsx (trackers, reconciliation to GL, exception schedule, chase "
                      "log), Confirmation_Letters_<date>.docx (every request drafted - print on the client's letterhead, sign, "
                      "send) and Confirmation_Reminders_<date>.docx when reminders are due",
                      "Fully run by the engine (draft-only; no email is ever sent)."),
    "leases": ("Lease_Findings_Report.docx (summary, lease-by-lease results, key judgments, items held back, "
               "comparison with the client's schedule, decisions needed, basis) and Lease_Abstraction_Output.xlsx "
               "(abstraction, discount rates, classification, amortisation schedules, reconciliation to the client's "
               "schedule)",
               "Contracts are read with Claude first (lease-contract-abstraction skill), then the engine recalculates."),
    "revenue": ("Revenue_Findings_Summary.docx (all packages: summary, contract-by-contract results, red flags, items "
                "escalated, open items, basis); per contract package: <package>-memo.docx and .pdf, "
                "<package>-workbook.xlsx; portfolio roll-up (.xlsx/.pdf)",
                "Reviewed with Claude: /review-contract <package folder> or /review-portfolio."),
    "je_testing": ("JE_Testing_Summary_Report.docx (population, entries selected for review, results by rule, "
                   "patterns, tests not performed, next steps, basis) and flagged_jes_workpaper.xlsx (flags, scores, "
                   "review selection, population summary, rule configuration used)",
                   "Fully run by the engine (je-testing-screener skill explains and tunes it)."),
    "audit_prep": ("Audit_Evidence_Binder.xlsx (indexed binder with Run Manifest) and the Findings Summary (.docx/.pdf); "
                   "if the tie-out check halts the run, Binder_Halt_Report.docx explains the break and how to proceed",
                   "Fully run by the engine; a tie-out break halts it until the team decides (approvals in Working/08)."),
}

# Sub-folders a module expects inside its Input folder (created empty by `audit-suite init`).
INPUT_SUBFOLDERS = {
    "pbc": ("audit_programs", "engagement_setup", "fieldwork", "submissions"),
    "leases": ("contracts",),
}

EXTRA_INPUT_NOTES = {
    "risk_memo": ("Send the client the blank input workbook: templates/01_Risk_Assessment/Risk_Assessment_Input_Package.xlsx "
                  "(its Documents Checklist tab lists everything else to collect)."),
    "fraud_risk": ("Start from the blank workbook: templates/02_Fraud_Brainstorming/Fraud_Brainstorming_Input_Package.xlsx "
                   "(the team completes most of it; the client supplies the fraud-incident and hotline logs)."),
    "pbc": ("Keep these sub-folders: audit_programs/ (your audit programs), engagement_setup/ (the setup workbook), fieldwork/ "
            "(sample requests), submissions/ (Submission_Log.xlsx: what the client sent and when). Blank templates for "
            "all three workbooks: templates/03_PBC_Requests/. Audit programs are your own (.docx/.xlsx/.pdf), named after the entity."),
    "confirmations": ("Blank templates: templates/04_Confirmations/ (the input package and the Response Log). Keep the "
                      "Response Log here as replies arrive - any file with 'response' in its name is picked up."),
    "leases": "Keep the PDFs in a contracts/ sub-folder; the ancillary .xlsx sits directly in this folder.",
    "revenue": ("Make one sub-folder per customer contract package, e.g. 06_Revenue_Contracts/Acme_SaaS_2026/. "
                "Never put answer keys or QA notes here - everything in this folder is treated as contract evidence."),
    "je_testing": ("Blank template: templates/07_JE_Testing/JE_Testing_Input_Template.xlsx (or save the client's own "
                   "GL export here - headers are detected). Team settings for this area (column mapping, materiality, "
                   "known SoD limitations, related-party list, restricted accounts) are kept in "
                   "Working/07_JE_Testing/engagement_config.yaml, not here."),
    "audit_prep": ("Blank templates: templates/08_Audit_Prep_Binder/ (Engagement_Settings.xlsx and the A1-A7 data "
                   "workbooks). The team's approvals of tie-out breaks are kept in Working/08_Audit_Prep_Binder, not here."),
}


def _title(module: str) -> str:
    from audit_suite.core.registry import REGISTRY
    return REGISTRY[module].title


WORKING_README = ("# Working\n\nIntermediate files exchanged between the engine and Claude: extracted contract text, "
                  "judgment files written in-session (lease records, fraud topic coverage), generated configuration. "
                  "Not deliverables and not client input - but keep them: they are the trail behind the outputs.\n")


GUIDE_NAME = "Folder_Guide.txt"
# Files the suite used to write inside Input/ and Output/ (and git placeholders). Client folders
# should hold only the client's documents and the deliverables, so these are removed.
_OLD_README_HEADINGS = ("# Input - ", "# Output - ")


def folder_guide() -> str:
    """One plain-text guide at the top of the engagement folder: what goes in each Input folder
    and what comes out of each Output folder. Kept out of Input/ and Output/ so those folders hold
    nothing but the client's documents and the deliverables."""
    from audit_suite.core.registry import REGISTRY
    rule = "=" * 78
    lines = ["ENGAGEMENT FOLDER GUIDE", rule, "",
             "Input   - put the client's documents here, in the folder for each area of work.",
             "          Excel, Word, PDF, PowerPoint, CSV and text files only.",
             "Output  - the finished workpapers and reports appear here after each run.",
             "          Don't edit them by hand; re-run instead, so the run record stays true.",
             "Working - files the suite and Claude exchange while working. Leave it alone.",
             "",
             f"Every file in Input is recorded (with a fingerprint) in Output/{SUITE_FOLDER}/Suite_Index.xlsx",
             "on every run, so the audit file shows exactly which version of each document was used.",
             ""]
    for module, folder in MODULE_FOLDERS.items():
        spec = REGISTRY[module]
        out, how = OUTPUTS[module]
        lines += [rule, f"{folder}  -  {spec.title}", rule,
                  f"Put in Input/{folder}:", f"  {spec.inputs_expected}."]
        if module in EXTRA_INPUT_NOTES:
            lines += [f"  {EXTRA_INPUT_NOTES[module]}"]
        lines += ["How it is done:", f"  {how}",
                  f"You get in Output/{folder}:", f"  {out}.", ""]
    lines += [rule, f"{SUITE_FOLDER}  -  Engagement index", rule,
              f"You get in Output/{SUITE_FOLDER}:",
              "  Suite_Index.xlsx: every area's status, what is waiting and on whom, links to the",
              "  outputs, the run log and the register of every input document.", ""]
    return "\n".join(lines)


def _remove_old_clutter(folder: Path, remove_placeholders: bool) -> None:
    """Delete READMEs the suite itself wrote into Input/Output (recognised by their heading, so a
    client document that happens to be called README.md is left alone) and, in a client
    engagement, the empty .gitkeep placeholders copied from the template."""
    if not folder.is_dir():
        return
    for p in folder.rglob("README.md"):
        try:
            if p.read_text(encoding="utf-8").startswith(_OLD_README_HEADINGS):
                p.unlink()
        except (OSError, UnicodeDecodeError):
            pass
    if remove_placeholders:
        for p in folder.rglob(".gitkeep"):
            if p.stat().st_size == 0:
                p.unlink()


def tidy_engagement(home: Path) -> None:
    """Keep Input/ and Output/ free of anything but client documents and deliverables, and keep
    Folder_Guide.txt current. Called on every run; never touches a client document."""
    home = Path(home)
    is_template = home.name.startswith("_TEMPLATE")   # git needs .gitkeep to keep its empty folders
    for top in ("Input", "Output"):
        _remove_old_clutter(home / top, remove_placeholders=not is_template)
    guide = home / GUIDE_NAME
    if not guide.exists() or guide.read_text(encoding="utf-8") != folder_guide():
        guide.write_text(folder_guide(), encoding="utf-8")


def create_layout(home: Path, overwrite_readmes: bool = False) -> None:
    """Create the Input/ Output/ Working/ folders and the engagement's Folder_Guide.txt."""
    home = Path(home)
    for module in MODULE_FOLDERS:
        input_dir(module, home).mkdir(parents=True, exist_ok=True)
        output_dir(module, home).mkdir(parents=True, exist_ok=True)
        for sub in INPUT_SUBFOLDERS.get(module, ()):
            (input_dir(module, home) / sub).mkdir(parents=True, exist_ok=True)
        working_dir(module, home).mkdir(parents=True, exist_ok=True)
    suite_output_dir(home).mkdir(parents=True, exist_ok=True)
    tidy_engagement(home)
    if overwrite_readmes or not (home / "Working" / "README.md").exists():
        (home / "Working" / "README.md").write_text(WORKING_README, encoding="utf-8")
