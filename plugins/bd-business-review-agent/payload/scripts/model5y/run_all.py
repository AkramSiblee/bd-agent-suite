"""One step for a 5-year engagement: build the model, recalculate it in Excel (all scenarios), then write the memo
and deck from the recalculated figures.

    python scripts/model5y/run_all.py --input data/<client>/Input/<file>.xlsx [--client <client>] [--as-of YYYY-MM-DD]

The client is taken from the file's folder (data/<client>/Input/) unless --client is given.
Exit: 0 all done; 1 the model failed verification (no memo or deck written); 3 no desktop Excel (model built; recalculate
it by opening it in Excel, then run verify_model.py and model5y_report.py).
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

import argparse
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def client_from_path(path):
    parts = pathlib.Path(path).resolve().parts
    for i in range(len(parts) - 2):
        if parts[i].lower() == "data" and parts[i + 2].lower() == "input":
            return parts[i + 1]
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--client")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    client = a.client or client_from_path(a.input)
    if not client:
        print("[Plan] FAIL: say which client this is (--client), or put the file in data/<client>/Input/.")
        return 2
    env = dict(os.environ, PYTHONIOENCODING="utf-8", BR_CLIENT=client)
    py = sys.executable

    def run(args, label):
        print(f"[Plan] {label} ...", flush=True)
        r = subprocess.run([py, *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        print(out.strip())
        return r.returncode, out

    extra = ["--as-of", a.as_of] if a.as_of else []
    code, out = run(["scripts/model5y/build_model.py", "--input", str(pathlib.Path(a.input).resolve()), "--client", client] + extra,
                    "Building the 5-year model")
    if code:
        return code
    saved = next((ln.split(":", 1)[1].strip() for ln in out.splitlines() if ln.startswith("[Plan] 5-year model:")), None)
    if not saved:
        print("[Plan] FAIL: the model path was not reported.")
        return 1
    root = str(pathlib.Path(saved).parent.parent)
    code, _ = run(["scripts/model5y/verify_model.py", root], "Recalculating in Excel and checking every scenario")
    if code == 3:
        print("[Plan] Desktop Excel is not available here: open the model in Excel, then run verify_model.py and "
              "model5y_report.py on this engagement.")
        return 3
    if code:
        print("[Plan] The model did not pass verification: no memo or deck written. Fix the input file and run again.")
        return 1
    code, _ = run(["scripts/report/model5y_report.py", root] + ([a.as_of] if a.as_of else []), "Writing the memo and deck")
    if code:
        return code
    print(f"[Plan] Done. Files are in {pathlib.Path(root) / '3_Plan'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
