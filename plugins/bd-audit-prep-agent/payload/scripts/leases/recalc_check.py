#!/usr/bin/env python3
"""
Recalculates every formula in an .xlsx via headless LibreOffice and reports Excel error cells.
openpyxl writes formulas with no cached values, so anything reading cached values (pandas,
load_workbook(data_only=True), most previewers) sees None until this has run once.

A clean run (status: success) proves the formulas *evaluate*, not that they're right -- always
also spot-check a few cells by hand.

Usage: python scripts/leases/recalc_check.py <path-to-xlsx> [timeout_seconds]
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from openpyxl import load_workbook

MACRO = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic">
    Sub RecalculateAndSave()
      ThisComponent.calculateAll()
      ThisComponent.store()
      ThisComponent.close(True)
    End Sub
</script:module>"""

EXCEL_ERRORS = ["#VALUE!", "#DIV/0!", "#REF!", "#NAME?", "#NULL!", "#NUM!", "#N/A"]


def recalc(path: str, timeout: int = 30) -> dict:
    if not shutil.which("soffice"):
        return {"error": "soffice not found on PATH. Install LibreOffice (see README.md Setup)."}
    abs_path = str(Path(path).resolve())

    with tempfile.TemporaryDirectory(prefix="recalc-lo-profile-") as profile_dir:
        profile_url = Path(profile_dir).as_uri()
        try:
            subprocess.run(
                ["soffice", "--headless", "--terminate_after_init", f"-env:UserInstallation={profile_url}"],
                capture_output=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return {"error": "LibreOffice timed out creating its profile."}
        except FileNotFoundError:
            return {"error": "soffice not found on PATH."}

        macro_dir = Path(profile_dir) / "user" / "basic" / "Standard"
        macro_dir.mkdir(parents=True, exist_ok=True)
        (macro_dir / "Module1.xba").write_text(MACRO)

        cmd = [
            "soffice", "--headless", "--norestore", f"-env:UserInstallation={profile_url}",
            "vnd.sun.star.script:Standard.Module1.RecalculateAndSave?language=Basic&location=application",
            abs_path,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 15)
        except subprocess.TimeoutExpired:
            return {"error": f"LibreOffice timed out after {timeout}s; nothing was recalculated."}

        if result.returncode != 0:
            return {"error": f"LibreOffice failed: {(result.stderr or '').strip()}"}

    wb = load_workbook(abs_path, data_only=True)
    error_summary: dict = {}
    total_errors = 0
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    for err in EXCEL_ERRORS:
                        if err in cell.value:
                            entry = error_summary.setdefault(err, {"count": 0, "locations": []})
                            entry["count"] += 1
                            if len(entry["locations"]) < 50:
                                entry["locations"].append(f"{sheet_name}!{cell.coordinate}")
                            total_errors += 1
                            break
    wb.close()

    wb_f = load_workbook(abs_path, data_only=False)
    total_formulas = sum(
        1 for sn in wb_f.sheetnames for row in wb_f[sn].iter_rows() for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    )
    wb_f.close()

    return {
        "status": "success" if total_errors == 0 else "errors_found",
        "total_errors": total_errors,
        "total_formulas": total_formulas,
        "error_summary": error_summary,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/leases/recalc_check.py <path-to-xlsx> [timeout_seconds]")
        sys.exit(1)
    timeout_arg = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    out = recalc(sys.argv[1], timeout_arg)
    print(json.dumps(out, indent=2))
    sys.exit(1 if "error" in out else 0)
