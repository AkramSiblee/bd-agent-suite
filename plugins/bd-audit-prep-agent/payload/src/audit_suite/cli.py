"""audit-suite: one command line for every module.

    audit-suite modules                       list modules, their audit phase and install status
    audit-suite list                          client engagements in the product's engagements/ folder
    audit-suite init <Client_Name_FY> [--with-samples | --sample bd]
                                              create engagements/<Client_Name_FY>/: suite.yaml + Input/ Output/ Working/
                                              with one sub-folder per module (and a Folder_Guide.txt)
    audit-suite status [--home H] [--json]    what would run, what is blocked, what exists already
    audit-suite run [--home H] [--modules a,b]
                                              run modules in audit order; writes Output/00_Suite_Index/

Each module can still be run on its own (python -m audit_suite.<module>....) with
AUDIT_SUITE_HOME pointing at the engagement folder; see docs/<module>/.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from audit_suite import __version__
from audit_suite.core.layout import create_layout
from audit_suite.core.manifest import MANIFEST_NAME, ManifestError, write_template
from audit_suite.core.paths import (suite_working_dir, BD_SAMPLE_HOME, ENGAGEMENTS_DIR, MODULES, REPO_ROOT, SAMPLE_HOME, TEMPLATE_NAME,
                                    resolve_engagement, suite_home, working_dir)

FRAUD_WORKED_EXAMPLE = REPO_ROOT / "tests" / "fraud_risk" / "fixtures" / "thornbury" / "worked_example"
SAMPLE_WORKING = ("07_JE_Testing/column_mapping.json", "07_JE_Testing/engagement_config.yaml", "03_PBC_Requests/config", "05_Leases/raw_text", "05_Leases/lease_records", "05_Leases/validation_flags.json",
                  "05_Leases/abstraction_log.json")


def _ignore_junk(src_dir, names):
    return [n for n in names if n == "__pycache__" or n.startswith("~$")]


def cmd_modules(_args) -> int:
    from audit_suite.core.registry import REGISTRY
    print(f"audit-suite {__version__}\n")
    for spec in sorted(REGISTRY.values(), key=lambda s: s.phase):
        missing = spec.missing_dependencies()
        state = "installed" if not missing else f"NOT INSTALLED - pip install \"audit-prep-agent[{spec.extra}]\""
        print(f"  {spec.phase:<22} {spec.key:<14} {spec.title}\n  {'':<22} {'':<14} {state}")
    return 0


def cmd_init(args) -> int:
    if getattr(args, "sample", None) == "uk":
        args.with_samples = True
    home = resolve_engagement(args.home)
    if home.name.startswith("_TEMPLATE"):
        print("Choose a client name, not the template's (e.g. audit-suite init Client_ABC_FY2026).", file=sys.stderr)
        return 1
    if (home / MANIFEST_NAME).exists() and not args.force:
        print(f"{home / MANIFEST_NAME} already exists (use --force to overwrite suite.yaml only).", file=sys.stderr)
        return 1
    home.mkdir(parents=True, exist_ok=True)
    if getattr(args, "sample", None) == "bd":
        if not (BD_SAMPLE_HOME / "Input").is_dir():
            print("The Bangladesh sample ships with the source checkout only.", file=sys.stderr)
            return 1
        shutil.copytree(BD_SAMPLE_HOME / "Input", home / "Input", dirs_exist_ok=True, ignore=_ignore_junk)
        create_layout(home)
        path = home / MANIFEST_NAME
        path.write_text((BD_SAMPLE_HOME / MANIFEST_NAME).read_text(encoding="utf-8")
                        .replace("name: Bangladesh Sample Engagement", f"name: {args.name or home.name}"),
                        encoding="utf-8")
        print(f"Bangladesh sample engagement ready: {home}\n  settings: {path}\n"
              f"Next:\n  audit-suite run --home \"{home}\"")
        return 0
    if args.with_samples:
        if not (SAMPLE_HOME / "Input").is_dir():
            print("Sample data ships with the source checkout only; --with-samples is unavailable here.", file=sys.stderr)
            return 1
        shutil.copytree(SAMPLE_HOME / "Input", home / "Input", dirs_exist_ok=True, ignore=_ignore_junk)
        # Only the sample's genuine working files (not anything a previous run or test left behind):
        # generated PBC config and the lease extraction + Phase 1 records.
        for rel in SAMPLE_WORKING:
            src = SAMPLE_HOME / "Working" / rel
            if src.is_dir():
                shutil.copytree(src, home / "Working" / rel, dirs_exist_ok=True, ignore=_ignore_junk)
            elif src.is_file():
                (home / "Working" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, home / "Working" / rel)
        # The fraud documenter's judgment step is done by Claude in-session. For the demo, use the
        # sample's published worked example so the deterministic steps can be shown end to end.
        wd = working_dir("fraud_risk", home)
        wd.mkdir(parents=True, exist_ok=True)
        for name in ("topic_coverage.json", "escalation_fields.json", "register_rows.json"):
            if (FRAUD_WORKED_EXAMPLE / name).is_file():
                shutil.copy2(FRAUD_WORKED_EXAMPLE / name, wd / name)
    create_layout(home)
    if args.with_samples and (SAMPLE_HOME / MANIFEST_NAME).is_file():
        path = home / MANIFEST_NAME
        path.write_text((SAMPLE_HOME / MANIFEST_NAME).read_text(encoding="utf-8")
                        .replace("name: Sample Engagement", f"name: {args.name or home.name}"), encoding="utf-8")
    else:
        path = write_template(home, args.name or home.name)
    print(f"Engagement folder ready: {home}\n"
          f"  settings: {path}\n"
          f"  put client documents in: {home / 'Input'}  (one folder per module - see Folder_Guide.txt)\n"
          f"  results will appear in:  {home / 'Output'}\n"
          f"Next:\n  audit-suite status --home \"{home}\"\n  audit-suite run --home \"{home}\"")
    return 0


def cmd_status(args) -> int:
    from audit_suite.core.orchestrator import status, status_detail
    home = resolve_engagement(args.home) if args.home else suite_home()
    if args.json:
        import json
        print(json.dumps(status_detail(home), indent=2))
        return 0
    print(f"Suite home: {home}\n")
    for key, state, note in status(home):
        print(f"  {key:<14} {state:<26} {note}")
    return 0


def cmd_run(args) -> int:
    from audit_suite.core.orchestrator import AWAITING, COMPLETED, DISABLED, NOT_RUN, run
    home = resolve_engagement(args.home) if args.home else suite_home()
    if home.name.startswith("_TEMPLATE"):
        print("That is the empty template. Copy it (or run audit-suite init <Client_Name>) and run the copy.", file=sys.stderr)
        return 2
    only = [m.strip() for m in args.modules.split(",")] if args.modules else None
    if only and set(only) - set(MODULES):
        print(f"--modules accepts {', '.join(MODULES)}", file=sys.stderr)
        return 2
    result = run(home, only=only)
    print(f"Suite run for '{result.manifest.name}' ({home})\n")
    for m in result.modules:
        print(f"  {m.module:<14} {m.status:<26} {m.detail}")
    print(f"\nSuite Index:   {result.index_path}")
    print(f"Status (JSON): {suite_working_dir(home) / 'suite_status.json'}")
    bad = [m for m in result.modules if m.status not in (COMPLETED, AWAITING, DISABLED, NOT_RUN)]
    return 1 if bad else 0


def cmd_list(_args) -> int:
    """Client engagements inside the product's engagements/ folder."""
    from audit_suite.core.manifest import load_manifest
    if not ENGAGEMENTS_DIR.is_dir():
        print(f"No engagements folder at {ENGAGEMENTS_DIR}")
        return 0
    rows = [d for d in sorted(ENGAGEMENTS_DIR.iterdir()) if d.is_dir() and not d.name.startswith(("_", "."))]
    print(f"Engagements in {ENGAGEMENTS_DIR}:")
    if not rows:
        print("  (none yet - create one with: audit-suite init <Client_Name_FY>)")
    for d in rows:
        try:
            name = load_manifest(d).name
        except ManifestError:
            name = "(no valid suite.yaml)"
        idx = next((p for p in (suite_working_dir(d) / "suite_status.json",
                                 d / "Output" / "00_Suite_Index" / "suite_status.json") if p.is_file()),
                   suite_working_dir(d) / "suite_status.json")
        last = "never run" if not idx.is_file() else "last run " + __import__("json").loads(idx.read_text(encoding="utf-8"))["finished_utc"][:16].replace("T", " ") + " UTC"
        print(f"  {d.name:<32} {name:<32} {last}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="audit-suite", description="Audit Prep Agent")
    p.add_argument("--version", action="version", version=f"audit-suite {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("modules", help="list modules and install status").set_defaults(fn=cmd_modules)
    sub.add_parser("list", help="list client engagements in the engagements/ folder").set_defaults(fn=cmd_list)
    i = sub.add_parser("init", help="create a client engagement (a bare name goes in engagements/)")
    i.add_argument("home"); i.add_argument("--name"); i.add_argument("--with-samples", action="store_true")
    i.add_argument("--sample", choices=("uk", "bd"),
                   help="bd = the Bangladesh sample (binder + JE screen); uk = the original sample (same as --with-samples)")
    i.add_argument("--force", action="store_true"); i.set_defaults(fn=cmd_init)
    s = sub.add_parser("status", help="show what would run"); s.add_argument("--home")
    s.add_argument("--json", action="store_true", help="machine-readable plan with next actions (used by /run-engagement)")
    s.set_defaults(fn=cmd_status)
    r = sub.add_parser("run", help="run modules in audit order")
    r.add_argument("--home"); r.add_argument("--modules", help=f"comma-separated subset of: {', '.join(MODULES)}")
    r.set_defaults(fn=cmd_run)
    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except ManifestError as e:
        print(f"suite.yaml problem: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
