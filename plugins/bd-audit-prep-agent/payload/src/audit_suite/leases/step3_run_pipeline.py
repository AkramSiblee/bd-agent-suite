#!/usr/bin/env python3
"""Step 5 (Phase 2): resolves discount rates, classifies, amortizes (incl. modifications and
reassessment/FX where present), reconciles to the client-prepared schedule if supplied, and
writes the output workbook. Reads `extracted/<engagement>/lease_records/*.json`, which Phase 1
(you, in Claude Code, per CLAUDE.md) must have already populated.

Usage: python -m audit_suite.leases.step3_run_pipeline [--as-of YYYY-MM-DD]
"""
import sys
from datetime import date
from pathlib import Path


from audit_suite.leases import pipeline  # noqa: E402


def main(as_of: date):
    out_path = pipeline.run(as_of)
    print(f"Workbook written to {out_path}")
    print("Run `python scripts/leases/recalc_check.py <that path>` to verify zero formula errors before delivery.")


def default_as_of() -> date:
    """The client's 'Processing / as-of date' (Entity & Group Profile tab) when the run gives none: the schedules,
    FX rates and the client's own schedule are all stated at that date. Today only if the package has none."""
    from audit_suite.core.paths import input_dir
    from audit_suite.leases.report_doc import _group_profile
    books = sorted(Path(input_dir("leases")).glob("*.xlsx"))
    stated = _group_profile(books[0]).get("Processing / as-of date", "") if books else ""
    try:
        return date.fromisoformat(stated[:10])
    except ValueError:
        return date.today()


if __name__ == "__main__":
    if "--as-of" in sys.argv:
        as_of_arg = date.fromisoformat(sys.argv[sys.argv.index("--as-of") + 1])
    else:
        as_of_arg = default_as_of()
        print(f"As-of date: {as_of_arg.isoformat()} (from the input package; pass --as-of or set engagement.as_of to override)")
    main(as_of_arg)
