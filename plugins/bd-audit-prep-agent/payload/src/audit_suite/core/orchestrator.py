"""Run the enabled modules in audit order and record exactly what happened."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from audit_suite.core.layout import tidy_engagement
from audit_suite.core.manifest import SuiteManifest, load_manifest
from audit_suite.core.paths import MODULES, PACKAGE_DIR, input_dir, suite_output_dir, suite_working_dir, working_dir
from audit_suite.core.registry import REGISTRY, Plan, act

# Status vocabulary shown in the Suite Index (never "passed"/"clean": a module can
# complete and still report exceptions that need the engagement team).
COMPLETED = "COMPLETED"
AWAITING = "AWAITING ANALYST"
BLOCKED = "BLOCKED - INPUTS MISSING"
FAILED = "FAILED"
HALTED = "HALTED (fail-closed)"
DISABLED = "NOT IN SCOPE"
NOT_RUN = "NOT RUN THIS TIME"
NOT_INSTALLED = "NOT INSTALLED"


@dataclass
class StepResult:
    module: str
    label: str
    argv: list[str]
    returncode: int
    seconds: float
    log: Path


@dataclass
class ModuleResult:
    module: str
    status: str
    detail: str = ""
    steps: list[StepResult] = field(default_factory=list)
    outputs: list[Path] = field(default_factory=list)
    next_action: dict | None = None


@dataclass
class RunResult:
    home: Path
    manifest: SuiteManifest
    started: datetime
    finished: datetime
    modules: list[ModuleResult]
    index_path: Path | None = None


def _run_step(module: str, n: int, step, home: Path, log_dir: Path) -> StepResult:
    env = {**os.environ, "AUDIT_SUITE_HOME": str(home), "PYTHONIOENCODING": "utf-8"}
    # Pin every step to THIS checkout's code: the step runs in the module's working folder, so a relative PYTHONPATH
    # (e.g. "src") would no longer resolve, and another installed copy of audit_suite (another edition) could run instead.
    src = str(PACKAGE_DIR.parent)
    env["PYTHONPATH"] = os.pathsep.join([src] + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != src])
    log = log_dir / f"{module}_{n:02d}.log"
    t0 = time.monotonic()
    cwd = working_dir(module, home)
    cwd.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(step.argv, cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    secs = time.monotonic() - t0
    log.write_text(f"$ {' '.join(step.argv)}\n# exit {proc.returncode} in {secs:.1f}s\n\n"
                   f"--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}", encoding="utf-8")
    return StepResult(module, step.label, step.argv, proc.returncode, secs, log)


def run(home: Path, only: list[str] | None = None, write_index: bool = True) -> RunResult:
    home = Path(home).resolve()
    manifest = load_manifest(home)
    tidy_engagement(home)        # Input/Output hold only client documents; refresh Folder_Guide.txt
    selected = [m for m in MODULES if (only is None or m in only)]
    out_dir = suite_output_dir(home)
    log_dir = suite_working_dir(home) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    results: dict[str, ModuleResult] = {}

    order = sorted(REGISTRY.values(), key=lambda s: s.phase)  # audit order
    for spec in order:
        key = spec.key
        cfg = dict(manifest.modules[key])
        if not cfg["enabled"]:
            results[key] = ModuleResult(key, DISABLED, "Disabled in suite.yaml")
            continue
        if key not in selected:
            results[key] = ModuleResult(key, NOT_RUN, "Not selected for this run (--modules); outputs listed are from an earlier run.",
                                        outputs=spec.outputs(home, cfg))
            continue
        missing = spec.missing_dependencies()
        if missing:
            results[key] = ModuleResult(key, NOT_INSTALLED, f"Install with: pip install \"audit-prep-agent[{spec.extra}]\" "
                                                            f"(missing: {', '.join(missing)})",
                                        next_action=act("install", f"audit-prep-agent[{spec.extra}]", "",
                                                        f"Missing Python packages: {', '.join(missing)}"))
            continue
        if key == "audit_prep":
            # Delegate to a dedicated module that ran now, or ran earlier and left its outputs.
            cfg["_delegate"] = [k for k in ("confirmations", "pbc") if results.get(k) and (
                results[k].status in (COMPLETED, AWAITING) or (results[k].status == NOT_RUN and results[k].outputs))]
        plan: Plan = spec.plan(home, cfg, manifest)
        if plan.blocked:
            results[key] = ModuleResult(key, BLOCKED, plan.blocked, outputs=spec.outputs(home, cfg),
                                        next_action=act("inputs", key, "", plan.blocked))
            continue
        mres = ModuleResult(key, COMPLETED)
        for n, step in enumerate(plan.steps, 1):
            sr = _run_step(key, n, step, home, log_dir)
            mres.steps.append(sr)
            if sr.returncode != 0:
                log_text = sr.log.read_text(encoding="utf-8")
                halted = key == "audit_prep" and "PIPELINE HALTED" in log_text
                mres.status = HALTED if halted else FAILED
                mres.detail = (f"Step '{step.label}' stopped (exit {sr.returncode}); see {sr.log.name}." +
                               (" Tie-out break: review, then set continue_on_tie_out_failure or use --interactive."
                                if halted else ""))
                untied = re.findall(r"([A-Z]+\d+) \(diff=(-?[\d,]+\.\d{2})\)", log_text)
                mres.next_action = (
                    act("decision", "tie-out break", "",
                        "audit_prep halted fail-closed on an untied account. The engagement team must investigate, "
                        "then either correct the data or record an explicit per-account approval (account, accepted "
                        "difference, reason, authoriser) in the tie_out_overrides file.",
                        log=sr.log.as_posix(),
                        untied_accounts=[{"account_number": a, "difference": float(d.replace(",", ""))} for a, d in untied],
                        overrides_file=(working_dir("audit_prep", home) / (cfg.get("tie_out_overrides") or "tie_out_overrides.yaml")).as_posix(),
                        override_rejected="override file rejected" in log_text)
                    if halted else
                    act("investigate", step.label, "", f"Step failed with exit {sr.returncode}.", log=sr.log.as_posix()))
                break
        else:
            if plan.awaiting:
                mres.status, mres.detail, mres.next_action = AWAITING, plan.awaiting, plan.next_action
        if key == "audit_prep" and cfg.get("_delegate") and mres.status == COMPLETED:
            mres.detail = "Confirmation/PBC steps delegated to: " + ", ".join(cfg["_delegate"]) + ". " + mres.detail
        mres.outputs = spec.outputs(home, cfg)
        results[key] = mres

    run_result = RunResult(home, manifest, started, datetime.now(timezone.utc),
                           [results[s.key] for s in order])
    write_status_json(run_result, suite_working_dir(home) / STATUS_JSON)
    if write_index:
        from audit_suite.core.index_workbook import write_index
        run_result.index_path = write_index(run_result, out_dir / "Suite_Index.xlsx")
    return run_result


STATUS_JSON = "suite_status.json"


def _rel(p: Path, home: Path) -> str:
    try:
        return Path(p).resolve().relative_to(home).as_posix()
    except ValueError:
        return Path(p).as_posix()


def write_status_json(result: "RunResult", path: Path) -> Path:
    """Machine-readable run status for /run-engagement: per module its status, plain-language
    detail, structured next_action, outputs and step logs (paths relative to the suite home)."""
    doc = {
        "engagement": result.manifest.name, "home": result.home.as_posix(),
        "as_of": result.manifest.as_of.isoformat() if result.manifest.as_of else None,
        "started_utc": result.started.isoformat(), "finished_utc": result.finished.isoformat(),
        "modules": [{
            "module": m.module, "title": REGISTRY[m.module].title, "phase": REGISTRY[m.module].phase,
            "status": m.status, "detail": m.detail, "next_action": m.next_action,
            "outputs": [_rel(p, result.home) for p in m.outputs],
            "steps": [{"label": s.label, "exit": s.returncode, "log": _rel(s.log, result.home)} for s in m.steps],
        } for m in result.modules],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def status_detail(home: Path) -> list[dict]:
    """Dry plan for every module as dicts with the structured next_action (audit-suite status --json)."""
    home = Path(home).resolve()
    manifest = load_manifest(home)
    out = []
    for spec in sorted(REGISTRY.values(), key=lambda s: s.phase):
        cfg = manifest.modules[spec.key]
        row = {"module": spec.key, "title": spec.title, "phase": spec.phase}
        if not cfg["enabled"]:
            out.append({**row, "state": DISABLED})
            continue
        missing = spec.missing_dependencies()
        if missing:
            out.append({**row, "state": NOT_INSTALLED,
                        "next_action": act("install", f"audit-prep-agent[{spec.extra}]")})
            continue
        plan = spec.plan(home, cfg, manifest)
        out.append({**row, "state": BLOCKED if plan.blocked else "READY", "steps": [s.label for s in plan.steps],
                    "note": plan.blocked or plan.awaiting, "next_action": plan.next_action,
                    "outputs": [_rel(p, home) for p in spec.outputs(home, cfg)]})
    return out


def status(home: Path) -> list[tuple[str, str, str]]:
    """Dry look at every module: would it run, what is it waiting on, what exists already."""
    home = Path(home).resolve()
    manifest = load_manifest(home)
    rows = []
    for spec in sorted(REGISTRY.values(), key=lambda s: s.phase):
        cfg = manifest.modules[spec.key]
        if not cfg["enabled"]:
            rows.append((spec.key, DISABLED, "")); continue
        missing = spec.missing_dependencies()
        if missing:
            rows.append((spec.key, NOT_INSTALLED, f"pip install \"audit-prep-agent[{spec.extra}]\"")); continue
        plan = spec.plan(home, cfg, manifest)
        outs = spec.outputs(home, cfg)
        state = BLOCKED if plan.blocked else ("READY" + (f" ({len(plan.steps)} step(s))" if plan.steps else ""))
        note = plan.blocked or plan.awaiting or ""
        rows.append((spec.key, state, (note + f" | {len(outs)} output file(s) on disk").strip(" |")))
    return rows
