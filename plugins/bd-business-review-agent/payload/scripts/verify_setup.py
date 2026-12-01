#!/usr/bin/env python3
"""
Pre-flight check -- run at the start of every cycle (and once after first setup):

  python scripts/verify_setup.py

Checks config/data-paths.json, that the Drive folders are reachable and writable, what's waiting in
the inputs folder, Python packages, Office automation for Phase 8 QA, and the skill files.
Exit code 0 = ready to run a cycle, 1 = something must be fixed first.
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

import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brlib  # noqa: E402

PACKAGES = [("openpyxl", "openpyxl", True), ("docx", "python-docx", True), ("pptx", "python-pptx", True),
            ("win32com.client", "pywin32", False)]


def main():
    problems = []

    def ok(msg):
        print(f"[OK]   {msg}")

    def fail(msg):
        print(f"[FAIL] {msg}")
        problems.append(msg)

    def info(msg):
        print(f"[INFO] {msg}")

    try:
        cfg = brlib.load_config()
        ok("config/data-paths.json parses")
    except FileNotFoundError:
        fail("config/data-paths.json not found")
        sys.exit(1)
    except json.JSONDecodeError as e:
        fail(f"config/data-paths.json is not valid JSON: {e}")
        sys.exit(1)

    root = (cfg.get("google_drive_root") or "").strip()
    if not root or root.startswith("REPLACE_ME"):
        info("google_drive_root not configured -- using the local data/ folder in this project. Files won't "
             "sync to your phone/browser until you set it.")
    elif not os.path.isdir(root):
        fail(f"google_drive_root '{root}' is not reachable. Start Google Drive for Desktop (and check the "
             f"drive letter/path), or the cycle will silently fall back to local folders.")

    clients = brlib.list_clients(cfg)
    client = brlib.active_client(cfg)
    info(f"Client folders found: {', '.join(clients) if clients else '(none)'}")
    if not client:
        fail("No active client. Set \"active_client\" in config/data-paths.json to one of the folders above "
             "(or create <data root>/<CLIENT>/Input and Output first).")
    elif client not in clients:
        fail(f"Active client '{client}' has no Input/Output folder under the data root. Create "
             f"{client}/Input and {client}/Output, or fix the name.")
    else:
        ok(f"Active client: {client}" + (" (from BR_CLIENT)" if os.environ.get("BR_CLIENT") else ""))

    inputs_dir, outputs_dir, using_drive = brlib.resolve_paths()
    for label, path in (("inputs", inputs_dir), ("outputs", outputs_dir)):
        if not os.path.isdir(path):
            fail(f"{label} folder does not exist: {path}")
            continue
        try:
            probe = os.path.join(path, ".write_test")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
            ok(f"{label} folder exists and is writable: {path}")
        except OSError as e:
            fail(f"{label} folder is not writable: {e}")

    files = brlib.list_input_files(inputs_dir)
    if os.path.isdir(inputs_dir):
        locks = [n for n in os.listdir(inputs_dir) if n.startswith("~$")]
        if locks:
            info(f"Input file(s) open in Office right now ({', '.join(locks)}) -- save and close before running.")
        partial = [n for n in os.listdir(inputs_dir) if n.lower().endswith((".tmp", ".crdownload", ".partial"))]
        if partial:
            fail(f"Partially synced/downloaded file(s) in inputs: {', '.join(partial)} -- wait for sync to finish.")
    if not files:
        info("Inputs folder is empty -- drop this cycle's file in before running (or use the sample data).")
    elif len(files) == 1:
        ok(f"One input file waiting: {os.path.basename(files[0])}")
    else:
        info(f"{len(files)} input files waiting (one multi-tab workbook is the standard case; they'll be "
             f"pooled per category): {', '.join(os.path.basename(f) for f in files)}")
    for f in files:
        if os.path.getsize(f) == 0:
            fail(f"{os.path.basename(f)} is 0 bytes -- probably still syncing from Drive (or 'online-only').")

    for module, pip_name, required in PACKAGES:
        try:
            importlib.import_module(module)
            ok(f"Python package {pip_name}")
        except ImportError:
            if required:
                fail(f"Python package {pip_name} missing -- pip install {pip_name}")
            else:
                info(f"{pip_name} missing -- Phase 8 Excel/PowerPoint QA will be manual (pip install {pip_name})")

    import ocr  # scanned trial balances and bank statements (optional)
    if ocr.available():
        ok(f"OCR for scanned TBs / statements: Tesseract at {ocr.find_tesseract()}")
    else:
        info("OCR not available -- scanned trial balances and bank statements cannot be read automatically; "
             + ocr.INSTALL_HINT + " (pip install pytesseract pypdfium2 Pillow)")

    for folder, label in (("bd-sample-test-data", "Bangladesh practice workbook (TEST-BD-Sample-FY2026)"),
                          ("sample-test-data", "International sample workbook (TEST-Meridian-FY2025)")):
        sample = os.path.join(brlib.ROOT, "sample-data", folder)
        if os.path.isdir(sample) and any(n.endswith(".xlsx") for n in os.listdir(sample)):
            ok(f"{label} present")
        else:
            info(f"{label} not found in sample-data/{folder} (only needed for test runs)")

    skill = os.path.join(brlib.ROOT, ".claude", "skills", "business-review-automation")
    refs = os.path.join(skill, "references")
    if os.path.exists(os.path.join(skill, "SKILL.md")) and os.path.isdir(refs):
        ok(f"Skill present ({len(os.listdir(refs))} reference files)")
    else:
        fail("Skill files missing under .claude/skills/business-review-automation/")

    print()
    print("Ready to run a cycle." if not problems else f"Fix the {len(problems)} [FAIL] item(s) above first.")
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
