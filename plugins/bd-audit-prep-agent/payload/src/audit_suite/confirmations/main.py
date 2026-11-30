"""
Confirmation Management Agent — CLI entrypoint.

Runs the eight steps in order and stops after the one named by
--stop-after (default: intake):

  intake -> templates -> dispatch -> tracking -> chase -> reconciliation
  -> exceptions -> workpaper

Step 3 (and Step 5's chase drafts) default to a DRY RUN — no real Gmail
draft or Drive upload, placeholder ids only — so the full pipeline works
with no Google Cloud setup. Pass --live once GMAIL_CREDENTIALS_PATH /
AUDIT_TEAM_MAILBOX / DRIVE_ROOT_FOLDER_ID are configured in .env (see
README.md "Google Workspace setup"). Nothing is ever sent.

Usage:
    python -m audit_suite.confirmations.main --input sample_data/confirmation-management-input-package.xlsx
    python -m audit_suite.confirmations.main --input /path/to/real_engagement.xlsx --stop-after intake

    # Client workbook doesn't match io-spec.md's canonical tab/column layout:
    python -m audit_suite.confirmations.main --input /path/to/client_export.xlsx --adapter example_client

    # Full pipeline to the Excel workpaper, with responses received so far:
    python -m audit_suite.confirmations.main --stop-after workpaper \\
        --responses sample_data/sample-response-log.csv --dispatch-date 2025-12-17 --as-of 2026-01-23

    # Actually create Gmail drafts + Drive uploads (requires .env setup):
    python -m audit_suite.confirmations.main --stop-after dispatch --live
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from . import config
from . import tracking as trk
from .chase import run_chase, summarize_chase
from .dispatch import dispatch_all, summarize_dispatch
from .exception_schedule import consolidate, summarize_exceptions
from .intake import load_all, summarize
from .intake_adapters import list_adapters
from .reconciliation import reconcile_all, summarize_reconciliation
from .templates import draft_all, summarize_drafting
from .workpaper import build_workpaper

load_dotenv()

STAGES = ["intake", "templates", "dispatch", "tracking", "chase", "reconciliation", "exceptions", "workpaper"]


def _iso_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got '{text}'") from exc


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Confirmation Management Agent")
    parser.add_argument(
        "--input",
        type=Path,
        default=config.DEFAULT_SAMPLE_WORKBOOK,
        help="Path to the engagement input workbook (see docs/io-spec.md for the required tabs).",
    )
    parser.add_argument(
        "--adapter",
        default=None,
        help=(
            "Name of a registered intake adapter (src/audit_suite/confirmations/intake_adapters/) "
            "to normalize a client workbook that doesn't match io-spec.md's canonical tab/"
            "column layout, before validation runs. Omit if the workbook already matches "
            f"io-spec.md exactly. Registered: {', '.join(list_adapters()) or '(none)'}"
        ),
    )
    parser.add_argument("--stop-after", choices=STAGES, default="intake", help="Pipeline stage to stop after.")
    parser.add_argument(
        "--responses",
        type=Path,
        default=None,
        help=(
            "Team-maintained Response Log (csv/xlsx, io-spec.md 1.9). When --input is the sample workbook and this is "
            f"omitted, {config.SAMPLE_RESPONSE_LOG.name} is used."
        ),
    )
    parser.add_argument("--dispatch-date", type=_iso_date, default=None,
                        help="Date the requests were (or will be) sent, YYYY-MM-DD. Default: today.")
    parser.add_argument("--as-of", type=_iso_date, default=None,
                        help="Status date for chase cadence and the workpaper, YYYY-MM-DD. Default: today.")
    parser.add_argument("--out", type=Path, default=None, help="Workpaper output path. Default: outputs/<EngagementCode>_Confirmation_Workpaper.xlsx")
    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Actually create Gmail drafts and Drive uploads for Steps 3 and 5 (requires "
            "GMAIL_CREDENTIALS_PATH / AUDIT_TEAM_MAILBOX / DRIVE_ROOT_FOLDER_ID in .env). "
            "Without this flag, both run as a dry run with no Google API calls."
        ),
    )
    return parser


def _remembered_dispatch_date(given: date | None, engagement: dict, out_path: Path | None) -> tuple[date, str]:
    """The date the requests went out drives every chase. The chase step is stateless, so if each run assumed
    'sent today', nothing would ever be chased. The first run's date is remembered per engagement (Working/04, or
    next to --out) and reused until the team gives --dispatch-date / modules.confirmations.dispatch_date."""
    import json
    from audit_suite.core.paths import working_dir
    state = (Path(out_path).parent if out_path else working_dir("confirmations")) / "dispatch_state.json"
    code = str(engagement.get("Engagement Code", ""))
    saved = {}
    try:
        saved = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if given is not None:
        note = f"Requests treated as sent on {given.isoformat()} (date given for this run)."
    elif saved.get("engagement_code") == code and saved.get("dispatch_date"):
        given = date.fromisoformat(saved["dispatch_date"])
        note = (f"Requests treated as sent on {given.isoformat()} — the date of the first run, remembered in "
                f"{state.name}. Set modules.confirmations.dispatch_date in suite.yaml if they went out on another day.")
    else:
        given = date.today()
        note = (f"First run for this engagement: requests treated as sent today ({given.isoformat()}); later runs reuse "
                "this date so chasing works.")
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"engagement_code": code, "dispatch_date": given.isoformat()}), encoding="utf-8")
    except OSError:
        pass
    return given, note


def run(input_path: Path, stop_after: str, adapter: str | None = None, live: bool = False, *,
        responses: Path | None = None, dispatch_date: date | None = None, as_of: date | None = None,
        out_path: Path | None = None) -> int:
    def done(stage: str) -> bool:
        return STAGES.index(stage) >= STAGES.index(stop_after)

    print(f"Loading and validating: {input_path}" + (f" (adapter: {adapter})" if adapter else ""))
    result = load_all(input_path, adapter=adapter)
    print(summarize(result))
    if done("intake"):
        return 0

    batch = draft_all(result)
    # A request the product could not draft for a reason intake did not already flag (no form for the jurisdiction
    # or confirmation type) must still reach the Exception Schedule, not only the console.
    from .exception_schedule import ConsolidatedException
    from . import rules as _rules
    drafting_issues = [ConsolidatedException(tier=_rules.TIER_1_STRUCTURAL, sheet=sheet, reference=ref,
                                             description=f"Request not drafted: {why}", source_step="templates")
                       for sheet, ref, why in batch.blocked if not why.startswith("Unresolved blocking issue")]
    print()
    print(summarize_drafting(batch))
    if done("templates"):
        return 0

    dispatch_date, dispatch_note = _remembered_dispatch_date(dispatch_date, result.engagement, out_path)
    print(dispatch_note)

    sender = os.environ.get("AUDIT_TEAM_MAILBOX")
    drive_folder_id = os.environ.get("DRIVE_ROOT_FOLDER_ID")
    if live and not sender:
        print("\nAUDIT_TEAM_MAILBOX is not set in .env — cannot dispatch --live. See README.md 'Google Workspace setup'.")
        return 1
    if live and not drive_folder_id:
        print("\nDRIVE_ROOT_FOLDER_ID is not set in .env — cannot dispatch --live. See README.md 'Google Workspace setup'.")
        return 1
    sender = sender or "(dry-run — no sender configured)"
    drive_folder_id = drive_folder_id or "(dry-run — no Drive folder configured)"

    try:
        dispatch_batch = dispatch_all(batch, result.engagement, drive_folder_id=drive_folder_id, sender=sender,
                                      dispatch_date=dispatch_date, dry_run=not live)
    except RuntimeError as exc:
        print(f"\nDispatch failed: {exc}")
        return 1
    print()
    print(summarize_dispatch(dispatch_batch, dry_run=not live))
    from .letters_doc import write_letters, write_reminders
    letters_dir = Path(out_path).parent if out_path else config.OUTPUTS_DIR
    print(f"Letters written: {write_letters(batch, result.engagement, letters_dir, dispatch_date or date.today())}")
    if done("dispatch"):
        return 0

    as_of = as_of or date.today()
    run_assumptions: list[tuple[str, str, str]] = [
        (f"Status date (as-of) for chase cadence and this workpaper: {as_of.isoformat()}.", "", "All requests"),
        (f"Requests treated as sent on {(dispatch_date or date.today()).isoformat()} (dispatch date); replace with the actual "
         "send date for any draft sent later.", "", "All dispatched requests"),
    ]
    if responses is None and Path(input_path).resolve() == config.DEFAULT_SAMPLE_WORKBOOK.resolve() and config.SAMPLE_RESPONSE_LOG.exists():
        responses = config.SAMPLE_RESPONSE_LOG
        print(f"\nUsing the sample Response Log: {responses}")
    tracking_result = trk.build_tracker(result, batch, dispatch_batch, as_of=as_of)
    trk.apply_econfirmation_export(tracking_result, result.econfirm)
    if responses is not None:
        trk.apply_response_log(tracking_result, trk.load_response_log(responses))
        run_assumptions.append((f"Responses taken from the Response Log: {Path(responses).name}.", "", "Received responses"))
    else:
        run_assumptions.append(("No Response Log supplied — every sent request shows as awaiting a reply.", "", "All requests"))
    print()
    print(trk.summarize_tracking(tracking_result))
    if done("tracking"):
        return 0

    chase_batch = run_chase(tracking_result, result.engagement, as_of=as_of, drive_folder_id=drive_folder_id,
                            sender=sender, dry_run=not live)
    print()
    print(summarize_chase(chase_batch, as_of=as_of, dry_run=not live))
    reminders = write_reminders(chase_batch, result.engagement, letters_dir, as_of)
    if reminders:
        print(f"Reminders written: {reminders}")
    if done("chase"):
        return 0

    recon = reconcile_all(result, tracking_result)
    trk.finalize_statuses(tracking_result, recon.results, as_of=as_of)
    print()
    print(summarize_reconciliation(recon))
    final_counts: dict[str, int] = {}
    for row in tracking_result.rows:
        final_counts[row.status] = final_counts.get(row.status, 0) + 1
    print("Tracker status after reconciliation: " + ", ".join(f"{k}: {v}" for k, v in sorted(final_counts.items())))
    if done("reconciliation"):
        return 0

    from .exception_schedule import prior_year_followups
    exceptions = consolidate(result.issues, drafting_issues, tracking_result.issues, chase_batch.issues, recon.issues,
                             prior_year_followups(result, tracking_result.rows), intake_result=result)
    print()
    print(summarize_exceptions(exceptions))
    if done("exceptions"):
        return 0

    assumptions = run_assumptions
    assumptions += [(a, "", "Dispatch") for a in dispatch_batch.assumptions]
    assumptions += [(a, "", "Chase") for a in chase_batch.assumptions]
    assumptions += [(a, "", "Reconciliation") for a in recon.assumptions]
    assumptions.append(("Chase step is stateless: reminders are derived from the dispatch date and the as-of date on each run. "
                        "Run it once per chase cycle so a reminder is not drafted twice.", "", "Chase Log"))
    path = build_workpaper(result, tracking_result, exceptions, recon, out_path, chase_batch=chase_batch,
                           assumptions=assumptions, as_of=as_of, dry_run=not live)
    print(f"\nWorkpaper written: {path}")
    # The Word findings report (summary + detail) goes next to the workpaper on every run.
    from .report_doc import REPORT_NAME, build_report
    report = build_report(result, tracking_result, exceptions, recon, chase_batch, batch, Path(path).parent / REPORT_NAME,
                          as_of=as_of, dispatch_date=dispatch_date)
    print(f"Findings report written: {report}")
    return 0


def main() -> None:
    args = build_arg_parser().parse_args()
    sys.exit(run(args.input, args.stop_after, args.adapter, args.live, responses=args.responses,
                 dispatch_date=args.dispatch_date, as_of=args.as_of, out_path=args.out))


if __name__ == "__main__":
    main()
