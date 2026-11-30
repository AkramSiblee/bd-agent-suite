"""What each module is, what it needs, how the suite runs it, and what it produces.

Every module reads from Input/<NN_Module>/, writes deliverables to
Output/<NN_Module>/ and keeps intermediate files in Working/<NN_Module>/
(audit_suite.core.paths). Modules run as subprocesses (``python -m ...``) with
``AUDIT_SUITE_HOME`` set to the engagement, so each resolves the same folders it
would when run alone, and one module failing can never corrupt another's state.

Analyst-led steps (done by Claude in-session) are never "auto-completed": the
plan reports them as `awaiting` with a structured `next_action` that
/run-engagement acts on.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

from audit_suite.core.manifest import SuiteManifest
from audit_suite.core.paths import PACKAGE_DIR, input_dir, output_dir, working_dir

PY = sys.executable


@dataclass
class Step:
    label: str
    argv: list[str]


@dataclass
class Plan:
    """What the suite will do for one module on this run."""
    steps: list[Step] = field(default_factory=list)
    blocked: str | None = None          # inputs missing -> nothing can run
    awaiting: str | None = None         # analyst action needed (after any steps that can run)
    # Structured version of `awaiting` for /run-engagement: what to invoke in Claude Code.
    next_action: dict | None = None


def act(kind: str, name: str, args: str = "", why: str = "", optional: bool = False, **extra) -> dict:
    """kind: command (slash command) | skill | subagent | decision | inputs | install | investigate.
    optional=True means the module's deliverables exist; the action is ongoing work the
    user may choose to do now (e.g. a PBC chase round), not a gap."""
    return {"kind": kind, "name": name, "args": args, "why": why, "optional": optional, **extra}


@dataclass
class ModuleSpec:
    key: str
    title: str
    phase: str
    extra: str                           # pip extra that installs its dependencies
    requires: tuple[str, ...]            # importable top-level packages
    summary: str
    inputs_expected: str                 # what the user puts in Input/<NN_Module>/ (also the folder README)
    plan: Callable[[Path, dict, SuiteManifest], Plan]
    outputs: Callable[[Path, dict], list[Path]]

    def missing_dependencies(self) -> list[str]:
        return [r for r in self.requires if importlib.util.find_spec(r) is None]


def _iso(d: date | None) -> list[str]:
    return [] if d is None else ["--as-of", d.isoformat()]


def _files(folder: Path, *suffixes: str) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith((".", "~$"))
                  and p.name != "README.md" and (not suffixes or p.suffix.lower() in suffixes))


def _empty(folder: Path) -> bool:
    return not _files(folder)


def _need_inputs(module: str, home: Path, what: str) -> Plan:
    folder = input_dir(module, home)
    return Plan(blocked=f"No input documents in {folder.as_posix()} - expected: {what}")


# --- 01 risk_memo -------------------------------------------------------------------
def _risk_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp = input_dir("risk_memo", home)
    if _empty(inp):
        return _need_inputs("risk_memo", home, REGISTRY["risk_memo"].inputs_expected)
    # One jurisdiction per engagement: the risk workbook must agree with Engagement_Settings.xlsx.
    # A disagreement is the team's decision, never resolved by picking one (core/jurisdiction.py).
    from audit_suite.core.jurisdiction import check
    steps = [Step("Check jurisdiction against Engagement_Settings",
                  [PY, "-m", "audit_suite.core.jurisdiction", "--home", str(home)])]
    jc = check(home)
    if jc["status"] == "mismatch":
        return Plan(steps=steps, awaiting=(
            "Jurisdiction differs between the risk-assessment workbook and Engagement_Settings.xlsx: "
            + " ".join(jc["differences"]) + " Correct whichever is wrong, then re-run."),
            next_action=act("decision", "jurisdiction mismatch", "",
                            "The engagement team must confirm which country, framework and auditing standards apply, "
                            "and correct the other file. The knowledge base and every judgment step depend on it.",
                            differences=jc["differences"], files=[jc["settings"]["source"], jc["risk_input"]["source"]]))
    if not _risk_outputs(home, cfg):
        return Plan(steps=steps, awaiting=f"Analyst-led: run /generate-risk-memo {home.as_posix()} in Claude Code.",
                    next_action=act("command", "/generate-risk-memo", home.as_posix(),
                                    f"Draft the ISA 315 memo and risk matrix from {inp.as_posix()} into "
                                    f"{output_dir('risk_memo', home).as_posix()}."))
    return Plan(steps=steps)


def _risk_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("risk_memo", home), ".docx", ".pdf", ".xlsx")


# --- 02 fraud_risk ------------------------------------------------------------------
_FRAUD_JUDGMENT = ("topic_coverage.json", "escalation_fields.json", "register_rows.json")


def _fraud_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp, wd, out = input_dir("fraud_risk", home), working_dir("fraud_risk", home), output_dir("fraud_risk", home)
    if _empty(inp):
        return _need_inputs("fraud_risk", home, REGISTRY["fraud_risk"].inputs_expected)
    mod = [PY, "-m", "audit_suite.fraud_risk.cli"]
    j = {n: str(wd / n) for n in _FRAUD_JUDGMENT}
    ing = str(wd / "ingested.json")
    steps = [Step("Ingest fraud-discussion package", [*mod, "ingest", str(inp), "-o", ing])]
    missing = [n for n in _FRAUD_JUDGMENT if not (wd / n).is_file()]
    if missing:
        return Plan(steps=steps, next_action=act(
            "skill", "fraud-risk-brainstorming-documenter", inp.as_posix(),
            f"Topic-coverage judgment: read the session notes and write {', '.join(missing)} to {wd.as_posix()}.",
            working_dir=wd.as_posix(), ingested=(wd / "ingested.json").as_posix()), awaiting=(
            "Analyst-led: topic-coverage judgment (ISA 240) in Claude Code - ask it to run the fraud risk brainstorming "
            f"documenter on {inp.as_posix()}; it writes {', '.join(missing)} to {wd.as_posix()}, then re-run."))
    steps += [Step("Boilerplate / staleness check", [*mod, "boilerplate", "--ingested", ing, "--topic-coverage", j["topic_coverage.json"]]),
              Step("Evaluate hard gates and graduated flags",
                   [*mod, "flag", "--ingested", ing, "--topic-coverage", j["topic_coverage.json"],
                    "--escalation-fields", j["escalation_fields.json"], "-o", str(wd / "flags.json")]),
              Step("Export memo, register, escalation log, checklists",
                   [*mod, "export", "--ingested", ing, "--topic-coverage", j["topic_coverage.json"], "--flags", str(wd / "flags.json"),
                    "--register", j["register_rows.json"], "--escalation-fields", j["escalation_fields.json"], "-o", str(out),
                    "--handoff-dir", str(wd)])]
    return Plan(steps=steps)


def _fraud_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("fraud_risk", home))


# --- 03 pbc ---------------------------------------------------------------------------
_PBC_INPUTS = ["engagement_setup/Engagement_Setup_Package.xlsx", "audit_programs"]


def _pbc_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp = input_dir("pbc", home)
    missing = [p for p in _PBC_INPUTS if not (inp / p).exists() or ((inp / p).is_dir() and _empty(inp / p))]
    if missing:
        return Plan(blocked=f"Missing PBC inputs in {inp.as_posix()}: " + ", ".join(missing))
    mod = "audit_suite.pbc."
    steps = [Step("Generate engagement config", [PY, "-m", mod + "generate_config"]),
             Step("Extract PBC items from audit programs", [PY, "-m", mod + "extract_pbc_items"]),
             Step("Classify client submissions", [PY, "-m", mod + "match_submissions"]),
             Step("Run the PBC cycle (statuses, chase plan, tracker, dashboard)", [PY, "-m", mod + "cycle", *_iso(m.as_of)])]
    # What the previous cycle left for the team (the plan is rewritten by this run's last step).
    prev = working_dir("pbc", home) / "chase_plan.json"
    try:
        plan = json.loads(prev.read_text(encoding="utf-8")) if prev.is_file() else {}
    except ValueError:
        plan = {}
    letters = len(plan.get("letters_to_draft", []))
    review = len(plan.get("review_queue", []))
    detail = (f" Last cycle ({plan.get('as_of')}): {letters} chase letter(s) to draft, {review} submission(s) to review."
              if plan else "")
    return Plan(steps=steps,
                awaiting="Analyst-led: confirm flagged PBC items, resolve submissions the classifier can't decide, and draft "
                         "this cycle's chase letters with /run-pbc-chase (drafts only)." + detail,
                next_action=act("command", "/run-pbc-chase", home.as_posix(),
                                "Resolve the review queue, draft the chase letters from chase_plan.json, render them "
                                "(python -m audit_suite.pbc.render_chase) - nothing is sent.",
                                letters_to_draft=letters, review_queue=review))


def _pbc_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("pbc", home))


# --- 04 confirmations -----------------------------------------------------------------
def _has_sheet(path: Path, name: str) -> bool:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True)
        try:
            return name in wb.sheetnames
        finally:
            wb.close()
    except Exception:  # noqa: BLE001 - an unreadable file is simply not the input workbook
        return False


def _conf_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp_dir = input_dir("confirmations", home)
    inp = inp_dir / cfg["input"]
    if not inp.is_file():
        # Any name will do: the one workbook in Input/04 with an Engagement Setup tab (e.g. the blank template,
        # Confirmation_Input_Package.xlsx, filled in and saved under the firm's own name).
        found = [p for p in _files(inp_dir, ".xlsx") if "response" not in p.name.lower() and _has_sheet(p, "Engagement Setup")]
        if len(found) == 1:
            inp = found[0]
    if not inp.is_file():
        return Plan(blocked=f"Confirmation input workbook not found: {inp.as_posix()} "
                            "(set modules.confirmations.input in suite.yaml if it has another name)")
    argv = [PY, "-m", "audit_suite.confirmations.main", "--input", str(inp), "--stop-after", cfg["stop_after"]]
    responses = cfg.get("responses")
    if not responses:
        # The team's Response Log is picked up automatically: the one csv/xlsx in Input/04 (other than the input
        # workbook) whose name mentions 'response'.
        logs = [p for p in _files(inp_dir, ".csv", ".xlsx") if p.name != inp.name and "response" in p.name.lower()]
        if len(logs) == 1:
            responses = logs[0].name
    if responses:
        argv += ["--responses", str(inp_dir / responses)]
    if cfg.get("adapter"):
        argv += ["--adapter", cfg["adapter"]]
    if cfg.get("dispatch_date"):
        argv += ["--dispatch-date", cfg["dispatch_date"].isoformat()]
    argv += _iso(m.as_of)
    # Never --live from the suite: letters stay drafts and no Google API call is made.
    return Plan(steps=[Step(f"Run confirmation pipeline to '{cfg['stop_after']}' (dry run, draft-only)", argv)])


def _conf_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("confirmations", home))


# --- 05 leases --------------------------------------------------------------------------
def _lease_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp, wd = input_dir("leases", home), working_dir("leases", home)
    if not (inp / "contracts").is_dir() or _empty(inp / "contracts") or not list(inp.glob("*.xlsx")):
        return Plan(blocked=f"Lease inputs incomplete in {inp.as_posix()}: need contracts/ (PDFs) and the "
                            "ancillary workbook (.xlsx: population listing, IBR table, FX, materiality)")
    mod = "audit_suite.leases."
    steps = [Step("Extract contract text (OCR fallback)", [PY, "-m", mod + "step1_extract_text"]),
             Step("Validate contract population", [PY, "-m", mod + "step2_validate_population"])]
    records = sorted((wd / "lease_records").glob("*.json"))
    contracts = sorted({p.name.split("_")[0] for p in (inp / "contracts").glob("*.pdf")})
    # Documents that legitimately get no record of their own (a notice folded into its base
    # lease, a duplicate, a non-lease) are explained in abstraction_log.json: {contract_id: reason}.
    log_path = wd / "abstraction_log.json"
    try:
        explained = json.loads(log_path.read_text(encoding="utf-8")) if log_path.is_file() else {}
    except ValueError:
        return Plan(blocked=f"abstraction_log.json is not valid JSON: {log_path}")
    pending = [c for c in contracts if c not in {r.stem for r in records} and not str(explained.get(c) or "").strip()]
    lease_action = act("skill", "lease-contract-abstraction", " ".join(pending),
                       f"Phase 1: read and abstract {len(pending)} contract(s) into {(wd / 'lease_records').as_posix()} "
                       "(or record why a document needs no lease record, e.g. a notice or a duplicate).",
                       pending=pending)
    if not records:
        return Plan(steps=steps, next_action=lease_action, awaiting=(
            f"Analyst-led Phase 1: abstract each of the {len(contracts)} contracts into "
            f"{(wd / 'lease_records').as_posix()} in Claude Code, then re-run."))
    steps.append(Step(f"Recalculate {len(records)} lease record(s) and build workbook",
                      [PY, "-m", mod + "step3_run_pipeline", *_iso(m.as_of)]))
    if pending:
        return Plan(steps=steps, next_action=lease_action, awaiting=(
            f"{len(records)} of {len(contracts)} contracts are abstracted and recalculated ({len(explained)} explained in "
            f"abstraction_log.json); {len(pending)} have no lease record yet ({', '.join(pending)}). "
            "Abstract them or document why none is needed, then re-run."))
    return Plan(steps=steps)


def _lease_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("leases", home))


# --- 06 revenue ---------------------------------------------------------------------------
def _rev_packages(home: Path) -> list[Path]:
    """Each sub-folder of Input/06_Revenue_Contracts/ is one contract package (one customer
    arrangement: master agreement, order forms, amendments, side letters...)."""
    inp = input_dir("revenue", home)
    return sorted(p for p in inp.iterdir() if p.is_dir() and not p.name.startswith(".")) if inp.is_dir() else []


def _rev_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    pkgs = _rev_packages(home)
    if not pkgs:
        return _need_inputs("revenue", home, REGISTRY["revenue"].inputs_expected)
    out, wd = output_dir("revenue", home), working_dir("revenue", home)
    steps, pending = [], []
    for pkg in pkgs:
        steps.append(Step(f"Stage '{pkg.name}' as readable text",
                          [PY, "-m", "audit_suite.revenue.extract_text", str(pkg), str(wd / "staging" / pkg.name)]))
        # The reviewer writes its structured review to Working/06 (Output/06 still read, for earlier engagements).
        review = next((d / f"{pkg.name}.json" for d in (wd, out) if (d / f"{pkg.name}.json").is_file()), None)
        if review is not None:
            steps.append(Step(f"Render '{pkg.name}' memo, workbook and PDF",
                              [PY, "-m", "audit_suite.revenue.render_outputs", "contract", str(review), "--out-dir", str(out)]))
        else:
            pending.append(pkg)
    if pending:
        first = pending[0]
        return Plan(steps=steps, next_action=act(
            "command", "/review-contract", first.as_posix(),
            f"Five-step model review by the revenue-contract-reviewer subagent ({len(pending)} package(s) pending: "
            f"{', '.join(p.name for p in pending)}; for several, /review-portfolio {input_dir('revenue', home).as_posix()}).",
            pending=[p.name for p in pending]),
            awaiting=(f"Analyst-led: IFRS 15 / ASC 606 review pending for {len(pending)} of {len(pkgs)} contract package(s) "
                      f"({', '.join(p.name for p in pending)}) - /review-contract <package folder>, then re-run."))
    rollup = wd / "portfolio-rollup.json"
    if rollup.is_file():
        steps.append(Step("Render the portfolio rollup workbook and PDF",
                          [PY, "-m", "audit_suite.revenue.render_outputs", "portfolio", str(rollup), "--out-dir", str(out)]))
    # The Word findings summary across every reviewed package (every module ships one beside its spreadsheets).
    steps.append(Step("Write the revenue findings summary (Word)",
                      [PY, "-m", "audit_suite.revenue.report_doc", "--working", str(wd), "--out-dir", str(out)]))
    return Plan(steps=steps)


def _rev_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("revenue", home))


# --- 07 je_testing ------------------------------------------------------------------------
JE_DEFAULT_CONFIG = PACKAGE_DIR / "je_testing" / "default_config.yaml"


def _je_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    inp, wd, out = input_dir("je_testing", home), working_dir("je_testing", home), output_dir("je_testing", home)
    # JE settings (column_mapping.json, engagement_config.yaml) are team files, not client documents:
    # they live in Working/07_JE_Testing/ (Input/ is still read, for engagements set up earlier).
    # Conventional file names are picked up automatically; suite.yaml only needs them if named differently.
    def _setting(name):
        return next((d / name for d in (wd, inp) if (d / name).is_file()), wd / name)
    if not cfg.get("engagement_config") and _setting("engagement_config.yaml").is_file():
        cfg = {**cfg, "engagement_config": "engagement_config.yaml"}
    if not cfg.get("mapping") and _setting("column_mapping.json").is_file():
        cfg = {**cfg, "mapping": "column_mapping.json"}
    overlay = _setting(cfg["engagement_config"]) if cfg.get("engagement_config") else None
    if overlay and not overlay.is_file():
        return Plan(blocked=f"JE engagement_config not found: {overlay.as_posix()}")
    steps = []
    if cfg["source"] == "audit_prep_gl":
        data_dir = input_dir("audit_prep", home)
        if _empty(data_dir):
            return Plan(blocked=f"source: audit_prep_gl, but {data_dir.as_posix()} has no GL to convert")
        # The binder's settings may be Excel or YAML; audit_prep exports them for the JE adapter,
        # so je_testing never imports audit_prep (modules talk only through the suite layer).
        prep_settings = wd / "audit_prep_settings.yaml"
        steps.append(Step("Export the binder's engagement settings for the JE adapter",
                          [PY, "-m", "audit_suite.audit_prep.engagement_settings", "--export-yaml-from", str(data_dir),
                           "--out", str(prep_settings)]))
        adapter = [PY, "-m", "audit_suite.je_testing.adapters.audit_prep_gl", "--data-dir", str(data_dir),
                   "--settings", str(prep_settings), "--out-dir", str(wd), "--base-config", str(JE_DEFAULT_CONFIG)]
        if overlay:
            adapter += ["--engagement-config", str(overlay)]
        steps.append(Step("Convert the audit-prep GL into JE-engine input", adapter))
        gl, sheet, mapping, config = wd / "je_input.xlsx", "GL_Journal_Entries", None, wd / "config_used.yaml"
    else:
        gl = inp / cfg["input"] if cfg.get("input") else None
        if gl is None:
            exports = _files(inp, ".xlsx", ".xls", ".csv")
            if len(exports) != 1:
                return Plan(blocked=(f"Put exactly one GL export (.xlsx/.csv) in {inp.as_posix()}, or name it in "
                                     f"modules.je_testing.input (found {len(exports)})"))
            gl = exports[0]
        if not gl.is_file():
            return Plan(blocked=f"GL export not found: {gl.as_posix()}")
        sheet = cfg.get("sheet")
        mapping = _setting(cfg["mapping"]) if cfg.get("mapping") else None
        if mapping and not mapping.is_file():
            return Plan(blocked=f"Column mapping file not found: {mapping.as_posix()}")
        config = JE_DEFAULT_CONFIG
        if overlay:
            config = wd / "config_used.yaml"
            steps.append(Step("Merge engagement JE settings over the defaults",
                              [PY, "-m", "audit_suite.je_testing.config_utils", "--base", str(JE_DEFAULT_CONFIG),
                               "--overlay", str(overlay), "--out", str(config)]))
    argv = [PY, "-m", "audit_suite.je_testing.main", "--input", str(gl), "--config", str(config), "--output-dir", str(out),
            "--working-dir", str(wd)]
    if sheet:
        argv += ["--sheet", sheet]
    if mapping:
        argv += ["--mapping", str(mapping)]
    if not cfg.get("narrative"):
        argv.append("--skip-narrative")   # deterministic by default; the narrative layer is opt-in (needs an API key)
    steps.append(Step("Run 15-rule JE screen, score and export workpaper", argv))
    # The Word findings report beside the workpaper (every module ships one).
    steps.append(Step("Write the JE testing summary report (Word)",
                      [PY, "-m", "audit_suite.je_testing.generate_docx_summary",
                       "--flagged", str(wd / "flagged_entries.json"),
                       "--output", str(out / "JE_Testing_Summary_Report.docx")]))
    return Plan(steps=steps)


def _je_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("je_testing", home))


# --- 08 audit_prep --------------------------------------------------------------------------
def _prep_plan(home: Path, cfg: dict, m: SuiteManifest) -> Plan:
    data = input_dir("audit_prep", home)
    if _empty(data):
        return _need_inputs("audit_prep", home, REGISTRY["audit_prep"].inputs_expected)
    # The orchestrator passes the dedicated modules that actually ran this time; if one was
    # disabled, blocked or failed, audit_prep falls back to its built-in step rather than
    # leaving that binder tab empty.
    delegate = cfg.get("_delegate", [k for k in ("confirmations", "pbc") if m.enabled(k)])
    argv = [PY, "-m", "audit_suite.audit_prep.pipeline", "--data-dir", str(data),
            "--out", str(output_dir("audit_prep", home) / "Audit_Evidence_Binder.xlsx")]
    if cfg.get("tie_out_overrides"):
        # The team's per-account approvals are a working file, not client evidence: Working/08 first
        # (Input/08 is still read, for engagements set up earlier).
        ov = next((d / cfg["tie_out_overrides"] for d in (working_dir("audit_prep", home), data)
                   if (d / cfg["tie_out_overrides"]).is_file()), working_dir("audit_prep", home) / cfg["tie_out_overrides"])
        if not ov.is_file():
            return Plan(blocked=f"tie_out_overrides file not found: {ov.as_posix()}")
        argv += ["--tie-out-overrides", str(ov)]
    if cfg.get("continue_on_tie_out_failure"):
        argv.append("--continue-on-tie-out-failure")
    if cfg.get("skip_findings_report"):
        argv.append("--skip-findings-report")
    if delegate:
        argv += ["--delegate", ",".join(delegate)]
    return Plan(steps=[Step("Run fieldwork pipeline and assemble binder"
                            + (f" (delegating {', '.join(delegate)})" if delegate else ""), argv)])


def _prep_outputs(home: Path, cfg: dict) -> list[Path]:
    return _files(output_dir("audit_prep", home))


# Run order = audit order: plan -> request -> evidence -> fieldwork/binder.
REGISTRY: dict[str, ModuleSpec] = {s.key: s for s in [
    ModuleSpec("risk_memo", "Risk Assessment Memo (ISA 315)", "1 Planning", "risk_memo", ("docx", "openpyxl"),
               "Risk memo (Word) and risk matrix (Excel) from prior-year file, questionnaire and team discussion.",
               "the risk assessment input package (.xlsx), engagement team discussion minutes (mandatory), prior-year "
               "audit file extract, and where applicable SOC 1 / specialist reports (.docx/.pdf)",
               _risk_plan, _risk_outputs),
    ModuleSpec("fraud_risk", "Fraud Risk Brainstorming (ISA 240)", "1 Planning", "fraud_risk", ("docx", "openpyxl"),
               "Fraud brainstorming memo, fraud risk register, escalation log and pre-session checklists from session notes.",
               "the fraud brainstorming input workbook (.xlsx: engagement metadata, team & components, session log, "
               "fraud / whistleblower logs, prior-year memo excerpt) and every session-notes / component .docx it lists",
               _fraud_plan, _fraud_outputs),
    ModuleSpec("pbc", "PBC List & Client Chase", "2 Requests", "pbc", ("pdfplumber", "openpyxl"),
               "PBC list from audit programs, receipt matching, confidentiality/privacy gates, chase status.",
               "audit_programs/ (.docx/.pdf audit programs), engagement_setup/Engagement_Setup_Package.xlsx, "
               "fieldwork/ (sample request workbooks), submissions/Submission_Log.xlsx (what the client sent)",
               _pbc_plan, _pbc_outputs),
    ModuleSpec("confirmations", "External Confirmations", "3 Evidence", "confirmations",
               ("pandas", "openpyxl", "googleapiclient", "dotenv"),
               "Bank/AR/legal/intercompany letters, dispatch log, tracking, chase, reconciliation, exceptions.",
               "the confirmation input workbook (.xlsx: engagement setup, bank/AR/legal/intercompany populations, "
               "GL extract, related-party list, FX rates) and optionally the team's response log (.csv/.xlsx)",
               _conf_plan, _conf_outputs),
    ModuleSpec("leases", "Lease Abstraction (IFRS 16 / ASC 842)", "3 Evidence", "leases",
               ("pydantic", "pdfplumber", "openpyxl"),
               "Contract abstraction, discount rates, classification, amortisation, independent recalculation.",
               "contracts/ (every lease, amendment and notice as PDF) and the ancillary workbook (.xlsx: population "
               "listing, IBR table, FX rates, SSP data, related parties, materiality, optional client schedule)",
               _lease_plan, _lease_outputs),
    ModuleSpec("revenue", "Revenue Contract Review (IFRS 15 / ASC 606)", "3 Evidence", "revenue", ("docx", "reportlab"),
               "Five-step model review of customer contracts with clause and standard citations; memo, workbook, PDF.",
               "one sub-folder per customer contract package (master agreement, order forms, amendments, side "
               "letters) as .docx/.pdf/.txt",
               _rev_plan, _rev_outputs),
    ModuleSpec("je_testing", "JE Testing & Anomaly Screener (15 rules)", "4 Fieldwork & Binder", "je_testing",
               ("pandas", "scipy", "docx", "yaml"),
               "Benford, timing, account-pair, SoD, approval-limit, reversal, description, preparer, related-party, "
               "document-support and restricted-account rules with transparent scoring. A deeper screen alongside "
               "the binder's built-in JE testing, which remains the system of record.",
               "one GL journal export (.xlsx/.csv; reference sheets such as Chart_of_Accounts, Preparer_Roster, "
               "Approval_Limits in the same workbook)",
               _je_plan, _je_outputs),
    ModuleSpec("audit_prep", "Audit Prep & Evidence Binder", "4 Fieldwork & Binder", "core", ("yaml", "openpyxl"),
               "TB/GL tie-out, lead schedules, reconciliations, JE testing, sampling, SoD, variances, binder.",
               "Engagement_Settings.xlsx (blank template in templates/08_Audit_Prep_Binder/), "
               "A1/A2 trial balance + GL detail, A3 sub-ledgers, optional A5 prior-year, A6 confirmations, "
               "A7 access log, and the PBC request list",
               _prep_plan, _prep_outputs),
]}
