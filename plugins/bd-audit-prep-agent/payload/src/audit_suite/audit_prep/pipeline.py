"""End-to-end pipeline orchestrator.

Usage:
    python -m audit_suite.audit_prep.pipeline     # reads Input/08_Audit_Prep_Binder, writes Output/08_Audit_Prep_Binder

Or, once installed (`pip install -e .`):
    audit-suite run --modules audit_prep   # the same, as part of the suite

Runs Module 1 first (fail-closed by default -- pass --continue-on-tie-out-failure
to proceed anyway, which is itself logged in the Run Manifest). Modules 2-9 can
conceptually run in parallel once Module 1 completes; this reference
implementation runs them sequentially for simplicity and clear error
attribution -- see the skill-and-workflow spec's pipeline diagram for the
intended parallelism if you're adapting this for a large multi-entity run.

Interactivity (--interactive) and the LLM extension-point flags
(--pbc-parser/--narrative-drafter/--confirmation-source llm/documents) live
ENTIRELY in main() below. run_pipeline() itself stays a pure function: every
new parameter defaults to None/today's exact behavior, so programmatic callers
(including tests/test_pipeline.py::test_pipeline_is_reproducible) are
unaffected unless they explicitly opt in.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import io_utils
from .io_utils import InputDataError, SchemaMismatchError
from .engagement_settings import SettingsWorkbookError, read_settings_workbook, write_settings_workbook
from .input_resolution import resolve_all_inputs, MissingInputError, InputFileSetError
from .intake import run_intake, TieOutError, TieOutOverride
from .lead_schedules import build_lead_schedules
from .reconciliation import run_reconciliation
from .je_testing import run_je_testing, ROLE_BASED_RULES
from .sampling import run_mus_sampling
from .confirmations import run_confirmation_tracking
from .pbc_tracker import run_pbc_tracker
from .control_evidence import run_control_evidence
from .variance_narrative import run_variance_narrative
from .binder_assembler import build_run_manifest, assemble_binder

# Steps the Audit Prep Agent hands to a dedicated, deeper module. The
# value is the note written to the step's binder tab and the Run Manifest.
DELEGABLE_MODULES = {
    "confirmations": ("DELEGATED - performed by the suite's Confirmations module (audit_suite.confirmations): "
                      "letters, dispatch log, response tracking, chase, reconciliation to GL and exceptions are in "
                      "that module's Confirmation Workpaper. See the Suite Index for its location and status."),
    "pbc": ("DELEGATED - performed by the suite's PBC module (audit_suite.pbc): PBC list, receipt matching, "
            "confidentiality/privacy gates and chase status are in that module's Master Tracker. See the Suite "
            "Index for its location and status."),
}


@dataclass
class LoadedInputs:
    accounts: list
    gl_entries: list
    subledgers: dict
    subledger_gaps: list
    prior_narratives: dict
    confirmations: list | None  # None = A6 not provided
    access_log: list | None     # None = A7 not provided
    pbc_raw: str
    prior_year_provided: bool = True


def _load_inputs(data_dir: Path, config, skip_confirmations: bool = False,
                 skip_pbc: bool = False) -> LoadedInputs:
    """The single seam both a real run and the --interactive wizard's
    validation pass drive -- resolves every input's path (config-driven,
    with glob-discovery fallback) and parses it (with any configured
    column_mapping applied)."""
    resolved = resolve_all_inputs(data_dir, config, skip_confirmations=skip_confirmations, skip_pbc=skip_pbc)
    f = config.input_files
    cm = config.column_mapping

    accounts = io_utils.load_trial_balance(
        resolved.trial_balance_and_gl, f["trial_balance_sheet"],
        column_mapping=cm.get("trial_balance"))
    gl_entries = io_utils.load_gl_detail(
        resolved.trial_balance_and_gl, f["gl_detail_sheet"],
        column_mapping=cm.get("gl_detail"))

    if resolved.subledgers is None:
        subledgers = {k: [] for k in f["subledger_sheets"]}
        subledger_gaps = [f"{k} sub-ledger: entire A3 workbook not found -- degraded to empty."
                           for k in subledgers]
    else:
        subledgers, subledger_gaps = io_utils.load_all_subledgers(
            resolved.subledgers, f["subledger_sheets"], column_mapping=cm.get("subledger"))

    prior_narratives = ({} if resolved.prior_year is None else
                        io_utils.load_prior_year_narratives(resolved.prior_year, f["prior_year_sheet"],
                                                            column_mapping=cm.get("prior_year")))

    if resolved.confirmations is None:
        confirmations = None
    else:
        confirmations = io_utils.load_confirmations(
            resolved.confirmations, f["confirmations_sheet"], column_mapping=cm.get("confirmations"))

    access_log = (None if resolved.access_log is None else
                  io_utils.load_access_log(resolved.access_log, f["access_log_sheet"],
                                           column_mapping=cm.get("access_log")))
    pbc_raw = "" if resolved.pbc_request_list is None else io_utils.load_pbc_raw_text(resolved.pbc_request_list)

    return LoadedInputs(accounts, gl_entries, subledgers, subledger_gaps,
                         prior_narratives, confirmations, access_log, pbc_raw,
                         prior_year_provided=resolved.prior_year is not None)


def run_pipeline(
    data_dir: Path,
    output_path: Path,
    fail_closed: bool = True,
    config_override=None,
    tie_out_overrides: list[TieOutOverride] | None = None,
    pbc_parser=None,
    narrative_drafter=None,
    confirmation_loader=None,
    skip_findings_report: bool = False,
    delegated_modules: frozenset[str] | set[str] = frozenset(),
) -> Path:
    """`delegated_modules` names steps that a dedicated suite module performs
    instead of this pipeline: "confirmations" (audit_suite.confirmations
    replaces Module 7) and/or "pbc" (audit_suite.pbc replaces Module 2). A
    delegated step's input is not loaded or required, the step is not run, and
    its binder tab and Run Manifest entry say which module performed it -- the
    binder never presents a delegated step as if this pipeline had done it.

    `config_override`, `tie_out_overrides`, `pbc_parser`, `narrative_drafter`,
    and `confirmation_loader` are all optional and default to exactly today's
    behavior -- loading the engagement settings (Engagement_Settings.xlsx or
    engagement_config.yaml) fresh from disk, no overrides,
    RegexPBCParser, TemplateNarrativeDrafter, and reading the structured A6
    confirmations workbook. Passing any of them is an explicit, auditable
    opt-in (see the Determinism_Notice this function writes to the manifest).

    `skip_findings_report` opts OUT of the default behavior: after a
    successful Module 10 binder assembly, a Findings Summary (.docx + .pdf,
    read-only re-render of the binder's finding tabs -- see
    findings_report.py) is written alongside the binder automatically. This
    step is itself deterministic (no LLM), so it stays on by default even
    though it lives behind the optional 'reports' extra; if that extra isn't
    installed, it degrades to a logged skip rather than failing the run."""
    data_dir = Path(data_dir)
    module_status: dict[str, str] = {}
    delegated = frozenset(delegated_modules)
    unknown = delegated - DELEGABLE_MODULES.keys()
    if unknown:
        raise ValueError(f"Cannot delegate {sorted(unknown)}; delegable steps are {sorted(DELEGABLE_MODULES)}")
    if "confirmations" in delegated and confirmation_loader is not None:
        raise ValueError("confirmation_loader and delegating 'confirmations' are mutually exclusive")

    config = config_override or io_utils.load_engagement_config(data_dir)
    loaded = _load_inputs(data_dir, config,
                          skip_confirmations=confirmation_loader is not None or "confirmations" in delegated,
                          skip_pbc="pbc" in delegated)
    accounts, gl_entries = loaded.accounts, loaded.gl_entries
    subledgers = loaded.subledgers
    prior_narratives = loaded.prior_narratives
    confirmations = confirmation_loader() if confirmation_loader else loaded.confirmations
    access_log = loaded.access_log
    pbc_raw = loaded.pbc_raw
    module_status["Module1b_SubledgerCoverage"] = (
        "OK - all 4 sub-ledgers present" if not loaded.subledger_gaps else "; ".join(loaded.subledger_gaps)
    )

    llm_notes = []
    if pbc_parser is not None:
        llm_notes.append("PBC parser: non-default implementation supplied")
    if narrative_drafter is not None:
        llm_notes.append("Narrative drafter: non-default implementation supplied")
    if confirmation_loader is not None:
        llm_notes.append("Confirmations: loaded via non-default document extraction")
    module_status["Determinism_Notice"] = (
        "Fully deterministic default path (no LLM extension points used)." if not llm_notes else
        "NON-DETERMINISTIC RUN -- extension point(s) active: " + "; ".join(llm_notes) + ". "
        "Re-running may not produce byte-identical output. This is a sanctioned, strictly "
        "opt-in exception to CLAUDE.md principle 5, active only because a non-default option "
        "was explicitly supplied."
    )

    # --- Module 1: Intake & tie-out (fail-closed gate) ---
    try:
        intake_result = run_intake(accounts, gl_entries, fail_closed=fail_closed, overrides=tie_out_overrides)
        if intake_result.all_tied and not intake_result.overridden_accounts:
            module_status["Module1_Intake"] = "OK - all accounts tied"
        else:
            parts = []
            if intake_result.failed_accounts:
                parts.append(
                    f"CONTINUED WITH {len(intake_result.failed_accounts)} UNTIED ACCOUNT(S) "
                    f"(fail_closed=False): "
                    + ", ".join(f"{r.account_number} (diff={r.difference:,.2f})"
                                for r in intake_result.failed_accounts)
                )
            if intake_result.overridden_accounts:
                parts.append(
                    f"{len(intake_result.overridden_accounts)} account(s) explicitly overridden: "
                    + "; ".join(
                        f"{o.account_number} (diff={o.difference:,.2f}) -- reason: '{o.reason}', "
                        f"authorized by: {o.authorized_by}, at {o.timestamp}"
                        for o in intake_result.overridden_accounts
                    )
                )
            module_status["Module1_Intake"] = " | ".join(parts)
    except TieOutError as e:
        module_status["Module1_Intake"] = f"FAILED (fail-closed): {e}"
        if fail_closed:
            _write_manifest_only(config, data_dir, output_path, module_status, tie_out_overrides)
            # Every module ships a Word report: on a halt it explains the break and the documented ways forward.
            from .halt_report import write_halt_report
            write_halt_report(Path(output_path).parent, config.engagement_id, e.failed_accounts, module_status,
                              tie_out_overrides)
            raise

    # --- Module 3: Lead Schedules ---
    lead_schedules = build_lead_schedules(accounts, gl_entries)
    module_status["Module3_LeadSchedules"] = f"OK - {len(lead_schedules)} schedules built"

    # --- Module 4: Reconciliation ---
    reconciliation = run_reconciliation(accounts, subledgers)
    n_recon = sum(len(v) for v in reconciliation.values())
    module_status["Module4_Reconciliation"] = f"OK - {n_recon} control-account reconciliations"

    # --- Module 5: JE Testing ---
    je_results = run_je_testing(gl_entries, accounts, config, access_log)
    module_status["Module5_JETesting"] = f"OK - {len(je_results)} entries flagged of {len(gl_entries)}"
    if access_log is None:
        module_status["Module5_JETesting"] += (
            f" | {' and '.join(ROLE_BASED_RULES)} NOT PERFORMED - no system access log (A7) was "
            f"provided, so preparers' roles and posting permissions are unknown")

    # --- Module 6: Sample Selection (illustrative -- one population: AR) ---
    sample_results = []
    if subledgers.get("AR"):
        sample_results.append(run_mus_sampling(
            "AR - Trade Receivables", subledgers["AR"],
            tolerable_misstatement=config.performance_materiality * config.sampling_tolerable_misstatement_pct,
            expected_misstatement=0, confidence_level=config.confidence_level,
            seed=config.sampling_random_seed,
        ))
    module_status["Module6_Sampling"] = f"OK - {len(sample_results)} population(s) sampled"

    # --- Module 7: Confirmation Tracking ---
    not_performed: dict[str, str] = {}
    if "confirmations" in delegated:
        confirmation_exceptions = []
        not_performed["Confirmation_Exceptions"] = module_status["Module7_Confirmations"] = (
            DELEGABLE_MODULES["confirmations"])
    elif confirmations is None:
        confirmation_exceptions = []
        not_performed["Confirmation_Exceptions"] = module_status["Module7_Confirmations"] = (
            "NOT PERFORMED - no confirmations workbook (A6) was provided. Re-run once the "
            "bank/customer/supplier replies are in.")
    else:
        confirmation_exceptions, confirmations_clean = run_confirmation_tracking(
            confirmations, individually_significant_threshold=config.confirmations_individually_significant_threshold,
            currency=config.functional_currency)
        module_status["Module7_Confirmations"] = f"OK - {len(confirmation_exceptions)} exceptions of {len(confirmations)}"

    # --- Module 2: PBC Tracker ---
    if "pbc" in delegated:
        pbc_items = []
        not_performed["01_PBC_Tracker"] = module_status["Module2_PBCTracker"] = DELEGABLE_MODULES["pbc"]
    else:
        pbc_items = run_pbc_tracker(pbc_raw, parser=pbc_parser)
        module_status["Module2_PBCTracker"] = f"OK - {len(pbc_items)} items parsed"

    # --- Module 8: Control Evidence / SoD ---
    if access_log is None:
        sod_conflicts = []
        not_performed["SoD_Conflicts"] = module_status["Module8_ControlEvidence"] = (
            "NOT PERFORMED - no system access log (A7) was provided, so segregation-of-duties "
            "conflicts could not be tested. This is not evidence that none exist.")
    else:
        sod_conflicts = run_control_evidence(access_log)
        module_status["Module8_ControlEvidence"] = f"OK - {len(sod_conflicts)} SoD conflicts identified"

    # --- Module 9: Variance Narrative ---
    variance_narratives = run_variance_narrative(
        accounts, prior_narratives,
        flag_abs=config.variance_flag_abs, flag_pct=config.variance_flag_pct,
        drafter=narrative_drafter,
    )
    module_status["Module9_VarianceNarrative"] = f"OK - {len(variance_narratives)} accounts flagged"
    if not loaded.prior_year_provided:
        module_status["Module9_VarianceNarrative"] += (
            " | no prior-year workpapers (A5) provided: variances are still measured against the "
            "trial balance's prior-period column, but no prior-year explanations were carried forward")

    # --- Module 10: Binder Assembly ---
    manifest = build_run_manifest(config.engagement_id, data_dir, _config_summary(config), module_status,
                                   tie_out_overrides=intake_result.overridden_accounts)
    result_path = assemble_binder(
        output_path, manifest, lead_schedules, reconciliation, je_results,
        sample_results, confirmation_exceptions, sod_conflicts, variance_narratives, pbc_items,
        not_performed=not_performed,
    )
    module_status["Module10_BinderAssembly"] = f"OK - written to {result_path}"

    if not skip_findings_report:
        try:
            from .findings_report import generate_findings_report
            docx_path, pdf_path = generate_findings_report(result_path, Path(output_path).parent)
            module_status["Module10b_FindingsReport"] = f"OK - written to {docx_path.name}, {pdf_path.name}"
        except ImportError as e:
            module_status["Module10b_FindingsReport"] = (
                f"SKIPPED - optional 'reports' extra not installed ({e}). "
                "Install with `pip install -e '.[reports]'` or pass --skip-findings-report."
            )

    return result_path


def _config_summary(config) -> dict:
    return {
        "engagement_id": config.engagement_id, "standards_framework": config.standards_framework,
        "accounting_framework": config.accounting_framework, "overall_materiality": config.overall_materiality,
        "performance_materiality": config.performance_materiality, "confidence_level": config.confidence_level,
        "functional_currency": config.functional_currency,
    }


def _write_manifest_only(config, data_dir, output_path, module_status, tie_out_overrides=None):
    """When Module 1 fails closed, still write a manifest-only binder so
    the halt itself is documented, rather than leaving no trace at all."""
    manifest = build_run_manifest(config.engagement_id, data_dir, _config_summary(config), module_status,
                                   tie_out_overrides=tie_out_overrides)
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "00_Run_Manifest_HALTED"
    ws["A1"] = "PIPELINE HALTED at Module 1 (fail-closed tie-out check)"
    ws["A3"] = "Engagement:"
    ws["B3"] = manifest.engagement_id
    row = 5
    for k, v in module_status.items():
        ws.cell(row=row, column=1, value=k)
        ws.cell(row=row, column=2, value=v)
        row += 1
    if manifest.tie_out_overrides:
        row += 1
        ws.cell(row=row, column=1, value="Tie-out overrides supplied (did not cover every failing account)")
        row += 1
        for o in manifest.tie_out_overrides:
            ws.cell(row=row, column=1, value=o["account_number"])
            ws.cell(row=row, column=2, value=f"reason: {o['reason']} (authorized by {o['authorized_by']})")
            row += 1
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)


# ---------------------------------------------------------------------------
# --interactive CLI wizard -- everything below this line is UI, not pipeline
# logic. run_pipeline() above never calls back into any of it.
# ---------------------------------------------------------------------------

_INPUT_KEY_BY_LABEL = {
    "Trial Balance & GL Detail workbook": "trial_balance_and_gl_workbook",
    "Sub-ledgers workbook": "subledgers_workbook",
    "Prior-year workpapers workbook": "prior_year_workpapers_workbook",
    "Confirmations workbook": "confirmations_workbook",
    "Access/Activity Log workbook": "access_log_workbook",
    "PBC Request List": "pbc_request_list",
}


def _prompt(msg: str) -> str:
    """Sole seam for interactive input, so tests can monkeypatch it."""
    return input(msg)


def _run_interactive_setup(data_dir: Path):
    """Resolves every input interactively, offering discovered candidates on
    a MissingInputError and prompting for a column mapping on a
    SchemaMismatchError, then optionally persists the session's decisions
    back to the engagement's settings file so future non-interactive runs replay
    them without prompting (see _persist_config_overrides)."""
    config_path = io_utils.find_engagement_config(data_dir)
    config = io_utils.load_engagement_config(config_path)
    input_file_changes: dict = {}
    column_mapping_changes: dict = {}

    while True:
        try:
            _load_inputs(data_dir, config)
            break
        except MissingInputError as e:
            print(str(e))
            if e.candidates:
                for i, c in enumerate(e.candidates, 1):
                    print(f"  [{i}] {c}")
            choice = _prompt(f"Enter a number above, or a filename, for '{e.friendly_label}': ").strip()
            if choice.isdigit() and e.candidates and 1 <= int(choice) <= len(e.candidates):
                chosen = e.candidates[int(choice) - 1]
            else:
                chosen = choice
            key = _INPUT_KEY_BY_LABEL[e.friendly_label]
            config.input_files[key] = chosen
            input_file_changes[key] = chosen
        except SchemaMismatchError as e:
            print(str(e))
            answer = _prompt(f"Which source column maps to '{e.expected_column}'? (blank to abort): ").strip()
            if not answer:
                raise
            config.column_mapping.setdefault(e.loader_name, {})[e.expected_column] = answer
            column_mapping_changes.setdefault(e.loader_name, {})[e.expected_column] = answer

    if input_file_changes or column_mapping_changes:
        answer = _prompt(f"Save these choices to {config_path.name} for future runs? [y/N]: ").strip().lower()
        if answer.startswith("y"):
            _persist_config_overrides(config_path, input_file_changes, column_mapping_changes)

    return config


def _persist_config_overrides(config_path: Path, input_file_changes: dict, column_mapping_changes: dict):
    """Round-trips the settings file. For engagement_config.yaml this uses
    plain PyYAML, which does NOT preserve comments/formatting (that needs
    ruamel.yaml, not justified as a new dependency for this). For
    Engagement_Settings.xlsx the workbook is regenerated from its own values,
    so any cell formatting the user added is not kept. A timestamped backup
    is always written first."""
    suffix = config_path.suffix
    backup = config_path.with_suffix(f"{suffix}.bak-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}")
    import shutil
    shutil.copy(config_path, backup)
    if suffix.lower() == ".xlsx":
        raw = read_settings_workbook(config_path)
    else:
        with open(config_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    raw.setdefault("input_files", {}).update(input_file_changes)
    for loader, mapping in column_mapping_changes.items():
        raw.setdefault("column_mapping", {}).setdefault(loader, {}).update(mapping)
    if suffix.lower() == ".xlsx":
        write_settings_workbook(raw, config_path)
    else:
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(raw, f, sort_keys=False, default_flow_style=False, allow_unicode=True)
    print(f"Updated {config_path} (original backed up to {backup.name}; "
          f"note comments/formatting are not preserved by this round-trip).")


class TieOutOverrideFileError(ValueError):
    pass


def load_tie_out_override_file(path: Path, data_dir: Path, config) -> list[TieOutOverride]:
    """Non-interactive equivalent of the --interactive override prompt.

    The YAML file lists explicit, reasoned per-account decisions:

        overrides:
          - account_number: G710
            accepted_difference: 4231.18     # the difference the reviewer looked at
            reason: "Timing difference on the Dec-31 FX revaluation; cleared Jan-03 (see WP C4)"
            authorized_by: "A. Manager"
            authorized_on: "2026-11-04"

    An override applies ONLY while the account's current difference still equals
    accepted_difference (to the cent). If the data changed, the approval is stale
    and the run halts again -- an approval of one number never carries over to another.
    Like the interactive path, the account's tie-out result stays FAIL in the binder;
    only the halt is lifted, and the override is recorded in the Run Manifest."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    entries = raw.get("overrides") or []
    loaded = _load_inputs(data_dir, config)
    pre = run_intake(loaded.accounts, loaded.gl_entries, fail_closed=False)
    current = {r.account_number: r.difference for r in pre.failed_accounts}
    out, problems = [], []
    for i, e in enumerate(entries, 1):
        acct = str(e.get("account_number", "")).strip()
        reason = str(e.get("reason", "")).strip()
        who = str(e.get("authorized_by", "")).strip()
        if not (acct and reason and who) or e.get("accepted_difference") is None:
            problems.append(f"entry {i}: account_number, accepted_difference, reason and authorized_by are all required")
            continue
        if acct not in current:
            problems.append(f"entry {i}: account {acct} is not currently failing its tie-out -- remove the stale override")
            continue
        accepted = round(float(e["accepted_difference"]), 2)
        if round(current[acct], 2) != accepted:
            problems.append(f"entry {i}: account {acct} difference is now {current[acct]:,.2f}, but the override "
                            f"accepted {accepted:,.2f} -- the data changed, so this approval no longer applies")
            continue
        out.append(TieOutOverride(account_number=acct, difference=current[acct], reason=reason, authorized_by=who,
                                  timestamp=str(e.get("authorized_on") or datetime.now(timezone.utc).isoformat())))
    if problems:
        raise TieOutOverrideFileError(f"{path}: " + "; ".join(problems))
    return out


