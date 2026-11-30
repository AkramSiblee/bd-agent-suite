"""Reporting module (5): module stamps and the firm profile.

Every deliverable carries one stamp line so a reader can tell which module produced it (design spec section 4.3):
    Prepared by: Review module v1.0 · Advisory Suite · 19 Nov 2026 · Engagement 2025-FY · ...
A deliverable that the Reporting module writes from another module's output names both:
    Prepared by: Reporting module v1.0 from Plan module v1.0 output · Advisory Suite · ...
scripts/qa/check_attribution.py looks for exactly this "Prepared by: <Module> module" pattern.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import datetime as dt
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUITE = "Advisory Suite"
VERSIONS = {"Intake": "1.0", "Review": "1.0", "Plan": "1.0", "Value": "1.0", "Reporting": "1.0", "QA": "1.0", "Treasury": "1.0"}


def firm_profile(path=None):
    with open(path or os.path.join(ROOT, "config", "firm-profile.json"), encoding="utf-8") as f:
        return json.load(f)


def _date(d):
    d = d or dt.date.today()
    if isinstance(d, str):
        d = dt.date.fromisoformat(d[:10])
    return f"{d.day} {d:%b %Y}"


def stamp(module, engagement, as_of=None, extra=None):
    parts = [f"Prepared by: {module} module v{VERSIONS[module]}", SUITE, _date(as_of), f"Engagement {engagement}"]
    return " · ".join(parts + [x for x in (extra or []) if x])


def reporting_stamp(source_module, engagement, as_of=None, extra=None):
    parts = [f"Prepared by: Reporting module v{VERSIONS['Reporting']} from {source_module} module "
             f"v{VERSIONS[source_module]} output", SUITE, _date(as_of), f"Engagement {engagement}"]
    return " · ".join(parts + [x for x in (extra or []) if x])
