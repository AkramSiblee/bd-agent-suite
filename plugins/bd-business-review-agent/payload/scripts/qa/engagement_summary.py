"""QA module (6): "who did what" summary for one engagement, or every engagement of a client.

Reads each engagement's _handoff/manifest.json and module folders and prints, in order:
  - every module run (⚙ script / 👤 approval), what it read and wrote, and its result;
  - the deliverables in each module folder;
  - hand-offs between modules, and the approvals recorded (budget approval, independence, checkpoints).
Use it at the end of any service to tell the user plainly which part of the agent produced what.

    python scripts/qa/engagement_summary.py <engagement_root>
    python scripts/qa/engagement_summary.py --client <client>        # all engagements, oldest first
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
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402

FOLDERS = [("1_Validation", "Intake"), ("2_Review", "Review"), ("3_Plan", "Plan"), ("4_Value", "Value"),
           ("5_Signoff", "QA")]
HANDOFF_FROM = {"validation.json": "Intake", "history.json": "Review", "projection.json": "Plan",
                "assumptions.json": "Plan", "budget.json": "Plan (approved)", "valuation.json": "Value"}


def summarize(root):
    name = os.path.basename(os.path.normpath(root))
    print(f"\n=== Engagement {name}")
    man = os.path.join(root, "_handoff", "manifest.json")
    runs = json.load(open(man, encoding="utf-8"))["runs"] if os.path.exists(man) else []
    if runs:
        print("  Module runs (in order):")
        for r in runs:
            outs = ", ".join(r.get("outputs", []))
            print(f"    {r.get('at', '')[:16]:16}  {r['module']:9} {r.get('type', ''):14} {r.get('step', ''):26} "
                  f"{r.get('result', ''):>14}" + (f"  -> {outs}" if outs else ""))
    else:
        print("  No manifest (engagement run before the Advisory Suite layout).")
    print("  Deliverables by module:")
    for folder, mod in FOLDERS:
        files = [os.path.basename(f) for ext in ("xlsx", "docx", "pptx") for f in glob.glob(os.path.join(root, folder, f"*.{ext}"))
                 if not os.path.basename(f).startswith(("~$", "_"))]
        if files:
            print(f"    {mod:7} ({folder}): " + ", ".join(sorted(files)))
    hand = [f for f in sorted(os.listdir(os.path.join(root, "_handoff")))] if os.path.isdir(os.path.join(root, "_handoff")) else []
    hand = [f for f in hand if f in HANDOFF_FROM]
    if hand:
        print("  Hand-offs: " + "; ".join(f"{f} (from {HANDOFF_FROM[f]})" for f in hand))
    bpath = os.path.join(root, "_handoff", "budget.json")
    if os.path.exists(bpath):
        b = json.load(open(bpath, encoding="utf-8"))
        print(f"  👤 Budget approved by {b['approved_by']} on {b['approved_on']} ({b['budget_version']})")
    vpath = os.path.join(root, "_handoff", "valuation.json")
    if os.path.exists(vpath):
        v = json.load(open(vpath, encoding="utf-8"))
        print(f"  Independence screen: {v.get('independence')}; verdict: {v.get('verdict')}")
    val = os.path.join(root, "_handoff", "validation.json")
    if os.path.exists(val):
        pb = json.load(open(val, encoding="utf-8"))["analysis"].get("plan_budget")
        if pb:
            print(f"  Budget used by this review: Plan {pb['engagement']} ({pb['version']}), approved by "
                  f"{pb['approved_by']} on {pb['approved_on']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?")
    ap.add_argument("--client")
    a = ap.parse_args(argv)
    if a.root:
        summarize(a.root)
        return 0
    if a.client:
        os.environ["BR_CLIENT"] = a.client
    _, outputs, _ = brlib.resolve_paths()
    engs = [os.path.join(outputs, d) for d in os.listdir(outputs)
            if os.path.isdir(os.path.join(outputs, d)) and not d.startswith(("_", "."))
            and os.path.isdir(os.path.join(outputs, d, "_handoff"))]

    def first_run(e):
        m = os.path.join(e, "_handoff", "manifest.json")
        try:
            return json.load(open(m, encoding="utf-8"))["runs"][0]["at"]
        except (OSError, ValueError, IndexError, KeyError):
            return ""
    for e in sorted(engs, key=first_run):
        summarize(e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
