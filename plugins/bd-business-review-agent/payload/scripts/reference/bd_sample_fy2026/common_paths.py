"""Locate the agent's project folder from a cycle script (no model.json needed, so build_model.py can use it)."""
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

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def project_root():
    """The first parent holding scripts/brlib.py (cycle scripts live in <outputs>/<Period>/_work/, which is inside the
    project only when Google Drive is not configured), else the BR_PROJECT environment variable."""
    d = HERE
    while True:
        if os.path.exists(os.path.join(d, "scripts", "brlib.py")):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    root = os.environ.get("BR_PROJECT")
    if not root:
        sys.exit("Set BR_PROJECT to the agent's project folder (the one holding scripts/brlib.py).")
    return root


PROJECT = project_root()