def _collect_tie_out_overrides(data_dir: Path, config) -> list[TieOutOverride]:
    """Pre-checks Module 1 (fail_closed=False, safe to call twice) so the
    wizard can show the user exactly which accounts need a decision before
    the real run. Duplicates one cheap TB/GL load rather than threading
    pre-loaded data through run_pipeline's signature -- a deliberate
    trade-off that keeps run_pipeline's own loading single-sourced."""
    loaded = _load_inputs(data_dir, config)
    pre_check = run_intake(loaded.accounts, loaded.gl_entries, fail_closed=False)
    overrides: list[TieOutOverride] = []
    for r in pre_check.failed_accounts:
        print(f"Account {r.account_number} failed to tie (difference={r.difference:,.2f}).")
        choice = _prompt("  [o]verride with a reason, [h]alt (default): ").strip().lower()
        if choice == "o":
            reason = _prompt("  Reason (required): ").strip()
            if not reason:
                print("  No reason given -- treating as halt for this account.")
                continue
            default_user = getpass.getuser()
            authorized_by = _prompt(f"  Authorized by [{default_user}]: ").strip() or default_user
            overrides.append(TieOutOverride(
                account_number=r.account_number, difference=r.difference, reason=reason,
                authorized_by=authorized_by, timestamp=datetime.now(timezone.utc).isoformat(),
            ))
    return overrides


