"""Index: imports every calc_*.py so `from tax_calcs import *` exposes all calculators."""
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import glob
import importlib
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

for _p in sorted(glob.glob(os.path.join(_here, "calc_*.py"))):
    _name = os.path.splitext(os.path.basename(_p))[0]
    if _name == "calc_company_annual":
        continue  # CLI wrapper, not a library
    _mod = importlib.import_module(_name)
    globals()[_name] = _mod
    for _k, _v in vars(_mod).items():
        if not _k.startswith("_") and callable(_v) and getattr(_v, "__module__", None) == _name:
            globals().setdefault(_k, _v)
