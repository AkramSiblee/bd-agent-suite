"""Index: imports every calc_*.py so `from tax_calcs import *` exposes all calculators."""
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