def main(argv=None):
    try:
        from dotenv import load_dotenv
        load_dotenv()  # picks up a .env file (e.g. OPENAI_API_KEY=...) if python-dotenv is installed
    except ImportError:
        pass  # python-dotenv is part of the optional 'llm' extra, not a core dependency

    parser = argparse.ArgumentParser(description="Run the Audit Prep Agent pipeline end-to-end.")
    from audit_suite.core.paths import input_dir, output_dir
    parser.add_argument("--data-dir", default=input_dir("audit_prep"), type=Path,
                         help="Engagement input folder (default: <engagement>/Input/08_Audit_Prep_Binder)")
    parser.add_argument("--out", default=output_dir("audit_prep") / "Audit_Evidence_Binder.xlsx", type=Path,
                         help="Binder path (default: <engagement>/Output/08_Audit_Prep_Binder/Audit_Evidence_Binder.xlsx)")
    parser.add_argument("--continue-on-tie-out-failure", action="store_true",
                         help="Proceed past a Module 1 tie-out failure instead of halting (logged either way).")
    parser.add_argument("--interactive", action="store_true",
                         help="Prompt for missing/ambiguous inputs and per-account tie-out overrides "
                              "instead of failing/halting outright. Decisions are optionally persisted "
                              "to the engagement's settings file so later non-interactive runs need no prompts.")
    parser.add_argument("--pbc-parser", choices=["regex", "llm"], default="regex",
                         help="regex (default, deterministic) or llm (opt-in; requires `pip install -e '.[llm]'` "
                              "and OPENAI_API_KEY; not byte-reproducible -- see the Run Manifest's Determinism_Notice).")
    parser.add_argument("--narrative-drafter", choices=["template", "llm"], default="template",
                         help="template (default, deterministic) or llm (opt-in; same requirements as --pbc-parser llm).")
    parser.add_argument("--confirmation-source", choices=["structured", "documents"], default="structured",
                         help="structured (default: read the A6 workbook) or documents (opt-in: extract from a "
                              "folder of PNG/JPG files via --confirmation-documents-dir; PDFs must be "
                              "converted to images first -- OpenAI vision input doesn't accept raw PDF bytes).")
    parser.add_argument("--confirmation-documents-dir", type=Path, default=None,
                         help="Folder of confirmation documents; required with --confirmation-source documents.")
    parser.add_argument("--llm-model", default="gpt-4o",
                         help="Model used for any llm/documents option above.")
    parser.add_argument("--skip-findings-report", action="store_true",
                         help="Don't auto-render a Findings Summary (.docx + .pdf) alongside the binder "
                              "after assembly. On by default; requires the optional 'reports' extra.")
    parser.add_argument("--tie-out-overrides", type=Path, default=None,
                         help="YAML file of explicit, reasoned per-account tie-out overrides (see "
                              "load_tie_out_override_file). Each applies only while the account's difference still "
                              "equals the accepted amount.")
    parser.add_argument("--delegate", default="",
                         help="Comma-separated steps performed by a dedicated suite module instead of this "
                              f"pipeline: {', '.join(DELEGABLE_MODULES)}. Their inputs are then not required, and "
                              "the binder records which module performed them.")
    args = parser.parse_args(argv)

    delegated = frozenset(m.strip() for m in args.delegate.split(",") if m.strip())
    if delegated - DELEGABLE_MODULES.keys():
        parser.error(f"--delegate accepts {', '.join(DELEGABLE_MODULES)}; got {', '.join(sorted(delegated))}")
    if "confirmations" in delegated and args.confirmation_source == "documents":
        parser.error("--delegate confirmations cannot be combined with --confirmation-source documents")
    if args.confirmation_source == "documents" and not args.confirmation_documents_dir:
        parser.error("--confirmation-source documents requires --confirmation-documents-dir")

    fail_closed = not args.continue_on_tie_out_failure

    try:
        config_override = None
        tie_out_overrides = None
        if args.interactive:
            config_override = _run_interactive_setup(args.data_dir)
            if fail_closed:
                tie_out_overrides = _collect_tie_out_overrides(args.data_dir, config_override) or None
        if args.tie_out_overrides:
            if args.interactive:
                parser.error("--tie-out-overrides and --interactive are alternatives; use one")
            cfg_for_overrides = config_override or io_utils.load_engagement_config(args.data_dir)
            tie_out_overrides = load_tie_out_override_file(args.tie_out_overrides, args.data_dir, cfg_for_overrides) or None

        pbc_parser_obj = None
        narrative_drafter_obj = None
        confirmation_loader = None
        if args.pbc_parser == "llm" or args.narrative_drafter == "llm" or args.confirmation_source == "documents":
            from . import llm_adapters
            if args.pbc_parser == "llm":
                complete_fn = llm_adapters.openai_complete_fn(model=args.llm_model)
                pbc_parser_obj = llm_adapters.LLMPBCParser(complete_fn)
            if args.narrative_drafter == "llm":
                from .variance_narrative import LLMNarrativeDrafter
                complete_fn = llm_adapters.openai_complete_fn(model=args.llm_model)
                narrative_drafter_obj = LLMNarrativeDrafter(complete_fn)
            if args.confirmation_source == "documents":
                conf_config = config_override or io_utils.load_engagement_config(args.data_dir)
                documents_dir = args.confirmation_documents_dir
                jurisdiction = conf_config.jurisdiction_country
                vision_fn = llm_adapters.openai_vision_complete_fn(model=args.llm_model)
                confirmation_loader = lambda: llm_adapters.load_confirmations_from_documents(
                    documents_dir, jurisdiction, vision_fn)

        result = run_pipeline(
            args.data_dir, args.out, fail_closed=fail_closed,
            config_override=config_override, tie_out_overrides=tie_out_overrides,
            pbc_parser=pbc_parser_obj, narrative_drafter=narrative_drafter_obj,
            confirmation_loader=confirmation_loader,
            skip_findings_report=args.skip_findings_report,
            delegated_modules=delegated,
        )
        print(f"Pipeline complete. Binder written to: {result}")
        return 0
    except TieOutError as e:
        print(f"PIPELINE HALTED (Module 1 fail-closed tie-out check): {e}", file=sys.stderr)
        print(f"A manifest-only binder documenting the halt was written to: {args.out}", file=sys.stderr)
        print("Re-run with --continue-on-tie-out-failure or --interactive to resolve.", file=sys.stderr)
        return 1
    except (MissingInputError, InputFileSetError, SchemaMismatchError, InputDataError,
            SettingsWorkbookError) as e:
        print(f"INPUT ERROR: {e}", file=sys.stderr)
        return 1
    except TieOutOverrideFileError as e:
        print(f"PIPELINE HALTED (tie-out override file rejected): {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
